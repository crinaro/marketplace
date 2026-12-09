"""The `recruiter-batch` event: the month's one recruiter check-in row (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.4 and 4.2; RB1, dev 1143 decision 4).

    {"event": "recruiter-batch", "at": ISO, "month": "YYYY-MM", "week": 1-4, "gap_weeks": 1-8, "drafted": [channel ids], "never_contacted": [channel ids], "late": bool}

`week` is the configured batch week, `drafted` the recruiter channels the batch drafted, `never_contacted` the drafted ones with no contact on record (a subset of
`drafted`) and `late` whether the batch ran outside its week (`cadence.py recruiter-batch --now`). One row holds a month: the event is what makes the batch once a
month whatever the message cadence, and a second one for the same month is refused by the writer; `scheduling/recruiters.record_refusal` says the other reasons a
month's event may not be written (a batch not due, a drafted id outside the batch, recruiters listed and none drafted).

`event_row` builds the row from a `scheduling/recruiters.decide` answer. Its shape is `journaling/row_shapes._check_recruiter_batch_row` (the one shape, which the
journal's reader checks too), and `record` is the ONE writer: it checks that shape, needs the 0.97.0 pin (an older engine sharing the profile would stop at its first
read of an event it does not know), refuses a second event for the month (`row_shapes.check_recruiter_batch_once`, the one once-a-month rule) and appends through
`journal_file.append`, the journal's one choke point.

Capability module of `recruiter_batch.py`. Python 3.9+, standard library only."""

from journaling.journal_file import append, read
from journaling.pins import MESSAGING_MIGRATION, MESSAGING_PIN, require_pin
from journaling.row_shapes import _check_recruiter_batch_row, check_recruiter_batch_once
from journaling.tables import JournalError  # noqa: F401  (re-exported: `recruiter_batch.py` catches `recruiter_event.JournalError`)

EVENT = "recruiter-batch"


def event_row(decision, drafted, at):
    """The row for a batch `decision` that drafted the channel ids `drafted`. Not checked here: `record` does that."""
    drafted = list(drafted)
    return {"event": EVENT, "at": at, "month": decision["month"], "week": decision["batch_week"], "gap_weeks": decision["gap_weeks"], "drafted": drafted,
            "never_contacted": [i for i in decision["never"] if i in drafted], "late": bool(decision["late"])}


def record(root, rec):
    """The ONE writer. Refuses, writing nothing (`JournalError`): a row that is not the shape, a profile without the 0.97.0 pin, and a month that already holds an
    event (checked against the journal's own strict read, so it holds for any caller, not only the CLI). Otherwise appends. Returns the row."""
    _check_recruiter_batch_row(rec)
    require_pin(root, "a recruiter-batch event", MESSAGING_PIN, MESSAGING_MIGRATION)
    check_recruiter_batch_once(read(root), rec)
    return append(root, rec)
