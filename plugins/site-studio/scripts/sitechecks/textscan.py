"""textscan.py -- the text of a published file that no visitor is shown: scripts, data, comments, attributes and every other file that holds text
(design-site-studio-handmade-sites section 8.4, dev 1274). Pure: it reads no config and reports nothing; `privacy.PrivacyChecks` does.

STABLE SIGNATURES:

  decode(data)                 -> the text of `data` when it is text (UTF-8, or UTF-16/32 with its mark), else None.
  read_text(path)              -> the same of a file, reading only its first block when that is no text (a film is not read whole).
  is_wide(data)                -> True when `data` starts with the mark of UTF-16 or UTF-32, which a plain UTF-8 reading turns to noise.
  html_comments(text)          -> [Comment(start, end, content)] of a page, as a browser ends them: `<!-->` and `<!--->` are empty, `--!>` closes, an
                               open one runs to the end, and `<!x>`, `<?x>` and `</ x>` are comments too. Python's parser differs from release to
                               release (3.9 reads on past `--!>`; both 3.9 and 3.14 read on past `<!-->`), so no verdict may rest on it.
  plain_comments(text, found)  -> `text` with each of those comments emptied and written so that every parser ends it there; lines keep their number.
  page_places(page)            -> [Place] of a parsed page: its inline scripts, inline styles, comments and unseen attributes. An svg file is read
                               as a page.
  file_places(rel, text)       -> [Place] of any other file, by its name.
  Place(text, line, where, how, look)   `where` is the words a finding uses; `line` is where `text` starts in the file; `how` is one of
                               PROSE, SCRIPT, DATA, PLAIN, FOLDED; `look` holds SHAPES (phone numbers and street addresses), HOME, EMAIL.
  hits(place, allowed)         -> [Hit(kind, value, label)], kind `phone`, `street`, `home` or `email`; `label` is " (in <where>, line <n>)".
  email_hits(text)             -> [(position, address)]: `shapes.email_hits`' addresses in linear time (that pattern is quadratic on a long word).
  term_place(text, term, norm) -> the label of the first line that holds the normalised `term`, or "" when it runs over a line end.

THE SHAPES are `shapes.py`'s own patterns. What is added is only what tells a private number from the numbers of a program (V4), because a
finding cannot be waived and a false one stops a publish:

  a line end, a tab or a written `\\n` parts two numbers, except in prose and XML, where a sentence may wrap;
  a longer run of numbers set apart in the same way is a drawing or a table (five or more, unless they are phone numbers one after another);
  a plain decimal, a number that goes on after a point, or one with letters on its end (but `x12`, `ext`) is a measure or an id;
  in a script a `+` number counts only after a quote, `>`, `:`, a space or at a line's start; and nowhere when it is a time zone, starts with 0, or
  is a bare round number of milliseconds;
  a seven-digit number needs its word (phone, call ...) right beside it in a script or data, not somewhere in the same call.

A HOME FOLDER is `/Users/<name>/`, `X:\\Users\\<name>\\` or `file:///<path>`. The same words inside a server's address (`/scim/v2` before them), a number in place of a
name, a shared folder, a placeholder and the user of GitHub's own runners name nobody.

PARTIAL: a number a script puts together, or one written with escapes, is not seen. Everything here is linear in the text: a bundle may be several
megabytes on one line."""

import bisect
import codecs
import html
import re
from collections import namedtuple

from sitechecks import shapes
from sitechecks.kinds import FOLDED_EXTS, JSON_EXTS, SCRIPT_EXTS, SITE_TEXT_EXTS, XML_EXTS

PROSE, SCRIPT, DATA, PLAIN, FOLDED = "prose", "script", "data", "plain", "folded"
SHAPES, HOME, EMAIL = "shapes", "home", "email"
SHOWN = 10                      # findings of one kind in one place; the last one says how many more there are
LONG_LINE = 300                 # past this a line number alone does not find the place
_FIRST_BLOCK = 65536

Place = namedtuple("Place", "text line where how look")
Hit = namedtuple("Hit", "kind value label")
Comment = namedtuple("Comment", "start end content")


# ---------------------------------------------------------------- bytes to text

_WIDE = ((codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"), (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"))


def is_wide(data):
    """See the module docstring."""
    return any(data.startswith(mark) for mark, _name in _WIDE)


def decode(data):
    """See the module docstring."""
    name = next((name for mark, name in _WIDE if data.startswith(mark)), "utf-8-sig")
    try:
        return data.decode(name)
    except UnicodeDecodeError:
        return None


def read_text(path):
    """See the module docstring."""
    with open(path, "rb") as fh:
        head = fh.read(_FIRST_BLOCK)
        if not is_wide(head):
            try:
                codecs.getincrementaldecoder("utf-8")().decode(head)
            except UnicodeDecodeError:
                return None
        return decode(head + fh.read())


# ---------------------------------------------------------------- comments, as a browser reads them

_COMMENT_END = re.compile(r"--!?>")
_TAG_NAME = re.compile(r"[A-Za-z][^\s/>]*")
_GAP = re.compile(r"[\s/]*")
_ATTR_NAME = re.compile(r"=?[^\s/>=]*")
_EQUALS = re.compile(r"\s*=\s*")
_UNQUOTED = re.compile(r"[^\s>]*")
_RAW_END = dict((n, re.compile(r"</%s(?=[\s/>])" % n, re.I)) for n in ("script", "style", "textarea", "title", "xmp", "iframe", "noembed", "noframes"))
_FOREIGN = ("svg", "math")


def _tag_end(text, pos):
    """The position after the `>` of the tag whose name ends at `pos`; the end of the text when it is never closed."""
    n = len(text)
    while True:
        pos = _GAP.match(text, pos).end()
        if pos >= n:
            return n
        if text[pos] == ">":
            return pos + 1
        pos = _ATTR_NAME.match(text, pos).end()
        eq = _EQUALS.match(text, pos)
        if not eq:
            continue
        pos = eq.end()
        quote = text[pos:pos + 1]
        if quote and quote in "\"'":
            pos = text.find(quote, pos + 1) + 1
            if not pos:
                return n
        else:
            pos = _UNQUOTED.match(text, pos).end()


def _until(text, i, close):
    """(where `close` starts, the position after it), both the end of the text when it never comes."""
    at = text.find(close, i)
    return (at, at + len(close)) if at >= 0 else (len(text), len(text))


def _comment_at(text, i):
    """The Comment that starts with the `<!--` at `i`."""
    start = i + 4
    for short in (">", "->"):
        if text.startswith(short, start):
            return Comment(i, start + len(short), "")
    m = _COMMENT_END.search(text, start)
    return Comment(i, m.end(), text[start:m.start()]) if m else Comment(i, len(text), text[start:])


def html_comments(text):
    """See the module docstring."""
    out, i, depth = [], text.find("<"), 0
    while i >= 0:
        after = i + 1
        closing = text.startswith("</", i)
        name = _TAG_NAME.match(text, i + 2 if closing else i + 1)
        if text.startswith("<!--", i):
            out.append(_comment_at(text, i))
            after = out[-1].end
        elif depth and text.startswith("<![CDATA[", i):
            after = _until(text, i, "]]>")[1]
        elif text.startswith(("<!", "<?"), i) or (closing and not name):
            at, after = _until(text, i, ">")
            if text[i + 2:i + 9].lower() != "doctype" and not text.startswith("</>", i):
                out.append(Comment(i, after, text[i + (1 if text[i + 1] == "?" else 2):at]))
        elif name:
            tag, after = name.group(0).lower(), _tag_end(text, name.end())
            if tag in _FOREIGN:
                depth = max(0, depth - 1) if closing else depth + (text[after - 2:after] != "/>")
            elif not closing and not depth and tag in _RAW_END:
                end = _RAW_END[tag].search(text, after)
                after = end.start() if end else len(text)
        i = text.find("<", after)
    return out


def plain_comments(text, found):
    """See the module docstring."""
    out, at = [], 0
    for c in found:
        out += [text[at:c.start], "<!--", "\n" * text.count("\n", c.start, c.end), "-->"]
        at = c.end
    return "".join(out + [text[at:]])


# ---------------------------------------------------------------- the places

_UNSEEN = re.compile(r"(?:data-.*|value|label|aria-(?!label\Z).*)\Z", re.S)          # `aria-label` is read with the visible text (`Page.attr_text`)
_REF = re.compile(r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});?")
_BOTH = (SHAPES, HOME)
_FILE_WORDS = ((".js", "the script"), (".mjs", "the script"), (".json", "the JSON"), (".webmanifest", "the web manifest"),
               (".map", "the source map"), (".xml", "the XML"))


def is_unseen(name):
    """True for an attribute whose value `page_places` reads."""
    return bool(_UNSEEN.match(name))


def _one_line_ref(m):
    return html.unescape(m.group(0)).replace("\n", " ").replace("\r", " ")


def _unescape(text):
    """`text` with its character references read; none becomes a line end, so a line keeps its number."""
    return _REF.sub(_one_line_ref, text) if "&" in text else text


def _comment_places(source, parsed):
    """The comments of `source` by the browser's reading and by the parser's (`parsed`, [(content, line)]), each once."""
    found, line, at = set(parsed), 1, 0
    for c in html_comments(source):
        line, at = line + source.count("\n", at, c.start), c.start
        found.add((c.content, line))
    return [Place(_unescape(content), line, "a comment", PROSE, _BOTH) for content, line in sorted(found, key=lambda f: (f[1], f[0]))
            if content.strip()]


def _only_between(text, opens, closes):
    """`text` with nothing left of it but line ends and what stands between `opens` and `closes`: a stylesheet's or an XML file's comments."""
    out, at, i = [], 0, text.find(opens)
    while i >= 0:
        end, after = _until(text, i + len(opens), closes)
        out += ["\n" * text.count("\n", at, i), text[i + len(opens):end], " "]
        at, i = after, text.find(opens, after)
    return "".join(out)


def page_places(page):
    """See the module docstring. `page` is a `page.Page`."""
    out = [Place(t, n, "an inline script", SCRIPT, _BOTH) for t, n in page.script_places]
    out += [Place(_only_between(t, "/*", "*/"), n, "a comment", PROSE, (HOME,)) for t, n in page.style_places]
    out += _comment_places(page.source, page.comment_places)
    return out + [Place(v, n, "the attribute %s" % name, PROSE, (SHAPES,)) for name, v, n in page.unseen]


def file_places(rel, text):
    """See the module docstring."""
    low = rel.lower()
    where = next((words for ext, words in _FILE_WORDS if low.endswith(ext)), "the file's text")
    more = () if low.endswith(SITE_TEXT_EXTS) else (EMAIL,)             # those kinds are read for addresses as they always were
    if low.endswith(".css"):
        return [Place(_only_between(text, "/*", "*/"), 1, "a comment", PROSE, (HOME,))]
    if low.endswith(XML_EXTS):
        return [Place(_unescape(text), 1, where, PROSE, (SHAPES,) + more), Place(_only_between(text, "<!--", "-->"), 1, "a comment", PROSE, (HOME,))]
    if low.endswith(SCRIPT_EXTS):
        return [Place(text, 1, where, SCRIPT, _BOTH + more)]
    if low.endswith(JSON_EXTS):
        return [Place(text, 1, where, DATA, _BOTH + more)]
    return [Place(text, 1, where, FOLDED if low.endswith(FOLDED_EXTS) else PLAIN, (SHAPES,) + more)]


# ---------------------------------------------------------------- what is private

_BREAKS = (("\n", "\0"), ("\r", "\0"), ("\t", "\0"), ("\\n", "\0\0"), ("\\r", "\0\0"), ("\\t", "\0\0"))
_AFTER_LETTERS = re.compile(r"(?!x\s?\d|ext)[A-Za-z_%]", re.I)
_DECIMAL = re.compile(r"\d+\.\d+\Z")
_BARE_ROUND = re.compile(r"\+\d{1,7}0{5}\Z")
_ZONE = re.compile(r"\+(?:0.*|\d{4} (?:19|20)\d\d)\Z", re.S)
_GENERIC_WORD = re.compile(r"(?:text|call|cell|mobile)\b", re.I)
_LOCAL_QUOTED = re.compile(r"(?i)\b(?:phone|tel|telephone|fax|whatsapp)\b[\\\"'`:=\s(]{1,8}([2-9]\d{2}[- ]\d{4})(?![\w.])")
_LOCAL_BESIDE = re.compile(r"(?i)\b(?:phone|call|tel|telephone|text|fax|cell|mobile|whatsapp)\b[a-z :#]{0,11}[ #]([2-9]\d{2}[- ]\d{4})(?![\w.])")
_NOBODY = frozenset(["shared", "public", "default", "default user", "all users", "user", "username", "user-name", "user_name", "yourname", "your-name",
                     "your_name", "yourusername", "you", "me", "name", "runner", "runneradmin"])
_MAC_HOME = re.compile(r"(?:(?<![\w.~%*)}\]$\\-])|(?<=\.\./\.\./\.\.))\\?/Users\\?/([\w.-]{1,64})\\?/")
_WINDOWS_HOME = re.compile(r"(?<![A-Za-z])[A-Za-z]:(?:\\{1,4}|/)Users(?:\\{1,4}|/)([^\\/:*?\"<>|%${}\x00-\x1f]{1,64})(?:\\{1,4}|/)", re.I)
_FILE_ADDRESS = re.compile(r"file:(?:\\?/){3}[\w~.%-][^\s\"'`<>)\\]{0,79}", re.I)
_FILE_USER = re.compile(r"/Users/([^/]*)", re.I)
_LOCAL_PART = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._%+-"
_AT_DOMAIN = re.compile(r"@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")


def _flat(text):
    """`text` with every line end, tab and written `\\n` made a character no shape crosses; no position moves."""
    for old, new in _BREAKS:
        text = text.replace(old, new)
    return text


def _in_a_run(text, m):
    """True when the ten digits of `m` are part of a longer run of numbers set apart in the same way: a drawing's coordinates, a table's row."""
    gaps = "".join(sorted(set(re.sub(r"[+\d()]", "", m.group(0)))))
    if not gaps or "(" in m.group(0):
        return False
    gap = "[%s]" % re.escape(gaps)
    before = re.search(r"(?:(?<!\d)\d{1,12}%s-?){1,12}\Z" % gap, text[max(0, m.start() - 160):m.start()])
    after = re.compile(r"(?:%s-?\d{1,12}){0,12}" % gap).match(text, m.end())
    numbers = re.findall(r"\d+", (before.group(0) if before else "") + m.group(0) + after.group(0))
    if len(numbers) < 5:
        return False
    sizes = [len(d) for d in numbers if d != "1"]                 # a country code 1 before a number
    return sizes != [3, 3, 4] * (len(sizes) // 3)


def _phones(text, how):
    """[(start, end, value)] of the phone numbers of `text` (already `_flat`, unless it is prose)."""
    out = []
    for m in shapes._PHONE_NANP.finditer(text):
        rest = text[m.end():m.end() + 4]
        if not (_DECIMAL.match(m.group(0)) or re.match(r"\.\d", rest) or (how != PROSE and _AFTER_LETTERS.match(rest)) or _in_a_run(text, m)):
            out.append(m.span() + (m.group(0),))
    for m in shapes._PHONE_INTL.finditer(text):
        before = text[m.start() - 1:m.start()] or " "
        if not (_BARE_ROUND.match(m.group(0)) or _ZONE.match(m.group(0)) or re.match(r"\.\d", text[m.end():m.end() + 2])
                or (how == SCRIPT and before not in "\"'`>:\0" and not before.isspace())):
            out.append(m.span() + (m.group(0),))
    if how in (SCRIPT, DATA):
        out += [m.span(1) + (m.group(1),) for rx in (_LOCAL_QUOTED, _LOCAL_BESIDE) for m in rx.finditer(text)]
    else:
        out += [m.span(1) + (m.group(1),) for m in shapes._PHONE_LOCAL.finditer(text) if "." not in m.group(1) or not _GENERIC_WORD.match(m.group(0))]
    return out


def _streets(text):
    return [m.span() + (m.group(0),) for rx in (shapes._STREET, shapes._POBOX, shapes._CITYZIP) for m in rx.finditer(text)]


def _somebody(name):
    return name.strip().lower() not in _NOBODY and any(c.isalpha() for c in name)


def _homes(text, flat):
    """[(start, end, value)] of the folders of a person's computer. A Windows path is read from `text`: its `\\n` is no line end."""
    out = [m.span() + (m.group(0),) for m in _MAC_HOME.finditer(flat) if _somebody(m.group(1))]
    out += [m.span() + (m.group(0),) for m in _WINDOWS_HOME.finditer(text) if _somebody(m.group(1))]
    for m in _FILE_ADDRESS.finditer(text):
        user = _FILE_USER.search(m.group(0))
        if not user or _somebody(user.group(1)):
            out.append(m.span() + (m.group(0),))
    return out


def email_hits(text):
    """See the module docstring."""
    out, floor, at = [], 0, text.find("@")
    while at >= 0:
        start = floor + len(text[floor:at].rstrip(_LOCAL_PART))
        m = _AT_DOMAIN.match(text, at) if start < at else None
        floor = m.end() if m else at + 1
        if m and text[start:floor].rsplit(".", 1)[-1].lower() not in shapes.FILE_EXT_TLDS:
            out.append((start, text[start:floor]))
        at = text.find("@", floor)
    return out


def _unfold(text):
    """(`text` with its folded lines joined, the positions in it where a line end was taken out): RFC 5545 and RFC 6350."""
    pieces, cuts, size = re.split(r"\r?\n[ \t]", text), [], 0
    for piece in pieces[:-1]:
        size += len(piece)
        cuts.append(size)
    return "".join(pieces), cuts


def _apart(found):
    """`found`, (start, end, value), in order, each that overlaps one before it left out."""
    out, end = [], 0
    for hit in sorted(found, key=lambda h: (h[0], -h[1])):
        if hit[0] >= end:
            out.append(hit)
            end = hit[1]
    return out


def hits(place, allowed=()):
    """See the module docstring. `allowed` holds the addresses, in lower case, a site publishes on purpose."""
    text, cuts = _unfold(place.text) if place.how == FOLDED else (place.text, [])
    if place.how in (SCRIPT, DATA):
        text = text.replace("\\u00a0", " ")
    flat = text if place.how == PROSE else _flat(text)
    found = []
    if SHAPES in place.look:
        found += [("phone", _apart(_phones(flat, place.how))), ("street", _apart(_streets(flat)))]
    if HOME in place.look:
        found.append((HOME, _apart(_homes(text, flat))))
    if EMAIL in place.look:
        found.append((EMAIL, [(at, at, e) for at, e in email_hits(text) if e.lower() not in allowed]))
    out = []
    for kind, spans in found:
        line, counted = place.line, 0
        for n, (start, _end, value) in enumerate(spans[:SHOWN], 1):
            line, counted = line + text.count("\n", counted, start), start
            column = start - text.rfind("\n", 0, start)
            label = "in %s, line %d" % (place.where, line + bisect.bisect_right(cuts, start))
            if column > LONG_LINE:
                label += ", character %d" % column
            if n == SHOWN and len(spans) > SHOWN:
                label += "; and %d more there" % (len(spans) - SHOWN)
            out.append(Hit(kind, value.strip(), " (%s)" % label))
    return out


def term_place(text, term, norm):
    """See the module docstring. `norm` is `shapes.norm_for_terms`, which made `term`."""
    return next(("(line %d)" % n for n, line in enumerate(text.split("\n"), 1) if term in norm(html.unescape(line))), "")
