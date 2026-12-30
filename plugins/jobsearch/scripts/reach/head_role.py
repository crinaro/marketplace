"""head_role: which words of a title name SOMEONE ELSE'S job (jobsearch 0.106.0, public 360, criterion S1).

"Executive Assistant to the Chief Technology Officer" is an assistant's job, not the officer's. A target title that stands in the part of a title that
says whom the job serves is not what the job is, so `matches` does not count it. `profile._matching_target`, the one matcher the screen, the first look
and the feed poller share, asks here.

    matches(title, target)   True when the target's words stand in the title, in order, and are not someone else's
    own_part(title)          the title without the someone else's part ("CTO, Office of the CEO" -> "CTO, "), for `reach/c_level.components`

SOMEONE ELSE'S words are the ones after one of these, up to the end of that part of the title (a comma, a spaced dash, `|`, `:`, `;` or a bracket ends it):
    office of the / office of <an officer> ... · to the / to our / to a ... · for the ...
    <a role that serves another> to ...   (`SERVES`: assistant, chief of staff, advisor, deputy, and the like)
After an assistant's `to`, a comma does not end it: "Executive Assistant to the CEO, CTO" serves both. "Senior Manager to Director, Engineering" is a
range of levels, not a servant, and still matches both. "Office of Innovation" is a department, not a person, and still matches "Innovation".

The target's FIRST word decides: a target that itself says whom it serves ("Chief of Staff to the CEO", "Executive Assistant") matches as before. The
title is read raw, because the normalized form has lost the commas and dashes. Vocabulary is `capture_identity.abbrev`'s (`exact_form`).

Pure. Python 3.9+, standard library only."""

import re

from capture_identity import abbrev
from reach.c_level import ABBREVIATIONS as C_LEVEL

SERVES = frozenset({"assistant", "ea", "advisor", "adviser", "aide", "deputy", "secretary", "counselor", "counsellor", "liaison", "partner",
                    "coordinator", "delegate", "reporting", "reports"})
OFFICERS = frozenset(C_LEVEL) | {"chief", "ceo", "coo", "cfo", "cmo", "president", "chairman", "chair", "vp", "evp", "svp"}
_OWNERS = frozenset({"the", "our", "a", "an", "its", "their"})
_PART = re.compile(r"[^\W_]+(?:['’][^\W_]+)?|&|[,;:|()\[\]]|(?<=\s)[-–—](?=\s)")
_COMMA = ","
OPENS, THEIRS = "opens", "theirs"


def _tokens(title):
    """`[(word, start, end)]` in order; `word` is None for a mark that ends a part of the title, and `,` for a comma."""
    out = []
    for m in _PART.finditer(str(title or "")):
        t = m.group(0).casefold()
        if t == "&" or t[0].isalnum():
            out.append((t, m.start(), m.end()))
        else:
            out.append((_COMMA if t == _COMMA else None, m.start(), m.end()))
    return out


def _opens(words, i):
    """How many tokens of the phrase at `i` say "what follows is someone else's", or 0."""
    w = words[i]
    after = words[i + 1] if i + 1 < len(words) else None
    if w == "office" and after == "of" and i + 2 < len(words) and words[i + 2] in _OWNERS | OFFICERS:
        return 2
    if w == "to" and after in _OWNERS or w == "for" and after == "the":
        return 2
    if w == "to" and i and (words[i - 1] in SERVES or words[max(0, i - 3):i] == ["chief", "of", "staff"]):
        return 1
    return 0


def _marked(title):
    """`[(word, start, end, tag)]`: `tag` is THEIRS on a word of someone else's part, OPENS on the words that open it, None on the job's own."""
    toks = _tokens(title)
    words = [t[0] for t in toks]
    out, theirs, through_commas = [], False, False
    skip = 0
    for i, (w, a, b) in enumerate(toks):
        if w is None or (w == _COMMA and not through_commas):
            theirs = through_commas = False
        elif w != _COMMA and not theirs and not skip:
            skip = _opens(words, i)
            if skip:
                theirs = True
                through_commas = w == "to" and i > 0 and words[i - 1] in ("assistant", "ea")
        out.append((w, a, b, (OPENS if skip else THEIRS) if theirs else None))
        skip = max(0, skip - 1)
    return out


def matches(title, target):
    """True when `target`'s normalized words stand in `title`'s, in order and side by side, starting at a word that is the job's own."""
    want = abbrev.exact_form(target).split()
    have = []
    for w, _a, _b, tag in _marked(title):
        if w and w != _COMMA:
            have.extend((x, tag) for x in abbrev.exact_form(w).split())
    n = len(want)
    return bool(n) and any(have[i][1] != THEIRS and [w for w, _tag in have[i:i + n]] == want for i in range(len(have) - n + 1))


def own_part(title):
    """`title` with someone else's part cut out, its commas and other marks kept."""
    text, out, last = str(title or ""), [], 0
    for _w, a, b, tag in _marked(title):
        if tag:
            out.append(text[last:a])
            last = b
    return "".join(out) + text[last:]
