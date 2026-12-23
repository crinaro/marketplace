"""`jobsearch_core.py --notices`: the one SessionStart hook that remains for jobsearch-core's start-up work (docs/design-jobsearch-harness-neutral.md sections 3.1 and 6.1, B2.1; dev 1237).

`journal.py --fired`, the profile half of `migrate.py`, `drift_guard.py` and `ensure_connectors.py` now run on jobsearch-core's start-up thread, so their hook entries are gone. SessionStart
stdout is the only channel that puts a line in the model's context at the start of a session (DOCUMENTED), so this hook waits up to `WAIT` seconds for core's outcome file
(`core_status.json`, core_server/status_file.py) and prints the person-facing lines from it.

WHAT IT NEVER DOES: run a start-up job itself. A hook that fell back to running the migration when the server was slow would race the server for the same profile (a migration run twice), so
a server that did not report is SAID, never worked around: the jobs that did not run are named in the line, and the next session offers them again.

THE FIVE WAYS THE FILE CAN BE, each of which prints something unless the whole start-up was done and had nothing to say:
  finished  this session's file, every job ended: its lines, plus one `NOT CHECKED` line per job that could not look. Nothing to say prints nothing.
  running   this session's file, still on a job after `WAIT` seconds: what it has, then `NOT CHECKED` naming what is still to run.
  died      this session's file, unfinished, and silent for `DIED_AFTER` seconds: what it has, then `NOT READY` naming the jobs that never ran.
  earlier   a file of ANOTHER session (a different `session_id`; or, when either side has none, a `started` older than this hook's start by more than `EARLIER_SLACK`): its lines are NEVER
            printed as this session's. It is read as no report.
  absent    no file, or one that is not an outcome document: the server never started, or never got as far as writing. `NOT READY`, with the Windows words when this is Windows.

Exit status is 0 on every path (a SessionStart hook never blocks a session); a crash of this hook prints one `NOT CHECKED` line instead of nothing.

Capability module: standard library, `core_server.status_file` and `core_server.jobs` (for where the profile is). Python 3.9+."""

import calendar
import json
import os
import sys
import time

from core_server import jobs, status_file

WAIT = 10.0                     # seconds to wait for the outcome (design section 6.1)
POLL = 0.25
EARLIER_SLACK = 120             # a server may start this long before the hook and still be this session's
DIED_AFTER = 180                # an unfinished file silent this long is a server that died (a job may legitimately hold for 90 s)
NOT_RUN = "the session-start record, the profile's migrations, the rulebook check and the connector install"
JOB_WORDS = (("stamp", "the profile's version stamp"), ("journal_fired", "the session-start record"), ("migrate", "the profile's migrations"),
             ("drift_guard", "the rulebook check"), ("connectors", "the connector install"))


def epoch_of(text):
    """Seconds since the epoch of a `...Z` time as `status_file` writes it, or None."""
    try:
        return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None


def verdict(doc, now, hook_started, session_id):
    """`absent`, `earlier`, `died`, `running` or `finished` for the parsed file (None when there is none) and this session."""
    if doc is None:
        return "absent"
    theirs = str(doc.get("session_id") or "")
    if session_id and theirs:
        if session_id != theirs:
            return "earlier"
    else:
        started = epoch_of(doc.get("started"))
        if started is None or started < hook_started - EARLIER_SLACK:
            return "earlier"
    if doc.get("finished") is True:
        return "finished"
    at = epoch_of(doc.get("at"))
    return "died" if at is None or now - at > DIED_AFTER else "running"


def collect(path, session_id, hook_started, wait=WAIT, poll=POLL, clock=time.time, sleep=time.sleep):
    """`(kind, doc)` once this session's file is `finished`, else after `wait` seconds with whatever it is by then (a server still starting may yet overwrite an older file)."""
    deadline = clock() + wait
    while True:
        doc, _why = status_file.read(path)
        kind = verdict(doc, clock(), hook_started, session_id)
        if kind == "finished" or clock() >= deadline:
            return kind, doc
        sleep(poll)


def _words(names):
    return ", ".join(w for n, w in JOB_WORDS if n in names)


def not_started_line(path, doc, windows):
    base = ("NOT READY: jobsearch-core did not start. On Windows it needs Python 3.9+ from the Python install manager (python3 on PATH) and Git for Windows; after installing either, restart the Claude app"
            if windows else "NOT READY: jobsearch-core did not report within %d s of the session start (no current %s), so it did not start or died first" % (WAIT, status_file.NAME))
    older = " The last report on file (%s) is from an earlier session." % doc.get("at") if doc else ""
    return "%s.%s It did not run this session: %s. Restart Claude Code; if this repeats, run /jobsearch:doctor." % (base.rstrip("."), older, NOT_RUN)


def render(kind, doc, path, windows=None):
    """The lines to print, a list; empty when the start-up finished and had nothing to say. Pure."""
    windows = (os.name == "nt") if windows is None else windows
    if kind in ("absent", "earlier"):
        return [not_started_line(path, doc if kind == "earlier" else None, windows)]
    lines = status_file.lines_of(doc)
    for name, job in doc["jobs"].items():
        if job.get("state") == "not_checked":
            lines.append("NOT CHECKED: jobsearch-core could not check %s: %s" % (name, job.get("detail")))
    if kind == "finished":
        return lines
    missing = [n for n, _w in JOB_WORDS if n not in doc["jobs"]]
    if kind == "running":
        return lines + ["NOT CHECKED: jobsearch-core had not finished its start-up after %d s; still to run: %s. Its `status` tool gives the rest once it has."
                        % (WAIT, _words(missing) or "its machine checks")]
    return lines + ["NOT READY: jobsearch-core stopped part way through its start-up (last report %s). It did not run this session: %s. Restart Claude Code; if this repeats, run /jobsearch:doctor."
                    % (doc.get("at"), _words(missing) or "its machine checks")]


def emit(lines, out):
    """One JSON object, the only shape Claude Code reads a `systemMessage` from: the lines shown to the person, and the same lines carried as context for the model."""
    if lines:
        out.write(json.dumps({"systemMessage": " ".join(lines), "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}}, ensure_ascii=False) + "\n")


def session_id_of(stdin):
    """The `session_id` of the hook payload on stdin, or "" (no payload, a terminal, or not JSON)."""
    try:
        if stdin is None or stdin.isatty():
            return ""
        doc = json.loads(stdin.read() or "{}")
        return str(doc.get("session_id") or "") if isinstance(doc, dict) else ""
    except (OSError, ValueError):
        return ""


def main(stdin=None, out=None, wait=WAIT, clock=time.time, sleep=time.sleep, windows=None, state_dir=None):
    """Run the hook; always 0. `state_dir` is a test seam: it is otherwise where jobsearch-core writes (`jobs.detect_profile`)."""
    out = sys.stdout if out is None else out
    try:
        hook_started = clock()
        session = session_id_of(sys.stdin if stdin is None else stdin)
        path = status_file.path_for(state_dir or jobs.detect_profile()[1])
        kind, doc = collect(path, session, hook_started, wait=wait, clock=clock, sleep=sleep)
        emit(render(kind, doc, path, windows), out)
    except Exception as exc:                                                # noqa: BLE001 - a SessionStart hook never blocks, and never goes quiet about itself
        emit(["NOT CHECKED: jobsearch_core.py --notices failed (%s: %s); jobsearch-core's start-up outcome was not read" % (type(exc).__name__, exc)], out)
    return 0
