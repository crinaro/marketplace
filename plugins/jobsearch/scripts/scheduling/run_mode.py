"""Does the search run on a schedule, or only when the person asks? (jobsearch 0.105.0, dev 1265, docs/design-jobsearch-on-demand.md section 3).

    config.json  "cadence": {"runs": "scheduled" | "on-demand"}        absent means `scheduled`

THE ONE READER of that key. `effective(cfg, klass)` is the answer every surface asks for: on an OpenCode install nothing can be scheduled, so it
is `on-demand` whatever the profile says. `here(cfg)` asks it for the install this file is in (`_root.install_class`, a path test and never an environment variable).
`tests/scheduling/test_run_mode.py` fails on a second reader of the key.

It changes WHEN things run and never what a run may do: approvals, sending, the LinkedIn stops and the meaning of `attended` do not read it.

`start_lines` is the coordinator's one line. A profile on a schedule gets none. An unreadable value is said, never read as either mode.

Capability module of `cadence.py`. Python 3.9+, standard library only."""

import copy

import _root
from scheduling import _cadence_cfg as cfgmod

SCHEDULED, ON_DEMAND = cfgmod.RUNS
COMMAND = "/jobsearch:daily-run"
# `check_runs.py`'s last block: how to read its evidence beside the scheduler, or that there is no scheduler to read.
NO_SCHEDULER = "\n  Runs on demand: there is no schedule to compare with, so SKIP `list_scheduled_tasks`."
COMPARE_WITH_SCHEDULER = """
  ⭐ NOW COMPARE WITH THE SCHEDULER — `list_scheduled_tasks`. FOUR STATES:
     (If `list_scheduled_tasks` is not available on this surface, SKIP this comparison
      and say so: it needs the desktop app. dev #487)
     lastRunAt newer than any FIRED      -> THE RUN NEVER STARTED. No session was
                                            created and nothing executed. (#7, #65)
     a FIRED with no START that follows  -> the SessionStart hook ran but the run's
                                            own logic never got a turn to call
                                            journal.py --start. (public #65)
     a START with no matching end        -> it began and died; `journal.py --unfinished`
                                            has the findings it managed to record —
                                            `--dispose` once they are reviewed (#72).
     START + end, footprint empty        -> it ran and the day was quiet. Normal.

     ⚠️ `lastRunAt` IS NOT EVIDENCE THAT A RUN OCCURRED. It advances even when no
     session is created, so a run can be missed every morning with every automated
     signal still green. The FIRED record is the evidence; the scheduler is not."""


def stored(cfg):
    """What the profile says: `scheduled` (also when unset) or `on-demand`. `ValueError` for any other value."""
    cad = cfg.get("cadence") if isinstance(cfg, dict) else None
    value = cad.get("runs", SCHEDULED) if isinstance(cad, dict) else SCHEDULED
    if value not in cfgmod.RUNS:
        raise ValueError(cfgmod.runs_problem(value))
    return value


def effective(cfg, klass):
    """How an install of class `klass` runs: `on-demand` on OpenCode, else `stored(cfg)` (and its `ValueError`)."""
    return ON_DEMAND if klass == "opencode" else stored(cfg)


def here(cfg):
    """`effective` for the install this engine runs from."""
    return effective(cfg, install_class())


def install_class():
    return _root.install_class(_root.engine_root())


def last_run(recs):
    """The ISO day of the newest daily run's `start` row, or None."""
    days = [str(r["at"])[:10] for r in recs if r.get("event") == "start" and r.get("kind") == "daily" and r.get("at")]
    return max(days) if days else None


def start_lines(cfg, klass, recs):
    """The start-up line of an on-demand install, as a list (empty on a schedule)."""
    try:
        if effective(cfg, klass) == SCHEDULED:
            return []
    except ValueError as e:
        return ["RUN MODE NOT CHECKED (%s)" % e]
    day = last_run(recs)
    lines = ["Runs on demand. %s Start one with %s" % ("Last run %s." % day if day else "No run yet.", COMMAND)]
    try:
        elsewhere = klass == "opencode" and stored(cfg) == SCHEDULED
    except ValueError:
        elsewhere = False
    return lines + (["This app runs only when you ask; a schedule you set up in the Claude app still runs there"] if elsewhere else [])


def set_runs(cfg, mode):
    """A COPY of `cfg` with `cadence.runs` set, or `ValueError` and nothing changed. Hours and board days stay stored, so switching back restores them."""
    if mode not in cfgmod.RUNS:
        raise ValueError(cfgmod.runs_problem(mode))
    out = copy.deepcopy(cfg)
    out.setdefault("cadence", {})["runs"] = mode
    return out
