"""Lanes: several browsing agents at once, each in its own Playwright MCP child (design-jobsearch-harness-neutral.md section
4.4; criterion B5a of group jobsearch-0.103.0).

A LANE is one child started `--isolated` and seeded from the saved sign-in (`state.make_seed`), in its own folder
`~/.config/jobsearch/browser/lanes/<lane>/`. This module owns the lifecycle, not the page:

  limits      2 lanes by default, 4 at most. The setting is the variable `JOBSEARCH_BROWSER_LANES` in the server's environment
              (`lane_settings`), beside `JOBSEARCH_BROWSER_HEADLESS`; `JOBSEARCH_BROWSER_SITE_LANES` sets `site_lanes` (default: the
              lane limit), which caps the lanes using one site. A value that is not a whole number from 1 to 4 is never clamped: every
              call answers `NOT READY` naming the variable (dev 2688). A lane past the limit takes the place of a FREE one at once; when
              none is free it WAITS up to `wait` seconds (60 by default, as a site's slot does) for one, then is refused `NOT READY:
              jobsearch-browser runs at most <n> lanes; lane <x> waits`; a lane opening a full site waits the same way for its slot.
  free        `page_close` closes the page and marks the lane FREE (`set_free`): its browser keeps running and it gives up its site slots
              (dev 1272). The lane's next call takes the browser back (`open`). A free lane never holds another up: a lane that needs a
              place closes the one free longest, written back first, and takes it. A free lane is not taken back, but closed and started
              again, when something other than this server wrote the saved state since it started (the person signed in again): its
              browser still holds the old sign-in. One browser is never handed to a lane of ANOTHER name: the child's output folder, its
              seed and the write-back's `out.json` are the lane's own.
  release     a lane's browser is CLOSED `FREE_RELEASE_S` after its page was closed, or after `IDLE_RELEASE_S` with no call while a page is
              open (`idle`, from the proxy's tick), when its place is taken, when its child dies, or at shutdown (dev 2687). A lane being
              closed keeps its place until its tree is stopped, so a waiting lane never starts beside a child still stopping.
  lazy        a child starts on the lane's first call (`open`), so an idle session runs no browser.
  names       a lane name is one of the four browsing agents' names (`allowed`, given by the server) and, whatever `allowed`
              says, a plain `[a-z0-9-]` word, because it becomes a folder name: no path separator ever reaches the disk.
  write-back  every 2 minutes while a lane is open (`due`), and at close, `write_back` asks the child for its storage state into
              `<lane>/out.json` (the server's own call, never an agent's: `request`) and merges it THREE-WAY into the saved state
              (`state.write_back`: nothing is ever deleted). A lane that was signed out does not write back at all.
              `set_free` does not write back: the tick or the close does, at most `FREE_RELEASE_S` later.
  emptied     at close the lane folder is emptied (the seed holds the cookies), except an `out.json` that could not be merged yet:
              `open` merges that leftover first, so a lost write-back is late, not lost.

What the lane's tools do with a page (the refusal rule, the snapshot, the sign-in patterns) is the proxy's, not this module's.

Python 3.9+, standard library only. Thread-safe: one lock covers the table of open lanes, and is not held while a browser is written
back or stopped; each lane's own lock (`Lane.io`) keeps its write-back and its close apart.
"""

import os
import re
import shutil
import threading
import time

from browser_server import proc, state
from browser_server.notready import NotReady

DEFAULT_LANES = 2
MAX_LANES = 4
WRITEBACK_INTERVAL_S = 120.0
SITE_WAIT_S = 60.0
LANE_WAIT_S = SITE_WAIT_S   # a lane past the limit waits as long as a lane waits for a site's slot (design 4.4)
IDLE_RELEASE_S = 180.0      # 3 minutes with no call: longer than one model turn between an agent's two calls (UNDETERMINED, not measured)
FREE_RELEASE_S = 90.0       # no page open: 426 of 498 page opens came within 60 s of the lane's last close (public 363), so 90 s keeps those
LANES_SETTING = "JOBSEARCH_BROWSER_LANES"
SITE_LANES_SETTING = "JOBSEARCH_BROWSER_SITE_LANES"
OUT_FILE = "out.json"
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class LaneRefused(NotReady):
    """A lane name that is not one, a lane past the limit, or a site whose slot did not free in time."""


class LaneSettingRefused(NotReady):
    """`JOBSEARCH_BROWSER_LANES` or `JOBSEARCH_BROWSER_SITE_LANES` is set to something that is not a whole number from 1 to 4."""


def limit(configured=None):
    """The lane limit: the default when nothing is configured, otherwise the value itself, which must be a whole number from 1 to
    MAX_LANES. Anything else raises `ValueError`: a value outside the bounds is never clamped into them."""
    if configured is None:
        return DEFAULT_LANES
    if isinstance(configured, bool) or not isinstance(configured, int) or not 1 <= configured <= MAX_LANES:
        raise ValueError("a lane limit is a whole number from 1 to %d, not %r" % (MAX_LANES, configured))
    return configured


def read_setting(environ, name, default):
    """The whole number `environ[name]` holds, from 1 to MAX_LANES; `default` when it is unset or blank. Anything else raises
    `LaneSettingRefused` naming the variable, so a typo reads as a NOT READY and never as a choice the person did not make."""
    raw = str((environ or {}).get(name, "")).strip()
    if not raw:
        return default
    if not (raw.isdigit() and raw.isascii() and 1 <= int(raw) <= MAX_LANES):
        raise LaneSettingRefused("NOT READY: jobsearch-browser's setting %s is %r; set a whole number from 1 to %d, or remove it for "
                                 "the default (%s)" % (name, raw[:20], MAX_LANES, default))
    return int(raw)


def lane_settings(environ):
    """(lanes, site_lanes) from the server's environment: `JOBSEARCH_BROWSER_LANES` (default 2) and `JOBSEARCH_BROWSER_SITE_LANES`
    (default: the lane limit). Raises `LaneSettingRefused` for a value that is not a whole number from 1 to 4."""
    lanes_now = read_setting(environ, LANES_SETTING, DEFAULT_LANES)
    return lanes_now, read_setting(environ, SITE_LANES_SETTING, lanes_now)


def empty_folder(folder, keep=()):
    """Remove everything in `folder` except the names in `keep`; the folder itself stays. Returns the names removed."""
    gone = []
    if not os.path.isdir(folder):
        return gone
    for name in os.listdir(folder):
        if name in keep:
            continue
        full = os.path.join(folder, name)
        if os.path.isdir(full) and not os.path.islink(full):
            shutil.rmtree(full, ignore_errors=True)
        else:
            try:
                os.unlink(full)
            except OSError:
                continue
        gone.append(name)
    return gone


class SiteSlots:
    """At most `size` lanes per site; `acquire` waits for a slot and answers False when none freed in time."""

    def __init__(self, size):
        self.size, self.held, self.cond = size, {}, threading.Condition()

    def acquire(self, site, timeout=SITE_WAIT_S):
        with self.cond:
            if not self.cond.wait_for(lambda: self.held.get(site, 0) < self.size, timeout):
                return False
            self.held[site] = self.held.get(site, 0) + 1
            return True

    def release(self, site):
        with self.cond:
            self.held[site] = max(0, self.held.get(site, 0) - 1)
            self.cond.notify_all()


class Lane:
    """One open lane: its folder, seed, saved-state base, child and bookkeeping."""

    def __init__(self, name, folder, seed, seed_state, child, now):
        self.name, self.folder, self.seed, self.seed_state, self.child = name, folder, seed, seed_state, child
        self.opened = self.last_writeback = self.last_call = now
        self.signed_out, self.sites = False, set()
        self.free, self.writes_seen, self.io = False, 0, threading.Lock()


class LaneSet:
    """The open lanes of one server. `start` and `stop` are `proc.start` and `proc.stop` unless a test swaps them."""

    def __init__(self, browser_dir, allowed=None, configured_limit=None, site_lanes=None, start=proc.start, stop=proc.stop,
                 clock=time.monotonic, os_name=None, environ=None, run=None, git=None, wait=LANE_WAIT_S, idle_s=IDLE_RELEASE_S,
                 free_s=FREE_RELEASE_S):
        self.browser_dir, self.allowed = browser_dir, tuple(allowed) if allowed is not None else None
        self.limit = limit(configured_limit)
        self.slots = SiteSlots(self.limit if site_lanes is None else limit(site_lanes))
        self.start, self.stop, self.clock, self.wait, self.idle_s, self.free_s = start, stop, clock, wait, idle_s, free_s
        self.host = {"os_name": os_name, "environ": environ, "run": run, "git": git}
        self.lanes, self.lock = {}, threading.RLock()
        self.freed, self.closing = threading.Condition(self.lock), []   # `closing`: names of lanes taken out whose tree is not yet stopped
        self.stamp_lock, self.stamp, self.outside_writes = threading.Lock(), None, 0

    def folder(self, name):
        return state.lane_folder(self.browser_dir, name)

    def out_path(self, name):
        return os.path.join(self.folder(name), OUT_FILE)

    def check_name(self, name):
        """The lane name, or `LaneRefused`: none, unknown, or not a plain word."""
        if not isinstance(name, str) or not name:
            raise LaneRefused("NOT READY: jobsearch-browser needs a lane name on every call (one of: %s)" % ", ".join(self.allowed or ()))
        if (self.allowed is not None and name not in self.allowed) or not _NAME.match(name):
            raise LaneRefused("NOT READY: jobsearch-browser has no lane %r (lanes: %s)" % (name[:40], ", ".join(self.allowed or ())))
        return name

    def get(self, name):
        return self.lanes.get(name)

    def open(self, name, argv_for, wait=None, request=None, closed=None):
        """The running lane `name`, started now if it is not. `argv_for(seed, folder)` returns `(argv, env)` for the child.
        A lane whose child died is closed (its folder emptied) and started again. A lane past the limit closes the lane free longest and
        takes its place, or waits up to `wait` seconds (`self.wait` when None) for one, then is refused naming the limit. A lane closed on
        the way is written back with `request` first, and `closed(name, close()'s answer)` is told."""
        self.check_name(name)
        wait = max(0.0, self.wait if wait is None else wait)
        deadline = time.monotonic() + wait
        while True:
            with self.lock:
                lane = self.lanes.get(name)
                alive = lane is not None and lane.child.poll() is None
                if alive and not (lane.free and self.changed_outside(lane)):
                    lane.free = False
                    return lane
                if lane is None:
                    if not self.freed.wait_for(lambda: self._room(name) or self._longest_free(), max(0.0, deadline - time.monotonic())):
                        raise LaneRefused("NOT READY: jobsearch-browser runs at most %d lanes; lane %s waits (it waited %d s; a lane is released "
                                          "when its agent calls page_close, or after %d minutes with no call)" % (
                                              self.limit, name, round(wait), round(self.idle_s / 60)))
                    if self._room(name):
                        return self._start(name, argv_for)
                gone = self._take(name if lane is not None else self._longest_free())
            answer = self._finish(gone, request if lane is None or alive else None)   # the table is not locked: the other lanes go on
            if closed is not None:
                closed(gone.name, answer)

    def _room(self, name):
        """True when lane `name` may start now: a place is left, and its own last browser is not still being stopped."""
        return len(self.lanes) + len(self.closing) < self.limit and name not in self.closing

    def _longest_free(self):
        """The name of the lane free longest when every place is held, else None."""
        free = [lane for lane in self.lanes.values() if lane.free]
        if not free or len(self.lanes) + len(self.closing) < self.limit:
            return None
        return min(free, key=lambda lane: lane.last_call).name

    def _start(self, name, argv_for):
        self.recover(name)
        empty_folder(self.folder(name))
        self.changed_outside()   # the state as it stands is what this lane starts from
        writes_seen = self.outside_writes
        seed = state.make_seed(self.browser_dir, name, **self._host(("os_name", "environ", "run", "git")))
        argv, env = argv_for(seed, self.folder(name))
        child = self.start(argv, env=env, cwd=self.folder(name))
        lane = Lane(name, self.folder(name), seed, state.read_state(seed), child, self.clock())
        lane.writes_seen = writes_seen
        self.lanes[name] = lane
        return lane

    ensure = open   # the same method under a name `check_text_io.py` does not read as a file `.open(` (it cannot tell a LaneSet from a Path)

    def _host(self, keys):
        return {k: self.host[k] for k in keys}

    def claim_site(self, name, site, timeout=SITE_WAIT_S):
        """Hold a slot of `site` for lane `name` (once). Waits up to `timeout` seconds, then `LaneRefused`."""
        lane = self.lanes[name]
        if site in lane.sites:
            return
        if not self.slots.acquire(site, timeout):
            raise LaneRefused("NOT READY: jobsearch-browser lets %d lane(s) use %s at once; lane %s waited %d s for a slot" % (
                self.slots.size, site, name, timeout))
        lane.sites.add(site)

    def mark_signed_out(self, name):
        """The site signed this lane out: it stops writing back, so it cannot sign the others out."""
        with self.lock:
            if name in self.lanes:
                self.lanes[name].signed_out = True

    def _state_stamp(self):
        try:
            st = os.stat(state.state_path(self.browser_dir))
        except OSError:
            return None
        return st.st_mtime_ns, st.st_size, st.st_ino

    def changed_outside(self, lane=None):
        """Count a write of the saved state that was not this server's. With `lane`: True when one came after that lane started."""
        with self.stamp_lock:
            now = self._state_stamp()
            if now != self.stamp:
                self.stamp, self.outside_writes = now, self.outside_writes + 1
            return lane is not None and lane.writes_seen != self.outside_writes

    def _merge(self, base, held):
        """`state.write_back`, noted as this server's own write."""
        self.changed_outside()
        state.write_back(self.browser_dir, base, held, **self._host(("os_name", "environ", "run", "git")))
        with self.stamp_lock:
            self.stamp = self._state_stamp()

    def set_free(self, name):
        """Lane `name`'s page is closed and nobody uses its browser: it gives up its site slots, its folder keeps only what the running
        browser and a late write-back need, and a waiting lane may have its place at once."""
        with self.lock:
            lane = self.lanes.get(name)
            if lane is None:
                return
            self._give_up_sites(lane)
            empty_folder(lane.folder, keep=(os.path.basename(lane.seed), OUT_FILE))
            lane.free, lane.last_call = True, self.clock()
            self.freed.notify_all()

    def _give_up_sites(self, lane):
        while lane.sites:
            self.slots.release(lane.sites.pop())

    def touch(self, name):
        """A call on lane `name` just ran: its idle time starts again."""
        with self.lock:
            if name in self.lanes:
                self.lanes[name].last_call = self.clock()

    def idle(self):
        """Names of the lanes with no call for `idle_s` seconds, `free_s` for a free one: the proxy releases them (dev 2687, 1273)."""
        now = self.clock()
        with self.lock:
            return [n for n, lane in self.lanes.items() if now - lane.last_call >= (self.free_s if lane.free else self.idle_s)]

    def due(self):
        """Names of the open lanes whose write-back is 2 minutes old and which were not signed out."""
        now = self.clock()
        with self.lock:
            return [n for n, lane in self.lanes.items() if not lane.signed_out and now - lane.last_writeback >= WRITEBACK_INTERVAL_S]

    def write_back(self, name, request):
        """Ask the lane's child for its state into `out.json` (`request(out_path)` makes the file exist) and merge it into the
        saved state. Returns True when merged, False for a lane that is not open or was signed out. A merge that cannot
        happen (locked, refused) raises its `NotReady` and leaves `out.json` for `open` to recover."""
        with self.lock:
            lane = self.lanes.get(name)
        if lane is None:
            return False
        with lane.io:
            return self._write_back(lane, request) if self.lanes.get(name) is lane else False   # it may have been closed meanwhile

    def _write_back(self, lane, request):
        if lane.signed_out:
            return False
        out = self.out_path(lane.name)
        request(out)
        lane_state = state.read_state(out)
        if lane_state is not None:
            self._merge(lane.seed_state, lane_state)
        _unlink(out)
        lane.last_writeback = self.clock()
        return True

    def recover(self, name):
        """Merge an `out.json` an earlier close could not (merged against an empty base: everything the lane held was
        its own). Returns True when there was one and it merged; a leftover that still cannot merge stays."""
        out = self.out_path(name)
        if not os.path.exists(out):
            return False
        try:
            leftover = state.read_state(out)
            if leftover is not None:
                self._merge(state.EMPTY, leftover)
        except NotReady:
            return False
        _unlink(out)
        return True

    def close(self, name, request=None):
        """Write back (when `request` is given and the lane was not signed out), stop the child's whole tree, release its
        site slots and empty its folder. Returns {"merged": bool, "stopped": the word `proc.stop` gave}."""
        with self.lock:
            lane = self._take(name)
        return self._finish(lane, request) if lane is not None else {"merged": False, "stopped": "not open"}

    def _take(self, name):
        """Take lane `name` out of the table (None when it is not open). It keeps its place, in `closing`, until `_finish` ends."""
        lane = self.lanes.pop(name, None)
        if lane is not None:
            self.closing.append(name)
        return lane

    def _finish(self, lane, request):
        try:
            with lane.io:
                merged = False
                if request is not None:
                    try:
                        merged = self._write_back(lane, request)   # BEFORE the stop: the browser's own state goes with its context
                    except (NotReady, OSError, ValueError):
                        merged = False   # out.json, if the child wrote it, stays for `open` to merge later
                stopped = self.stop(lane.child)
                self._give_up_sites(lane)
                empty_folder(lane.folder, keep=() if merged or not os.path.exists(self.out_path(lane.name)) else (OUT_FILE,))
        finally:
            with self.lock:
                self.closing.remove(lane.name)
                self.freed.notify_all()
        return {"merged": merged, "stopped": stopped}

    def close_all(self, request=None):
        """Close every open lane: {name: close()'s answer}."""
        return {name: self.close(name, request) for name in list(self.lanes)}


def _unlink(path):
    try:
        os.unlink(path)
    except OSError:
        pass
