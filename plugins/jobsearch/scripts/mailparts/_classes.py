"""_classes: the ONE predicate set that says what a mail message is (jobsearch 0.97.0, dev 1135 and dev 1140; docs/design-jobsearch-0.97.0.md 3.7).

Before 0.97.0 three places each decided "is this a person?": `reconcile --harvest` read a display-name surname out of the From header
(dev 1140: an automated acknowledgement sent under a recruiter's display name was stored as that person's reply), the model's own judgement
did the rest (dev 1135: a person's reply from the employer's domain was lost), and `reconcile.is_automated_sender` answered a third question
for the ATS sweep and the mailbox probe. Now there is one set, here, and `people_mail.py`, `reconcile.py --harvest`, `brief.py` and
`reach/follow_rows.py` all ask it. Contract rule 20: no second sender list. The ATS half, the LinkedIn senders and `derived_sender_domains`
MOVED here from `reconcile.py` unedited, and `reconcile` re-exports them under their old names.

CLASSES, first match wins (`classify`): `receipt` (an automated sender or an automated message), `alert` (a job-alert digest from a channel's
`alert_sender`), `meeting` (a calendar artifact), `human` (a single mailbox that is not the candidate's own), `other` (anything left).
THE DISPLAY NAME IS NEVER READ: only the address, the subject, the body and the `Auto-Submitted` header (RFC 3834: any value but `no` marks a
machine-originated message) decide. `receipt_signals` returns WHICH tests fired, because the four cells of design 3.7 turn on it: a relay
domain alone is overridden by a thread join, a no-reply local part, a status phrase or an `Auto-Submitted` header never is.

Two closed tables are recorded locale gaps (design 13, surfaces 5): `CONSUMER_MAIL_DOMAINS` (a domain no company owns, so never a join key) and
the English subject patterns of `MEETING_SUBJECT_RE`. `JOINS` is a closed table, so a later join is one more row: `cold` (design 14.1, dev #1143 (Q4)) is the
fourth, and it is not a join at all but the NAME of the one reason an unjoined stranger's message is stored: `is_job_related` marks it job-related (recruiter context only: a phrase of
`RECRUITER_PHRASES` or a link to a `JOB_HOSTS` host; no single word counts) and no bulk signal (`has_bulk_signal`) is present. `RECRUITER_PHRASES` is the third closed English table and a
recorded locale gap.

Pure functions over strings and dicts: no I/O, no mailbox. Capability module of people_mail.py, mailparts/human.py and reconcile.py. Python 3.9+,
standard library only."""

import re
from email.utils import getaddresses, parseaddr
from urllib.parse import urlsplit

# LinkedIn's own notification senders. This is what makes LinkedIn state reconcilable from the mailbox rather than requiring a browser session.
LINKEDIN_SENDERS = ("messaging-digest-noreply@linkedin.com", "invitations-noreply@linkedin.com",
                    "inmail-hit-reply@linkedin.com", "notifications-noreply@linkedin.com",
                    "member@linkedin.com", "jobs-noreply@linkedin.com")
# What a LinkedIn message notification subject says. MOVED here from `reconcile.py` (0.97.0, B10): `human.linkedin_notice` and `reconcile --harvest` read the one table. An ENGLISH closed
# table, recorded as a locale gap (design 3.10): a non-English LinkedIn locale matches none of it, and the NOT READ line says so ("none matched a known pattern").
LINKEDIN_MESSAGE_HINTS = ("just messaged you", "sent you a message", "sent you an inmail", "you have a new message")
NO_REPLY_PARTS = ("noreply", "no-reply")

# A domain no company owns: a person at one of these is a person, never evidence of an employer. Refused as a company-domain join key. The
# regional providers are 13 surfaces 5's list; the table is closed and a locale gap (a provider not named here is treated as a company).
CONSUMER_MAIL_DOMAINS = frozenset((
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com", "icloud.com", "me.com",
    "aol.com", "proton.me", "protonmail.com", "gmx.com",
    "gmx.de", "gmx.net", "web.de", "t-online.de", "yahoo.co.uk", "yahoo.fr", "yahoo.co.jp", "mail.ru", "yandex.ru", "qq.com",
    "163.com", "naver.com", "orange.fr", "libero.it"))

# The personal-Outlook domains are NOT listed here: `mail_connectors.PERSONAL_OUTLOOK_DOMAINS` is the one table (dev 801), read by `human.not_swept_reason`.

CLASSES = ("receipt", "alert", "meeting", "human", "other")
RECEIPT, ALERT, MEETING, HUMAN, OTHER = CLASSES
# The tests a receipt can fire on. `relay` is the only one a thread join overrides.
RELAY, LINKEDIN, NOREPLY, PHRASE, AUTO = "relay", "linkedin", "noreply", "phrase", "auto"
# The closed table of joins (design 4.3) and the one `sender_class` value.
JOINS = ("address", "thread", "company-domain", "cold")
COLD = JOINS[3]
UNVERIFIED = "unverified"

# The closed tables of cold job mail (design 14.1, dev #1143 (Q4); tightened by dev #1143 review item 2, then by second review item 2, ruling "precision over recall"). A message
# from a stranger is job mail ONLY WITH RECRUITER CONTEXT. Its subject plus the first `JOB_SCAN_CHARS` characters of its plain-text body (one text) holds one of:
#   * a PHRASE about a role offered to the reader (`RECRUITER_PHRASES`: "a role that fits your background", "the position we discussed", "job description", "open position at"), as WHOLE
#     WORDS, case-insensitively, any run of white space (a line break) between its words; the table is closed, so a plural or a longer word is a miss, never a guess; or
#   * a LINK to an applicant-tracking or job host (`JOB_HOSTS`): an http(s) URL whose host is the entry's host or a subdomain of it, and, when the entry names a path
#     (`linkedin.com/jobs`), whose path is that path or sits under it.
# NOTHING ELSE counts. `interview`, `hiring`, `candidate`, `CV`, `opportunity`, `recruiter`, `role`, `position`, `opening`, `job`, `req` and "the resume" are ordinary words in personal
# mail ("Great job on the marathon!", "Interview with grandma tomorrow", "We are hiring a babysitter", "Is the CV joint for my car still available?"), so none of them counts, alone or in
# pairs. A stranger's message with none of the above is COUNTED on the sweep line and NEVER STORED: the cost, stated, is a recruiter's one-line mail with no role phrase and no posting
# link ("Are you open to a chat?"), which goes uncounted as job mail. ENGLISH ONLY, recorded as a LOCALE GAP like the two domain tables; a link inside a tracking redirect
# (`https://click.example/?u=<posting>`) or written without a scheme is not seen, a recorded gap. Nothing else decides this: not the sender's domain (a recruiter writes from a
# personal address), not the display name.
# `JOB_HOSTS` is a literal table, not an import: this module is core (G5) and the engine's own vendor-host table is `ats_slug.VENDOR_HOSTS` (contract rule 20, no second list), so
# `tests/mailparts/test__classes.py` fails when a host there is not covered here. The entries `ats_slug` does not know (icims, jobvite, bamboohr, linkedin, indeed) are job
# hosts the engine reads mail from but never polls.
RECRUITER_PHRASES = ("role that fits your", "role that matches your", "position that fits your", "position that matches your", "role we discussed", "position we discussed",
                     "job description", "open position at", "open role at", "role at our client", "position at our client")
JOB_HOSTS = ("greenhouse.io", "lever.co", "ashbyhq.com", "myworkdayjobs.com", "smartrecruiters.com", "workable.com", "icims.com", "jobvite.com", "bamboohr.com/careers",
             "linkedin.com/jobs", "linkedin.com/comm/jobs", "indeed.com")
JOB_SCAN_CHARS = 2000
# Two literal patterns, written out, so importing this module runs no code (G3); `tests/mailparts/test__classes.py` proves the first is exactly its table (every entry matches, nothing
# else is in it). A phrase's spaces are `\s+` here. The second finds a link; `_job_link` judges its host and path.
_PHRASE_RE = re.compile(r"(?<!\w)(?:role\s+that\s+fits\s+your|role\s+that\s+matches\s+your|position\s+that\s+fits\s+your|position\s+that\s+matches\s+your|role\s+we\s+discussed|position\s+we\s+discussed|job\s+description|open\s+position\s+at|open\s+role\s+at|role\s+at\s+our\s+client|position\s+at\s+our\s+client)(?!\w)", re.I)
_URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]]+", re.I)
# The two headers a mailing list or a bulk sender sets (RFC 2369 `List-Unsubscribe`; the de-facto `Precedence: bulk|list`).
BULK_PRECEDENCE = ("bulk", "list")

MEETING_SENDERS = ("calendar-notification@google.com",)
MEETING_SUBJECT_RE = re.compile(
    r"^\s*(updated invitation|invitation|accepted|declined|tentatively accepted|canceled event|cancelled event)\s*:", re.I)
_PREFIX_RE = re.compile(r"^\s*((re|fwd?|aw|sv|vs)\s*:\s*)+", re.I)

class Ctx(object):
    """What a classification needs besides the message: `configured` (`ats.receipt_sender_domains`), `derived` (the From domains of stored rows
    that resolve an application), `phrases` (every `ats.status_phrases` phrase, lowercased), `alert_senders` (the channels' `alert_sender` query
    fragments) and `own` (the candidate's own addresses, lowercased)."""

    def __init__(self, configured=(), derived=(), phrases=(), alert_senders=(), own=()):
        self.configured, self.derived, self.phrases = list(configured), list(derived), tuple(phrases)
        self.alert_senders, self.own = list(alert_senders), frozenset(str(a).lower() for a in own)


def identify_sender_class(from_domain, configured_domains, derived_domains):
    """§3.1 — is `from_domain` candidate ATS mail? Leg 1: `configured_domains`
    (`ats.receipt_sender_domains`), matched as the domain OR A SUBDOMAIN of it. Leg 2:
    `derived_domains` (every existing `messages.jsonl` row that carries `resolves`) —
    identify-only, exact match, never a subdomain widening (a derived domain is observed
    fact, not a policy the owner stated). Returns (bool, 'configured'|'derived'|None)."""
    fd = (from_domain or "").strip().lower()
    if not fd:
        return False, None
    for d in configured_domains or ():
        d = (d or "").strip().lower()
        if d and (fd == d or fd.endswith("." + d)):
            return True, "configured"
    for d in derived_domains or ():
        d = (d or "").strip().lower()
        if d and fd == d:
            return True, "derived"
    return False, None


def is_automated_sender(addr, configured_domains, derived_domains):
    """§4.3 ask 2 (dev #485/public #108), MOVED here from `brief._is_automated_sender` and kept as
    the ONE predicate (dev #708 / public #150, A1; contract rule 20: no second sender list) -- is this
    address an ATS receipt, a LinkedIn notification, or a generic no-reply/job-board automated sender?

    Three halves, all reused rather than restated: the ATS half is `identify_sender_class()` -- the ONE
    predicate `--ats`'s add-domain hint and `--verify`'s per-domain label already share (public
    #120/dev #473), whose configured leg is `ats.receipt_sender_domains` (matched as the domain or a
    subdomain); LinkedIn's own senders are `LINKEDIN_SENDERS`, the fixed tuple `--harvest` filters on;
    and a `noreply`/`no-reply` local part. Newsletter senders have no configured signal anywhere in a
    profile's schema, so a hardcoded newsletter list would be a one-off patch serving one inbox
    (CLAUDE.md: worse than no change); the generic local-part check catches most of them
    structurally without naming one.

    Used by `classify()` (a message from a sender this flags is never reply evidence, never medium
    evidence) and, through `brief._is_automated_sender`, by the mailbox probe (§4.3). Since 0.97.0 this
    function lives in `mailparts/_classes.py` and `reconcile.is_automated_sender` is the same object."""
    a = (addr or "").strip().lower()
    if not a or "@" not in a:
        return False
    local, domain = a.split("@", 1)
    is_ats, _leg = identify_sender_class(domain, configured_domains, derived_domains)
    if is_ats:
        return True
    if a in LINKEDIN_SENDERS:
        return True
    if "noreply" in local or "no-reply" in local:
        return True
    return False


def derived_sender_domains(messages):
    """§3.1 leg 2 — the From domain of every `messages.jsonl` row that carries `resolves`."""
    out = set()
    for m in messages or ():
        if not m.get("resolves"):
            continue
        addr = parseaddr(m.get("from") or "")[1]
        if "@" in addr:
            out.add(addr.rsplit("@", 1)[-1].strip().lower())
    return sorted(out)


def address_of(header):
    """The lowercased address of a From header (`Name <a@b>` or `a@b`), or `""` when it holds no usable address. The name is dropped here: no
    caller may read it."""
    addr = parseaddr(str(header or ""))[1].strip().lower()
    return addr if "@" in addr else ""


def domain_of(addr):
    """The lowercased domain of an address, or `""`."""
    a = str(addr or "").strip().lower()
    return a.rsplit("@", 1)[-1] if "@" in a else ""


def is_single_mailbox(header):
    """True when the header names exactly one address: a list of senders, or none, is not a person writing."""
    return len([a for _n, a in getaddresses([str(header or "")]) if "@" in a]) == 1


def covers(domain, base):
    """True when `domain` equals `base` or is a subdomain of it (both lowercased by the caller's data, compared case-insensitively)."""
    d, b = str(domain or "").strip().lower(), str(base or "").strip().lower().lstrip("@")
    return bool(d and b and (d == b or d.endswith("." + b)))


def is_consumer_domain(domain):
    """True for a domain in `CONSUMER_MAIL_DOMAINS` (or a subdomain of one)."""
    return any(covers(domain, c) for c in CONSUMER_MAIL_DOMAINS)


def _job_link(text):
    """True when `text` holds an http(s) link to a `JOB_HOSTS` host: the link's HOST (never its text, a userinfo part or a query string) is the entry's host or a subdomain of it, and its
    path is the entry's path or under it when the entry has one. A trailing full stop, comma or the like is not part of the link."""
    for url in _URL_RE.findall(text):
        try:
            parts = urlsplit(url.rstrip(".,;:!?"))
            host = (parts.hostname or "").lower()
        except ValueError:
            continue
        path = parts.path.lower()
        for entry in JOB_HOSTS:
            base, _slash, prefix = entry.partition("/")
            if covers(host, base) and (not prefix or path == "/" + prefix or path.startswith("/" + prefix + "/")):
                return True
    return False


def is_job_related(subject, body):
    """True when the text of `subject` plus the first `JOB_SCAN_CHARS` characters of the plain-text `body` holds RECRUITER CONTEXT: a phrase of `RECRUITER_PHRASES` (whole words, any
    case) or an http(s) link to a `JOB_HOSTS` host. No single word counts ("great job", "interview with grandma", "we are hiring a babysitter"): second review item 2, precision over recall."""
    text = "%s\n%s" % (str(subject or ""), str(body or "")[:JOB_SCAN_CHARS])
    return bool(_PHRASE_RE.search(text)) or _job_link(text)


def has_bulk_signal(list_unsubscribe, precedence):
    """True when a message carries a bulk signal: a `List-Unsubscribe` header with a value, or `Precedence: bulk` or `list`. `None` is a header the message did
    not carry: no signal, never an error."""
    return bool(str(list_unsubscribe or "").strip()) or str(precedence or "").strip().lower() in BULK_PRECEDENCE


def status_phrases(cfg):
    """Every `config.ats.status_phrases` phrase (all three lists), lowercased and non-empty. A config with none yields `()`, which is a signal
    that never fires, never an error."""
    block = ((cfg or {}).get("ats") or {}).get("status_phrases")
    if not isinstance(block, dict):
        return ()
    return tuple(sorted({str(p).strip().lower() for ps in block.values() if isinstance(ps, (list, tuple)) for p in ps if str(p).strip()}))


def thread_key(subject):
    """A subject with every leading `Re:` / `Fwd:` removed, whitespace folded and case dropped: the key two messages of one thread share. An
    empty key joins nothing."""
    return " ".join(_PREFIX_RE.sub("", str(subject or "")).split()).lower()


def receipt_signals(addr, subject, body, auto_submitted, configured, derived, phrases):
    """The set of receipt tests that fire for one message, from `{RELAY, LINKEDIN, NOREPLY, PHRASE, AUTO}`; empty means none did.

    `RELAY`: the sender's domain is `ats.receipt_sender_domains` (or a subdomain) or a derived domain. `LINKEDIN`: one of `LINKEDIN_SENDERS`.
    `NOREPLY`: a no-reply local part. `PHRASE`: the subject or body holds an `ats.status_phrases` phrase. `AUTO`: an `Auto-Submitted`
    header whose value is not `no` (None means the route exposes no headers, which is never a signal). The display name is not an input.
    `is_automated_sender` is true exactly when one of the first three fires."""
    a = str(addr or "").strip().lower()
    out = set()
    if a and "@" in a:
        local, domain = a.split("@", 1)
        if identify_sender_class(domain, configured, derived)[0]:
            out.add(RELAY)
        if a in LINKEDIN_SENDERS:
            out.add(LINKEDIN)
        if any(p in local for p in NO_REPLY_PARTS):
            out.add(NOREPLY)
    text = ("%s\n%s" % (subject or "", body or "")).lower()
    if any(p and p in text for p in phrases or ()):
        out.add(PHRASE)
    if auto_submitted is not None and str(auto_submitted).strip().lower() not in ("", "no"):
        out.add(AUTO)
    return frozenset(out)


def is_alert(addr, fragments):
    """True when `addr` matches a channel's `alert_sender` fragment. A fragment is a Gmail query piece (`from:indeed`, `from:(a@b OR c@d)`):
    every `from:` term, parentheses and quotes removed, matches as a substring of the address (Gmail's own rule), so one fragment can name
    several senders. An empty fragment matches nothing."""
    a = str(addr or "").lower()
    for frag in fragments or ():
        for term in re.split(r"\s+OR\s+|\s+", str(frag or "").replace("(", " ").replace(")", " ").replace('"', " ")):
            term = term.strip().lower()
            if term.startswith("from:"):
                term = term[5:]
            if term and term != "or" and term in a:
                return True
    return False


def is_meeting(addr, subject, has_calendar):
    """True for a calendar artifact: a `text/calendar` part or `.ics` attachment (`has_calendar`), a calendar notification sender, or a subject
    that opens with an invitation or acceptance word."""
    return bool(has_calendar) or str(addr or "").lower() in MEETING_SENDERS or bool(MEETING_SUBJECT_RE.match(str(subject or "")))


def classify(msg, ctx):
    """`(class, signals)` for one message. `msg` carries `from` (the header), `subject`, `body`, `auto_submitted` (None when headers are not
    exposed) and `has_calendar`; `ctx` is a `Ctx`. First match wins, in the order of `CLASSES`; `signals` is `receipt_signals`' set
    (empty unless the class is `receipt`, or a relay message a caller may still override)."""
    addr = address_of(msg.get("from"))
    sig = receipt_signals(addr, msg.get("subject"), msg.get("body"), msg.get("auto_submitted"), ctx.configured, ctx.derived, ctx.phrases)
    if sig:
        return RECEIPT, sig
    if addr and is_alert(addr, ctx.alert_senders):
        return ALERT, sig
    if is_meeting(addr, msg.get("subject"), msg.get("has_calendar")):
        return MEETING, sig
    if addr and is_single_mailbox(msg.get("from")) and addr not in ctx.own:
        return HUMAN, sig
    return OTHER, sig


def receipt_ids(messages, configured, derived):
    """The ids of the stored INBOUND rows that are receipts (`is_stored_receipt`)."""
    return {m.get("id") for m in messages or () if m.get("direction") == "inbound" and m.get("id") and is_stored_receipt(m, configured, derived)}


def without_receipts(axis, events, ids, refold=None):
    """`(axis, events)` of one conversation thread with every message event whose id is in `ids` removed (the read-side skip of dev 1140: a stored row
    an older engine wrote as a person's reply must not read as someone waiting on an answer). An unchanged thread is returned as it came. When the
    newest event that is left is inbound the thread is `reply-owed`; when none is left it is `nothing-sent`; when it is outbound `refold(event)` names
    the axis (`your_move._outbound_axis`), and a caller with none gets `silence-unverified`, the honest "we do not know" token, never a guess."""
    kept = [e for e in events if not (e.get("source") == "message" and e.get("id") in ids)]
    if len(kept) == len(events):
        return axis, events
    if not kept:
        return "nothing-sent", kept
    if kept[-1].get("direction") == "inbound":
        return "reply-owed", kept
    return (refold(kept[-1]) if refold else "silence-unverified"), kept


def is_stored_receipt(row, configured, derived):
    """True when a STORED `messages` row's From address is an automated sender (`is_automated_sender`): a row an older engine wrote as a person
    (dev 1140). The read-side defence of `brief.py` and `reach/follow_rows.py`: it never rewrites history, it only stops such a row counting as
    someone waiting on an answer."""
    return is_automated_sender(address_of(row.get("from")), configured, derived)
