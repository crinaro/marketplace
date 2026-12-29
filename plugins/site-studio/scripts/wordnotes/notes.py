"""The wording suggestions for one page (dev 1269).

    suggestions(text, path, resume=False)   [(line, rule, quoted text)], in page order. `resume` adds the bullet points for the resume source.
    fresh(new, old)                         the ones in `new` that `old` does not already hold: what was on the page before is never named
    say(finding)                            one suggestion as text

The lists are English. A page mostly in another script gives nothing, and `other_script` says so, for the caller to print.
"""
import collections
import functools
import re
import unicodedata

from wordnotes import lists
from wordnotes.pagetext import prose

_NUMBER_L = r"(?:\d[\d,.:]*\s?(?:%|[KMBkmbx]|[ap]\.?m\.?|st|nd|rd|th|[a-d])?|\b(?:noon|midnight))$"
_NUMBER_R = r"[$€£§#]?\d|(?:noon|midnight)\b"
_DAY = r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun|Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sep|Oct|Nov|Dec|Q[1-4]|H[12]|Spring|Summer|Fall|Autumn|Winter)[a-z]*\.?"
_NAME_L, _NAME_R = r"\b[A-Z][\w.&'’]+$", r"[A-Z][\w&'’]+"
_OPEN_END = re.compile(r"\s?(?:present|now|today)\b", re.I)
_HYPHEN = re.compile(r"(?<=[^\s|])[ \t]+(--?)[ \t]+(?=[^\s|])|(?<=\w)(--)(?=\w)")
_NOT_JUST = re.compile(r"\b(?:not|\w+n['’]t)\s+(?:just|only|merely|simply)\b[^.?!\n]{0,120}?\bbut\b", re.I)
_ITEM = r"[\w'’%$-]+(?:[ \t][\w'’%$-]+){0,3}"
_THREES = re.compile(r"\b%s,[ \t]%s,?[ \t]and[ \t](?!(?:I|we|you|[hs]h?e|they|it)\b)[\w'’-]+" % (_ITEM, _ITEM))
_ING = re.compile(r",\s+(?:resulting|ensuring|enabling|allowing|driving|leading|improving|helping|highlighting|showcasing|underscoring|fostering|"
                  r"reflecting|demonstrating|cutting)\b[^.?!\n]*", re.I)
_BREAK = re.compile(r"(?<=[.!?:])\s+|\n[ \t]*\n|\n[ \t]*[-*+#|][ \t]*")
_BULLET = re.compile(r"^[ \t]*[-*+][ \t]+(.+(?:\n[ \t]+(?![-*+][ \t])\S.*)*)", re.M)
_PRONOUN = re.compile(r"\b(?:I|I['’](?:m|ve|d|ll)|[Mm]y)\b")
_ADJECTIVE = (r"(?:[A-Za-z]+-[A-Za-z]+(?:-[A-Za-z]+)*|[A-Za-z]+(?:ive|ous|ful|able|ible|ic|less|ary)|strong|deep|broad|senior|seasoned|skilled|talented|"
              r"experienced|driven|complex|smart|bold|agile|global)")
_STACKED = re.compile(r"\b%s,[ \t]%s,?[ \t](?:and[ \t])?%s[ \t][A-Za-z]+" % (_ADJECTIVE, _ADJECTIVE, _ADJECTIVE), re.I)
_COUNTED = re.compile(r"\d|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?|hundreds?|thousands?|millions?|half|double[ds]?|"
                      r"tripled?)\b", re.I)


@functools.lru_cache(maxsize=None)
def _phrases(which):
    """One pattern for a list: any case, any run of white space, a hyphen or a space in a hyphenated word."""
    forms = sorted((f for w in getattr(lists, which) for f in w), key=len, reverse=True)
    one = [re.escape(f).replace(r"\ ", r"\s+").replace(r"\-", r"[-‐‑\s]") for f in forms]
    return re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(one), re.I)


def _is_range(text, start, end, spaced):
    """The dash joins two ends of a range ("2019–2022", "Mar 2020 – Present") or two names."""
    left, right = text[:start], text[end:]
    if _OPEN_END.match(right):
        return True
    near, far = left[-40:].rstrip(), right[:40].lstrip()
    ends = (re.search(_NUMBER_L, near) or re.search(r"\b%s$" % _DAY, near)) and (re.match(_NUMBER_R, far) or re.match(_DAY, far))
    return bool(ends or not spaced and re.search(_NAME_L, near) and re.match(_NAME_R, far))


def _around(text, at):
    """A few words round `at`, from its own sentence only: the same words wherever the paragraph moves to."""
    left = _BREAK.split(text[max(0, at - 80):at])[-1].split()[-3:]
    right = _BREAK.split(text[at:at + 80])[0].split()[:4]
    glue = " " if text[at:at + 1].isspace() or text[:at][-1:].isspace() else ""
    return (" ".join(left) + glue + " ".join(right)).strip()


def _marks(text):
    out = [("em-dash", m.start()) for m in re.finditer("—", text)]
    for m in re.finditer("–", text):
        spaced = text[m.end():m.end() + 1].isspace() or text[:m.start()][-1:].isspace()
        if not _is_range(text, m.start(), m.end(), spaced):
            out.append(("en-dash", m.start()))
    out += [("dash", m.start()) for m in _HYPHEN.finditer(text) if not _is_range(text, m.start(), m.end(), True)]
    return out + [("semicolon", m.start()) for m in re.finditer(";", text)] + [("exclamation", m.start()) for m in re.finditer("!", text)]


def _words(text):
    out, taken = [], []
    for rule, which in (("word", "PLAIN"), ("weigh", "WEIGH")):
        for m in _phrases(which).finditer(text):
            before = re.search(r"[\w'’]+[ \t]+$", text[max(0, m.start() - 40):m.start()])
            named = m.group(0)[0].isupper() and before          # capitalised mid-sentence: a name
            if not named and not any(a < m.end() and m.start() < b for a, b in taken):
                taken.append(m.span())
                out.append((rule, m.start(), m.group(0)))
    return out


def _shapes(text):
    out = [("not-just", m.start(), m.group(0)) for m in _NOT_JUST.finditer(text)]
    out += [("threes", m.start(), m.group(0)) for m in list(_THREES.finditer(text))[1:]]
    return out + [("ing-ending", m.start(), m.group(0).lstrip(", ")) for m in _ING.finditer(text)]


def _bullets(text):
    out = []
    for m in _BULLET.finditer(text):
        words = " ".join(m.group(1).split()[:6])
        if not _COUNTED.search(m.group(1)):
            out.append(("no-number", m.start(1), words))
        if _PRONOUN.search(m.group(1)):
            out.append(("pronoun", m.start(1), words))
        out += [("adjectives", m.start(1) + s.start(), s.group(0)) for s in _STACKED.finditer(m.group(1))]
    return out


def other_script(text, path):
    letters = [c for c in prose(text, path) if c.isalpha()]
    foreign = sum(1 for c in letters if not unicodedata.name(c, "").startswith("LATIN"))
    return foreign * 2 > len(letters)


def suggestions(text, path, resume=False):
    if other_script(text, path):
        return []
    body = prose(text, path)
    found = [(rule, at, _around(body, at)) for rule, at in _marks(body)] + _words(body) + _shapes(body) + (_bullets(body) if resume else [])
    return [(body.count("\n", 0, at) + 1, rule, " ".join(quoted.replace("\ue000", "").split())) for rule, at, quoted in sorted(found, key=lambda f: f[1])]


def fresh(new, old):
    """Each suggestion of `new` beyond as many of the same rule and words as `old` holds. A moved or rewrapped line is not new."""
    before = collections.Counter((rule, quoted) for _line, rule, quoted in old)
    out = []
    for finding in new:
        if before[finding[1:]]:
            before[finding[1:]] -= 1
        else:
            out.append(finding)
    return out


def say(finding):
    _line, rule, quoted = finding
    label, todo = lists.RULES[rule]
    return "%s: \"%s\"; %s" % (label, quoted, todo) if quoted else "%s; %s" % (label, todo)
