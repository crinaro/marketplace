"""mail_sweep: the two writes of the human-mail sweep, and the checks before them (jobsearch 0.97.0, dev 1135 and dev 1140; docs/design-jobsearch-0.97.0.md 3.7).

`people_mail.py` classifies and joins mail (`mailparts/human.py`, pure) and then needs exactly three things from the stores, all behind this one module so
that the entry point imports ONE package of the write side and not three (a second top-level importer of `recording` and of `journaling` would each split
the package from its owner and grow the largest import cycle, `check_segmentation.py` G6):

  `ready(root)`         binds the recording layer to the profile and returns the sentence that refuses the sweep (a profile not pinned to 0.97.0, or a run
                        lock another run holds), else None. The lock rule is `reconcile.py --harvest`'s (dev 687): the wrapper's own hold is `already_locked`.
  `write_message(row)`  one inbound `messages` row through `outbound.harvest_write` (its own short lock, the validator, a byte-identical rollback). Idempotent
                        on the normalized mail tag, so a second sweep of the same window writes nothing.
  `write_swept(...)`    the `swept` row with `counts` (`journaling.passes.record_swept`, which refuses a counted writer's `ok: true` without them).

Capability module of people_mail.py. Python 3.9+, standard library only."""

from journaling import passes
from journaling.pins import MESSAGING_MIGRATION, MESSAGING_PIN, pin_missing_line
from journaling.tables import JournalError
from recording import cold_contact, profile_paths
from recording.ids import mint_inbound_id
from recording.outbound import harvest_write
from recording.store_files import lock_held_by_wrapper

BY = "people_mail"


def ready(root, dry_run=False):
    """`(refusal, already_locked)`: the sentence that stops the sweep (None when it may run) and whether this process holds the run lock through the
    wrapper. A dry run writes nothing, so it takes no lock and ignores a foreign hold. Binds `recording` to `root` as `record.py` does at import."""
    line = pin_missing_line(root, "the human-mail sweep", MESSAGING_PIN, MESSAGING_MIGRATION)
    if line:
        return line, False
    profile_paths.bind(root)
    if dry_run:
        return None, False
    state, who = lock_held_by_wrapper()
    if state == "foreign":
        return "the run lock is held by %r; the human-mail sweep did not run" % who, False
    return None, state == "mine"


def message_id(source, sent_on, body, person_only):
    """The id an inbound mail message is stored under (`recording.ids.mint_inbound_id`: a mail tag keeps the bare source, so one mailbox uid is one row)."""
    return mint_inbound_id(source, sent_on, body, person_only)


def write_message(row, already_locked):
    """`(status, text)` of `harvest_write(row)`: `added`, `placeholder` or `refused` (the text says why)."""
    return harvest_write(row, already_locked)


def write_swept(root, mailbox, frm, through, ok, reason=None, source=None, counts=None):
    """Append the `swept` row of this sweep (`by` is `people_mail`). Raises `JournalError` when the row is refused (no counts on an ok row, a profile
    below the pin, counts that do not add up)."""
    return passes.record_swept(root, mailbox, frm, through, BY, ok, reason=reason, source=source, counts=counts)


def write_contact_ask(row, already_locked):
    """`(status, text)` of the new-contact ask about a stored cold message (`recording.cold_contact.raise_ask`: `added`, `exists` or `refused`). Cold job mail, dev #1143 (Q4)."""
    return cold_contact.raise_ask(row, already_locked)


def settle_contact(message_id, action, today, already_locked):
    """`(status, lines)` of the person's word on a cold message, `add` or `ignore` (`recording.cold_contact.settle`)."""
    return cold_contact.settle(message_id, action, today, already_locked)


REFUSED_ERROR = JournalError
