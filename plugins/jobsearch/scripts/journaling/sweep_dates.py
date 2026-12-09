"""jobsearch 0.97.0 (review 3 item 9) -- the dates of a LinkedIn sweep hand-back, checked BEFORE
anything is written.

`linkedin_sweep.py record` journals probes, then acceptances, then gaps and the pass row. A date it
could not store, found halfway through, used to abort the recording with the first half written.
`refusals` reads the recording time and every `SEEN` and `VIEW` line's dates and returns every fault
at once, so `record` refuses the whole hand-back with nothing written. A fault is:

- a recording time that is not an ISO date and time;
- a `SEEN date=` or `VIEW saw=message:` day that is not a real calendar day (`2027-02-30`), or that
  is later than the recording day;
- a `VIEW at=` later than the recording day once both are in the recording time's own zone (a
  runner's `...Z` time on the evening of the local day is that local day, not a refusal).

A `VIEW at=` that is not an ISO time at all is not refused here, and neither is any line outside the
`--- SWEEP v1` block: the line grammar already makes each a line fault (dev 421, N12), so that one
line is a gap and nothing it carries is written."""

import datetime
import re

_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SEEN_RE = re.compile(r"^SEEN contact:(?P<id>\S+) .*date=(?P<date>\S+)$")
_VIEW_RE = re.compile(r"^VIEW contact:(?P<id>\S+) kind=\S+ at=(?P<at>\S+) saw=(?P<saw>\S+)$")


def _day(s):
    """`s` as a real calendar day `YYYY-MM-DD`, or None."""
    if not _DAY_RE.match(str(s)):
        return None
    try:
        return datetime.date(*map(int, str(s).split("-"))).isoformat()
    except ValueError:
        return None


def _when(s):
    """`s` as an aware datetime (a time with no zone is local), or None when it is not ISO."""
    if not isinstance(s, str) or not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", s):
        return None
    try:
        t = datetime.datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def refusals(text, at, dropped=()):
    """Every date fault of the hand-back `text` recorded at `at`, one sentence each; `[]` when every
    date can be stored. `dropped` holds the 1-based numbers of the lines the grammar already drops as
    line faults (a contact outside the watch set, a malformed line): nothing of them is written, so
    their dates are not checked (review 4 E)."""
    rec = _when(at)
    if rec is None:
        return ["the recording time at=%r is not an ISO date and time" % (at,)]
    today, out = rec.date().isoformat(), []

    def day_of(what, raw):
        day = _day(raw)
        if day is None:
            out.append("%s %r is not a real YYYY-MM-DD" % (what, raw))
        elif day > today:
            out.append("%s %s is later than the day this is recorded (%s)" % (what, day, today))

    inside = False
    for n, ln in enumerate((text or "").splitlines(), 1):
        ln = ln.strip()
        if ln.startswith("--- SWEEP v1 ") or ln == "--- END SWEEP ---":
            inside = ln != "--- END SWEEP ---"
            continue
        if not inside or n in dropped:            # a line outside the block, or one the grammar drops, is a line fault already (N12, review 4 E)
            continue
        m = _SEEN_RE.match(ln)
        if m and m.group("date") != "?":
            day_of("SEEN contact:%s date" % m.group("id"), m.group("date"))
        m = _VIEW_RE.match(ln)
        if not m:
            continue
        seen = _when(m.group("at"))
        if seen is not None and seen.astimezone(rec.tzinfo).date().isoformat() > today:
            out.append("VIEW contact:%s at=%s is later than the day this is recorded (%s)" % (m.group("id"), m.group("at"), today))
        if m.group("saw").startswith("message:"):
            day_of("VIEW contact:%s message" % m.group("id"), m.group("saw")[len("message:"):])
    return out
