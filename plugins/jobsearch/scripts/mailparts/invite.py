"""invite: a calendar invite as a `messages` row (jobsearch 0.96.0, dev #1122; design 2B.1).

Before 0.96.0 an invite became only a commitment: `meeting_check.py` reconciled the artifact against `commitments.jsonl` and no run recorded the
mail, so `messages.jsonl` ("every actual communication") lacked it. Now `meeting_check.py` carries each artifact's mailbox uid out and prints one
ready line per artifact (`record_line`), and `record.py received --kind invite --commitment <cid>` records it: the anchor comes from the
commitment (`anchor_of`), and the commitment's own empty `source` is stamped with the mail tag in the same locked write (`needs_stamp`), so the
commitment and the message then name one source. An invite row is excluded from reply-owed by `mailparts.depth.conversation_messages`.

Pure functions: the caller owns every read and write.

Capability module of record.py and meeting_check.py. Python 3.9+, standard library only."""

import email.utils
import shlex


def iso_ts(date_header):
    """`YYYY-MM-DD HH:MM` for a mail `Date:` header (what `received --on` takes), or `<ts>` when the header cannot be read: a placeholder the run
    fills in, never a guess."""
    try:
        return email.utils.parsedate_to_datetime(str(date_header)).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return "<ts>"


def record_line(commitment_id, source, date_header, from_header, subject):
    """The one ready line `meeting_check.py` prints per artifact. `commitment_id` is the matched commitment's id, or None when the run has
    not recorded one yet (the line then names `<cid>` for the run to fill in after it records the commitment). The body is the run's to
    save: `<path>` is a file holding the message text."""
    quoted = [shlex.quote(str(v or "")) for v in (iso_ts(date_header), from_header, subject)]
    quoted[0] = quoted[0] if quoted[0] != "'<ts>'" else "<ts>"
    return "RECORD record.py received --kind invite --commitment %s --source %s --on %s --from %s --subject %s --body-file <path>" % (
        shlex.quote(commitment_id) if commitment_id else "<cid>", shlex.quote(str(source)), quoted[0], quoted[1], quoted[2])


def matched_ids(entries, future, art_tokens):
    """The ids of the commitments an artifact reconciles with: `entries` are `meeting_check.this_week_entries`' per-row items, each `(dates, tokens)`
    carrying the row's id as `.cid`; one matches when its dates share a date with `future` AND its tokens share a counterparty token with
    `art_tokens` (a date alone is not an identity: the rule `classify` applies)."""
    return [e.cid for e in entries if e.cid and e[0] & future and e[1] & art_tokens]


def anchor_of(commitment):
    """`((opp_id, channel_id, person_id), None)` from a commitment row, or `(None, why)` when it carries no anchor. A commitment naming both an
    opportunity and a channel anchors to the opportunity (a message anchors to one thread, never both)."""
    opp_id, channel_id = commitment.get("opp_id") or None, commitment.get("channel_id") or None
    person_id = commitment.get("person_id") or None
    if not (opp_id or channel_id or person_id):
        return None, "commitment %s carries no opp_id, channel_id or person_id, so the invite has nothing to anchor to" % commitment.get("id")
    return (opp_id, None if opp_id else channel_id, person_id), None


def needs_stamp(commitment):
    """True when the commitment's own `source` is empty, so the invite's mail tag should be stamped onto it."""
    return not str(commitment.get("source") or "").strip()
