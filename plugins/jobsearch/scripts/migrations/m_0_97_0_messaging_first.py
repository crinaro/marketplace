"""Migration 0.97.0: `m_0_97_0_messaging_first()`, whose own docstring says what it does and why.

One module per registered migration (design-component-segmentation.md §5): listed in `registry.py`, frozen once released (§5.5).

SELF-CONTAINED, ON PURPOSE. It imports no other migration and no entry point. What it needs of the 0.96 posture reads is a frozen copy in `support_posture_096.py`, and
the seed it writes is a frozen copy of the one `scheduling/_cadence_cfg.py` holds (design 4.1): a later change to either must never change what a released migration does.
A line that names a key 0.97.0 removed ends with the marker `scripts/check_retired_terms.py` reads (retired-terms: ok)."""

import copy
import datetime
import json
import os
import shutil
import _atomic
from journaling.pins import MESSAGING_MIGRATION, MESSAGING_PIN, earliest_pin_at_scan
from journaling.row_kinds import record_profile_schema
from journaling.tables import JournalError
from migrations import support_config
from migrations import support_plans_097 as _P97
from migrations import support_posture_096 as P
from migrations import support_stage_096 as _S
from migrations.support_validate import _shadow_validate

VERSION = "0.97.0"

# KEYED "0.97.0" (docs/design-jobsearch-0.97.0.md 5): 0.96.1 is the newest PUBLISHED jobsearch release at the branch base (`jobsearch--v0.96.1` is tagged), so a profile
# stamped "0.96.1" (or lower) fires a migration keyed "0.97.0" through pending_for()'s strict `<`. The version appears literally in the migration's name, its registry
# key, the pin (`journaling.pins.MESSAGING_PIN`), the backup's name, its test files' names and the group file. It runs LAST. Its FIRST WRITE (after the backup) is the
# profile pin. `pending_for` also re-selects it for a lost 0.97.0 pin (`pin_lost`), which is also how a profile scaffolded before the pin was written is pinned.
BACKUP_DIR = "migrations"                       # <profile>/migrations/: the backup directory (the design's "migrations backup directory"; nothing else lives there yet)
BACKUP_NAME = "config.0.96.json"
ASK_MESSAGES, ASK_SCHEDULE = _P97.STEP5_ASKS                  # held once in `support_plans_097`, which recognises this step's work in the asks by them
RESOLUTION = _P97.STEP5_RESOLUTION
LINKEDIN_PASS_WHAT = "LinkedIn pass: reply check + inbox + job search"      # the item `--add-linkedin-pass` queued (a frozen copy)
KIND_DRAFT = "draft-message"                                                   # the item `--add-draft` queued
KNOWN_KINDS = frozenset({"action", "research-role", "read-jd", "posting-check", "capture-role"})      # every other queue kind this release still writes
RETIRED_REASON = "retired in 0.97.0: drafts come from events; LinkedIn messages are read at every message hour"
LINKEDIN_OFF_LINE = ("Scheduled runs will not read your LinkedIn messages, as your 0.96 setting kept LinkedIn off scheduled runs. Email is still read. "
                     "cadence.py messages --linkedin on turns it on.")
POSTURE_GONE_LINE = ("The old posture command is gone. Board schedules are now set with cadence.py schedule and message times with cadence.py messages. "
                     "This replaces any earlier upgrade line above that told you to use the old posture command.")
# The frozen seed (design 4.1): what a part the person did not set reads as, and what a part equal to it is taken to be (a seed, replaced by the mapped value).
SEED_MESSAGES = {"days": "every-weekday", "hours": [8, 15], "linkedin": "on"}
SEED_BOARDS = {"linkedin-jobsearch": {"every": "tue-fri"}, "company-pages": {"every": "weekly", "on": "mon", "split": False}}
SEED_RECRUITERS = {"batch_week": 2, "gap_weeks": 3}
LINKEDIN_KEY, COMPANY_KEY = "linkedin-jobsearch", "company-pages"
EVERY = ("every-weekday", "weekly", "tue-fri", "off")


def pin_lost(profile):
    """True when the profile's journal, scanned tolerantly, carries no pin at or above 0.97.0. `registry.pending_for` asks this as it asks the ones before it."""
    return earliest_pin_at_scan(profile, MESSAGING_PIN) is None


def backup_path(profile):
    return os.path.join(profile, BACKUP_DIR, BACKUP_NAME)


def held_roles_line(profile):
    """Step 4's printed line, or a line saying it was not counted. Nothing is written: the roles' new stages are DERIVED at read time (design 3.5), so a role already
    decided is byte-identical before and after. The count is read through the FROZEN copy in `support_stage_096.py` (a released migration never depends on the lifecycle):
    the open roles no read has reached, at a company the 0.96 rule held roles for. `N held roles: a at a company you passed (now passed, company), b at a watched company or
    a target a pursue made (each judged on its card by your own criteria at its next read: released to review, or passed with the clause that failed)`. The three rules that
    judge a card are live and are not frozen, so the line does not split `b`. A profile that cannot be read says so, never `0`."""
    try:
        c = _S.held_counts(*_S.read_stores(profile))
        judged = c[_S.WATCHING] + c[_S.PURSUED]
        return ("%d held roles: %d at a company you passed (now passed, company), %d at a watched company or a target a pursue made (each is judged on its card by your own "
                "criteria at its next read: released to review (%s), or passed with the clause that failed)" % (c[_S.PASSED] + judged, c[_S.PASSED], judged, RESOLUTION))
    except Exception as e:                                       # noqa: BLE001 - said, never a silent zero
        return "held roles NOT COUNTED (%s: %s); their stages are derived at read time and nothing was written" % (type(e).__name__, str(e)[:100])


# ---- the mapping: the old posture to the two cadences (reads only) ---------------------------------------------------------------------------------------------
def _boards_of(channels):
    """The ids of every live job board or aggregator channel: the keys a per-board schedule can name."""
    return sorted(c["id"] for c in channels if c.get("id") and c.get("type") in ("job-board", "aggregator") and c.get("relationship_status") != "retired")


def _split_of(posture, notes):
    v = posture.get("company_split") if isinstance(posture, dict) else None
    if v is None or isinstance(v, bool):
        return bool(v)
    notes.append("company_split was %r, not true or false; it is now false" % (v,))
    return False


def _entry_line(key, was, entry):
    """`(key, the sentence)`: a line of the schedule ask keeps the board it describes, so the ask can leave out a line whose board no longer holds that entry (second review item 5)."""
    now = entry["every"] + (" on %s" % entry["on"] if "on" in entry else "")
    return key, "%s: was %s; now %s; change it with cadence.py schedule" % (key, was, now)


def _map_boards(cfg, posture, board_ids):
    """`({key: entry}, [the `(key, sentence)` lines naming a list that did not map exactly])`. A list that cannot be read at all takes the shipped schedule and is named too."""
    notes, lines = [], []
    entries = {}
    search = cfg.get("search") if isinstance(cfg.get("search"), dict) else {}
    on = P.BOARD_TOKEN in P.unattended(posture)
    entries[LINKEDIN_KEY], exact = P.linkedin_search_entry(not P.linkedin_unattended(posture), search.get("linkedin_search_every_days"))       # retired-terms: ok: this migration reads and removes the key
    if not exact:
        lines.append(_entry_line(LINKEDIN_KEY, "%r" % (search.get("linkedin_search_every_days"),), entries[LINKEDIN_KEY]))        # retired-terms: ok: this migration reads and removes the key
    for key, days_key, shipped in [(COMPANY_KEY, "company_days", {"every": "weekly", "on": "mon"})] + [(b, "board_days", {"every": "tue-fri"}) for b in board_ids]:
        raw = posture.get(days_key) if isinstance(posture, dict) else None
        days, why = P.weekday_list(raw)
        if not on:
            entry, exact = {"every": "off"}, True
        elif days is None:
            entry, exact = dict(shipped), False
        else:
            entry, exact = P.map_days(days)
        if key == COMPANY_KEY:
            entry["split"] = _split_of(posture, notes)
        entries[key] = entry
        if not exact:
            lines.append(_entry_line(key, ",".join(days) if days is not None else why, entry))
    return entries, lines + [(COMPANY_KEY, n) for n in notes]


def _named_but_undefined(cfg, board_ids, name, posture, why):
    """What a shipped posture the config names but does not define becomes (dev #1143, second review item 4): 0.96 ran that name's SHIPPED settings, so the frozen table row
    `support_posture_096.SHIPPED_POSTURES[name]` is mapped as a defined posture is (its hours, LinkedIn, each board's days, its agent budget); `why` is what the messages ask says first.
    A LinkedIn search interval the config still holds is named too, old and new, even where it mapped exactly."""
    d = _carry(cfg, board_ids, name, posture)
    d["cron_why"] = why
    every = (cfg.get("search") if isinstance(cfg.get("search"), dict) else {}).get("linkedin_search_every_days")       # retired-terms: ok: this migration reads and removes the key
    if every is not None and not any(k == LINKEDIN_KEY for k, _text in d["lines"]):
        d["lines"].insert(0, _entry_line(LINKEDIN_KEY, "every %s days" % every if isinstance(every, int) and not isinstance(every, bool) else "%r" % (every,), d["boards"][LINKEDIN_KEY]))
    return d


def _unknown_posture(cfg, board_ids, name, why):
    """What a posture the config names, does not define and the engine never shipped becomes (dev #1143, review item 5): the default's shipped hours on every day (every shipped cron was
    daily), not the seed's; a LinkedIn search interval the config still holds is mapped, not dropped; each live board channel gets the shipped `tue-fri` entry; and every one of those is
    named, old and new, in the schedule ask. A name the engine shipped is `_named_but_undefined` instead (second review item 4)."""
    boards, lines = copy.deepcopy(SEED_BOARDS), []
    search = cfg.get("search") if isinstance(cfg.get("search"), dict) else {}
    every = search.get("linkedin_search_every_days")       # retired-terms: ok: this migration reads and removes the key
    if every is not None:
        boards[LINKEDIN_KEY], _exact = P.linkedin_search_entry(False, every)
        lines.append(_entry_line(LINKEDIN_KEY, "every %s days" % every if isinstance(every, int) and not isinstance(every, bool) else "%r" % (every,), boards[LINKEDIN_KEY]))
    for b in board_ids:
        boards[b] = {"every": "tue-fri"}
        lines.append(_entry_line(b, "not set", boards[b]))
    return {"messages": {"days": "every-day", "hours": P.shipped_hours(name), "linkedin": "on"}, "boards": boards, "batches": 1, "lines": lines, "cron_why": why}


def _derive(cfg, board_ids):
    """What the 0.96 settings of `cfg` become: `{messages, boards, batches, lines, cron_why}`. Reads only."""
    name, posture, why = P.active(cfg)
    if posture is None:
        shipped = P.shipped_posture(name)
        return _unknown_posture(cfg, board_ids, name, why) if shipped is None else _named_but_undefined(cfg, board_ids, name, shipped, why)
    return _carry(cfg, board_ids, name, posture)


def _carry(cfg, board_ids, name, posture):
    """The two cadences `posture` (a defined one, or a row of the shipped table) becomes: `{messages, boards, batches, lines, cron_why}`. Reads only."""
    hours, days, cron_why = P.read_cron(posture.get("cron"), name)
    off = P.linkedin_runs_zero(posture) or not P.linkedin_unattended(posture)
    boards, lines = _map_boards(cfg, posture, board_ids)
    ma = P.max_agents(posture)
    batches = max(1, min(5, ma)) if ma is not None and any(e["every"] != "off" for e in boards.values()) else 1
    return {"messages": {"days": days, "hours": hours, "linkedin": "off" if off else "on"}, "boards": boards, "batches": batches, "lines": lines, "cron_why": cron_why}


def _transform(cfg, board_ids):
    """`(new_cfg, derived or None)`: `cfg` carried to the two cadences, the removed keys deleted. A part the person already set (present and not the seed) is kept; a part
    equal to the seed, or absent, takes the mapped value. `derived` is None when there was nothing to carry (no removed key held)."""
    new = copy.deepcopy(cfg)
    held = [path for path, _to in P.REMOVED if P.dig(cfg, path) is not None]
    derived = _derive(cfg, board_ids) if held else None
    cad = new.setdefault("cadence", {})
    mine = derived or {"messages": SEED_MESSAGES, "boards": SEED_BOARDS, "batches": 1}
    if cad.get("messages") in (None, SEED_MESSAGES):
        cad["messages"] = copy.deepcopy(mine["messages"])
    boards = cad.setdefault("boards", {})
    for key, entry in mine["boards"].items():
        if key not in boards or boards[key] == SEED_BOARDS.get(key):
            boards[key] = copy.deepcopy(entry)
    if cad.get("board_batches_per_run") in (None, 1):
        cad["board_batches_per_run"] = mine["batches"]
    rec = new.setdefault("recruiters", {})
    for k, v in SEED_RECRUITERS.items():
        rec.setdefault(k, v)
    for (outer, inner), _to in P.REMOVED:
        if isinstance(new.get(outer), dict):
            new[outer].pop(inner, None)
    if isinstance(new.get("search"), dict):
        new["search"].pop(P.NOTE_PATH[1], None)
    return new, derived


def _problems(cfg):
    """The frozen validity of what this migration writes (design 4.1), as sentences; `[]` when `cadence`, `recruiters` and the removed keys are as they should be."""
    out = ["%s is still in config.json" % ".".join(path) for path, _to in P.REMOVED if P.dig(cfg, path) is not None]       # retired-terms: ok: this migration reads and removes the key
    cad, rec = cfg.get("cadence"), cfg.get("recruiters")
    if not isinstance(cad, dict) or not isinstance(cad.get("messages"), dict) or not isinstance(cad.get("boards"), dict) or not isinstance(rec, dict):
        return out + ["cadence or recruiters is missing or not an object"]
    m = cad["messages"]
    hours = m.get("hours")
    if m.get("days") not in ("every-weekday", "every-day") or m.get("linkedin") not in ("on", "off"):
        out.append("cadence.messages is %r" % (m,))
    if not isinstance(hours, list) or not 1 <= len(hours) <= 8 or hours != sorted(set(hours)) or not all(isinstance(h, int) and 0 <= h <= 23 for h in hours):
        out.append("cadence.messages.hours is %r" % (hours,))
    for key, e in cad["boards"].items():
        if not isinstance(e, dict) or e.get("every") not in EVERY or (e.get("every") == "weekly") != ("on" in e):
            out.append("cadence.boards.%s is %r" % (key, e))
    n = cad.get("board_batches_per_run")
    if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 5):
        out.append("cadence.board_batches_per_run is %r" % (n,))
    for k, lo, hi in (("batch_week", 1, 4), ("gap_weeks", 1, 8)):
        if not (isinstance(rec.get(k), int) and not isinstance(rec.get(k), bool) and lo <= rec[k] <= hi):
            out.append("recruiters.%s is %r" % (k, rec.get(k)))
    return out


# ---- the stores around the config (reads only) -----------------------------------------------------------------------------------------------------------------
def _read_rows(profile, name):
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


def _queue(rows):
    """`(to_close, unknown)`: the ids of pending queue items the deleted `--add-draft` and `--add-linkedin-pass` wrote, and the ids of pending items of a kind this release does
    not know (left as found and named). Pending is the replayed state: the first row of an id, unless a `_done` row follows."""
    state = {}
    for r in rows:
        rid, kind = r.get("id"), r.get("kind")
        if not rid:
            continue
        if kind == "_done":
            if rid in state:
                state[rid] = dict(state[rid], status="done")
        elif kind not in ("_claim", "_release", "_withheld", "_unquarantine", "_sibling"):
            state[rid] = r
    pending = [r for r in state.values() if r.get("status") == "pending"]
    close = [r["id"] for r in pending if r.get("kind") == KIND_DRAFT or r.get("what") == LINKEDIN_PASS_WHAT]
    unknown = [r["id"] for r in pending if r["id"] not in close and (r.get("kind") or "action") not in KNOWN_KINDS]
    return close, unknown


def _ask(ask_id, title, text, today):
    return {"id": ask_id, "kind": "system", "title": title, "ask": text, "created": today, "act_by": None, "opp_id": None, "channel_id": None, "resolves_when": None,
            "resolved_on": None, "resolution": None, "trigger_kind": None, "trigger_ref": None, "note": None}


def _derive_from_backup(profile, board_ids):
    """`(derived or None, None)` or `(None, the sentence)`. dev #1143 (review item 1, coordinator ruling 2026-12-07): a run that stopped after step 3 rewrote the config and
    before the store writes leaves no removed key to derive from, so the schedule questions are worked out again from this migration's own backup, the 0.96 config. They are
    written only when absent (`_read_plan` checks by id), so a run that stops anywhere and runs again ends in a clean run's stores. No backup, or one holding no removed key, is
    nothing to derive. Reads only."""
    path = backup_path(profile)
    if not os.path.exists(path):
        return None, None
    try:
        with open(path, encoding="utf-8") as fh:
            old = json.load(fh)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return None, "%s cannot be read (%s), and the questions the rewritten config.json no longer shows are worked out from it" % (path, e)
    if not isinstance(old, dict) or not [p for p, _to in P.REMOVED if P.dig(old, p) is not None]:
        return None, None
    return _derive(old, board_ids), None


def _read_plan(profile):
    """`(plan, None)` or `(None, the sentence naming what could not be read)`. Reads only."""
    today = datetime.date.today().isoformat()
    cfg_path, cfg, err = support_config._load_config(profile)
    if err is not None or (cfg is not None and not isinstance(cfg, dict)):
        return None, "config.json cannot be read (%s)" % (err if err is not None else "it is not an object")
    for key in ("search", "network", "cadence", "recruiters"):
        if cfg is not None and key in cfg and not isinstance(cfg[key], dict):
            return None, "config.json's %s is %r, not an object, and a value of another shape is never rewritten" % (key, cfg[key])
    if cfg is not None and isinstance(cfg.get("cadence"), dict):
        for key in ("messages", "boards"):
            if key in cfg["cadence"] and not isinstance(cfg["cadence"][key], dict):
                return None, "config.json's cadence.%s is %r, not an object, and a value of another shape is never rewritten" % (key, cfg["cadence"][key])
    channels, cerr = _read_rows(profile, "channels.jsonl")
    asks, aerr = _read_rows(profile, "asks.jsonl")
    queue, qerr = _read_rows(profile, "pending_actions.jsonl")
    for e in (cerr, aerr, qerr):
        if e:
            return None, e
    new_cfg, derived = _transform(cfg, _boards_of(channels)) if cfg is not None else (None, None)
    if cfg is not None and derived is None:
        derived, berr = _derive_from_backup(profile, _boards_of(channels))
        if berr:
            return None, berr
    close, unknown = _queue(queue)
    work, werr = _P97.read(profile, today)
    if werr:
        return None, werr
    plan = {"today": today, "w": work, "cfg_path": cfg_path, "cfg": cfg, "new_cfg": new_cfg if new_cfg != cfg else None, "derived": derived, "asks": asks, "close": close,
            "unknown": unknown, "need_pin": pin_lost(profile), "new_asks": [], "resolved": []}
    have = {a.get("id") for a in asks}
    written = ((new_cfg or {}).get("cadence") or {}).get("messages")
    if derived and derived["cron_why"] and ASK_MESSAGES not in have and written == derived["messages"]:       # a messages setting the person already made is kept: nothing was carried over to say
        text = "%s. Messages are now checked %s at %s. Change it with cadence.py messages." % (
            derived["cron_why"][0].upper() + derived["cron_why"][1:], written["days"], ", ".join("%d:00" % h for h in written["hours"]))
        plan["new_asks"].append(_ask(ASK_MESSAGES, "Your message times were carried over", text, today))
    # the same guard for the schedule ask (dev #1143, second review item 5): a line describes one entry of `cadence.boards`, so it is written only while the config is to hold that entry
    # (a board the person turned off, or set to a schedule of their own, since a stopped run is not described as the nearest mapped one)
    held = ((new_cfg or {}).get("cadence") or {}).get("boards") or {}
    lines = [text for key, text in derived["lines"] if held.get(key) == derived["boards"].get(key)] if derived else []
    if lines and ASK_SCHEDULE not in have:
        plan["new_asks"].append(_ask(ASK_SCHEDULE, "%d board schedule(s) were mapped to the nearest one" % len(lines), "; ".join(lines) + ".", today))
    plan["resolved"] = [a.get("id") for a in asks if a.get("kind") == _P97.STEP5_KIND and not a.get("resolved_on")]
    return plan, None


def _has_work(plan):
    return bool(plan["new_cfg"] or plan["need_pin"] or plan["close"] or plan["new_asks"] or plan["resolved"] or _P97.has_work(plan["w"]))


def _pending(why, pinned):
    return ("  ⏳ 0.97.0 PENDING -- %s. %s This runs again next session."
            % (why, "The profile pin IS recorded; what was written is kept." if pinned else "Nothing was written."))


# ---- the writes ----------------------------------------------------------------------------------------------------------------------------------------------------
def _preserve(profile, plan):
    """Step 1: `config.json` byte for byte to `migrations/config.0.96.json`, never over a copy already there. None, or the PENDING sentence (`backup differs`)."""
    dst = backup_path(profile)
    with open(plan["cfg_path"], "rb") as fh:
        plan["bytes"] = fh.read()
    if os.path.exists(dst):
        with open(dst, "rb") as fh:
            if fh.read() != plan["bytes"]:
                return "backup differs: %s holds other bytes than %s, and a copy already there is never overwritten (it was taken before any write); compare the two and move one aside" % (
                    dst, plan["cfg_path"])
        return None
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    shutil.copyfile(plan["cfg_path"], tmp)
    os.replace(tmp, dst)
    return None


def _write_pin(profile):
    """Step 2: the pin, and a re-read of the journal (the TOLERANT scan: a journal pinned above the engine refuses `journal.read`). None, or the PENDING line. The body of
    the 0.96.0 migration's with this release's constants (a released migration is frozen and no migration imports another)."""
    runs_path = os.path.join(profile, "data", "runs.jsonl")
    try:
        try:
            size = os.path.getsize(runs_path)
        except OSError:
            size = 0
        if size:
            with open(runs_path, "rb") as fh:
                fh.seek(size - 1)
                last = fh.read(1)
            if last != b"\n":
                with open(runs_path, "ab") as fh:
                    fh.write(b"\n")          # `journal.append` writes a whole line: never glue one onto an unterminated one
        record_profile_schema(profile, MESSAGING_PIN, MESSAGING_MIGRATION)
    except (JournalError, OSError) as e:
        return _pending("the profile pin could not be recorded: %s" % e, False)
    if pin_lost(profile):
        return _pending("the profile pin could not be recorded: the pin is not in the journal after the append", False)
    return None


def _write_stores(profile, plan):
    """Steps 5 and 5a: the asks (new and resolved) in ONE write, the queue closures appended. Raises OSError."""
    if plan["new_asks"] or plan["resolved"]:
        rows = []
        for a in plan["asks"]:
            if a.get("id") in plan["resolved"]:
                a = dict(a, resolved_on=plan["today"], resolution=RESOLUTION)
            rows.append(a)
        _atomic.write_jsonl(os.path.join(profile, "data", "asks.jsonl"), rows + plan["new_asks"])
    if plan["close"]:
        path = os.path.join(profile, "data", "pending_actions.jsonl")
        now = datetime.datetime.now().isoformat(timespec="seconds")
        with open(path, "rb") as fh:
            body = fh.read()
        with open(path, "a", encoding="utf-8") as fh:
            if body and not body.endswith(b"\n"):
                fh.write("\n")
            for rid in plan["close"]:
                fh.write(json.dumps({"id": rid, "kind": "_done", "done_at": now, "closed_as": RETIRED_REASON}, ensure_ascii=False) + "\n")


def _re_read(profile, plan):
    """Step 6: what the disk says now, against what was meant. A list of the shortfalls (`[]` is done)."""
    left = []
    if plan["new_cfg"]:
        _p, cfg, err = support_config._load_config(profile)
        if cfg != plan["new_cfg"]:
            left.append("config.json does not hold the new settings (%s)" % (err or "they differ from what was written"))
        else:
            left += _problems(cfg)
        with open(backup_path(profile), "rb") as fh:
            if fh.read() != plan["bytes"]:
                left.append("the backup is not the original config.json")
        # dev #1143 (review item 4): the verdict on the config is `_problems` above, this migration's own frozen copy of what 0.97.0 validates. The LIVE validator is not asked: a later release that
        # tightens a cadence rule would otherwise strand a profile upgrading across versions at this step, for a config this migration wrote exactly as 0.97.0 specifies.
    if plan["need_pin"] and pin_lost(profile):
        left.append("the 0.97.0 pin is not in the journal")
    asks, _e = _read_rows(profile, "asks.jsonl")
    ids = {a.get("id"): a for a in asks or []}
    left += ["the ask %s is not stored" % a["id"] for a in plan["new_asks"] if a["id"] not in ids]
    left += ["the ask %s is not resolved" % i for i in plan["resolved"] if not (ids.get(i) or {}).get("resolved_on")]
    close, _unknown = _queue(_read_rows(profile, "pending_actions.jsonl")[0] or [])
    left += ["the queued item %s is still pending" % i for i in plan["close"] if i in close]
    return left + _P97.re_read(profile, plan["w"])


def _said(profile, plan):
    d = plan["derived"]
    lines = ["  ✅ messaging first (0.97.0)"]
    if plan["new_cfg"]:
        cad = plan["new_cfg"]["cadence"]
        m = cad["messages"]
        boards = ", ".join("%s %s" % (k, e["every"] + (" " + e["on"] if "on" in e else "")) for k, e in sorted(cad["boards"].items()))
        lines.append("  config.json: messages %s at %s, LinkedIn messages %s; boards %s; the original is kept at %s" % (
            m["days"], ", ".join(str(h) for h in m["hours"]), m["linkedin"], boards, backup_path(profile)))
        if d:
            lines.append("  " + POSTURE_GONE_LINE)
    for a in plan["new_asks"]:
        lines.append("  ask %s: %s" % (a["id"], a["ask"]))
    if plan["close"]:
        lines.append("  %d queued item(s) the retired posture work wrote were closed" % len(plan["close"]))
    if plan["unknown"]:
        lines.append("  left as found (a kind this release does not know): %s" % ", ".join(plan["unknown"]))
    if plan["resolved"]:
        lines.append("  %d company-intake ask(s) resolved: %s" % (len(plan["resolved"]), RESOLUTION))
    lines += _P97.said(profile, plan["w"])
    held = held_roles_line(profile)
    if held:
        lines.append("  " + held)
    if d and d["messages"]["linkedin"] == "off":
        lines.append("  " + LINKEDIN_OFF_LINE)
    return "\n".join(lines)


def m_0_97_0_messaging_first(profile, apply_it, _inject_fault=None):
    """0.97.0 -- messages from people first: the posture setting becomes two cadences (docs/design-jobsearch-0.97.0.md 5; dev 1143).

    WHAT IT DOES, IN THIS ORDER (preserve, then transform; success is the re-read of the disk)
      1. PRESERVE: `config.json` byte for byte to `<profile>/migrations/config.0.96.json`, only when step 3 will write. A copy already there that holds other bytes is PENDING
         (`backup differs`, naming both paths), never overwritten.
      2. THE PIN: one `profile-schema` event, `min_engine: 0.97.0`. An engine older than that stops at its first journal read from then on.
      3. THE CONFIG, in ONE `support_config._rewrite_config` call (the single atomic write; the test patches it to raise): the ACTIVE posture's cron becomes `cadence.messages`
         (hours; `every-weekday` for `1-5`, else `every-day`; `linkedin` off when the posture kept LinkedIn off scheduled runs), its board and company days become a schedule per
         board (`[]` off, one weekday weekly, Mon to Fri every weekday, anything else `tue-fri`), the LinkedIn search interval becomes `linkedin-jobsearch`, the agent budget
         becomes `board_batches_per_run`, and `recruiters` is seeded. A part the person already set is kept. THEN the removed keys go, in the same write. A cron or a list the
         new words cannot say exactly is mapped and named, old and new, in one `kind: system` ask each (`system-cadence-messages`, `system-cadence-schedule`).
      4. ROLES: nothing is written. A held role's new stage is derived at read time, and `held_roles_line` prints how many there are, read through the frozen `support_stage_096.py`.
      5. COMPANY INTAKE: every open ask of kind `company-intake` is resolved `company approval retired`. 5a: every pending queue item `--add-draft` or `--add-linkedin-pass`
         wrote is closed append-only; an item of a kind this release does not know is left as found and named.
      5b. PLANS (`support_plans_097`): `plans.jsonl` is preserved as `plans.0.96.jsonl`, then ONE `support_jsonl._rewrite_jsonl`: an unconfirmed plan that names a real play
         goes null (the seeded default nobody chose), a confirmed or `manual` plan keeps its play, the confirm key is dropped from every row.
      5c. PLAYS: `plays.jsonl` is preserved as `plays.0.96.jsonl`, then ONE `_rewrite_jsonl`: an unedited 0.96.1 row of a shipped pattern gets the 0.97.0 steps and the new
         parameters with its own tuning kept; an edited, other-version or unreadable row is kept byte-identical and named in ONE plain `kind: system` ask.
      5d. ASKS: `asks.jsonl` is preserved as `asks.0.96.jsonl`; every open `plays-reordered` and `plays-not-reordered` ask `m_0_96_0` wrote is resolved, its text untouched.
      6. VERIFY: config, backup, pin, asks and queue are re-read from disk; the config is judged by this migration's own frozen checks (`_problems`), never by the live validator's word.
         Only then done.

    IDEMPOTENT: nothing left to carry, the pin present and nothing queued is `(True, "")` and writes nothing. A prerequisite that does not read is PENDING, naming its cause, with
    NOTHING written. UNDO: restore `migrations/config.0.96.json` over `config.json`; the pin stays, as every pin does.

    `_inject_fault` is a TEST SEAM: "after-pin" raises once the pin is recorded (a crash the next run must complete from). Returns `(done, message)`."""
    plan, why = _read_plan(profile)
    if why:
        return False, _pending(why, False)
    if not _has_work(plan):
        return True, ""
    if not apply_it:
        return True, "  would (0.97.0) %s" % ("; ".join(filter(None, [
            "carry the posture to the two cadences (the original is kept at %s)" % backup_path(profile) if plan["new_cfg"] else "",
            "record the 0.97.0 pin" if plan["need_pin"] else "",
            "raise %d ask(s)" % len(plan["new_asks"]) if plan["new_asks"] else "",
            "close %d queued item(s)" % len(plan["close"]) if plan["close"] else "",
            "resolve %d company-intake ask(s)" % len(plan["resolved"]) if plan["resolved"] else ""] + _P97.would(plan["w"]))))
    if plan["new_asks"] or plan["resolved"]:
        rows = [dict(a, resolved_on=plan["today"], resolution=RESOLUTION) if a.get("id") in plan["resolved"] else a for a in plan["asks"]] + plan["new_asks"]
        rc, problems, new = _shadow_validate(profile, {"asks.jsonl": rows})
        if new is None or new:
            return False, _pending("the asks.jsonl write was REFUSED (a new validation problem: %s)" % ("; ".join((new or problems or [])[:6]) or "the validator crashed"), False)
    refused = _P97.shadow(profile, plan["w"])
    if refused:
        return False, _pending(refused, False)
    if plan["new_cfg"]:
        failure = _preserve(profile, plan)
        if failure:
            return False, _pending(failure, False)
    failure = _P97.preserve(profile, plan["w"], also_asks=bool(plan["new_asks"] or plan["resolved"]))
    if failure:
        return False, _pending(failure, False)
    if plan["need_pin"]:
        failure = _write_pin(profile)
        if failure:
            return False, failure
    if _inject_fault == "after-pin":
        raise RuntimeError("injected fault: after-pin")
    try:
        if plan["new_cfg"]:
            support_config._rewrite_config(plan["cfg_path"], plan["new_cfg"])
        _write_stores(profile, plan)
        _P97.write(profile, plan["w"])
    except Exception as e:                      # noqa: BLE001 -- the write is atomic; whatever stopped it, the next run finishes from what is on disk
        return False, _pending("a write failed (%s)" % e, True)
    left = _re_read(profile, plan)
    if left:
        return False, _pending("the disk does not show what was written: %s" % "; ".join(left), True)
    return True, _said(profile, plan)
