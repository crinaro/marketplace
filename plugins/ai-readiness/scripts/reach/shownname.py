"""How a name found on disk may be shown (design 4, C1): as it is, or not at all.

A name that holds anything that looks like a secret, an address, an email or a path is `NOT_SHOWN` as a whole, so nothing
can be left over beside a part that was taken out. Any other name is shown in its NFKC form, a refused character as `?`,
at most `NAME_LIMIT` characters, with a note where its letters come from more than one script.
"""

import re
import unicodedata

from reach import detect

NAME_LIMIT = 60
READ_LIMIT = 240  # a longer name is not shown: nothing is gained by it, and every pattern then costs little
CUT = "\u2026"
NOT_SHOWN = "(a name not shown)"
MIXED = " (mixed scripts)"
ONE_SCRIPT = {"HIRAGANA": "CJK", "KATAKANA": "CJK", "HANGUL": "CJK", "KATAKANA-HIRAGANA": "CJK"}
SECRET, WEB, EMAIL, PATH, ADDRESS = "a secret", "a web address", "an email address", "a file path", "an IP address"
KINDS = {"a URL": WEB, "an email address": EMAIL, "a path": PATH, "an IP address": ADDRESS}

# Kept as typed, as a name may be one: a host alone (`db.example.com`), two parts with no extension (`owner/repo`), a word
# after `@` with no dot (`plugin@marketplace`), a file alone (`config.json`), a short number after a colon (`Edit:10`), a
# version (`v1.2.3.4`) and a time (`02:30:00`).
_HOST = r"(?:[\w-]+\.)+[^\W\d_]{2,}"
_IP = r"\d{1,3}(?:\.\d{1,3}){3}"
# An email's domain, of any script and with underscores (AI-SDLC read 397, low 3: an umlaut or an underscore in it).
_MAIL_DOMAIN = r"(?:[\w-]+\.)+[^\W\d_]{2,}"
_G = r"[0-9A-Fa-f]{1,4}"
_V6 = (r"(?:(?:%s:){7}%s|(?:%s(?::%s)*)?::(?:%s(?::%s)*)?(?::%s)?|(?:[0-9A-Fa-f]{0,4}:){2,7}%s)(?:%%[\w.-]+)?"
       % (_G, _G, _G, _G, _G, _G, _IP, _IP))
_PART = r"[\w.-]+"
# The rest of a path, to the first space: any mark but a space, less one bracket that closes it there.
_TAIL = r"\S*?(?=[)\]]?(?:\s|$))"
_TAILED = r"(?![)\]]+(?:\s|$))\S" + _TAIL
# U+3002 between two ASCII letters, digits or hyphens is a dot to a resolver (UTS 46; security read 430, L2: one that
# ends a sentence of another script stays): `intranet。corp。example` is `intranet.corp.example`
# (security read 428, L4; U+FF61, the halfwidth one, is U+3002 after the NFKC fold).
_IDEOGRAPHIC_STOP = re.compile(r"(?<=[A-Za-z0-9-])\u3002(?=[A-Za-z0-9-])")
# A whole number a system reads as an IPv4 address: 2^24 up to 2^32 - 1, standing alone.
_WHOLE_IP = re.compile(r"(?<![\w.:])\d{8,10}(?![\w.:])")
HIDDEN = (
    (re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://\S*"), "a URL"),
    (re.compile(r"[^\s@<>()\[\],;:\"'/]+:[^\s@]*@[^\s@]+"), "a URL"),
    (re.compile(r"[^\s@<>()\[\],;:\"'/]+@(?:%s|localhost\b|%s)" % (_MAIL_DOMAIN, _IP)), "an email address"),
    (re.compile(r"(?:(?i:www)\.%s\S*|(?:%s|%s)(?::\d{1,5}\b|[/?#])\S*|\[%s\](?::\d{1,5}\b)?\S*)" % (_HOST, _HOST, _IP, _V6)),
     "a URL"),
    (re.compile(r"(?<![\w.@:-])[^\W\d_][\w-]*:\d{3,5}\b(?!:|\.(?!\s|$))(?:/\S*)?"), "a URL"),
    (re.compile(r"(?:(?<![^\s=:\"'(\[,;])/|~[\w.-]*[\\/]|(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\[^\s\\]+\\|\$\{?[A-Za-z_]\w*\}?[\\/]"
                r"|%[A-Za-z_]\w*%[\\/])" + _TAILED), "a path"),
    (re.compile(r"(?<![A-Za-z0-9.])(?:%s)(?![A-Za-z0-9]|\.\d)|(?<![\w.:])(?:%s)(?![\w.:])" % (_IP, _V6)), "an IP address"),
    (re.compile(r"(?<![\w.:])0[xX][0-9A-Fa-f]{1,8}(?:\.(?:0[xX][0-9A-Fa-f]{1,8}|\d{1,10})){0,3}(?![\w.:])"), "an IP address"),
    (re.compile(r"(?<![~.\\/\w-])(?:\.{1,2}[\\/]%s|%s(?:[\\/]%s){2,}%s|%s[\\/][\w-]*\.[A-Za-z0-9]{1,8}(?![\w/\\])%s)"
                % (_TAILED, _PART, _PART, _TAIL, _PART, _TAIL)), "a path"),
    (re.compile(r"/[\w.-]+/" + _TAIL), "a path"),
)
# Marks that show nothing, taken out before a name is read. The direction marks are not among them: they change how the rest
# reads, so each is shown as `?`.
INVISIBLE = re.compile("[\u00ad\u034f\u115f\u1160\u2800\u17b4\u17b5\u180b-\u180f\u200b-\u200d\u2060-\u2065\u206a-\u206f"
                       "\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufff8\U0001bca0-\U0001bca3\U0001d173-\U0001d17a"
                       "\U000e0000-\U000e0fff]")
BAD_CHARACTER = re.compile(
    "[\x00-\x1f\x7f-\x9f\u2028-\u2029\xad\u0600-\u0605\u061c\u06dd\u070f\u0890-\u0891\u08e2\u180e"
    "\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufeff\ufff9-\ufffb\U000110bd\U000110cd"
    "\U00013430-\U0001343f\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e007f"
    "\ud800-\udfff\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]")


def _forms(text):
    """The ways a text is read before it is judged: as written, folded, and without the marks that show nothing."""
    raw = unicodedata.normalize("NFC", text)
    folded = unicodedata.normalize("NFKC", raw)
    bare = " ".join(INVISIBLE.sub("", folded).split())
    return raw, folded, BAD_CHARACTER.sub("?", INVISIBLE.sub("?", folded)), bare


def private_kind(text):
    """What private kind of thing a text holds, or None. A text that is too long to judge cheaply is judged in pieces."""
    for form in _forms(text):
        if detect.scan(form):
            return SECRET
    plain = _IDEOGRAPHIC_STOP.sub(".", BAD_CHARACTER.sub("?", _forms(text)[3]))
    for pattern, kind in HIDDEN:
        if pattern.search(plain):
            return KINDS[kind]
    if any(1 << 24 <= int(found.group()) < 1 << 32 for found in _WHOLE_IP.finditer(plain)):
        return ADDRESS
    return None


def _scripts(text):
    """How many scripts a text's letters are written in, by the first word of each letter's Unicode name."""
    found = set()
    for character in text:
        if character.isalpha():
            script = unicodedata.name(character, "UNKNOWN").split(" ")[0]
            found.add(ONE_SCRIPT.get(script, script))
    return len(found)


def shown(name, most=NAME_LIMIT):
    """A name as the report may show it."""
    name = str(name)
    if len(name) > READ_LIMIT or private_kind(name):
        return NOT_SHOWN
    text = _IDEOGRAPHIC_STOP.sub(".", BAD_CHARACTER.sub("?", _forms(name)[3]))
    if not text.strip("? "):
        return NOT_SHOWN
    mark = MIXED if _scripts(text) > 1 else ""
    limit = most - len(mark)
    return (text if len(text) <= limit else text[:limit - 1].rstrip() + CUT) + mark


def shown_path(path, home, most=NAME_LIMIT):
    """A folder or file as the report may show it: `~` for the home folder, each part by the same rule."""
    if path == home:
        return "~"
    lead, rest = ("~/", path[len(home) + 1:]) if home and path.startswith(home + "/") else ("/", path.lstrip("/"))
    return lead + "/".join(shown(part, most) for part in rest.split("/") if part)
