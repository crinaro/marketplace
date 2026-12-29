"""every_board: "check every job board now", and the line that names the boards a run skipped (jobsearch 0.105.0, dev 1265, docs/design-jobsearch-on-demand.md section 4).

A typed run keeps each board's days, on a schedule or on demand. Two things make that plain to the person:

    widen(due, upcoming, buckets, recs, today, is_board)   for the EXPLICIT attended form only: a job board that is on (it has a live entry in `cadence.boards`)
                                                           is offered even when its own review interval has not passed, unless it was reached today. Job boards
                                                           only: company pages can number in the hundreds and keep their interval, LinkedIn keeps its days
    skipped_lines(root, recs, run_id, kind, day)           the daily run's one closing line: the boards that are on and were not reached today, when each was
                                                           last checked, and `/jobsearch:daily-run attended`. After an attended run the form is not offered again

`is_board` is the caller's admission test (`channels_due`: a browsable job board no other agent owns); `buckets` is `slots.board_schedule(...)["board"]["buckets"]`,
empty when the schedule cannot be read, so nothing is widened on a guess. Python 3.9+, standard library only."""

from scheduling import _cadence_cfg as _cfg, slots as _slots
from searching import unpolled_boards as _stores

FORM = "/jobsearch:daily-run attended"
NOT_BROWSABLE = ("human", "n/a", "manual-candidate")      # `route.NOT_BROWSABLE`, held equal by the test (importing `route` here grows the import cycle, G6)


def widen(due, upcoming, buckets, recs, today, is_board):
    """`(due, upcoming)` for an attended run (module docstring)."""
    def reached(c):
        return _slots.board_reached(recs, c.get("id")) == today

    out = [(c, why) for c, why in due if not (is_board(c) and reached(c))]
    later = []
    for c, when in upcoming:
        if is_board(c) and c.get("id") in buckets and not reached(c):
            out.append((c, "asked for now; next due %s" % when.isoformat()))
        else:
            later.append((c, when))
    return out, later


def boards_on(channels, cfg):
    """The live job-board and aggregator rows with an entry in `cadence.boards` that is not off, and that a run can open. `ValueError` when it cannot be read."""
    entries = _cfg.boards(cfg)
    return [c for c in channels if isinstance(c, dict) and c.get("type") in _stores.BOARD_TYPES and c.get("relationship_status") != "retired"
            and c.get("access") not in NOT_BROWSABLE and c.get("id") not in _cfg.SPECIAL_KEYS
            and (entries.get(c.get("id")) or {}).get("every", "off") != "off"]


def skipped_lines(root, recs, run_id, kind, day):
    """The line (a list, empty when nothing was skipped or this is not a daily run). `day` is the run's `datetime.date`."""
    if not root or kind != "daily":
        return []
    try:
        on = boards_on(_stores.read_channels(root), _stores.read_config(root))
    except ValueError as e:
        return ["job boards skipped: NOT CHECKED (%s)" % e]
    names = []
    for c in on:
        last = _slots.board_reached(recs, c["id"])
        if last != day:
            names.append("%s (%s)" % (c.get("label") or c["id"], "last checked %s" % last.isoformat() if last else "never checked"))
    if not names:
        return []
    attended = any(r.get("event") == "pass" and r.get("run_id") == run_id and r.get("attended") for r in recs)
    return ["Job boards not checked this run: %s.%s" % (", ".join(names), "" if attended else " To check every board now: %s" % FORM)]
