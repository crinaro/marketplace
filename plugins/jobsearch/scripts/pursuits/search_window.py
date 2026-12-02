"""search_window: when a search for a person has gone on long enough to say "nobody found" (jobsearch 0.96.0, design 2N.1, X5).

The evidence-gated search clause of `plays.py`'s `referral-resolved` (design-connected-entities.md 26.3), moved out of that file so
`search-resolved` reads the same clause. A search is the `research_log` entries of one pursuit that name the class looked for
(`find: insider`). Nothing about a search is stored except those entries, so the answer is derived from them and a date.

THE CLOCK. A parameter's `anchor` names where its window starts:

    `plan`      the window OPENS at the earliest matching attempt dated on or after the day the plan was assigned to the role
                (`plan_assigned_on`) and CLOSES `days` later. No attempt means the window has not started, so no role reads
                "nobody found" before somebody has looked. It does not move when an application is recorded: a search that
                resolved before the application stays resolved after it (the earliest attempt never changes).
    any other   the 0.95.4 clock, kept for a play row adopted before 0.96.0: the window opens at the later of the application
                date and `plan_assigned_on`, counts only attempts dated on or after that day, and closes `days` after it.

A role with no `plan_assigned_on` has no lower bound under `plan`: every attempt counts. A missing date is never a reason to hold a
role in a search forever.

Imports nothing. Capability module of `plays.py`. Python 3.9+, standard library only."""

import datetime

PLAN = "plan"


def _day(value):
    return str(value or "")[:10]


def _add_days(iso, n):
    try:
        return (datetime.date.fromisoformat(_day(iso)) + datetime.timedelta(days=int(n))).isoformat()
    except ValueError:
        return None


def attempts(opp, find, lower, as_of):
    """The dates of `opp`'s `research_log` attempts naming `find`, dated on or after `lower` (None: no bound) and on or before
    `as_of`, in date order."""
    out = [_day(e.get("date")) for e in (opp.get("research_log") or []) if isinstance(e, dict) and e.get("find") == find]
    return sorted(d for d in out if d and (lower is None or d >= lower) and d <= _day(as_of))


def search_resolved(opp, find, days, anchor, as_of, label="search", application_on=None):
    """`(resolved, close_date, why)`: has the search for `find` on `opp` gone `days` days with nobody found? `close_date` is the
    day the window closes (None before it has started). `label` names the parameter in `why`. `application_on` is the earliest
    submitted application's date, read only by the pre-0.96.0 clock."""
    if anchor == PLAN:
        start = opp.get("plan_assigned_on")
        found = attempts(opp, find, _day(start) if start else None, as_of)
        opened = found[0] if found else None
    else:
        dates = [d for d in (application_on, opp.get("plan_assigned_on")) if d]
        lower = max(_day(d) for d in dates) if dates else None
        if lower is None:
            return False, None, "no application yet"
        found = attempts(opp, find, lower, as_of)
        opened = lower if found else None
    if opened is None:
        return False, None, "search window (%s) — no research_log attempt recorded yet" % label
    close = _add_days(opened, days)
    if close and close <= _day(as_of):
        return True, close, "nobody-found:%s" % label
    return False, close, "search window (%s)" % label
