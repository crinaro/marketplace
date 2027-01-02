"""pieces: what a hand-made page, a part or a list is read into, and a place in a source file (design-site-studio-handmade-sites section 6.1, dev 1274;
design-site-studio-full-site sections 4.4 to 4.7, dev 1293). `calls` makes the pieces and re-binds every name here; the other modules read them.

STABLE SIGNATURES:

  Text(html, line)             markup, comments already out.
  Token(name, arg, line)       `{{link:work}}`, `{{root}}`, `{{nav}}`, and of the new forms `value`, `text`, `content`, `menu`, `menuLinks` and, at schema 14,
                               `slot`; `arg` is None without one.
  Section(kind, name, pieces, line)
                               a block: `kind` is "page", "menu" or, at schema 14, "if" or "unless".
  Call(name, args, body, line, slots)
                               a `{{part:}}`. `args` is {key: a value to work out}; `body` its pieces, or None for the form without one; `slots` the
                               `Slot`s written in the body, which are not in `body`.
  Slot(name, pieces, line)     a `{{#slot:name}} ... {{/slot}}` (schema 14).
  Each(name, part, args, line) `{{each:name part="card"}}` (schema 14): `name` the list, `part` the part's name, `args` the other values.
  Item(args, body, line, slots)
                               one item of a list (schema 14), read as a call is.
  At(path, line, by=None)      a place in a source file. `.where()` is `site/parts/card.html:4`; `.error(message, fix)` is the `ContentError` to raise, its
                               message starting with the place and ending with `used by` and each call that led there, innermost first.
  walk(pieces)                 every piece, those inside blocks, bodies, slots and values included: a call's values, then its body, then its slots.
  tokens_of(args)              the `Token`s in a call's values, in order.
  passed(value)                the name `x` when the value to work out is exactly `{{value:x}}`, else None. `passed_slot(slot)`: the same for a slot block that
                               holds exactly `{{slot:x}}`."""

from collections import namedtuple

from contentmodel.errors import ContentError

Text = namedtuple("Text", "html line")
Token = namedtuple("Token", "name arg line")
Section = namedtuple("Section", "kind name pieces line")
Call = namedtuple("Call", "name args body line slots", defaults=((),))
Slot = namedtuple("Slot", "name pieces line")
Each = namedtuple("Each", "name part args line")
Item = namedtuple("Item", "args body line slots", defaults=((),))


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


def tokens_of(args):
    """See the module docstring."""
    return [token for value in args.values() for token in value if isinstance(token, Token)]


def passed(value):
    """See the module docstring."""
    return value[0].arg if len(value) == 1 and isinstance(value[0], Token) and value[0].name == "value" else None


def passed_slot(slot):
    """See the module docstring."""
    only = slot.pieces[0] if len(slot.pieces) == 1 else None
    return only.arg if isinstance(only, Token) and only.name == "slot" else None


def walk(pieces):
    """See the module docstring."""
    for piece in pieces:
        yield piece
        if isinstance(piece, (Call, Each, Item)):
            for token in tokens_of(piece.args):
                yield token
        if isinstance(piece, (Section, Slot)):
            inside = piece.pieces
        elif isinstance(piece, (Call, Item)):
            inside = (piece.body or ()) + tuple(piece.slots)
        else:
            continue
        for inner in walk(inside):
            yield inner
