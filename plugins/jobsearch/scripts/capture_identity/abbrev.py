"""abbrev: the title vocabulary of the duplicate matchers, in one place (jobsearch 0.97.0, dev 1136; docs/design-jobsearch-0.97.0.md 3.9).

Two questions are asked of a pair of titles, and they are NOT the same question:

    exact_form(title)   the form the AUTOMATIC matchers compare (`pipeline_index.normalize_title`, dev #670): case, punctuation and the `EXACT`
                        abbreviations. Two titles equal in this form are one role, and a passed role stays passed. Unchanged by 0.97.0.
    compare(a, b)       how near two titles are, for a QUESTION to the person and never a merge: the titles are cut to a `core` (a trailing
                        place, seniority and prefix words, levels and filler removed; every abbreviation expanded) and the cores are compared.

`SIBLING_ONLY` and the C-level set (`reach.c_level.ABBREVIATIONS`, the one table 1142's title clause already reads) widen only the second
question: a profile whose `CTO` row was passed on does not start auto-matching `Chief Technology Officer` because of this release.

THE SHAPES a near pair takes (the `shape` of a `sibling` ask, design 4.4):

    abbreviation   the cores are equal once every abbreviation is expanded, and were not equal before ("Sr. Eng. Mgr, Platform" and "Senior Engineering Manager, Platform")
    subset         one core's words are a part of the other's ("Director, Data Platform" and "Director, Data Platform Engineering"), or the cores
                   are equal and only seniority, a level, a place or the order differs
    overlap        neither is a part of the other, and `difflib.SequenceMatcher(None, a, b).ratio()` over the two cores is at least `OVERLAP_RATIO`

`OVERLAP_RATIO` (0.80) and `MIN_CORE_WORDS` (a part-of match needs a core of two words or more, so "Manager" is not a part of every manager role) are
OURS, UNDETERMINED until measured on real profiles: difflib's own documentation calls a ratio over 0.6 a close match, and a question the person answers
once costs less than a role presented as new. A word the tables do not hold is compared as written. Ambiguous short forms ("dev") stay out, as in `EXACT`.

Takes titles, returns words and a shape; imports `difflib` and `re` and the C-level table. Python 3.9+, standard library only."""

import difflib
import re

from capture_identity import identity
from reach.c_level import ABBREVIATIONS as C_LEVEL

# dev #670 -- job-title abbreviations, expanded to full words so "Sr. Eng Manager" and "Senior Engineering Manager" compare equal. Deliberately short
# and fixed (the O*NET alternate-titles data is a whole taxonomy, a dependency decision). Moved here, unchanged, from `pipeline_index.py`.
EXACT = {
    "sr": "senior", "jr": "junior", "eng": "engineering", "engr": "engineer",
    "mgr": "manager", "mngr": "manager", "dir": "director",
    "vp": "vice president", "svp": "senior vice president",
    "evp": "executive vice president", "avp": "assistant vice president",
    "asst": "assistant", "assoc": "associate", "ops": "operations", "mktg": "marketing",
    "&": "and",
}
SIBLING_ONLY = {"swe": "software engineer"}                    # dev 1136: a question, never an automatic match
SENIORITY = frozenset({"senior", "lead", "principal", "staff", "associate", "interim"})
RAW_SENIORITY = SENIORITY | {"sr"}                             # the same words before any expansion
FILLER = frozenset({"of", "the"})
LEVEL = re.compile(r"^(?:i{1,3}|iv|vi?|[1-9])$")               # a roman or numeric level: I, II, III, IV, V, VI, 1-9
PRODUCT_WORDS = frozenset({"product", "program"})
OVERLAP_RATIO = 0.80
MIN_CORE_WORDS = 2
_SPLIT = re.compile(r"[^\w&]+")


def _words(text):
    return [w for w in _SPLIT.split(str(text or "").casefold().replace("&", " & ")) if w]


def exact_form(title):
    """casefold, punctuation to spaces, `EXACT` abbreviations expanded, whitespace collapsed ('' for none, which never matches anything)."""
    out = []
    for w in _words(title):
        out.extend(EXACT.get(w, w).split())
    return " ".join(out)


def _expanded(title):
    """The words of `title` with every abbreviation of every table expanded. `pm` expands only beside `product` or `program` (it is `manager` there)."""
    ws, out = _words(title), []
    for i, w in enumerate(ws):
        if w == "pm":
            beside = {ws[j] for j in (i - 1, i + 1) if 0 <= j < len(ws)}
            out.append("manager" if beside & PRODUCT_WORDS else w)
            continue
        out.extend((EXACT.get(w) or SIBLING_ONLY.get(w) or C_LEVEL.get(w) or w).split())
    return out


def _drop(words, seniority):
    """`words` without seniority and prefix words (`head of` as a pair), levels and filler."""
    out, i = [], 0
    while i < len(words):
        w = words[i]
        if w == "head" and i + 1 < len(words) and words[i + 1] == "of":
            i += 2
            continue
        if w not in seniority and w not in FILLER and not LEVEL.match(w):
            out.append(w)
        i += 1
    return out


def core(title):
    """The comparison core of `title`: the title without a trailing place, abbreviations expanded, seniority, levels and filler removed. [] for none."""
    return _drop(_expanded(identity.title_core(title)), SENIORITY)


def raw_core(title):
    """The same cut with NO abbreviation expanded: what two titles share before the tables help."""
    return _drop(_words(identity.title_core(title)), RAW_SENIORITY)


def compare(a_title, b_title):
    """`(shape, ratio)`: `shape` is `equal` (the same words in the same order, case and punctuation aside: the automatic matchers' own case), `abbreviation`, `subset`, `overlap`, or None when the titles are
    not near. `ratio` is the SequenceMatcher ratio of the two cores (0.0 when either has none). Never raises."""
    wa, wb = _words(a_title), _words(b_title)
    if not wa or not wb:
        return None, 0.0
    ca, cb = core(a_title), core(b_title)
    if not ca or not cb:
        return None, 0.0
    if wa == wb:
        return "equal", 1.0                 # the same words in the same order: the automatic matchers' case, not a question
    ratio = difflib.SequenceMatcher(None, " ".join(ca), " ".join(cb)).ratio()
    sa, sb = set(ca), set(cb)
    if sa == sb:
        return ("abbreviation" if set(raw_core(a_title)) != set(raw_core(b_title)) else "subset"), ratio
    small, big = sorted((sa, sb), key=len)
    if small < big and len(small) >= MIN_CORE_WORDS:
        return "subset", ratio
    if ratio >= OVERLAP_RATIO and len(small) >= MIN_CORE_WORDS:
        return "overlap", ratio
    return None, ratio


def shape(a_title, b_title):
    """The near-pair shape of two titles that are NOT the same title, else None: `compare` without `equal`."""
    found, _ = compare(a_title, b_title)
    return None if found == "equal" else found
