"""depth: how much of a message a run read (`read_depth`), and the readers' view of the conversation (jobsearch 0.96.0, dev #1114 (b) and
dev #1122; design 2B.1, 2B.2).

  `conversation_messages(rows)`  the rows a reply-owed reader looks at: every row but a `kind: invite` one. An invite is a communication
                                 (re-verification by source, the held-uid check) and not a person waiting for an answer (dev #1122).
  `candidates`, `upgrade`        the ONE in-place change a messages row ever takes (OURS, a stated exception to "messages is append-only",
                                 design 15.3): a LinkedIn reply recorded from the inbox preview (`read_depth: preview`) is replaced by the
                                 same message read in full (`thread`). The identity of a preview row is its stored message `id`, named
                                 explicitly by the caller, never `(source, person, date)`: a thread URL repeats across the messages of one
                                 thread, so two same-day previews from one person share all three. `upgrade` proceeds only when exactly one
                                 stored row has that id AND that row is an inbound `preview` of the same person, normalized source and date
                                 AND the new body contains the preview's text; it replaces `body` and `read_depth` and nothing else. Any
                                 failed check refuses and names itself, and nothing is rewritten.

Pure functions over rows: the caller owns the lock, the write and the rollback (`recording/messages.py`).

Capability module of record.py and your_move.py. Python 3.9+, standard library only."""

from _mailtag import normalize_source_tag
from _message_vocab import MESSAGE_KINDS, READ_DEPTHS

INVITE = MESSAGE_KINDS[0]
PREVIEW, THREAD = READ_DEPTHS
ELLIPSES = ("…", "...")


def conversation_messages(rows):
    """`rows` without the `kind: invite` ones: the messages a person could be waiting on an answer to."""
    return [m for m in rows if m.get("kind") != INVITE]


def _day(sent_on):
    return str(sent_on or "")[:10]


def preview_text(body):
    """A preview's own text: whitespace folded to single spaces, a trailing `...` or `…` stripped (the inbox excerpt's cut)."""
    text = " ".join(str(body or "").split())
    for mark in ELLIPSES:
        if text.endswith(mark):
            return text[:-len(mark)].rstrip()
    return text


def contains_preview(new_body, preview_body):
    """True when the full read `new_body` holds the text of the stored `preview_body` (whitespace-folded). An empty preview matches nothing."""
    needle = preview_text(preview_body)
    return bool(needle) and needle in " ".join(str(new_body or "").split())


def candidates(rows, source, person_id, sent_on):
    """The stored inbound `preview` rows that share `source` (normalized), `person_id` and the `sent_on` date: the rows a `thread` read of
    the same thread MIGHT complete. A candidate is a question to the caller, never a match."""
    key = normalize_source_tag(source)
    return [m for m in rows if m.get("direction") == "inbound" and m.get("read_depth") == PREVIEW
            and normalize_source_tag(m.get("source")) == key and m.get("person_id") == person_id
            and _day(m.get("sent_on")) == _day(sent_on)]


def candidate_lines(cands):
    """The printable list of `candidates` with the two commands that settle it (nothing was appended)."""
    lines = ["  %d stored preview row(s) share this source, person and date; nothing was appended:" % len(cands)]
    for m in cands:
        lines.append("    %s  %s  %s" % (m.get("id"), m.get("sent_on"), " ".join(str(m.get("body") or "").split())[:80]))
    lines.append("  the SAME message, read in full:  record.py received ... --read-depth thread --upgrades <id>")
    lines.append("  a DIFFERENT message:             record.py received ... --read-depth thread --distinct")
    return lines


def upgrade_refusal(rows, message_id, new):
    """The sentence naming the first check that fails for upgrading row `message_id` to the read `new` (a dict carrying `source`,
    `person_id`, `sent_on`, `body`), or None when every check passes."""
    found = [m for m in rows if m.get("id") == message_id]
    if len(found) != 1:
        return ("%d stored rows have id %r; an upgrade needs exactly one" % (len(found), message_id))
    old = found[0]
    if old.get("direction") != "inbound":
        return "row %s is not an inbound message (direction=%r)" % (message_id, old.get("direction"))
    if old.get("read_depth") != PREVIEW:
        return "row %s is not a preview (read_depth=%r): only a preview is ever replaced" % (message_id, old.get("read_depth"))
    if old.get("person_id") != new.get("person_id"):
        return "row %s is from person %r, not %r" % (message_id, old.get("person_id"), new.get("person_id"))
    if normalize_source_tag(old.get("source")) != normalize_source_tag(new.get("source")):
        return "row %s has source %r, not %r" % (message_id, old.get("source"), new.get("source"))
    if _day(old.get("sent_on")) != _day(new.get("sent_on")):
        return "row %s is dated %s, not %s" % (message_id, _day(old.get("sent_on")), _day(new.get("sent_on")))
    if not contains_preview(new.get("body"), old.get("body")):
        return ("the new body does not contain row %s's preview text: a preview is an excerpt of the message, so a read that lacks it "
                "is another message (use --distinct)" % message_id)
    return None


def upgrade(rows, message_id, new):
    """`(new rows, None)` with row `message_id`'s `body` and `read_depth` replaced by `new`'s (`thread`), or `(None, refusal)` when any
    check of `upgrade_refusal` fails. Every other row, and every other field of that row, is returned unchanged."""
    why = upgrade_refusal(rows, message_id, new)
    if why:
        return None, why
    return [dict(m, body=new["body"], read_depth=THREAD) if m.get("id") == message_id else m for m in rows], None
