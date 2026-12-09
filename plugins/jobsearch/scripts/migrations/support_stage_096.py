"""A FROZEN copy of the part of the 0.96 role-stage reads that `m_0_97_0_messaging_first` needs to COUNT its held roles (docs/design-jobsearch-0.97.0.md 3.5, 5; dev 1142).

One module of `migrations/` (design-component-segmentation.md §5). A released migration must never depend on code a later release changes, and the lifecycle (an entry
point) is the thing that does change, so the count reads the stores itself and applies the rule below. Nothing here imports another migration or an entry point, and nothing
here writes. Python 3.9+, standard library only.

WHAT THE COUNT IS. A role is HELD, for this count, when it is an open opportunity row that no read has reached (no page attempt that stands), is not folded, ended or decided,
and sits at a company the 0.96 rule held roles for: one the person watches, one they passed, or a target a pursue made. That is the set the 0.96 lifecycle held for the company's approval,
taken from the stores directly. WHAT IT DOES NOT SAY. Which of the person's criteria a held role at a watched company fails is the lifecycle's
own first look (the title, pay and place rules, which are live and change with the profile), and it is not frozen here: the count says how many roles the look will judge, and
the line the migration prints says so. A role at a company the person passed needs no look: 0.97.0 passes it with the cause `company`. The count can include a role the lifecycle
already settles by a stored card screen or a closed posting; it is a printed number, written nowhere, and a profile that cannot be read says so, never `0`.

A line that names a term 0.97.0 retired ends with the marker `scripts/check_retired_terms.py` reads (retired-terms: ok)."""

import os

from migrations.support_jsonl import _read_jsonl

PASSED, WATCHING, PURSUED = "passed", "watching", "pursued"
LIVE_OPP_STATUSES = ("active-pursuit", "needs-resolution", "in-motion")          # a role in one of these is decided
NON_TERMINAL_STATUSES = LIVE_OPP_STATUSES + ("backlog",)
SUBMITTED_APP_STATUS = frozenset({"submitted", "acknowledged", "rejected", "advanced", "closed"})
NOT_A_PAGE_ATTEMPT = ("pane-hidden", "withdrawn")      # the page was never read (`pane-hidden`), or an earlier read was taken back (`withdrawn`)
READ, WITHDRAWN = "read", "withdrawn"


def read_stores(profile):
    """`(opportunities, applications, companies)` of a profile: each store's rows, `[]` for a store that does not exist. A line that is not JSON raises (the caller says so)."""
    d = os.path.join(profile, "data")
    out = []
    for name in ("opportunities.jsonl", "applications.jsonl", "companies.jsonl"):
        path = os.path.join(d, name)
        out.append(_read_jsonl(path) if os.path.exists(path) else [])
    return tuple(out)


def company_class(company):
    """`passed`, `watching`, `pursued` (an active target a pursue made, with no motivation stated), or None for a company the 0.96 rule did not hold roles for
    (an active target the person chose, a status outside these, or no row at all)."""
    if not isinstance(company, dict):
        return None
    status = company.get("status")
    if status in (PASSED, WATCHING):
        return status
    if status == "active-target" and isinstance(company.get("target_from"), dict) and not company.get("motivation"):
        return PURSUED
    return None


def standing(attempts):
    """The attempts of a stored `jd_read` list that STAND: a `withdrawn` attempt takes back the earlier `read` whose `at` it names, and is itself left out."""
    out = []
    for a in attempts:
        if isinstance(a, dict) and a.get("outcome") == WITHDRAWN:
            ev = a.get("evidence")
            of = ev.get("of") if isinstance(ev, dict) else None
            out = [r for r in out if not (isinstance(r, dict) and r.get("outcome") == READ and r.get("at") == of)]
        else:
            out.append(a)
    return out


def unread(opp):
    """True when no page attempt stands for the role. A `jd_read` that is not a list is unreadable, and the role is then not counted (the lifecycle calls it unclassified)."""
    raw = opp.get("jd_read")
    if raw is None:
        return True
    if not isinstance(raw, list):
        return False
    return not any(isinstance(a, dict) and a.get("outcome") not in NOT_A_PAGE_ATTEMPT for a in standing(raw))


def decided(opp, applications):
    """True when the role is no open undecided one: ended, a pursue or a park, a live status, or an application the person submitted (the 0.96 `ended` and `decided` stages)."""
    status, verdict = opp.get("status"), opp.get("verdict")
    if (status not in NON_TERMINAL_STATUSES or status in LIVE_OPP_STATUSES or opp.get("stage") == "closed"
            or verdict in ("pass", "pursue", "parked")):
        return True
    return any(isinstance(a, dict) and a.get("status") in SUBMITTED_APP_STATUS for a in applications)


def held_counts(opps, apps, companies):
    """`{PASSED: n, WATCHING: m, PURSUED: k}`: the held roles at each class of company (see the module docstring for what held means)."""
    by_company = {c.get("id"): company_class(c) for c in companies if isinstance(c, dict) and c.get("id")}
    by_opp = {}
    for a in apps:
        if isinstance(a, dict) and a.get("opp_id"):
            by_opp.setdefault(a["opp_id"], []).append(a)
    counts = {PASSED: 0, WATCHING: 0, PURSUED: 0}
    for o in opps:
        if not isinstance(o, dict) or o.get("duplicate_of"):
            continue
        cls = by_company.get(o.get("company_id"))
        if cls is None or decided(o, by_opp.get(o.get("id"), ())) or not unread(o):
            continue
        counts[cls] += 1
    return counts
