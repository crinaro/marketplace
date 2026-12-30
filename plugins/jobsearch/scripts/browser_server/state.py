"""The saved sign-in: one Playwright storage-state file, seeded into every lane and merged back without deleting anything
(design-jobsearch-harness-neutral.md section 4.3 and 4.4, section W.2 and W.5; criterion B5a of group jobsearch-0.103.0).
The prototype is `scripts/probes/harness_neutral/p4_state.py`, read and not imported.

A storage-state file is what Playwright MCP's `browser_storage_state` writes and `--storage-state` reads:
`{"cookies": [...], "origins": [{"origin": ..., "localStorage": [{"name", "value"}]}]}`.

  merge(base, lanes)       a THREE-WAY merge against the state every lane started from. A cookie or localStorage item a lane
                           CHANGED or ADDED is taken; two lanes changing one cookie keep the later `expires`; a cookie a lane no
                           longer holds is NEVER deleted, because a lane that was signed out must not sign every other lane out.
  trim(state)              every cookie, and the stored data (`origins`) of the sites with a saved sign-in only (`signin.SITES`, sub-domains
                           included). Playwright opens a page at EVERY saved origin to put its data back when a browser starts
                           (`BrowserContext.setStorageState`), so other sites' entries cost time and buy nothing (dev 1272). What a lane is
                           seeded with and what is written to `state.json` both pass through it: a list that has grown shrinks at the
                           next write.
  make_seed                copy `state.json`, trimmed, to `<lane folder>/seed.json` (owner-only) first, so a write-back during the run never
                           changes a file a starting child is reading.
  write_back               under the lock, read the current state, merge the lane's `out.json` against ITS seed, write.
  write_state              refuses a destination inside a git working tree, holds `<path>.lock` (`O_CREAT|O_EXCL`, wait up to
                           5 s, a lock older than 60 s is REPORTED and never broken), writes by `_atomic` (temp file in the same
                           folder, rename retried on Windows), then reads the file's protection back (`acl.protect_file`).

The state is a secret: nothing here prints or logs a cookie value (`summary` counts cookies per domain), and it lives outside
the profile (a git working tree with an audit trail) and outside the plugin root (which updates replace). The refusals are
`NotReady`s whose message is the person-facing line.

Python 3.9+, standard library only; no `fcntl`: the lock is a file.
"""

import contextlib
import json
import os
import subprocess
import time

import _atomic
import _textio
from browser_server import acl, proc, signin
from browser_server.notready import NotReady

LOCK_WAIT_S = 5.0
LOCK_STALE_S = 60.0
EMPTY = {"cookies": [], "origins": []}


class StateLocked(NotReady):
    """Another writer holds the lock, or a lock is stale; the message names the lock file."""


class StateRefused(NotReady):
    """The state file cannot be used: missing, unreadable, or its destination is inside a git working tree."""


def state_path(browser_dir):
    return os.path.join(browser_dir, "state.json")


def lane_folder(browser_dir, lane):
    return os.path.join(browser_dir, "lanes", lane)


def _cookie_key(c):
    return (c.get("name"), c.get("domain"), c.get("path", "/"))


def _items(state):
    cookies = {_cookie_key(c): c for c in (state or {}).get("cookies") or []}
    local = {}
    for origin in (state or {}).get("origins") or []:
        for item in origin.get("localStorage") or []:
            local[(origin.get("origin"), item.get("name"))] = item.get("value")
    return cookies, local


def merge(base, lanes):
    """The saved state after every state in `lanes` changed it since `base`. Never fewer cookies than `base`: a cookie
    absent from a lane is a lane that lost it, not a decision to delete it."""
    base_cookies, base_local = _items(base)
    cookies, local = dict(base_cookies), dict(base_local)
    for lane in lanes:
        lane_cookies, lane_local = _items(lane)
        for key, cookie in lane_cookies.items():
            if base_cookies.get(key) == cookie:
                continue
            held = cookies.get(key)
            if held is None or held == base_cookies.get(key) or (cookie.get("expires") or 0) >= (held.get("expires") or 0):
                cookies[key] = cookie
        for key, value in lane_local.items():
            if base_local.get(key) != value:
                local[key] = value
    origins = {}
    for (origin, name), value in sorted(local.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        origins.setdefault(origin, []).append({"name": name, "value": value})
    return {"cookies": [cookies[k] for k in sorted(cookies, key=lambda k: tuple(str(x) for x in k))],
            "origins": [{"origin": o, "localStorage": items} for o, items in origins.items()]}


def trim(state):
    """`state` with every cookie, and only the origins of the sites it holds a sign-in for."""
    signed = {site for site, _name in signin.SITES if signin.signed_in(state, site)}
    return dict(state, origins=[o for o in state.get("origins") or [] if signin.site_of(o.get("origin")) in signed])


def summary(state):
    """Cookie counts per domain: what a report may show, never a value."""
    counts = {}
    for c in (state or {}).get("cookies") or []:
        counts[c.get("domain")] = counts.get(c.get("domain"), 0) + 1
    return counts


def _git_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def inside_git_tree(folder, run=None):
    """True when `folder` (which may not exist yet) is inside a git working tree: `git rev-parse --is-inside-work-tree` from
    the nearest existing folder, and, whatever git says or whether it runs, a `.git` entry in any parent."""
    here = os.path.abspath(folder)
    while not os.path.isdir(here) and os.path.dirname(here) != here:
        here = os.path.dirname(here)
    probe = here
    while True:
        if os.path.lexists(os.path.join(probe, ".git")):
            return True
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    try:
        done = (run or subprocess.run)(["git", "rev-parse", "--is-inside-work-tree"], cwd=here, env=_git_env(), stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False   # no git to ask: the `.git` walk above is the answer
    return done.returncode == 0 and done.stdout.strip() == b"true"


def refuse_in_git_tree(path, run=None):
    folder = os.path.dirname(os.path.abspath(path))
    if inside_git_tree(folder, run):
        raise StateRefused("NOT READY: jobsearch will not save a browser sign-in inside a git working tree (%s); the sign-in "
                           "belongs in ~/.config/jobsearch/browser, outside every profile" % folder)


def read_state(path):
    """The parsed state at `path`, None when there is no file. A file that is not UTF-8 or not JSON refuses, naming it: a
    damaged state read as empty would sign every site out in silence."""
    try:
        text = _textio.read_text(path)
    except FileNotFoundError:
        return None
    except (_textio.NotUtf8Text, OSError) as exc:
        raise StateRefused("NOT READY: jobsearch's saved sign-in %s cannot be read (%s); run /jobsearch:browser-signin" % (path, exc))
    try:
        state = json.loads(text)
    except ValueError:
        raise StateRefused("NOT READY: jobsearch's saved sign-in %s is not valid JSON; run /jobsearch:browser-signin" % path)
    if not isinstance(state, dict):
        raise StateRefused("NOT READY: jobsearch's saved sign-in %s is not a storage-state object; run /jobsearch:browser-signin" % path)
    return state


@contextlib.contextmanager
def locked(path, now=time.time, sleep=time.sleep, wait=LOCK_WAIT_S, stale=LOCK_STALE_S):
    """Hold `<path>.lock`, created `O_CREAT|O_EXCL`. Waits up to `wait` seconds; a lock older than `stale` seconds is
    reported, never broken (the holder may be alive)."""
    lock = path + ".lock"
    deadline = now() + wait
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            try:
                age = now() - os.path.getmtime(lock)
            except OSError:
                continue   # it was released between the two calls
            if age > stale:
                raise StateLocked("NOT READY: jobsearch's sign-in lock %s is %.0f s old; another writer may have died. "
                                  "Remove it by hand once nothing else is running" % (lock, age))
            if now() > deadline:
                raise StateLocked("NOT READY: jobsearch's sign-in is being written by another lane (%s); try again" % lock)
            sleep(0.05)
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        yield lock
    finally:
        try:
            os.unlink(lock)
        except OSError:
            pass


def _store(path, state, os_name, environ, run, inherited=False):
    """Write `state` to `path` through `_atomic` into a folder that has been checked private, then read the file back.
    `inherited` is for a lane folder, which on Windows carries the browser folder's one entry marked inherited."""
    folder = os.path.dirname(os.path.abspath(path))
    problems = acl.check_dir(folder, os_name, environ, run, inherited)
    if problems:
        raise acl.refusal(folder, "; ".join(problems))
    _atomic.write_json(path, state, indent=None)
    acl.protect_file(path, os_name, environ, run)


def write_state(path, state, now=time.time, sleep=time.sleep, os_name=None, environ=None, run=None, git=None):
    """Write `state`, trimmed, to `path` under the lock. The folder is made private first (once it is, this reads it back)."""
    refuse_in_git_tree(path, git)
    acl.protect_dir(os.path.dirname(os.path.abspath(path)), os_name, environ, run)
    with locked(path, now, sleep):
        _store(path, trim(state), os_name or os.name, environ, run)


def _write_seed(browser_dir, lane, state, os_name, environ, run, git):
    os_name = os_name or os.name
    folder = lane_folder(browser_dir, lane)
    seed = os.path.join(folder, "seed.json")
    refuse_in_git_tree(seed, git)
    os.makedirs(folder, exist_ok=True)
    if os_name != "nt":
        acl.protect_dir(folder, os_name, environ, run)
    _store(seed, state, os_name, environ, run, inherited=True)
    return seed


def make_seed(browser_dir, lane, os_name=None, environ=None, run=None, git=None):
    """Copy the saved state, trimmed, into `<lane folder>/seed.json`, owner-only, and return the seed's path. Raises `StateRefused`
    when there is no saved state: no lane starts without one."""
    state = read_state(state_path(browser_dir))
    if state is None:
        raise StateRefused("NOT READY: jobsearch has no saved browser sign-in; run /jobsearch:browser-signin")
    return _write_seed(browser_dir, lane, trim(state), os_name, environ, run, git)


def make_blank_seed(browser_dir, lane, os_name=None, environ=None, run=None, git=None):
    """An EMPTY storage state as `<lane folder>/seed.json`, owner-only (B6): the setup sign-in's child starts signed out, so the
    person signs in to what they see rather than to a copy of what was saved. Returns the seed's path."""
    return _write_seed(browser_dir, lane, {"cookies": [], "origins": []}, os_name, environ, run, git)


def write_back(browser_dir, seed_state, lane_state, now=time.time, sleep=time.sleep, os_name=None, environ=None, run=None, git=None):
    """Merge `lane_state` (what the lane holds now) against `seed_state` (what it started from) into the saved state,
    under the lock, over whatever another lane has written meanwhile. Returns the merged state, trimmed: no cookie is deleted."""
    path = state_path(browser_dir)
    refuse_in_git_tree(path, git)
    with locked(path, now, sleep):
        merged = trim(merge(seed_state, [read_state(path) or EMPTY, lane_state]))
        _store(path, merged, os_name or os.name, environ, run)
    return merged
