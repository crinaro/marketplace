"""linkedin_notices: LinkedIn's own notification emails as the FALLBACK signal when the message list was not read (jobsearch 0.97.0, decision 1;
docs/design-jobsearch-0.97.0.md 3.10).

`linkedin_sweep.py inbox` reads LinkedIn's message list by text. When it cannot (`LINKEDIN MESSAGES NOT READ: <reason>`), the person must still
see that someone may have written, and must never read "nothing arrived" out of a gap in the evidence. The evidence is the mail `people_mail.py`
already sweeps: a message from one of `_classes.LINKEDIN_SENDERS` is classed `receipt` (and counted, never stored); this module reads it once more
for the NOTICE it is: `linkedin_notice` returns `{source, on, name, hint}` for such a message, and `people_mail.py` records the list of them under
the `swept` row's `counts.linkedin` (`row_shapes.check_swept_counts`). A sweep that checked and found none records `[]`, so "no notification
arrived" and "no mailbox was swept" are different rows.

`journaling/inbox_read.linkedin_tail(recs, since)` turns those rows into the one tail of the NOT READ line (it lives there, not here: `journaling` may not import `mailparts` without closing a
package cycle). `LINKEDIN_MESSAGE_HINTS` is an English closed table kept in code and recorded as a locale gap (design 3.10); a sender in `LINKEDIN_SENDERS` that is not a message notice (an invitation,
a job alert) is still a notice here, and the tail says how many LinkedIn emails arrived. Pure functions over dicts and strings. Python 3.9+, standard library only."""

from mailparts import _classes as C

NAME_MAX = 60


def linkedin_notice(msg, source, on):
    """`{source, on, name, hint}` when `msg` (`from`, `subject`) is from one of `LINKEDIN_SENDERS`, else None. `hint` is whether the subject holds a
    `LINKEDIN_MESSAGE_HINTS` phrase; `name` is the subject's text before that phrase (the sender's display name as LinkedIn writes it), or None when
    no phrase matched, nothing precedes it or what precedes it is not a name (longer than `NAME_MAX` characters). `on` is `YYYY-MM-DD HH:MM`."""
    if C.address_of(msg.get("from")) not in C.LINKEDIN_SENDERS:
        return None
    subject = str(msg.get("subject") or "")
    low = subject.lower()
    at = [low.find(h) for h in C.LINKEDIN_MESSAGE_HINTS if h in low]
    name = subject[:min(at)].strip(" -:,·") if at else ""
    return {"source": source, "on": on, "name": name if name and len(name) <= NAME_MAX else None, "hint": bool(at)}
