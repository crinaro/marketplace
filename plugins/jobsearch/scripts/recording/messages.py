"""messages: the one public writer of a `messages` row, `append_message` (lock, validator, rollback), shared by `received`, `outbound.record_outbound`
(hence `answered` and `touched`) and `reconcile.py --harvest`; and the one in-place change a row ever takes, `upgrade_message` (a LinkedIn preview
replaced by the same message read in full, jobsearch 0.96.0).

Capability module of record.py (an entry point over `recording/`)."""

from mailparts import attached, depth
from recording.row_checks import _diagnostic_lines, new_problems, validate
from recording.common import _validator_module
from recording.store_files import (
    DEFAULT_WAIT,
    LockError,
    load,
    lock_is_held,
    release_lock,
    restore,
    save_atomic,
    snapshot,
    take_lock,
)


def _stored_source_twin(row, stored):
    """The id of a stored message whose NORMALIZED mail-tag `source` equals `row`'s, else None
    (dev #704 / public #154, D1). `None` for a row whose source is not a mail tag."""
    _vd = _validator_module()
    src = row.get("source")
    if not _vd.is_mail_tag(src):
        return None
    key = _vd.normalize_source_tag(src)
    for m in stored:
        if m.get("id") != row.get("id") and _vd.normalize_source_tag(m.get("source")) == key:
            return m.get("id")
    return None


def recorded_as(row, stored):
    """The id of the stored message that makes `append_message(row)` a no-op (the same id, or the same normalized mail-tag source), else None."""
    if any(m.get("id") == row.get("id") for m in stored):
        return row.get("id")
    return _stored_source_twin(row, stored)


def _save_checked(rows, what):
    """Write `rows` as the whole `messages` store, validator-run, rolled back byte-identical on a NEW problem. None on success, else the refusal text."""
    before = snapshot("messages")
    pre_rc, _, _, pre_problems = validate()
    save_atomic("messages", rows)
    rc, out, err, problems = validate()
    if rc != 0:
        added = new_problems(pre_problems, problems)
        if not (pre_rc != 0 and added == []):
            restore("messages", before)
            return ("  ⛔ REFUSED — this %s broke the store; rolled back.\n  " % what
                    + "\n  ".join(_diagnostic_lines(rc, out, err)))
    return None


def append_message(row, already_locked=False, wait=DEFAULT_WAIT):
    """Append `row` (a full messages.jsonl dict, `id` already minted by the caller
    deterministically) under the lock, validator-run, rolled back byte-identical on a new
    problem — the exact `cmd_answered` shape, generalised to a caller-supplied row rather than
    one this function builds itself. The row may be either direction: an inbound one comes from
    `received` and `reconcile.py --harvest`, an outbound one from `outbound.record_outbound`.

    Idempotent by id: a second call with the SAME `id` (the deterministic mint from `--source`
    means the SAME source mints the SAME id) is a no-op, not a duplicate and not a re-validate
    — this is what makes a re-swept uid safe (design §5).

    ⭐ dev #704 / public #154 (D1) — ALSO idempotent by SOURCE, for a mail tag. The ATS and
    `received` ids are a hash of the source (`in-<sha1(source)[:12]>`), so a stored row whose
    source was written wrapped (`gmail:a:b'101'`) and a fresh write of the same message with the
    clean source (`gmail:a:101`) mint DIFFERENT ids, and the id check alone admitted the
    duplicate. A row whose `source` is a mail tag is therefore also a no-op when a stored row's
    NORMALIZED source equals its own; the message names the stored id. Gated on the mail-tag
    prefix, because LinkedIn thread URLs legitimately repeat across rows (dev #686 P3).

    Returns `(returncode, message)`: 0 with the store landed (or already there) clean, 1
    refused or rolled back. Locking mirrors every other write here: `already_locked=True`
    VERIFIES `lock_is_held()` rather than trusting the caller; the plain path takes and
    releases its own short-lived hold."""
    mid = row.get("id")
    _stored = load("messages")
    if any(m.get("id") == mid for m in _stored):
        return 0, "  · message %s already recorded — nothing further to do" % mid
    _twin = _stored_source_twin(row, _stored)
    if _twin is not None:
        return 0, ("  · message %s already recorded as %s (same source) — nothing further to do"
                   % (mid, _twin))

    if already_locked:
        if not lock_is_held():
            return 1, ("  REFUSED — --already-locked, but NOBODY holds the run lock.\n"
                       "  Take it first (runlock.py --take), or drop the flag.")
    else:
        try:
            take_lock("record.py received %s" % mid, wait=wait)
        except LockError as e:
            return 1, "  REFUSED — %s" % e
    try:
        messages = load("messages")
        if any(m.get("id") == mid for m in messages):
            return 0, "  · message %s already recorded — nothing further to do" % mid
        _twin = _stored_source_twin(row, messages)
        if _twin is not None:
            return 0, ("  · message %s already recorded as %s (same source) — nothing further "
                       "to do" % (mid, _twin))
        refusal = _save_checked(messages + [row], "message")
        if refusal:
            return 1, refusal
    finally:
        if not already_locked:
            release_lock()
    return 0, ("  ✦ message %s recorded — written atomically, validator clean" % mid)


def upgrade_message(message_id, new, already_locked=False, wait=DEFAULT_WAIT):
    """The one in-place change a messages row takes (`mailparts.depth.upgrade`, design 2B.2): row `message_id`, a preview, gets the same
    message's full body and `read_depth: thread`, and nothing else changes. The five checks and the containment rule run on the rows read UNDER
    the lock; a failed one refuses and names itself, and a write that breaks the store is rolled back byte-identical. `new` carries `source`,
    `person_id`, `sent_on` and `body`. Returns `(returncode, message)` like `append_message`."""
    if already_locked:
        if not lock_is_held():
            return 1, "  REFUSED — --already-locked, but NOBODY holds the run lock."
    else:
        try:
            take_lock("record.py received --upgrades %s" % message_id, wait=wait)
        except LockError as e:
            return 1, "  REFUSED — %s" % e
    try:
        rows, why = depth.upgrade(load("messages"), message_id, new)
        if why:
            return 1, "  ⛔ REFUSED — --upgrades %s: %s. Nothing was changed." % (message_id, why)
        refusal = _save_checked(rows, "upgrade")
        if refusal:
            return 1, refusal
    finally:
        if not already_locked:
            release_lock()
    return 0, ("  ✦ message %s upgraded from a preview to the full thread read — body and read_depth replaced, nothing else"
               % message_id)


def upgrade_attachments(message_id, new, saved, already_locked=False, wait=DEFAULT_WAIT):
    """The one other in-place change a messages row takes (`mailparts.attached.upgrade`, dev #1121): row `message_id`'s `not-fetched` attachment entry of the
    same filename becomes the `saved` entry, and nothing else of the row or the store changes. The identity checks run on the rows read UNDER the lock; a
    failed one refuses and names itself, and a write that breaks the store is rolled back byte-identical. Returns `(returncode, message)`."""
    if already_locked:
        if not lock_is_held():
            return 1, "  REFUSED — --already-locked, but NOBODY holds the run lock."
    else:
        try:
            take_lock("record.py received --upgrades %s --attachment" % message_id, wait=wait)
        except LockError as e:
            return 1, "  REFUSED — %s" % e
    try:
        rows, why = attached.upgrade(load("messages"), message_id, new, saved)
        if why:
            return 1, "  ⛔ REFUSED — --upgrades %s --attachment: %s. Nothing was changed." % (message_id, why)
        refusal = _save_checked(rows, "attachment upgrade")
        if refusal:
            return 1, refusal
    finally:
        if not already_locked:
            release_lock()
    return 0, ("  ✦ message %s: %d not-fetched attachment(s) now saved (%s) — only those entries replaced, nothing else"
               % (message_id, len(saved), ", ".join(s["filename"] for s in saved)))
