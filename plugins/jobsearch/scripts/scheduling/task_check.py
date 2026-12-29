"""Are the desktop scheduled tasks on this machine healthy, and is one expected at all? (`doctor.py`'s SCHEDULED RUNS; split out in 0.105.0, dev 1265.)

The failure that actually happened: prompts pointing at pre-plugin paths.

    weekly_lines(asks, machine, today)    has the person answered, on this machine, whether to turn the retired weekly task off? (`cadence.py weekly-task`)
    rows(base, on_demand, engine, root)   [(status, label, note)], status `ok` | `warn` | `bad`; `base` is the scheduled-tasks directory

Degrade rules: no scheduled-tasks directory, or no task, is a `warn` (the scheduler is the desktop app's; this host may not have one), never `bad`; only a
prompt that cannot work (stale paths) is `bad`. dev 1156: only a job-search run is judged (`our_runs`). There is no weekly routine since 0.105.0, so none is
missed (finding #259's check went with it), and an install that runs on demand expects no schedule. A task FOLDER is no proof that a task is on: a
deleted task's folder stays on disk (DOCUMENTED, code.claude.com/docs/en/desktop-scheduled-tasks), so each note says "if".

Capability module of `doctor.py` and `cadence.py`. Python 3.9+, standard library only."""

import json
import os

from scheduling import our_runs as _our

# The one routine `/jobsearch:setup-routines` creates, and the skill its thin prompt must name. `OLD_WEEKLY_TASK` is the routine 0.105.0 retired (dev 1265).
DAILY_TASK, DAILY_SKILL = "search-daily", "jobsearch:daily-run"
OLD_WEEKLY_TASK = "search-strategy-weekly"
QUESTION = "The weekly strategy review no longer runs by itself. Turn its schedule off?"


def weekly_lines(asks, machine, today):
    """What the coordinator does about a weekly task that is still on. The answer is one resolved `asks.jsonl` row per machine, so a no is not asked again
    there; a machine with no id cannot be remembered, which is said."""
    if machine is None:
        return ["WEEKLY TASK NOT ANSWERED: %s" % QUESTION, "  this machine has no id (the profile is not a git repository), so the answer cannot be kept"]
    rid = "weekly-task:%s" % machine
    for a in asks:
        if a.get("id") == rid and a.get("resolved_on"):
            return ["WEEKLY TASK ANSWERED %s: %s" % (a["resolved_on"], a.get("resolution"))]
    row = {"kind": "system", "title": "Schedule of the old weekly strategy review", "ask": QUESTION, "created": today, "resolved_on": today,
           "resolution": "<off or keep>"}
    return ["WEEKLY TASK NOT ANSWERED: %s" % QUESTION, "  record the answer: record.py create %s '%s' --file asks" % (rid, json.dumps(row))]


def rows(base, on_demand, engine, root):
    """The SCHEDULED RUNS rows (module docstring)."""
    out = []
    if on_demand:
        out.append(("ok", "scheduled tasks", "runs on demand: no schedule expected"))
        if os.path.exists(os.path.join(base, DAILY_TASK, "SKILL.md")):
            out.append(("ok", DAILY_TASK, "its folder is here: if this task is still on, it keeps running (/jobsearch:cadence turns it off)"))
    elif not os.path.isdir(base):
        return [("warn", "scheduled tasks", "none installed — the search will not run unattended. /jobsearch:setup-routines creates the schedule; if you want "
                 "runs only when you ask, /jobsearch:cadence says so and this line goes")]
    if on_demand or not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        f = os.path.join(base, name, "SKILL.md")
        if not os.path.exists(f):
            continue
        with open(f, encoding="utf-8", errors="ignore") as fh:
            t = fh.read()
        if not _our.is_job_search_run(name, t, (DAILY_TASK, OLD_WEEKLY_TASK), engine, root):
            out.append(("ok", name, _our.NOT_OURS))
        elif name == OLD_WEEKLY_TASK or "jobsearch:weekly-review" in t:
            out.append(("ok", name, "retired: the strategy review runs only when you ask (/jobsearch:strategy-review). If this task is still on, turn it off"))
        elif DAILY_SKILL in t:
            out.append(("ok", name, "thin pointer -> plugin skill (updates with the plugin)"))
        elif engine in t:
            out.append(("warn", name, "references the engine path but does not invoke the plugin "
                        "SKILL - run behaviour is pinned here and a plugin update will not reach it"))
        elif "python3 scripts/" in t or "the `jobsearch:daily-run` skill" in t.replace(engine, ""):
            out.append(("bad", name, "STALE pre-plugin paths — this run fails at step 0"))
        else:
            out.append(("warn", name, "does not reference the engine path; verify by hand"))
    return out
