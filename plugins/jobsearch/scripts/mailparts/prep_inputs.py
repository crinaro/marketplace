"""prep_inputs: what a call's prep reads from the mail around it (jobsearch 0.96.0, dev #1121; design 2B.3).

`conversations.py`'s report lists, per call, the attachments on the counterparty's inbound messages from the last 30 days: the documents sent
ahead of the call (a position description, an agenda). A message is the counterparty's for a call when it shares one of the commitment's
anchors (`opp_id`, `channel_id`, `person_id`). The call-prep skill reads each `saved` path with Read and cites it in the note. A `not-fetched`
one is an attachment the run saw and did not fetch: the call is `owed-partial` until that is dealt with, and the reason names it. A
`not-fetchable` one is listed (the connector has no attachment-read tool) and does not hold the call.

Pure functions over rows: nothing is read from disk here.

Capability module of conversations.py. Python 3.9+, standard library only."""

import datetime

from _message_vocab import ATTACHMENT_STATES

_SAVED, NOT_FETCHED, NOT_FETCHABLE = ATTACHMENT_STATES
WINDOW_DAYS = 30


def _day(value):
    try:
        return datetime.date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def _anchored(message, commitment):
    """True when `message` shares a non-null anchor with `commitment`."""
    return any(commitment.get(k) and message.get(k) == commitment.get(k) for k in ("opp_id", "channel_id", "person_id"))


def attachments_for(messages, commitment, today, days=WINDOW_DAYS):
    """The attachments of the counterparty's inbound `messages` anchored to `commitment` and sent in the `days` before `today`, oldest first:
    `{message_id, sent_on, filename, content_type, state, path}`. A message with no `attachments` (every pre-0.96.0 row) contributes nothing."""
    start = today - datetime.timedelta(days=days)
    out = []
    for m in messages:
        sent = _day(m.get("sent_on"))
        if m.get("direction") != "inbound" or not isinstance(m.get("attachments"), list) or sent is None or not start <= sent <= today:
            continue
        if not _anchored(m, commitment):
            continue
        for a in m["attachments"]:
            if isinstance(a, dict):
                out.append({"message_id": m.get("id"), "sent_on": str(m.get("sent_on")), "filename": a.get("filename"),
                            "content_type": a.get("content_type"), "state": a.get("state"), "path": a.get("path")})
    return sorted(out, key=lambda a: (a["sent_on"], str(a["filename"])))


def unfetched(attachments):
    """The `not-fetched` entries of `attachments`: the ones that hold a call `owed-partial`."""
    return [a for a in attachments if a.get("state") == NOT_FETCHED]


def unfetched_reason(attachments):
    """The sentence naming what holds the call, or None when nothing does."""
    held = unfetched(attachments)
    if not held:
        return None
    return ("PREP OWED (partial) — %d attachment(s) were seen and not fetched: %s; fetch and read them, then finish the prep in place"
            % (len(held), ", ".join("%s (message %s)" % (a["filename"], a["message_id"]) for a in held)))
