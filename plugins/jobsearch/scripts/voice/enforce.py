"""Which draft is checked in full, what a finding stops, and the candidate's "use as written" (jobsearch 0.104.0; dev 1260; design sections 3 V4, V5, V9 and 5).

`letter_out.py`, `outbox.py`, `voice_check.py` and the dashboard all ask here, so they cannot disagree.

    load(root, config, skew, stamp)     the State of one profile: its rules, waiting record, recorded answers, roles and companies. `stamp` is the caller's
                                    `migrations.stamp.read_stamp(root)`: importing it here would join two packages into one import cycle (G6)
    engine_skew(root, here)         does a second, older engine also write this profile? (`lifecycle.py --report --json`, a child: it is an entry point)
    excuse(state, kind, heading, sha)   why this text gets notes instead of FAILs, or None
    settle(found, reason, kind)     the findings with that excuse applied
    check_draft(state, title, raw)  one `drafts.md` entry as a row; `check_drafts(state, text)` every pending one, in file order
    refusal(state, text, brief)     why `outbox.py stage` refuses the entry citing that brief, or None
    record_yes(...)                 the candidate's "use as written" for one exact text

THE EXCUSES, in order. `as-written`: the candidate said to use this exact text, so nothing in it stops it. `waiting`: the 0.104.0 migration recorded this
heading AND this text as already waiting, so it still goes out; one edited character ends it. `migration pending`: the profile is not on 0.104.0 yet.
`older engine`: a second engine on the profile may have drafted it. Each turns a FAIL into a note, except that a LETTER keeps the banned-character FAIL it
had before 0.104.0 under the last three.

THE RECORD (`waiting.json`) is written by the frozen `m_0_104_0_writing_voice` as `{"version", "drafts": [{"heading", "sha256"}], "letters": [...]}`;
`text_sha` and the migration's own copy of it are one contract, held by `tests/test_migrate_0_104_0_writing_voice.py`.

THE ANSWER is a resolved `asks.jsonl` row, id `use-as-written:<first 12 of the hash>`, `note` `voice:<the hash>`, so it is in a store the profile already
syncs and validates. `create` (the caller's) writes it through `record.py`. An unattended run cannot record one: `--attended` is never inferred, and
`unattended()` refuses even with it. PARTIAL: the platform's own signal is undocumented (`browser_server/proxy.py` says the same), so a session that hides
it is caught only by the flag.

FIRST OR REPLY (V4). `inbound:` is a reply; `recruiter-batch:` is a first message; a `play:` step is a reply once the person has written (an inbound message
of theirs is stored, or the entry's own trigger is their reply), else a first message, a chase included. No `**Source:**`: nobody can say.

Standard library, `_tree`, `_entry_status` and `voice`. Python 3.9+."""

import hashlib
import json
import os
import re
import subprocess
import sys

import _tree
from _entry_status import MOOT_RE, SENT_RE, STATUS_RE
from voice import wording as C
from voice import wordlists as R

VERSION = "0.104.0"
WAITING_REL = "archive/migrations/0.104.0/waiting.json"
AS_WRITTEN, WAITING, PENDING, SKEW = "as-written", "waiting", "migration pending", "older engine"
ANSWER, ID_PREFIX, NOTE_PREFIX = "use-as-written", "use-as-written:", "voice:"
DRAFT, LETTER = "draft", "letter"
KEPT_ON_LETTERS = ("em-dash", R.BANNED)
MEDIA = ("linkedin-connection-note", "linkedin-inmail", "linkedin-message", "email-cold", "email-reply")

_ENTRY = re.compile(r"^##\s+(.+?)$(.*?)(?=^##\s|\Z)", re.M | re.S)
_META = {k: re.compile(r"^\*\*%s:\*\*\s*(.+?)\s*$" % k, re.M | re.I) for k in ("Brief", "Subject", "Source", "Trigger", "Language")}
_META["Medium"] = re.compile(r"^\*\*Medium:(?:\*\*)?\s*(.+?)\s*$", re.M | re.I)       # both spellings `precondition.medium_of` reads
_TO = re.compile(r"^\*\*To:\*\*\s*contact:(\S+)", re.M | re.I)
_OPP = re.compile(r"\bopp:([\w.-]+)|\bplay:([^\s:]+):", re.I)
_QUESTIONS = "questions that would sharpen"
_PERSONS_EVENT = ("reply", "declined")


class State(object):
    """What the check needs of one profile. `titles` is {opp id: (role title, company name)}; `wrote` the people who have written."""

    def __init__(self, rules, current=True, skew=False, waiting=None, answered=(), titles=None, wrote=()):
        self.rules, self.current, self.skew = rules, current, skew
        self.waiting = waiting or {DRAFT: set(), LETTER: set()}
        self.answered, self.titles, self.wrote = set(answered), titles or {}, set(wrote)


def _rows(root, name):
    """The object rows of a store. A line that cannot be read is left out: `validate_data.py` reports it, and nothing here decides on it."""
    out = []
    try:
        with open(os.path.join(root, "data", name), encoding="utf-8") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                out += [row] if isinstance(row, dict) else []
    except (OSError, UnicodeDecodeError):
        pass
    return out


def read_waiting(root):
    """{kind: {(heading, sha256)}} from the migration's record; empty sets when there is none or it cannot be read (then every text is checked in full)."""
    out = {DRAFT: set(), LETTER: set()}
    try:
        with open(os.path.join(root, *WAITING_REL.split("/")), encoding="utf-8") as fh:
            data = json.load(fh)
        if data.get("version") == VERSION:
            for kind, key in ((DRAFT, "drafts"), (LETTER, "letters")):
                out[kind] = {(r["heading"], r["sha256"]) for r in data[key]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {DRAFT: set(), LETTER: set()}
    return out


def _ver(text):
    parts = str(text).split(".")[:3]
    return tuple(int(p) for p in parts) if all(p.isdigit() for p in parts) else (0, 0, 0)


def load(root, config, skew, stamp):
    companies = {c.get("id"): c.get("name") for c in _rows(root, "companies.jsonl")}
    return State(R.voice_rules(config), _ver(stamp) >= _ver(VERSION), bool(skew), read_waiting(root),
                 [str(a.get("note"))[len(NOTE_PREFIX):] for a in _rows(root, "asks.jsonl")
                  if a.get("resolution") == ANSWER and a.get("resolved_on") and str(a.get("note")).startswith(NOTE_PREFIX)],
                 {o.get("id"): tuple(x for x in (o.get("title"), companies.get(o.get("company_id"))) if isinstance(x, str) and x.strip())
                  for o in _rows(root, "opportunities.jsonl")},
                 [m.get("person_id") for m in _rows(root, "messages.jsonl") if m.get("direction") == "inbound" and m.get("person_id")])


def engine_skew(root, here):
    """The `skew` of `lifecycle.py --report --json` (exit 3 is a mismatch, still read). Unreadable: said, and read as none."""
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(here, "lifecycle.py"), "--report", "--json"], capture_output=True,
                           text=True, timeout=60, encoding="utf-8", env=dict(os.environ, CLAUDESEARCH_ROOT=str(root)))
        return bool(json.loads(r.stdout)["skew"])
    except Exception as e:      # noqa: BLE001 - said, never silent
        print("NOT CHECKED: engine skew (%s: %s); read as no skew" % (type(e).__name__, str(e)[:120]), file=sys.stderr)
        return False


def _meta(raw, name):
    m = _META[name].search(raw)
    return m.group(1) if m else ""


def brief_of(raw):
    return (_meta(raw, "Brief").split() or [None])[0]


def text_sha(raw):
    """The hash of what an entry sends: its subject line and every quoted line, in order. Nothing else in the entry moves it."""
    lines = ["Subject: " + _meta(raw, "Subject")]
    for line in raw.splitlines():
        lines.append(line.lstrip()[1:].strip() if line.lstrip().startswith(">") else "")
    return hashlib.sha256(re.sub(r"\n{2,}", "\n\n", "\n".join(lines)).strip().encode("utf-8")).hexdigest()


def excuse(state, kind, heading, sha):
    if sha in state.answered:
        return AS_WRITTEN
    if not state.current:
        return PENDING
    if (heading, sha) in state.waiting[kind]:
        return WAITING
    return SKEW if state.skew else None


def settle(found, reason, kind):
    if reason is None:
        return found
    keep = KEPT_ON_LETTERS if kind == LETTER and reason != AS_WRITTEN else ()
    return [(C.NOTE,) + f[1:] if f[0] == C.FAIL and f[1] not in keep else f for f in found]


def context_of(state, raw):
    """The title and company of every role an entry names (`opp:<id>`, `play:<id>:<step>`), from its unquoted lines."""
    meta = "\n".join(l for l in raw.splitlines() if not l.lstrip().startswith(">"))
    return [x for a, b in _OPP.findall(meta) for x in state.titles.get(a or b, ())]


def first_of(state, raw):
    source = _meta(raw, "Source").lower()
    if source.startswith("inbound:"):
        return False
    if source.startswith("recruiter-batch:"):
        return True
    if not source.startswith("play:"):
        return None
    to = _TO.search(raw)
    return not ((to and to.group(1) in state.wrote) or _meta(raw, "Trigger").split(" ")[0].lower() in _PERSONS_EVENT)


def _medium(raw):
    line = _meta(raw, "Medium").lower()
    hits = [(line.find(m), m) for m in MEDIA if m in line]
    return min(hits)[1] if hits else "unknown"


def _piece_medium(label, medium):
    """A piece of a campaign entry (`#### A. The connection note`) is held to its own medium, not the entry's one `**Medium:**` line."""
    low = label.lower()
    if "connection" in low or re.search(r"\bnote\b", low):
        return "linkedin-connection-note" if medium.startswith("linkedin") else medium
    if "inmail" in low:
        return "linkedin-inmail"
    if "email" in low:
        return medium if medium.startswith("email") else "email-cold"
    return "linkedin-message" if "message" in low and medium.startswith("linkedin") else medium


def pieces(raw):
    """[(label, text)]: the quoted text under each `###` or `####` heading, its runs joined by a blank line. One piece for an ordinary entry."""
    out, label, run = [], "", []

    def close():
        text = "\n".join(run).strip()
        if text:
            out.append((label, text))
        run.clear()
    for line in raw.splitlines()[1:]:
        s = line.lstrip()
        if s.startswith("###"):
            close()
            label = s.lstrip("#").strip()
        elif s.startswith(">"):
            run.append(s[1:].strip())
        elif run and run[-1]:
            run.append("")
    close()
    return out


def _subject_is_theirs(subject, medium):
    """A reply keeps the thread's subject word for word (`Re: ...`): the other person wrote it, and a changed one leaves the thread."""
    return medium == "email-reply" and subject.lower().startswith("re:")


def check_draft(state, title, raw):
    """One entry: {title, brief, medium, sha, excuse, fails, notes, not_checked}, the findings as lines."""
    medium, first, context, language = _medium(raw), first_of(state, raw), context_of(state, raw), _meta(raw, "Language")
    subject, parts, found = _meta(raw, "Subject"), pieces(raw), []
    if subject and not _subject_is_theirs(subject, medium):
        found += [("subject: ", f) for f in C.findings(subject, C.SUBJECT, None, state.rules, context, language=language)]
    for label, text in parts:
        where = "%s: " % label if len(parts) > 1 and label else ""
        found += [(where, f) for f in C.findings(text, _piece_medium(label, medium) if label else medium, first, state.rules, context, language=language)]
    sha = text_sha(raw)
    reason = excuse(state, DRAFT, title, sha)
    lines = {C.FAIL: [], C.NOTE: [], C.NOT_CHECKED: []}
    for where, f in found:
        level = settle([f], reason, DRAFT)[0][0]
        lines[level].append(where + R.say(f) if level != C.NOT_CHECKED else R.say(f))
    return {"title": title, "brief": brief_of(raw), "medium": medium, "sha": sha, "excuse": reason, "fails": lines[C.FAIL],
            "notes": lines[C.NOTE], "not_checked": lines[C.NOT_CHECKED][0] if lines[C.NOT_CHECKED] else None}


def entries(text):
    """[(title, raw)] of every `## ` entry, raw from its heading on, in file order: the split every reader of `drafts.md` makes."""
    return [(m.group(1).strip(), m.group(0)) for m in _ENTRY.finditer(text or "")]


def is_pending(title, raw):
    """`precondition.py`'s reading of an entry that is over: a Status that opens with sent, or says moot or do not send."""
    status = STATUS_RE.search(raw)
    over = bool(status) and bool(SENT_RE.match(status.group(1)) or MOOT_RE.search(status.group(1)))
    return not over and _QUESTIONS not in title.lower() and any(l.lstrip().startswith(">") for l in raw.splitlines())


def drafts_text(root):
    """`drafts.md`'s text, "" when there is none. An unreadable file raises: a check that could not look must not read as clean."""
    try:
        with open(_tree.path(root, "drafts"), encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def check_drafts(state, text):
    return [check_draft(state, t, raw) for t, raw in entries(text) if is_pending(t, raw)]


def refusal(state, text, brief):
    """The FAILs of the entry citing `brief`, as the one line `outbox.py stage` prints, or None."""
    for title, raw in entries(text):
        if brief_of(raw) == brief:
            fails = check_draft(state, title, raw)["fails"]
            return "%s (rewrite it, or `voice_check.py --use-as-written %s --attended` on the candidate's word)" % (" · ".join(fails), brief) if fails else None
    return None


def unattended(environ=None):
    """True when the platform or the host says no person is there."""
    env = os.environ if environ is None else environ
    said = str(env.get("CLAUDE_CODE_SESSION_ATTENDED", "")).strip().lower()
    return said in ("0", "false", "no", "off") or str(env.get("CI", "")).strip().lower() in ("1", "true", "yes", "on")


def record_yes(title, sha, today, create):
    """Record the candidate's yes for one exact text. `create(row)` writes it and returns None, or why it did not land."""
    row = {"id": ID_PREFIX + sha[:12], "kind": "system", "title": "Use as written: %s" % title,
           "ask": "The candidate said to use this text as it is, whatever the writing check found. An edit to the text ends the answer.",
           "created": today, "act_by": None, "opp_id": None, "channel_id": None, "resolves_when": None, "resolved_on": today, "resolution": ANSWER,
           "trigger_kind": None, "trigger_ref": None, "note": NOTE_PREFIX + sha}
    return create(row)
