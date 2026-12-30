"""assembly: one hand-made page put together from its parts, their bodies, site text and menus (design-site-studio-handmade-sites sections 6.1 to 6.4,
dev 1274). It knows the forms, the nesting and the places; the build tells it everything about the site through a `Host`.

STABLE SIGNATURES:

  assemble(path, text, parts, host)  -> `Assembled(text, parts)`: the page's markup, and the repo paths of the parts it used, in order of first use.
                                        `path` is the page's repo path, `text` its text as decoded (comments still in), `parts` the build's one
                                        `calls.Parts`. Raises `ContentError` with `path`, `lineno` and `fix`, naming the part's line, then `used by`
                                        and each call back to the page. Call it only for a page `sitetext.uses_forms` is true of.
  Host                               what the build answers; subclass it, one object per page:
    .at_root                         `SiteConfig.served_at_root()`
    .site_text                       `SiteConfig.text`
    .plain(token, at)                -> the PLAIN text of a `link`, `root`, `siteTitle`, `siteUrl`, `name` or `year` token that stands in a value: nothing
                                        escaped, because it is escaped where the value is printed.
    .printed(token, at)              -> the MARKUP of any older token in a page or a part, as on the page that uses it (`{{link:}}`, `{{root}}`,
                                        `{{siteTitle}}` escaped, `{{nav}}`); it refuses a token it does not know.
    .menu(token, at)                 -> the markup of a `{{menu:}}` or `{{menuLinks:}}` (`token.name` says which): "" on a page the menu is not on.
    .keep(section, at)               -> whether a `{{#page:}}` or `{{#menu:}}` block applies (`section.kind`, `section.name`). One that does not is
                                        dropped whole: nothing in it is looked up.
                                     Each refuses with `raise at.error(message, fix)`.

Who owns what. A part sees only the values its call gives. A body belongs to the file that wrote it: its values, its place in the chain of calls and its
lines are that file's, so `box` inside the body of `box` is no cycle. What a part needs (`Part.needs`) is asked for whole, blocks that do not apply
included: there are no optional values. Every file and every body ends between tags, as it began."""

from collections import namedtuple

from pageparts.calls import At, Call, Section, Text, read, work_out
from pageparts.places import Places

Assembled = namedtuple("Assembled", "text parts")


class Host(object):
    """See the module docstring."""

    at_root = False
    site_text = {}

    def plain(self, token, at):
        """See the module docstring."""
        raise NotImplementedError

    def printed(self, token, at):
        """See the module docstring."""
        raise NotImplementedError

    def menu(self, token, at):
        """See the module docstring."""
        raise NotImplementedError

    def keep(self, section, at):
        """See the module docstring."""
        raise NotImplementedError


class _Frame(object):
    """One file being printed: the page, or a part for one call. `writer` is the frame whose file holds the call's body, `chain` the names of
    the parts that are open around it, itself last, and `by` the call it was used by."""

    def __init__(self, path, chain=(), values=None, body=None, writer=None, by=None):
        self.path, self.chain, self.values, self.body, self.writer, self.by = path, chain, values or {}, body, writer, by


class _Page(object):
    def __init__(self, parts, host):
        self.parts, self.host, self.places = parts, host, Places(host.at_root)
        self.out, self.used = [], []

    def markup(self, html):
        """Print markup, and let the place reader follow it."""
        self.places.text(html)
        self.out.append(html)

    def run(self, pieces, frame):
        """Print the pieces of `frame`'s file, or of a body it wrote."""
        for piece in pieces:
            if isinstance(piece, Text):
                self.markup(piece.html)
                continue
            at = At(frame.path, piece.line, frame.by)
            if isinstance(piece, Section):
                if self.host.keep(piece, at):
                    self.run(piece.pieces, frame)
            elif isinstance(piece, Call):
                self.call(piece, frame, at)
            else:
                self.token(piece, frame, at)

    def token(self, token, frame, at):
        """Print one token."""
        what = "{{%s%s}}" % (token.name, ":" + token.arg if token.arg else "")
        if token.name in ("value", "text"):
            self.out.append(self.places.value(self.answer(token, frame, at), at, what))
        elif token.name == "content":
            self.places.between(at, what)
            self.run(frame.body, frame.writer)
            self.places.between(at, "the end of the body {{content}} prints")
        elif token.name in ("menu", "menuLinks"):
            self.places.between(at, what)
            self.markup(self.host.menu(token, at))
        else:
            self.markup(self.host.printed(token, at))

    def answer(self, token, frame, at):
        """The plain text of a token in `frame`'s file."""
        if token.name == "value":
            return frame.values[token.arg]
        if token.name != "text":
            return self.host.plain(token, at)
        if token.arg not in self.host.site_text:
            raise at.error("{{text:%s}} names no text in site.json" % token.arg, fix="add \"%s\" to 'text' in site/site.json, or fix the name" % token.arg)
        return self.host.site_text[token.arg]

    def call(self, call, frame, at):
        """Print one part."""
        what = "{{part:%s}}" % call.name
        self.places.between(at, what)
        if call.name in frame.chain:
            chain = frame.chain[frame.chain.index(call.name):] + (call.name,)
            raise at.error("%s uses itself: %s" % (what, " -> ".join(chain)), fix="take one of these calls out of its part")
        part = self.parts.get(call.name, at)
        for key in call.args:
            if key not in part.needs:
                raise at.error("%s gives \"%s\", which %s never prints" % (what, key, part.path),
                               fix="remove it, or print it in the part with {{value:%s}}" % key)
        for key, line in part.needs.items():
            if key not in call.args:
                raise at.error("%s gives no \"%s\", which %s:%d prints" % (what, key, part.path, line), fix="add %s=\"...\" to the call" % key)
        if call.body is not None and part.content_line is None:
            raise at.error("%s has a body, and %s has no {{content}} to print it" % (what, part.path),
                           fix="use the form without a body, or put {{content}} in the part")
        if call.body is None and part.content_line is not None:
            raise at.error("%s has no body, which %s:%d prints" % (what, part.path, part.content_line),
                           fix="write {{#part:%s}} ... {{/part}} around the body" % call.name)
        values = dict((key, work_out(value, at, lambda token, where: self.answer(token, frame, where))) for key, value in call.args.items())
        if part.path not in self.used:
            self.used.append(part.path)
        self.run(part.pieces, _Frame(part.path, frame.chain + (call.name,), values, call.body, frame, at))
        self.places.between(At(part.path, part.last_line, at), "the end of the part")


def assemble(path, text, parts, host):
    """See the module docstring."""
    page = _Page(parts, host)
    page.run(read(path, text), _Frame(path))
    return Assembled("".join(page.out), page.used)
