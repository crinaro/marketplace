"""release: what the owner's own criteria decide about a role at a company, with no approval step (jobsearch 0.97.0, B4a; dev 1142; before,
0.94.0 step P2, dev 1062; docs/design-role-first.md 3.2, 3.3 and docs/design-jobsearch-0.97.0.md 3.5).

There is no company hold. A role no read has reached is judged by the owner's criteria, through `reach.first_look`, for a profile that carries a
pin at or above 0.94.0 (`pin_instant`; the 0.97.0 migration writes one). `verdict` is the whole table, over three facts the caller already has:
the company's status as the rule reads it (`company_status`), whether a pursue made it a target (`pursued_company`) and the role's `Look` (a
callable, asked at most once and only when the table needs it). Without the pin `look` is None and the answer is None: nothing is judged, and the
profile is migration-pending.

  active target (stated)                       not consulted: every role is taken on
  active target a pursue made, no motivation   `match` is taken on as a target; `off` is PASSED with its clause; `no-criteria` waits, `criteria not checked`
  watching or undecided                        `match` RELEASED (the role waits for intake, detail `criteria`); `off` PASSED with its clause;
                                               `no-criteria` waits, detail `criteria not checked`: a criterion the engine could not read never passes a role
  passed                                       PASSED, detail `company` (owner answer Q1: a company the owner passed passes its roles); no look is needed

`PASSED` is the derived stage `passed-by-criteria`: settled, never admitted, never a failure.

`after` is the other half of RF5: a released role's earlier admissions were planned before the release, when no run could have read it
on purpose, so those at or before the release instant do not count, and a miss AFTER the instant is a failure as for any role.

`pin_instant` is the release instant: the earliest `profile-schema` event whose `min_engine` is at or above 0.94.0, the same answer as
`journaling.pins.earliest_pin_at` (a test pins the two equal). It is read here and not imported from there because `lifecycle` importing the
`journaling` package would grow the plugin's largest import cycle (G6, 39 to 40).

Pure: no I/O, no clock. It imports no entry point (G5): the two lookups a caller owns (`company_title`, `resolve_company`) are passed in.
Python 3.9+, standard library only."""

import datetime
import re

RELEASE, PASS, UNCHECKED = "release", "pass", "unchecked"
PASSED = "passed-by-criteria"       # the derived stage of a role the owner's criteria or a passed company let go (design 3.5)
RELEASED = "criteria"               # the `detail` of a waiting role the first look released (design 3.2)
COMPANY = "company"                 # the `detail` of a role passed because its company was (owner answer Q1)
NOT_CHECKED = "criteria not checked"  # the `detail` of a waiting role whose criteria could not be read
PIN_EVENT = "profile-schema"
PIN_VERSION = (0, 94, 0)
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def company_status(companies_by_id, company_id):
    """`passed` or `watching` when the company has that status, else None. An `active-target` company is judged only through
    `pursued_company`; a company id that resolves to no row, or a status outside these, is judged by nothing: the engine cannot say the
    role is at a company the owner has not chosen, so its stage is left exactly as it was."""
    c = companies_by_id.get(company_id) if company_id else None
    status = c.get("status") if isinstance(c, dict) else None
    return status if status in ("passed", "watching") else None


def item_company_id(items, companies_by_id, company_title, resolve_company):
    """The company id the open capture item(s) of one role name, through the one resolver every other reader uses
    (`resolve_company`, `pipeline_index.resolve_company`), or None when the name resolves to no single company.
    `company_title(item)` is `lifecycle.item_company_title`: `(company, title)` read off the item, or `(None, None)`."""
    for it in items:
        name, _title = company_title(it)
        if name:
            cid = resolve_company(name, list(companies_by_id.values()))
            if cid:
                return cid
    return None


def pursued_company(companies_by_id, company_id):
    """True when the company is an `active-target` that only a PURSUE made (`target_from` is on the row) and the owner has stated no
    motivation (design 4.4). Such a company's roles are read only when they match the owner's criteria; `company-status <id> active-target`
    with a motivation deletes `target_from`, which ends it. A company that resolves to no row is not."""
    c = companies_by_id.get(company_id) if company_id else None
    return (isinstance(c, dict) and c.get("status") == "active-target" and isinstance(c.get("target_from"), dict)
            and not c.get("motivation"))


def stated_target(companies_by_id, company_id):
    """True when the company is an `active-target` the owner chose: not one a pursue made without a motivation (`pursued_company`)."""
    c = companies_by_id.get(company_id) if company_id else None
    return isinstance(c, dict) and c.get("status") == "active-target" and not pursued_company(companies_by_id, company_id)


def verdict(status, pursued, look):
    """`(action, detail)`, or None when the company does not touch the role's stage. `action` is RELEASE, PASS or UNCHECKED; `detail` is the
    stage's detail (`criteria` for a release, the clause or `company` for a pass, `criteria not checked` for UNCHECKED). `status` is
    `company_status`'s answer, `pursued` a bool, `look` a callable returning a `first_look.Look`, or None without a pin."""
    if look is None:
        return None
    if status == "passed":
        return PASS, COMPANY
    if status != "watching" and not pursued:
        return None
    lk = look()
    if lk.state == "match":
        return None if pursued else (RELEASE, RELEASED)
    if lk.state == "off":
        return PASS, lk.clause
    return UNCHECKED, NOT_CHECKED


def released(st):
    """`st` with `detail` `criteria` when it is a waiting role with no other reason to wait (a plain wait or a re-admission), else `st`."""
    if st.name == "waiting" and st.detail in ("", "readmitted"):
        return st._replace(detail=RELEASED)
    return st


def unchecked(st):
    """`st` with `detail` `criteria not checked` when it is a waiting role with no other reason to wait, else `st`: the criteria could not
    be read, so the role is neither admitted nor passed, and the person decides."""
    if st.name == "waiting" and st.detail in ("", "readmitted"):
        return st._replace(detail=NOT_CHECKED)
    return st


def passed(st, detail, since):
    """`st` turned into `passed-by-criteria` when it is a stage no read has reached: `waiting`, or one of the failure states a never-read
    role sits in (`uncaptured`, `unread`, `read-failed`). A role already read, screened, decided or researched keeps its stage (work done is
    never demoted), and so does `unclassified`, `your-read`, `gone`, `removed` and `ended`. `st` is a `lifecycle.Stage`; the result is
    another one (a named-tuple replace keeps its type and its key)."""
    if st.name == "waiting" or (st.failure and st.name in ("uncaptured", "unread", "read-failed")):
        return st._replace(name=PASSED, failure=False, since=since, cause=None, detail=detail)
    return st


def pin_instant(recs):
    """The release instant (design 3.3): the earliest `at` among the `profile-schema` events of `recs` (the run journal's rows) whose
    `min_engine` is `X.Y.Z` at or above 0.94.0, as a naive `datetime`; None when the profile has no such pin, which turns every rule of this
    release off (RF4). A pin whose `at` is not an ISO date and time contributes no instant, and one whose `min_engine` is not `X.Y.Z` is no pin."""
    best = None
    for r in recs or ():
        if not isinstance(r, dict) or r.get("event") != PIN_EVENT:
            continue
        m = _VERSION.match(r["min_engine"]) if isinstance(r.get("min_engine"), str) else None
        try:
            at = datetime.datetime.fromisoformat(r["at"]).replace(tzinfo=None) if isinstance(r.get("at"), str) else None
        except ValueError:
            at = None
        if m and at is not None and tuple(int(g) for g in m.groups()) >= PIN_VERSION and (best is None or at < best):
            best = at
    return best


def after(adm, planned_at, instant):
    """The admissions of `adm` (run ids, oldest first) planned AFTER `instant`; one planned at or before it does not count. `planned_at` is
    `{run id: datetime}`; a run whose plan time is unknown, or cannot be compared with the instant, counts."""
    kept = []
    for rid in adm:
        planned = planned_at.get(rid)
        try:
            before = planned is not None and planned <= instant
        except TypeError:
            before = False
        if not before:
            kept.append(rid)
    return kept
