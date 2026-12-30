"""notes: which matches of a profile-derived term are printed and NOT counted (dev #1243 / public #357).

Every hit of `check_engine_purity.py` is a term the profile's own configuration or data holds, and it fails. Two
narrow shapes carry no information about the person, so they are a note instead:

  1. A VENDOR OR PRODUCT NAME the engine ships to everyone, for a name learned from a data row (kind `encountered`
     only). The names are read from the engine's own tables, never listed here: `ats_slug.VENDOR_HOSTS` (applicant
     tracking systems), `mail_connectors.CONNECTORS` (mail connectors) and `PROVIDER_HELP` in `mailboxes.py` (mail
     hosts, read from its source: an entry point is never imported).
     A name the person CONFIGURED (an employer, a place, their own name or address) is still counted.
  2. AN ORDINARY WORD THAT ONLY OPENS A SENTENCE: a single word of kind `encountered`, `employer` or `geo` that
     the engine also writes as a plain lowercase word in `ordinary_words.MIN_FILES` files or more, where EVERY
     capitalised use on the line is the first word of a sentence followed by a lowercase word. The same word used mid-sentence, joined into an identifier, quoted on
     its own, or followed by another capital still counts.

The owner's own `name` and `mailbox` are never a note. Python 3.9+, standard library only."""

import ast
import datetime
import itertools
import json
import os
import re

import _atomic
import ats_slug
import mail_connectors
from purity import ordinary_words

VENDOR = "vendor"
SENTENCE = "sentence"
WHY = {VENDOR: "a vendor or product name the engine's own tables hold",
       SENTENCE: "an ordinary word opening a sentence"}
SENTENCE_KINDS = ("encountered", "employer", "geo")
WITHDRAWN = "withdrawn: the last scan found nothing to answer"

_JOIN = "-_./:@"                                      # == check_engine_purity.JOIN, pinned by the test
_LEAD = re.compile(r"^\s*(?:#+|>|//)?\s*(?P<item>(?:[-*+]|\d+[.)])\s+)?$")
_DOC_OPEN = re.compile(r"^\s*[rbufRBUF]{0,2}(?:\"\"\"|''')$")
_ENDED = re.compile(r"[.!?][\"')\]*_`]*\s+$")
_COMMENT = re.compile(r"^\s*(?:#+|>|//)\s?")
_FOLLOWS = re.compile(r" +[a-z`]")


def _mail_hosts():
    """The provider names of `mailboxes.PROVIDER_HELP`, a literal table in an entry point."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mailboxes.py")
    try:
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
    except OSError:
        return []                             # fewer notes, never fewer failures (the module's test pins the names)
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "PROVIDER_HELP":
            return [row[0] for row in ast.literal_eval(node.value).values()]
    return []


def engine_names():
    """The lowercased vendor and product names of the engine's own tables."""
    names = set(ats_slug.VENDORS) | {row[0] for row in ats_slug.VENDOR_HOSTS.values()}
    for row in mail_connectors.CONNECTORS.values():
        names.update(row["server_hints"])
    names.update(_mail_hosts())
    return frozenset(n.lower() for n in names)


def opens_sentence(lines, i, start, markdown=False):
    """True when the word at column `start` of `lines[i]` is the first word of a sentence."""
    raw = lines[i][:start]
    if _DOC_OPEN.match(raw):
        return True
    prefix = raw.rstrip("\"'*_`")
    if _ENDED.search(prefix):
        return True
    if prefix != raw and prefix.rstrip().endswith(("(", "[", "{", "=", ",", "return")):
        return True                                   # the first word of a string literal
    lead = _LEAD.match(prefix)
    if not lead:
        return False
    if lead.group("item") or (markdown and prefix.lstrip().startswith("#")) or i == 0:
        return True
    before = lines[i - 1].rstrip()
    body = _COMMENT.sub("", before).rstrip("\"' ")
    if not body or (markdown and before.startswith("#")):
        return True
    return body[-1] in ".!?:([{="                      # a wrapped line continues its sentence


def _plain_lowercase(line, m):
    """An ordinary lowercase word in running text: not joined into an identifier, not quoted on its own."""
    s, e = m.span()
    joined = (s >= 2 and line[s - 1] in _JOIN and line[s - 2].isalnum()) or (
        e + 1 < len(line) and line[e] in _JOIN and line[e + 1].isalnum())
    quoted = s >= 1 and e < len(line) and line[s - 1] in "\"'" and line[e] == line[s - 1]
    return m.group(0) == m.group(0).lower() and not joined and not quoted


class Judge:
    """One scan's judgement over `files` (the engine files the scan covers, absolute paths)."""

    def __init__(self, files):
        self.files = list(files)
        self.names = engine_names()
        self._lines = {}
        self._words = {}

    def lines(self, path):
        if path not in self._lines:
            try:
                with open(path, encoding="utf-8") as fh:
                    self._lines[path] = fh.read().splitlines()
            except (OSError, UnicodeDecodeError):
                self._lines[path] = []
        return self._lines[path]

    def written_as_a_word(self, word):
        """True when `ordinary_words.MIN_FILES` engine files or more write `word` as a plain lowercase word."""
        word = word.lower()
        if word not in self._words:
            pat = re.compile(r"(?<![\w\-./:@\"'])%s(?![\w\"'])(?![\-./:@]\w)" % re.escape(word))
            using = (p for p in self.files if any(pat.search(line) for line in self.lines(p)))
            self._words[word] = len(list(itertools.islice(using, ordinary_words.MIN_FILES))) == ordinary_words.MIN_FILES
        return self._words[word]

    def reason(self, path, n, kind, term):
        """`VENDOR`, `SENTENCE` or None (the hit counts) for the hit of `term` on line `n` of `path`."""
        if kind == "encountered" and term.lower() in self.names:
            return VENDOR
        if kind not in SENTENCE_KINDS or not term.isalpha():
            return None
        lines = self.lines(path)
        if not 0 < n <= len(lines):
            return None
        line, opened = lines[n - 1], False
        for m in re.finditer(r"(?<![^\W_])%s(?![^\W_])" % re.escape(term), line, re.IGNORECASE):
            if _plain_lowercase(line, m):
                continue
            if not (m.group(0).istitle() and _FOLLOWS.match(line, m.end())
                    and opens_sentence(lines, n - 1, m.start(), path.endswith(".md"))):
                return None
            opened = True
        return SENTENCE if opened and self.written_as_a_word(term) else None

    def split(self, hits):
        """`(counted, notes)` of hit dicts (`_file`, `line`, `kind`, `term`); a note gains `why`."""
        counted, notes = [], []
        for h in hits:
            why = self.reason(h["_file"], h["line"], h["kind"], h["term"])
            if why:
                notes.append(dict(h, why=why))
            else:
                counted.append(h)
        return counted, notes


def report(notes, out=print):
    """The standalone run's note block: `notes` are `(rel, line, kind, term, why)`. Never changes the verdict."""
    out("  notes (public 357): %d match(es), printed and not counted" % len(notes))
    for rel, n, kind, term, why in notes:
        out("      %s:%d  [%s:%s]  %s" % (rel, n, kind, term, WHY[why]))


def withdraw_ask(profile, ask_id):
    """Close the engine's own OPEN purity ask after a complete scan that counted nothing: its entries are gone, so
    no answer to it could ever be accepted."""
    path = os.path.join(profile, "data", "asks.jsonl")
    try:
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
    except (OSError, ValueError):
        return False
    row = next((a for a in rows if a.get("id") == ask_id and not a.get("resolved_on")), None)
    if row is None:
        return False
    row["resolved_on"] = datetime.date.today().isoformat()
    row["resolution"] = WITHDRAWN
    _atomic.write_jsonl(path, rows)
    return True
