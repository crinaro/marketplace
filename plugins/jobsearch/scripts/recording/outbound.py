"""outbound: the ONE writer of an outbound `messages` row (jobsearch 0.96.0, dev #1123 and dev #1119; design 2A.1, 2A.2).

Before 0.96.0 three writers wrote an outbound row and none of them was the inbound writer: `answered` and `touched` wrote a placeholder body
under the literal source `record.py answered` / `record.py touched` and an id minted from `(anchor, person, date)`, so a second reply the same day
was swallowed as "already recorded"; `reconcile.py --harvest` wrote real rows with `answers: null`; none resolved an ask. Now each calls
`record_outbound(row, ...)`, which

  1. gives the row its id (`ids.mint_outbound_id`) when it has none;
  2. runs the dedupe checks in this order, and the FIRST that matches makes the call a no-op that names the stored row: (a) the id; (b) the
     normalized mail-tag source (the `append_message` rule); (c) `answers`, ONLY in this narrow form: a stored outbound with the same non-null
     `answers` and the same `sent_on` date where at least one of the two rows has no mail-tag source (a placeholder, or a LinkedIn thread URL).
     Two rows that each carry a mail tag, and differ, are always two messages; two rows on different dates are always two messages. `answers`
     alone never dedupes: that was the 1123 bug under another key;
  3. writes the row through `messages.append_message` (lock, validator, byte-identical rollback);
  4. under the same lock hold, after a clean write, resolves the asks the inbound it answers triggered (`resolves.resolve_reply_asks`, dev #1119)
     and runs the caller's `after` (the touch propagation, `touched._propagate_touch`).

`harvest_write` is `reconcile.py --harvest`'s one call: an inbound row goes through `append_message` as before, an outbound one through
`record_outbound` with `answers` set by `resolve_answers` (the single stored inbound on the same thread, not an invite, dated before it and not
yet answered; zero or several candidates mean `answers: null`, never a guess). A harvested message whose same-day placeholder already stands is a
counted no-op, never a second row for one message; the placeholder is not upgraded in place.

Capability module of record.py and reconcile.py (an entry point over `recording/`)."""

from mailparts import depth
from recording.ids import mint_outbound_id
from recording.messages import append_message
from recording.resolves import resolve_reply_asks
from recording.store_files import DEFAULT_WAIT, LockError, load, lock_is_held, release_lock, take_lock
from validation.source_tags import is_mail_tag, normalize_source_tag

ADDED, PLACEHOLDER, REFUSED = "added", "placeholder", "refused"


def _day(sent_on):
    return str(sent_on or "")[:10]


def row_id(row):
    """The id `row` is recorded under: its own, else the outbound mint over its fields."""
    return row.get("id") or mint_outbound_id(row.get("opp_id") or row.get("channel_id"), row.get("person_id"), _day(row.get("sent_on")),
                                             row.get("source"), row.get("answers"), row.get("medium"))


def stored_twin(row, stored):
    """`(stored row, why)` for the first stored message that makes writing `row` a no-op, `why` one of `id`, `source`, `answers` (the order of the
    module docstring); `(None, None)` when none does."""
    rid = row_id(row)
    for m in stored:
        if m.get("id") == rid:
            return m, "id"
    if is_mail_tag(row.get("source")):
        key = normalize_source_tag(row["source"])
        for m in stored:
            if is_mail_tag(m.get("source")) and normalize_source_tag(m.get("source")) == key:
                return m, "source"
    if row.get("answers"):
        for m in stored:
            if (m.get("direction") == "outbound" and m.get("answers") == row["answers"] and _day(m.get("sent_on")) == _day(row.get("sent_on"))
                    and not (is_mail_tag(m.get("source")) and is_mail_tag(row.get("source")))):
                return m, "answers"
    return None, None


def twin_line(twin, why, rid):
    """The no-op line naming the stored row (`why` as `stored_twin` returns it)."""
    if why == "id":
        return "  · message %s already recorded — nothing further to do" % rid
    return "  · message %s already recorded as %s (%s) — nothing further to do" % (
        rid, twin.get("id"), "same source" if why == "source" else "the same reply to the same inbound that day")


def record_outbound(row, already_locked=False, wait=DEFAULT_WAIT, after=None):
    """Record the outbound `row` (a full messages dict, `id` optional) as the module docstring says. `after`, when given, is called under the lock
    once the row has landed clean and returns printable lines (the touch propagation). Returns `(returncode, lines)`: 0 with the row landed or
    already there, 1 refused or rolled back."""
    row = dict(row, id=row_id(row))
    if already_locked:
        if not lock_is_held():
            return 1, ["  REFUSED — --already-locked, but NOBODY holds the run lock.", "  Take it first (runlock.py --take), or drop the flag."]
    else:
        try:
            take_lock("record.py outbound %s" % row["id"], wait=wait)
        except LockError as e:
            return 1, ["  REFUSED — %s" % e]
    try:
        twin, why = stored_twin(row, load("messages"))
        if twin is not None:
            return 0, [twin_line(twin, why, row["id"])]
        rc, text = append_message(row, already_locked=True, wait=wait)
        lines = [text]
        if rc != 0:
            return rc, lines
        for aid, title in resolve_reply_asks(row.get("answers"), row.get("sent_on"), row.get("source")):
            lines.append("  ✦ ask %s resolved (the reply it was waiting on is recorded): %s" % (aid, title))
        if after is not None:
            lines.extend(after())
        return 0, lines
    finally:
        if not already_locked:
            release_lock()


def _before(inbound_on, outbound_on):
    """True when the inbound was sent before the outbound: by the full timestamp when both carry a time, else by date (a same-day reply counts)."""
    a, b = str(inbound_on or "").replace("T", " "), str(outbound_on or "").replace("T", " ")
    return a < b if min(len(a), len(b)) > 10 else _day(a) <= _day(b)


def landed(lines):
    """True when `record_outbound`'s `lines` say the row was WRITTEN now (not a no-op that named a stored row)."""
    return bool(lines) and lines[0].lstrip().startswith("✦")


def resolve_answers(stored, row):
    """`(inbound id | None, note | None)`: the ONE stored inbound `row` (an outbound) answers. A candidate is an inbound on the same
    `(opp_id, channel_id, person_id)`, not `kind: invite`, dated before `row`, and not yet answered: no stored outbound answers it, except a
    same-day placeholder (no mail tag), which `stored_twin` then reports. Zero or several candidates mean `None` with a note saying which."""
    taken = {m["answers"] for m in stored if m.get("direction") == "outbound" and m.get("answers")
             and (is_mail_tag(m.get("source")) or _day(m.get("sent_on")) != _day(row.get("sent_on")))}
    cands = [m for m in depth.conversation_messages(stored)
             if m.get("direction") == "inbound" and m.get("id") not in taken and _before(m.get("sent_on"), row.get("sent_on"))
             and all(m.get(k) == row.get(k) for k in ("opp_id", "channel_id", "person_id"))]
    if len(cands) == 1:
        return cands[0]["id"], None
    return None, "answers left null: %d unanswered inbound message(s) on this thread before it, so the reply is not tied to one" % len(cands)


def harvest_write(row, already_locked):
    """`reconcile.py --harvest`'s one write: `(status, text)`. Status `added` (the text is a note to print, `""` when there is none: an outbound
    row's `answers` left null because the thread names no single unanswered inbound), `placeholder` (a same-day placeholder already records this
    reply: a counted no-op, the text is the stored id) or `refused` (the text is why). An outbound row gets its `answers` from `resolve_answers`."""
    if row.get("direction") != "outbound":
        rc, text = append_message(row, already_locked=already_locked)
        return (ADDED, "") if rc == 0 else (REFUSED, text)
    stored = load("messages")
    answers, note = resolve_answers(stored, row)
    row = dict(row, answers=answers, id=None)
    twin, why = stored_twin(dict(row, id=row_id(row)), stored)
    if why == "answers":
        return PLACEHOLDER, twin.get("id")
    rc, lines = record_outbound(row, already_locked=already_locked)
    return (ADDED, note or "") if rc == 0 else (REFUSED, "\n".join(lines))
