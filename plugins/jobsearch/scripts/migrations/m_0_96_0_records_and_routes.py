"""Migration 0.96.0: `m_0_96_0_records_and_routes()`, whose own docstring says what it does and why.

One module per registered migration (design-component-segmentation.md §5): listed in `registry.py`, frozen once released (§5.5).

SELF-CONTAINED, ON PURPOSE. It imports no other migration and no entry point: the posting-address classifier, the play structure hash, both shipped play bodies and the
shape of a notice ask (`channel_catalog._ask_row`, X8) are FROZEN COPIES below (docs/design-jobsearch-0.96.0.md 4). A later change to `capture_identity/address.py`, to
`plays.py` or to `channel_catalog.py` must never change what a released migration does, and an equality test between a copy and its original would push someone to edit
this file the first time the original legitimately changes, so each copy is held by its own golden table instead (`tests/capture_identity/test_address.py` holds the
shipped classifier's; `tests/migrations/test_m_0_96_0_records_and_routes.py` holds this one's, written once at 0.96.0 and frozen with this file). The one thing it asks of
the live engine is read-only and carries no data: to say which roles moved (X6) it runs the engine's own `plays` evaluator in a CHILD PROCESS (`positions`), so no entry
point is imported here; a child that cannot run leaves the ask without positions, never the data unwritten."""

import copy
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from journaling.pins import RECORDS_MIGRATION, RECORDS_PIN, earliest_pin_at_scan
from journaling.row_kinds import record_profile_schema
from journaling.tables import JournalError
from migrations.support_config import _load_config, _rewrite_config
from migrations.support_jsonl import _rewrite_jsonl
from migrations.support_pins import _browser_fallback_asks

VERSION = "0.96.0"


# KEYED "0.96.0" (docs/design-jobsearch-0.96.0.md 4; group file docs/groups/jobsearch-0.96.0.md) -- 0.95.4 is the newest jobsearch release at the branch base
# (`jobsearch--v0.95.4` is tagged), so a profile stamped "0.95.4" (or lower) fires a migration keyed "0.96.0" through pending_for()'s strict `<`. The version appears
# literally in the migration's name, its registry key, the pin (`journaling.pins.RECORDS_PIN`), the `.pre-0.96.0` copies, its test files' names and the group file, so a
# re-key is one commit by release-manager before any tag. It runs LAST among the migrations. Its FIRST WRITE is the profile pin.
PRE_CONFIG = "config.json.pre-0.96.0"
PRE_PLAYS = os.path.join("data", "plays.jsonl.pre-0.96.0")
ASK_URLS = "jd-url-not-a-posting"
ASK_NOT_REORDERED = "plays-not-reordered"
ASK_REORDERED = "plays-reordered"
ASK_INDEED = "source-notice:indeed-browser-fallback"
SESSION_NOTICE_INDEED = "source-notice:indeed"
INDEED = "indeed"
CATALOG_REV_THIS_RELEASE = 4                   # a row stamped at this revision or later has been through 0.96.0's catalog (X4)

# ---- the frozen posting-address classifier (a COPY of `capture_identity.address` as shipped at 0.96.0) ----------------------------------------------------------
SEARCH_KEYS = frozenset({"q", "query", "keyword", "keywords", "search", "k"})
SEARCH_SEGMENTS = frozenset({"search", "search-offers", "search-results", "jobs-search", "find-jobs"})
LISTING_ENDS = frozenset({"jobs", "careers", "openings", "positions"})
JOB_ID_KEYS = frozenset({"currentjobid", "gh_jid", "jid", "jobid", "job_id", "jobids", "id", "reqid", "req_id", "requisitionid"})
_LINKEDIN_VIEW = re.compile(r"^/(?:comm/)?jobs/view/(?:[^/?#]*-)?\d+/?$")
_DIGITS = re.compile(r"^\d+$")


def posting_url_class(url):
    """`posting`, `search`, `listing` or `unknown` for an address (the frozen copy). Never raises."""
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
        host = (parts.hostname or "").lower()
        scheme = (parts.scheme or "").lower()
    except ValueError:
        return "unknown"
    if scheme not in ("http", "https") or not host:
        return "unknown"
    pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    keys = {k.lower() for k, _v in pairs}
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        if _LINKEDIN_VIEW.match(parts.path) or any(k.lower() == "currentjobid" and _DIGITS.match(v) for k, v in pairs):
            return "posting"
    segs = [s.lower() for s in parts.path.split("/") if s]
    if keys & SEARCH_KEYS or set(segs) & SEARCH_SEGMENTS:
        return "search"
    if segs and segs[-1] in LISTING_ENDS and not keys & JOB_ID_KEYS:
        return "listing"
    return "posting"


# ---- the frozen play structure (a COPY of `plays.canonical_structure` / `plays.pattern_sha` as shipped at 0.95.4 and 0.96.0) -----------------------------------
def _canonical_structure(play):
    params = {}
    for name, spec in (play.get("params") or {}).items():
        if isinstance(spec, (int, float)):
            params[name] = {"min": None, "max": None, "anchor": None, "arms": []}
            continue
        arms = [{"when": a.get("when")} for a in (spec.get("unless") or [])]
        params[name] = {"min": spec.get("min"), "max": spec.get("max"), "anchor": spec.get("anchor"), "arms": arms}
    return {"steps": play.get("steps"), "goal": play.get("goal"), "params": params}


def _pattern_sha(play):
    blob = json.dumps(_canonical_structure(play), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


# What the structure of each shipped pattern hashed to at 0.95.4 (`OLD_SHA`) and hashes to at 0.96.0 (`NEW_SHA`). The 0.95.4 bodies are held by `tests/migrations/
# test_m_0_96_0_records_and_routes.py` (they hash to `OLD_SHA`); only the 0.96.0 bodies are carried here, because they are what a row is rewritten TO.
OLD_SHA = {"referral-first": "edb49f817dc4", "recruiter-direct": "8ce71924e5f7"}
NEW_SHA = {"referral-first": "07ceb3389c54", "recruiter-direct": "8a5d3931d3be"}
NEW_GOAL = "interview-scheduled"
NEW_STEPS = {
    "referral-first": [
        {"id": "identify-insider", "when": ["!insider-known", "!referral-resolved:referral_wait_days:insider_search_days"],
         "do": {"kind": "research", "find": "insider"}},
        {"id": "reach-insider", "when": ["insider-known", "!done:reach-insider"],
         "do": {"kind": "touch", "touch_type": "referral-ask", "to": "insider"}, "say": ["referral-ask"]},
        {"id": "apply", "when": ["!application-submitted", "referral-resolved:referral_wait_days:insider_search_days"], "do": {"kind": "apply"}},
        {"id": "identify-recruiter", "when": ["application-submitted", "!recruiter-known"], "do": {"kind": "research", "find": "recruiter"}},
        {"id": "verify-open", "when": ["recruiter-known", "!has-referral", "referral-resolved:referral_wait_days:insider_search_days", "!done:verify-open"],
         "do": {"kind": "touch", "touch_type": "first-touch", "to": "recruiter"}, "say": ["ask-open"]},
        {"id": "contact-recruiter", "when": ["recruiter-known", "pitch-ready", "!done:contact-recruiter"],
         "do": {"kind": "touch", "touch_type": "first-touch", "to": "recruiter"},
         "say": [{"when": ["has-referral"], "content": "referral"}, "fit", "ask-conversation"]},
    ],
    "recruiter-direct": [
        {"id": "identify-recruiter", "when": ["!recruiter-known", "!search-resolved:recruiter:recruiter_search_days"],
         "do": {"kind": "research", "find": "recruiter"}},
        {"id": "verify-open", "when": ["recruiter-known", "!done:verify-open", "!done:contact-recruiter"],
         "do": {"kind": "touch", "touch_type": "first-touch", "to": "recruiter"}, "say": ["ask-open"]},
        {"id": "apply", "when": ["!application-submitted"], "do": {"kind": "apply"}},
        {"id": "contact-recruiter", "when": ["recruiter-known", "role-open", "!done:contact-recruiter"],
         "do": {"kind": "touch", "touch_type": "first-touch", "to": "recruiter"}, "say": ["fit", "ask-conversation"]},
    ],
}
RECRUITER_SEARCH_DAYS = {
    "days": 2, "min": 1, "max": 14, "anchor": "plan", "set_on": None,
    "why": "a search that finds no recruiter must not hold the application back for long — the window runs from the first attempt to find one, and the day it "
           "closes is the day the application goes out without one"}


def m_0_96_0_records_and_routes(profile, apply_it, _inject_fault=None):
    """0.96.0 -- what a run records is what happened (dev 1114-1124, dev 784; docs/design-jobsearch-0.96.0.md 4).

    WHAT IT DOES, IN THIS ORDER (preserve, then transform; every write is atomic; success is the re-read of the disk)
      1. THE PIN, FIRST: one `profile-schema` event, `min_engine: 0.96.0`, unless the journal already shows a pin at or above it. From then on an engine of
         0.86.0 to 0.95.4 stops at its first journal read ("pinned ahead, update the plugin"), and never meets a `panel` or `retry` row, a connector reason, a
         `connector` mechanism, an `opportunities.req_id` or an invite row it would misread. An engine below 0.86.0 is not protected (it never was).
      2. ROUTE PREFERENCE: only when `config.json` STORES `sourcing.route_preference` and it lacks `connector`, `connector` goes first (an absent key stays absent: the
         default already puts it first). A value that is not a list is PENDING and never rewritten.
      3. OD-6, THE LISTING ASK: every opportunity whose `jd_url` the frozen classifier calls `search` or `listing` is listed in ONE ask (`jd-url-not-a-posting`, once, open
         or resolved). NOTHING IS NULLED and no opportunity row is touched.
      4. CF-1, THE PLAYS REORDERED: an adopted `referral-first` or `recruiter-direct` row whose own structure still hashes to its stamp, and to the 0.95.4 hash, takes
         the 0.96.0 steps (networking before `apply`). A row the person edited, one stamped from another version and an unreadable one are NEVER written: one ask
         lists them (`plays-not-reordered`). X6: one system ask (`plays-reordered`) lists each live role of a confirmed plan whose next step moved, old to new.
         `data/plays.jsonl` is copied to `data/plays.jsonl.pre-0.96.0` first, byte for byte, never over an existing copy.
      5. CF-3 (X4, X8), INDEED: each live `indeed` row stamped below catalog revision 4 is classified. Created by the default (stamped, and a `source-notice:indeed` ask
         dated the row's own `channel_catalog_on`): no config change, ONE notice ask (`source-notice:indeed-browser-fallback`) with the command that keeps the browser
         sweep. Anything else (unstamped, no notice, another date): the person turned it on, so `indeed` is appended to `sourcing.browser_always` only if absent. A
         retired row or no row is off: nothing. The one case the stores cannot tell apart (default, then off and on) reads as default, and the notice hands over
         the command. `config.json` is copied to `config.json.pre-0.96.0` once, before the first config write (steps 2 and 5 write it together).
      6. NOTHING ELSE. No catalog row, message, commitment or opportunity is written; no `read_depth`, `kind`, `req_id` or `attachments` is backfilled.

    IDEMPOTENT. The pin exists and nothing is selected => `(True, "")`. The config is written only while it is byte-identical to its copy (or no copy exists; an
    absent config is preserved as an EMPTY copy, final review F7), so a lost-pin re-run never re-adds an Indeed the person removed with `route.py --browser-always
    indeed off` (X4). The catalog reconcile does NOT restamp a 0.95.4 `indeed` row (Indeed's managed projection, its `entry_sha`, is unchanged at revision 4, so the
    row keeps its revision and its `channel_catalog_on`): a default row still reads as default on a re-run, because its notice still matches its stamp. The revision
    test skips the rows stamped at revision 4 or above, the ones a 0.96.0 engine created (a new install's row carries no 0.95.4 notice and would otherwise read as
    explicit). The asks are by id, whatever their status, and a transformed play is `current` on the next read.

    UNDO: restore `config.json.pre-0.96.0` (an EMPTY copy means there was no config.json: delete it) and `data/plays.jsonl.pre-0.96.0`; resolve the asks; the pin
    stays, as every pin does.

    PREREQUISITES, READ-ONLY, each PENDING naming its cause with NOTHING written (the pin included): `config.json` reads and the keys this touches are the shapes it
    expects, `data/opportunities.jsonl`, `data/plays.jsonl`, `data/channels.jsonl` and `data/asks.jsonl` parse line by line, the journal's pin can be scanned.

    `_inject_fault` is a TEST SEAM: "before-pin", "after-pin", "after-config", "after-preserve" and "after-plays" raise at that point (a crash the next run must
    complete from). Returns `(done, message)`."""
    plan, why = _read_plan(profile)
    if why:
        return False, _pending(why, False)
    if not _has_work(plan):
        return True, ""
    if not apply_it:
        return True, _would(plan)
    if _inject_fault == "before-pin":
        raise RuntimeError("injected fault: before-pin")
    if plan["need_pin"]:
        failure = _write_pin(profile)
        if failure:
            return False, failure
    if _inject_fault == "after-pin":
        raise RuntimeError("injected fault: after-pin")
    try:
        _write_config(profile, plan)
        if _inject_fault == "after-config":
            raise RuntimeError("injected fault: after-config")
        _append_ask(profile, plan["asks"].get(ASK_URLS))
        _write_plays(profile, plan, _inject_fault)
        _append_ask(profile, plan["asks"].get(ASK_INDEED))
    except OSError as e:
        return False, _pending("a write failed (%s)" % e, True)
    left = _re_read(profile, plan)
    if left:
        return False, _pending("the disk does not show what was written: %s" % "; ".join(left), True)
    return True, _said(plan)


def _pending(why, pinned):
    return ("  ⏳ 0.96.0 PENDING -- %s. %s This runs again next session."
            % (why, "The profile pin IS recorded; what was written is kept." if pinned else "Nothing was written."))


# ---- the plan: reads only ----------------------------------------------------------------------------------------------------------------------------------
def _read_plan(profile):
    """`(plan, None)` or `(None, the sentence naming what could not be read)`. Reads only."""
    today = datetime.date.today().isoformat()
    cfg_path, cfg, cfg_err = _load_config(profile)
    if cfg_err is not None or (cfg is not None and not isinstance(cfg, dict)):
        return None, "config.json cannot be read (%s)" % (cfg_err if cfg_err is not None else "it is not an object")
    sourcing = (cfg or {}).get("sourcing")
    if sourcing is not None and not isinstance(sourcing, dict):          # final review F6: null is an empty `sourcing`; a list or a string is never rewritten
        return None, "config.json's sourcing is %r, not an object, and a value of another shape is never rewritten" % (sourcing,)
    pref = sourcing.get("route_preference") if isinstance(sourcing, dict) else None
    if isinstance(sourcing, dict) and "route_preference" in sourcing and not isinstance(pref, list):
        return None, "config.json's sourcing.route_preference is %r, not a list, and an unreadable preference is never rewritten" % (pref,)
    opps, err = _read_store(profile, "opportunities.jsonl")
    plays, perr = _read_store(profile, "plays.jsonl")
    channels, cerr = _read_store(profile, "channels.jsonl")
    asks, aerr = _browser_fallback_asks(profile)
    for e in (err, perr, cerr, aerr):
        if e:
            return None, e
    plan = {"today": today, "need_pin": earliest_pin_at_scan(profile, RECORDS_PIN) is None, "cfg": cfg, "cfg_path": cfg_path, "asks": {}, "prefs": False,
            "always": False, "urls": [], "plays": [], "listed": [], "play_rows": plays, "opps": opps, "ask_ids": {a.get("id") for a in asks}}
    plan["prefs"] = isinstance(pref, list) and "connector" not in pref
    why = _plan_indeed(plan, channels, asks, sourcing)
    if why:
        return None, why
    plan["urls"] = [(r.get("id"), r.get("jd_url")) for r in opps if posting_url_class(r.get("jd_url")) in ("search", "listing") and r.get("jd_url")]
    _plan_plays(plan)
    _plan_asks(plan)
    return plan, None


def _read_store(profile, name):
    """`(rows, None)` for `data/<name>` (absent is `([], None)`), or `(None, the sentence)` when a line does not parse or a row is not an object."""
    path = os.path.join(profile, "data", name)
    if not os.path.exists(path):
        return [], None
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return None, "data/%s cannot be read (%s)" % (name, e)
    rows = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as e:
            return None, "data/%s line %d does not parse (%s)" % (name, n, e)
        if not isinstance(row, dict):
            return None, "data/%s line %d is not an object" % (name, n)
        rows.append(row)
    return rows, None


def _plan_indeed(plan, channels, asks, sourcing):
    """Step 5: `plan["always"]` (append `indeed` to `sourcing.browser_always`) and `plan["notice"]` (the ask is due). A sentence when the config cannot take the key."""
    live = [r for r in channels if (r.get("id") == INDEED or r.get("channel_catalog_entry") == INDEED) and r.get("relationship_status") != "retired"]
    rows = [r for r in live if not _through_0_96_0(r)]
    plan["notice"] = False
    if not rows:
        return None
    row = rows[0]
    plan["indeed_id"] = row.get("id") or INDEED
    stamped = row.get("channel_catalog_entry") == INDEED
    notices = [a for a in asks if a.get("id") == SESSION_NOTICE_INDEED]
    by_default = stamped and any(a.get("created") == row.get("channel_catalog_on") for a in notices)
    if by_default:
        plan["notice"] = True
        return None
    have = sourcing.get("browser_always") if isinstance(sourcing, dict) else None
    if "browser_always" in (sourcing or {}) and not isinstance(have, list):
        return "config.json's sourcing.browser_always is %r, not a list" % (have,)
    plan["always"] = INDEED not in (have or [])
    return None


def _through_0_96_0(row):
    """True when the row's stamp says the catalog revision of this release has already restamped it (X4): it has been through 0.96.0."""
    rev = row.get("channel_catalog_rev")
    return isinstance(rev, int) and not isinstance(rev, bool) and rev >= CATALOG_REV_THIS_RELEASE


def classify_play(row):
    """`None` (not a play this migration reads), or one of `transform`, `current`, `edited`, `other-version`, `unreadable`."""
    pattern = row.get("pattern")
    if pattern not in OLD_SHA:
        return None
    try:
        if not isinstance(row.get("steps"), list) or not all(isinstance(s, dict) for s in row["steps"]):
            return "unreadable"
        params = row.get("params")
        if params is not None and not isinstance(params, dict):
            return "unreadable"
        for spec in (params or {}).values():
            if isinstance(spec, bool) or not isinstance(spec, (int, float, dict)):
                return "unreadable"
            if isinstance(spec, dict) and not all(isinstance(a, dict) for a in (spec.get("unless") or [])):
                return "unreadable"
        if not isinstance(row.get("pattern_sha"), str):
            return "unreadable"
        own = _pattern_sha(row)
    except (AttributeError, TypeError, ValueError):
        return "unreadable"
    if own != row["pattern_sha"]:
        return "edited"
    if own == OLD_SHA[pattern]:
        return "transform"
    return "current" if own == NEW_SHA[pattern] else "other-version"


def reordered(row, today):
    """The 0.96.0 form of an unedited 0.95.4 row of `referral-first` or `recruiter-direct` (a new dict; the row is untouched), or None when the result does not hash to
    `NEW_SHA` (a row this migration cannot prove it rewrote correctly is never written)."""
    pattern = row["pattern"]
    new = copy.deepcopy(row)
    new["steps"] = copy.deepcopy(NEW_STEPS[pattern])
    new["goal"] = NEW_GOAL
    params = new.get("params") if isinstance(new.get("params"), dict) else {}
    new["params"] = params
    if pattern == "referral-first":
        params["insider_search_days"]["anchor"] = "plan"
    elif "recruiter_search_days" not in params:
        params["recruiter_search_days"] = copy.deepcopy(RECRUITER_SEARCH_DAYS)
    new["pattern_sha"] = NEW_SHA[pattern]
    new["pattern_reconciled_on"] = today
    return new if _pattern_sha(new) == NEW_SHA[pattern] else None


def _plan_plays(plan):
    """Step 4: `plan["plays"]` = `[(index, new row)]` to write, `plan["listed"]` = `[(play id, pattern, why)]` to list."""
    for i, row in enumerate(plan["play_rows"]):
        kind = classify_play(row)
        if kind == "transform":
            new = reordered(row, plan["today"])
            if new is None:
                plan["listed"].append((row.get("id"), row.get("pattern"), "unreadable"))
            else:
                plan["plays"].append((i, new))
        elif kind in ("edited", "other-version", "unreadable"):
            plan["listed"].append((row.get("id"), row.get("pattern"), kind))


def _plan_asks(plan):
    """The ask rows this run owes, by id, each only when no ask of that id exists (open or resolved)."""
    have, today, asks = plan["ask_ids"], plan["today"], plan["asks"]
    if plan["urls"] and ASK_URLS not in have:
        asks[ASK_URLS] = _urls_ask(plan["urls"], today)
    if plan["listed"] and ASK_NOT_REORDERED not in have:
        asks[ASK_NOT_REORDERED] = _not_reordered_ask(plan["listed"], today)
    if plan["notice"] and ASK_INDEED not in have:
        asks[ASK_INDEED] = _indeed_ask(today, plan["indeed_id"])


def _has_work(plan):
    return bool(plan["need_pin"] or plan["prefs"] or plan["always"] or plan["plays"] or plan["asks"])


def _would(plan):
    parts = []
    if plan["need_pin"]:
        parts.append("would pin the profile to jobsearch %s (one `profile-schema` journal event)" % RECORDS_PIN)
    if plan["prefs"]:
        parts.append("would put `connector` first in config.json's sourcing.route_preference")
    if plan["always"]:
        parts.append("would keep the Indeed browser sweep you turned on (add `indeed` to sourcing.browser_always)")
    if plan["plays"]:
        parts.append("would reorder %d adopted play(s) so the networking step comes before `apply`" % len(plan["plays"]))
    for aid in plan["asks"]:
        parts.append("would write the ask %s" % aid)
    return "  " + "; ".join(parts)


def _said(plan):
    parts = ["pinned the profile to jobsearch %s" % RECORDS_PIN] if plan["need_pin"] else ["the profile was already pinned to jobsearch %s" % RECORDS_PIN]
    if plan["prefs"]:
        parts.append("put `connector` first in your route preference (the original is config.json.pre-0.96.0)")
    if plan["always"]:
        parts.append("kept your Indeed browser sweep running every board day (sourcing.browser_always)")
    if plan["plays"]:
        parts.append("reordered %d adopted play(s) (the originals are data/plays.jsonl.pre-0.96.0)" % len(plan["plays"]))
    if plan["listed"]:
        parts.append("left %d play(s) as they were (ask %s)" % (len(plan["listed"]), ASK_NOT_REORDERED))
    if plan["urls"]:
        parts.append("listed %d role(s) whose posting address is a search or listing page (ask %s; nothing was changed)" % (len(plan["urls"]), ASK_URLS))
    return "  ✅ 0.96.0 records and routes -- " + "; ".join(parts) + "."


# ---- the writes -------------------------------------------------------------------------------------------------------------------------------------------
def _write_pin(profile):
    """Append the pin and re-read the file (the TOLERANT scan: a journal pinned above the running engine refuses `journal.read`). None, or the PENDING line. The body of
    `m_0_94_0_role_first._write_pin` with this release's constants (a released migration is frozen and no migration imports another)."""
    runs_path = os.path.join(profile, "data", "runs.jsonl")
    try:
        try:
            size = os.path.getsize(runs_path)
        except OSError:
            size = 0                        # no journal yet: `journal.append` creates it
        if size:
            with open(runs_path, "rb") as fh:
                fh.seek(size - 1)
                last = fh.read(1)
            if last != b"\n":
                with open(runs_path, "ab") as fh:
                    fh.write(b"\n")          # `journal.append` writes a whole line: never glue one onto an unterminated one
        record_profile_schema(profile, RECORDS_PIN, RECORDS_MIGRATION)
    except (JournalError, OSError) as e:
        return _pending("the profile pin could not be recorded: %s" % e, False)
    if earliest_pin_at_scan(profile, RECORDS_PIN) is None:
        return _pending("the profile pin could not be recorded: the pin is not in the journal after the append", False)
    return None


def _copy_once(src, dst):
    """Copy `src` to `dst` byte for byte, never over an existing `dst` (a copy already there holds the originals: it was taken before any write)."""
    if not os.path.exists(dst):
        shutil.copyfile(src, dst + ".tmp")
        os.replace(dst + ".tmp", dst)


def _same_bytes(a, b):
    with open(a, "rb") as fa, open(b, "rb") as fb:
        return fa.read() == fb.read()


def _write_config(profile, plan):
    """Steps 2 and 5's one config write: copy, then rewrite atomically. Only while `config.json` is byte-identical to its copy (or no copy exists): a config the
    person has changed since this ran is never written again, so a removed Indeed is never re-added. When there was NO `config.json`, the copy is an EMPTY file
    (a config that loads is never empty, so the two cannot be confused): the absence is preserved byte for byte, and "unchanged since the copy" means still
    absent, so a lost-pin re-run tells "already planned" from "first run" without a prior config (final review F7). A null `sourcing` is an empty one (F6)."""
    if not (plan["prefs"] or plan["always"]):
        return
    path, cfg = plan["cfg_path"], copy.deepcopy(plan["cfg"])
    copy_path = os.path.join(profile, PRE_CONFIG)
    if os.path.exists(copy_path) and not (_same_bytes(path, copy_path) if os.path.exists(path) else os.path.getsize(copy_path) == 0):
        plan["prefs"] = plan["always"] = False
        return
    if os.path.exists(path):
        _copy_once(path, copy_path)
    elif not os.path.exists(copy_path):
        with open(copy_path + ".tmp", "wb"):
            pass                            # the preserved absence: zero bytes
        os.replace(copy_path + ".tmp", copy_path)
    cfg = cfg if isinstance(cfg, dict) else {}
    if cfg.get("sourcing") is None:
        cfg["sourcing"] = {}
    sourcing = cfg["sourcing"]
    if plan["prefs"]:
        sourcing["route_preference"] = ["connector"] + [m for m in sourcing["route_preference"] if m != "connector"]
    if plan["always"]:
        sourcing["browser_always"] = list(sourcing.get("browser_always") or []) + [INDEED]
    _rewrite_config(path, cfg)


def _append_ask(profile, row):
    """Append `row` to data/asks.jsonl unless an ask of its id is there (by id, whatever its status). A None row is nothing."""
    if row is None:
        return
    asks, err = _browser_fallback_asks(profile)
    if err:
        raise OSError(err)
    if any(a.get("id") == row["id"] for a in asks):
        return
    os.makedirs(os.path.join(profile, "data"), exist_ok=True)
    _rewrite_jsonl(os.path.join(profile, "data", "asks.jsonl"), asks + [row])


def _write_plays(profile, plan, fault):
    """Step 4's writes: copy `data/plays.jsonl`, append the asks, rewrite the file with the transformed rows (every other line kept as it was, byte for byte)."""
    path = os.path.join(profile, "data", "plays.jsonl")
    if plan["plays"]:
        _copy_once(path, os.path.join(profile, PRE_PLAYS))
        if fault == "after-preserve":
            raise RuntimeError("injected fault: after-preserve")
        moved = _moved_roles(profile, plan)
        _append_ask(profile, _reordered_ask(moved, plan["today"]) if ASK_REORDERED not in plan["ask_ids"] else None)
    _append_ask(profile, plan["asks"].get(ASK_NOT_REORDERED))
    if plan["plays"]:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        changed = {}
        rows_seen = 0
        for n, line in enumerate(lines):
            if not line.strip():
                continue
            for index, new in plan["plays"]:
                if index == rows_seen:
                    changed[n] = json.dumps(new, ensure_ascii=False)
            rows_seen += 1
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write("\n".join(changed.get(n, line) for n, line in enumerate(lines)) + "\n")
        os.replace(tmp, path)
    if fault == "after-plays":
        raise RuntimeError("injected fault: after-plays")


# ---- X6: which roles moved ----------------------------------------------------------------------------------------------------------------------------------
# Run by `positions` in a child process (`python3 -B -c <this> <the engine's scripts directory>`), with the profile named by CLAUDESEARCH_ROOT and one JSON document on
# stdin `{"profile", "old", "new", "today"}`; prints one line, `@@POSITIONS@@ <json>`: `[[opp id, old position, new position], ...]` for each live role of a CONFIRMED
# plan whose play is in `new`. A position is in the words `plays.py --confirm` uses.
_POSITIONS_CODE = """
import json, sys
sys.path.insert(0, sys.argv[1])
import plays
doc = json.load(sys.stdin)
ctx = plays.Context(doc["profile"])


def word(ns):
    if ns.kind == "step":
        return "%s %s" % ((ns.detail or {}).get("kind", "step"), ns.step)
    if ns.kind == "waiting":
        return "waiting until %s" % ns.until
    return {"stalled": "STALLED", "goal-reached": "goal reached"}.get(ns.kind, ns.kind)


out = []
for opp in sorted(ctx.opps, key=lambda o: o.get("id") or ""):
    pl = ctx.plans_by_id.get(opp.get("plan_id"))
    if not pl or pl.get("play_confirmed") is not True or pl.get("play_id") not in doc["new"]:
        continue
    a = plays.next_step(pl, doc["old"][pl["play_id"]], opp, ctx, doc["today"])
    b = plays.next_step(pl, doc["new"][pl["play_id"]], opp, ctx, doc["today"])
    if {a.kind, b.kind} & {"closed", "no-plan", "no-play", "manual"}:
        continue
    out.append([opp.get("id"), word(a), word(b)])
print("@@POSITIONS@@ " + json.dumps(out))
"""
POSITIONS_TIMEOUT_S = 20


def positions(profile, old, new, today):
    """`[(opp id, old position, new position)]` for every live role of a confirmed plan whose play is in `new` (old and new rows by play id), moved or not, or None when
    the engine's evaluator could not run (a child process that fails, times out or prints nothing readable). Reads only."""
    scripts = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        r = subprocess.run([sys.executable, "-B", "-c", _POSITIONS_CODE, scripts], input=json.dumps({"profile": profile, "old": old, "new": new, "today": today}),
                           capture_output=True, text=True, timeout=POSITIONS_TIMEOUT_S, env=dict(os.environ, CLAUDESEARCH_ROOT=profile))
        line = next((l for l in r.stdout.splitlines() if l.startswith("@@POSITIONS@@ ")), None)
        return [tuple(x) for x in json.loads(line[len("@@POSITIONS@@ "):])] if r.returncode == 0 and line else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _moved_roles(profile, plan):
    """`[(opp id, old position, new position)]` for each live role of a CONFIRMED plan whose play is being rewritten and whose next step moved; `[]` when no confirmed plan
    runs a rewritten play (no role can have moved, and the evaluator is not run); None when positions cannot be computed (the ask then says so)."""
    new = {plan["play_rows"][i].get("id"): row for i, row in plan["plays"]}
    plans, err = _read_store(profile, "plans.jsonl")
    if err is None and not any(p.get("play_confirmed") is True and p.get("play_id") in new for p in plans):
        return []
    got = positions(profile, {r.get("id"): r for r in plan["play_rows"]}, new, plan["today"])
    return None if got is None else [g for g in got if g[1] != g[2]]


# ---- the ask rows ---------------------------------------------------------------------------------------------------------------------------------------------
def _row(ask_id, kind, title, ask, today, note):
    return {"id": ask_id, "kind": kind, "title": title, "ask": ask, "created": today, "act_by": None, "opp_id": None, "channel_id": None, "resolves_when": None,
            "resolved_on": None, "resolution": None, "trigger_kind": None, "trigger_ref": None, "note": note}


def _urls_ask(urls, today):
    lines = ["%s %s" % (i, u) for i, u in urls]
    n = len(urls)
    text = ("%d role%s store%s the address of a search or listing page where the posting address belongs. A search page shows different roles on every visit, so a "
            "read of it can quote another role. Nothing was changed. For each one, find the address of the ONE posting and run: record.py set <id> jd_url <posting "
            "address>\n%s" % (n, "" if n == 1 else "s", "s" if n == 1 else "", "\n".join(lines)))
    return _row(ASK_URLS, "role", "%d role%s store%s a search or listing page as their posting address" % (n, "" if n == 1 else "s", "s" if n == 1 else ""),
                text, today, "\n".join(lines))


def _not_reordered_ask(listed, today):
    lines = ["%s %s %s" % (pid, pattern, why) for pid, pattern, why in listed]
    n = len(listed)
    text = ("The %s now put the networking step before applying, and %d adopted play%s differ%s from the shipped pattern, so %s left as %s. To take the new order, which "
            "replaces your changes to that play, run: plays.py --adopt <pattern> --plan <plan id> --replace\n%s"
            % ("referral-first and recruiter-direct plays", n, "" if n == 1 else "s", "s" if n == 1 else "", "it was" if n == 1 else "they were",
               "it was" if n == 1 else "they were", "\n".join(lines)))
    return _row(ASK_NOT_REORDERED, "role", "%d adopted play%s keep%s their old order because they differ from the shipped pattern"
                % (n, "" if n == 1 else "s", "s" if n == 1 else ""), text, today, "\n".join(lines))


def _reordered_ask(moved, today):
    if moved is None:
        lines, head = [], "which roles moved could not be computed here; `plays.py --confirm <plan id>` prints where each role stands now"
    elif not moved:
        return None
    else:
        lines = ["%s: %s -> %s" % m for m in moved]
        head = "%d role%s moved" % (len(moved), "" if len(moved) == 1 else "s")
    text = ("The referral-first and recruiter-direct plays you adopted now put the networking step before applying (%s).%s"
            % (head, ("\n" + "\n".join(lines)) if lines else ""))
    return _row(ASK_REORDERED, "system", "your adopted plays were reordered: networking comes before applying", text, today, "\n".join(lines) or None)


def _indeed_ask(today, channel_id):
    """The notice for a default Indeed, in the shape `channel_catalog._ask_row` gives every source notice (a FROZEN copy of it, X8): kind `system`, an id with the
    `source-notice:` prefix, so `coordinator.py` prints it once and resolves it."""
    text = ("Indeed is now searched through its connector, and Claude opens Indeed in your browser only when the connector is missing or fails. To keep the browser "
            "sweep running every board day as before, run: route.py --browser-always indeed on")
    return {"id": ASK_INDEED, "kind": "system", "title": "Indeed is searched through its connector now", "ask": text, "created": today, "act_by": None, "opp_id": None,
            "channel_id": channel_id, "resolves_when": None, "resolved_on": None, "resolution": None, "trigger_kind": None, "trigger_ref": None,
            "note": "source-notice rev=%d" % CATALOG_REV_THIS_RELEASE}


# ---- success is the re-read ------------------------------------------------------------------------------------------------------------------------------------
def _re_read(profile, plan):
    """The shortfalls the disk shows after the writes, as a list of sentences (empty means every write this run owed is there)."""
    left = []
    if earliest_pin_at_scan(profile, RECORDS_PIN) is None:
        left.append("the pin is not in the journal")
    _p, cfg, err = _load_config(profile)
    sourcing = (cfg or {}).get("sourcing") if isinstance(cfg, dict) else None
    if err is not None:
        left.append("config.json cannot be read back")
    elif plan["prefs"] and "connector" not in ((sourcing or {}).get("route_preference") or []):
        left.append("`connector` is not in the route preference")
    elif plan["always"] and INDEED not in ((sourcing or {}).get("browser_always") or []):
        left.append("`indeed` is not in sourcing.browser_always")
    asks, aerr = _browser_fallback_asks(profile)
    held = {a.get("id") for a in asks}
    left += ["the ask %s is not in data/asks.jsonl" % aid for aid in plan["asks"] if aid not in held] if not aerr else [aerr]
    plays, perr = _read_store(profile, "plays.jsonl")
    if perr:
        left.append(perr)
    elif plan["plays"]:
        by_id = {r.get("id"): r for r in plays}
        for i, _new in plan["plays"]:
            pid = plan["play_rows"][i].get("id")
            if classify_play(by_id.get(pid) or {}) != "current":
                left.append("the play %s is not in the 0.96.0 order" % pid)
    return left
