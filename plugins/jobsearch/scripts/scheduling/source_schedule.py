"""A source's board schedule as the source view and `record.py source on` print it (jobsearch 0.97.0, BS1; moved out of `sources.py` and
`recording/sourcing.py` by B4s, dev 1143, no change in what either prints).

READ-ONLY: both functions only read `cadence.boards`; the one writer of a board's schedule is `cadence.py schedule`, so there is never a second.

    schedule_text   the schedule of one source as plain words; `NOT SCHEDULED` for a board with no entry, `-` where no schedule applies,
                    `NOT CHECKED (...)` when `cadence` cannot be read
    schedule_line   the one line `source on` prints about WHEN a board is polled, or None for a source no schedule applies to

Capability module of `sources.py` and `record.py`. Python 3.9+, standard library only."""

from scheduling import _cadence_cfg as _cc
from scheduling.slots import _schedule_text


def schedule_text(cfg, channel_id, channel_type):
    """The board schedule of one source as plain words, `NOT SCHEDULED` for a board with no entry, `-` where no schedule applies, `NOT CHECKED (...)`
    when `cadence` cannot be read. Read-only: the one writer is `cadence.py schedule`."""
    try:
        entries = _cc.boards(cfg)
    except ValueError as e:
        return "NOT CHECKED (%s)" % e
    key = (channel_id if channel_id == _cc.LINKEDIN_KEY else _cc.COMPANY_KEY if channel_type == "company-site"
           else channel_id if channel_type in ("job-board", "aggregator") else None)
    if key is None:
        return "-"
    return _schedule_text(entries[key]) if key in entries else "NOT SCHEDULED"


def schedule_line(row, cfg):
    """The one line `source on` prints about WHEN a board is polled (jobsearch 0.97.0, BS1), or None for a source no schedule applies to. It only reads:
    the one writer of `cadence.boards` is `cadence.py schedule`, so there is never a second."""
    key = _cc.COMPANY_KEY if row.get("type") == "company-site" else row.get("id")
    text = schedule_text(cfg, row.get("id"), row.get("type"))
    if text == "-":
        return None
    if text == "NOT SCHEDULED":
        return "      NOT SCHEDULED: nothing polls %s yet; set it with: cadence.py schedule %s every-weekday|weekly|tue-fri" % (key, key)
    return "      schedule: %s (change it with: cadence.py schedule %s ...)" % (text, key)
