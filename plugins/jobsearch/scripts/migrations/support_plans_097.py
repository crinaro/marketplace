"""support_plans_097: steps 5b, 5c and 5d of `m_0_97_0_messaging_first` (design-jobsearch-0.97.0.md 15.10.5, 15.11.3; dev 1143).

Capability module of `m_0_97_0_messaging_first` (one module of `migrations/`, design-component-segmentation.md 5). SELF-CONTAINED, ON PURPOSE: it imports no other migration, no entry
point and no live engine module. What it needs of the 0.97.0 patterns is a FROZEN copy (`shipped_097()`) and the structure hashes (`OLD_SHA_097`, `NEW_SHA_097`) computed from the
0.96.1 and 0.97.0 pattern files and frozen here, the way `m_0_96_0` freezes its own; a later change to a shipped pattern must never change what this released migration does.

  5b  PLANS    preserve `data/plans.jsonl` as `plans.0.96.jsonl`; ONE `support_jsonl._rewrite_jsonl` call: a plan with `play_confirmed: false` that names a real play goes null (the
               seeded default nobody chose), a confirmed or `manual` plan keeps its `play_id`, and the `play_confirmed` key is dropped from every row.
  5c  PLAYS    preserve `data/plays.jsonl` as `plays.0.96.jsonl`; ONE `_rewrite_jsonl` call: a row of a shipped pattern whose own hash is its stamp and the 0.96.1 hash gets the 0.97.0 steps
               and the new parameters, every existing parameter keeping its own `days`, `why` and `set_on`; a row the person edited, another version or one that cannot be read is KEPT
               byte-identical and named in ONE plain `kind: system` ask (`system-plays-kept`). A rewrite that does not hash to `NEW_SHA_097` is not written: it is kept and named.
  5d  ASKS     preserve `data/asks.jsonl` as `asks.0.96.jsonl`; every open ask `plays-reordered` or `plays-not-reordered` (what `m_0_96_0` wrote, naming commands the person never
               runs now) is resolved, its text untouched.

Every step is preserve, then transform, then re-read the disk (`re_read`); a second run finds nothing to do and writes no byte. Python 3.9+, standard library only."""

import copy
import hashlib
import json
import os
import shutil
import _atomic
from migrations import support_jsonl
from migrations.support_validate import _shadow_validate

PLANS_BACKUP, PLAYS_BACKUP, ASKS_BACKUP = "plans.0.96.jsonl", "plays.0.96.jsonl", "asks.0.96.jsonl"
ASK_KEPT = "system-plays-kept"
ASK_REORDERED, ASK_NOT_REORDERED = "plays-reordered", "plays-not-reordered"
RES_REORDERED = "from 0.97.0 plans are chosen for you; nothing to confirm"
RES_SUPERSEDED = "superseded in 0.97.0: your own approaches are kept"
# What step 5 of `m_0_97_0_messaging_first` does to `asks.jsonl`, held once: that migration imports these, and `_descends` below recognises its work by them (the system asks it adds, and the
# open `company-intake` asks it resolves).
STEP5_ASKS = ("system-cadence-messages", "system-cadence-schedule")
STEP5_KIND, STEP5_RESOLUTION = "company-intake", "company approval retired"
KEPT_TITLE = "%d of your own approaches keep your changes"
PHRASE = {"referral-first": "referral first", "recruiter-direct": "recruiter first", "contract-direct": "hiring manager direct", "side-door": "side door"}
# the structure hash of each shipped pattern as 0.96.1 shipped it, and as 0.97.0 ships it (`plays.pattern_sha`, computed from the files: `git show jobsearch--v0.96.1:` and the tree)
OLD_SHA_097 = {"contract-direct": "6e610e41604b", "recruiter-direct": "8a5d3931d3be", "referral-first": "07ceb3389c54", "side-door": "d509997d630e"}
NEW_SHA_097 = {"contract-direct": "7b6a5f00975c", "recruiter-direct": "a5807189af7d", "referral-first": "a5bb53a9281f", "side-door": "55c2500beef9"}
# the 0.97.0 patterns, frozen: what an unedited row is rewritten TO (steps, goal, parameters at their shipped values)
_SHIPPED_097_JSON = r'''{"contract-direct": {"goal":"interview-scheduled","params":{"decider_wait_days":{"anchor":"contact-decider","days":7,"max":21,"min":2,"set_on":null,"why":"a note to the decider left unanswered for a week gets one short follow-up, never a second"}},"steps":[{"do":{"find":"decider","kind":"research"},"id":"identify-decider","when":["!decider-known"]},{"do":{"kind":"touch","to":"decider","touch_type":"first-touch"},"id":"contact-decider","say":["fit","ask-conversation"],"when":["decider-known","!done:contact-decider"]},{"do":{"kind":"touch","to":"decider","touch_type":"chase"},"id":"chase-decider","say":["ask-conversation"],"when":["silent:contact-decider:decider_wait_days","!done:chase-decider"]}]},
 "recruiter-direct": {"goal":"interview-scheduled","params":{"open_wait_days":{"anchor":"verify-open","days":5,"max":14,"min":2,"set_on":null,"why":"a recruiter who has not said within five days whether the role is open gets one short follow-up; a second would read as pressure"},"recruiter_search_days":{"anchor":"plan","days":2,"max":14,"min":1,"set_on":null,"why":"a search that finds no recruiter must not hold the application back for long \u2014 the window runs from the first attempt to find one, and the day it closes is the day the application goes out without one"}},"steps":[{"do":{"find":"recruiter","kind":"research"},"id":"identify-recruiter","when":["!recruiter-known","!search-resolved:recruiter:recruiter_search_days"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"first-touch"},"id":"verify-open","say":["ask-open"],"when":["recruiter-known","!done:verify-open","!done:contact-recruiter"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"chase"},"id":"chase-open","say":["ask-open"],"when":["silent:verify-open:open_wait_days","!done:chase-open","!done:contact-recruiter"]},{"do":{"kind":"apply"},"id":"apply","when":["!application-submitted"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"first-touch"},"id":"contact-recruiter","say":["fit","ask-conversation"],"when":["recruiter-known","role-open","!done:contact-recruiter"]}]},
 "referral-first": {"goal":"interview-scheduled","params":{"insider_search_days":{"anchor":"plan","days":2,"max":14,"min":1,"set_on":null,"why":"the cold path should reach the recruiter no later than the warm path does \u2014 the day a silent insider would time out is the day a search that found nobody goes without"},"open_wait_days":{"anchor":"verify-open","days":5,"max":14,"min":2,"set_on":null,"why":"a recruiter who has not said within five days whether the role is open gets one short follow-up; a second would read as pressure"},"pitch_wait_days":{"anchor":"contact-recruiter","days":7,"max":21,"min":2,"set_on":null,"why":"a pitch left unanswered for a week gets one short follow-up, never a second"},"referral_wait_days":{"anchor":"reach-insider","days":2,"max":14,"min":1,"set_on":null,"unless":[{"days":5,"when":["recruiter-first"],"why":"the recruiter already heard from the candidate before the ask, so the place in the queue is held and the insider's answer is worth a longer wait"}],"why":"waiting longer than two days for the insider's answer lets the recruiter's queue move past this application \u2014 the window runs from the day the ask went out"}},"steps":[{"do":{"find":"insider","kind":"research"},"id":"identify-insider","when":["!insider-known","!referral-resolved:referral_wait_days:insider_search_days"]},{"do":{"kind":"touch","to":"insider","touch_type":"referral-ask"},"id":"reach-insider","say":["referral-ask"],"when":["insider-known","!done:reach-insider"]},{"do":{"kind":"apply"},"id":"apply","when":["!application-submitted","referral-resolved:referral_wait_days:insider_search_days"]},{"do":{"find":"recruiter","kind":"research"},"id":"identify-recruiter","when":["application-submitted","!recruiter-known"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"first-touch"},"id":"verify-open","say":["ask-open"],"when":["recruiter-known","!has-referral","referral-resolved:referral_wait_days:insider_search_days","!done:verify-open"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"first-touch"},"id":"contact-recruiter","say":[{"content":"referral","when":["has-referral"]},"fit","ask-conversation"],"when":["recruiter-known","pitch-ready","!done:contact-recruiter"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"chase"},"id":"chase-open","say":["ask-open"],"when":["silent:verify-open:open_wait_days","!done:chase-open","!done:contact-recruiter"]},{"do":{"kind":"touch","to":"recruiter","touch_type":"chase"},"id":"chase-pitch","say":["ask-conversation"],"when":["silent:contact-recruiter:pitch_wait_days","!done:verify-open","!done:chase-pitch"]}]},
 "side-door": {"goal":"interview-scheduled","params":{"named_wait_days":{"anchor":"named-note","days":7,"max":21,"min":2,"set_on":null,"why":"a note naming who pointed the way, left unanswered for a week, gets one short follow-up, never a second"},"side_wait_days":{"anchor":"ask-side","days":5,"max":14,"min":2,"set_on":null,"why":"a side contact who has not answered within five days gets one short follow-up asking who to talk to, never a second"}},"steps":[{"do":{"find":"side-contact","kind":"research"},"id":"find-side-contact","when":["!side-contact-known"]},{"do":{"kind":"touch","to":"side-contact","touch_type":"intro-request"},"id":"ask-side","say":["ask-open","ask-who"],"when":["side-contact-known","!done:ask-side"]},{"do":{"kind":"touch","to":"decider","touch_type":"first-touch"},"id":"named-note","say":["named-referral","fit","ask-conversation"],"when":["done:ask-side","referrer-named","!done:named-note"]},{"do":{"kind":"touch","to":"side-contact","touch_type":"chase"},"id":"chase-side","say":["ask-open","ask-who"],"when":["silent:ask-side:side_wait_days","!done:named-note","!done:chase-side"]},{"do":{"kind":"touch","to":"decider","touch_type":"chase"},"id":"chase-named","say":["named-referral","ask-conversation"],"when":["silent:named-note:named_wait_days","!done:chase-named"]}]}}'''


def shipped_097():
    """The frozen 0.97.0 pattern bodies, a fresh copy on every call."""
    return json.loads(_SHIPPED_097_JSON)


def _canonical(play):
    params = {}
    for name, spec in (play.get("params") or {}).items():
        if isinstance(spec, (int, float)):
            params[name] = {"min": None, "max": None, "anchor": None, "arms": []}
            continue
        arms = [{"when": a.get("when")} for a in (spec.get("unless") or [])]
        params[name] = {"min": spec.get("min"), "max": spec.get("max"), "anchor": spec.get("anchor"), "arms": arms}
    return {"steps": play.get("steps"), "goal": play.get("goal"), "params": params}


def _sha(play):
    return hashlib.sha256(json.dumps(_canonical(play), sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:12]


def classify(row):
    """`None` (not a play of a shipped pattern), or `transform`, `current`, `edited`, `other-version`, `unreadable`."""
    pattern = row.get("pattern")
    if pattern not in OLD_SHA_097:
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
        own = _sha(row)
    except (AttributeError, TypeError, ValueError):
        return "unreadable"
    if own != row["pattern_sha"]:
        return "edited"
    if own == OLD_SHA_097[pattern]:
        return "transform"
    return "current" if own == NEW_SHA_097[pattern] else "other-version"


def transformed(row, today):
    """The 0.97.0 form of an unedited 0.96.1 row (a new dict; `row` is untouched), or None when the result does not hash to `NEW_SHA_097`."""
    pattern = row["pattern"]
    new = copy.deepcopy(row)
    body = shipped_097()[pattern]
    new["steps"], new["goal"] = copy.deepcopy(body["steps"]), body["goal"]
    params = new["params"] if isinstance(new.get("params"), dict) else {}
    new["params"] = params
    for name, spec in body["params"].items():
        if name not in params:
            params[name] = copy.deepcopy(spec)
    new["pattern_sha"], new["pattern_reconciled_on"] = NEW_SHA_097[pattern], today
    return new if _sha(new) == NEW_SHA_097[pattern] else None


def _parse(raw, name):
    """`(rows, None)` for the bytes of a JSONL store, or `(None, the sentence)`."""
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError as e:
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


def _read(profile, name):
    """`(rows, raw bytes, None)` for `data/<name>` (absent: `([], b"", None)`), or `(None, None, the sentence)`."""
    path = os.path.join(profile, "data", name)
    if not os.path.exists(path):
        return [], b"", None
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        return None, None, "data/%s cannot be read (%s)" % (name, e)
    rows, err = _parse(raw, name)
    return rows, (raw if err is None else None), err


def _touched(old):
    """True when `old` (a row of the asks backup) is one this migration resolves: an open `company-intake` ask (step 5), an open `plays-reordered` or `plays-not-reordered` ask (5d)."""
    return not old.get("resolved_on") and (old.get("kind") == STEP5_KIND or old.get("id") in (ASK_REORDERED, ASK_NOT_REORDERED))


def _own_edit(old, new):
    """True when `new` is `old`, or `old` as THIS migration resolves it and nothing else changed: step 5 resolves an open `company-intake` ask `company approval retired`, step 5d an
    open `plays-reordered` ask `RES_REORDERED` and an open `plays-not-reordered` ask `RES_SUPERSEDED` (with or without its pointer). Only a row this migration touches (`_touched`) is
    judged: any other row is accepted as it now stands (dev #1143, second review item 1)."""
    if new == old or not _touched(old):
        return True
    if not new.get("resolved_on"):
        return False
    if {k: v for k, v in old.items() if k not in ("resolved_on", "resolution")} != {k: v for k, v in new.items() if k not in ("resolved_on", "resolution")}:
        return False
    res = new.get("resolution")
    if old.get("kind") == STEP5_KIND:
        return res == STEP5_RESOLUTION
    if old.get("id") == ASK_REORDERED:
        return res == RES_REORDERED
    return old.get("id") == ASK_NOT_REORDERED and isinstance(res, str) and res.startswith(RES_SUPERSEDED)


def _descends(backup, rows):
    """True when `rows` (the asks now on disk) are `backup` (the asks as they were) plus only what this migration does to them and what the person did since. Every backup row is still
    there, found by its id (a row with none must be there byte for byte, so a backup that is somebody else's file still differs); a row this migration touches is as it was or as step 5
    or 5d resolves it; a row it never touches may have been answered or edited since and is kept as it stands (dev #1143, second review item 1: a run that stopped, then the person
    answered an unrelated ask, must not leave every run after it PENDING). Anything appended since is not a reason to refuse: the store is append-only."""
    by_id = {}
    for r in rows:
        by_id.setdefault(r.get("id"), r)
    for b in backup:
        if b.get("id") is None:
            if b not in rows:
                return False
        elif b["id"] not in by_id or not _own_edit(b, by_id[b["id"]]):
            return False
    return True


def _asks_original(profile, rows, raw):
    """The bytes the asks backup should hold. `raw` (the file now) unless a backup already there is this migration's OWN, taken before step 5 rewrote the asks and left in place by a run that
    stopped before step 5d: then the backup's bytes, so the resume recognises its own backup and a backup that is anything else still differs from `raw` and stays PENDING."""
    dst = os.path.join(profile, "migrations", ASKS_BACKUP)
    try:
        with open(dst, "rb") as fh:
            held = fh.read()
    except OSError:
        return raw
    if held == raw:
        return raw
    before, err = _parse(held, ASKS_BACKUP)
    return held if err is None and _descends(before, rows) else raw


def _plan_view(row):
    """What 5b touches on a plan row: its `play_confirmed`, and its `play_id` when 5b clears it. None for a row 5b never touches."""
    if "play_confirmed" not in row:
        return None
    clears = row["play_confirmed"] is False and row.get("play_id") not in (None, "manual")
    return [row["play_confirmed"], row.get("play_id") if clears else None]


def _play_view(row):
    """What 5c touches on a play row: the whole row, when it is a 0.96.1 row of a shipped pattern 5c rewrites. None for a row 5c never touches."""
    return row if classify(row) == "transform" else None


def _store_original(profile, backup_name, rows, raw, view):
    """The bytes the plans or plays backup should hold (dev #1143, second review item 1, coordinator ruling on the plans and plays backups). `raw` (the file now), unless a backup
    already there is this migration's own from a run that stopped before the store was written, and the person changed only what this step never touches since: then the backup's
    bytes. Every backup row must still be there by id (a row with none byte for byte) with `view` (the rows and fields the step touches) unchanged; anything else still differs."""
    try:
        with open(os.path.join(profile, "migrations", backup_name), "rb") as fh:
            held = fh.read()
    except OSError:
        return raw
    if held == raw:
        return raw
    before, err = _parse(held, backup_name)
    if err is not None:
        return raw
    by_id = {}
    for r in rows:
        by_id.setdefault(r.get("id"), r)
    for b in before:
        if b.get("id") is None:
            if b not in rows:
                return raw
        elif b["id"] not in by_id or (view(b) is not None and view(b) != view(by_id[b["id"]])):
            return raw
    return held


def _plans_step(rows):
    """`(new rows or None, the ids of the rows whose play was cleared)`: 5b's transform over `rows`."""
    out, cleared, changed = [], [], False
    for r in rows:
        n = dict(r)
        if "play_confirmed" in r:
            if r["play_confirmed"] is False and r.get("play_id") not in (None, "manual"):
                n["play_id"] = None
                cleared.append(r.get("id"))
            del n["play_confirmed"]
            changed = True
        out.append(n)
    return (out if changed else None), cleared


def _kept_text(kept):
    names = [PHRASE[p] for _i, p in kept]
    many = len(names) > 1
    which = " and ".join(sorted(set(names)))
    return ('You changed the %s approach%s, so %s your version%s and do%s not get the new follow-up message. Say "use the new <approach> approach" in a chat session to take it; '
            "that replaces your changes." % (which, "es" if many else "", "they keep" if many else "it keeps", "s" if many else "", "" if many else "es"))


def read(profile, today):
    """`(work, None)`, or `(None, the sentence naming the store that could not be read)`. Reads only."""
    plans, plans_raw, e1 = _read(profile, "plans.jsonl")
    plays, plays_raw, e2 = _read(profile, "plays.jsonl")
    asks, asks_raw, e3 = _read(profile, "asks.jsonl")
    for e in (e1, e2, e3):
        if e:
            return None, e
    new_plans, cleared = _plans_step(plans)
    new_plays, updated, kept, unwritten = [], [], [], []
    changed = False
    for r in plays:
        how = classify(r)
        if how == "transform":
            n = transformed(r, today)
            if n is None:
                kept.append((r.get("id"), r["pattern"]))
                new_plays.append(r)
            else:
                updated.append(r.get("id"))
                new_plays.append(n)
                changed = True
        else:
            if how in ("edited", "other-version", "unreadable"):
                kept.append((r.get("id"), r["pattern"]))
            new_plays.append(r)
    have = {a.get("id") for a in asks}
    open_old = [a.get("id") for a in asks if a.get("id") in (ASK_REORDERED, ASK_NOT_REORDERED) and not a.get("resolved_on")]
    new_ask = None
    if kept and ASK_KEPT not in have:
        new_ask = {"id": ASK_KEPT, "kind": "system", "title": KEPT_TITLE % len(kept), "ask": _kept_text(kept), "created": today, "act_by": None, "opp_id": None, "channel_id": None,
                   "resolves_when": None, "resolved_on": None, "resolution": None, "trigger_kind": None, "trigger_ref": None, "note": None}
    return {"today": today, "plans": {"rows": plans, "raw": plans_raw, "original": _store_original(profile, PLANS_BACKUP, plans, plans_raw, _plan_view), "new": new_plans,
                                       "cleared": cleared},
            "plays": {"rows": plays, "raw": plays_raw, "original": _store_original(profile, PLAYS_BACKUP, plays, plays_raw, _play_view),
                      "new": new_plays if changed else None, "updated": updated, "kept": kept},
            "asks": {"rows": asks, "raw": asks_raw, "original": _asks_original(profile, asks, asks_raw), "open_old": open_old, "new_ask": new_ask}}, None


def has_work(work):
    return bool(work["plans"]["new"] or work["plays"]["new"] or work["asks"]["open_old"] or work["asks"]["new_ask"])


def asks_will_change(work):
    return bool(work["asks"]["open_old"] or work["asks"]["new_ask"])


def preserve(profile, work, also_asks=False):
    """Copy each store this step is about to write, byte for byte, to `migrations/` (never over a copy already there that holds other bytes). None, or the PENDING sentence."""
    for name, key, backup, write in (("plans.jsonl", "plans", PLANS_BACKUP, bool(work["plans"]["new"])), ("plays.jsonl", "plays", PLAYS_BACKUP, bool(work["plays"]["new"])),
                                     ("asks.jsonl", "asks", ASKS_BACKUP, asks_will_change(work) or also_asks)):
        if not write:
            continue
        dst = os.path.join(profile, "migrations", backup)
        if os.path.exists(dst):
            with open(dst, "rb") as fh:
                if fh.read() != work[key].get("original", work[key]["raw"]):
                    return ("backup differs: %s holds other bytes than data/%s, and a copy already there is never overwritten (it was taken before any write); compare the two "
                            "and move one aside" % (dst, name))
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(work[key]["raw"])
        os.replace(tmp, dst)
    return None


def _asks_after(rows, work):
    """The asks as 5d leaves them: each open old ask resolved (its text untouched), the kept-ask appended once."""
    kept = len(work["plays"]["kept"])
    out = []
    for a in rows:
        if a.get("id") in (ASK_REORDERED, ASK_NOT_REORDERED) and not a.get("resolved_on"):
            res = RES_REORDERED if a["id"] == ASK_REORDERED else (RES_SUPERSEDED + '; see "%s"' % (KEPT_TITLE % kept) if kept else RES_SUPERSEDED)
            a = dict(a, resolved_on=work["today"], resolution=res)
        out.append(a)
    if work["asks"]["new_ask"] and not any(a.get("id") == ASK_KEPT for a in out):
        out.append(work["asks"]["new_ask"])
    return out


def shadow(profile, work):
    """None when the writes introduce no validation problem, else the sentence (nothing is written by this)."""
    overrides = {}
    if work["plans"]["new"]:
        overrides["plans.jsonl"] = work["plans"]["new"]
    if work["plays"]["new"]:
        overrides["plays.jsonl"] = work["plays"]["new"]
    if asks_will_change(work):
        overrides["asks.jsonl"] = _asks_after(work["asks"]["rows"], work)
    if not overrides:
        return None
    _rc, problems, new = _shadow_validate(profile, overrides)
    if new is None or new:
        return "the plans, plays or asks write was REFUSED (a new validation problem: %s)" % ("; ".join((new or problems or [])[:6]) or "the validator crashed")
    return None


def write(profile, work):
    """5b, 5c, 5d: each store in ONE write. Raises OSError (or whatever the seam raises); the caller says PENDING."""
    data = os.path.join(profile, "data")
    if work["plans"]["new"]:
        support_jsonl._rewrite_jsonl(os.path.join(data, "plans.jsonl"), work["plans"]["new"])
    if work["plays"]["new"]:
        support_jsonl._rewrite_jsonl(os.path.join(data, "plays.jsonl"), work["plays"]["new"])
    if asks_will_change(work):
        rows, _raw, err = _read(profile, "asks.jsonl")        # fresh: step 5 may have written asks a moment ago
        if err:
            raise OSError(err)
        _atomic.write_jsonl(os.path.join(data, "asks.jsonl"), _asks_after(rows, work))


def _same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def re_read(profile, work):
    """What the disk says now, against what was meant: a list of shortfalls (`[]` is done)."""
    left = []
    plans, _r, err = _read(profile, "plans.jsonl")
    if err:
        return [err]
    if work["plans"]["new"]:
        old = {r.get("id"): r for r in work["plans"]["rows"]}
        for r in plans:
            if "play_confirmed" in r:
                left.append("plan %s still carries play_confirmed" % r.get("id"))
            if r.get("id") in work["plans"]["cleared"]:
                if r.get("play_id") is not None:
                    left.append("plan %s was not cleared" % r.get("id"))
            elif r.get("id") in old and r.get("play_id") != old[r["id"]].get("play_id"):
                left.append("plan %s changed its play" % r.get("id"))
        with open(os.path.join(profile, "migrations", PLANS_BACKUP), "rb") as fh:
            if fh.read() != work["plans"]["original"]:
                left.append("the plans backup is not the original")
    plays, _r, err = _read(profile, "plays.jsonl")
    if err:
        return left + [err]
    by_id = {r.get("id"): r for r in plays}
    for pid in work["plays"]["updated"]:
        if _sha(by_id.get(pid) or {}) != NEW_SHA_097.get((by_id.get(pid) or {}).get("pattern")):
            left.append("play %s does not hash to the 0.97.0 pattern" % pid)
    old_by_id = {r.get("id"): r for r in work["plays"]["rows"]}
    for pid, _pattern in work["plays"]["kept"]:
        if not _same(by_id.get(pid), old_by_id.get(pid)):
            left.append("play %s was meant to be kept as it was" % pid)
    if work["plays"]["new"]:
        with open(os.path.join(profile, "migrations", PLAYS_BACKUP), "rb") as fh:
            if fh.read() != work["plays"]["original"]:
                left.append("the plays backup is not the original")
    asks, _r, err = _read(profile, "asks.jsonl")
    if err:
        return left + [err]
    left += ["the ask %s is still open" % a.get("id") for a in asks if a.get("id") in (ASK_REORDERED, ASK_NOT_REORDERED) and not a.get("resolved_on")]
    if work["asks"]["new_ask"] and not any(a.get("id") == ASK_KEPT for a in asks):
        left.append("the ask %s is not stored" % ASK_KEPT)
    if asks_will_change(work):
        with open(os.path.join(profile, "migrations", ASKS_BACKUP), "rb") as fh:
            if fh.read() != work["asks"]["original"]:
                left.append("the asks backup is not the original")
    return left


def would(work):
    """The phrases of the dry run."""
    return [p for p in (
        "stop asking you to confirm a plan (%d unchosen default(s) are chosen for you, role by role)" % len(work["plans"]["cleared"]) if work["plans"]["new"] else "",
        "update %d of your approaches with the one-follow-up steps" % len(work["plays"]["updated"]) if work["plays"]["new"] else "",
        "raise 1 ask naming %d approach(es) that keep your changes" % len(work["plays"]["kept"]) if work["asks"]["new_ask"] else "",
        "resolve %d old plays ask(s)" % len(work["asks"]["open_old"]) if work["asks"]["open_old"] else "") if p]


def said(profile, work):
    """The lines the step prints, in plain words and without a command."""
    out = []
    if work["plans"]["new"]:
        out.append("  nothing is confirmed any more: %d plan(s) nobody chose were cleared and are chosen for you, role by role; the original is kept at %s" % (
            len(work["plans"]["cleared"]), os.path.join(profile, "migrations", PLANS_BACKUP)))
    if work["plays"]["updated"]:
        out.append("  Plans now send one short follow-up after a silence: %d of your approaches updated." % len(work["plays"]["updated"]))
    if work["asks"]["new_ask"]:
        out.append("  ask %s: %s" % (ASK_KEPT, work["asks"]["new_ask"]["title"]))
    if work["asks"]["open_old"]:
        out.append("  %d earlier plays ask(s) resolved: plans are chosen for you now" % len(work["asks"]["open_old"]))
    return out
