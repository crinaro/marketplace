"""places: where in a page a value stands, and how it is written there (design-site-studio-handmade-sites section 6.3, dev 1274;
design-site-studio-full-site section 4.6, dev 1293).

A value is plain text. Written into the wrong place it can run a script on a visitor's page, so this module lists the places that are ALLOWED and
refuses every other by name; it never lists dangerous ones. A forgotten attribute stops a build, which is easy to add later.

STABLE SIGNATURES:

  Places(at_root, schema=13)     one page being put together, fed from its first character to its last, in order, as it will be published.
                                 `at_root` is `SiteConfig.served_at_root()`: whether an address may start with `/`. `schema` is
                                 the site's: from 14 a value may also stand in a `style` and in the attributes of a custom element.
    .text(html)                  the page's own markup, with every older token already printed.
    .value(plain, at, what)      -> the escaped text to publish for the plain text `plain`, or a refusal naming the place. `what` is the form as
                                 written, such as `{{value:title}}`; `at` is where it is written (`calls.At`, or any object with
                                 `.error(message, fix)` that returns the exception to raise).
    .allow(at, what)             -> what a value would be in the current place ("words", "text", "address", "style" or "custom"), or the refusal `.value` makes.
    .between(at, what)           refuses unless the page stands between two tags: for a call, `{{content}}`, a menu, and the end of each file.
    .place()                     -> the current place in words: `between tags`, `the attribute "href" of <a>`, `a script`.
  decode_refs(text)              -> `text` with its character references read once, as a browser reads them in a quoted attribute.
  has_control(text)              -> True when `text` holds a control character or a line end.
  CLOSED_TAGS                    the elements none of whose attributes takes a value.
  TEXT_ATTRS, ADDRESS_ATTRS      the lists; `aria-*` and `data-*` are text attributes too.

THE RULES. Between tags, in `<title>` and in a quoted text attribute a value is escaped (`&`, `<`, `>`, both quotes, and `{`, so no token can appear).
A quoted address attribute is checked when it closes, as a browser will read it: the whole address, the page's own text and older tokens included,
with character references read. It must be `https:`, `mailto:`, `#`, relative or, at a root, `/`, and not empty. A value that is only part of it, or
stands in `srcset`, may hold only letters, digits, `-`, `_`, `.`, `~` and `/`, and may make no `..` segment. Nothing is re-encoded.

In a quoted `style` (schema 14) a value is one of `css`'s few kinds and stands where `css` says. In the tag of a custom element (schema 14) any attribute
named in small letters, digits and hyphens takes a value as text, but for those libraries run as code (`on...`, `x-`, `v-`, `hx-`), and the whole
attribute may not start with a scheme other than `https:` or `mailto:`.

The reader follows the WHATWG tokenizer. Where svg or an unclosed comment would make a browser disagree with it, it takes the stricter reading."""

import html
import re
from html.entities import html5

from configschema.sitetext import CONTROL_RE
from contentmodel.links import url_as_browser_reads
from pageparts import css

TEXT_ATTRS = frozenset(["alt", "title", "content", "placeholder", "label", "value", "class", "id", "for", "name", "lang", "datetime", "width",
                        "height", "role"])
ADDRESS_ATTRS = frozenset(["href", "src", "srcset", "action", "formaction", "poster", "cite", "data", "xlink:href"])
CLOSED_TAGS = frozenset(["script", "style", "base"])          # no attribute of these takes a value
_RAW_TAGS = frozenset(["script", "style", "title", "textarea", "xmp", "iframe", "noembed", "noframes", "plaintext"])
# A custom element's name starts with a letter and holds a hyphen, but for these, which HTML keeps for SVG and MathML.
_CUSTOM_TAG = re.compile(r"[a-z][^ \t\n\f\r/>]*-")
_NOT_CUSTOM = frozenset(["annotation-xml", "color-profile", "font-face", "font-face-src", "font-face-uri", "font-face-format", "font-face-name", "missing-glyph"])
_CUSTOM_ATTR = re.compile(r"(?!on|x-|v-|hx-)[a-z][a-z0-9-]*\Z")
_PREFIXED = re.compile(r"(?:aria|data)-[a-z0-9._-]+\Z")
_PART_CHARS = re.compile(r"[A-Za-z0-9_.~/-]*\Z")
_REF = re.compile(r"&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[A-Za-z][A-Za-z0-9]*;?)(=?)")
_OPEN_REF = re.compile(r"&#?[A-Za-z0-9]*\Z")
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
_SPACE = " \t\n\f\r"
_TAG_IN_TITLE = re.compile(r"<[A-Za-z/!?]")
_FIX_PLACE = "put it between tags, in the page's title, or in a quoted attribute that takes text or an address; write anything else in the file itself"
_FIX_ADDRESS = "write a full https: or mailto: address, or a relative one ({{link:page}} makes one)"


def _lower(c):
    """`c` in lower case when it is an ASCII letter: HTML folds no other (the Kelvin sign is not a `k`)."""
    return c.lower() if c.isascii() else c


def has_control(text):
    """See the module docstring."""
    return bool(CONTROL_RE.search(text))


def _ref(m):
    body, equals = m.group(1), m.group(2)
    if body[0] == "#":
        number = int(body[2:].rstrip(";"), 16) if body[1] in "xX" else int(body[1:].rstrip(";")[:12])
        if 0x80 <= number <= 0x9F:                                      # the Windows-1252 readings, which `html` knows
            char = html.unescape("&#%d;" % number)
        else:
            char = "\ufffd" if number == 0 or number > 0x10FFFF or 0xD800 <= number <= 0xDFFF else chr(number)
        return char + equals
    if body in html5 and (body.endswith(";") or not equals):
        return html5[body] + equals
    return m.group(0)


def decode_refs(text):
    """See the module docstring. A name with no `;` is read only when it stands whole and no `=` follows (`?a=1&copy=2` keeps its text)."""
    return _REF.sub(_ref, text)


def _escaped(plain, before):
    """`plain` as text or as a quoted attribute's value. When `before`, the markup it follows, ends in an open `&`, `&#1` or `&am`, the first
    character is written as a reference, so the two never join into one."""
    if not plain:
        return ""
    text = html.escape(plain[1:], quote=True).replace("{", "&#123;")
    if _OPEN_REF.search(before):
        return "&#%d;" % ord(plain[0]) + text
    return html.escape(plain[0], quote=True).replace("{", "&#123;") + text


class _Held(object):
    """One value in an attribute: what it is, where it is written, its plain text."""

    def __init__(self, plain, at, what):
        self.plain, self.at, self.what = plain, at, what


class Places(object):
    """See the module docstring. Each `_in_<state>` method reads `s` from `i` and returns the index it stopped at."""

    def __init__(self, at_root=False, schema=13):
        self.at_root, self.schema = at_root, schema
        self.state = "data"
        self.buf = ""            # what a comment, a declaration or a raw element holds so far
        self.raw = ""            # the raw element the page is in
        self.tag = ""
        self.closing = False     # the tag is an end tag
        self.attr = ""
        self.attrs = set()
        self.quote = ""
        self.pieces = []         # the open attribute: (markup, _Held or None)
        self.in_tag = []         # every _Held of the open tag
        self.tail = ""           # the last characters written between tags, for `_escaped`

    # ---- what the caller asks
    def text(self, markup):
        """See the module docstring."""
        i = 0
        while i < len(markup):
            i = getattr(self, "_in_" + self.state)(markup, i)

    def place(self):
        """See the module docstring."""
        if self.state == "data":
            return "between tags"
        if self.state == "raw":
            return {"title": "a title", "script": "a script", "style": "a style"}.get(self.raw, "<%s>" % self.raw)
        if self.state in ("comment", "bogus", "markup", "cdata"):
            return "a comment or a declaration"
        if self.state in ("tagopen", "endopen", "tagname"):
            return "a tag name"
        if self.state in ("quoted", "unquoted", "beforevalue"):
            kind = "" if self.state == "quoted" else "unquoted "
            return "the %sattribute \"%s\" of <%s%s>" % (kind, self.attr, "/" if self.closing else "", self.tag)
        return "the tag <%s%s>, outside a quoted attribute" % ("/" if self.closing else "", self.tag)

    def between(self, at, what):
        """See the module docstring."""
        if self.state != "data":
            raise at.error("%s stands in %s; it may stand only between tags" % (what, self.place()),
                           fix="move it between two tags; to fill an attribute or a title, use a value")

    def value(self, plain, at, what):
        """See the module docstring."""
        if has_control(plain):
            raise at.error("%s holds a control character or a line end" % what, fix="write it as one plain line of text")
        kind = self.allow(at, what)
        if self.state == "data":
            out = _escaped(plain, self.tail)
            self.tail = (self.tail + out)[-40:]
            return out
        if self.state == "raw":
            out = _escaped(plain, self.buf[-40:])
            self.buf += out
            return out
        fault = css.value_fault(plain) if kind == "style" else None
        if fault:
            raise at.error("%s is %r in %s: %s" % (what, plain, self.place(), fault), fix="give " + css.ALLOWED)
        held = _Held(plain, at, what)
        out = _escaped(plain, "".join(p[0] for p in self.pieces))
        self.pieces.append((out, held))
        self.in_tag.append(held)
        return out

    def allow(self, at, what):
        """See the module docstring."""
        if self.state == "data" or (self.state == "raw" and self.raw == "title" and not _TAG_IN_TITLE.search(self.buf)):
            return "words"
        kind = self._kind(14) if self.state == "quoted" and not self.closing and self.tag not in CLOSED_TAGS else None
        if kind is None or (self.schema < 14 and self._kind(self.schema) is None):
            raise at.error("%s stands in %s, where a value is not allowed%s" % (what, self.place(), " below \"schema\": 14" if kind else ""),
                           fix="set \"schema\": 14 (`build.py raise-schema --to 14`), or write it in the file itself" if kind else _FIX_PLACE)
        return self._kind(self.schema)

    def _kind(self, schema):
        """What a value is in the open attribute: "text", "address" and, from schema 14, "style" or "custom"; None when it takes none."""
        if self.attr in ADDRESS_ATTRS:
            return "address"
        if schema >= 14 and self.attr == "style":
            return "style"
        text = self.attr in TEXT_ATTRS or bool(_PREFIXED.match(self.attr))
        if schema >= 14 and _CUSTOM_TAG.match(self.tag) and self.tag not in _NOT_CUSTOM:
            return "custom" if text or _CUSTOM_ATTR.match(self.attr) else None
        return "text" if text else None

    # ---- between tags
    def _in_data(self, s, i):
        j = s.find("<", i)
        if j < 0:
            self.tail = (self.tail + s[i:])[-40:]
            return len(s)
        self.tail, self.state = "", "tagopen"
        return j + 1

    def _in_tagopen(self, s, i):
        c = s[i]
        if c == "!":
            self.state, self.buf = "markup", ""
            return i + 1
        if c == "/":
            self.state = "endopen"
            return i + 1
        if c.isalpha() and c.isascii():
            return self._start_tag(False, i)
        self.state = "bogus" if c == "?" else "data"
        return i

    def _in_endopen(self, s, i):
        if s[i].isalpha() and s[i].isascii():
            return self._start_tag(True, i)
        self.state = "bogus"
        return i

    def _start_tag(self, closing, i):
        self.state, self.closing, self.tag, self.attr = "tagname", closing, "", ""
        self.attrs, self.in_tag = set(), []
        return i

    def _in_markup(self, s, i):
        self.buf += s[i]
        if self.buf == "--":
            self.state, self.buf = "comment", ""
        elif self.buf == "[CDATA[":
            self.state, self.buf = "cdata", ""
        elif not ("--".startswith(self.buf) or "[CDATA[".startswith(self.buf)):
            self.state = "bogus"
            return i + 1 if s[i] != ">" else i
        return i + 1

    def _in_bogus(self, s, i):
        j = s.find(">", i)
        if j < 0:
            return len(s)
        self.state = "data"
        return j + 1

    def _until(self, s, i, pattern):
        """Read a held text up to the end of `pattern`'s first match in it, which returns the page to `data`; the index after it."""
        had = len(self.buf)
        self.buf += s[i:]
        m = pattern.search(self.buf, max(0, had - 4))
        if not m:
            return len(s)
        self.state, self.buf = "data", ""
        return i + m.end() - had

    def _in_comment(self, s, i):
        return self._until(s, i, re.compile(r"\A-?>|--!?>"))

    def _in_cdata(self, s, i):
        return self._until(s, i, re.compile(r"\]\]>"))

    def _in_raw(self, s, i):
        had = len(self.buf)
        self.buf += s[i:]
        if self.raw == "plaintext":
            return len(s)
        end = re.compile(r"</%s(?=[ \t\n\f\r/>])" % self.raw, re.I)
        for m in end.finditer(self.buf, max(0, had - len(self.raw) - 2)):
            if self.raw == "script" and self._script_goes_on(self.buf[:m.start()]):
                continue
            tag = self.raw
            self._start_tag(True, 0)
            self.tag, self.buf, self.state = tag, "", "beforeattr"
            return i + m.end() - had
        return len(s)

    @staticmethod
    def _script_goes_on(held):
        """True when `held`, a script's text up to a `</script`, is in the double-escaped state, where that tag does not end the script."""
        _before, opened, inside = held.rpartition("-->")[2].partition("<!--")
        return bool(opened) and re.search(r"<script[ \t\n\f\r/>]", inside, re.I) is not None

    # ---- in a tag
    def _in_tagname(self, s, i):
        c = s[i]
        if c in _SPACE or c in "/>":
            self.state = "beforeattr"
            return i
        self.tag += _lower(c)
        return i + 1

    def _in_beforeattr(self, s, i):
        c = s[i]
        if c in _SPACE or c == "/":
            return i + 1
        if c == ">":
            return self._end_tag(i)
        self.state, self.attr = "attrname", _lower(c)
        return i + 1

    def _in_attrname(self, s, i):
        c = s[i]
        if c == "=":
            self.state = "beforevalue"
            return i + 1
        if c in _SPACE or c in "/>":
            self.attrs.add(self.attr)
            self.state = "aftername" if c in _SPACE else "beforeattr"
            return i
        self.attr += _lower(c)
        return i + 1

    def _in_aftername(self, s, i):
        c = s[i]
        if c in _SPACE:
            return i + 1
        if c == "=":
            self.state = "beforevalue"
            return i + 1
        self.state = "beforeattr"
        return i

    def _in_beforevalue(self, s, i):
        c = s[i]
        if c in _SPACE:
            return i + 1
        self.attrs.add(self.attr)
        if c in "\"'":
            self.state, self.quote, self.pieces = "quoted", c, []
            return i + 1
        self.state = "beforeattr" if c == ">" else "unquoted"
        return i

    def _in_unquoted(self, s, i):
        if s[i] in _SPACE or s[i] == ">":
            self.state = "beforeattr"
            return i
        return i + 1

    def _in_quoted(self, s, i):
        j = s.find(self.quote, i)
        self.pieces.append((s[i:] if j < 0 else s[i:j], None))
        if j < 0:
            return len(s)
        self.state = "beforeattr"
        if any(held for _raw, held in self.pieces):
            check = {"address": self._address, "style": self._style, "custom": self._scheme}.get(self._kind(self.schema))
            if check:
                check()
        self.pieces = []
        return j + 1

    def _end_tag(self, i):
        if self.tag == "meta" and "http-equiv" in self.attrs and self.in_tag:
            held = self.in_tag[0]
            raise held.at.error("%s stands in a meta tag with http-equiv, where a value is not allowed" % held.what, fix=_FIX_PLACE)
        raw = not self.closing and self.tag in _RAW_TAGS
        self.state, self.raw, self.buf, self.tail = "raw" if raw else "data", self.tag if raw else "", "", ""
        return i + 1

    # ---- a whole attribute
    def _style(self):
        """Check the `style` that just closed, which holds at least one value, as a browser will read it."""
        chars, written = [], ""
        for raw, held in self.pieces + [("", self)]:            # the page's own neighbours are joined, as in `_address`
            if held is None:
                written += raw
                continue
            chars += [(c, None) for c in decode_refs(written)]
            written = ""
            if held is not self:
                chars += [(c, held) for c in decode_refs(raw)]
        fault = css.place_fault(chars)
        if fault:
            raise fault[0].at.error("%s stands in %s where no value may: %s" % (fault[0].what, "the attribute \"style\" of <%s>" % self.tag, fault[1]),
                                    fix="write it right after a property, such as style=\"--accent: {{value:accent}}\", and use var(--accent) in the stylesheet")

    def _scheme(self):
        """Check the attribute of a custom element that just closed, which holds at least one value: its script may take the text for an address."""
        whole = url_as_browser_reads(decode_refs("".join(raw for raw, _held in self.pieces)))
        scheme = _SCHEME.match(whole)
        if scheme and scheme.group(1).lower() not in ("https", "mailto"):
            held = next(h for _raw, h in self.pieces if h)
            raise held.at.error("%s makes the attribute \"%s\" of <%s> start with %s:, which is not allowed" % (held.what, self.attr, self.tag, scheme.group(1)),
                                fix="write an https: or mailto: address, or text with no colon after its first word")

    def _address(self):
        """Check the attribute that just closed, which holds at least one value, as a browser will read it."""
        held = [h for _raw, h in self.pieces if h]
        first = held[0]
        part = len(held) > 1 or self.attr == "srcset" or any(raw for raw, h in self.pieces if not h)
        where = "the attribute \"%s\" of <%s>" % (self.attr, self.tag)
        if part:
            for h in held:
                if not _PART_CHARS.match(h.plain) or (self.attr == "srcset" and not h.plain):
                    raise h.at.error("%s is %r, only part of the address in %s: a part may hold letters, digits, - _ . ~ and / alone"
                                     % (h.what, h.plain, where), fix="give the whole address as one value, or write a plain file or folder name")
        runs = []                                   # neighbours joined, because a reference may run on from one to the next
        for raw, h in self.pieces:
            if raw and runs and runs[-1][1] == bool(h):
                runs[-1][0] += raw
            elif raw:
                runs.append([raw, bool(h)])
        chars = [(c, mine) for raw, mine in runs for c in decode_refs(raw) if c not in "\t\n\r"]
        whole = "".join(c for c, _v in chars)
        if part:
            self._no_climbing(chars, first, where)
        for address in [c.split(None, 1)[0] for c in whole.split(",") if c.strip()] if self.attr == "srcset" else [whole]:
            fault = self._address_fault(url_as_browser_reads(address))
            if fault:
                raise first.at.error("%s makes the address %r in %s: %s" % (first.what, address, where, fault), fix=_FIX_ADDRESS)

    @staticmethod
    def _no_climbing(chars, first, where):
        """Refuse a `..` segment that a value had a hand in, `%2e` read as a dot. One the page wrote itself is its own."""
        path = re.split(r"[?#]", "".join(c for c, _v in chars), maxsplit=1)[0]
        at = 0
        for segment in re.split(r"[/\\]", path):
            mine = any(v for _c, v in chars[at:at + len(segment)])
            at += len(segment) + 1
            if mine and segment.strip().lower().replace("%2e", ".") == "..":
                raise first.at.error("%s makes a \"..\" step in the address in %s" % (first.what, where),
                                     fix="write the folder's own name, or give the whole address as one value")

    def _address_fault(self, address):
        """What is wrong with one whole address, as `url_as_browser_reads` gives it, or None."""
        if not address:
            return "it is empty"
        scheme = _SCHEME.match(address)
        if scheme:
            name, rest = scheme.group(1).lower(), address[scheme.end():]
            if name == "https":
                return None if re.match(r"//[^/\\?#\s]", rest) else "it names no host"
            if name == "mailto":
                return None if rest else "it names nobody"
            return "%s: is not allowed" % name
        plain = address.replace("\\", "/")
        if plain.startswith("//"):
            return "it is another host, with no https:"
        if plain.startswith("/") and not self.at_root:
            return "it starts with /, and this site is not at the root of its address"
        return None
