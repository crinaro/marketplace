"""weeks: the ISO week the weekly network measures count over (design-network-first.md 9.1).

`iso_week(today)` is `(label, monday, sunday)` of the ISO week holding a date (2027-01-01 is in `2026-W53`). Moved out of
`reachouts.py` unedited (jobsearch 0.91.0 B4 step A) so the weekly measures can share it. 0.97.0 retired the business-day count with
the 3B7 timetable it served (`reach/measures.add_business_days` stays: the owed-reply window reads it).
Python 3.9+, standard library only."""

import datetime


def iso_week(today):
    """`(label, monday, sunday)` of the ISO week containing `today` (a date): `("2026-W46", date, date)`. The ISO year is the
    one the week belongs to, so 2027-01-01 is in `2026-W53`."""
    year, week, _wd = today.isocalendar()
    monday = today - datetime.timedelta(days=today.weekday())
    return "%04d-W%02d" % (year, week), monday, monday + datetime.timedelta(days=6)
