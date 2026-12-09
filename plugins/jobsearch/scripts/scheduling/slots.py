"""When a board is due, from its own schedule (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.1, 3.2; BS1, CA1).

THE RULE, one function (`due`): a board is due if and only if a slot of its own has passed since the board's last REACHED poll.

    slot_days(every, on)   the weekdays of a schedule: `every-weekday` Mon to Fri, `weekly` the one `on` day, `tue-fri` Tue and Fri, `off` none
    latest_slot(...)       the newest date on or before `today` whose weekday is in the set (looking back at most 6 days), or None
    due(every, on, last, today)   `latest_slot` exists and (`last` is None or `last` < `latest_slot`)

It is `posture.board_slot`'s rule (on or after the latest slot, never "today is a slot day") and for the same reason: a desktop scheduled task
that slept through its day fires ONE catch-up for the most recent missed time (design Prior art 1), so a Tuesday board the machine missed is due on
Wednesday, and one already polled on Tuesday is not (design 0.1 item 7: both cases are tested).

`last` is the board's newest REACHED poll as a calendar date in the profile's timezone (`reached_on`; revision 2 measurability 6: a poll at 23:50
on the slot day is that day, so the board is not due the next morning). One reader per key, by the reader that already knows it:

    a board channel   the newest `roles` event of surface `board` naming the channel in `channels_reached_ids` (`board_reached`). NOT `last_reviewed`:
                      `channels_due.py --stamp` writes it for a poll that reached nothing (tests/test_cadence_schedule_verb.py pins that decision)
    linkedin-jobsearch   `journaling.search_state.last_searched` (`linkedin_reached`)
    company-pages     `board_spent_on(recs, "company"[, day])` (`company_reached`), moved here unchanged from the posture script

`board_schedule(cfg, recs, today)` is the `{kind: K}` shape `channels_due.schedule_due` takes (`company`, then `board`), with `buckets` keyed per
board channel (or per split day, or `"*"`, for `company-pages`). An unreadable `cadence` or journal is `unreadable` / `journal` with the line saying
why: never read as `off`. A key absent for a board is NOT polled, loudly (`not_scheduled`, `list_lines`).

Moved here from the posture script, text unchanged: `board_spent_on`, `split_day`, `nearer_chance`, `check_split_days` and the three helpers they read.

Capability module of `cadence.py`. Python 3.9+, standard library only."""

import datetime
import hashlib

from _localzone import local_zone as _local_zone
from scheduling import _cadence_cfg as _cfg

EVERY_DAYS = {"every-weekday": (0, 1, 2, 3, 4), "tue-fri": (1, 4), "off": ()}
SCHEDULE_WORDS = {"every-weekday": "every weekday", "tue-fri": "Tuesday and Friday", "off": "off"}


def _sweep_of(r):
    """The kind of board-sweeper work a `pass board` row covered (O4): its `sweep` field, or BOTH
    kinds for a row without one (written before 0.78.0, by a sweep over every board type). A value
    outside `SWEEP_KINDS` raises `ValueError`: a row this cannot read is refused, never skipped."""
    s = r.get("sweep")
    if s is None:
        return set(_cfg.SWEEP_KINDS)
    if s not in _cfg.SWEEP_KINDS:
        raise ValueError("a board pass row has an unreadable sweep (%r)" % (s,))
    return {s}


def split_day(channel_id, days):
    """dev #785 / public #167 (design-sourcing-schedule.md §4) -- the weekday a career-page channel is
    offered on under `company_split`: the RENDEZVOUS (highest-random-weight) winner over `days`,

        max(days, key=(sha256(channel_id + "\\0" + day).digest(), -WEEKDAYS.index(day)))

    Computed, never stored. The answer depends only on the channel's own id and the day SET, so it is
    the same on every run, in any list order, and under any `PYTHONHASHSEED` (`hashlib`, never the
    built-in `hash()`, which Python seeds per process); adding or removing ONE channel moves no other
    channel, and adding or removing a day moves only the channels that day wins or loses. The second
    key component breaks a digest collision that will not happen in practice, so the function is
    total. `channel_id` must be a non-empty string and `days` a valid, non-empty `company_days`
    list, else `ValueError`: a channel that cannot be bucketed is refused, never given a default day."""
    if not isinstance(channel_id, str) or not channel_id:
        raise ValueError("split_day needs a non-empty string channel id (got %r)" % (channel_id,))
    problems = _cfg.validate_days(days, _cfg.COMPANY_DAYS)
    if problems or not days:
        raise ValueError("split_day needs a non-empty list of weekday names (%s)"
                         % ("; ".join(problems) or "company_days is empty"))
    return max(days, key=lambda d: (hashlib.sha256((channel_id + "\0" + d).encode("utf-8")).digest(),
                                    -_cfg.WEEKDAYS.index(d)))


def nearer_chance(next_due, today, next_slot):
    """dev #785 (design-sourcing-schedule.md §5.3, §15 N3) -- the STRICT nearer-chance rule, for a
    channel in an OPEN split bucket: with `early = next_due - today` and `late = next_slot - next_due`
    (all `datetime.date`; `next_slot` is that bucket's next split-day slot), sweep it today only when

        late > 0 and early < late

    In words: today is STRICTLY nearer the page's due date than its next split day is; on a tie the
    page waits for its split day (owner decision, 2026-11-03). It reads only `next_due`, so who
    stamped the page (a split sweep, an attended one, an older engine) does not matter. A tie is
    reachable only on a catch-up day (on the split day itself `early + late` is a whole cycle). A
    caller applies it ONLY when the kind's `split` is set: an unsplit schedule is 0.80.0's, unchanged.
    `next_slot` None (no slot) is never due by this rule."""
    if next_due is None or next_slot is None:
        return False
    early = (next_due - today).days
    late = (next_slot - next_due).days
    return late > 0 and early < late


def _split_days_problem(value):
    """Why a `split_days` value is unreadable, or None when it is a non-empty list of DISTINCT
    `WEEKDAYS` names in `WEEKDAYS` order (the order `board_decision` writes them in)."""
    if not isinstance(value, list) or not value:
        return "not a non-empty list of weekday names (%s)" % ", ".join(_cfg.WEEKDAYS)
    bad = [d for d in value if not isinstance(d, str) or d not in _cfg.WEEKDAYS]
    if bad:
        return "has %s -- not one of %s" % (", ".join(map(repr, bad)), ", ".join(_cfg.WEEKDAYS))
    if len(set(value)) != len(value):
        return "repeats a day"
    if value != sorted(value, key=_cfg.WEEKDAYS.index):
        return "is not in weekday order (%s)" % ", ".join(_cfg.WEEKDAYS)
    return None


def _split_days_of(r):
    """The split days a `pass board dispatched` company row spent (dev #785, design §6): `None` for
    an ABSENT field, and `None` means EVERY split day (a pre-0.81.0 row, or one from an unsplit sweep,
    covered the whole due set); otherwise the validated list. A field that is PRESENT but unreadable
    (including a stored `null`, tested by membership) raises `ValueError`: `_sweep_of`'s rule, a row
    this cannot read is refused, never skipped. `check_split_days` has already refused such a row
    before `board_spent_on(day=d)` runs, so this is defence in depth, with its own unit case."""
    if "split_days" not in r:
        return None
    problem = _split_days_problem(r["split_days"])
    if problem:
        raise ValueError("split_days on the pass row of run %r is %r: %s"
                         % (r.get("run_id"), r["split_days"], problem))
    return list(r["split_days"])


def check_split_days(recs):
    """dev #785 (design-sourcing-schedule.md §15 N1) -- refuse a malformed `split_days` on ANY `pass`
    row of the journal's `recs`, once, whatever the posture, the split, the sweep, or the row's
    attended or crashed state. A row with the key at all (`null` included) must be a
    `kind: board`, `phase: dispatched`, `sweep: company` row WITHOUT `attended: true`, and its value a
    non-empty list of distinct `WEEKDAYS` names in `WEEKDAYS` order; anything else raises
    `ValueError` naming the row's `run_id` and the value, starting `split_days ...`. It reads no
    posture. Called ONCE, in `sweep_schedule`, before any per-kind work -- not inside
    `board_spent_on`, whose filter order (phase, attended, sweep, crashed, `at`) never even sees most
    malformed rows -- and not in `journal.read()`, which every advisory reader goes through and which
    must not wedge them. The refusing gate stays `channels_due.py --board-decision` (exit 3)."""
    for r in recs:
        if r.get("event") != "pass" or "split_days" not in r:
            continue
        run = r.get("run_id")
        value = r["split_days"]
        if not (r.get("kind") == "board" and r.get("phase") == "dispatched"
                and r.get("sweep") == "company" and r.get("attended") is not True):
            raise ValueError(
                "split_days on the pass row of run %r is %r, but only an unattended `pass board "
                "dispatched` row with sweep `company` may carry it" % (run, value))
        problem = _split_days_problem(value)
        if problem:
            raise ValueError("split_days on the pass row of run %r is %r: %s" % (run, value, problem))


def board_spent_on(recs, sweep=None, day=None):
    """The latest `datetime.date` a board pass SPENT a slot of kind `sweep` (`company` or `board`,
    owner ruling O4; None counts every kind), over the journal's `recs`, or None. Each kind's slot is
    counted separately: a row whose `sweep` is `company` never spends a `board` slot, or the reverse;
    a row with no `sweep` (before 0.78.0) spends both.

    `day` (dev #785, design §6) is the ONE extra filter for a split schedule: with `day` set (a
    `WEEKDAYS` name, and `sweep == "company"`, else `ValueError`), a row that passes every test below
    counts only when its `split_days` is absent (it spent every day) or contains `day`. There is no
    second copy of the crashed, attended or `at` rules. With `day=None` this is byte-identical to
    0.80.0: `split_days` is never read.

    A row carrying `attended: true` (a pass a person started on demand, `/jobsearch:search ...
    attended` or `/jobsearch:daily-run attended`) spends nothing: the schedule limits unattended work
    only, so attended work neither waits for a slot nor uses one up.

    A slot is spent by every other `pass board dispatched` row EXCEPT a crashed pass: its run has an `end`
    row and neither a `pass board returned` row nor a `roles` event with `surface: board` (a board
    pass returns through the `roles` event today; `returned` is accepted too, so a later writer needs
    no change here). So a pass in flight (run not ended) and a pass that returned, degraded or not,
    spend the slot; a crashed pass does not, and the next run in the slot dispatches again. (dev #830 / public #180,
    0.84.0: the script's CLOSING board `roles` event, `batch: 0`, is not a `roles` event that RETURNED -- a sweeper that
    crashed in batch 1 and never handed back leaves only that closing event, so the pass is still a crashed one.)

    The date is `str(at)[:10]`, the naive local-time date `journal.now_iso()` writes. A row whose
    `at` is not an ISO date raises `ValueError`: a journal this cannot read is refused, never
    skipped. (The generalisation of `journal.crashed_passes` to a second kind is kept here because
    that module is outside this change's file set; the LinkedIn call there is unchanged.)"""
    if day is not None:
        if sweep != "company":
            raise ValueError("board_spent_on(day=%r) needs sweep='company' (got %r): only the career "
                             "pages are split" % (day, sweep))
        if day not in _cfg.WEEKDAYS:
            raise ValueError("board_spent_on day %r is not one of %s" % (day, ", ".join(_cfg.WEEKDAYS)))
    ended = {r.get("run_id") for r in recs if r.get("event") == "end"}
    # dev #830 / public #180 (round-2 S1): the script's CLOSING board `roles` event (`batch: 0`, written when a loop
    # ended with ids never handed out, and by `journal --end` for one left open) is NOT a batch returning. A sweeper
    # that crashed in batch 1 and never handed back leaves only that closing event, so the run still reads as a crashed
    # pass and the next run in the slot dispatches again, as on 0.83.0. Any other board `roles` event (a batch >= 1, or
    # one with no `batch` key) is a pass that returned.
    returned = {r.get("run_id") for r in recs
                if (r.get("event") == "pass" and r.get("kind") == "board"
                    and r.get("phase") == "returned")
                or (r.get("event") == "roles" and r.get("surface") == "board" and r.get("batch") != 0)}
    spent = []
    for r in recs:
        if not (r.get("event") == "pass" and r.get("kind") == "board"
                and r.get("phase") == "dispatched"):
            continue
        if r.get("attended") is True:
            # dev #770 (/jobsearch:search): an attended pass is outside the schedule and never
            # spends its slot, so the scheduled sweep still runs on its day.
            continue
        kinds = _sweep_of(r)
        if sweep is not None and sweep not in kinds:
            continue                                        # the other kind's slot
        rid = r.get("run_id")
        if rid in ended and rid not in returned:
            continue                                        # a crashed pass spends nothing
        try:
            at = datetime.date.fromisoformat(str(r.get("at"))[:10])
        except ValueError:
            raise ValueError("a board pass row has an unreadable `at` (%r)" % (r.get("at"),))
        if day is not None:
            covered = _split_days_of(r)             # dev #785: None = every split day
            if covered is not None and day not in covered:
                continue                                    # spent other days, not this one
        spent.append(at)
    return max(spent) if spent else None


def slot_days(every, on=None):
    """The weekday numbers (Monday 0) of a schedule. `ValueError` for an unknown schedule or a weekly one with no valid `on`."""
    if every == "weekly":
        if on not in _cfg.WEEKDAYS:
            raise ValueError("a weekly schedule needs a weekday (one of %s), got %r" % (", ".join(_cfg.WEEKDAYS), on))
        return frozenset((_cfg.WEEKDAYS.index(on),))
    if every not in EVERY_DAYS:
        raise ValueError("%r is not a schedule (one of %s)" % (every, ", ".join(_cfg.EVERY)))
    return frozenset(EVERY_DAYS[every])


def latest_slot(every, on, today):
    """The newest date `d <= today`, looking back at most 6 days, whose weekday is a slot of the schedule; None when the schedule has none (`off`)."""
    days = slot_days(every, on)
    return next((d for d in (today - datetime.timedelta(days=back) for back in range(7)) if d.weekday() in days), None)


def next_slot(every, on, today):
    """The earliest date `d > today` whose weekday is a slot, or None."""
    days = slot_days(every, on)
    return next((d for d in (today + datetime.timedelta(days=fwd) for fwd in range(1, 8)) if d.weekday() in days), None)


def due(every, on, last, today):
    """True iff a slot has passed since `last` (a `datetime.date` or None for never reached): `latest_slot` exists and `last` is before it."""
    slot = latest_slot(every, on, today)
    return slot is not None and (last is None or last < slot)


def reached_on(at):
    """The calendar date of a stored instant in the profile's timezone. A naive `at` is the writer's local clock (`journal.now_iso`) and its date is
    kept as written; an `at` with an offset is converted into the profile's zone first (`_localzone`, then the host). `ValueError` when unreadable."""
    try:
        d = at if isinstance(at, datetime.datetime) else datetime.datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("a reached poll has an unreadable `at` (%r)" % (at,))
    if d.tzinfo is not None:
        zone = _local_zone()
        d = d.astimezone(zone) if zone is not None else d.astimezone()
    return d.date()


def board_reached(recs, channel_id):
    """The date of the newest `roles` event of surface `board` that REACHED `channel_id`, or None."""
    days = [reached_on(r.get("at")) for r in recs if r.get("event") == "roles" and r.get("surface") == "board"
            and channel_id in (r.get("channels_reached_ids") or ())]
    return max(days) if days else None


def linkedin_reached(recs):
    """The date of the newest LinkedIn job search that reached a query, or None: `journaling.search_state.last_searched`'s own rule (the newest `roles`
    event of surface `linkedin-jobsearch` with `q_reached` above zero, newest by file order), restated here because importing `journaling` from this
    package grows the largest import cycle (G6); `tests/scheduling/test_slots.py` holds the two equal."""
    rows = [r for r in recs if r.get("event") == "roles" and r.get("surface") == "linkedin-jobsearch"
            and isinstance(r.get("q_reached"), int) and r["q_reached"] > 0]
    return reached_on(rows[-1].get("at")) if rows else None


def company_reached(recs, day=None):
    """The date a career-page pass last spent a slot (`day`: one split day's own slot), or None."""
    return board_spent_on(recs, "company", day=day)


def reached_of(key, recs):
    """`key`'s last reached poll: the one reader per key."""
    if key == _cfg.LINKEDIN_KEY:
        return linkedin_reached(recs)
    return company_reached(recs) if key == _cfg.COMPANY_KEY else board_reached(recs, key)


def _bucket(every, on, last, today):
    return {"due": due(every, on, last, today), "slot": latest_slot(every, on, today),
            "next_slot": next_slot(every, on, today), "last": last}


def _kind(sweep, state, line):
    return {"sweep": sweep, "state": state, "line": line, "slot": None, "next_slot": None, "last": None, "split": None, "buckets": {}}


def _wd(d):
    return "%s %s" % (_cfg.WEEKDAYS[d.weekday()], d.isoformat())


def _buckets_of(kind, entries, recs, today):
    """`({bucket: bucket dict}, split)` of one kind over the live (not `off`) entries."""
    out, split = {}, None
    for key, e in entries.items():
        if kind == "board":
            out[key] = _bucket(e["every"], e.get("on"), board_reached(recs, key), today)
            continue
        days = [d for i, d in enumerate(_cfg.WEEKDAYS) if i in slot_days(e["every"], e.get("on"))]
        if e.get("split") is True and len(days) >= 2:
            split = days
            for d in days:
                out[d] = _bucket("weekly", d, company_reached(recs, day=d), today)
        else:
            out["*"] = _bucket(e["every"], e.get("on"), company_reached(recs), today)
    return out, split


def _kind_schedule(kind, entries, recs, today):
    live = {k: e for k, e in entries.items() if e.get("every") != "off"
            and ((k == _cfg.COMPANY_KEY) if kind == "company" else k not in _cfg.SPECIAL_KEYS)}
    if not live:
        return _kind(kind, "off", "%s: nothing is scheduled (cadence.boards)" % kind)
    try:
        buckets, split = _buckets_of(kind, live, recs, today)
    except ValueError as e:                     # an unreadable `at` or `sweep`: refused, never skipped
        return _kind(kind, "journal", "%s: journal unreadable (%s)" % (kind, e))
    out = _kind(kind, "open" if any(b["due"] for b in buckets.values()) else "closed", "")
    out.update(buckets=buckets, split=split)
    for field, pick in (("slot", max), ("next_slot", min), ("last", max)):
        vals = [b[field] for b in buckets.values() if b[field] is not None]
        out[field] = pick(vals) if vals else None
    parts = ["%s slot %s, %s" % (k, _wd(b["slot"]), "never reached" if b["last"] is None else "last reached %s" % _wd(b["last"]))
             for k, b in buckets.items() if b["due"]]
    out["line"] = ("%s: due (%s)" % (kind, "; ".join(parts))) if parts else "%s: not due until %s" % (kind, _wd(out["next_slot"]))
    return out


def board_schedule(cfg, recs, today):
    """`{kind: K}` for `company` then `board` (`channels_due.schedule_due`'s shape; K as `_kind` and `_kind_schedule` build it). `recs` are the journal's rows."""
    try:
        entries = _cfg.boards(cfg)
    except ValueError as e:
        return {k: _kind(k, "unreadable", "%s: cadence unreadable (%s)" % (k, e)) for k in _cfg.SWEEP_KINDS}
    try:
        check_split_days(recs)
    except ValueError as e:
        return {k: _kind(k, "journal", "%s: journal unreadable (%s)" % (k, e)) for k in _cfg.SWEEP_KINDS}
    return {k: _kind_schedule(k, entries, list(recs), today) for k in _cfg.SWEEP_KINDS}


def linkedin_due(cfg, recs, today):
    """`(state, line)` for the LinkedIn job search's own slot: `yes`, `no`, `off` (scheduled off or never set) or `unreadable` / `journal`."""
    try:
        e = _cfg.boards(cfg).get(_cfg.LINKEDIN_KEY)
    except ValueError as err:
        return "unreadable", "linkedin: cadence unreadable (%s)" % err
    if e is None:
        return "off", "NOT SCHEDULED: LinkedIn job search; set it with cadence.py schedule %s tue-fri" % _cfg.LINKEDIN_KEY
    if e["every"] == "off":
        return "off", "linkedin: off"
    try:
        last = linkedin_reached(recs)
    except ValueError as err:
        return "journal", "linkedin: journal unreadable (%s)" % err
    if due(e["every"], e.get("on"), last, today):
        return "yes", "linkedin: due (slot %s)" % _wd(latest_slot(e["every"], e.get("on"), today))
    return "no", "linkedin: not due until %s" % _wd(next_slot(e["every"], e.get("on"), today))


def not_scheduled(cfg, keys):
    """The board keys among `keys` (`_cadence_cfg.board_keys`) that `cadence.boards` has no entry for: polled by nobody, and said so."""
    have = _cfg.boards(cfg)
    return [k for k in keys if k not in have]


def _schedule_text(e):
    if e["every"] == "weekly":
        return "weekly on %s" % e.get("on")
    return SCHEDULE_WORDS[e["every"]] + (", split over its days" if e.get("split") is True else "")


def list_lines(cfg, channels, recs, today):
    """`cadence.py schedule --list`: one line per board key with its label, schedule, last reached poll and next slot; then a `NOT SCHEDULED` line
    per channel with no entry and a `stale` line per key naming no channel (printed and ignored, never refused)."""
    entries = _cfg.boards(cfg)
    keys = _cfg.board_keys(channels)
    label = {c["id"]: c.get("label") or c["id"] for c in channels if isinstance(c, dict) and c.get("id")}
    label.update({_cfg.LINKEDIN_KEY: "LinkedIn job search", _cfg.COMPANY_KEY: "Company career pages"})
    lines = []
    for key in (k for k in keys if k in entries):
        e = entries[key]
        last = reached_of(key, recs)
        nxt = next_slot(e["every"], e.get("on"), today)
        lines.append("  %-22s %-28s %-24s last reached %-15s next %s" % (key, label.get(key, key), _schedule_text(e),
                     "never" if last is None else _wd(last), "-" if nxt is None else _wd(nxt)))
    lines += ["NOT SCHEDULED: %s (%s); set it with cadence.py schedule %s weekly --on mon" % (label.get(k, k), k, k)
              for k in keys if k not in entries]
    lines += ["  stale: %s names no board channel here; ignored" % k for k in entries if k not in keys]
    return lines
