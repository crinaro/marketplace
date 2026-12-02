"""ids: id minting: an application's `<opp_id>-aN`, a cover letter's `<opp_id>-clN`, a touch's `<person_id>-tN`,
and a message id deterministic over its own inputs (an outbound's `out-<sha1>` or `msg-record-...-<sha1>`, an inbound's
`in-<sha1>`).

Capability module of record.py (an entry point over `recording/`)."""

import hashlib
from validation.source_tags import is_mail_tag, normalize_source_tag


def _sha1(text, n):
    return hashlib.sha1(str(text).encode("utf-8")).hexdigest()[:n]


def mint_app_id(rid, existing):
    """`<opp_id>-aN`, N one past the highest suffix already minted for this opp_id (0.41.0;
    ADR-031 B2 re-pointed this at the top-level `applications` store's own `id` field — was
    `app_id` on a nested `applications[]` row, same VALUE format, "promotion changes only the
    lookup").

    ⭐ THE READER'S TARGET MUST EXIST. Every applications row gets its handle AT WRITE TIME, so
    a trigger (outreach[].trigger_ref, asks.trigger_ref) and every later reader resolve a key
    this API guarantees rather than a date somebody remembered — two applications on one day
    share a date and nothing else. Past-the-max, never count-plus-one: a row removed from the
    middle must not free its number for reuse, or an old trigger naming it would silently move
    to a different application. `existing` is every row this rid's ids could collide with —
    the caller filters to the SAME opp_id when it matters (this function itself does not,
    since the `<opp_id>-a` prefix already scopes the match)."""
    prefix = "%s-a" % rid
    n = 0
    for a in existing or []:
        aid = a.get("id") if isinstance(a, dict) else None
        if isinstance(aid, str) and aid.startswith(prefix) and aid[len(prefix):].isdigit():
            n = max(n, int(aid[len(prefix):]))
    return "%s%d" % (prefix, n + 1)


def mint_cover_letter_id(opp_id, existing):
    """`<opp_id>-clN`, N one past the highest suffix already minted for this opp_id (dev #764 /
    public #162). The same past-the-max, never count-plus-one rule as `mint_app_id`, for the same
    reason: a removed letter must not free its number for a later `cover_letter_id` reference to
    collide into. A letter is written for a role, so it is owned by the OPPORTUNITY, like an
    application. `existing` is every row whose ids could collide; the `<opp_id>-cl` prefix scopes
    the match, and a suffix that is not all digits (`<opp_id>-cl2-cl1`) is not a mint of this id."""
    prefix = "%s-cl" % opp_id
    n = 0
    for c in existing or []:
        cid = c.get("id") if isinstance(c, dict) else None
        if isinstance(cid, str) and cid.startswith(prefix) and cid[len(prefix):].isdigit():
            n = max(n, int(cid[len(prefix):]))
    return "%s%d" % (prefix, n + 1)


def mint_touch_id(person_id, existing):
    """`<person_id>-tN`, N one past the highest suffix already minted FOR THIS PERSON — ADR-031
    B3's own id scheme (design §1: 'id (= <person_id>-tN, minted by record.py)'). A touch is
    owned by the PERSON, not the opportunity — the one deliberate difference from
    `mint_app_id`'s `<opp_id>-aN`, which owns by the opportunity because an application is
    containment (design §1). `existing` is every row this person_id's ids could collide with —
    same past-the-max, never count-plus-one rule as `mint_app_id`, for the same reason: a
    removed touch must not free its number for a later trigger_ref/message_ref to collide
    into."""
    prefix = "%s-t" % person_id
    n = 0
    for t in existing or []:
        tid = t.get("id") if isinstance(t, dict) else None
        if isinstance(tid, str) and tid.startswith(prefix) and tid[len(prefix):].isdigit():
            n = max(n, int(tid[len(prefix):]))
    return "%s%d" % (prefix, n + 1)


def mint_message_id(anchor_id, person_id, date):
    """Deterministic id for a message THIS API creates (`touched`/`answered`, §15.3) — the
    SAME inputs always mint the SAME id, which is what makes the two-append write
    'idempotent by id' (§15.3 point 2): a re-run after a crash between the message append and
    the outreach append finds the message already there (by this id) and completes only the
    missing half, rather than writing a duplicate. Not a collision-proof id in general (two
    touches to the same person on the same day via different media share one id) — an
    accepted, stated trade-off, the same shape `mint_app_id`'s own docstring accepts for
    same-day applications sharing a date."""
    return "msg-record-%s-%s-%s" % (anchor_id or "none", person_id or "none", date)


def mint_outbound_id(anchor_id, person_id, date, source=None, answers=None, medium=None):
    """The id of an OUTBOUND message row (jobsearch 0.96.0, dev #1123; design 2A.1): one message, one id, whoever writes it.

    With a mail-tag `source` (`gmail|mail|ats:<account>:<uid>`) it is `out-<sha1(normalized source)[:12]>`, the outbound twin of
    `received`'s `in-<...>`: the same mailbox message mints the same id from `answered`, `touched` and `reconcile.py --harvest`.
    With any other source (a LinkedIn thread URL, `record.py answered`, none) it is `mint_message_id(...)` plus
    `-<sha1(answers or medium)[:6]>`, so two replies to two different inbounds on one day are two rows, where
    `(anchor, person, date)` alone gave both the same id and swallowed the second. Ids already stored keep their value (ids are
    opaque, dev #704 R1): nothing here re-mints one."""
    if is_mail_tag(source):
        return "out-%s" % _sha1(normalize_source_tag(source), 12)
    return "%s-%s" % (mint_message_id(anchor_id, person_id, date), _sha1(answers or medium or "", 6))


def mint_inbound_id(source, on_date, body, person_only):
    """The id of an INBOUND message `received` writes (`in-<sha1(seed)[:12]>`; dev #686 P3, and R4 of 0.96.0, the dev #1114 / #1123 class).

    A person-anchored inbound's seed is `<source>|<on>`. A role- or channel-anchored one with a mail-tag `source` keeps the bare
    source (one mailbox uid is one message, and `reconcile.py --ats` predicts that id). A role- or channel-anchored one with any
    OTHER source is a LinkedIn thread URL, which repeats across the messages of one thread, so its seed adds the message's
    `sent_on` and a short body hash: two messages of one thread on one role are two rows, not one swallowed as "already recorded"."""
    if person_only:
        seed = "%s|%s" % (source, on_date)
    elif is_mail_tag(source):
        seed = source
    else:
        seed = "%s|%s|%s" % (source, on_date, _sha1(body, 8))
    return "in-%s" % _sha1(seed, 12)
