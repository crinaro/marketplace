"""The one voice check: what in a text breaks the writing rules (jobsearch 0.104.0; dev 1260; design section 3, V1 to V4 and V10).

    findings(text, medium, first, rules, context=(), header="", words=None, paragraphs=None, guide=False, language=None)
        -> [(level, rule, quoted text, what to do)]

Pure: text in, findings out. `voice/enforce.py` decides which text and which excuse; `voice/wordlists.py` holds every list and limit.

* `medium`      a `medium` of the message vocabulary, or `letter`, `subject`, `resume-bullet`.
* `first`       True for a first LinkedIn message, False for a reply, None when nobody can say (read as a reply, the looser limit).
* `rules`       `voice.rules.voice_rules(config)`.
* `context`     the role's title and the company's name: a refused word one of them holds is a literal use.
* `header`      a letter's contact block: only the banned characters are looked for there.
* `words`, `paragraphs`   a letter's own counts (greeting and closing left out, `letters.entries`); a message counts its whitespace-separated words.
* `guide`       a letter guide is declared: length and paragraph findings are notes.
* `language`    the entry's `**Language:**` value, or None.

LEVELS. `FAIL` is what a script can judge without taste, `note` needs a reader, `NOT CHECKED` says the text is not in English: the lists are English, so
only the candidate's own banned characters and the character caps are applied there, as notes. A resume bullet never has a FAIL: it is the candidate's
own record.

WHAT EVERY RULE SKIPS (V3). Text inside paired quotation marks within one paragraph, a web or email address, an allowed word, and the role's title or the
company's name. These are blanked before anything is looked for (`_mask`). A refused word also passes when the title or the company holds it, or when it is
capitalised straight after a word of the same sentence that is not a greeting: a name nobody declared.

Standard library, `voice.rules` and `presence.bullets`. Python 3.9+."""

import functools
import re
import unicodedata

from presence.bullets import carries_number
from voice import wordlists as R

FAIL, NOTE, NOT_CHECKED = "FAIL", "note", "NOT CHECKED"
LETTER, SUBJECT, BULLET = "letter", "subject", "resume-bullet"
_BLANK = "\ue000"                 # not a word character, not a space, not punctuation: a blanked span can neither match nor join two halves

_QUOTED = tuple(re.compile(p) for p in (
    r"“[^“”]*”",
    r"(?:(?<=^)|(?<=[\s(\[/—–-]))\"(?=\S)[^\"]*(?<=\S)\"",
    r"(?:(?<=^)|(?<=[\s(\[/—–-]))‘(?=[^\W\d])[^‘]*?(?<=\S)’(?!\w)",
    r"(?:(?<=^)|(?<=[\s(\[/—–-]))'(?=[^\W\d])[^'\n]*?(?<=\S)'(?!\w)",
))
_ADDRESS = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\b(?:https?://|www\.)\S*[^\s.,;:!?)\]'\"”’]"
                      r"|\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|io|ai|co|edu|gov|dev)\b(?:/\S*[^\s.,;:!?)\]'\"”’])?", re.I)
_GREETINGS = ("hi", "hello", "hey", "dear", "greetings")

_NUMBER_L = r"(?:\d[\d,.:]*\s?(?:%|[KMBkmbx]|[ap]\.?m\.?|st|nd|rd|th)?|\b(?:noon|midnight))$"
_NUMBER_R = r"[$€£]?\d|(?:noon|midnight)\b"
_DAY = (r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun|Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sep|Oct|Nov|Dec|Q[1-4]|H[12]|Spring|Summer|Fall|Autumn|Winter)[a-z]*\.?")
_NAME_L, _NAME_R = r"\b[A-Z][\w.&'’]+$", r"[A-Z][\w&'’]+"
_PRESENT = re.compile(r"\s?present\b", re.I)
_SPACED_HYPHEN = re.compile(r"(?<=\S)[ \t]+(--?)[ \t]+(?=\S)|(?<=\w)(--)(?=\w)")

_NOT_JUST = re.compile(r"\b(?:not|\w+n['’]t)\s+(?:just|only|merely|simply)\b[^.?!\n]{0,120}?\bbut\b", re.I)
_ITEM = r"[\w'’%$-]+(?:[ \t][\w'’%$-]+){0,3}"
_TRICOLON = re.compile(r"\b%s,[ \t]%s,?[ \t]and[ \t](?!(?:I|we|you|[hs]h?e|they|it)\b)[\w'’-]+" % (_ITEM, _ITEM))
_ING = re.compile(r",\s+(?:resulting|ensuring|enabling|allowing|driving|leading|improving|helping|highlighting|showcasing|underscoring|fostering|"
                  r"reflecting|demonstrating|cutting)\b[^.?!\n]*", re.I)
_CONTRACTION = re.compile(r"\b(?:\w+n['’]t|\w+['’](?:re|ve|ll|m|d)|(?:it|that|there|here|what|[hs]h?e|let|who|how|where)['’]s)\b", re.I)
_BOLD = re.compile(r"\*\*[^*\n]+\*\*|__[^_\n]+__")
_ABBREVIATION = re.compile(r"\b(?:[ap]\.m|e\.g|i\.e|etc|vs|Mr|Mrs|Ms|Dr|St|Inc|Co|Jr|Sr|No)\.|(?<=\d)\.(?=\d)", re.I)
_SENTENCE_END = re.compile(r"[.?!]+(?=[\s\"”’')]|$)")
_GREETING_SENTENCE = re.compile(r"^\s*(?:hi|hello|hey|dear|greetings)\b[^.?!,\n]{0,40}[.!,]", re.I)
_PRONOUN = re.compile(r"\b(?:I|I['’](?:m|ve|d|ll)|[Mm]y)\b")
_ADJECTIVE = (r"(?:[A-Za-z]+-[A-Za-z]+(?:-[A-Za-z]+)*|[A-Za-z]+(?:ive|ous|ful|able|ible|ic|less|ary)|strong|deep|broad|senior|seasoned|skilled|talented|"
              r"experienced|driven|complex|smart|bold|agile|global)")
_STACKED = re.compile(r"\b%s,[ \t]%s,?[ \t](?:and[ \t])?%s[ \t][A-Za-z]+" % (_ADJECTIVE, _ADJECTIVE, _ADJECTIVE), re.I)

_DO = {"em-dash": "", "en-dash": "use a period or a comma", "dash": "use a period or a comma", "semicolon": "make it two sentences",
       "exclamation": "use a period", "stock-opener": "open on a specific detail of their work", "stock-closer": "end on one easy question",
       "flattery": "name the detail instead of praising it", "word": "say it plainly", "bold": "plain text only",
       "note-word": "say it plainly unless this is its ordinary use", "not-just": "say what it is", "tricolon": "more than one; keep one at most",
       "ing-ending": "give the result its own sentence, or its number", "contraction": "none in %d words; it reads stiff",
       "no-number": "add the number, if there is one", "pronoun": "start on the verb", "stacked-adjectives": "keep the one that matters"}


def _phrase_re(phrases):
    """One pattern for plain phrases: any case, any run of white space, either apostrophe, a hyphen or a space in a hyphenated word."""
    def one(p):
        return re.escape(p).replace(r"\ ", r"\s+").replace(" ", r"\s+").replace("'", "['’ʼ]").replace(r"\-", r"[-‐‑\s]")
    return re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(one(p) for p in sorted(phrases, key=len, reverse=True)), re.I)


def _expanded(templates):
    return [p for t in templates for p in R.expand(t)]


@functools.lru_cache(maxsize=None)
def _lists():
    """The lists as patterns, compiled once, in the order they are looked for: a hit inside an earlier one is not said twice ("proven track record" is
    not also "track record")."""
    return (("stock-opener", _phrase_re(_expanded(R.OPENERS)), FAIL), ("stock-closer", _phrase_re(_expanded(R.CLOSERS)), FAIL),
            ("flattery", _phrase_re(_expanded(R.FLATTERY)), FAIL), ("word", _phrase_re([f for w in R.FAIL_WORDS for f in w]), FAIL),
            ("note-word", _phrase_re([f for w in R.NOTE_WORDS for f in w]), NOTE))


def _blank(text, pattern):
    return pattern.sub(lambda m: re.sub(r"\S", _BLANK, m.group(0)), text)


def _literal(phrase, flags=0):
    p = phrase.strip()
    return re.compile((r"(?<!\w)" if p[0].isalnum() else "") + re.escape(p) + (r"(?!\w)" if p[-1].isalnum() else ""), flags)


def _mask(text, rules, context):
    """`text` with every span no rule reads blanked, the same length and the same lines."""
    out = []
    for para in re.split(r"(\n[ \t]*\n)", text):
        for pattern in _QUOTED:
            para = _blank(para, pattern)
        out.append(para)
    text = _blank("".join(out), _ADDRESS)
    for phrase in rules["allowed"]:
        text = _blank(text, _literal(phrase, re.I))
    for phrase in context:
        if phrase and phrase.strip():
            text = _blank(text, _literal(phrase))
    return text


def _is_range(text, start, end, spaced):
    """The dash at `text[start:end]` joins two ends of a range (V3) or stands before "present"."""
    left, right = text[:start], text[end:]
    if _PRESENT.match(right):
        return True
    if spaced:              # an en-dash with spaces round it is a dash; a spaced hyphen between two numbers is still a range
        return text[start:end].strip() == "-" and bool(re.search(_NUMBER_L, left.rstrip()) and re.match(_NUMBER_R, right.lstrip()))
    lefts = (re.search(_NUMBER_L, left), re.search(r"\b%s$" % _DAY, left), re.search(_NAME_L, left))
    rights = (re.match(_NUMBER_R, right), re.match(_DAY, right), re.match(_NAME_R, right))
    if re.search(r"\bI$", left) or re.match(r"I(?:['’]\w+)?\b", right):
        return False
    return bool((lefts[0] or lefts[1]) and (rights[0] or rights[1]) or lefts[2] and rights[2])


def _named(text, m, context):
    """The word at `m` is a name or a literal use: the title or the company holds it, or it is capitalised mid-sentence."""
    word = " ".join(m.group(0).split())
    if any(_literal(word, re.I).search(c) for c in context if c):
        return True
    before = re.search(r"([\w'’]+)[ \t]+$", text[:m.start()])
    return bool(m.group(0)[0].isupper() and before and before.group(1).lower() not in _GREETINGS)


def _punctuation(text):
    out = []
    for m in re.finditer("–", text):
        spaced = text[m.end():m.end() + 1].isspace() or text[:m.start()][-1:].isspace()
        if not _is_range(text, m.start(), m.end(), spaced):
            out.append(("en-dash", m.start()))
    for m in _SPACED_HYPHEN.finditer(text):
        if not _is_range(text, m.start(), m.end(), True):
            out.append(("dash", m.start()))
    return out + [("semicolon", m.start()) for m in re.finditer(";", text)] + [("exclamation", m.start()) for m in re.finditer("!", text)]


def _around(text, at):
    """A few words round `at`, so a reader can find it."""
    left = " ".join(text[:at].split()[-3:])
    right = " ".join(text[at:].split()[:4])
    return (left + (" " if text[at:at + 1].isspace() or text[:at][-1:].isspace() else "") + right).strip()


def _sentences(text):
    flat = _ABBREVIATION.sub(lambda m: m.group(0).replace(".", _BLANK), _GREETING_SENTENCE.sub(" ", text, count=1))
    ends = [m.end() for m in _SENTENCE_END.finditer(flat)]
    return len(ends)


def _non_latin(text):
    letters = [c for c in text if c.isalpha()]
    foreign = sum(1 for c in letters if not unicodedata.name(c, "").startswith("LATIN"))
    return len(letters) > 0 and foreign * 2 > len(letters)


def other_language(text, language):
    """The language a text is in when it is not English, else None."""
    named = (language or "").strip()
    if named and not re.match(r"(?:(?:US|UK|American|British)\s+)?English\b|en(?:[-_]\w+)?$", named, re.I):
        return named
    return "a language in another script" if not named and _non_latin(text) else None


def _length(text, medium, first, rules, words, paragraphs, guide):
    out = []
    n = len(text.split()) if words is None else words
    chars = R.cap(rules, medium, "max_chars")
    if chars is not None and len(text) > chars:
        out.append((FAIL, "length", "", "%d characters; the limit is %d" % (len(text), chars)))
    if medium == LETTER:
        target = rules["target_words"]
        soft = NOTE if guide else FAIL
        if target and n > target * R.OVER_FACTOR:
            out.append((soft, "length", "", "%d words against a target of %d" % (n, target)))
        elif target and n > target:
            out.append((NOTE, "length", "", "%d words against a target of %d" % (n, target)))
        elif target and n < target * R.UNDER_FACTOR:
            out.append((NOTE, "short-letter", "", "%d words, well under the target of %d" % (n, target)))
        if paragraphs is not None and paragraphs > R.MAX_PARAGRAPHS:
            out.append((soft, "paragraphs", "", "%d paragraphs; the limit is %d" % (paragraphs, R.MAX_PARAGRAPHS)))
        return out
    limit = R.word_limit(rules, medium, first)
    if limit is not None and n > limit:
        out.append((FAIL, "length", "", "%d words; the limit is %d" % (n, limit)))
    return out


def _message_notes(text, medium, first):
    out = []
    n = len(text.split())
    if n > R.CONTRACTION_OVER_WORDS and not _CONTRACTION.search(text):
        out.append((NOTE, "contraction", "", _DO["contraction"] % n))
    if first and medium in R.FIRST_LINKEDIN and _sentences(text) > R.MAX_SENTENCES:
        out.append((NOTE, "sentences", "", "%d sentences in a first message; %d at most" % (_sentences(text), R.MAX_SENTENCES)))
    return out


def _bullet_notes(text, masked):
    out = [] if carries_number(text) else [(NOTE, "no-number", "", _DO["no-number"])]
    out += [(NOTE, "pronoun", m.group(0), _DO["pronoun"]) for m in list(_PRONOUN.finditer(masked))[:1]]
    return out + [(NOTE, "stacked-adjectives", m.group(0), _DO["stacked-adjectives"]) for m in _STACKED.finditer(masked)]


def _wording(masked, context, off):
    out, taken = [], []
    for rule, pattern, level in _lists():
        if rule in off:
            continue
        for m in pattern.finditer(masked):
            if any(a < m.end() and m.start() < b for a, b in taken) or (rule in ("word", "note-word") and _named(masked, m, context)):
                continue
            taken.append(m.span())
            out.append((level, rule, " ".join(m.group(0).split()), _DO[rule]))
    out += [(NOTE, "not-just", " ".join(m.group(0).split()), _DO["not-just"]) for m in _NOT_JUST.finditer(masked)]
    threes = [m.group(0) for m in _TRICOLON.finditer(masked)]
    if len(threes) > 1:
        out.append((NOTE, "tricolon", threes[1], _DO["tricolon"]))
    return out + [(NOTE, "ing-ending", m.group(0).lstrip(", "), _DO["ing-ending"]) for m in _ING.finditer(masked)]


def findings(text, medium, first, rules, context=(), header="", words=None, paragraphs=None, guide=False, language=None):
    """[(level, rule, quoted text, what to do)] for one text; see the module docstring."""
    context = [c for c in context if c]
    masked = _mask(text, rules, context)
    where = _mask(header, rules, context) + "\n\n" + masked
    banned = [(FAIL, "em-dash" if c == R.EM_DASH else R.BANNED, c, "x%d" % where.count(c)) for c in rules["banned"] if c in where]
    other = other_language(text, language)
    if other:
        kept = banned + [f for f in _length(text, medium, first, rules, words, paragraphs, True) if "characters" in f[3]]
        return [(NOT_CHECKED, R.LANGUAGE, other, "NOT CHECKED: the writing rules are for English, and this is in %s" % other)] + [
            (NOTE,) + f[1:] for f in kept]
    out = banned + [(FAIL, rule, _around(text, at), _DO[rule]) for rule, at in _punctuation(masked)
                    if {"en-dash": "–", "semicolon": ";", "exclamation": "!"}.get(rule) not in rules["banned"]]
    out += _wording(masked, context, rules["off"])
    if medium == BULLET:
        out += _bullet_notes(text, masked)
    else:
        out += [(FAIL, "bold", m.group(0), _DO["bold"]) for m in _BOLD.finditer(masked)]
        if medium != SUBJECT:
            out += _length(text, medium, first, rules, words, paragraphs, guide)
            out += [] if medium == LETTER else _message_notes(text, medium, first)
    seen, kept = set(), []
    for level, rule, quoted, todo in out:
        if rule in rules["off"] or (rule, quoted.casefold()) in seen and quoted:
            continue
        seen.add((rule, quoted.casefold()))
        kept.append((NOTE if medium == BULLET else level, rule, quoted, todo))
    return kept
