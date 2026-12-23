#!/usr/bin/env python3
"""lifecycle.py -- where a role is, as ONE function (dev #820 / public #175; design-role-pipeline.md
sections 2-4, 17).

WHY THIS EXISTS
---------------
Before 0.82.0 four modules each defined "reviewed", a role the system had not read sat in a stage the
candidate was asked about, and a drain that stopped halfway left nothing a surface could count. This
module owns the only function that says where a role is, `stage()`, and the only text any surface
prints about process state, `process_report()`. The stage is DERIVED, NEVER STORED: the facts it reads
are stored with strict parsers (`jd_read`, `journal`), and a second source of truth is what this
replaces.

THE INTERFACE (a change to it is a B0 STOP)
-------------------------------------------
  load_data(root=None) -> data         the snapshot every function below takes (an ADDITION: the loader)
  context(data, now) -> Ctx            run windows, the run-over rule, the cutover, admissions
  stage(row, ctx) -> Stage             `Stage(name, failure, since, cause, detail, key)`: one per role
                                       or open capture item
  pipeline(data, now) -> [(row, Stage)]   every opportunity AND every open capture item
  roles(data, now) -> [Unit]           the same, one per ROLE (the counting unit, N6)
  role_key(row, opps, companies=None)  the one identity of a role (N6)
  drain_plan(data, now, intake=None, render_route="yes", attended=False, run_id=None) -> Plan
  drain_close(data, run_id, now, by=None) -> {id: cause}      (`close_result` gives the full tally)
  process_report(data, now) -> Report  counts, failures, waiting, coverage; `headline`, `start_line`,
                                       `block_lines`, `conservation_line`, `run_lines`: THE only text
  first_seen(opp) -> date or None      the one first-sighting rule
  watch_missing(opp) -> list           [] when the role is `ready` or `decided`, else [stage name]
  version_tuple(s), closed_event(recs, run_id), STAGES, FAILURE_STATES, CAUSES, ADMISSION_ORDER and
  the constants RUN_LIVENESS_HOURS, DRAIN_BUDGET_S, PER_ROLE_S_DEFAULT, DRAIN_FANOUT.

`data` is a plain dict: `opportunities` (each with `_applications`), `applications`, `companies`,
`items` (the `deferred.replay` rows, every status), `journal` (the run journal records), `config`, and
optionally `root` (the profile, so the raw role count can be read straight off disk).

STAGES (section 2.2). Step 1, SETTLED, tried in order, none a failure: folded -- ended -- decided --
removed -- gone -- your-read -- ready. Step 2, UNFINISHED: a progress stage from the facts
(admitted/captured/reading/read/screened), which the admission rule turns into either that working stage
(the admitting run is still going) or the failure state (uncaptured/unread/read-failed/unscreened/
unresearched) with a cause from a closed vocabulary. A role NO run admitted is `waiting` (not a failure)
or, if it was first seen strictly before the cutover, a `legacy-backlog` failure (ruling 6: "stay
failures until read"). A row no rule matches is `unclassified`, a TERM of the conservation line and never
an exception (N6).

THE OWNER'S CRITERIA DECIDE, WITH NO COMPANY APPROVAL (0.97.0, dev 1142; design-jobsearch-0.97.0.md 3.5; before, the company hold and the 0.94.0
first look). A role no read has reached (`waiting`, `uncaptured`, `unread`, `read-failed`) at a company that is not a stated target is judged by
the first look (`reach/first_look.py`: title, pay, place, judged by the screen's own rules), for a profile with a pin at or above 0.94.0
(`Ctx.release_at`; the 0.97.0 migration writes one; without a pin nothing is judged, the profile is migration-pending):
  match         `waiting`, detail `criteria`, read first and newest first by the drain's lane (`admission/lane.py`) inside a bound on open decisions.
  off           `passed-by-criteria`, detail the clause (`title`, `pay` or `place`): settled, derived at read time and never stored, never
                admitted, never a failure. A changed criterion takes effect at once.
  no-criteria   `waiting`, detail `criteria not checked`: not admitted and not passed. A criterion the engine could not read never passes a role.
A role at a company with status `passed` is `passed-by-criteria`, detail `company` (owner answer Q1). A role at a company a pursue made a target
(no motivation) that fails the look is passed with its clause. Work done is never demoted: a role a read has reached keeps its stage. A released
role's admissions before the instant do not count and it is never `legacy-backlog`. THE COMPANIES ONE RUN ADMITS are counted
(`INTAKE_DEFAULT`): `drain_plan` admits every waiting role of each admitted company together.

AN ENVIRONMENT FAULT IS NOT THE ROLE'S FAULT (0.85.0, dev #839 / public #182, dev #840 / public #181; design-hidden-pane-reads.md
section 7). A page that was never read is recorded `not-attempted` with outcome `pane-hidden` (the name is from the retired
Browser pane; since 0.103.0 only the posting fetch writes it, when neither jobsearch's own browser nor the fetch read the page):
cause class `environment`, a third class beside `run` and `role`. It BREAKS both retry-stop chains and counts toward neither.
Such a role waits in the admission class `held` (after `retry`, `returned` and `legacy`, with new roles keeping their reserved
share). After `HELD_ROUTE_AFTER` consecutive environment closes it is routed to YOUR READ (a derived stage, never stored, like
`retry-stopped`) and is re-admitted only by an ATTENDED plan. A role whose only attempts are `not-attempted` is at `captured`,
never `reading`. Held roles are counted in the run summary's `HELD:` segment, not in `PROCESS FAILURE`.

THE RETIRED PANE HOLDS NOTHING (0.103.0, dev 1237): a page failure from a run of an older engine is dropped at read time
(`browser_fallback.hidden_passes.since_own_browser`), so its role is `waiting` / `readmitted` and nothing is rewritten.

A RE-ADMITTED ROLE (0.85.0, dev #840 / public #181; design-hidden-pane-reads.md section 9). A role retry-stopped for
`render-failed` under 0.83.0 and 0.84.0 accounting, which did not know that a hidden pane produces that outcome, is put back
into intake by a `readmit` event (`journal.record_readmit`, appended once by `m_0_85_0_readmit_render_failed`). `Ctx.working`
drops every admission of the role planned at or before that event, so with none left it is `waiting` with `detail ==
"readmitted"` (or `legacy-backlog`, for a role seen before the cutover), and `drain_plan` admits it in the class `held`.
Two events with the same `by` are read as ONE (the union of their ids, at the earliest `at`): two machines that each ran the
migration before syncing cannot re-admit a role twice. `render_failed_stops(ctx)` is the one selection of who is re-admitted.

WHEN A RUN IS OVER (N1). Run R is over when the journal holds an `end` event for R, or R's OWN latest
journal record is more than RUN_LIVENESS_HOURS (8) before `now`. A `fired` record is never any run's
event, and a later `start` by another run never ends R. The window must exceed the longest legitimate
run (2 h 15 min measured, plus the drain budget of 3 h); `test_lifecycle.py` pins the inequality.

ONE COUNTING UNIT (N6): the ROLE, keyed by `role_key`. An open capture item that is a sighting of a
known role belongs to that role; two open items for one new role are one role. A folded row is a
duplicate of a counted role and is printed as a memo outside the sum.

A STORED SCREEN IS ONLY AS GOOD AS THE RULES IT WAS COMPUTED UNDER (dev #722 / #739 / #740, restored in
0.82.0). A role whose screen is title-stale (`profile.screen_is_title_stale`) or comp-stale
(`profile.screen_is_comp_stale`) against TODAY'S merged profile is not screened: it is at progress stage `read`,
exactly like a role with no screen, so the drain's `read-batch --fetch` re-screens it (`_store_screen` stores the
new keys, which ends the staleness). Because the owner editing their profile is not a process failure, a stale
role that no unfinished admission is holding is `waiting` with `detail == "rules-changed"`, never a failure
(`Ctx.working`). The merged profile is read ONCE per snapshot, by `load_data` (`data["profile"]`); an unreadable
or absent profile is None and makes nothing stale.

Imports `jd_read.py` (the read record's parser), `posting_check.py` (the `employer_posting` parser: a recorded `closed`
state settles a role `gone`, dev #871), `coverage.py` ("did not look") and, only when a snapshot carries a
profile, `profile.py` (the staleness hashes); all are named here by file because a bare `import` is invisible to
`publish_manifest.py`'s reachability closure, and a shipped script that imports an unpublished one crashes on the
user's machine.

Python 3.9+. Standard library only. Pure except `load_data`, `main()` and the CLI's locking.
"""

import argparse
import collections
import datetime
import json
import math
import os
import re
import subprocess
import sys
from typing import NamedTuple, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jd_read as _jd
import coverage as _coverage
import journal as _journal, _dates   # _dates.fromiso: an ISO time ending in Z (dev 1177)
import pipeline_index as _pidx
import config_keys as _ck
import posting_check as _pc
from browser_fallback import hidden_passes as _hidden   # dev 1237
from admission import lane as _lane, plan as _admit, release as _rel
from reach import first_look as _look, keys as _rk

# ----------------------------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------------------------

# dev #836 (0.88.0, D5): the three numbers of the liveness invariant are defined ONCE, in config_keys (the leaf this
# module already imports); these are names bound to them, never literals. The window a profile uses is its
# `runs.liveness_hours` (`_ck.liveness_hours(cfg)`), read where a run is judged over; RUN_LIVENESS_HOURS is the default.
RUN_LIVENESS_HOURS = _ck.RUN_LIVENESS_HOURS_DEFAULT
DRAIN_BUDGET_S = _ck.DRAIN_BUDGET_S     # 3 h: the most a drain may be asked to do (N7)
PER_ROLE_S_DEFAULT = 270                # an ESTIMATE until `per_role_s` is measured (N7)
PER_ROLE_MIN_FINISHED = 5               # a close counts toward the measured rate only with this many finished
PER_ROLE_WINDOW = 5                     # the last N own closes whose median is the measured rate
# LONGEST_RUN_S: 2 h 15 min, the longest whole run measured (runlock.py docstring). The board batch loop
# (dev #830) now keeps a run open one batch after another until the script says stop, so a healthy run can
# outlast it: the figure UNDERSTATES a healthy run and is a "worth a look" line, not a bound. That is why the
# run generating the page is left out of `overlong_runs` (C7 / S5, `--run`); a DIFFERENT open run past it
# still alerts. The value is unchanged.
LONGEST_RUN_S = _ck.LONGEST_RUN_S
DRAIN_FANOUT = 1                        # readers/researchers at once. Raising it needs P-RP-1a (N3), and a design for the
                                        # browser path: a second reader would compete for the one FRONT tab the first
                                        # reader's pages need to render (0.85.0, design-hidden-pane-reads.md section 5.2). 0.103.0: that reason was the retired pane.s; a wider fan-out has had no design since
P_RP_1A_MIN_READS = 40
P_RP_1A_LINE_RE = re.compile(
    r"^- \*\*P-RP-1a\*\*: PASS (\d{4}-\d{2}-\d{2}), (\d+) interleaved reads, 0 cross-reads\s*$",
    re.MULTILINE)
FETCH_WORST_CASE_S = 51                 # 10 s timeout + 30 s Retry-After + 10 s retry + 1 s politeness (N7)
FETCH_CALL_S = 240                      # feed_poll.DEADLINE_S: one `read-batch --fetch` call
RETRY_STOP_RUN_CLASS = 3                # N4: consecutive run-class unfinished admissions
RETRY_STOP_ROLE_CLASS = 2               # section 4.5 IN4: consecutive role-class unfinished admissions
HELD_ROUTE_AFTER = 3                    # 0.85.0: consecutive environment-class admissions before a role goes to YOUR READ
SKEW_DAYS = 14
ENGINE_CUTOVER = "0.82.0"
# dev #861 / public #194 (jobsearch 0.87.0): the release that FIRST shipped `record.py fit --from-file`, the one writer of a
# researched role's `fit`. Before it nothing wrote `fit`, so a role the researcher was dispatched for closed
# `agent-returned-nothing` however well the researcher did. `Ctx.working` re-admits those roles by a DERIVED rule keyed on this
# literal (no migration: the journal says which runs were pre-0.87.0). It names the release that first shipped the verb and so
# never follows `plugin.json` afterwards; `test_lifecycle` ties it to the plugin version and to the group file that introduced it.
FIT_VERB_ENGINE = "0.87.0"
INTAKE_MIN, INTAKE_MAX, INTAKE_DEFAULT = 1, 100, 10      # 0.86.0 (dev #834): intake is counted in COMPANIES; 0.97.0: the setting is retired, the number stays
INTAKE_ROLES_MAX = 300                  # the journal's ceiling on one plan's role intake (`journal._check_drain_row`)
INTAKE_NEW_PERCENT_KEY = "search.intake_new_percent"

# the order of the admission classes when there is NO reservation (N8). `new` is the waiting roles
# found on or after the cutover, `returned` is a role the candidate has read since its last admitting
# run closed (N9), `legacy` is the pre-0.82.0 backlog, `retry` an admitted role that is a failure now,
# and `held` (0.85.0) a role whose read could not happen for an ENVIRONMENT cause (the page was never read): it waits behind
# the other three, and new roles keep their reserved share ahead of it (`drain_plan`).
ADMISSION_CLASSES = ("retry", "returned", "legacy", "held", "new")
ADMISSION_ORDER = ("retry", "returned", "legacy", "held", "new")

# mirrored, never imported: validate_data/your_move resolve a profile at import. Pinned equal by tests.
SUBMITTED_APP_STATUS = frozenset({"submitted", "acknowledged", "rejected", "advanced", "closed"})
LIVE_OPP_STATUSES = ("active-pursuit", "needs-resolution", "in-motion")
OPP_STATUSES = LIVE_OPP_STATUSES + ("backlog", "passed", "expired")
# TERMINAL is what is left of the vocabulary once the live statuses and `backlog` are taken out
# (`validate_data.TERMINAL_OPP_STATUSES` is the ONE terminal set; a test pins this complement equal to it,
# because importing validate_data here would resolve a profile at import time).
NON_TERMINAL_STATUSES = LIVE_OPP_STATUSES + ("backlog",)
OPP_VERDICTS = ("pursue", "pass", "parked", "undecided")
CARD_SAFE_RULES = ("passed",)           # section 3.3: the only removal a card-input screen may stand on

SETTLED_STAGES = ("folded", "ended", "decided", "removed", "gone", "your-read", "ready")
PROGRESS_STAGES = ("admitted", "captured", "reading", "read", "screened")
FAILURE_STATES = ("uncaptured", "unread", "read-failed", "unscreened", "unresearched")
PROGRESS_TO_FAILURE = {"admitted": "uncaptured", "captured": "unread", "reading": "read-failed",
                       "read": "unscreened", "screened": "unresearched"}
# jobsearch 0.97.0 (dev 1142): a role no read has reached is judged by the owner's criteria, and one that fails is `passed-by-criteria` (derived,
# never stored; settled; never admitted; never a failure). Its `detail` is the clause (`PASSED_DETAILS`).
PASSED_STAGES = (_rel.PASSED,)
PASSED_DETAILS = _look.CLAUSES + (_rel.COMPANY,)          # title, pay, place, company
STAGES = SETTLED_STAGES + PROGRESS_STAGES + ("waiting",) + PASSED_STAGES + FAILURE_STATES + ("unclassified",)

# cause -> (class, meaning, the action it points at). The CLOSED vocabulary (section 2.3, N4, N7).
# `retry-stopped`, `legacy-backlog` and `unclassified` are DERIVED: `stage()` produces them, and
# `journal.record_drain` refuses them in a `left` map.
CAUSE_TABLE = collections.OrderedDict([
    ("run-died", ("run", "the run that admitted it never ended",
                  "report it; a crash or a hang")),
    ("cause-not-recorded", ("run", "the run ended with no drain close on record",
                            "report it; the drain step was skipped")),
    ("not-dispatched", ("run", "it was admitted and needed a reader or researcher, and no dispatch "
                              "row names it", "report it; the run skipped a step")),
    ("deadline-reached", ("run", "the run ran out of its time bound before reaching it",
                          "report it if it repeats")),
    ("agent-returned-nothing", ("role", "a reader or researcher was dispatched for it and recorded "
                                       "nothing", "report it; an agent failure")),
    ("capture-refused", ("role", "capture-batch refused the item", "fix the item, or report it")),
    ("challenge", ("role", "the posting showed a challenge page", "report it; retried first next run")),
    ("render-failed", ("role", "the page did not render", "report it; retried first next run")),
    ("surface-cannot-read", ("role", "the surface could not read the page",
                             "report it; retried first next run")),
    ("site-not-allowed", ("role", "jobsearch's own browser would not open the site",
                          "an attended run tries it again; or read it yourself (`read-jd --via candidate`)")),
    ("pane-hidden", ("environment", "the page was not read: jobsearch's own browser could not show it and the posting fetch "
                                    "did not read it either",
                     "none: it is retried after new roles; see docs/user/jobsearch/posting-fetch.md (search.posting_fetch)")),
    ("retry-stopped", ("status", "left unfinished by repeated runs",
                       # built from the two constants, never a number written into prose: the run class
                       # stops at RETRY_STOP_RUN_CLASS and the role class at RETRY_STOP_ROLE_CLASS (0.85.0, §7.4)
                       "left unfinished by repeated runs (%d in a row for a run-level cause, %d for a "
                       "role-level one): the likely reason is a page that hangs the reader. Report it, "
                       "or read it yourself (`read-jd --via candidate`)"
                       % (RETRY_STOP_RUN_CLASS, RETRY_STOP_ROLE_CLASS))),
    ("legacy-backlog", ("status", "read by nothing before 0.82.0, not yet admitted",
                        "none: intake drains it oldest first")),
    ("unclassified", ("status", "no stage rule matches this row's values",
                      "report it; validate_data refuses the value at write")),
])
CAUSES = tuple(CAUSE_TABLE)
CAUSE_CLASS = {c: v[0] for c, v in CAUSE_TABLE.items()}
CAUSE_MEANING = {c: v[1] for c, v in CAUSE_TABLE.items()}
CAUSE_ACTION = {c: v[2] for c, v in CAUSE_TABLE.items()}
RUN_CLASS_CAUSES = tuple(c for c in CAUSES if CAUSE_CLASS[c] == "run")
ROLE_CLASS_CAUSES = tuple(c for c in CAUSES if CAUSE_CLASS[c] == "role")
ENV_CLASS_CAUSES = tuple(c for c in CAUSES if CAUSE_CLASS[c] == "environment")
# the causes `drain_close` may write: exactly what `journal.record_drain` accepts in `left`
CLOSE_CAUSES = RUN_CLASS_CAUSES + ROLE_CLASS_CAUSES + ENV_CLASS_CAUSES

_SCREEN_RE = re.compile(r"^(review|remove):([a-z][a-z-]*(?:,[a-z][a-z-]*)*)$")


class LifecycleError(ValueError):
    """Input this module refuses. Loud on purpose."""


class _Unclassified(Exception):
    def __init__(self, detail):
        Exception.__init__(self, detail)
        self.detail = detail


class Stage(NamedTuple):
    """`name` is one of STAGES; `failure` is True for a failure state and for `unclassified`; `since`
    is a date (see section 2.2's table) or None; `cause` is one of CAUSES for a failure (and the
    OUTCOME for `gone` and `your-read`), else None; `detail` is text (for `retry-stopped` the
    underlying causes, `run-died x3`; for `waiting` the literal `returned` when the candidate read
    the role since its last admitting run closed); `key` is the role's identity."""
    name: str
    failure: bool = False
    since: Optional[datetime.date] = None
    cause: Optional[str] = None
    detail: str = ""
    key: str = ""


class Unit(NamedTuple):
    """One ROLE: its `key`, every `rows` that belong to it (the opportunity then its open items, or
    the open items of a new role), its `stage`, and whether it is a `folded` duplicate."""
    key: str
    rows: list
    stage: Stage
    folded: bool


# ----------------------------------------------------------------------------------------------
# small pure helpers
# ----------------------------------------------------------------------------------------------

def version_tuple(s):
    """`(0, 82, 0)` from `0.82.0`: engine versions compare as INTEGER tuples, never strings (N22:
    `(0, 9, 0) < (0, 82, 0)`). Raises `ValueError` on anything but three dot-separated integers."""
    parts = str(s).strip().split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError("engine version %r is not X.Y.Z" % (s,))
    return tuple(int(p) for p in parts)


def _dt(value):
    if isinstance(value, datetime.datetime):
        return value
    if isinstance(value, datetime.date):
        return datetime.datetime.combine(value, datetime.time())
    raise LifecycleError("`now` must be a datetime or date, got %r" % (value,))


def _parse_at(raw):
    if not raw:
        return None
    try:
        return _dates.fromiso(str(raw))
    except ValueError:
        return None


def _parse_date(raw):
    if not raw:
        return None
    try:
        return datetime.date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def first_seen(opp):
    """The earliest readable `sightings[].seen_on` of an opportunity row (a `date`), else its
    `created` date, else None. `your_move.first_seen` delegates here."""
    days = [d for d in (_parse_date(s.get("seen_on")) for s in (opp.get("sightings") or [])
                        if isinstance(s, dict)) if d]
    if days:
        return min(days)
    return _parse_date(opp.get("created"))


def _item_first_seen(item):
    return _parse_date(item.get("queued_at"))


def closed_event(recs, run_id):
    """The ONE effective `drain closed` event of `run_id`: its own close when one exists, else the
    close written on its behalf (`on_behalf_of`), else None. The only reader of closes (N1)."""
    own = behalf = None
    for r in recs:
        if r.get("event") == "drain" and r.get("phase") == "closed" and r.get("run_id") == run_id:
            if r.get("on_behalf_of"):
                behalf = r
            else:
                own = r
    return own or behalf


def _is_item(row):
    return isinstance(row, dict) and row.get("kind") == "capture-role"


def _fmt_n(n):
    return "{:,}".format(int(n))


def _age(since, today):
    return (today - since).days if since is not None else None


# ----------------------------------------------------------------------------------------------
# the role's identity (N6)
# ----------------------------------------------------------------------------------------------

_WHAT_RE = re.compile(r"^Capture role: (?P<title>.+) at (?P<company>.+?) \((?P<loc>.*)\), seen .+? pass: \S+$",
                      re.DOTALL)


def item_company_title(item):
    """`(company, title)` read off a capture item's `what` text, or `(None, None)`. The item stores no
    structured pair; its `role.role_key` is the hash of the same normalised pair."""
    m = _WHAT_RE.match(str(item.get("what") or ""))
    if not m:
        return None, None
    return m.group("company").strip(), m.group("title").strip()


def item_urls(item):
    """Every address an open capture item is listed at: its `ref`, then each sibling listing."""
    urls = [item.get("ref")]
    urls += [s.get("url") for s in (item.get("siblings") or []) if isinstance(s, dict)]
    return [u for u in urls if isinstance(u, str) and u.strip()]


class RoleIndex(object):
    """The lookups `role_key` needs, built ONCE for a set of opportunity rows. A caller that keys many
    items builds one (`B1` imports this) instead of calling `role_key` per item with a fresh scan."""

    def __init__(self, opps, companies=None):
        self.opps = list(opps or [])
        self.companies = list(companies or [])
        self.by_url = collections.defaultdict(list)
        self.by_company = collections.defaultdict(list)
        for o in self.opps:
            if o.get("company_id"):
                self.by_company[o["company_id"]].append(o)
            urls = [o.get("jd_url")] + [s.get("source_url") for s in (o.get("sightings") or [])
                                         if isinstance(s, dict)]
            for u in urls:
                if isinstance(u, str) and u.strip():
                    self.by_url[u.strip()].append(o)
                    c = _pidx.canonical_job_url(u)
                    if c:
                        self.by_url[c].append(o)

    def _url_candidates(self, url):
        s = str(url).strip()
        out = list(self.by_url.get(s, ()))
        c = _pidx.canonical_job_url(s)
        if c:
            out += self.by_url.get(c, ())
        seen, uniq = set(), []
        for o in out:
            if id(o) not in seen:
                seen.add(id(o))
                uniq.append(o)
        return uniq

    def known_opportunity(self, item):
        """The opportunity row `pipeline_index.find_known_match` says this open item is a sighting
        of, or None: by URL first (the item's address, then each sibling's), then by company + title
        (needs the companies list to resolve the name)."""
        for u in item_urls(item):
            cands = self._url_candidates(u)
            if cands:
                hit = _pidx.find_known_match(cands, url=u)
                if hit:
                    return hit[0]
        company, title = item_company_title(item)
        if company and title and self.companies:
            cid = _pidx.resolve_company(company, self.companies)
            if cid:
                hit = _pidx.find_known_match(self.by_company.get(cid, []), company_id=cid, title=title)
                if hit:
                    return hit[0]
        return None

    def key(self, row):
        if not _is_item(row):
            return str(row.get("id") or "")
        o = self.known_opportunity(row)
        if o is not None:
            return o["id"]
        rk = (row.get("role") or {}).get("role_key") if isinstance(row.get("role"), dict) else None
        if isinstance(rk, str) and rk:
            return "item:" + rk
        company, title = item_company_title(row)
        if company and title:
            return "item:%s|%s" % (_pidx.normalize_company(company), _pidx.normalize_title(title))
        urls = item_urls(row)
        if urls:
            return "item:url:" + (_pidx.canonical_job_url(urls[0]) or urls[0].strip())
        return "item:id:" + str(row.get("id") or "")


def role_key(row, opps, companies=None, index=None):
    """The ONE identity of a role (N6). For an opportunity row it is the row's id. For an open capture
    item it is the id of the opportunity `pipeline_index.find_known_match` returns when there is one,
    else `item:` plus the item's normalised (company, title) key. `capture-batch --link-only` groups
    by it. Pass `companies` so a company + title match can resolve the name; pass `index` (a
    `RoleIndex`) when keying many items."""
    return (index or RoleIndex(opps, companies)).key(row)


# ----------------------------------------------------------------------------------------------
# the snapshot
# ----------------------------------------------------------------------------------------------

def _read_jsonl(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    raise LifecycleError("%s line %d is not valid JSON" % (path, n))
                if not isinstance(row, dict):
                    raise LifecycleError("%s line %d is not an object" % (path, n))
                rows.append(row)
    except FileNotFoundError:
        pass
    return rows


def load_data(root=None):
    """The snapshot of a profile: reads the stores and nothing else, writes nothing. `root` defaults
    to the resolved profile. A missing store is empty; a line that is not JSON raises
    `LifecycleError` naming the file and line (a broken store must not read as an empty one)."""
    if root is None:
        from _root import profile_root
        root = profile_root()
    d = os.path.join(root, "data")
    opps = _read_jsonl(os.path.join(d, "opportunities.jsonl"))
    apps = _read_jsonl(os.path.join(d, "applications.jsonl"))
    by_opp = collections.defaultdict(list)
    for a in apps:
        if a.get("opp_id"):
            by_opp[a["opp_id"]].append(a)
    for o in opps:
        o["_applications"] = by_opp.get(o.get("id"), [])
    import deferred as _deferred
    items = _deferred.replay(_read_jsonl(os.path.join(d, "pending_actions.jsonl")))
    cfg = {}
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
    except FileNotFoundError:
        pass
    except ValueError:
        raise LifecycleError("%s is not valid JSON" % os.path.join(root, "config.json"))
    try:
        recs = _journal.read(root)
    except _journal.JournalError as e:
        raise LifecycleError("the run journal cannot be read: %s" % e)
    return {"root": root, "opportunities": opps, "applications": apps,
            "companies": _read_jsonl(os.path.join(d, "companies.jsonl")), "items": items,
            "journal": recs, "config": cfg if isinstance(cfg, dict) else {},
            "profile": _read_profile(root)}


def _read_profile(root):
    """The merged profile `profile.load()` returns (config.json, then user.json over it), read from `root`, or
    None when either file is absent or unreadable. None makes NOTHING stale: an unreadable profile must never
    make every stored screen look stale (the 0.81 guard, kept). Called once per snapshot, by `load_data`."""
    merged = {}
    for name in ("config.json", "user.json"):
        try:
            with open(os.path.join(root, name), encoding="utf-8") as fh:
                blob = json.load(fh)
        except (OSError, ValueError):
            return None
        if not isinstance(blob, dict):
            return None
        merged.update(blob)
    return merged


# ----------------------------------------------------------------------------------------------
# the context
# ----------------------------------------------------------------------------------------------

class Ctx(object):
    """Everything `stage()` reads besides the row itself. Build it with `context(data, now)`."""

    def __init__(self, data, now):
        self.data = data
        self.now = _dt(now)
        self.today = self.now.date()
        self.recs = list(data.get("journal") or [])
        self.cfg = data.get("config") or {}
        prof = data.get("profile")
        self.profile = prof if isinstance(prof, dict) else None     # the merged profile, built once per snapshot
        self.opps = [o for o in (data.get("opportunities") or []) if isinstance(o, dict)]
        self.opps_by_id = {o.get("id"): o for o in self.opps if o.get("id")}
        self.items = [i for i in (data.get("items") or []) if _is_item(i)]
        self.items_by_id = {i["id"]: i for i in self.items if i.get("id")}
        self.open_items = [i for i in self.items if i.get("status") == "pending"]
        self._build_runs()
        self._build_cutover()
        self._build_admissions()
        self._build_readmits()
        self.release_at = _rel.pin_instant(self.recs)   # 0.94.0 (dev 1062): the release instant; None = no pin, 0.93.0's rules
        self.released = set()                      # unit keys the first look released from the company question (filled as stages are computed)
        self.index = RoleIndex(self.opps, data.get("companies"))
        self.companies_by_id = {c.get("id"): c for c in (data.get("companies") or [])
                                if isinstance(c, dict) and c.get("id")}
        self._build_groups()
        self.drop_pane_era = True      # dev 1237 (`render_failed_stops` alone turns this off)
        self._stage_cache = {}
        self._unit_cache = None

    # --- runs (N1) -------------------------------------------------------------------------------
    def _build_runs(self):
        runs = {}
        for r in self.recs:
            rid = r.get("run_id")
            if not rid or r.get("event") == "fired":
                continue
            run = runs.setdefault(rid, {"id": rid, "start": None, "end": None, "planned": None,
                                        "own": [], "last_at": None})
            if r.get("on_behalf_of"):
                continue                       # a close written for a run is not the run's own event
            run["own"].append(r)
            at = _parse_at(r.get("at"))
            if at is not None and (run["last_at"] is None or at > run["last_at"]):
                run["last_at"] = at
            ev = r.get("event")
            if ev == "start":
                run["start"] = r
            elif ev == "end":
                run["end"] = r
            elif ev == "drain" and r.get("phase") == "planned":
                run["planned"] = r
        self.liveness_hours = _ck.liveness_hours(self.cfg)         # dev #836: the profile's own window (default 8)
        horizon = self.now - datetime.timedelta(hours=self.liveness_hours)
        for rid, run in runs.items():
            closed = closed_event(self.recs, rid)
            run["closed"] = closed
            if run["end"] is not None:
                run["over"], run["over_reason"] = True, "end"
            elif run["last_at"] is None or run["last_at"] < horizon:
                run["over"], run["over_reason"] = True, "liveness"
            else:
                run["over"], run["over_reason"] = False, None
            run["done"] = run["over"] or closed is not None
            if closed is not None and not closed.get("on_behalf_of"):
                run["done_at"] = _parse_at(closed.get("at")) or run["last_at"]
            elif run["end"] is not None:
                run["done_at"] = _parse_at(run["end"].get("at")) or run["last_at"]
            elif closed is not None:
                run["done_at"] = _parse_at(closed.get("at")) or run["last_at"]
            else:
                run["done_at"] = run["last_at"]
            st = _parse_at((run["start"] or {}).get("at")) or _parse_at((run["planned"] or {}).get("at"))
            run["start_at"] = st
        self.runs = runs

    # --- the cutover (N15, N22) -------------------------------------------------------------------
    def _build_cutover(self):
        starts = [r for r in self.recs if r.get("event") == "start" and not r.get("on_behalf_of")]
        target = version_tuple(ENGINE_CUTOVER)

        def older(r):
            e = r.get("engine")
            if not e:
                return True
            try:
                return version_tuple(e) < target
            except ValueError:
                return True

        self.cutover_kind, self.cutover = "neg_inf", None
        if any(older(r) for r in starts):
            new = sorted((r for r in starts if not older(r)),
                         key=lambda r: str(r.get("at") or ""))
            new = [r for r in new if _parse_at(r.get("at"))]
            if new:
                self.cutover_kind, self.cutover = "date", _parse_at(new[0]["at"]).date()
            else:
                self.cutover_kind = "pos_inf"
        # engine skew (section 9.1): two engines among the starts of the last SKEW_DAYS days, or a
        # post-cutover start that names none
        recent = [r for r in starts if (_parse_at(r.get("at")) or datetime.datetime.min)
                  >= self.now - datetime.timedelta(days=SKEW_DAYS)]
        versions = set()
        none_after_cutover = False
        for r in recent:
            e = r.get("engine")
            if e:
                versions.add(str(e))
            elif self.cutover_kind == "date" and (_parse_at(r.get("at")) or datetime.datetime.min).date() \
                    >= self.cutover:
                none_after_cutover = True

        def vkey(v):
            try:
                return (0, version_tuple(v))
            except ValueError:
                return (1, (0, 0, 0), v)

        self.skew = []
        if len(versions) >= 2 or none_after_cutover:
            self.skew = sorted(versions, key=vkey) + (["(none)"] if none_after_cutover else [])

    def is_legacy(self, seen):
        """Was a role first seen strictly BEFORE the cutover's date? A role seen on the cutover day is
        not legacy (N22). With no cutover to measure from (-inf) nothing is legacy; while every start
        is older (+inf) everything is; an unknown first-seen date counts as old."""
        if self.cutover_kind == "neg_inf":
            return False
        if self.cutover_kind == "pos_inf":
            return True
        return seen is None or seen < self.cutover

    # --- admissions -------------------------------------------------------------------------------
    def _build_admissions(self):
        planned = []
        for i, r in enumerate(self.recs):
            if r.get("event") == "drain" and r.get("phase") == "planned" and not r.get("on_behalf_of"):
                planned.append((str(r.get("at") or ""), i, r))
        planned.sort(key=lambda t: (t[0], t[1]))
        self.admitted_by = collections.defaultdict(list)       # id -> [run id, oldest first]
        self.planned_order = [t[2] for t in planned]
        self.planned_at = {}                                   # run id -> when its plan was written (a datetime)
        for _at, _i, r in planned:
            self.planned_at.setdefault(r["run_id"], _parse_at(r.get("at")))
        for _at, _i, r in planned:
            adm = r.get("admitted") or {}
            for i in list(adm.get("opps") or []) + list(adm.get("items") or []):
                if r["run_id"] not in self.admitted_by[i]:
                    self.admitted_by[i].append(r["run_id"])

    def _build_readmits(self):
        """`self.readmits`: `[(at, frozenset(ids))]`, ONE entry per `by`. Events written by the same migration are read as one:
        the union of their ids, at the earliest `at` (design section 9 step 6, R2-S7). An event whose `at` cannot be read
        counts for nothing, and one with no readable ids is skipped (the journal reader refuses both; a hand-built snapshot
        may carry them)."""
        merged = {}
        for r in self.recs:
            if r.get("event") != "readmit" or r.get("on_behalf_of"):
                continue
            at = _parse_at(r.get("at"))
            ids = r.get("ids")
            if at is None or not isinstance(ids, list):
                continue
            slot = merged.setdefault(str(r.get("by")), [at, set()])
            try:
                if at < slot[0]:
                    slot[0] = at
            except TypeError:                       # a zone-aware `at` beside a naive one: keep the first
                pass
            slot[1].update(i for i in ids if isinstance(i, str))
        self.readmits = [(at, frozenset(ids)) for _by, (at, ids) in sorted(merged.items())]

    def readmitted_at(self, ids):
        """The `at` a `readmit` event naming any of `ids` took effect (the earliest such, after the union rule), else None."""
        hits = [at for at, named in self.readmits if any(i in named for i in ids)]
        try:
            return min(hits) if hits else None
        except TypeError:
            return hits[0]

    def admissions(self, ids):
        """The distinct run ids that admitted any of `ids`, oldest planned first."""
        order = {r["run_id"]: n for n, r in enumerate(self.planned_order)}
        runs = set()
        for i in ids:
            runs.update(self.admitted_by.get(i, ()))
        return sorted((r for r in runs if r in order), key=lambda r: order[r])

    # --- groups (N6) ------------------------------------------------------------------------------
    def _build_groups(self):
        self.item_key = {}
        self.groups = collections.OrderedDict()               # "item:..." key -> [items, oldest first]
        self.opp_items = collections.defaultdict(list)        # opp id -> [items that are its sightings]
        for it in sorted(self.open_items, key=lambda i: (str(i.get("queued_at") or ""), str(i.get("id")))):
            k = self.index.key(it)
            self.item_key[it["id"]] = k
            if k.startswith("item:") or k not in self.opps_by_id:
                self.groups.setdefault(k, []).append(it)
            else:
                self.opp_items[k].append(it)

    # --- facts ------------------------------------------------------------------------------------
    def attempts(self, opp):
        try:
            return _jd.standing(opp)             # 0.94.0 (dev 1063): the reads that STAND; a withdrawn read is no read
        except _jd.JdReadError as e:
            raise _Unclassified("jd_read: %s" % e)

    def page_attempts(self, opp):
        """The attempts at the PAGE: every one but a `not-attempted` (`pane-hidden`), which says the page was never
        read. Progress ("captured" / "reading") and the settled outcomes read these, never the others."""
        return [a for a in self.attempts(opp) if _jd.is_page_attempt(a)]

    def screen(self, opp):
        """`(kind, rules, inputs, on)` of the stored screen, or None when there is none.
        kind is keep | provisional | review | remove."""
        sc = opp.get("screen")
        if sc is None:
            return None
        if not isinstance(sc, dict) or not isinstance(sc.get("verdict"), str):
            raise _Unclassified("screen=%r" % (sc,))
        v = sc["verdict"]
        inputs = sc.get("inputs")
        if inputs is not None and inputs not in ("card", "jd", "candidate"):
            raise _Unclassified("screen.inputs=%r" % (inputs,))
        on = _parse_date(sc.get("on"))
        if v in ("keep", "provisional"):
            return v, (), inputs, on
        m = _SCREEN_RE.match(v)
        if not m:
            raise _Unclassified("screen.verdict=%r" % (v,))
        return m.group(1), tuple(m.group(2).split(",")), inputs, on

    # --- the working-stage mapping ----------------------------------------------------------------
    def run_start_date(self, rid):
        run = self.runs.get(rid)
        st = run["start_at"] if run else None
        return st.date() if st else None

    def outcome(self, rid, ids):
        """How the admission by run `rid` of the role identified by `ids` ENDED: None when it finished,
        else the cause. Only meaningful for a run that is done."""
        run = self.runs[rid]
        closed = run["closed"]
        if closed is not None:
            left = closed.get("left") or {}
            for i in ids:
                if i in left:
                    return left[i]
            return None
        return "cause-not-recorded" if run["end"] is not None else "run-died"

    def retry_stop(self, adm, ids):
        """`(True, text)` when the role's most recent ended admissions are a chain that stops the
        unattended retry (N4), else `(False, "")`. `adm` is the role's admitting runs, oldest first."""
        history = []
        for rid in adm:
            if not self.runs[rid]["done"]:
                continue
            history.append(self.outcome(rid, ids))
        run_chain, role_chain = [], []
        for c in reversed(history):
            if c is not None and CAUSE_CLASS.get(c) == "run":
                run_chain.append(c)
            else:
                break
        for c in reversed(history):
            if c is not None and CAUSE_CLASS.get(c) == "role" and c != "site-not-allowed":
                role_chain.append(c)
            else:
                break
        for chain, need in ((run_chain, RETRY_STOP_RUN_CLASS), (role_chain, RETRY_STOP_ROLE_CLASS)):
            if len(chain) >= need:
                counts = collections.Counter(chain)
                text = ", ".join("%s ×%d" % (c, n) for c, n in
                                 sorted(counts.items(), key=lambda t: (-t[1], t[0])))
                return True, text
        return False, ""

    def held_chain(self, adm, ids):
        """The role's trailing consecutive ENDED admissions whose close cause is environment-class, newest first
        (`[]` when its latest ended admission was anything else). At `HELD_ROUTE_AFTER` the role goes to YOUR READ."""
        history = [self.outcome(rid, ids) for rid in adm if self.runs[rid]["done"]]
        chain = []
        for c in reversed(history):
            if c is not None and CAUSE_CLASS.get(c) == "environment":
                chain.append(c)
            else:
                break
        return chain

    def fit_victim(self, rid, ids):
        """Was the admission by run `rid` of the role identified by `ids` one that dev #861 stopped for no fault of the role's?
        ALL of: the run is done and its close left the role as `agent-returned-nothing`; its `start` record names a READABLE
        engine older than `FIT_VERB_ENGINE` (a missing or unreadable engine is NOT older here, unlike the cutover's reading:
        counting it as older would drop that run's closes on every evaluation, so a role that really keeps failing would never
        retry-stop, and the attended `## Drain` recovery reaches it instead); and the run's research dispatch named the role,
        so the researcher could not have written `fit` through any path. The caller adds the fourth condition, that the role is
        still exactly where #861 left it (`screened`)."""
        run = self.runs[rid]
        if not run["done"] or self.outcome(rid, ids) != "agent-returned-nothing":
            return False
        engine = (run["start"] or {}).get("engine")
        if not engine:
            return False
        try:
            if not version_tuple(engine) < version_tuple(FIT_VERB_ENGINE):
                return False
        except ValueError:
            return False
        return bool(set(ids) & _agent_rows(self.recs, rid, ("research",)))

    def working(self, progress, ids, seen, key, latest_attempt, rules_changed=False, release_at=None):
        """Turn a role's PROGRESS stage into what a surface shows (section 2.2, "the admission rule").

        `rules_changed` is True for a role that is at `read` only because its stored screen is stale against
        today's profile. An admission that FINISHED it was about the old rules, so it is dropped (and with it
        the history before it): the owner editing their profile does not turn a finished admission into
        `cause-not-recorded`. What remains is admissions that left it unfinished, which are real failures,
        or nothing, and then the role is `waiting` with `detail == "rules-changed"`, never `legacy-backlog`.

        `release_at` (0.94.0, dev 1062, design 3.3) is the release instant for a role the first look RELEASED: an admission planned at or
        before it does not count, and the role is never `legacy-backlog`, so the released backlog is no process failure."""
        adm = self.admissions(ids)
        readmitted = False
        re_at = self.readmitted_at(ids)
        if re_at is not None:
            # a `readmit` puts the role back into intake: the admissions planned at or before it no longer count
            kept = []
            for rid in adm:
                planned = self.planned_at.get(rid)
                try:
                    dropped = planned is not None and planned <= re_at
                except TypeError:
                    dropped = False
                if dropped:
                    readmitted = True
                else:
                    kept.append(rid)
            adm = kept
        if release_at is not None:
            adm = _rel.after(adm, self.planned_at, release_at)
        if progress == "screened":
            # dev #861: a role the researcher was dispatched for under an engine that had no `fit` writer was closed
            # `agent-returned-nothing` through no fault of its own. Those admissions no longer count, so the role is
            # `waiting` (`readmitted`) and is researched again unattended (the same derived shape as the `readmit` drop above).
            kept = [rid for rid in adm if not self.fit_victim(rid, ids)]
            if len(kept) != len(adm):
                readmitted = True
            adm = kept
        if self.drop_pane_era:      # dev 1237: the retired pane's last page failure stops counting, and the history before it (the shape of a `readmit`)
            kept = _hidden.since_own_browser(self, adm, ids)
            readmitted, adm = readmitted or len(kept) < len(adm), kept
        if rules_changed:
            last_finished = -1
            for n, rid in enumerate(adm):
                if self.runs[rid]["done"] and self.outcome(rid, ids) is None:
                    last_finished = n
            adm = adm[last_finished + 1:]
        returned = False
        if latest_attempt is not None and latest_attempt["outcome"] == "read" \
                and latest_attempt["via"] == "candidate":
            at = _jd.parse_at(latest_attempt["at"])
            if not adm:
                returned = True
            else:
                done_at = self.runs[adm[-1]]["done_at"]
                returned = self.runs[adm[-1]]["done"] and (done_at is None or at > done_at)
        if adm:
            last = self.runs[adm[-1]]
            if not last["done"]:
                return Stage(progress, False, self.run_start_date(adm[-1]), None, "", key)
            if returned:
                return Stage("waiting", False, seen, None, "returned", key)
            since = self.run_start_date(adm[0]) or seen
            cause = self.outcome(adm[-1], ids) or "cause-not-recorded"
            held = self.held_chain(adm, ids)
            if len(held) >= HELD_ROUTE_AFTER:
                # derived, never stored (like `retry-stopped`): only the candidate's own read, or an ATTENDED run
                # (`drain_plan`), takes it from here
                counts = collections.Counter(held)
                text = ", ".join("%s ×%d" % (c, n) for c, n in sorted(counts.items(), key=lambda t: (-t[1], t[0])))
                return Stage("your-read", False, since, held[0], text, key)
            stop, text = self.retry_stop(adm, ids)
            if stop:
                return Stage(PROGRESS_TO_FAILURE[progress], True, since, "retry-stopped", text, key)
            return Stage(PROGRESS_TO_FAILURE[progress], True, since, cause, "", key)
        if returned:
            return Stage("waiting", False, seen, None, "returned", key)
        if rules_changed:
            return Stage("waiting", False, seen, None, "rules-changed", key)
        if self.is_legacy(seen) and release_at is None:
            return Stage(PROGRESS_TO_FAILURE[progress], True, seen, "legacy-backlog", "", key)
        if readmitted:
            return Stage("waiting", False, seen, None, "readmitted", key)
        return Stage("waiting", False, seen, None, "", key)

    # --- the owner's criteria (jobsearch 0.97.0, design 3.5; no company approval) ----------------------
    def company_status(self, company_id):
        """`passed`, `watching` or None (`admission/release.py`)."""
        return _rel.company_status(self.companies_by_id, company_id)

    def item_company_id(self, items, opp=None):
        """The company id of a role's own row `opp`, or (no row) the one its open capture item(s) name, or None (`admission/release.py`)."""
        return opp.get("company_id") if opp is not None else _rel.item_company_id(items, self.companies_by_id, item_company_title, _pidx.resolve_company)

    def look(self, opp):
        """The first look at a role's card against today's profile (`reach/first_look.py`; never stored). A snapshot with no readable profile
        is `no-criteria`, which waits loudly (`criteria not checked`) and never passes a role."""
        pf, geo = _rules()
        return _look.look_at(opp, self.profile, pf._title_rule, pf.screen_comp, geo, _pidx.listing_places, lambda loc, p: pf._sc.geo(loc, p, pf._geo_module(), None))

    def company_verdict(self, cid, row):
        """`(action, detail)` for a role at company `cid` (`admission/release.py`, design 3.5), or None. `row` is the opportunity, or None for
        an open capture item that is not yet a row: it has no card to judge, so a `passed` company passes it and every other item is left as it is
        (it is captured, and judged on its card). Without a pin (`release_at`) nothing is judged."""
        if self.release_at is None:
            return None
        status = self.company_status(cid)
        pursued = _rel.pursued_company(self.companies_by_id, cid)
        if row is None:
            return (_rel.PASS, _rel.COMPANY) if status == "passed" else None
        return _rel.verdict(status, pursued, lambda: self.look(row))

    def apply_verdict(self, st, v, since, key):
        """`st` after the verdict `v`: passed with its detail, a waiting role released (`criteria`; its key joins `released`) or left waiting with
        `criteria not checked`."""
        if v is None:
            return st
        if v[0] == _rel.PASS:
            return _rel.passed(st, v[1], since)
        if v[0] == _rel.UNCHECKED:
            return _rel.unchecked(st)
        self.released.add(key)
        return _rel.released(st)

    # --- stage of an opportunity ------------------------------------------------------------------
    def opp_ids(self, opp):
        ids = [opp.get("id")]
        cap = opp.get("capture")
        if isinstance(cap, dict) and cap.get("item"):
            ids.append(cap["item"])
        return [i for i in ids if i]

    def rules_stale(self, opp):
        """Is the role's stored screen title- or comp-stale against today's merged profile? False with no
        profile (an unreadable one included), so a profile that cannot be read never makes every screen look
        stale. Cheap: the hashes are of one profile built once per snapshot, never one per role."""
        prof = self.profile
        if prof is None:
            return False
        _pf = _rules()[0]
        try:
            return bool(_pf.screen_is_title_stale(opp.get("screen"), prof)
                        or _pf.screen_is_comp_stale(opp.get("screen"), opp, prof))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise _Unclassified("screen staleness cannot be read: %s" % e)

    def settled_or_progress(self, opp):
        """`(Stage, None)` when a Step-1 row matches, else `(None, progress)`. Raises `_Unclassified`.
        A role whose screen is stale (`rules_stale`) is `(None, "read")` here, so the one re-screen path
        (`record.py read-batch`) and `close_result` see it as unfinished."""
        st, progress, _stale = self._settle(opp)
        return st, progress

    def _settle(self, opp):
        """`(Stage, None, False)`, or `(None, progress, rules_changed)`: `rules_changed` is True only when
        the role is at `read` BECAUSE its stored screen is stale."""
        key = str(opp.get("id") or "")
        if _pidx.is_folded(opp):
            return Stage("folded", False, None, None, str(opp.get("duplicate_of")), key), None, False
        status, verdict = opp.get("status"), opp.get("verdict")
        if status not in OPP_STATUSES:
            raise _Unclassified("status=%r" % (status,))
        if verdict is not None and verdict not in OPP_VERDICTS:
            raise _Unclassified("verdict=%r" % (verdict,))
        if status not in NON_TERMINAL_STATUSES or opp.get("stage") == "closed" or verdict == "pass":
            return Stage("ended", False, None, None, "", key), None, False
        apps = opp.get("_applications") or ()
        if (verdict in ("pursue", "parked") or status in LIVE_OPP_STATUSES
                or any(a.get("status") in SUBMITTED_APP_STATUS for a in apps)):
            return Stage("decided", False, None, None, "", key), None, False
        atts = self.page_attempts(opp)               # a `not-attempted` attempt is no try at the page (0.85.0)
        latest = _jd.latest_of(atts)
        reads = sorted((a for a in atts if a["outcome"] == "read"), key=lambda a: a["at"])
        latest_read = reads[-1] if reads else None
        legacy_read = latest_read is not None and latest_read["via"] == "legacy"
        sc = self.screen(opp)
        trusted_input = False                      # is the stored screen a JD-input screen?
        stale_removal = False
        if sc is not None:
            kind, rules, inputs, on = sc
            if inputs in ("jd", "candidate"):
                read_day = _jd.parse_at(latest_read["at"]).date() if latest_read else None
                trusted_input = latest_read is not None and (on is None or read_day is None
                                                             or on >= read_day)
            elif inputs is None:
                trusted_input = legacy_read
            # (card: never)
            if kind == "remove":
                if ((latest_read is not None if inputs in ("jd", "candidate") else inputs is None)    # 0.94.0 (dev 1063): a removal on a read's inputs needs a read that STANDS
                        or (inputs not in ("jd", "candidate") and all(r in CARD_SAFE_RULES for r in rules))):
                    if not self.rules_stale(opp):
                        return Stage("removed", False, None, None, ",".join(rules), key), None, False
                    stale_removal = True           # removed under other rules: re-screen it, do not trust it
        # dev #871: a role the employer-posting check has CLOSED (two signals of different classes, one a render:
        # `posting_check.closed_by`) is `gone`. The strict parser refuses a `closed` value whose signals fail that
        # rule, so this cannot settle on one signal. Placed after `folded`, `ended`, `decided` and `removed`, so a
        # pursued role is never demoted by it.
        # A value the parser REFUSES settles nothing here: it is not read as closed (a one-signal `closed` never
        # makes `gone`) and it does not move the role out of its group (`your_move.posting_label` flags it
        # `unreadable`, and a flag is information, never a group change; `validate_data` names it too). The design
        # asked for `unclassified` (design-stage-honesty.md 4.4), which would take a ready role out of Decide for a
        # field only the label surface reads; that conflicts with test_posting_label_surfaces and is reported.
        try:
            ep = _pc.parse(opp.get("employer_posting"))
        except _pc.PostingFieldError:
            ep = None
        if ep is not None and ep.state == "closed":
            newest = max(ep.signals, key=lambda sg: sg.get("on") or "") if ep.signals else {}
            return (Stage("gone", False, _parse_date(ep.closed_on), "closed",
                          str(newest.get("evidence") or ""), key), None, False)
        if latest is not None and latest["outcome"] != "read":
            cls = _jd.outcome_class(latest["outcome"])
            since = _jd.parse_at(latest["at"]).date()
            text = str((latest["evidence"] or {}).get("text") or (latest["evidence"] or {}).get("legacy") or "")
            if cls == "terminal":
                return Stage("gone", False, since, latest["outcome"], text, key), None, False
            if cls == "candidate":
                return Stage("your-read", False, since, latest["outcome"], text, key), None, False
        if latest_read is None:
            return None, ("captured" if not atts else "reading"), False
        if stale_removal:
            return None, "read", True
        if sc is not None and trusted_input:
            kind = sc[0]
            if kind in ("review", "keep") and self.rules_stale(opp):
                return None, "read", True          # computed under other title/comp rules: not screened
            if kind == "review":
                return Stage("ready", False, None, None, ",".join(sc[1]), key), None, False
            if kind == "keep":
                read_day = _jd.parse_at(latest_read["at"]).date()
                if self.researched(opp, read_day):
                    return Stage("ready", False, None, None, "", key), None, False
                return None, "screened", False
        return None, "read", False

    @staticmethod
    def researched(opp, read_day):
        fit = opp.get("fit")
        if not isinstance(fit, dict):
            return False
        req = fit.get("requirements")
        on = _parse_date(fit.get("analyzed_on"))
        return bool(isinstance(req, list) and req and on is not None and read_day is not None
                    and on >= read_day)

    def stage_of_opp(self, opp):
        k = ("opp", opp.get("id"), id(opp))
        if k in self._stage_cache:
            return self._stage_cache[k]
        key = str(opp.get("id") or "")
        try:
            st, progress, stale = self._settle(opp)
            if st is None:
                atts = self.page_attempts(opp)
                v = None if any(a["outcome"] == "read" for a in self.attempts(opp)) else self.company_verdict(opp.get("company_id"), opp)
                st = self.working(progress, self.opp_ids(opp), first_seen(opp), key, _jd.latest_of(atts), rules_changed=stale,
                                  release_at=self.release_at if v and v[0] == _rel.RELEASE else None)
                st = self.apply_verdict(st, v, first_seen(opp), key)
        except _Unclassified as e:
            st = Stage("unclassified", True, first_seen(opp), "unclassified", e.detail, key)
        self._stage_cache[k] = st
        return st

    # --- stage of an item group -------------------------------------------------------------------
    def stage_of_group(self, key):
        k = ("group", key)
        if k in self._stage_cache:
            return self._stage_cache[k]
        items = self.groups[key]
        ids = [i["id"] for i in items]
        seen = min((d for d in (_item_first_seen(i) for i in items) if d), default=None)
        st = self.working("admitted", ids, seen, key, None)
        st = self.apply_verdict(st, self.company_verdict(self.item_company_id(items), None), seen, key)
        self._stage_cache[k] = st
        return st

    def stage_of_item(self, item):
        k = self.item_key.get(item.get("id"))
        if k is None:
            k = self.index.key(item)
        if k in self.opps_by_id and not k.startswith("item:"):
            return self.stage_of_opp(self.opps_by_id[k])
        if k in self.groups:
            return self.stage_of_group(k)
        raise LifecycleError("capture item %r is not an open item of this snapshot" % item.get("id"))

    # --- units ------------------------------------------------------------------------------------
    def units(self):
        if self._unit_cache is None:
            out = []
            for o in self.opps:
                st = self.stage_of_opp(o)
                rows = [o] + list(self.opp_items.get(o.get("id"), ()))
                out.append(Unit(st.key, rows, st, st.name == "folded"))
            for k, items in self.groups.items():
                out.append(Unit(k, list(items), self.stage_of_group(k), False))
            self._unit_cache = out
        return self._unit_cache

    def unit_ids(self, unit):
        """The ids a drain plan admits for this role, as `(opps, items)`."""
        if unit.key in self.groups:
            return [], [i["id"] for i in unit.rows]
        return [unit.key], []


def _rules():
    """`(the profile module, geo_screen.screen)`, imported on first use: `profile` resolves a profile root when it is imported, so a snapshot
    with no profile never loads it. ONE import of an entry point serves both (`geo_screen` imports `profile` itself), so this file's count of
    them (`check_segmentation` G5.L2) does not grow."""
    import geo_screen as _geo
    return _geo._profile, _geo.screen


def context(data, now):
    """The `Ctx` for a snapshot at `now` (a datetime or date, passed in and never read from the clock)."""
    return Ctx(data, now)


# the `detail` of a retry-stopped role whose stopping chain is ONLY `render-failed` (`Ctx.retry_stop` formats it
# "%s ×%d"); a chain with any other cause in it reads "challenge ×1, render-failed ×1" and does not match
_RENDER_FAILED_ONLY_RE = re.compile(r"^render-failed ×\d+$")


def render_failed_stops(ctx):
    """`[(unit key, ids)]`: every role the retry-stop gave up on whose stopping chain is `render-failed` and nothing else,
    sorted by key (0.85.0, dev #840 / public #181; design section 9 step 2). The selection is the lifecycle's own
    logic (`Stage.cause == "retry-stopped"` and its detail), never a second reading of the journal, so `m_0_85_0_readmit_
    render_failed` re-admits exactly the roles the retry-stop abandoned. `ids` is every id a run could have admitted the
    role under: the opportunity id and its capture item for a role, the item ids for an item group. A mixed chain is not
    returned (a role whose pages also challenged is a genuinely bad page, not the hidden-pane class)."""
    ctx.drop_pane_era, ctx._unit_cache, ctx._stage_cache = False, None, {}     # the released 0.85.0 migration keeps selecting what it always selected
    out = []
    for u in ctx.units():
        st = u.stage
        if u.folded or st.name == "unclassified" or not st.failure or st.cause != "retry-stopped":
            continue
        if not _RENDER_FAILED_ONLY_RE.match(st.detail or ""):
            continue
        opp_ids, item_ids = ctx.unit_ids(u)
        ids = opp_ids + item_ids + [i for o in opp_ids for i in ctx.opp_ids(ctx.opps_by_id[o])[1:]]
        out.append((u.key, list(dict.fromkeys(ids))))
    return sorted(out)


def stage(row, ctx):
    """The `Stage` of one opportunity row or one OPEN capture item. An item that is a sighting of a
    known role has that role's stage."""
    if _is_item(row):
        return ctx.stage_of_item(row)
    return ctx.stage_of_opp(row)


def pipeline(data, now):
    """`[(row, Stage)]` for every opportunity AND every open capture item. A row no stage rule
    matches is `Stage("unclassified", failure=True, ...)`, never an exception (N6)."""
    ctx = Ctx(data, now)
    out = [(o, ctx.stage_of_opp(o)) for o in ctx.opps]
    out += [(i, ctx.stage_of_item(i)) for i in ctx.open_items]
    return out


def roles(data, now):
    """`[Unit]`: one per ROLE (N6). Every count a surface prints is a count of these."""
    return Ctx(data, now).units()


def watch_missing(opp):
    """`[]` when the role's stage, read WITHOUT journal context, is `ready` or `decided`; else
    `[stage name]`. The one input `posting_check.in_watch_list` takes."""
    ctx = Ctx({"opportunities": [opp], "journal": [], "items": [], "companies": [], "config": {}},
              datetime.datetime(2000, 1, 1))
    st = ctx.stage_of_opp(opp)
    return [] if st.name in ("ready", "decided") else [st.name]


# ----------------------------------------------------------------------------------------------
# intake: the plan (IN1, N2, N7, N8)
# ----------------------------------------------------------------------------------------------

def _setting(cfg, key):
    try:
        return _ck.describe(cfg, key)[0]
    except KeyError:
        return None


def intake_setting(cfg):
    """The COMPANIES one run admits: `INTAKE_DEFAULT` (10; dev #834, 0.86.0). 0.97.0 retired the setting that carried it, so `cfg` is no longer
    read; an attended drain may still pass `--intake`."""
    return INTAKE_DEFAULT


def new_percent_setting(cfg):
    """`search.intake_new_percent` (0..100, default 50)."""
    v = _setting(cfg, INTAKE_NEW_PERCENT_KEY)
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 100 else 50


def lane_setting(cfg, key):
    """A role-first key (`search.matching_roles_per_run`, `search.open_decisions_max`) in its registered range, else its default (0.94.0)."""
    default, _kind, (lo, hi), _why = _ck.metadata(key)
    v = _setting(cfg, key)
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else default


def per_role_s(recs):
    """`(seconds, source)`: the median `per_role_s` of this profile's last PER_ROLE_WINDOW own `closed`
    events with `finished >= PER_ROLE_MIN_FINISHED` (source `measured`), else PER_ROLE_S_DEFAULT
    (source `default estimate`) until that many exist (N7)."""
    rows = [r for r in recs if r.get("event") == "drain" and r.get("phase") == "closed"
            and not r.get("on_behalf_of") and isinstance(r.get("per_role_s"), (int, float))
            and (r.get("finished") or 0) >= PER_ROLE_MIN_FINISHED]
    rows.sort(key=lambda r: str(r.get("at") or ""))
    rows = rows[-PER_ROLE_WINDOW:]
    if len(rows) < PER_ROLE_WINDOW:
        return PER_ROLE_S_DEFAULT, "default estimate"
    vals = sorted(r["per_role_s"] for r in rows)
    mid = vals[len(vals) // 2]
    return max(1, int(round(mid))), "measured"


class Plan(object):
    """What one run admits (section 4.5). `event_fields()` is the `drain planned` event."""

    def __init__(self, **kw):
        self.run_id = None
        self.intake = 0
        self.capacity = 0
        self.capacity_reason = None
        self.render_route = "yes"
        self.attended = False
        self.admitted_opps = []
        self.admitted_items = []
        self.fanout = DRAIN_FANOUT
        self.solo = []
        self.fetch_calls = 0
        self.reserved_new = 0
        self.admitted_by_class = {c: 0 for c in ADMISSION_CLASSES}
        self.excluded_open = {}
        self.waiting_count = 0
        self.waiting_oldest = None
        self.legacy_count = 0
        self.legacy_oldest = None
        self.retry_stopped = []
        self.per_role_s = PER_ROLE_S_DEFAULT
        self.per_role_source = "default estimate"
        self.available = 0
        self.for_fetch = 0
        # dev #834 (0.86.0): intake is counted in COMPANIES. `intake` and `capacity` above stay ROLE counts (the journal
        # keeps their 0.83.0 meaning); these are the company figures that sit beside them (`event_fields()["companies"]`)
        self.company_setting = INTAKE_DEFAULT
        self.admitted_companies = []
        self.considered_companies = 0
        self.capped_companies = 0
        self.split_companies = []
        self.chosen_companies = 0               # companies the setting would admit, before any time or ceiling cut
        self.lane = None                        # 0.94.0 (dev 1062): the `admission.lane.Lane` of a profile with the pin, else None
        self.__dict__.update(kw)

    @property
    def admitted(self):
        return {"opps": list(self.admitted_opps), "items": list(self.admitted_items)}

    @property
    def admitted_roles(self):
        return self.admitted_by_class_total()

    def admitted_by_class_total(self):
        return sum(self.admitted_by_class.values())

    def event_fields(self):
        """The keyword arguments `journal.record_drain(root, run_id, "planned", **fields)` takes."""
        row = dict(intake=self.intake, capacity=self.capacity, capacity_reason=self.capacity_reason,
                   render_route=self.render_route, attended=self.attended, admitted=self.admitted,
                   waiting={"count": self.waiting_count,
                            "oldest": self.waiting_oldest.isoformat() if self.waiting_oldest else None},
                   retry_stopped=list(self.retry_stopped), fanout=self.fanout, solo=list(self.solo),
                   fetch_calls=self.fetch_calls, reserved_new=self.reserved_new,
                   admitted_by_class=dict(self.admitted_by_class),
                   excluded_open=dict(self.excluded_open),
                   companies={"setting": self.company_setting, "admitted": list(self.admitted_companies),
                              "considered": self.considered_companies, "capped": self.capped_companies,
                              "split": list(self.split_companies)})
        if self.lane is not None:                       # 0.94.0: the lane's own figures, only on a profile with the pin
            row["matching"] = self.lane.matching()
        return row

    def lines(self):
        """The text `lifecycle.py --drain-plan` prints. `fanout: N` is what B8's prose reads. `intake` and `capacity` are
        ROLES (what the journal stores); the line after them says how many COMPANIES that is (0.86.0)."""
        n = self.admitted_by_class_total()
        out = ["drain-plan run=%s intake=%d capacity=%d render-route=%s attended=%s"
               % (self.run_id, self.intake, self.capacity, self.render_route,
                  "yes" if self.attended else "no"),
               "companies: %d of %d admitted (setting %d a run%s)"
               % (len(self.admitted_companies), self.considered_companies, self.company_setting,
                  "; %d split" % len(self.split_companies) if self.split_companies else "")]
        out.append("admitted %d roles (%d new · %d retry · %d returned · %d legacy · %d held) "
                   "· reserved_new %d" % (n, self.admitted_by_class["new"],
                                              self.admitted_by_class["retry"],
                                              self.admitted_by_class["returned"],
                                              self.admitted_by_class["legacy"],
                                              self.admitted_by_class["held"], self.reserved_new))
        if self.lane is not None:
            out += self.lane.lines(self.render_route == "no")
        out.append("fanout: %d" % self.fanout)
        out.append("fetch_calls: %d" % self.fetch_calls)
        out.append("solo: %s" % (",".join(self.solo) if self.solo else "-"))
        if self.capacity_reason == "no-render-route":
            out.append("capacity 0: no render route on this surface; run on the desktop")
        elif self.capacity_reason == "time-bound":
            out.append("intake capped at %d of %d companies by measured time (%d s/role, %s)"
                       % (len(self.admitted_companies), self.chosen_companies, self.per_role_s, self.per_role_source))
        elif self.capped_companies:
            out.append("intake capped at %d of %d companies by the %d-role ceiling of one plan"
                       % (len(self.admitted_companies), self.chosen_companies, INTAKE_ROLES_MAX))
        for run, n_ex in sorted(self.excluded_open.items()):
            out.append("excluded %d held by open run %s" % (n_ex, run))
        out.append("waiting: %d%s · legacy backlog: %d%s" % (
            self.waiting_count,
            " (oldest %s)" % self.waiting_oldest.isoformat() if self.waiting_oldest else "",
            self.legacy_count,
            " (oldest %s)" % self.legacy_oldest.isoformat() if self.legacy_oldest else ""))
        if self.retry_stopped:
            out.append("retry-stopped: %s" % ",".join(self.retry_stopped))
        return out


def _yes_no(value):
    if value in (True, "yes"):
        return "yes"
    if value in (False, "no"):
        return "no"
    raise LifecycleError("render route must be yes or no, got %r" % (value,))


def drain_plan(data, now, intake=None, render_route="yes", attended=False, run_id=None):
    """What this run admits, in order (section 4.5, N2, N7, N8). Pure: it writes nothing; the CLI
    appends the `planned` event under the write lock.

      unit       COMPANIES (0.86.0, dev #834, design-network-first.md 3.5): `intake` is `INTAKE_DEFAULT`
                 (1..100, default 10), and the plan admits every waiting role of each company it admits, together, so a
                 company's roles are never split across runs. A company's class is its EARLIEST-class waiting role. A role
                 at a company the owner has not chosen is a candidate only when the first look RELEASED it (the lane); one that fails the
                 look is `passed-by-criteria` and one whose criteria could not be read waits, `criteria not checked`, and is not admitted. A role whose company cannot be resolved counts as a company of
                 its own (it is exactly the role it is). The journal's `intake`, `capacity` and `admitted_by_class` stay
                 ROLE counts; the company figures sit beside them in `companies`
      capacity   the roles the plan may admit: while the sum of the admitted companies' roles fits both
                 floor(DRAIN_BUDGET_S / per_role_s) and the journal's 300-role ceiling. The first company is always
                 admitted, split (its oldest roles first, named in `companies.split`) when it alone does not fit, so a
                 big company never stalls the drain; a later company that does not fit stops the plan (never skipped),
                 and `intake capped at K of N companies` says so. 0 with no render route
      reserve    S = ceil(intake_new_percent x intake / 100) COMPANIES go to new-class companies first while the
                 legacy backlog OR the held class is non-empty (ruling 8; 0.85.0); unused slots fall through
      order      ADMISSION_ORDER (retry, returned, legacy, held, new), oldest first within a class; the
                 reservation is applied before it. `held` (0.85.0) is a role whose read could not happen for an
                 environment cause (the page was never read): attended or not, it is admitted in that class, and a
                 role routed to YOUR READ by `HELD_ROUTE_AFTER` such closes is admitted again ONLY by an attended plan
      exclusion  an id another OPEN run's plan already admitted is never admitted again (N2)
    """
    ctx = Ctx(data, now)
    cfg = ctx.cfg
    intake = intake_setting(cfg) if intake is None else intake
    if not isinstance(intake, int) or isinstance(intake, bool) or not INTAKE_MIN <= intake <= INTAKE_MAX:
        raise LifecycleError("intake must be an integer %d..%d (companies), got %r" % (INTAKE_MIN, INTAKE_MAX, intake))
    route = _yes_no(render_route)
    pct = new_percent_setting(cfg)
    prs, prs_src = per_role_s(ctx.recs)
    plan = Plan(run_id=run_id, intake=intake, render_route=route, attended=bool(attended),
                per_role_s=prs, per_role_source=prs_src)
    # --- who holds what right now: ids admitted by another OPEN run (N2) ---
    held = {}
    for r in ctx.planned_order:
        other = r["run_id"]
        if other == run_id or ctx.runs[other]["done"]:
            continue
        adm = r.get("admitted") or {}
        for i in list(adm.get("opps") or []) + list(adm.get("items") or []):
            held.setdefault(i, other)
    # --- candidates ---
    buckets = {c: [] for c in ADMISSION_CLASSES}
    waiting_left, legacy_left, stopped = [], [], []
    for u in ctx.units():
        st = u.stage
        if u.folded or st.name == "unclassified":
            continue
        if st.name == "waiting":
            if st.detail == _rel.NOT_CHECKED:
                continue                    # 0.97.0: the criteria could not be read; the person decides, so no run reads it
            cls = "returned" if st.detail == "returned" else "held" if st.detail == "readmitted" else "new"
        elif st.name == "your-read" and CAUSE_CLASS.get(st.cause) == "environment":
            # reached YOUR READ by the held route (an outcome of the candidate's own never has this cause): the runs that
            # tried did not read it, so only an ATTENDED run, with a person to see what the site shows, re-admits it
            if not attended:
                continue
            cls = "held"
        elif st.failure and st.cause == "legacy-backlog":
            cls = "legacy"
        elif st.failure:
            if st.cause == "retry-stopped":
                stopped.append(u.key)
                if not attended:
                    continue
            if st.cause == "site-not-allowed" and not attended:
                continue
            cls = "held" if CAUSE_CLASS.get(st.cause) == "environment" else "retry"
        else:
            continue
        opp_ids, item_ids = ctx.unit_ids(u)
        ids = opp_ids + item_ids + [i for o in opp_ids for i in ctx.opp_ids(ctx.opps_by_id[o])[1:]]
        holder = next((held[i] for i in ids if i in held), None)
        if holder is not None:
            plan.excluded_open[holder] = plan.excluded_open.get(holder, 0) + 1
            continue
        buckets[cls].append((st.since or ctx.today, u.key, u))
    for c in buckets:
        buckets[c].sort(key=lambda t: (t[0], t[1]))
    plan.retry_stopped = sorted(stopped)
    # --- 0.94.0 (dev 1062, design 4.1): the roles that meet the owner's criteria leave the company buckets for the lane, read first ---
    cap = 0 if route == "no" else min(INTAKE_ROLES_MAX, DRAIN_BUDGET_S // prs)
    plan.lane = _lane.build(ctx, buckets, lane_setting(cfg, _rk.SEARCH_MATCHING_ROLES_PER_RUN),
                            lane_setting(cfg, _rk.SEARCH_OPEN_DECISIONS_MAX), cap, PROGRESS_STAGES, ENV_CLASS_CAUSES)
    plan.available = sum(len(b) for b in buckets.values()) + (plan.lane.considered if plan.lane else 0)
    # --- the companies, the time bound and the ceiling, the admission (admission/plan.py, dev 1055) ---
    return _admit.admit(ctx, plan, buckets, intake, pct, route, prs, ADMISSION_ORDER, INTAKE_ROLES_MAX, DRAIN_BUDGET_S,
                        RUN_CLASS_CAUSES, (FETCH_WORST_CASE_S, FETCH_CALL_S), _has_read, plan.lane)


def _has_read(unit, ctx):
    if unit.key in ctx.groups:
        return False
    try:
        return any(a["outcome"] == "read" for a in ctx.attempts(ctx.opps_by_id[unit.key]))
    except _Unclassified:
        return False


# ----------------------------------------------------------------------------------------------
# close: did every admitted role finish? (IN2, N1, N7)
# ----------------------------------------------------------------------------------------------

class CloseResult(object):
    def __init__(self):
        self.admitted = 0
        self.finished = 0
        self.left = {}
        self.tally = collections.Counter()
        self.waiting_count = 0
        self.waiting_oldest = None
        self.elapsed_s = None
        self.per_role_s = None
        self.render_failed_pane_unknown = 0         # 0.85.0: render-failed closes whose evidence says pane `unknown`
        self.pane_hidden_by_line = 0                # not-attempted closes whose evidence says pane `hidden`
        self.pane_hidden_by_tab = 0                 # ... and those the pane line did NOT say (the model's tab word)

    @property
    def pane_hidden(self):
        return self.pane_hidden_by_line + self.pane_hidden_by_tab

    def count_lines(self):
        """The count the close report gains (0.85.0, design section 7.5): the roles left because their page was never read. Always printed, zero included:
        an absent line would read as zero. 0.103.0: the two counts about the pane line are no longer printed; no run reports a pane."""
        return ["roles left because the page was never read: %d" % self.pane_hidden]

    def summary_line(self, now_age_days=None):
        t = self.tally
        causes = collections.Counter(self.left.values())
        # A sighting folded into a role already known (`linked`) is admitted and finished like any
        # other; it is named whenever there is one, so the breakdown always adds up to `finished`.
        folded = " · %d folded" % t["linked"] if t["linked"] else ""
        out = ("drain: %d admitted · %d finished (%d ready · %d removed · %d gone · "
               "%d your-read%s) · %d left%s · %d waiting%s"
               % (self.admitted, self.finished, t["ready"], t["removed"], t["gone"], t["your-read"],
                  folded,
                  len(self.left),
                  " (%s)" % ", ".join("%s %d" % (c, n) for c, n in sorted(causes.items()))
                  if self.left else "", self.waiting_count,
                  " (oldest %dd)" % now_age_days if now_age_days else ""))
        return out


def _agent_rows(recs, run_id, kinds):
    ids = set()
    for r in recs:
        if (r.get("event") == "pass" and r.get("run_id") == run_id and r.get("kind") in kinds
                and r.get("phase") == "dispatched"):
            ids.update(r.get("ids") or [])
    return ids


def close_result(data, run_id, now, by=None):
    """Which roles `run_id` admitted did not finish, and why (section 4.5, N1). `by=None` is the run's
    own close; `by=<other run>` is a close written on its behalf, which raises `LifecycleError` unless
    the run is over (N1): a run with an event of its own inside the window is never closed by anyone
    else."""
    ctx = Ctx(data, now)
    run = ctx.runs.get(run_id)
    if run is None or run["planned"] is None:
        raise LifecycleError("run %r has no drain plan on record" % run_id)
    if by is not None and by != run_id and not run["over"]:
        raise LifecycleError(
            "run %r is not over (its own latest event is inside the %d-hour window and it has no end "
            "event), so run %r may not close it on its behalf" % (run_id, ctx.liveness_hours, by))
    res = CloseResult()
    adm = run["planned"].get("admitted") or {}
    recs = ctx.recs
    capture_unreached = set()
    for r in recs:
        if (r.get("event") == "pass" and r.get("run_id") == run_id and r.get("kind") == "capture"
                and r.get("phase") == "done"):
            capture_unreached = set(r.get("unreached") or [])        # the LAST capture pass wins
    dispatched = _agent_rows(recs, run_id, ("reader", "research"))
    gap_scopes = {g.get("scope") for g in recs if g.get("event") == "gap" and g.get("run_id") == run_id}

    def settled_name(opp):
        st, _p = ctx.settled_or_progress(opp)
        return st.name if st is not None else None

    for oid in adm.get("opps") or []:
        res.admitted += 1
        opp = ctx.opps_by_id.get(oid)
        name = None
        if opp is not None:
            try:
                name = settled_name(opp)
            except _Unclassified:
                name = None
        if name is not None:
            res.finished += 1
            res.tally[name] += 1
            continue
        res.left[oid] = _left_cause(ctx, run, oid, opp, by, capture_unreached, dispatched, gap_scopes)
    for iid in adm.get("items") or []:
        res.admitted += 1
        item = ctx.items_by_id.get(iid)
        done_as = (item or {}).get("closed_as") if item and item.get("status") == "done" else None
        name = None
        if done_as and ":" in str(done_as):
            kind, _, target = str(done_as).partition(":")
            opp = ctx.opps_by_id.get(target)
            if kind == "linked" and opp is not None:
                name = "linked"
            elif kind == "created" and opp is not None:
                try:
                    name = settled_name(opp)
                except _Unclassified:
                    name = None
        if name is not None:
            res.finished += 1
            res.tally[name] += 1
            continue
        res.left[iid] = _left_cause(ctx, run, iid, None, by, capture_unreached, dispatched, gap_scopes,
                                    item=item)
    for lid, cause in res.left.items():
        lopp = _left_opp(ctx, lid, ctx.items_by_id.get(lid))
        if cause == "render-failed":
            a = _run_attempt(ctx, run, lopp, ("host",))
            if a is not None and (a["evidence"] or {}).get("pane") == "unknown":
                res.render_failed_pane_unknown += 1
        elif cause in ENV_CLASS_CAUSES:
            a = _run_attempt(ctx, run, lopp, ("not-attempted",))
            if a is not None:
                if (a["evidence"] or {}).get("pane") == "hidden":
                    res.pane_hidden_by_line += 1
                else:
                    res.pane_hidden_by_tab += 1
    others = [u for u in ctx.units() if u.stage.name == "waiting"]
    res.waiting_count = len(others)
    oldest = min((u.stage.since for u in others if u.stage.since), default=None)
    res.waiting_oldest = (ctx.today - oldest).days if oldest else None
    start = run["planned"].get("at")
    st_at = _parse_at(start)
    if by is None and st_at is not None:
        res.elapsed_s = max(0, int((ctx.now - st_at).total_seconds()))
        res.per_role_s = round(res.elapsed_s / float(res.admitted), 1) if res.admitted else None
    return res


def _run_attempt(ctx, run, opp, classes=("host", "not-attempted")):
    """The latest attempt `run` made on `opp` whose outcome class is in `classes`, or None. Both classes are what
    stops a role short of settled in a run: the machine or the browser failed (`host`), or the page was never read
    (`not-attempted`, 0.85.0)."""
    if opp is None:
        return None
    try:
        for a in reversed(ctx.attempts(opp)):
            if a["run"] == run["id"] and _jd.outcome_class(a["outcome"]) in classes:
                return a
    except _Unclassified:
        pass
    return None


def _item_opp_ids(ctx, iid, item):
    """The opportunity ids an admitted capture item (`act-...`) stands for (0.85.0, dev #837 / public #184, design
    section 8). The drain's dispatch rows and the reader's attempts name OPPORTUNITY ids, never item ids, so an item is
    resolved before it is tested against either: the target of its `closed_as` (`created:` or `linked:`) when that is
    a known opportunity, then the opportunity its role key matched (`item_key`). Distinct, in that order."""
    out = []
    done_as = (item or {}).get("closed_as") if item and item.get("status") == "done" else None
    if done_as and ":" in str(done_as):
        kind, _, target = str(done_as).partition(":")
        if kind in ("created", "linked") and target in ctx.opps_by_id:
            out.append(target)
    key = ctx.item_key.get(iid)
    if key and key in ctx.opps_by_id and key not in out:
        out.append(key)
    return out


def _left_opp(ctx, rid_, item=None):
    """The opportunity row a left id is about: the id itself, or, for an admitted item, the first opportunity it
    resolves to (None when it resolves to none)."""
    if rid_ in ctx.opps_by_id:
        return ctx.opps_by_id[rid_]
    ids = _item_opp_ids(ctx, rid_, item)
    return ctx.opps_by_id[ids[0]] if ids else None


def _left_cause(ctx, run, rid_, opp, by, capture_unreached, dispatched, gap_scopes, item=None):
    """The cause of one admitted role left unfinished. On behalf of a dead run (`by`): its latest
    host-class (or not-attempted) attempt outcome, else `run-died` (N1).

    An admitted ITEM (`act-...`) is resolved to its opportunity ids FIRST (dev #837 / public #184): the dispatched
    set holds opportunity ids, so testing the item's own id reported every dispatched item `not-dispatched`, and the
    host and not-attempted lookup never ran for it (an item-admitted `render-failed` closed as the run-level
    `not-dispatched`)."""
    opp_ids = _item_opp_ids(ctx, rid_, item) if opp is None else []
    if opp is None and opp_ids:
        opp = ctx.opps_by_id[opp_ids[0]]
    host_attempt = _run_attempt(ctx, run, opp)
    host = host_attempt["outcome"] if host_attempt else None
    if host:
        return host
    if by is not None:
        return "run-died"
    if "jobsearch:capture-item:%s" % rid_ in gap_scopes:
        return "capture-refused"
    if rid_ in capture_unreached:
        return "deadline-reached"
    if rid_ in dispatched or any(o in dispatched for o in opp_ids):
        return "agent-returned-nothing"
    return "not-dispatched"


def drain_close(data, run_id, now, by=None):
    """`{admitted id: cause}` for every role `run_id` admitted that is not at a settled stage.
    See `close_result` for the tally and for the rule on `by`."""
    return close_result(data, run_id, now, by=by).left


# ----------------------------------------------------------------------------------------------
# the report: the only text any surface prints about process state (LC2)
# ----------------------------------------------------------------------------------------------

class Report(object):
    """Counts and strings. Surfaces print the strings and never recompute the counts."""

    def __init__(self):
        self.counts = collections.Counter()          # stage name -> roles
        self.totals = {}
        self.failure = 0
        self.failure_oldest = None
        self.failure_causes = collections.OrderedDict()
        self.failure_ids = collections.OrderedDict()   # cause -> [role keys]
        self.failure_roles = []                       # (key, Stage)
        self.waiting = 0
        self.waiting_oldest = None
        self.legacy = 0
        self.legacy_oldest = None
        self.held_failures = 0                       # 0.85.0: roles waiting as `held` (environment cause), outside `failure`
        self.held_route = 0                          # ... plus roles the held route sent to YOUR READ (inside `your_read`)
        self.held_oldest = None
        self.held_by_line = 0
        self.held_by_tab = 0
        self.passed_by_criteria = collections.OrderedDict((d, 0) for d in PASSED_DETAILS)   # 0.97.0: `passed-by-criteria`, by clause
        self.criteria_not_checked = 0                 # 0.97.0: waiting roles whose criteria could not be read (a subset of `waiting`)
        self.bound_text = ""                          # 0.94.0: why no further matching role is admitted ("" when there is room)
        self.in_progress = 0
        self.ready = 0
        self.your_read = 0
        self.unclassified = 0
        self.folded = 0
        self.mismatch = False
        self.coverage_rows = []
        self.coverage = {}
        self.skew = []
        self.intake = INTAKE_DEFAULT                  # COMPANIES a run admits (0.86.0)
        self.reserved_new = 0
        self.no_render_route = False
        self.open_runs = []
        self.overlong_runs = []                      # C7: open runs older than LONGEST_RUN_S (not in to_json)
        self.partial_kinds = []
        self.headline = ""
        self.start_line = ""
        self.block_lines = []
        self.conservation_line = ""
        self.run_lines = []

    @property
    def partial_text(self):
        return ", ".join(self.partial_kinds)

    @property
    def held(self):
        """Every role whose page was never read: waiting as `held`, plus those now at YOUR READ by the route."""
        return self.held_failures + self.held_route

    @property
    def passed_total(self):
        """Roles the owner's criteria or a passed company let go (`passed-by-criteria`, dev 1142): counted, never a failure."""
        return sum(self.passed_by_criteria.values())

    def to_json(self):
        return {"counts": dict(self.counts), "totals": self.totals, "failure": self.failure,
                "failure_oldest": self.failure_oldest, "failure_causes": dict(self.failure_causes),
                "waiting": self.waiting, "waiting_oldest": self.waiting_oldest,
                "legacy": self.legacy, "legacy_oldest": self.legacy_oldest,
                "held": self.held, "held_oldest": self.held_oldest, "held_your_read": self.held_route,
                "held_by_pane_line": self.held_by_line, "held_by_tab_only": self.held_by_tab,
                "passed_by_criteria": dict(self.passed_by_criteria), "criteria_not_checked": self.criteria_not_checked,
                "bound_text": self.bound_text,
                "ready": self.ready, "your_read": self.your_read, "in_progress": self.in_progress,
                "unclassified": self.unclassified, "folded": self.folded, "mismatch": self.mismatch,
                "did_not_look": self.coverage_rows, "skew": self.skew, "intake": self.intake,
                "reserved_new": self.reserved_new, "partial": self.partial_kinds,
                "open_runs": self.open_runs, "headline": self.headline,
                "start_line": self.start_line, "block_lines": self.block_lines,
                "conservation_line": self.conservation_line}


def raw_role_count(data, units=None):
    """The runtime total, counted INDEPENDENTLY of `pipeline()` (N6): the non-blank lines of
    `opportunities.jsonl` that name no `duplicate_of`, plus the distinct `item:` keys among the open
    capture items. Returns `(count, source)`; `source` is `file` when the line count came off disk
    (the profile `root` is in `data`) and `snapshot` when it could only be taken from the loaded rows."""
    root, path, n = data.get("root"), None, None
    if root:
        path = os.path.join(root, "data", "opportunities.jsonl")
        if os.path.exists(path):
            n = 0
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        n += 1                       # an unreadable line is still a row the file holds
                        continue
                    if not (isinstance(row, dict) and row.get("duplicate_of")):
                        n += 1
    source = "file"
    if n is None:
        n = sum(1 for o in data.get("opportunities") or [] if isinstance(o, dict) and not o.get("duplicate_of"))
        source = "snapshot"
    opps = [o for o in data.get("opportunities") or [] if isinstance(o, dict)]
    idx = RoleIndex(opps, data.get("companies"))
    keys = set()
    for it in data.get("items") or []:
        if _is_item(it) and it.get("status") == "pending":
            k = idx.key(it)
            if k.startswith("item:"):
                keys.add(k)
    return n + len(keys), source


def _elapsed_s(start, now):
    """Real seconds from `start` to `now`, DST-safe (C7, round-2 M5). The journal's `at` and `now` are
    NAIVE local datetimes, so subtracting them directly is off by an hour across a DST change; both are
    converted to UTC first (a naive value is read as the machine's local time). An hour that happens twice
    is read as its first occurrence, so the one remaining error is at most an hour inside that ambiguous
    hour, which is accepted."""
    utc = datetime.timezone.utc
    return (now.astimezone(utc) - start.astimezone(utc)).total_seconds()


def process_report(data, now, generating_run=None):
    """The `Report` every surface prints (section 2.4, N6, N8, N14, SUM1).

    `generating_run` is the id of the run that is producing the page being rendered (C7, round-2 S5). That
    run is open by definition, so it is left out of `overlong_runs`: a long healthy daily run must not alert
    about itself on the page it writes. It stays in `open_runs`."""
    ctx = Ctx(data, now)
    rep = Report()
    today = ctx.today
    rep.skew = list(ctx.skew)
    held_ages = []
    rep.intake = intake_setting(ctx.cfg)
    pct = new_percent_setting(ctx.cfg)
    rep.reserved_new = int(math.ceil(rep.intake * pct / 100.0))
    for u in ctx.units():
        st = u.stage
        if u.folded:
            rep.folded += 1
            continue
        if st.name == "unclassified":
            rep.unclassified += 1
            rep.counts["unclassified"] += 1
            rep.failure_roles.append((u.key, st))
            continue
        rep.counts[st.name] += 1
        if st.name == _rel.PASSED:
            # dev 1142: a role the owner's criteria (or a passed company) let go. Not a failure, not waiting for intake (intake never
            # admits it), not in progress: its own term of the conservation line, so every role is still accounted for.
            rep.passed_by_criteria[st.detail if st.detail in PASSED_DETAILS else _rel.COMPANY] += 1
            continue
        if CAUSE_CLASS.get(st.cause) == "environment" and (st.failure or st.name == "your-read"):
            # 0.85.0: held roles are counted in the HELD segment, never in PROCESS FAILURE. A routed one is also a
            # `your-read` role (counted there), so only a waiting one adds a term to the conservation line.
            if st.failure:
                rep.held_failures += 1
            else:
                rep.held_route += 1
            kind = _held_kind(ctx, u.key)
            if kind == "line":
                rep.held_by_line += 1
            elif kind == "tab":
                rep.held_by_tab += 1
            held_ages.append(_age(st.since, today) if st.since is not None else None)
        elif st.failure:
            rep.failure += 1
            rep.failure_causes[st.cause] = rep.failure_causes.get(st.cause, 0) + 1
            rep.failure_ids.setdefault(st.cause, []).append(u.key)
            rep.failure_roles.append((u.key, st))
            if st.cause == "legacy-backlog":
                rep.legacy += 1
        elif st.name == "waiting":
            rep.waiting += 1
            rep.criteria_not_checked += st.detail == _rel.NOT_CHECKED
        elif st.name in PROGRESS_STAGES:
            rep.in_progress += 1
    rep.ready, rep.your_read = rep.counts["ready"], rep.counts["your-read"]
    if ctx.release_at is not None and any(u.stage.name == "waiting" and u.key in ctx.released for u in ctx.units()):
        rep.bound_text = _lane.bound_text(*_lane.counts(ctx, ctx.release_at, PROGRESS_STAGES, ENV_CLASS_CAUSES),
                                          lane_setting(ctx.cfg, _rk.SEARCH_OPEN_DECISIONS_MAX))
    ages = [a for a in held_ages if a is not None]
    rep.held_oldest = max(ages) if ages else None

    def oldest(pred):
        ages = [_age(st.since, today) for (_k, st) in
                [(u.key, u.stage) for u in ctx.units() if not u.folded] if pred(st)
                and st.since is not None]
        return max(ages) if ages else None

    rep.failure_oldest = oldest(lambda s: s.failure and s.name != "unclassified")
    rep.waiting_oldest = oldest(lambda s: s.name == "waiting")
    rep.legacy_oldest = oldest(lambda s: s.failure and s.cause == "legacy-backlog")
    rep.failure_causes = collections.OrderedDict(
        sorted(rep.failure_causes.items(), key=lambda t: (-t[1], t[0])))
    staged = (rep.counts["waiting"] + rep.in_progress + rep.failure + rep.your_read + rep.ready
              + rep.counts["decided"] + rep.counts["removed"] + rep.counts["gone"]
              + rep.counts["ended"] + rep.unclassified + rep.held_failures + rep.passed_total)
    raw, raw_source = raw_role_count(data)
    rep.mismatch = raw != staged
    rep.totals = {"roles": staged, "raw": raw, "raw_source": raw_source, "folded": rep.folded,
                  "unclassified": rep.unclassified, "staged": staged}
    # --- coverage, runs, intake wording ---
    rep.coverage_rows = _coverage.not_looked(data, ctx.now)
    rep.coverage = {k: list(v) for k, v in _coverage.summary(rep.coverage_rows).items()}
    plans = [r for r in ctx.planned_order]
    rep.no_render_route = bool(plans and plans[-1].get("capacity_reason") == "no-render-route")
    for run in sorted(ctx.runs.values(), key=lambda r: str(r["start_at"] or "")):
        if run["start"] is not None and not run["over"]:
            hrs = (ctx.now - run["last_at"]).total_seconds() / 3600.0 if run["last_at"] else None
            rep.open_runs.append({"run_id": run["id"],
                                  "since": run["start_at"].replace(microsecond=0).isoformat(" ")
                                  if run["start_at"] else None,
                                  "last_event_hours": None if hrs is None else int(hrs)})
            if run["id"] != generating_run:
                open_s = (None if run["start_at"] is None
                          else _elapsed_s(run["start_at"], ctx.now))
                if open_s is None or open_s > LONGEST_RUN_S:
                    rep.overlong_runs.append({"run_id": run["id"], "open_s": open_s})
    # --- PARTIAL (SUM1) ---
    cov = _coverage.summary(rep.coverage_rows)
    if "feed" in cov:
        rep.partial_kinds.append("feeds")
    if "mail" in cov:
        rep.partial_kinds.append("mail")
    last_close = [r for r in ctx.recs if r.get("event") == "drain" and r.get("phase") == "closed"]
    if last_close and (sorted(last_close, key=lambda r: str(r.get("at") or ""))[-1].get("left")):
        rep.partial_kinds.append("drain")
    # --- the strings ---
    _compose(rep, ctx)
    return rep


def _held_kind(ctx, key):
    """`line` when the pane line itself said hidden on the role's latest `not-attempted` attempt, `tab` when only the
    reader's word about its tab did (0.85.0, design section 7.5), None when the role has no such attempt."""
    opp = ctx.opps_by_id.get(key)
    if opp is None:
        return None
    try:
        na = [a for a in ctx.attempts(opp) if _jd.outcome_class(a["outcome"]) == "not-attempted"]
    except _Unclassified:
        return None
    a = _jd.latest_of(na)
    if a is None:
        return None
    return "line" if (a["evidence"] or {}).get("pane") == "hidden" else "tab"


HELD_TEXT = ("jobsearch's own browser could not show the page and the posting fetch did not read it either, so these roles were not read. A later run "
             "tries again; one now listed as your read is tried again only by an attended run. About the fetch: "
             "docs/user/jobsearch/posting-fetch.md (search.posting_fetch).")


def held_segment(rep):
    """`HELD: <N> (oldest <D>d; <M> now your read): <what it means>`, or None when nothing is held (0.85.0)."""
    if not rep.held:
        return None
    old = "oldest %dd; " % rep.held_oldest if rep.held_oldest is not None else ""
    return "HELD: %s (%s%s now your read): %s" % (_fmt_n(rep.held), old, _fmt_n(rep.held_route), HELD_TEXT)


def _compose(rep, ctx):
    f_oldest = " (oldest %dd)" % rep.failure_oldest if rep.failure_oldest is not None else ""
    seg_fail = "PROCESS FAILURE: %s" % _fmt_n(rep.failure)
    if rep.failure:
        causes = ", ".join("%s %s" % (c, _fmt_n(n)) for c, n in rep.failure_causes.items())
        seg_fail += " (oldest %dd: %s)" % (rep.failure_oldest or 0, causes)
    w_old = " (oldest %dd)" % rep.waiting_oldest if rep.waiting_oldest is not None else ""
    seg_wait = "WAITING FOR INTAKE: %s%s" % (_fmt_n(rep.waiting), w_old)
    if rep.no_render_route:
        seg_wait += " — no render route on this surface; run on the desktop"
    parts = ["PIPELINE %s ready · %s your read" % (_fmt_n(rep.ready), _fmt_n(rep.your_read)),
             seg_fail, seg_wait]
    if rep.legacy:
        l_old = " (oldest %dd)" % rep.legacy_oldest if rep.legacy_oldest is not None else ""
        parts.append("LEGACY BACKLOG: %s%s" % (_fmt_n(rep.legacy), l_old))
    held_seg = held_segment(rep)
    if held_seg:
        parts.append(held_seg)
    parts.append("intake %d companies/run%s" % (rep.intake, _reserve_text(rep)))
    if rep.bound_text:
        parts.append("MATCHING ROLES HELD BACK: %s" % rep.bound_text)
    if rep.unclassified:
        parts.append("UNCLASSIFIED: %s" % _fmt_n(rep.unclassified))
    if rep.mismatch:
        parts.append(_mismatch_text(rep))
    dnl = _coverage.describe(rep.coverage_rows)
    if dnl:
        parts.append("DID NOT LOOK: %s" % dnl)
    if rep.skew:
        parts.append("ENGINE SKEW: %s" % ", ".join(rep.skew))
    rep.start_line = " · ".join(parts)
    head = []
    if rep.failure:
        head.append("PROCESS FAILURE: %s%s" % (_fmt_n(rep.failure), f_oldest))
    if rep.waiting:
        head.append("WAITING: %s" % _fmt_n(rep.waiting))
    if rep.unclassified:
        head.append("UNCLASSIFIED: %s" % _fmt_n(rep.unclassified))
    if rep.mismatch:
        head.append(_mismatch_text(rep))
    if dnl:
        head.append("DID NOT LOOK: %s" % dnl)
    rep.headline = "".join(" · " + h for h in head)
    c = rep.counts
    rep.conservation_line = (
        "ROLES %s = waiting %s + in progress %s + FAILURE %s + your read %s + ready %s + decided %s "
        "+ removed %s + gone %s + ended %s + UNCLASSIFIED %s"
        % (_fmt_n(rep.totals["roles"]), _fmt_n(rep.waiting), _fmt_n(rep.in_progress),
           _fmt_n(rep.failure), _fmt_n(rep.your_read), _fmt_n(rep.ready), _fmt_n(c["decided"]),
           _fmt_n(c["removed"]), _fmt_n(c["gone"]), _fmt_n(c["ended"]), _fmt_n(rep.unclassified)))
    if rep.held_failures:
        rep.conservation_line += " + HELD %s" % _fmt_n(rep.held_failures)
    if rep.passed_total:
        rep.conservation_line += " + passed %s (title %s · pay %s · place %s · company %s)" % (
            _fmt_n(rep.passed_total), _fmt_n(rep.passed_by_criteria["title"]), _fmt_n(rep.passed_by_criteria["pay"]),
            _fmt_n(rep.passed_by_criteria["place"]), _fmt_n(rep.passed_by_criteria["company"]))
    if rep.folded:
        rep.conservation_line += " (+ %s folded duplicates)" % _fmt_n(rep.folded)
    lines = []
    lines.append("Process failure: %s roles%s" % (_fmt_n(rep.failure), f_oldest))
    for cause, n in rep.failure_causes.items():
        lines.append("  %s %s: %s — %s" % (cause, _fmt_n(n), CAUSE_MEANING.get(cause, ""),
                                                CAUSE_ACTION.get(cause, "")))
    lines.append("Waiting for intake: %s%s · intake %d companies/run%s"
                 % (_fmt_n(rep.waiting), w_old, rep.intake, _reserve_text(rep)))
    if rep.legacy:
        lines.append("Legacy backlog: %s%s" % (_fmt_n(rep.legacy),
                                               " (oldest %dd)" % rep.legacy_oldest
                                               if rep.legacy_oldest is not None else ""))
    if held_seg:
        lines.append(held_seg)
    if rep.bound_text:
        lines.append("Matching roles held back: %s" % rep.bound_text)
    if rep.unclassified:
        lines.append("UNCLASSIFIED %s: no stage rule matches these rows" % _fmt_n(rep.unclassified))
    if rep.mismatch:
        lines.append(_mismatch_text(rep))
    if dnl:
        lines.append("Did not look: %s" % dnl)
    lines.append(rep.conservation_line)
    rep.block_lines = lines
    if rep.open_runs:
        rep.run_lines = ["RUN %s open since %s, last event %sh ago"
                         % (r["run_id"], r["since"], "?" if r["last_event_hours"] is None
                            else r["last_event_hours"]) for r in rep.open_runs]
    else:
        rep.run_lines = ["no run open"]


def _reserve_text(rep):
    """`, 20 reserved for new` -- said only while the legacy backlog is non-empty, which is the only time a
    share is reserved (N8): with no backlog every slot goes to whoever is next, and saying otherwise would
    describe a rule that is not acting."""
    return ", %d reserved for new" % rep.reserved_new if rep.legacy else ""


def _mismatch_text(rep):
    return "ROLES MISMATCH raw %s ≠ staged %s" % (_fmt_n(rep.totals["raw"]), _fmt_n(rep.totals["staged"]))


def pipeline_alerts(rep):
    """C7 (owner request 2026-11-12): what makes the pipeline NOT healthy, as a list of segments in a fixed
    order. An empty list is healthy. This is the ONE definition: the dashboard top reads it and so does
    `check_dashboard_coverage.py`, so the page and its gate cannot disagree about "not healthy".

    The four conditions, and only these (each from `process_report`):
      - process failure > 0 (every cause, `legacy-backlog` included, because `process_report` counts it);
      - UNCLASSIFIED > 0;
      - ROLES MISMATCH;
      - an open run older than `LONGEST_RUN_S`, other than the run generating the page.
    Deliberately NOT here: `Did not look`, PARTIAL kinds, waiting for intake (a queue, not a failure),
    clock skew, no render route. They stay in the dashboard's collapsed block."""
    segs = []
    if rep.failure > 0:
        seg = "%s %s stuck in the pipeline" % (_fmt_n(rep.failure), "role" if rep.failure == 1 else "roles")
        if rep.failure_oldest is not None:
            seg += " (oldest %dd)" % rep.failure_oldest
        segs.append(seg)
    if rep.unclassified > 0:
        segs.append("UNCLASSIFIED %s" % _fmt_n(rep.unclassified))
    if rep.mismatch:
        segs.append(_mismatch_text(rep))
    for r in rep.overlong_runs:
        if r["open_s"] is None:
            segs.append("run %s open (start time not recorded)" % r["run_id"])
        else:
            segs.append("run %s open %.1fh" % (r["run_id"], r["open_s"] / 3600.0))
    return segs


def alert_line(rep):
    """The segments of `pipeline_alerts` joined with ` · `, or None when the pipeline is healthy. No glyph:
    the dashboard template adds its `⚠ ` once, the run summary prints the bare text, and the gate compares
    exactly this string (round-2 M3, one alert form)."""
    segs = pipeline_alerts(rep)
    return " · ".join(segs) if segs else None


# ----------------------------------------------------------------------------------------------
# DRAIN_FANOUT's pin (N3)
# ----------------------------------------------------------------------------------------------

def fanout_pin_problem(deployment_text, fanout=None):
    """None when `DRAIN_FANOUT` may be what it is, else the problem. Above 1 the deployment doc must
    hold a `- **P-RP-1a**: PASS <date>, <N> interleaved reads, 0 cross-reads` line with N >= 40."""
    fanout = DRAIN_FANOUT if fanout is None else fanout
    if fanout <= 1:
        return None
    for m in P_RP_1A_LINE_RE.finditer(deployment_text or ""):
        if int(m.group(2)) >= P_RP_1A_MIN_READS:
            return None
    return ("DRAIN_FANOUT is %d but plugins/jobsearch/docs/deployment.md records no passing P-RP-1a "
            "line (`- **P-RP-1a**: PASS <YYYY-MM-DD>, <N> interleaved reads, 0 cross-reads`, N >= %d)"
            % (fanout, P_RP_1A_MIN_READS))


# ----------------------------------------------------------------------------------------------
# the CLI
# ----------------------------------------------------------------------------------------------

LOCK_SCRIPT = os.path.join(HERE, "runlock.py")


def _lock_held():
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", LOCK_SCRIPT, "--status"], capture_output=True, text=True, encoding="utf-8")
    return r.returncode != 0


def _take_lock(who, wait=90):
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", LOCK_SCRIPT, "--take", who, "--wait", str(wait)],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise LifecycleError((r.stdout or r.stderr).strip() or "could not take the write lock")


def _release_lock():
    subprocess.run([sys.executable, "-X", "utf8", "-B", LOCK_SCRIPT, "--release"], capture_output=True)


class _Locked(object):
    """Hold the profile write lock for the plan or the close (runlock's rule: hold it for the write,
    not for the run), through runlock's own CLI. `already_locked` verifies a hold rather than taking one."""

    def __init__(self, who, already_locked):
        self.who, self.already = who, already_locked

    def __enter__(self):
        if self.already:
            if not _lock_held():
                raise LifecycleError("--already-locked, but NOBODY holds the run lock")
        else:
            _take_lock(self.who)
        return self

    def __exit__(self, *exc):
        if not self.already:
            _release_lock()
        return False


def _now_arg(raw):
    if raw:
        return _dt(_dates.fromiso(raw))
    return datetime.datetime.now().replace(microsecond=0)


def _cmd_report(args, root):
    data = load_data(root)
    rep = process_report(data, _now_arg(args.now))
    if args.json:
        print(json.dumps(rep.to_json(), indent=1, sort_keys=True))
    else:
        print(rep.start_line)
        for ln in rep.block_lines:
            print(ln)
        for ln in rep.run_lines:
            print(ln)
        if rep.totals.get("raw_source") != "file":
            print("(role count not independently checked: no profile root)")
    return 3 if rep.mismatch else 0


def _record_close(root, run_id, res, now, by):
    fields = dict(admitted=res.admitted, finished=res.finished, left=dict(res.left),
                  at=now.isoformat())
    if by is not None:
        fields["on_behalf_of"] = by
    else:
        fields["elapsed_s"] = res.elapsed_s
        fields["per_role_s"] = res.per_role_s
    _journal.record_drain(root, run_id, "closed", **fields)


def _close_the_dead(root, this_run, now, say):
    """Before planning: close, on the dead run's behalf, every over run that has a plan and no close
    (N1). The next run writes the cause."""
    data = load_data(root)
    ctx = Ctx(data, now)
    for rid, run in sorted(ctx.runs.items()):
        if rid == this_run or run["planned"] is None or run["closed"] is not None or not run["over"]:
            continue
        res = close_result(data, rid, now, by=this_run)
        _record_close(root, rid, res, now, by=this_run)
        say("closed run %s on its behalf: %d admitted · %d finished · %d left (%s)"
            % (rid, res.admitted, res.finished, len(res.left), run["over_reason"]))


def _cmd_plan(args, root):
    now = _now_arg(args.now)
    if not args.run:
        raise LifecycleError("--drain-plan needs --run <id>")
    if not args.render_route:
        raise LifecycleError("--drain-plan needs --render-route yes|no (the session's own declaration)")
    if args.intake is not None and not args.attended:
        raise LifecycleError("--intake is for an --attended drain: an unattended run uses "
                             "the engine's own number of companies")
    with _Locked("lifecycle.py drain-plan %s" % args.run, args.already_locked):
        # read the journal INSIDE the lock: two plans cannot both read before either writes (N2)
        _close_the_dead(root, args.run, now, print)
        data = load_data(root)
        existing = Ctx(data, now).runs.get(args.run)
        if existing is not None and existing["planned"] is not None:
            ev = existing["planned"]
            print("drain-plan run=%s already planned: %d roles admitted (nothing written)"
                  % (args.run, len(ev["admitted"]["opps"]) + len(ev["admitted"]["items"])))
            # the prose reads all three values from this output, so a second call (a resumed session)
            # prints the STORED ones, not just the first (B10 task 4; the plan's own `lines()` shape)
            print("fanout: %d" % ev.get("fanout", DRAIN_FANOUT))
            print("fetch_calls: %d" % ev.get("fetch_calls", 0))
            solo = ev.get("solo") or []
            print("solo: %s" % (",".join(solo) if solo else "-"))
            return 0
        plan = drain_plan(data, now, intake=args.intake, render_route=args.render_route,
                          attended=args.attended, run_id=args.run)
        _journal.record_drain(root, args.run, "planned", at=now.isoformat(), **plan.event_fields())
    if args.json:
        print(json.dumps(dict(plan.event_fields(), run_id=args.run), indent=1, sort_keys=True))
    else:
        for ln in plan.lines():
            print(ln)
    return 0


def _cmd_close(args, root):
    now = _now_arg(args.now)
    if not args.run:
        raise LifecycleError("--drain-close needs --run <id>")
    with _Locked("lifecycle.py drain-close %s" % args.run, args.already_locked):
        data = load_data(root)
        ctx = Ctx(data, now)
        run = ctx.runs.get(args.run)
        if run is None or run["planned"] is None:
            print("drain: no plan was written for run %s (nothing admitted, nothing to close)" % args.run)
            return 0
        res = close_result(data, args.run, now)
        own = [r for r in ctx.recs if r.get("event") == "drain" and r.get("phase") == "closed"
               and r.get("run_id") == args.run and not r.get("on_behalf_of")]
        if own:
            left = own[-1].get("left") or {}
            print("drain: run %s was already closed (nothing written): %d left" % (args.run, len(left)))
            return 3 if left else 0
        _record_close(root, args.run, res, now, by=None)
    print(res.summary_line(res.waiting_oldest))
    for ln in res.count_lines():
        print(ln)
    for oid, cause in sorted(res.left.items()):
        print("  LEFT %s: %s — %s" % (oid, cause, CAUSE_MEANING.get(cause, "")))
    return 3 if res.left else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", action="store_true", help="print the start line, the process block "
                    "and the conservation line; exit 3 on a ROLES MISMATCH")
    ap.add_argument("--drain-plan", dest="drain_plan", action="store_true",
                    help="admit this run's intake and append the `planned` event under the write lock")
    ap.add_argument("--drain-close", dest="drain_close", action="store_true",
                    help="check every admitted role finished; exit 3 when any is left")
    ap.add_argument("--run", metavar="ID")
    ap.add_argument("--render-route", dest="render_route", choices=("yes", "no"),
                    help="whether THIS session has a render route (mcp__Claude_Browser__preview_start)")
    ap.add_argument("--attended", action="store_true")
    ap.add_argument("--intake", type=int, metavar="N", help="with --attended: COMPANIES this session admits "
                    "(1..100), named by the owner")
    ap.add_argument("--already-locked", dest="already_locked", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--now", metavar="ISO", help="for tests: the clock")
    args = ap.parse_args(argv)
    from _root import profile_root
    root = profile_root()
    try:
        if args.report:
            return _cmd_report(args, root)
        if args.drain_plan:
            return _cmd_plan(args, root)
        if args.drain_close:
            return _cmd_close(args, root)
    except (LifecycleError, _journal.JournalError, ValueError) as e:
        print("⛔ %s" % e, file=sys.stderr)
        return 2
    ap.error("give --report, --drain-plan or --drain-close")


if __name__ == "__main__":
    sys.exit(main())
