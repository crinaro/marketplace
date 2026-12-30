"""What jobsearch-browser does with one tool call (design-jobsearch-harness-neutral.md section 4.1, 4.3, 4.4, 4.5; criterion B5b of group
jobsearch-0.103.0). The protocol loop is `server.py`; this is everything behind `tools/call`.

THE ORDER OF A CALL, and why it is this order:
  1. a tool that is not on the allowlist is refused BY NAME, whatever else is true (no lane, no Node needed to say no);
  2. the `lane` must be one of the four browsing agents' names (`lanes.check_name`);
  3. READINESS: Node 20+, the pinned runtime and the saved sign-in. Any missing one answers its own `NOT READY` line; the tools stay
     listed (an empty catalog is never the signal). Nothing starts a browser before this passes;
  4. the refusal rule (`refusals.decide`) against the lane's last snapshot: a refusal is an `isError` result naming why, logged with no
     page text, and it NEVER reaches Playwright;
  5. a call that opens LinkedIn or Indeed needs a saved sign-in for that site, else `NOT READY: not signed in to <site>`; other sites work;
  6. only now does the lane start (lazily, `lanes.open`) and the call go to its child, as `capabilities.forward` builds it;
  7. the result is read: a snapshot is taken into the lane's ref map (and swapped inline for the agent), a result showing a site's
     sign-in page becomes `NOT READY: signed out of <site>`, never the sign-in page as if it were content, and that lane stops
     writing back so it cannot sign the others out.

Calls to ONE lane run one at a time (a page is one thing); calls to different lanes run together. Every 2 minutes (`tick`) an open lane
writes its refreshed sign-in back, merged three-way into the saved state (`lanes.LaneSet`); at shutdown every lane does, then its
whole process tree is stopped (`proc.stop`).

CLOSING A PAGE (dev 2687, 1273): `page_close` closes the PAGE (`close_page`) and leaves the lane's browser running and FREE, so the next
page opens in it and no saved site is replayed; a lane that needs a place takes a free one's at once (`lanes.py`, "free"). It is not
Playwright's `browser_close`: in the pinned 0.0.87 (playwright-core 1.66.0-alpha-2026-12-10, READ in `lib/coreBundle.js`) that tool ends
the whole browser (`setClose` -> `BrowserBackend.dispose` -> `browserContext.close()`, `closeBrowser`), and with it the isolated session's
sign-in. `browser_tabs` with `action: close` closes one tab (`Context.closeTab` -> `page.close()`), history, dialogs and all, and the
context stays; the next navigation makes a new tab (`ensureTab`). So the proxy closes tabs until none is left (`close_tabs`; a page may
have opened others), drops the lane's ref map and empties its folder of snapshots. Whatever does not end in "No open tabs" (an error, a
page that hangs, more tabs than `MAX_TABS`), and a lane that was signed out, is RELEASED instead: its browser is closed.

RELEASE: the close sequence of section W.7 (`release`): the proxy's own write-back FIRST, then `browser_close`, then the whole tree. The
order matters: Playwright MCP's isolated session loses its storage state when the browser closes (DOCUMENTED, its README "Isolated"), so a
write-back after the close would save the seed back, not the refresh. `tick` releases a free lane after `lanes.FREE_RELEASE_S`, one with a
page open after `lanes.IDLE_RELEASE_S` with no call, and writes an open lane back every 2 minutes, free or not. A lane past the limit
waits for a free one; its waits (a lane, a site's slot) take at most half of `call_timeout`, and the forwarded call keeps the rest, so
no tool call outlasts `call_timeout` waiting.

THE LANE SETTING (dev 2688): `JOBSEARCH_BROWSER_LANES` (1 to 4, default 2) and `JOBSEARCH_BROWSER_SITE_LANES` (1 to 4, default the lane
limit) in the server's environment, read once at start (`lanes.lane_settings`). A value that is not a whole number from 1 to 4 is the
first readiness problem: every call answers its NOT READY line naming the variable, and no browser starts.

HEADLESS (dev 1273): a browsing lane shows NO window, on every OS, unless the person asked for one with `JOBSEARCH_BROWSER_HEADLESS=0`
(`headless_default`). A window cannot depend on "is a person there": a scheduled run of the desktop app on macOS starts this server with
nothing in its environment that says so (MEASURED, public 362). Signing in is the other way round: it always shows its window
(`signin_flow.py`) and refuses only on a real sign that nobody is at the screen (`nobody_there`: `CLAUDE_CODE_SESSION_ATTENDED` false,
which is UNDOCUMENTED and used as a hint only; `CI`; no display on Linux). `JOBSEARCH_BROWSER_HEADLESS` says nothing about that.

Python 3.9+, standard library only. Every collaborator is a parameter, so a test drives it with fake children and a scratch folder.
"""

import os
import re
import sys
import threading
import time

from browser_server import capabilities, child, decision_log, hosts, lanes, node, page_scripts, proc, refusals, signin, snapshot, state, statusfile
from browser_server.notready import NotReady

CALL_TIMEOUT_S = child.CALL_TIMEOUT_S
STATUS_EVERY_S = 30.0
STATE_TIMEOUT_S = 30.0   # the proxy's own write-back call
CLOSE_TIMEOUT_S = 5.0    # the `browser_close` that precedes a stop
MAX_TABS = 20            # tabs `page_close` closes before it gives up and closes the browser
_TAB_ROW = re.compile(r"^- \d+:", re.MULTILINE)                  # `renderTabsMarkdown`: one row for each tab still open
_NO_TABS = re.compile(r"^No open tabs\b", re.MULTILINE)          # and its one line when none is
TRUTHY = ("1", "true", "yes", "on")
FALSY = ("0", "false", "no", "off")


def headless_default(environ=None):
    """True unless the person asked to see the browsing windows: `JOBSEARCH_BROWSER_HEADLESS` set to 0, false, no or off."""
    env = os.environ if environ is None else environ
    return str(env.get("JOBSEARCH_BROWSER_HEADLESS", "")).strip().lower() not in FALSY


def nobody_there(environ=None, platform=None):
    """True on a real sign that no person can see a window (see the module docstring). Only signing in asks: browsing needs nobody."""
    env = os.environ if environ is None else environ
    attended = env.get("CLAUDE_CODE_SESSION_ATTENDED")
    if attended is not None and str(attended).strip().lower() in FALSY:
        return True
    if str(env.get("CI", "")).strip().lower() in TRUTHY:
        return True
    return (platform or sys.platform).startswith("linux") and not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


class Ticket:
    """A place in a lane's queue, taken when the call ARRIVED: `with ticket:` waits for every earlier call of the lane to finish."""

    def __init__(self, before, mine):
        self.before, self.mine = before, mine

    def __enter__(self):
        if self.before is not None:
            self.before.wait()
        return self

    def __exit__(self, *exc):
        self.mine.set()
        return False


def text_result(text, error=True):
    return [{"type": "text", "text": text}], error


class Proxy:
    def __init__(self, browser_dir=None, runtime=None, channels=None, log=None, node_check=None, start=None, stop=None, clock=time.time,
                 environ=None, headless=None, site_wait=lanes.SITE_WAIT_S, call_timeout=CALL_TIMEOUT_S, monotonic=time.monotonic, **lane_kw):
        self.dir = browser_dir or node.browser_dir()
        self.runtime, self.clock, self.site_wait, self.call_timeout, self.monotonic = runtime, clock, site_wait, call_timeout, monotonic
        self.state_timeout, self.close_timeout = STATE_TIMEOUT_S, CLOSE_TIMEOUT_S
        self.environ = dict(os.environ if environ is None else environ)
        self.channels = channels or hosts.load
        self.log = log or decision_log.DecisionLog()
        self.node_check = node_check or (lambda: node.check_node(self.environ, runtime=runtime))
        self.node_path = None
        self.headless = headless_default(self.environ) if headless is None else headless
        self.start_fn, self.children = start or child.start, {}
        self.setting_problem = None
        if "configured_limit" not in lane_kw and "site_lanes" not in lane_kw:   # a caller that names the limits (a test) is not overridden
            try:
                lane_kw["configured_limit"], lane_kw["site_lanes"] = lanes.lane_settings(self.environ)
            except lanes.LaneSettingRefused as exc:
                self.setting_problem = exc   # the defaults run the lane table; every call answers this line first
        self.lanes = lanes.LaneSet(self.dir, allowed=capabilities.LANES, start=self.start_child, stop=stop or self.stop_lane,
                                   clock=monotonic, **lane_kw)
        self.status = statusfile.StatusFile(self.dir, [s for s, _ in signin.SITES], clock)
        self.marks = {s: statusfile.epoch(self.status.prior_at) or 0 for s, _ in signin.SITES if self.status.was_signed_out(s)}
        self.maps, self.locks, self.guard, self.tails = {}, {}, threading.Lock(), {}
        self.last_status = 0.0

    # ---- readiness -----------------------------------------------------------------------------------------------------
    def readiness(self):
        """The `NotReady` for a lane setting out of bounds, then each of Node, the runtime and the saved sign-in that is missing."""
        problems = [self.setting_problem] if self.setting_problem is not None else []
        if self.node_path is None:
            try:
                self.node_path = self.node_check()
            except NotReady as exc:
                problems.append(exc)
        try:
            node.entry_file(self.runtime)
        except NotReady as exc:
            problems.append(exc)
        try:
            if state.read_state(state.state_path(self.dir)) is None:
                problems.append(state.StateRefused("NOT READY: jobsearch has no saved browser sign-in; run /jobsearch:browser-signin"))
        except NotReady as exc:
            problems.append(exc)
        return problems

    def refresh_status(self, force=False):
        """Write status.json for the readiness and the sites as they stand now (only when it changed)."""
        if not force and self.clock() - self.last_status < STATUS_EVERY_S:
            return False
        self.last_status = self.clock()
        lines = [str(p) for p in self.readiness()]
        try:
            saved = state.read_state(state.state_path(self.dir))
        except NotReady:
            saved = None
        signed = {site: bool(saved) and self.site_ok(site, saved) for site, _ in signin.SITES}
        return self.status.write(lines, signed)

    def site_ok(self, site, saved):
        """The saved state holds a sign-in for `site` and no result has shown it signed out since the state last changed."""
        mark = self.marks.get(site)
        if mark is not None:
            try:
                fresh = os.path.getmtime(state.state_path(self.dir)) > mark
            except OSError:
                fresh = False
            if not fresh:
                return False
            self.marks.pop(site, None)
        return signin.signed_in(saved, site, self.clock)

    # ---- lanes ---------------------------------------------------------------------------------------------------------------
    def arrive(self, args):
        """Take the place of a call that has just arrived in its lane's queue (called by the one reader thread, so in arrival order).
        Calls of one lane then run in the order they were made, which a parallel pair of tool calls from one agent depends on."""
        lane = args.get("lane") if isinstance(args, dict) and isinstance(args.get("lane"), str) else ""
        with self.guard:
            before, mine = self.tails.get(lane), threading.Event()
            self.tails[lane] = mine
        return Ticket(before, mine)

    def call_lock(self, name):
        with self.guard:
            return self.locks.setdefault(name, threading.Lock())

    def refmap(self, name, lane=None):
        """The lane's ref map; a lane that was restarted has a new, empty one."""
        with self.guard:
            held = self.maps.get(name)
            if held is None or (lane is not None and held[0] is not lane):
                held = self.maps[name] = (lane, snapshot.RefMap())
            return held[1]

    def argv_for(self, seed, folder):
        return node.child_argv(self.node_path, node.entry_file(self.runtime), seed, folder, headless=self.headless), dict(self.environ)

    def start_child(self, argv, env=None, cwd=None):
        """Start a lane's child and remember it by its lane folder: `LaneSet.close` takes a lane out of its table BEFORE it writes
        back, so the write-back finds the child here."""
        lane_child = self.start_fn(argv, env=env, cwd=cwd)
        self.children[os.path.basename(os.path.normpath(cwd))] = lane_child
        return lane_child

    def stop_lane(self, lane_child):
        """The close sequence of section W.7: `browser_close`, then the whole tree (`proc.stop`: stdin, a grace, the group or taskkill)."""
        try:
            lane_child.call_tool("browser_close", {}, self.close_timeout)
        except (NotReady, AttributeError):
            pass
        try:
            return proc.stop(lane_child)
        finally:
            if hasattr(lane_child, "release"):
                lane_child.release()
            for name in [n for n, c in self.children.items() if c is lane_child]:
                self.children.pop(name, None)

    def request_state(self, out):
        """The proxy's OWN `browser_storage_state` into `out` (`<lane folder>/out.json`): never reachable by an agent."""
        lane_child = self.children.get(os.path.basename(os.path.dirname(out)))
        if lane_child is None:
            raise NotReady("NOT READY: jobsearch-browser has no open lane for %s" % out)
        result = lane_child.call_tool("browser_storage_state", {"filename": out}, self.state_timeout)
        if result.get("isError"):
            raise NotReady("NOT READY: jobsearch-browser's browser could not save its sign-in")

    def close_page(self, name, tool, args):
        """`page_close`: close every tab of lane `name` with `tool` and `args` (Playwright's own tab close) and leave its browser free for
        the next page, with nothing of this one kept. A lane that was signed out, or whose tabs did not all close, is released."""
        lane = self.lanes.get(name)
        if lane is None or lane.free:
            return text_result("Closed: lane %s had no page open." % name, error=False)
        if lane.signed_out or not self.close_tabs(lane.child, tool, args):
            return self.release(name)
        with self.guard:
            self.maps.pop(name, None)
        self.lanes.set_free(name)
        self.log.record(kind="lane", lane=name, verdict="free", code="page_close")
        return text_result("Closed: lane %s's page is closed. Its browser stays ready for the next page_open, and closes by itself, its "
                           "sign-in saved, after %d seconds with no call." % (name, self.lanes.free_s), error=False)

    def close_tabs(self, lane_child, tool, args):
        """True when the child says no tab is open any more. Never raises: False means the browser cannot be left running."""
        for _ in range(MAX_TABS):
            try:
                result = lane_child.call_tool(tool, args, self.close_timeout)
            except NotReady:
                return False
            said = "\n".join(snapshot.texts(result))
            if result.get("isError"):
                return False
            if not _TAB_ROW.search(said):
                return bool(_NO_TABS.search(said))
        return False

    def note_close(self, name, closed, why):
        self.log.record(kind="writeback", lane=name, verdict="merged" if closed.get("merged") else "not-merged", code=why)

    def release(self, name, why="page_close"):
        """Release lane `name` with the close sequence of section W.7 (`LaneSet.close`: the write-back, then `stop_lane`'s
        `browser_close` and the whole tree). An answer, never an error: the page is closed."""
        if self.lanes.get(name) is None:
            return text_result("Closed: lane %s had no page open." % name, error=False)
        closed = self.lanes.close(name, self.request_state)
        self.note_close(name, closed, why)
        saved = ("its refreshed sign-in is saved" if closed.get("merged") else
                 "nothing was saved now (a lane signed out never saves; one that could not is saved at its next start)")
        return text_result("Closed: lane %s's browser is stopped and %s; the next page_open starts it again." % (name, saved), error=False)

    def release_idle(self):
        """Release every lane `LaneSet.idle` names; a lane whose call is running is not idle. Never raises."""
        for name in self.lanes.idle():
            lock = self.call_lock(name)
            if not lock.acquire(blocking=False):
                continue
            try:
                if name in self.lanes.idle():
                    self.release(name, "idle")
            except Exception as exc:   # noqa: BLE001 - a failed release leaves out.json for the next open, like a failed write-back
                self.log.record(kind="writeback", lane=name, verdict="failed", code=type(exc).__name__)
            finally:
                lock.release()

    def tick(self):
        """Periodic work: release the idle lanes, write back every lane that is due, refresh status.json. Never raises."""
        self.release_idle()
        for name in self.lanes.due():
            try:
                with self.call_lock(name):
                    self.lanes.write_back(name, self.request_state)
            except Exception as exc:   # noqa: BLE001 - a failed write-back is late, not lost: out.json stays for the next open
                self.log.record(kind="writeback", lane=name, verdict="failed", code=type(exc).__name__)
        try:
            self.refresh_status()
        except (OSError, NotReady):
            pass

    def shutdown(self):
        """Write every open lane back, then stop every lane's whole process tree. Never raises."""
        for name in list(self.lanes.lanes):
            lock = self.call_lock(name)
            held = lock.acquire(timeout=5.0)
            try:
                closed = self.lanes.close(name, self.request_state)
                self.log.record(kind="writeback", lane=name, verdict="merged" if closed.get("merged") else "not-merged")
            except Exception as exc:   # noqa: BLE001
                self.log.record(kind="writeback", lane=name, verdict="failed", code=type(exc).__name__)
            finally:
                if held:
                    lock.release()

    # ---- one call ------------------------------------------------------------------------------------------------------------
    def call(self, tool, args):
        """(content parts, isError) for one `tools/call`. Never raises."""
        args = args if isinstance(args, dict) else {}
        lane = args.get("lane") if isinstance(args.get("lane"), str) else ""
        rest = {k: v for k, v in args.items() if k != "lane"}
        try:
            if tool not in capabilities.CAPABILITIES:
                return self.refused(lane, tool, refusals.decide(tool, rest, {}, ()))
            self.lanes.check_name(lane)
            problems = self.readiness()
            if problems:
                self.refresh_status(force=True)
                raise problems[0]
            with self.call_lock(lane):   # one lane's calls are judged and run one at a time, each against the page the last one left
                return self.judge_and_forward(lane, tool, rest)
        except NotReady as exc:
            self.log.record(lane=lane, tool=str(tool)[:40], verdict="not-ready", code=type(exc).__name__)
            return text_result(str(exc))
        except Exception as exc:   # noqa: BLE001 - a call always answers: an agent waiting on a dead thread reads silence as "no result"
            self.log.record(lane=lane, tool=str(tool)[:40], verdict="error", code=type(exc).__name__)
            return text_result("ERROR (jobsearch-browser %s): %s: %s" % (tool, type(exc).__name__, str(exc)[:160]))

    def refused(self, lane, tool, decision):
        self.log.record(lane=lane, tool=str(tool)[:40], verdict="refuse", code=decision.code, ref=decision.ref, role=decision.role, host=decision.host)
        return text_result("REFUSED by jobsearch-browser: %s" % decision.why)

    def judge_and_forward(self, lane_name, tool, rest):
        """Steps 4 to 7 of the order above, for one lane, holding its call lock."""
        open_lane = self.lanes.get(lane_name)
        live = open_lane is not None and open_lane.child.poll() is None
        refs = self.refmap(lane_name, open_lane) if live else snapshot.RefMap()   # a lane not running has judged no page
        decision = refusals.decide(tool, rest, refs.refs, self.channels, refs.url)
        if decision.verdict == refusals.REFUSE:
            return self.refused(lane_name, tool, decision)
        site = signin.site_of(refusals.normalize_url(rest.get("url"))) if tool in ("page_open", "tabs") and rest.get("url") else None
        if site and not self.site_ok(site, state.read_state(state.state_path(self.dir))):
            raise NotReady(signin.not_signed_in_line(site))
        self.log.record(lane=lane_name, tool=tool, verdict="allow", ref=decision.ref, role=decision.role, host=decision.host,
                        script=rest.get("script") if tool == "page_script" else None)
        if tool == "page_find":   # the answer repeats the query above its matches: kept to one line, a query writes no snapshot line
            rest = {k: " ".join(v.splitlines()) if isinstance(v, str) else v for k, v in rest.items()}
        pw_tool, pw_args = capabilities.forward(tool, rest if "url" not in rest else dict(rest, url=refusals.normalize_url(rest["url"])))
        if tool == "page_close":
            return self.close_page(lane_name, pw_tool, pw_args)
        started, waits = self.monotonic(), self.call_timeout / 2.0   # the waits share half the call's time; the call keeps the rest
        lane = self.lanes.ensure(lane_name, self.argv_for, wait=min(self.lanes.wait, waits), request=self.request_state,
                                 closed=lambda name, answer: self.note_close(name, answer, "place-taken" if name != lane_name else "restarted"))
        if site:
            self.lanes.claim_site(lane_name, site, max(0.0, min(self.site_wait, started + waits - self.monotonic())))
        refs = self.refmap(lane_name, lane)
        try:
            result = lane.child.call_tool(pw_tool, pw_args, max(waits, self.call_timeout - (self.monotonic() - started)))
        except child.ChildGone:
            self.lanes.close(lane_name)
            raise
        finally:
            self.lanes.touch(lane_name)
        return self.read_result(lane, tool, refs, result)

    def read_result(self, lane, tool, refs, result):
        """Take a child's result into the lane's refs and answer. A result on a sign-in page is NOT READY, not content.
        A `page_script` result is a VERDICT, not a page: it is neither a snapshot nor a sign-in check (the scripts judge the account signals
        themselves), so it takes no part in the lane's refs and is answered as the value alone (`page_scripts.unwrap`)."""
        if tool == "page_script":
            shown = [page_scripts.unwrap(t) for t in snapshot.texts(result)]
            return [{"type": "text", "text": t} for t in shown], bool((result or {}).get("isError"))
        before = (refs.snapshots, refs.markers, refs.missed)
        parts, shown = [], []
        for part in (result or {}).get("content") or []:
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                shown.append(part["text"])
                part = {"type": "text", "text": refs.absorb(tool, part["text"], lane.folder)}
            parts.append(part)
        if refs.snapshots != before[0]:
            self.log.record(kind="snapshot", lane=lane.name, markers=refs.markers - before[1], refs=(refs.markers - before[1]) - (refs.missed - before[2]),
                            missed=refs.missed - before[2])
        out = signin.signed_out("\n".join(shown))
        if out:
            self.lanes.mark_signed_out(lane.name)
            self.marks[out] = self.clock()
            self.log.record(kind="signed-out", lane=lane.name, tool=tool, site=out)
            self.refresh_status(force=True)
            return text_result(signin.signed_out_line(out))
        failed = bool((result or {}).get("isError"))
        used = signin.site_of(refs.url) if refs.url and not failed else None
        if used and self.status.good_use(used):
            self.refresh_status(force=True)
        return parts, failed
