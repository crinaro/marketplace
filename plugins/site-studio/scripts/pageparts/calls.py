"""calls: the ONE reader of a hand-made page or a part: its text once, left to right, as the person wrote it, into pieces that keep their source lines
(design-site-studio-handmade-sites sections 6.1 and 6.2, dev 1274).

STABLE SIGNATURES:

  read(path, text, by=None)    -> (piece, ...) of one file. `text` is `frontmatter.decode_text`'s. `path` is its repo path: one under `site/parts/` is a
                                  part, which alone may hold `{{value:}}` and `{{content}}`, and whose last line end is dropped. `by` is the `At` of the
                                  call that led here, for the refusals. Raises `ContentError` with `path`, `lineno` and `fix`.
  the pieces                   `Text(html, line)`: markup, comments already out. `Token(name, arg, line)`: `{{link:work}}`, `{{root}}`, `{{nav}}`, and of the
                                  new forms `value`, `text`, `content`, `menu`, `menuLinks`; `arg` is None without one. A token's NAME is not checked
                                  here unless it is a new form. `Section(kind, name, pieces, line)`: a `{{#page:}}` or `{{#menu:}}` block, `kind` "page" or
                                  "menu". `Call(name, args, body, line)`: a `{{part:}}`; `args` is {key: a value to work out}, `body` its pieces, or
                                  None for the form without one.
  work_out(value, at, answer)  -> the plain text of one of `Call.args`. `answer(token, at)` gives the PLAIN text of a token in it (`siteTitle` unescaped).
  At(path, line, by=None)      a place in a source file. `.where()` is `site/parts/card.html:4`; `.error(message, fix)` is the `ContentError` to raise, its
                                  message starting with the place and ending with `used by` and each call that led there, innermost first.
  Parts(files)                 the parts of one build, {repo path: bytes} in; each is read once, when first asked for. `.get(name, at)` -> `Part`, or a
                                  refusal at `at`; `.names()` -> every part's name, sorted.
  Part                         `name`, `path`, `pieces`, `needs` ({value name: the first line that prints it}, blocks and calls included),
                                  `content_line` (the first `{{content}}`, or None), `last_line`.
  walk(pieces)                 every piece, those inside blocks, bodies and values included, in source order.
  built_from(path, files)      -> [repo path]: the page's own file, then every part its text names, directly or through others, in order. For a note
                                  about a page that built: it reads blocks that did not apply too, and skips what it cannot read.

Whatever starts first wins: a comment, a block, a call, or text. So a comment mark inside a quoted value is part of the value, a call inside a
comment is not read, and a value is never read a second time. Every `{{` that starts a new form (`sitetext.FORM_RE`) is a complete, correct form or
a refusal here, at its own line. Any other `{{` is an older token, or text, exactly as `building.tokens` reads it. `pageparts.assembly` puts a page
together from these pieces."""

import re
from collections import namedtuple

from configschema.configkeys import PARTS_FOLDER
from configschema.sitetext import FORM_RE, NAME_RE, PART_NAME_RE, first_form
from contentmodel.errors import ContentError
from contentmodel.frontmatter import decode_text
from pageparts.places import decode_refs, has_control

Text = namedtuple("Text", "html line")
Token = namedtuple("Token", "name arg line")
Section = namedtuple("Section", "kind name pieces line")
Call = namedtuple("Call", "name args body line")
Part = namedtuple("Part", "name path pieces needs content_line last_line")

VALUE_TOKENS = ("link", "text", "value", "root", "siteTitle", "siteUrl", "name", "year")        # what a value may hold
# `building.tokens`' own readings of a token and a page block (this package may not import `building`; `test_calls` holds them equal).
_TOKEN = re.compile(r"\{\{\s*([A-Za-z]+)(?::([^{}\s]+))?\s*\}\}")
_PAGE_BLOCK = re.compile(r"\{\{\s*#page:([^{}\s]+)\s*\}\}|\{\{\s*/page\s*\}\}")
_EVENT = re.compile(r"<!--.*?-->|<style\b(?=[^>]*>)|</style>|/\*.*?\*/|\{\{", re.S | re.I)
_CALL_HEAD = re.compile(r"\{\{\s*#?part:([^\s{}\"'=]+)")
_ARG = re.compile(r"\s+([A-Za-z][A-Za-z0-9_-]*)=\"([^\"]*)\"")
_CALL_END = re.compile(r"\s*\}\}")
_NAMED = re.compile(r"\{\{\s*(#?)(value|text|menuLinks|menu):([^{}\s]+)\s*\}\}")
_CONTENT = re.compile(r"\{\{\s*content\s*\}\}")
_CLOSE = re.compile(r"\{\{\s*/(part|menu)\s*\}\}")
_FIXES = {
    "part": "write {{part:name key=\"value\"}}, or {{#part:name key=\"value\"}} ... {{/part}}: a lower-case name right after the colon, and each value "
            "in double quotes",
    "menu": "write {{menu:name}}, or {{#menu:name}} ... {{/menu}}", "menuLinks": "write {{menuLinks:name}}",
    "value": "write {{value:name}}", "text": "write {{text:name}}", "content": "write {{content}}",
}


class At(object):
    """See the module docstring."""

    def __init__(self, path, line=None, by=None):
        self.path, self.line, self.by = path, line, by

    def where(self):
        """`path:line`, or the path alone when no line is known."""
        return "%s:%d" % (self.path, self.line) if self.line else self.path

    def error(self, message, fix):
        """See the module docstring."""
        chain, by = [], self.by
        while by is not None:
            chain.append(by.where())
            by = by.by
        text = "%s: %s" % (self.where(), message) + ("; used by " + ", ".join(chain) if chain else "")
        return ContentError(text, path=self.path, lineno=self.line, fix=fix)


class _Open(object):
    """A block or a paired call whose end is not read yet, or the file itself (`kind` None)."""

    def __init__(self, kind=None, name=None, line=0, args=None, start=0):
        self.kind, self.name, self.line, self.args, self.start = kind, name, line, args, start
        self.pieces = []

    def form(self):
        """The opening form, for a message."""
        return "{{#%s:%s}}" % (self.kind, self.name)


def _value(raw, at, key, in_part):
    """The parts of one quoted value: plain strings, character references read once, and `Token`s."""
    what = "the value \"%s\"" % key
    if "\n" in raw:
        raise at.error("%s runs over a line end" % what, fix="write each value on one line")
    out, pos = [], 0
    for m in list(_TOKEN.finditer(raw)) + [None]:
        plain = raw[pos:m.start() if m else len(raw)]
        if "{{" in plain:
            raise at.error("%s holds {{, and what follows is no token" % what, fix="write {{link:page}} with no space inside, or &#123;&#123; to print braces")
        plain = decode_refs(plain)
        if has_control(plain):
            raise at.error("%s holds a control character" % what, fix="write it as one plain line of text")
        if plain:
            out.append(plain)
        if m:
            name, arg = m.group(1), m.group(2)
            if name not in VALUE_TOKENS:
                raise at.error("%s holds {{%s}}, which a value may not hold" % (what, name),
                               fix="a value may hold " + ", ".join("{{%s}}" % t for t in VALUE_TOKENS))
            _check_named(name, arg, at, in_part)
            out.append(Token(name, arg, at.line))
            pos = m.end()
    return tuple(out)


def _check_named(name, arg, at, in_part):
    """Refuse a `{{value:}}` or `{{text:}}` with no proper name, and a `{{value:}}` or `{{content}}` that is not in a part."""
    if name in ("value", "text", "menu", "menuLinks") and not (arg and NAME_RE.match(arg)):
        raise at.error("{{%s%s}} has no proper name" % (name, ":" + arg if arg else ""), fix=_FIXES[name])
    if name in ("value", "content") and not in_part:
        raise at.error("{{%s%s}} is read only in a part, a file in %s" % (name, ":" + arg if arg else "", PARTS_FOLDER),
                       fix="write the words here, or move this markup to a part")


class _Reader(object):
    """One pass over one file."""

    def __init__(self, path, text, by):
        self.path, self.text, self.by = path, text, by
        self.in_part = path.startswith(PARTS_FOLDER)
        self.stack = [_Open()]
        self.held, self.held_line = [], 1            # the markup not yet made a `Text`
        self.counted, self.line = 0, 1

    def at(self, pos):
        """The `At` of the character at `pos`; positions are asked for in rising order."""
        self.line += self.text.count("\n", self.counted, pos)
        self.counted = pos
        return At(self.path, self.line, self.by)

    def keep(self, start, end):
        """Hold `text[start:end]` as markup."""
        if end > start:
            if not self.held:
                self.held_line = self.at(start).line
            self.held.append(self.text[start:end])

    def put(self, piece=None):
        """End the held markup, then add `piece` to what is open."""
        html = "".join(self.held)
        self.held = []
        if html:
            self.stack[-1].pieces.append(Text(html, self.held_line))
        if piece is not None:
            self.stack[-1].pieces.append(piece)

    def run(self):
        """See `read`."""
        text, pos, styled = self.text, 0, False
        while True:
            m = _EVENT.search(text, pos)
            if not m:
                self.keep(pos, len(text))
                break
            self.keep(pos, m.start())
            what = m.group(0)
            if what == "{{":
                pos = self.braces(m.start())
            elif what.startswith("<!--") or (styled and what.startswith("/*")):
                self.put()
                pos = m.end()
            else:
                styled = what.startswith("<s") or what.startswith("<S") or (styled and not what.startswith("</"))
                pos = m.start() + (2 if what.startswith("/*") else len(what))
                self.keep(m.start(), pos)
        if self.in_part and text.endswith("\n") and self.held and self.held[-1].endswith("\n"):
            self.held[-1] = self.held[-1][:-1]
        self.put()
        if len(self.stack) > 1:
            left = self.stack[-1]
            raise At(self.path, left.line, self.by).error("%s is never closed" % left.form(), fix="add {{/%s}} where it ends" % left.kind)
        return tuple(self.stack[0].pieces)

    def braces(self, pos):
        """Read what starts with the `{{` at `pos`; the index after it."""
        form = FORM_RE.match(self.text, pos)
        if form:
            return self.new_form(pos, form)
        m = _PAGE_BLOCK.match(self.text, pos)
        if m:
            if m.group(1) is None:
                self.close("page", pos)
            else:
                self.open("page", m.group(1).strip("/"), self.at(pos), m.end())
            return m.end()
        m = _TOKEN.match(self.text, pos)
        if m:
            at = self.at(pos)
            if m.group(1) in _FIXES:                # its word is on another line than its braces
                raise self.malformed(pos, at, m.group(1))
            self.put(Token(m.group(1), m.group(2), at.line))
            return m.end()
        self.keep(pos, pos + 1)             # text; one brace on, because `{{{root}}}` holds a token
        return pos + 1

    def new_form(self, pos, form):
        """One of the new forms, complete and correct, or a refusal at its line."""
        at, name = self.at(pos), form.group(2)
        m = _CLOSE.match(self.text, pos)
        if m:
            self.close(m.group(1), pos)
            return m.end()
        if name == "part" and form.group(1) != "/":
            return self.call(pos, at, form.group(1) == "#")
        m = _CONTENT.match(self.text, pos) or _NAMED.match(self.text, pos)
        if not m or (m.re is _NAMED and m.group(1) and name != "menu"):
            raise self.malformed(pos, at, name)
        arg = None if m.re is _CONTENT else m.group(3)
        _check_named(name, arg, at, self.in_part)
        if form.group(1):
            self.open("menu", arg, at, m.end())
        else:
            self.put(Token(name, arg, at.line))
        return m.end()

    def malformed(self, pos, at, name="part"):
        """The refusal of a form that does not parse, showing how it starts."""
        shown = self.text[pos:pos + 60].split("\n")[0]
        return at.error("%s is not a complete {{%s}} form" % (shown, name), fix=_FIXES[name])

    def call(self, pos, at, paired):
        """`{{part:name key="value"}}`, or the start of the paired form."""
        head = _CALL_HEAD.match(self.text, pos)
        if not head or not PART_NAME_RE.match(head.group(1)):
            raise self.malformed(pos, at)
        args, end = {}, head.end()
        while True:
            m = _ARG.match(self.text, end)
            if not m:
                break
            if m.group(1) in args:
                raise at.error("{{part:%s}} gives \"%s\" twice" % (head.group(1), m.group(1)), fix="remove one of the two")
            args[m.group(1)] = _value(m.group(2), at, m.group(1), self.in_part)
            end = m.end()
        m = _CALL_END.match(self.text, end)
        if not m:
            raise self.malformed(pos, at)
        end = m.end()
        if not paired:
            self.put(Call(head.group(1), args, None, at.line))
            return end
        if self.text.startswith("\n", end):
            end += 1
        self.open("part", head.group(1), at, end, args)
        return end

    def open(self, kind, name, at, start, args=None):
        """Start a block or a paired call. A block does not stand inside another of its own kind in one file, as page blocks never did."""
        if kind != "part":
            outer = next((o for o in self.stack if o.kind == kind), None)
            if outer:
                raise at.error("{{#%s:%s}} opens inside %s; such blocks do not nest" % (kind, name, outer.form()),
                               fix="close the first with {{/%s}} before opening the next" % kind)
        self.put()
        self.stack.append(_Open(kind, name, at.line, args, start))

    def close(self, kind, pos):
        """End the innermost open block or call, which must be of this `kind`."""
        at, top = self.at(pos), self.stack[-1]
        if top.kind != kind:
            if top.kind is None:
                raise at.error("{{/%s}} closes nothing: none is open here" % kind, fix="remove it, or add the opening {{#%s:name}}" % kind)
            raise at.error("{{/%s}} stands where %s, opened on line %d, is still open" % (kind, top.form(), top.line),
                           fix="close the inner one first with {{/%s}}" % top.kind)
        if kind == "part" and pos > top.start and self.held and self.held[-1].endswith("\n"):
            self.held[-1] = self.held[-1][:-1]
        self.put()
        self.stack.pop()
        done = tuple(top.pieces)
        self.put(Call(top.name, top.args, done, top.line) if kind == "part" else Section(kind, top.name, done, top.line))


def read(path, text, by=None):
    """See the module docstring."""
    return _Reader(path, text, by).run()


def work_out(value, at, answer):
    """See the module docstring."""
    text = "".join(answer(piece, at) if isinstance(piece, Token) else piece for piece in value)
    if has_control(text):
        raise at.error("a value holds a control character or a line end", fix="write it as one plain line of text")
    return text


def walk(pieces):
    """See the module docstring."""
    for piece in pieces:
        yield piece
        if isinstance(piece, Section):
            for inner in walk(piece.pieces):
                yield inner
        elif isinstance(piece, Call):
            for value in piece.args.values():
                for token in value:
                    if isinstance(token, Token):
                        yield token
            for inner in walk(piece.body or ()):
                yield inner


class Parts(object):
    """See the module docstring."""

    def __init__(self, files):
        self.files, self.read = files, {}

    def names(self):
        """See the module docstring."""
        cut = [p[len(PARTS_FOLDER):-len(".html")] for p in self.files if p.startswith(PARTS_FOLDER) and p.endswith(".html")]
        return sorted(n for n in cut if PART_NAME_RE.match(n))

    def get(self, name, at):
        """See the module docstring."""
        if name not in self.read:
            path = PARTS_FOLDER + name + ".html"
            if path not in self.files:
                have = self.names()
                raise at.error("{{part:%s}} names no part: there is no %s" % (name, path),
                               fix="add the file, or use one of: " + ", ".join(have) if have else "add the file")
            text = decode_text(self.files[path], path)
            pieces = read(path, text, at)
            needs, content = {}, None
            for piece in walk(pieces):
                if isinstance(piece, Token) and piece.name == "value":
                    needs.setdefault(piece.arg, piece.line)
                elif isinstance(piece, Token) and piece.name == "content" and content is None:
                    content = piece.line
            self.read[name] = Part(name, path, pieces, needs, content, text.rstrip("\n").count("\n") + 1)
        return self.read[name]


def built_from(path, files):
    """See the module docstring."""
    parts, out = Parts(files), [path]
    try:
        text = decode_text(files[path], path)
        waiting = [read(path, text)] if first_form(text) else []
    except (KeyError, ContentError):
        return out
    while waiting:
        found = []
        for piece in walk(waiting.pop(0)):
            if isinstance(piece, Call) and PARTS_FOLDER + piece.name + ".html" not in out:
                try:
                    part = parts.get(piece.name, At(path, piece.line))
                except ContentError:
                    continue
                out.append(part.path)
                found.append(part.pieces)
        waiting = found + waiting
    return out
