"""run_age: the times of a run, and the line that says how old an open one is (dev #1244 / public #356).

The journal writes `at` as a NAIVE LOCAL stamp (`journal.now_iso`), and some rows carry an offset. Every stamp is
read into the journal's own form (naive, this machine's local time) before it is compared or subtracted: comparing
the two forms raises, and subtracting them by hand is off by the offset. An age is real elapsed time (C7, round-2
M5: both ends go through UTC, so a DST change does not add an hour). A stamp later than the report's own time (the
page's gate recomputes at the page's time, and the run may have written on since) is said as such, never as a
negative age. Capability module of `lifecycle.py`. Python 3.9+, standard library only."""

import datetime

import _dates


def local_naive(value):
    """An aware datetime as naive local time; a naive one as it is."""
    if value.tzinfo is not None and value.utcoffset() is not None:
        return value.astimezone().replace(tzinfo=None)
    return value


def parse_at(raw):
    """A stored stamp as a naive local datetime, or None when it is absent or cannot be read."""
    if not raw:
        return None
    try:
        return local_naive(_dates.fromiso(str(raw)))
    except (ValueError, OverflowError):
        return None


def elapsed_s(start, now):
    """Real seconds from `start` to `now`; negative when `start` is later. A naive value is read as the machine's local
    time, and an hour that happens twice as its first occurrence."""
    utc = datetime.timezone.utc
    return (now.astimezone(utc) - start.astimezone(utc)).total_seconds()


def age_hours(last_at, now):
    """Whole hours from `last_at` to `now`, cut towards zero; None with no `last_at`."""
    return None if last_at is None else int(elapsed_s(last_at, now) / 3600.0)


def run_line(row):
    """The open-run line of one `open_runs` row (`run_id`, `since`, `last_event_hours`)."""
    hours = row["last_event_hours"]
    if hours is None:
        last = "last event ?h ago"
    elif hours < 0:
        last = "last event stamped %dh after this report's time" % -hours
    else:
        last = "last event %dh ago" % hours
    return "RUN %s open since %s, %s" % (row["run_id"], row["since"], last)
