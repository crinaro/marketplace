"""research_record: a play's research step records its attempt, and a search nobody recorded is said, never silent (jobsearch 0.96.0
final review F1, dev 784; design 2N.1, ADR-031 B4).

THE GAP THIS CLOSES. The reordered plays (CF-1) hold `apply` (referral-first) and `verify-open` (recruiter-direct) behind a search
window that `search_window.py` derives from the role's `research_log` entries naming the class searched for (`find: insider` or
`find: recruiter`). An entry without `find` is not an attempt, so a run that logs `{"date", "note"}` alone leaves the window closed
forever and the role on its research step. So:

  * every surface that shows a research step names its class and prints the one command that records the attempt
    (`command()`): `record.py append <opp> research_log '{"date":"<as_of>","note":"<what was searched>","find":"<class>",
    "result":"found|none"}'`;
  * a research step whose window has not opened (no entry naming its class since the plan was assigned) carries a WAITING line
    (`waiting_line()`), in `plays.py --brief`, `--late`, `--all` and, through `plays.py --research-owed`, the run summary
    (`summary_lines()`);
  * `check_entries()` refuses a `find` that is not a class the plays search for and a `result` that is not `found` or `none`.

NOTHING HERE WRITES. The agent that searched never writes either: the run records the attempt with the printed command.

Imports `search_window` only; no entry point (G5). `summary_lines()` reaches `plays.py` as a program, with the runner
passed in by the caller (its mirrored test passes a fake; a flat test runs the real one). Capability module of `plays.py` and
`run_summary.py`. Python 3.9+, standard library only."""

import json
import os
import re
import subprocess
import sys

from pursuits import search_window as _sw

# What a play's research step searches for (`do.find`; `plays.RESEARCH_FINDS` is this set), and what one attempt found. Held here,
# not in `validation/`, so this package imports nothing that imports back (G6).
RESEARCH_FINDS = frozenset({"insider", "recruiter", "decider", "side-contact"})
RESEARCH_RESULTS = ("found", "none")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PLAYS_PY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plays.py")
NOTE_HOLE = "<what was searched>"


def research_find(ns):
    """The class a runnable research step searches for (`insider`, `recruiter`, ...), else None."""
    detail = getattr(ns, "detail", None) or {}
    if getattr(ns, "kind", None) == "step" and detail.get("kind") == "research" and detail.get("find"):
        return detail["find"]
    return None


def command(opp_id, find, as_of):
    """The exact command that records one attempt of the search for `find` on `opp_id`, dated `as_of`, through the profile's
    launcher as every daily-run command is (inside the run's write phase the caller adds `--already-locked`, as for every write)."""
    entry = {"date": str(as_of or "")[:10], "note": NOTE_HOLE, "find": find, "result": "|".join(RESEARCH_RESULTS)}
    return "~/.claude/jobsearch/run record.py append %s research_log '%s'" % (opp_id, json.dumps(entry, separators=(",", ":")))


def opened(opp, find, as_of):
    """True once a `research_log` entry naming `find` is dated on or after the plan was assigned (the window's start, X5)."""
    start = opp.get("plan_assigned_on")
    return bool(_sw.attempts(opp, find, str(start)[:10] if start else None, as_of))


def waiting_line(opp, ns, as_of):
    """The WAITING line for a research step whose search window has not opened, else None."""
    find = research_find(ns)
    if find is None or opened(opp, find, as_of):
        return None
    bare = sum(1 for e in opp.get("research_log") or [] if isinstance(e, dict) and not e.get("find"))
    return ("WAITING %s: step %s searches for the %s, and no research_log entry names find=%s since the plan was assigned%s, so the "
            "search window has not opened and the steps after it wait. Record each search: %s"
            % (opp.get("id"), ns.step, find, find, " (%d entr%s without find do not count)" % (bare, "y" if bare == 1 else "ies")
               if bare else "", command(opp.get("id"), find, as_of)))


def lines(opp, ns, as_of, indent="    "):
    """What a CLI prints under a research step: the class and the recording command, then the WAITING line when the window is shut."""
    find = research_find(ns)
    if find is None:
        return []
    out = ["%sfind %s · record the attempt, found or none: %s" % (indent, find, command(opp.get("id"), find, as_of))]
    wait = waiting_line(opp, ns, as_of)
    return out + (["%s%s" % (indent, wait)] if wait else [])


def brief(opp, ns, as_of):
    """`plays.py --brief`'s `research` field: None unless the next step is a research step."""
    find = research_find(ns)
    if find is None:
        return None
    return {"find": find, "record": command(opp.get("id"), find, as_of), "waiting": waiting_line(opp, ns, as_of)}


def past_pursue(opp):
    """X1: a role is researched or drafted only past the pursue decision (`verdict` not undecided, `status` not backlog)."""
    return opp.get("verdict") != "undecided" and opp.get("status") != "backlog"


def owed_lines(pairs, as_of):
    """The WAITING line of every `(opp, next_step)` pair whose research window has not opened, in id order."""
    out = [waiting_line(o, ns, as_of) for o, ns in sorted(pairs, key=lambda p: str(p[0].get("id")))]
    return [ln for ln in out if ln]


def _chosen_plan(root):
    """True when some plan names a play (0.97.0: `play_id` is set once a play is chosen for a role; nothing is confirmed)."""
    try:
        with open(os.path.join(root, "data", "plans.jsonl"), encoding="utf-8") as fh:
            return any(_row(ln).get("play_id") not in (None, "") for ln in fh if ln.strip())
    except OSError:
        return False


def _row(line):
    try:
        row = json.loads(line)
    except ValueError:
        return {"play_id": "unreadable"}        # an unreadable row is plays.py's to refuse, loudly, never read as "no plan"
    return row if isinstance(row, dict) else {}


def summary_lines(root, runner=subprocess.run):
    """The run summary's research lines: `plays.py --research-owed` over `root`, or nothing when no plan names a play yet (none is chosen).
    A failed call is said, never read as nothing owed."""
    if not root or not _chosen_plan(root):
        return []
    try:
        r = runner([sys.executable, "-X", "utf8", PLAYS_PY, "--research-owed"], capture_output=True, text=True, timeout=60,
                   env=dict(os.environ, CLAUDESEARCH_ROOT=root))
    except (OSError, subprocess.SubprocessError) as e:
        return ["research: NOT CHECKED (plays.py --research-owed: %s)" % e]
    if r.returncode != 0:
        tail = ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1]
        return ["research: NOT CHECKED (plays.py --research-owed exit %d: %s)" % (r.returncode, tail[:120])]
    return ["research: %s" % ln for ln in (r.stdout or "").splitlines() if ln.strip()]


def check_entries(entries, label):
    """Problems with one row's `research_log`: a date that is not ISO, a `find` that is not a class the plays search for, a `result`
    that is not `found` or `none`, or a `find` with no `result` (an attempt says what it found)."""
    problems = []
    for entry in entries or []:
        if not isinstance(entry, dict):
            problems.append("%s: research_log entry is not an object — %r" % (label, entry))
            continue
        if not (isinstance(entry.get("date"), str) and _DATE.match(entry["date"])):
            problems.append("%s: research_log date not ISO — %r" % (label, entry.get("date")))
        if "find" in entry and entry["find"] not in RESEARCH_FINDS:
            problems.append("%s: research_log find %r is not one of %s" % (label, entry["find"], ", ".join(sorted(RESEARCH_FINDS))))
        if "result" in entry and entry["result"] not in RESEARCH_RESULTS:
            problems.append("%s: research_log result %r is not one of %s" % (label, entry["result"], ", ".join(RESEARCH_RESULTS)))
        if "find" in entry and "result" not in entry:
            problems.append("%s: research_log entry with find %r carries no result (found or none)" % (label, entry["find"]))
    return problems
