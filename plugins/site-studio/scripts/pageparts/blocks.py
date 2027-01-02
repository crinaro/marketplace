"""blocks: what a part prints, which of it may be left out, and where its `{{#if:}}` and `{{#unless:}}` blocks stand (design-site-studio-full-site sections
4.4 and 4.5, dev 1293; the blocks are schema 14's). Both questions are asked of the part as written, once, when it is read, so a block is checked whether it
prints or not.

STABLE SIGNATURES:

  names(pieces, path, by, schema)  -> `Names`, each field but the last two {name: the first line}:
                                 `values`      every value the part prints or passes on;
                                 `slots`       every slot it prints or passes on;
                                 `asked`       every name an `if` or an `unless` asks about;
                                 `needs`       the values it cannot do without: one place at least that prints it is not in an `if` of its own name;
                                 `slot_needs`  the same for its slots;
                                 `content`     the line of the first `{{content}}`, or None; `content_need` the same for one outside an `{{#if:content}}`.
                                 From schema 14 an argument that is exactly `{{value:x}}`, and a slot block that holds exactly `{{slot:x}}`, makes `x` no need:
                                 it passes "not given" on, and the part it calls decides. Refuses a name that is both a value and a slot, and one printed
                                 in an `unless` of its own name.
  check(pieces, path, by)        refuses a block that does not stand in one of three places: between tags, where each element it opens closes in it; inside one
                                 quoted text attribute, with no quote, `<` or `>`; between the attributes of a tag, holding whole quoted attributes. In a
                                 block it also refuses a value, a call and the rest wherever `places` would if the block printed.

`path` is the part's repo path and `by` the `At` of the call that led here. Each refusal is at the block's or the token's own line."""

import re
from collections import namedtuple

from pageparts.pieces import At, Call, Each, Section, Slot, Text, Token, passed, passed_slot, tokens_of
from pageparts.places import CLOSED_TAGS, Places

Names = namedtuple("Names", "values slots asked needs slot_needs content content_need")

_KINDS = ("if", "unless")
_PLAIN = ("link", "text", "value", "root", "siteTitle", "siteUrl", "name", "year")      # the tokens that print text and no markup
_FIX = "put the block between tags, inside one quoted text attribute such as class, or around whole attributes: <li{{#if:x}} class=\"{{value:x}}\"{{/if}}>"
_NOT_IN_TEXT = re.compile(r"[\"'<>]")
_SPACE = " \t\n\f\r"
_VALUE, _BLOCK, _MARKUP = "\x01", "\x02", "\"'"        # what a token, an inner block and anything else are in `_Watch.sketch`: no attribute holds both quotes
_ATTR = r"[^\s\"'<>/=\x00-\x1f]+\s*=\s*(?:\"[^\"]*\"|'[^']*')"
_ATTRS = re.compile(r"(?:\s+%s|%s)*\s*\Z" % (_ATTR, _BLOCK), re.A)
_ATTRS_AFTER_SPACE = re.compile(r"(?:%s)?(?:\s+%s|%s)*\s*\Z" % (_ATTR, _ATTR, _BLOCK), re.A)
_VOID = frozenset([
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"])
# `<path/>` closes itself and `<div/>` does not: a browser reads the slash only in svg and math. These are HTML's own elements.
_HTML = frozenset([
    "a", "abbr", "address", "article", "aside", "audio", "b", "bdi", "bdo", "blockquote", "body", "button", "canvas", "caption", "center", "cite",
    "code", "colgroup", "data", "datalist", "dd", "del", "details", "dfn", "dialog", "div", "dl", "dt", "em", "fieldset", "figcaption", "figure",
    "font", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "hgroup", "html", "i", "iframe", "ins", "kbd", "label", "legend",
    "li", "main", "map", "mark", "menu", "meter", "nav", "noscript", "object", "ol", "optgroup", "option", "output", "p", "picture", "pre",
    "progress", "q", "rp", "rt", "ruby", "s", "samp", "script", "search", "section", "select", "slot", "small", "span", "strong", "style", "sub",
    "summary", "sup", "table", "tbody", "td", "template", "textarea", "tfoot", "th", "thead", "time", "title", "tr", "u", "ul", "var", "video"])


# ---------------------------------------------------------------- the names

def names(pieces, path, by, schema):
    """See the module docstring."""
    found = Names({}, {}, {}, {}, {}, [], [])
    _note(pieces, found, path, by, schema, frozenset(), frozenset())
    for name in found.values:
        if name in found.slots:
            raise At(path, max(found.values[name], found.slots[name]), by).error(
                "\"%s\" is printed with {{value:%s}} on line %d and with {{slot:%s}} on line %d" % (name, name, found.values[name], name, found.slots[name]),
                fix="a name is a value or a slot, never both: rename one of them")
    return found._replace(content=found.content[0] if found.content else None, content_need=found.content_need[0] if found.content_need else None)


def _note(pieces, found, path, by, schema, inside, without):
    """Add what `pieces` print to `found`. `inside` holds the names of the `if`s around them, `without` those of the `unless`es."""
    def one(name, line, every, needed, form, passes=False):
        if name in without:
            raise At(path, line, by).error("{{%s}} stands in an {{#unless:%s}}, which prints only when there is none" % (form, name),
                                           fix="take it out of the block, or use {{#if:%s}}" % name)
        every.setdefault(name, line)
        if name not in inside and not (passes and schema >= 14):
            needed.setdefault(name, line)

    def token(t, passes=False):
        if t.name == "value":
            one(t.arg, t.line, found.values, found.needs, "value:%s" % t.arg, passes)
        elif t.name == "slot" and schema >= 14:
            one(t.arg, t.line, found.slots, found.slot_needs, "slot:%s" % t.arg, passes)
        elif t.name == "content":
            lines, needed = {}, {}
            one("content", t.line, lines, needed, "content")
            found.content.extend(lines.values())
            found.content_need.extend(needed.values())

    def deeper(inner, more=frozenset(), less=frozenset()):
        _note(inner, found, path, by, schema, inside | more, without | less)

    for piece in pieces:
        if isinstance(piece, Token):
            token(piece)
        elif isinstance(piece, Section):
            if piece.kind in _KINDS:
                found.asked.setdefault(piece.name, piece.line)
            name = frozenset([piece.name])
            deeper(piece.pieces, name if piece.kind == "if" else frozenset(), name if piece.kind == "unless" else frozenset())
        elif isinstance(piece, (Call, Each)):
            for value in piece.args.values():
                for t in tokens_of({"": value}):
                    token(t, passed(value) is not None)
            for slot in getattr(piece, "slots", ()):
                if passed_slot(slot) is not None:
                    token(slot.pieces[0], True)
                else:
                    deeper(slot.pieces)
            deeper(getattr(piece, "body", None) or ())


# ---------------------------------------------------------------- the places

def check(pieces, path, by):
    """See the module docstring."""
    _Watch(path, by).run(pieces)


class _Watch(Places):
    """A part read from its first piece to its last, every block as if it printed. Outside a block it refuses nothing: what prints is judged when it does."""

    def __init__(self, path, by):
        Places.__init__(self, True, 14)
        self.path, self.by = path, by
        self.elements = []          # the elements open here
        self.blocks = []            # the open blocks: (the block's `At`, its form, how many elements were open before it)
        self.slash = False          # the last character of the tag so far is a `/`
        self.last = ""              # the last character the part wrote; "" after a block
        self.ended = None           # the (`At`, form) of a block that ended between two attributes, until what follows is read

    def run(self, pieces):
        """Read `pieces`."""
        for piece in pieces:
            at = At(self.path, piece.line, self.by)
            if isinstance(piece, Text):
                self.follow(piece.html[0])
                self.last = piece.html[-1]
                self.text(piece.html)
            elif isinstance(piece, Section):
                if piece.kind in _KINDS:
                    self.block(piece, at)
                else:
                    self.run(piece.pieces)
            elif isinstance(piece, Token):
                self.token(piece, at)
            else:
                self.only_between(at, "{{part:%s}}" % piece.name if isinstance(piece, Call) else "{{each:%s}}" % piece.name)
                for inner in [getattr(piece, "body", None) or ()] + [slot.pieces for slot in getattr(piece, "slots", ()) if isinstance(slot, Slot)]:
                    self.run(inner)
                    self.only_between(at, "the end of its body or slot")

    def follow(self, c):
        """Refuse a block between two attributes that `c` would run into."""
        if self.ended and self.state != "data" and c not in _SPACE + "/>":
            at, form = self.ended
            raise at.error("%s is followed at once by %r, which would join the word before the block when it does not print" % (form, c), fix="write a space after the block's end")
        self.ended = None

    def only_between(self, at, what):
        """`between`, asked only in a block."""
        if self.blocks:
            self.between(at, what)

    def token(self, token, at):
        """Judge one token in a block: a value by its place, a slot and its like between tags only."""
        self.follow("{")
        if not self.blocks:
            return
        what = "{{%s%s}}" % (token.name, ":" + token.arg if token.arg else "")
        if token.name in ("value", "text"):
            if self.allow(at, what) == "style":
                self.value("x", at, what)           # any word: the rest of its declaration is judged when the attribute closes
        elif token.name in ("slot", "content", "menu", "menuLinks"):
            self.between(at, what)

    def block(self, piece, at):
        """Judge one `if` or `unless`, and all it holds."""
        form = "{{#%s:%s}}" % (piece.kind, piece.name)
        mine = self._kind(14) if self.state == "quoted" and not self.closing and self.tag not in CLOSED_TAGS else None
        in_tag = self.state in ("tagname", "beforeattr", "attrname", "aftername") and not self.closing
        if self.state == "data":
            self.inner(piece, at, form)
            if self.state != "data":
                raise at.error("%s starts between tags and ends in %s" % (form, self.place()), fix="close in the block each tag it opens")
        elif mine in ("text", "custom"):
            fault = self.not_plain(piece.pieces)
            if fault:
                raise at.error("%s stands in %s and holds %s" % (form, self.place(), fault), fix="inside an attribute a block holds text and values, with no quote, < or >")
            self.inner(piece, at, form)
        elif in_tag:
            if not (_ATTRS_AFTER_SPACE if self.last and self.last in _SPACE else _ATTRS).match(self.sketch(piece.pieces)):
                raise at.error("%s stands in the tag <%s> and does not hold whole attributes, each after a space and with its value in quotes" % (form, self.tag), fix=_FIX)
            self.inner(piece, at, form)
            self.last, self.ended = "", (at, form)
        else:
            raise at.error("%s stands in %s, where a block is not allowed" % (form, self.place()), fix=_FIX)

    def inner(self, piece, at, form):
        """Read what a block holds; each element it opens is to close in it."""
        self.blocks.append((at, form, len(self.elements)))
        self.run(piece.pieces)
        _at, _form, had = self.blocks.pop()
        if len(self.elements) > had:
            raise at.error("%s opens <%s> and does not close it" % (form, self.elements[-1]), fix="write </%s> in the block, or move the tag out of it" % self.elements[-1])

    def not_plain(self, pieces):
        """What in `pieces` may not stand in a text attribute, in words, or None."""
        for piece in pieces:
            if isinstance(piece, Text):
                m = _NOT_IN_TEXT.search(piece.html)
                fault = m.group(0) if m else None
            elif isinstance(piece, Section):
                fault = self.not_plain(piece.pieces)
            elif isinstance(piece, Token):
                fault = None if piece.name in _PLAIN else "{{%s}}" % piece.name
            else:
                fault = "a part or a list"
            if fault:
                return fault
        return None

    def sketch(self, pieces):
        """The markup of `pieces` with each token and inner block as one mark; what prints markup of its own is `_MARKUP`."""
        out = []
        for piece in pieces:
            if isinstance(piece, Text):
                out.append(piece.html)
            elif isinstance(piece, Section):
                out.append(_BLOCK if piece.kind in _KINDS else self.sketch(piece.pieces))
            else:
                out.append(_VALUE if isinstance(piece, Token) and piece.name in _PLAIN else _MARKUP)
        return "".join(out)

    # ---- the elements
    def _in_beforeattr(self, s, i):
        if s[i] != ">":
            self.slash = s[i] == "/"
        return Places._in_beforeattr(self, s, i)

    def _start_tag(self, closing, i):
        self.slash = False
        return Places._start_tag(self, closing, i)

    def _end_tag(self, i):
        tag, closing = self.tag, self.closing
        after = Places._end_tag(self, i)
        foreign = "svg" in self.elements or "math" in self.elements
        if closing:
            self.closed(tag)
        elif tag not in _VOID and not (self.slash and (foreign or (tag not in _HTML and "-" not in tag))):
            self.elements.append(tag)
        return after

    def closed(self, tag):
        """An end tag was read."""
        if not self.blocks:
            if tag in self.elements:
                del self.elements[len(self.elements) - 1 - self.elements[::-1].index(tag):]
            return
        at, form, had = self.blocks[-1]
        if len(self.elements) > had and self.elements[-1] == tag:
            self.elements.pop()
            return
        if tag in self.elements[had:]:
            raise at.error("%s closes <%s> while <%s> is still open in it" % (form, tag, self.elements[-1]), fix="write </%s> first" % self.elements[-1])
        raise at.error("%s closes <%s>, which it does not open" % (form, tag), fix="move the whole element into the block, or out of it")
