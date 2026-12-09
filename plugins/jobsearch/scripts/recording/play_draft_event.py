"""play_draft_event: the ONE writer of the `play-draft` event (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.3, 15.7, 15.11.5, 15.11.8 S6; PL8; dev 1143).

    {"event": "play-draft", "at": ISO, "opp_id", "plan_id", "play_id", "step", "person_id", "trigger": <kind>, "trigger_on": "YYYY-MM-DD"}

One row says "this role's next message was drafted for this trigger" (`step` a step id), or "the person was told this state, which has nothing to draft" (`step` one of the five
ended states). The newest row of a role is its MARK: a role is due again only for an event after `trigger_on` (`reach/play_draft.due`), so the mark must never go backward, and
`record` refuses a `trigger_on` older than the role's current mark. `play_drafts.py --record` writes it from what was STAGED (the entry's `**Source:**` and `**Trigger:**` lines), never
from what was asked, so a failed dispatch cannot advance a mark.

`record` checks the strict shape (`journaling/row_shapes._check_play_draft_row`, the one shape the journal's reader checks too), needs the 0.97.0 pin (an older engine on the profile
would stop at its first read of an event it does not know), refuses a second row for `(opp_id, step, trigger, trigger_on)` (`check_play_draft_once`, so a second `--record` writes nothing)
and appends through `journal_file.append`. It takes the write lock unless the caller holds it (`already_locked`). Returns `(status, line)`: `wrote`, `already` (nothing to write) or `refused`.

Capability module of `play_drafts.py`. Python 3.9+, standard library only."""

import datetime
from journaling.journal_file import append, read
from journaling.pins import MESSAGING_MIGRATION, MESSAGING_PIN, require_pin
from journaling.row_shapes import _check_play_draft_row, check_play_draft_once
from journaling.tables import JournalError
from recording.store_files import LockError, lock_is_held, release_lock, take_lock

EVENT = "play-draft"


def row(opp_id, plan_id, play_id, step, person_id, trigger, trigger_on, today, trigger_person=None):
    """The event row for a draft (or a told state) made `today`; `trigger_person` (optional) the person whose event drafted it (review 3 item 11). Not checked here: `record` does that."""
    out = {"event": EVENT, "at": "%sT%s" % (today, datetime.datetime.now().strftime("%H:%M:%S")), "opp_id": opp_id, "plan_id": plan_id, "play_id": play_id,
           "step": step, "person_id": person_id, "trigger": trigger, "trigger_on": trigger_on}
    return dict(out, trigger_person=trigger_person) if trigger_person else out


def mark_of(recs, opp_id):
    """The newest `play-draft` row of `opp_id` (by `at`, then file order), or None: the mark."""
    best = None
    for r in recs:
        if r.get("event") == EVENT and r.get("opp_id") == opp_id and (best is None or str(r.get("at")) >= str(best.get("at"))):
            best = r
    return best


def _write(root, rec):
    try:
        _check_play_draft_row(rec)
        require_pin(root, "a play-draft event", MESSAGING_PIN, MESSAGING_MIGRATION)
        recs = read(root)
        check_play_draft_once(recs, rec)
        mark = mark_of(recs, rec["opp_id"])
        if mark is not None and mark["trigger_on"] > rec["trigger_on"]:
            return "refused", "older than the last draft"
        append(root, rec)
    except JournalError as e:
        return ("already", "already recorded") if "already exists" in str(e) else ("refused", str(e))
    return "wrote", "recorded"


def record(root, rec, already_locked=False, wait=10):
    """The ONE writer (module docstring). `(status, line)`; nothing is written unless the status is `wrote`."""
    if already_locked:
        if not lock_is_held():
            return "refused", "--already-locked, but NOBODY holds the run lock"
    else:
        try:
            take_lock("play_drafts.py %s %s" % (rec.get("opp_id"), rec.get("step")), wait=wait)
        except LockError as e:
            return "refused", str(e)
    try:
        return _write(root, rec)
    finally:
        if not already_locked:
            release_lock()
