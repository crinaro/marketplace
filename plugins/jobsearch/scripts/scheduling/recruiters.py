"""The recruiter batch: who is checked in with this month (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.4; RB1, dev 1143 decision 4). READ-ONLY here.

    "In the 2nd week of the month, message everyone not connected with in the past 3 weeks."   (the owner's example, the defaults 2 and 3)

WHO is a recruiter: a `channels` row of `type: recruiter` that is not retired (the definition the old quiet-recruiter days constant read). Its LAST CONTACT is the newest of
its `log` dates, any `touches` row with its `channel_id` (or its `person_id`) and any `messages` row, either direction, with its `channel_id` or `person_id`.
`last_reviewed` is NOT contact: it is the engine's own stamp (a deliberate change from the quiet rule).

THE WEEK: "week n of the month" is days `7(n-1)+1` to `7n` (RFC 5545's `+nMO`, days holding the nth occurrence of each weekday); days 29 to 31 are week 5, which
is never a batch week (`batch_week` is 1 to 4). Cron cannot say it (POSIX ORs day-of-month with day-of-week), so a script inside an existing run decides.

THE DECISION (`decide`), per run:
    batch    today is in the batch week and no `recruiter-batch` event holds this month: every recruiter whose last contact is MORE than `gap_weeks x 7` days
             before today, and every one with no recorded contact at all (named `never contacted`)
    done     an event holds this month: nothing, and the missed line is not printed
    missed   today is past the batch week, no event holds the month: nothing is batched and the line says so, naming `cadence.py recruiter-batch --now`.
             A missed week is loud, never silent and never caught up by itself
    early    before the batch week: nothing
On demand (`scheduling/run_mode`, 0.105.0) the batch is due in the first run from the batch week to the month's end, days 29 to 31 included: `batch`, never `missed`,
and still once a month. `now=True` (`--now`) asks for the batch outside its week, once: the same list, refused when the month's event exists. `decision_for` reads the stores and
the config for a caller that holds only the profile root (`cadence.py`, `dispatch_packet.py --drafts`).

THE EVENT (B7a, design 4.2): the one row that makes the batch once a month, whatever the message cadence. Its shape is `journaling/row_shapes._check_recruiter_batch_row`, its one
writer `recording/recruiter_event.record` (which also refuses a second event for the month), and `recruiter_batch.py` is the script that calls it; `record_refusal`
here says why else a month's event may not be written (a batch not due, a drafted id outside the batch, recruiters listed and none drafted). This module reads events (`read_events`, tolerant: an unknown event is a row to skip, not a refusal) and never writes.

Capability module of `cadence.py`. Python 3.9+, standard library only."""

import datetime
import json
import os

from scheduling import _cadence_cfg as cfgmod, run_mode       # this package imports nothing from the engine (`_cadence_cfg`'s note: the largest import cycle, G6)


def week_of(day):
    """The week of the month a `datetime.date` is in: 1 to 4, or 5 for days 29 to 31."""
    return (day.day - 1) // 7 + 1


def _date(value, where):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValueError("%s has an unreadable date (%r)" % (where, value))


def read_rows(root, store):
    """The rows of `<root>/data/<store>.jsonl`; an absent file is no rows. `ValueError` on a line that is not an object."""
    path = os.path.join(root, "data", store + ".jsonl")
    try:
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
    except OSError:
        return []
    except ValueError as e:
        raise ValueError("%s.jsonl cannot be read (%s)" % (store, e))
    if not all(isinstance(r, dict) for r in rows):
        raise ValueError("%s.jsonl holds a row that is not an object" % store)
    return rows


def read_events(root):
    """The `recruiter-batch` events of the journal, tolerant of every other row (the journal's own reader would refuse an event it has no shape for)."""
    out = []
    try:
        with open(os.path.join(root, "data", "runs.jsonl"), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "recruiter-batch" not in line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("event") == "recruiter-batch":
                    out.append(r)
    except OSError:
        pass
    return out


def is_recruiter(channel):
    return channel.get("type") == "recruiter" and channel.get("relationship_status") != "retired"


def last_contact(channel, touches, messages):
    """The newest contact date with a recruiter channel, or None (never contacted)."""
    cid, pid = channel.get("id"), channel.get("person_id")
    days = [_date(e.get("date"), "a log entry of channel %s" % cid) for e in channel.get("log") or () if isinstance(e, dict)]
    days += [_date(t.get("date"), "touch %s" % t.get("id")) for t in touches
             if (t.get("channel_id") and t.get("channel_id") == cid) or (pid and t.get("person_id") == pid)]
    days += [_date(m.get("sent_on"), "message %s" % m.get("id")) for m in messages
             if (m.get("channel_id") and m.get("channel_id") == cid) or (pid and m.get("person_id") == pid)]
    return max(days) if days else None


def decide(channels, touches, messages, events, today, rec_cfg, now=False, on_demand=False):
    """The batch decision for the run of `today`. `rec_cfg` is `{batch_week, gap_weeks}`. Returns `{month, week, batch_week, state, batch, never, line}`:
    `state` is `batch`, `done`, `missed` or `early`; `batch` is `[(channel id, label, last contact or None, days since)]`, oldest contact first, never
    contacted first; `never` is the ids with no contact on record; `late` is True for a batch asked for outside its week (`now`). `ValueError` when a
    stored date cannot be read."""
    month = today.strftime("%Y-%m")
    bw, gap = rec_cfg["batch_week"], rec_cfg["gap_weeks"]
    out = {"month": month, "week": week_of(today), "batch_week": bw, "gap_weeks": gap, "late": False, "state": None, "batch": [], "never": [], "line": ""}
    held = any(e.get("month") == month for e in events)
    in_week = week_of(today) >= bw if on_demand else week_of(today) == bw
    if held:
        out.update(state="done", line="RECRUITER BATCH for %s: already drafted" % month)
        return out
    if not (in_week or now):
        late = week_of(today) > bw
        first, last = 7 * (bw - 1) + 1, 7 * bw
        out.update(state="missed" if late else "early",
                   line=("RECRUITER BATCH for %s did not run (no run in days %d-%d). cadence.py recruiter-batch --now drafts it." % (month, first, last))
                   if late else "RECRUITER BATCH for %s: week %d of the month (days %d-%d); not yet" % (month, bw, first, last))
        return out
    rows = []
    for c in channels:
        if not is_recruiter(c):
            continue
        last = last_contact(c, touches, messages)
        if last is None or (today - last).days > gap * 7:
            rows.append((c.get("id"), c.get("label") or c.get("id"), last, None if last is None else (today - last).days))
    rows.sort(key=lambda r: (r[2] is not None, r[2] or today, r[0]))
    out.update(state="batch", late=not in_week, batch=rows, never=[r[0] for r in rows if r[2] is None])
    out["line"] = ("RECRUITER BATCH for %s: %d recruiter(s) with no contact in %d weeks%s" % (
        month, len(rows), gap, " (%d never contacted)" % len(out["never"]) if out["never"] else "")) if rows else (
        "RECRUITER BATCH for %s: nobody is past the %d-week gap" % (month, gap))
    return out


def decision_for(root, today, ordinary, now=False):
    """`decide` for the profile at `root`: its channels, its touches through `ordinary` (the caller's `reach.follow_stop.ordinary`, which drops stop and resume rows;
    handed in because this package imports nothing from the engine), its messages, the month's events and the `recruiters` settings of its `config.json`.
    `ValueError` when any of them cannot be read."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError) as e:
        raise ValueError("cannot read config.json (%s)" % e)
    return decide(read_rows(root, "channels"), ordinary(read_rows(root, "touches")), read_rows(root, "messages"), read_events(root), today,
                  cfgmod.recruiters(cfg), now=now, on_demand=run_mode.here(cfg) == run_mode.ON_DEMAND)


def record_refusal(decision, drafted):
    """The sentence that refuses writing the month's event, or None when this decision does not refuse it. A batch that is not due (`state` other than `batch`)
    has nothing to record; every drafted id must be one the decision listed; and a decision that listed recruiters with none drafted is not recorded (the batch
    stays due, and a later run says so). It does NOT own the once-a-month rule: a month already holding its event (`state` `done`) is refused by the writer,
    `recording/recruiter_event.record` through `journaling/row_shapes.check_recruiter_batch_once`, the one place that rule lives (dev 1133 B7fix)."""
    month = decision["month"]
    if decision["state"] == "done":
        return None
    if decision["state"] != "batch":
        return "REFUSED: the recruiter batch for %s is not due (%s). `--now` asks for it outside its week. Nothing was written." % (month, decision["state"])
    listed = [r[0] for r in decision["batch"]]
    stray = [i for i in drafted if i not in listed]
    if stray:
        return "REFUSED: %s %s not in this month's batch (%s). Nothing was written." % (", ".join(stray), "is" if len(stray) == 1 else "are", ", ".join(listed) or "empty")
    if listed and not drafted:
        return "REFUSED: %d recruiter(s) are in the batch and none was drafted, so it is not recorded and stays due. Nothing was written." % len(listed)
    return None
