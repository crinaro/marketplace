"""The mail source-tag grammar and its pure helpers: the ONE normalizer every "do I already hold this message" check compares.

Core file (standard library only), so a reader that must not join the validator's import cycle (`watch.py`, `inbox.py`,
`meeting_check.py`, `mailparts/`) reads the grammar here. `validation/source_tags.py` re-exports every name below
unchanged, so `validate_data.normalize_source_tag` and `source_tags.normalize_source_tag` stay the same function.
jobsearch 0.96.0: moved unedited out of `validation/source_tags.py` (G6: `validation/` had four top-level importers)."""

import re


# ── dev #704 / public #154 -- the mail source tag: ONE grammar, ONE normalizer ───────────────
# `mail_client.Mailbox.search()` used to hand callers `bytes` uids, and every `"%s:%s:%s"` that
# built a source tag wrote the bytes' REPR -- `gmail:acct:b'101'` -- beside the clean
# `gmail:acct:101` the same message gets on a later run. The two keys name one message, so a
# "do I already hold this?" check that compared them raw said no and wrote a duplicate.
#
# The grammar below is also DECLARED in docs/data_model.json (`source_tag`), which the validator's
# V1 rule reads; a test pins the two to each other so they cannot drift.
SOURCE_TAG_PATTERN = r"^(gmail|mail|ats):[^:]+:\d+$"          # the clean shape (anchored)
SOURCE_TAG_PREFIX = r"^(gmail|mail|ats):"                      # "this value IS a mail tag"
# The repr of a bytes uid INSIDE a mail tag. Deliberately the TAG, not the bare `b'123'`: a message
# id minted before 0.66.0 may end in the repr (`<opp>-<person>-b'101'`), and the owner's id policy
# (dev #704 R1) is that ids are OPAQUE -- they keep their value, nothing is re-minted -- so a bare
# match would hold every such profile red after the migration that repaired it.
SOURCE_TAG_WRAPPED = r"(?:gmail|mail|ats):[^:\s|]+:b'\d+'"
SOURCE_TAG_PREFIXES = ("gmail", "mail", "ats")
# A tag inside FREE TEXT (an ask's `note`): the account is any run of non-space, non-`:`, non-`|`.
TAG_TOKEN_RE = re.compile(r"(?<!\w)(?:gmail|mail|ats):[^:\s|]+:(?:b'\d+'|\d+)")
_WRAPPED_UID_RE = re.compile(r"^b'(\d+)'$")
_TAG_RES = {}


def normalize_uid(uid):
    """A bare uid, with a `b'123'` wrapper stripped. Anything else is returned unchanged."""
    if isinstance(uid, str):
        m = _WRAPPED_UID_RE.match(uid)
        if m:
            return m.group(1)
    return uid


def normalize_source_tag(s, prefixes=SOURCE_TAG_PREFIXES):
    """The ONE key every "do I already hold this message" check compares (D1): a value of the
    shape `<tag>:<account>:<uid>` where `<uid>` is digits or the wrapped `b'<digits>'` is returned
    as `<tag>:<account>:<digits>`; ANY other value is returned unchanged (a LinkedIn thread URL,
    `record.py touched`, a path), so the function is safe to call on every `source`.

    `prefixes` widens the tag word for a caller whose keys carry another (`watch.py` queues
    `alert:`/`meet:`/`reply:` keys in `data/inbox.jsonl`); the default is the three mail tags."""
    if not isinstance(s, str):
        return s
    rx = _TAG_RES.get(prefixes)
    if rx is None:
        rx = _TAG_RES[prefixes] = re.compile(
            r"^(%s):([^:]+):(?:b'(\d+)'|(\d+))$" % "|".join(re.escape(p) for p in prefixes))
    m = rx.match(s)
    if not m:
        return s
    return "%s:%s:%s" % (m.group(1), m.group(2), m.group(3) or m.group(4))


def is_mail_tag(s):
    """True when `s` claims to be a mail source tag (clean OR wrapped) -- the gate that keeps a
    LinkedIn thread URL or `record.py touched` out of any source comparison."""
    return isinstance(s, str) and re.match(SOURCE_TAG_PREFIX, s) is not None


def mail_key_uid(key, prefixes=SOURCE_TAG_PREFIXES):
    """`(account, uid)` of a `<tag>:<account>:<uid>` key whose tag word is one of `prefixes` (a wrapped uid is normalized first), else None.
    jobsearch 0.96.0, dev #1114 (a): a watch key is `reply:<account>:<uid>` while the stored source is `gmail:<account>:<uid>`: different tag
    words name ONE message, so "do I already hold it?" compares `(account, uid)` and never the whole tag."""
    if not isinstance(key, str):
        return None
    m = re.match(r"^(?:%s):([^:]+):(\d+)$" % "|".join(re.escape(p) for p in prefixes), normalize_source_tag(key, prefixes=prefixes))
    return (m.group(1), m.group(2)) if m else None


def held_mail_uids(messages):
    """`{(account, uid)}` of every stored message whose `source` is a mail tag, under ANY tag word (`gmail`, `mail`, `ats`), an invite row included:
    the messages the store already holds, for the readers that must not queue a finding about one of them (`watch.py`, `inbox.py`)."""
    return {u for u in (mail_key_uid(m.get("source")) for m in messages if isinstance(m, dict)) if u}


def tags_in_text(text):
    """The set of NORMALIZED mail tags found in free text (an ask's `note`)."""
    if not isinstance(text, str):
        return set()
    return {normalize_source_tag(t) for t in TAG_TOKEN_RE.findall(text)}
