"""The routine's cron, and whether a scheduled run started off it (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.1, PR1 b; revision 2 surfaces 2, 3).

THE CRON (`message_cron`): the message cadence is ONE cron, `0 <hours> * * 1-5` (every weekday) or `0 <hours> * * *` (every day), local time, days as
numbers, the form `create_scheduled_task` takes (DOCUMENTED, code.claude.com/docs/en/desktop-scheduled-tasks). Boards ride that one routine
(concurrent tasks are skipped), so a board schedule has no cron of its own. The weekly review keeps its own task (`weekly_cron`): minute 30, so it
never fires at a message hour, on an hour at least 2 hours from every message hour of its weekday; if its Sunday has none it moves to another weekday
and says so (`note`).

DRIFT (`drift`): only an S1 `/jobsearch:setup-routines` applies the cron, so a SCHEDULED run that finds it started off the cadence prints one line and
goes on; it never calls `update_scheduled_task`. The run passes `--scheduled` (the `TRIGGER=scheduled` line setup-routines writes into the thin
prompt); with no marker the answer is silence, the safe direction for a task made before 0.97.0. Three starts print nothing, each tested:

    on a slot      within `ALLOWANCE_MIN` (20, OURS: tasks start "a few minutes late, by a fixed per-task offset", DOCUMENTED) after a slot
    a catch-up     the newest slot (within `CATCH_UP_DAYS` = 7, DOCUMENTED) was missed: no earlier run started at or after it. After sleep ONE catch-up
                   fires for the most recent missed time, so this start is that run
    a Run-now      an extra start on a message day whose newest slot WAS serviced

What is left, and prints, is a start on a day the cadence does not name, after a serviced slot: `this scheduled run started 12:04 Sat; your message cadence
is every weekday at 8, 15`. INFERRED LIMIT, said once: an off-HOUR start on a message day is indistinguishable from a catch-up or a Run-now by start time
alone, so the hour is checked by `/jobsearch:setup-routines` (its section 3 compares `cadence.py --cron` with the live task), never here.

Capability module of `cadence.py`. Python 3.9+, standard library only."""

import datetime

ALLOWANCE_MIN = 20
CATCH_UP_DAYS = 7
WEEKLY_HOURS = (18, 17, 19, 16, 20, 15, 21, 14, 22, 13, 12, 11, 10, 9, 8)
WEEKLY_MIN_GAP = 2
WEEKLY_DAYS = (0, 6, 5, 4, 3, 2, 1)         # cron numbers, Sunday 0: the review's own day first, then the others
WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
CRON_NAMES = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def message_cron(m):
    """`0 <hours> * * 1-5` or `0 <hours> * * *` for a validated `cadence.messages` object."""
    return "0 %s * * %s" % (",".join(str(h) for h in m["hours"]), "1-5" if m["days"] == "every-weekday" else "*")


def _message_days(m):
    """Cron day numbers (Sunday 0) that carry message hours."""
    return {1, 2, 3, 4, 5} if m["days"] == "every-weekday" else set(range(7))


def weekly_cron(m):
    """`(cron, note)` of the weekly review: minute 30, Sunday evening unless a message hour is within `WEEKLY_MIN_GAP` hours of the hour; `(None, note)`
    when no weekday has a free hour. `note` is None when the first choice held, else the sentence naming where it moved."""
    for dow in WEEKLY_DAYS:
        hours = m["hours"] if dow in _message_days(m) else []
        for h in WEEKLY_HOURS:
            if all(abs(h - x) >= WEEKLY_MIN_GAP for x in hours):
                note = None if dow == WEEKLY_DAYS[0] else (
                    "the weekly review moved to %s %02d:30 because %s has a message hour near every evening hour" % (CRON_NAMES[dow], h, CRON_NAMES[WEEKLY_DAYS[0]]))
                return "30 %d * * %d" % (h, dow), note
    return None, "no weekday has an hour at least %d hours from every message hour; lower the number of message hours" % WEEKLY_MIN_GAP


def cadence_words(m):
    return "%s at %s" % ("every weekday" if m["days"] == "every-weekday" else "every day", ", ".join(str(h) for h in m["hours"]))


def _slots_before(m, now):
    """Every message slot (naive local datetimes) in the `CATCH_UP_DAYS` days up to `now`, oldest first."""
    days = _message_days(m)
    out = []
    for back in range(CATCH_UP_DAYS, -1, -1):
        d = (now - datetime.timedelta(days=back)).date()
        if (d.weekday() + 1) % 7 in days:
            out += [datetime.datetime(d.year, d.month, d.day, h) for h in m["hours"]]
    return [s for s in out if s <= now]


def drift(m, now, scheduled, starts=()):
    """The one `CADENCE DRIFT` line for a scheduled run that started at `now` (a naive local `datetime`) under `cadence.messages` `m`, or None.
    `starts` are the earlier runs' start times (naive local); this run's own start is not among them."""
    if not scheduled:
        return None
    slots = _slots_before(m, now)
    if any(datetime.timedelta(0) <= now - s <= datetime.timedelta(minutes=ALLOWANCE_MIN) for s in slots):
        return None
    newest = slots[-1] if slots else None
    previous = max((s for s in starts if s < now), default=None)
    if newest is not None and (previous is None or previous < newest):
        return None                                       # the newest slot was missed: this is its catch-up
    if newest is not None and (now.weekday() + 1) % 7 in _message_days(m):
        return None                                       # an extra start on a message day: a Run-now
    return ("CADENCE DRIFT: this scheduled run started %s %s; your message cadence is %s. Apply it with /jobsearch:setup-routines in the Code tab."
            % (now.strftime("%H:%M"), WEEKDAY_NAMES[now.weekday()], cadence_words(m)))
