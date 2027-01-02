"""calls: the ONE reader of a hand-made page, a part or a list: its text once, left to right, as the person wrote it, into pieces that keep their source lines
(design-site-studio-handmade-sites sections 6.1 and 6.2, dev 1274; design-site-studio-full-site sections 3 and 4.4 to 4.7, dev 1293).

STABLE SIGNATURES:

  read(path, text, by=None, schema=13)
                               -> (piece, ...) of one file. `text` is `frontmatter.decode_text`'s. `path` is its repo path: one under `site/parts/` is a
                                  part, which alone may hold `{{value:}}` and `{{content}}`, and whose last line end is dropped; one under `site/lists/` is a
                                  list, whose pieces are its `Item`s and the white space between them. `by` is the `At` of the call that led here, for the
                                  refusals. `schema` is the site's: below 14 each form of 14 is text, as 0.19.2 read it. Raises `ContentError` with `path`,
                                  `lineno` and `fix`.
  the pieces, `At` and `walk`  are `pieces`', bound here too. A token's NAME is not checked here unless it is a new form.
  work_out(value, at, answer)  -> the plain text of one of `Call.args`. `answer(token, at)` gives the PLAIN text of a token in it (`siteTitle` unescaped).
  Parts(files, schema=13)      the parts of one build, {repo path: bytes} in; each is read once, when first asked for. `.get(name, at)` -> `Part`, or a
                                  refusal at `at`; `.names()` -> every part's name, sorted. `.lists` and `.unread` are `lists`' own, kept for the build.
  Part                         `name`, `path`, `pieces`, `needs` ({value name: the first line that makes it needed}, blocks and calls included),
                                  `content_line` (the first `{{content}}`, or None), `last_line`, and `said` (`blocks.Names`: what it prints and asks about).
  built_from(path, files, schema=13)
                               -> [repo path]: the page's own file, then every part and list its text names, directly or through others, in order. For a
                                  note about a page that built: it reads blocks that did not apply too, and skips what it cannot read.

Whatever starts first wins: a comment, a block, a call, or text. So a comment mark inside a quoted value is part of the value, a call inside a
comment is not read, and a value is never read a second time. Every `{{` that starts a new form (`sitetext.FORM_RE`) is a complete, correct form or
a refusal here, at its own line. From schema 14 so is each of its forms, in the one exact spelling `sitetext.FORM_14_RE` has; `{{/if}}` and the other
ends are read only while such a block is open, and `{{item ` and `{{#item ` only in a list. Any other `{{` is an older token, or text, exactly as `building.tokens` reads it. `pageparts.assembly` puts a page
together from these pieces."""

import re
from collections import namedtuple

from configschema.configkeys import LISTS_FOLDER, PARTS_FOLDER, RESERVED_NAMES
from configschema.sitetext import FORM_14_RE, FORM_RE, NAME_RE, PART_NAME_RE, has_form
from contentmodel.errors import ContentError
from contentmodel.frontmatter import decode_text
from pageparts import blocks
from pageparts.pieces import At, Call, Each, Item, Section, Slot, Text, Token, walk
from pageparts.places import decode_refs, has_control

Part = namedtuple("Part", "name path pieces needs content_line last_line said")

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
_NEW_14 = re.compile(r"\{\{(#?)(if|unless|slot):([A-Za-z][A-Za-z0-9_-]*)\}\}")
_CLOSE_14 = re.compile(r"\{\{/(if|unless|slot|item)\}\}")
_EACH_HEAD = re.compile(r"\{\{each:([A-Za-z0-9_-]+)(?= part=\")")
_ITEM_HEAD = re.compile(r"\{\{(#?)item(?= )")
_ITEM_FIX = "write {{item name=\"value\"}}, or {{#item name=\"value\"}} ... {{/item}}: one space after the word, and each value in double quotes"
_WORD = re.compile(r"\{\{[\s#/]*([A-Za-z]+)")
_WORDS = ("part", "menu", "menuLinks", "value", "text", "content")
_FIXES = {
    "part": "write {{part:name key=\"value\"}}, or {{#part:name key=\"value\"}} ... {{/part}}: a lower-case name right after the colon, and each value "
            "in double quotes",
    "menu": "write {{menu:name}}, or {{#menu:name}} ... {{/menu}}", "menuLinks": "write {{menuLinks:name}}",
    "value": "write {{value:name}}", "text": "write {{text:name}}", "content": "write {{content}}",
    "slot": "write {{slot:name}}, with no space in it", "each": "write {{each:name part=\"card\"}}: lower-case names, and each value in double quotes", "item": _ITEM_FIX,
}


class _Open(object):
    """A block or a paired call whose end is not read yet, or the file itself (`kind` None)."""

    def __init__(self, kind=None, name=None, line=0, args=None, start=0):
        self.kind, self.name, self.line, self.args, self.start = kind, name, line, args, start
        self.pieces, self.slots = [], []

    def form(self):
        """The opening form, for a message."""
        return "{{#%s:%s}}" % (self.kind, self.name) if self.name else "{{#%s}}" % self.kind


def _value(raw, at, key, in_part, schema):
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
            _check_named(name, arg, at, in_part, schema)
            out.append(Token(name, arg, at.line))
            pos = m.end()
    return tuple(out)


def _check_named(name, arg, at, in_part, schema):
    """Refuse a `{{value:}}` or `{{text:}}` with no proper name, and a `{{value:}}` or `{{content}}` that is not in a part."""
    if name in ("value", "text", "menu", "menuLinks") and not (arg and NAME_RE.match(arg)):
        raise at.error("{{%s%s}} has no proper name" % (name, ":" + arg if arg else ""), fix=_FIXES[name])
    if schema >= 14 and name == "value":
        _not_reserved(arg, at)
    if name in ("value", "content", "slot") and not in_part:
        raise at.error("{{%s%s}} is read only in a part, a file in %s" % (name, ":" + arg if arg else "", PARTS_FOLDER),
                       fix="write the words here, or move this markup to a part")


def _not_reserved(name, at):
    """Refuse a value or a slot that takes a word of the forms themselves (schema 14)."""
    if name in RESERVED_NAMES:
        raise at.error("\"%s\" cannot be the name of a value or a slot: the forms use the word themselves" % name, fix="give it another name, here and in the part")


class _Reader(object):
    """One pass over one file."""

    def __init__(self, path, text, by, schema):
        self.path, self.text, self.by, self.schema = path, text, by, schema
        self.in_part = path.startswith(PARTS_FOLDER)
        self.in_list = schema >= 14 and path.startswith(LISTS_FOLDER)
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
        if self.in_list and len(self.stack) == 1 and (html.strip() or (piece is not None and not isinstance(piece, Item))):
            self.refuse_between_items(html, piece)
        if html:
            self.stack[-1].pieces.append(Text(html, self.held_line))
        if piece is not None:
            self.stack[-1].pieces.append(piece)

    def refuse_between_items(self, html, piece):
        """Refuse what stands in a list and in none of its items."""
        line = self.held_line + html[:len(html) - len(html.lstrip())].count("\n") if html.strip() else piece.line
        shown = html.strip().split("\n")[0][:60] or ("{{%s}}" % piece.name if isinstance(piece, Token) else "a form")
        raise At(self.path, line, self.by).error("%s stands between the items of a list, where only white space and comments may" % shown,
                                                 fix=_ITEM_FIX if shown.startswith(("{{item", "{{#item", "{{ item")) else "put it in an item, or remove it")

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
        if self.schema >= 14:
            end = self.form_14(pos)
            if end:
                return end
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
            if m.group(1) in _WORDS or (self.schema >= 14 and m.group(1) == "slot"):       # its word is on another line than its braces, or a space is in it
                raise self.malformed(pos, at)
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
            raise self.malformed(pos, at)
        arg = None if m.re is _CONTENT else m.group(3)
        _check_named(name, arg, at, self.in_part, self.schema)
        if form.group(1):
            self.open("menu", arg, at, m.end())
        else:
            self.put(Token(name, arg, at.line))
        return m.end()

    def form_14(self, pos):
        """A form of schema 14 at `pos`: the index after it, or None when nothing there is one in its exact spelling."""
        m = _CLOSE_14.match(self.text, pos)
        if m:
            if not any(o.kind == m.group(1) for o in self.stack):
                return None
            self.close(m.group(1), pos)
            return m.end()
        m = _ITEM_HEAD.match(self.text, pos) if self.in_list else None
        if m:
            return self.item(pos, self.at(pos), m)
        if not FORM_14_RE.match(self.text, pos):
            return None
        at = self.at(pos)
        m = _NEW_14.match(self.text, pos)
        if not m:
            return self.each(pos, at, _EACH_HEAD.match(self.text, pos))
        hashed, kind, name = m.groups()
        if kind != "slot" and not self.in_part:
            raise at.error("{{#%s:%s}} is read only in a part, a file in %s" % (kind, name, PARTS_FOLDER), fix="move this markup to a part, or remove the block")
        if kind == "slot" or name == "part":            # `{{#if:content}}` asks about the body
            _not_reserved(name, at)
        if not hashed:
            _check_named("slot", name, at, self.in_part, self.schema)
            self.put(Token("slot", name, at.line))
            return m.end()
        if kind == "slot":
            self.open_slot(name, at)
        self.open(kind, name, at, m.end())
        return m.end()

    def open_slot(self, name, at):
        """Refuse a `{{#slot:}}` that does not stand directly in a call's body or an item, and a second of one name."""
        top = self.stack[-1]
        if top.kind not in ("part", "item"):
            raise at.error("{{#slot:%s}} stands %s; a slot stands directly in the body of a {{#part:}} or in a list's {{#item}}"
                           % (name, "inside " + top.form() if top.kind else "in no call"), fix="move it directly into the body of the part that prints it")
        if any(slot.name == name for slot in top.slots):
            raise at.error("%s has two {{#slot:%s}}" % (top.form(), name), fix="remove one of the two, or put both texts in one")
        if name in top.args:
            raise at.error("%s gives \"%s\" both as a value and as a slot" % (top.form(), name), fix="remove one of the two")

    def each(self, pos, at, head):
        """`{{each:name part="card" key="value"}}`."""
        args, end = self.args(at, "{{each:%s}}" % head.group(1), head.end(), ("part",))
        if end is None or not PART_NAME_RE.match(head.group(1)):
            raise self.malformed(pos, at)
        part = args.pop("part")
        if len(part) != 1 or not isinstance(part[0], str) or not PART_NAME_RE.match(part[0]):
            raise at.error("{{each:%s}} names no part in part=\"...\"" % head.group(1),
                           fix="write the part's own name there, such as part=\"card\"; it cannot be a value or a text")
        self.put(Each(head.group(1), part[0], args, at.line))
        return end

    def item(self, pos, at, head):
        """`{{item key="value"}}`, or the start of the paired form."""
        if len(self.stack) > 1:
            raise at.error("an item stands inside %s, opened on line %d" % (self.stack[-1].form(), self.stack[-1].line),
                           fix="close that first: items stand one after another")
        args, end = self.args(at, "{{item}}", head.end())
        if end is None:
            raise self.malformed(pos, at)
        return self.start("item", None, at, end, args, bool(head.group(1)))

    def malformed(self, pos, at):
        """The refusal of a form that does not parse, showing how it starts."""
        name = _WORD.match(self.text, pos).group(1)
        shown = self.text[pos:pos + 60].split("\n")[0]
        return at.error("%s is not a complete {{%s}} form" % (shown, name), fix=_FIXES[name])

    def call(self, pos, at, paired):
        """`{{part:name key="value"}}`, or the start of the paired form."""
        head = _CALL_HEAD.match(self.text, pos)
        if not head or not PART_NAME_RE.match(head.group(1)):
            raise self.malformed(pos, at)
        args, end = self.args(at, "{{part:%s}}" % head.group(1), head.end())
        if end is None:
            raise self.malformed(pos, at)
        return self.start("part", head.group(1), at, end, args, paired)

    def args(self, at, what, end, known=()):
        """({key: a value to work out}, the index after the closing braces) of the values written from `end` on; (args, None) when they do not parse.
        `known` are the reserved names this form takes."""
        args = {}
        while True:
            m = _ARG.match(self.text, end)
            if not m:
                break
            if m.group(1) in args:
                raise at.error("%s gives \"%s\" twice" % (what, m.group(1)), fix="remove one of the two")
            if self.schema >= 14 and m.group(1) not in known:
                _not_reserved(m.group(1), at)
            args[m.group(1)] = _value(m.group(2), at, m.group(1), self.in_part, self.schema)
            end = m.end()
        m = _CALL_END.match(self.text, end)
        return args, m.end() if m else None

    def start(self, kind, name, at, end, args, paired):
        """Put a call or an item that has no body, or open one that has; the index to read on from."""
        if not paired:
            self.put(Call(name, args, None, at.line) if kind == "part" else Item(args, None, at.line))
            return end
        if self.text.startswith("\n", end):
            end += 1
        self.open(kind, name, at, end, args)
        return end

    def open(self, kind, name, at, start, args=None):
        """Start a block or a paired call. A block does not stand inside another of its own kind in one file, as page blocks never did."""
        if kind in ("page", "menu"):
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
        if kind in ("part", "item") and pos > top.start and self.held and self.held[-1].endswith("\n"):
            self.held[-1] = self.held[-1][:-1]
        self.put()
        self.stack.pop()
        done = tuple(top.pieces)
        if kind == "slot":
            self.stack[-1].slots.append(Slot(top.name, done, top.line))
        elif kind == "part":
            self.put(Call(top.name, top.args, done, top.line, tuple(top.slots)))
        else:
            self.put(Item(top.args, done, top.line, tuple(top.slots)) if kind == "item" else Section(kind, top.name, done, top.line))


def read(path, text, by=None, schema=13):
    """See the module docstring."""
    return _Reader(path, text, by, schema).run()


def work_out(value, at, answer):
    """See the module docstring."""
    text = "".join(answer(piece, at) if isinstance(piece, Token) else piece for piece in value)
    if has_control(text):
        raise at.error("a value holds a control character or a line end", fix="write it as one plain line of text")
    return text


class Parts(object):
    """See the module docstring."""

    def __init__(self, files, schema=13):
        self.files, self.schema, self.read = files, schema, {}
        self.lists, self.unread = {}, {}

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
            pieces = read(path, text, at, self.schema)
            said = blocks.names(pieces, path, at, self.schema)
            if self.schema >= 14:
                blocks.check(pieces, path, at)
            self.read[name] = Part(name, path, pieces, said.needs, said.content, text.rstrip("\n").count("\n") + 1, said)
        return self.read[name]


def built_from(path, files, schema=13):
    """See the module docstring."""
    parts, out = Parts(files, schema), [path]
    try:
        text = decode_text(files[path], path)
        waiting = [read(path, text, None, schema)] if has_form(text, schema) else []
    except (KeyError, ContentError):
        return out
    while waiting:
        found = []
        for piece in walk(waiting.pop(0)):
            listed = LISTS_FOLDER + piece.name + ".html" if isinstance(piece, Each) else None
            if listed in files and listed not in out:
                try:
                    items = read(listed, decode_text(files[listed], listed), None, schema)
                except ContentError:
                    items = ()
                out.append(listed)
                found.append(items)
            name = piece.part if listed else piece.name if isinstance(piece, Call) else None
            if name and PARTS_FOLDER + name + ".html" not in out:
                try:
                    part = parts.get(name, At(path, piece.line))
                except ContentError:
                    continue
                out.append(part.path)
                found.append(part.pieces)
        waiting = found + waiting
    return out
