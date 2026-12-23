"""`core_status.json`: what each start-up job did (docs/design-jobsearch-harness-neutral.md section 3.1, B1; dev 1237).

WHERE. `<profile>/.jobsearch/core_status.json` when a genuine profile is bound; with none (or a disposable one), `~/.config/jobsearch/core_status.json`. The home is whatever
`os.path.expanduser("~")` returns, as everywhere (design W.1).

SHAPE (schema 1), rewritten whole and atomically after EVERY job, so a reader that looks mid-way sees a true partial and never a torn file:
    {"schema": 1, "started": iso, "at": iso, "pid": n, "session_id": "<the harness's session id, or empty>", "finished": bool, "engine_version": "x.y.z", "harness": "claude-code",
     "profile": "<path>" | null,
     "jobs": {"<name>": {"state": "done|pending|refused|not_ready|skipped|not_checked", "detail": "one sentence", "lines": ["person-facing line", ...]}}}

`finished` is false until the last job ends. A reader (`--notices`, core_server/notices.py) treats a file whose `finished` is false AND whose `at` is old as a server that died, a file of an
earlier session (a different `session_id`, or, when either side has none, a `started` older than the hook's own start) as no report, and a missing file as a server that never started: all
three are NOT READY, never silence.

STATES. `done` ran and succeeded; `pending` ran and will be offered again (a migration that could not finish); `refused` ran and declined on purpose (the pin gate); `not_ready` a
check found the machine or the profile unfit (its `lines` say how to fix it); `skipped` did not run, and `detail` says why; `not_checked` could not look (its reason is the detail).

Capability module: standard library and `_atomic`. Python 3.9+."""

import datetime
import json
import os
import threading

import _atomic

NAME = "core_status.json"
SCHEMA = 1
STATES = ("done", "pending", "refused", "not_ready", "skipped", "not_checked")


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def home_state_dir(home=None):
    return os.path.join(home or os.path.expanduser("~"), ".config", "jobsearch")


def path_for(state_dir):
    return os.path.join(state_dir, NAME)


class Outcomes(object):
    """The document being built by the start-up thread and read by `status`; every method takes the one lock."""

    def __init__(self, state_dir, engine_version, harness, profile, clock=now_iso, pid=None, session_id=""):
        self._lock = threading.Lock()
        self.path = path_for(state_dir)
        self._clock = clock
        started = clock()
        self._doc = {"schema": SCHEMA, "started": started, "at": started, "pid": os.getpid() if pid is None else pid, "session_id": str(session_id or ""), "finished": False,
                     "engine_version": engine_version, "harness": harness, "profile": profile, "jobs": {}}
        self.write_error = None

    def record(self, job, state, detail, lines=()):
        """Record one job's outcome and write the file. A write that fails is kept in `write_error` (the server must never die of it) and `status` says so."""
        if state not in STATES:
            raise ValueError("unknown outcome state %r" % (state,))
        with self._lock:
            self._doc["jobs"][job] = {"state": state, "detail": str(detail), "lines": [str(x) for x in lines]}
            self._flush()

    def finish(self):
        with self._lock:
            self._doc["finished"] = True
            self._flush()

    def _flush(self):
        self._doc["at"] = self._clock()
        try:
            _atomic.write_json(self.path, self._doc)
            self.write_error = None
        except OSError as exc:
            self.write_error = "%s: %s" % (type(exc).__name__, exc)

    def snapshot(self):
        with self._lock:
            return json.loads(json.dumps(self._doc))


def read(path):
    """`(doc, why)`: the parsed file, or `(None, reason)` when it is absent or not a schema-1 outcome document. Never raises."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return None, "absent"
    except (OSError, ValueError) as exc:
        return None, "unreadable (%s)" % type(exc).__name__
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or not isinstance(doc.get("jobs"), dict):
        return None, "not a schema %d outcome document" % SCHEMA
    return doc, None


def lines_of(doc):
    """Every person-facing line of every job, in job order, without repeats."""
    out = []
    for name in doc.get("jobs", {}):
        for line in doc["jobs"][name].get("lines") or []:
            if line not in out:
                out.append(line)
    return out
