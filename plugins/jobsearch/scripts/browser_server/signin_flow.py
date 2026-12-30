"""The setup sign-in: one HEADED Playwright MCP child per site, the person signs in by hand, the sign-in is saved (design-jobsearch-harness-
neutral.md section 4.3, section W.8; criterion B6 of group jobsearch-0.103.0). The prototype is `p4_drive.signin`, read and not imported.

WHAT IS SENT, AND WHAT IS NEVER SENT. `Session` is the only thing in this package that talks to a sign-in child, and it sends exactly two
tools: `browser_navigate` (to the site's own sign-in page, an address of OURS, never one the person typed) and `browser_storage_state` (once,
at the end, to a file inside the child's own private folder). Any other name raises before it reaches the child. NO AGENT AND NO SCRIPT
TYPES A PASSWORD, A CODE OR AN EMAIL ADDRESS, and none clicks: the person does all of it in the window. The tests pin the two names against
a real child process's own log and by reading this package's source.

THE ORDER, for each site: a private lane folder (`state.make_blank_seed`, mode 0700 and an EMPTY seed, so the window starts signed out);
`node <runtime>/node_modules/@playwright/mcp/<bin> --isolated --storage-state <seed> --snapshot-mode full --caps=storage --output-dir
<folder>` WITHOUT `--headless`; navigate; wait for the person (Enter on the terminal, or `browser_signin.py --done`, or the window closing, or
the time limit); save the storage state into the folder; stop the child's whole tree (`proc.stop`); merge what it holds into the saved state
(`state.merge`, which never deletes a cookie, so signing in to one site does not sign the other out); write it (`state.write_state`: refuses a
git working tree, takes the lock, writes through `_atomic`, reads the protection back through `acl`); remove the lane folder.

WHAT IS PRINTED: the cookie COUNT per domain (`state.summary`), never a name or a value. A count says a site set cookies, not that the sign-in
worked, and the report says so: jobsearch finds out on its first use, and says `NOT READY: signed out of <site>` when it was not.

THE REFUSALS, each a `NotReady` whose message is the person-facing line, raised BEFORE anything is installed or opened:
  Windows 10 (a workstation older than build 22000)   `needs Windows 11 (Playwright's requirement)`, naming its list. Server 2019 (17763) and later pass.
  an unattended session   no one is at the screen to sign in (`proxy.nobody_there`: `CLAUDE_CODE_SESSION_ATTENDED` false, `CI`, no display on
                          Linux). A headed window nobody sees would wait out its time limit. `JOBSEARCH_BROWSER_HEADLESS` is about the
                          browsing windows and is not asked here: the sign-in window is always shown (dev 1273).

UNVERIFIED: that LinkedIn and Indeed show their sign-in page to this browser, and what they do on a new device (a code to an email address, a
puzzle). The person does all of it in the window; nothing here reads it. P4 (owner-run) is the proof; the Windows column is never claimed.

Python 3.9+, standard library only. No `select`, no POSIX-only import: the stdin watcher is a thread.
"""

import os
import shutil
import sys
import threading
import time

from browser_server import child as child_mod
from browser_server import acl, node, proc, proxy, signin, state
from browser_server.notready import NotReady

ALLOWED_TOOLS = ("browser_navigate", "browser_storage_state")
SIGNIN_URLS = {"linkedin.com": "https://www.linkedin.com/login", "indeed.com": "https://secure.indeed.com/auth"}
WAIT_S = 900.0
DONE_NAME = "signin.done"
WAITING_NAME = "signin.waiting"
WIN11_BUILD = 22000
SERVER_2019_BUILD = 17763


class SigninRefused(NotReady):
    """A refusal of the setup sign-in; the message is the line."""


# ---- the refusals ---------------------------------------------------------------------------------------------------------------

def windows_version():
    """(build, product_type) on Windows (`product_type` 1 is a workstation, 2 and 3 a server), None elsewhere."""
    v = getattr(sys, "getwindowsversion", None)
    if v is None:
        return None
    version = v()
    return version.build, getattr(version, "product_type", 1)


def windows_refusal(os_name=None, winver=None):
    """The line for a Windows older than Playwright's list, else None. `winver` is `(build, product_type)` (default: this machine's)."""
    if (os_name or os.name) != "nt":
        return None
    build, product = winver if winver is not None else (windows_version() or (WIN11_BUILD, 1))
    if (product == 1 and build >= WIN11_BUILD) or (product != 1 and build >= SERVER_2019_BUILD):
        return None
    return ("NOT READY: jobsearch's browser needs Windows 11 (Playwright's requirement: Windows 11+ or Windows Server 2019+); this PC "
            "is Windows 10, build %d. The rest of jobsearch runs without it" % build)


def unattended_line(environ=None, platform=None):
    """The line when no person is there to see a window, else None."""
    if not proxy.nobody_there(environ, platform):
        return None
    return ("NOT READY: signing in to jobsearch's browser needs a person at the screen, and this session is unattended "
            "(CLAUDE_CODE_SESSION_ATTENDED, CI or a missing display says so). Run /jobsearch:browser-signin "
            "yourself, in a session you are watching")


def refusals(environ=None, os_name=None, winver=None, platform=None):
    """Every reason setup cannot start, as lines; [] when it can."""
    return [line for line in (windows_refusal(os_name, winver), unattended_line(environ, platform)) if line]


# ---- the only thing that talks to the child --------------------------------------------------------------------------------------

class Session:
    """A sign-in child as setup uses it: `navigate` and `storage_state`, and nothing else can be sent."""

    def __init__(self, rpc, timeout=60.0):
        self.rpc, self.timeout = rpc, timeout

    def _send(self, name, arguments):
        if name not in ALLOWED_TOOLS:
            raise SigninRefused("NOT READY: jobsearch's sign-in would send %s to the browser, which it never does (only %s)" % (
                name, " and ".join(ALLOWED_TOOLS)))
        result = self.rpc.call_tool(name, arguments, self.timeout)
        if result.get("isError"):
            said = " ".join(str(c.get("text", "")) for c in result.get("content") or [] if isinstance(c, dict))[:120]
            raise SigninRefused("NOT READY: the browser refused %s (%s)" % (name, said.strip() or "no message"))
        return result

    def navigate(self, url):
        return self._send("browser_navigate", {"url": url})

    def storage_state(self, filename):
        return self._send("browser_storage_state", {"filename": filename})


# ---- waiting for the person -----------------------------------------------------------------------------------------------------

class StdinWatch:
    """Sets an event for each line typed on the terminal. A closed stdin (an agent's shell, `/dev/null`) ends the thread and
    NEVER counts as `done`: EOF is not a person pressing Enter."""

    def __init__(self, stream=None):
        self.event = threading.Event()
        self.stream = sys.stdin if stream is None else stream
        self.thread = threading.Thread(target=self._pump, daemon=True)
        self.thread.start()

    def _pump(self):
        try:
            for line in iter(self.stream.readline, ""):
                if line:
                    self.event.set()
        except (OSError, ValueError):
            pass


def done_path(browser_dir):
    return os.path.join(browser_dir, DONE_NAME)


def waiting_path(browser_dir):
    return os.path.join(browser_dir, WAITING_NAME)


def wait_for_person(browser_dir, watch, rpc, timeout_s=WAIT_S, now=time.monotonic, sleep=time.sleep):
    """`done` (Enter, or `--done`), `closed` (the window's process ended) or `timeout`."""
    flag = done_path(browser_dir)
    try:
        os.unlink(flag)
    except OSError:
        pass
    watch.event.clear()
    deadline = now() + timeout_s
    while True:
        if watch.event.is_set() or os.path.exists(flag):
            return "done"
        if rpc.poll() is not None:
            return "closed"
        if now() > deadline:
            return "timeout"
        sleep(0.2)


def mark_done(browser_dir):
    """`browser_signin.py --done`: tell a waiting setup the person has signed in. Refuses when none is waiting."""
    if not os.path.exists(waiting_path(browser_dir)):
        raise SigninRefused("NOT READY: no jobsearch sign-in is waiting for you; run /jobsearch:browser-signin first")
    with open(done_path(browser_dir), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("done\n")


def _mark_waiting(browser_dir, site):
    with open(waiting_path(browser_dir), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(site + "\n")


def _clear(path):
    try:
        os.unlink(path)
    except OSError:
        pass


# ---- one site -------------------------------------------------------------------------------------------------------------------

def sign_in_site(site, browser_dir, node_path, entry, watch, say, environ=None, start=child_mod.start, timeout_s=WAIT_S,
                 os_name=None, run=None, git=None, hint="python3 browser_signin.py --done"):
    """The storage state the person's sign-in left in a headed child for `site`; raises `NotReady` (nothing saved) otherwise."""
    name = signin.name_of(site)
    seed = state.make_blank_seed(browser_dir, "signin-" + site.split(".")[0], os_name, environ, run, git)
    folder = os.path.dirname(seed)
    rpc = None
    try:
        argv = node.child_argv(node_path, entry, seed, folder, headless=False)
        rpc = start(argv, env=dict(os.environ if environ is None else environ), cwd=folder)
        session = Session(rpc)
        session.navigate(SIGNIN_URLS[site])
        say("A browser window for jobsearch is open at %s's sign-in page." % name)
        say("Sign in there yourself, with your own password and any code %s asks for. Nothing here types for you or sees what you type." % name)
        say("When you are signed in to %s, press Enter here, or have this run: %s" % (name, hint))
        _mark_waiting(browser_dir, site)
        verdict = wait_for_person(browser_dir, watch, rpc, timeout_s)
        if verdict == "closed":
            raise SigninRefused("NOT READY: the %s window was closed before the sign-in was saved; nothing was saved for %s" % (name, name))
        if verdict == "timeout":
            raise SigninRefused("NOT READY: no sign-in to %s within %s; nothing was saved for %s" % (name, span(timeout_s), name))
        out = os.path.join(folder, "signed-in.json")
        session.storage_state(out)
        saved = state.read_state(out)
        if saved is None:
            raise SigninRefused("NOT READY: the browser reported saving %s's sign-in but wrote no file; nothing was saved" % name)
        return saved
    finally:
        _clear(waiting_path(browser_dir))
        _clear(done_path(browser_dir))
        if rpc is not None:
            proc.stop(rpc, os_name=os_name)
            rpc.release()
        shutil.rmtree(folder, ignore_errors=True)


def span(seconds):
    return "%d minutes" % (seconds / 60) if seconds >= 60 else "%d seconds" % seconds


def count_lines(saved):
    """`[line]`: the cookie count per domain, never a name or a value."""
    counts = state.summary(saved)
    return ["  %s: %d cookie%s" % (d, n, "" if n == 1 else "s") for d, n in sorted(counts.items(), key=lambda kv: str(kv[0]))]


def run_sites(sites, browser_dir, node_path, entry, say=print, environ=None, start=child_mod.start, stdin=None, timeout_s=WAIT_S,
              os_name=None, run=None, git=None, hint="python3 browser_signin.py --done"):
    """Sign in to each of `sites` and save. Returns `(saved state or None, [site that failed])`. A site that fails does not stop the others."""
    watch = StdinWatch(stdin)
    path = state.state_path(browser_dir)
    state.refuse_in_git_tree(path, git)
    acl.protect_dir(browser_dir, os_name, environ, run)
    failed, saved = [], state.read_state(path)
    for site in sites:
        try:
            got = sign_in_site(site, browser_dir, node_path, entry, watch, say, environ, start, timeout_s, os_name, run, git, hint)
            saved = state.merge(saved or state.EMPTY, [got])
            state.write_state(path, saved, os_name=os_name, environ=environ, run=run, git=git)
        except NotReady as exc:
            failed.append(site)
            say(str(exc))
            continue
        if signin.signed_in(saved, site):
            say("Saved %s's sign-in. Cookies now held:" % signin.name_of(site))
        else:
            failed.append(site)
            say("NOT READY: no cookie for %s was saved; run /jobsearch:browser-signin again and sign in before pressing Enter" % signin.name_of(site))
        for line in count_lines(saved):
            say(line)
    return saved, failed
