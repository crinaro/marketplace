"""assembly: one hand-made page put together from its parts, their bodies, site text and menus (design-site-studio-handmade-sites sections 6.1 to 6.4,
dev 1274), and from schema 14 from slots, blocks and lists (design-site-studio-full-site sections 4.4 to 4.7, dev 1293). It knows the forms, the nesting and the places; the build tells it everything about the site through a `Host`.

STABLE SIGNATURES:

  assemble(path, text, parts, host)  -> `Assembled(text, parts)`: the page's markup, and the repo paths of the parts and lists it used, in order of first use.
                                        `path` is the page's repo path, `text` its text as decoded (comments still in), `parts` the build's one
                                        `calls.Parts`. Raises `ContentError` with `path`, `lineno` and `fix`, naming the part's line, then `used by`
                                        and each call back to the page. Call it only for a page `sitetext.uses_forms` is true of.
  Host                               what the build answers; subclass it, one object per page:
    .schema                          `SiteConfig.schema`, the same `parts` was made with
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
included. Every file, every body and every slot ends between tags, as it began.

Schema 14. `blocks.names` says which names a part can do without. A body or a slot is GIVEN when it holds more than white space once it is put together,
so `_Page.given` may put one together before it is printed; what it makes there is thrown away. A given slot or body that no block that applies printed is
refused: nothing a person wrote is lost in silence. An item of a list is a file's frame too: its values, slots and body are the list's own, and the chain
they carry holds the list."""

from collections import namedtuple

from configschema.sitetext import FORM_14_RE
from pageparts import lists
from pageparts.calls import read, work_out
from pageparts.pieces import At, Call, Each, Section, Text, passed, passed_slot, walk
from pageparts.places import Places

Assembled = namedtuple("Assembled", "text parts")
_SPACE = " \t\n\f\r"


class Host(object):
    """See the module docstring."""

    schema = 13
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


class _Held(object):
    """A body or a slot a call wrote: its pieces and the frame of the file that wrote them. `has` is None until `_Page.given` is asked."""

    def __init__(self, pieces, writer):
        self.pieces, self.writer, self.has, self.printed = pieces, writer, None, False


class _Frame(object):
    """One file being printed: the page, a list for one item, or a part for one call. `chain` holds the names of the parts and lists that are open
    around it, itself last, `body` and `slots` the `_Held` a call gave it, and `by` the call it was used by."""

    def __init__(self, path, chain=(), values=None, body=None, slots=None, by=None):
        self.path, self.chain, self.values, self.body, self.slots, self.by = path, chain, values or {}, body, slots or {}, by


class _Page(object):
    def __init__(self, parts, host, used=None):
        self.parts, self.host, self.places, self.new = parts, host, Places(host.at_root, host.schema), host.schema >= 14
        self.out, self.used = [], [] if used is None else used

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
                if self.applies(piece, frame, at):
                    self.run(piece.pieces, frame)
            elif isinstance(piece, Call):
                self.call(piece, frame, at)
            elif isinstance(piece, Each):
                self.each(piece, frame, at)
            else:
                self.token(piece, frame, at)

    def token(self, token, frame, at):
        """Print one token."""
        what = "{{%s%s}}" % (token.name, ":" + token.arg if token.arg else "")
        if token.name in ("value", "text"):
            self.out.append(self.places.value(self.answer(token, frame, at), at, what))
        elif token.name == "content":
            self.held(frame.body, at, what, "the body")
        elif token.name == "slot" and token.arg:
            if not self.new:
                raise at.error("%s needs \"schema\": 14 in site/site.json" % what, fix="run `build.py raise-schema --to 14`, or remove it")
            self.held(frame.slots[token.arg], at, what, "the slot")
        elif token.name in ("menu", "menuLinks"):
            self.places.between(at, what)
            self.markup(self.host.menu(token, at))
        else:
            self.markup(self.host.printed(token, at))

    def held(self, held, at, what, name):
        """Print a body or a slot, as the file that wrote it means it."""
        self.places.between(at, what)
        held.printed = True
        self.run(held.pieces, held.writer)
        self.places.between(at, "the end of %s %s prints" % (name, what))

    def given(self, held):
        """Whether a body or a slot was given: it holds more than white space once it is put together (below schema 14, whether it was written)."""
        if held is None or held.has is not None:
            return held is not None and held.has
        held.has = not self.new or any(isinstance(p, Text) and p.html.strip(_SPACE) for p in held.pieces)
        if not held.has:
            trial = _Page(self.parts, self.host, self.used)
            trial.run(held.pieces, held.writer)
            held.has = bool("".join(trial.out).strip(_SPACE))
        return held.has

    def applies(self, section, frame, at):
        """Whether a block prints."""
        if section.kind not in ("if", "unless"):
            return self.host.keep(section, at)
        name = section.name
        if name == "content":
            there = self.given(frame.body)
        else:
            there = bool(frame.values[name]) if name in frame.values else self.given(frame.slots.get(name))
        return there == (section.kind == "if")

    def answer(self, token, frame, at):
        """The plain text of a token in `frame`'s file."""
        if token.name == "value":
            return frame.values[token.arg]
        if token.name != "text":
            return self.host.plain(token, at)
        if token.arg not in self.host.site_text:
            raise at.error("{{text:%s}} names no text in site.json" % token.arg, fix="add \"%s\" to 'text' in site/site.json, or fix the name" % token.arg)
        return self.host.site_text[token.arg]

    def worked(self, args, frame, at):
        """{name: its plain text} of a call's values. One that only passes on a value this file was not given is left out (schema 14)."""
        out = {}
        for key, value in args.items():
            if self.new and passed(value) is not None and passed(value) not in frame.values:
                continue
            out[key] = work_out(value, at, lambda token, where: self.answer(token, frame, where))
        return out

    def slots(self, slots, frame):
        """{name: `_Held`} of a call's slots. One that only passes on a slot is that slot, or left out when this file was not given it."""
        out = {}
        for slot in slots:
            held = frame.slots.get(passed_slot(slot)) if passed_slot(slot) is not None else _Held(slot.pieces, frame)
            if held is not None:
                out[slot.name] = held
        return out

    def call(self, call, frame, at):
        """Print one part."""
        what = "{{part:%s}}" % call.name
        self.places.between(at, what)
        part = self.part(call.name, what, frame, at)
        self.known(what, call.args, part, at)
        for slot in call.slots:
            if slot.name not in part.said.slots:
                raise At(frame.path, slot.line, frame.by).error("%s gives the slot \"%s\", which %s never prints" % (what, slot.name, part.path),
                                                                fix="remove it, or print it in the part with {{slot:%s}}" % slot.name)
        self.fill(part, what, call, self.worked(call.args, frame, at), frame, at)

    def part(self, name, what, frame, at):
        """The part `name`, which is not open around this call."""
        if name in frame.chain:
            chain = frame.chain[frame.chain.index(name):] + (name,)
            raise at.error("%s uses itself: %s" % (what, " -> ".join(chain)), fix="take one of these calls out of its part")
        return self.parts.get(name, at)

    def known(self, what, args, part, at):
        """Refuse a value the part never prints or asks about."""
        for key in args:
            if key in part.said.slots:
                raise at.error("%s gives \"%s\" as a value, and %s:%d prints it as a slot" % (what, key, part.path, part.said.slots[key]),
                               fix="write {{#slot:%s}} ... {{/slot}} in the body of the call" % key)
            if key not in part.said.values and key not in part.said.asked:
                raise at.error("%s gives \"%s\", which %s never prints" % (what, key, part.path),
                               fix="remove it, or print it in the part with {{value:%s}}" % key)

    def each(self, each, frame, at):
        """Print one part for each item of a list."""
        what, mine = "{{each:%s}}" % each.name, lists.entry(each.name)
        self.places.between(at, what)
        if mine in frame.chain:
            chain = frame.chain[frame.chain.index(mine):] + (mine,)
            raise at.error("%s uses itself: %s" % (what, " -> ".join(chain)), fix="take one of these calls out of its part or list")
        part = self.part(each.part, "{{part:%s}}" % each.part, frame, at)
        listed = lists.get(self.parts, each.name, at)
        self.known(what, each.args, part, at)
        lists.clash(listed, each.args, at)
        lists.seen(self.parts, listed, part)
        if listed.path not in self.used:
            self.used.append(listed.path)
        common = self.worked(each.args, frame, at)
        for item in listed.items:
            own, here = _Frame(listed.path, frame.chain + (mine,), by=at), At(listed.path, item.line, at)
            self.known("the item", [key for key in item.args if key in part.said.slots], part, here)
            for slot in item.slots:
                if slot.name in part.said.values:
                    raise At(listed.path, slot.line, at).error("the item gives \"%s\" as a slot, and %s:%d prints it as a value" % (slot.name, part.path, part.said.values[slot.name]),
                                                               fix="write %s=\"...\" in the item" % slot.name)
            self.fill(part, "the item", item, dict(common, **self.worked(item.args, own, here)), own, here)

    def fill(self, part, what, call, values, frame, at):
        """Print `part` with what `call`, a call or an item that `frame`'s file wrote at `at`, gives it."""
        item, said, slots = not isinstance(call, Call), part.said, self.slots(call.slots, frame)
        for key, line in said.needs.items():
            if key not in values:
                if key in call.args:
                    raise at.error("%s passes on \"%s\", which was not given here, and %s:%d prints" % (what, key, part.path, line),
                                   fix="give it where %s is used, or put what prints it in {{#if:%s}} ... {{/if}}" % (frame.path, key))
                raise at.error("%s gives no \"%s\", which %s:%d prints" % (what, key, part.path, line),
                               fix="add %s=\"...\" to the %s%s" % (key, "item" if item else "call", self.later(part.pieces)))
        for name, line in said.slot_needs.items() if self.new else ():
            if not self.given(slots.get(name)):
                raise at.error("%s gives no slot \"%s\", which %s:%d prints" % (what, name, part.path, line),
                               fix="write {{#slot:%s}} ... {{/slot}} in its body, or print it in {{#if:%s}} ... {{/if}}" % (name, name))
        body = None if call.body is None else _Held(call.body, frame)
        if said.content is None and not item and self.given(body):
            raise at.error("%s has a body, and %s has no {{content}} to print it" % (what, part.path),
                           fix="use the form without a body, or put {{content}} in the part" + self.later(call.body))
        if said.content_need is not None and (body is None or (call.slots and not self.given(body))):
            raise at.error("%s has no body, which %s:%d prints" % (what, part.path, said.content_need),
                           fix="write {{#item ...}} ... {{/item}} around the body" if item else "write {{#part:%s}} ... {{/part}} around the body" % part.name)
        if part.path not in self.used:
            self.used.append(part.path)
        self.run(part.pieces, _Frame(part.path, frame.chain + (part.name,), values, body, slots, at))
        self.places.between(At(part.path, part.last_line, at), "the end of the part")
        if self.new:
            self.nothing_lost(part, what, call, body, slots, frame, at)

    def later(self, pieces):
        """What to add to a fix where `pieces` hold a form of schema 14 on a site below it, which prints it as text."""
        written = None if self.new else next((m for m in (FORM_14_RE.search(p.html) for p in walk(pieces) if isinstance(p, Text)) if m), None)
        return "" if written is None else "; or, to have {{%s%s:...}} read and not printed, run `build.py raise-schema --to 14`" % written.groups()

    def nothing_lost(self, part, what, call, body, slots, frame, at):
        """Refuse a slot or a body that was given, that the part has a place for, and that no block that applies here printed."""
        fix = "remove it here, or print it in the part in a block that applies"
        for slot in call.slots:
            held = slots.get(slot.name)
            if slot.name in part.said.slots and held is not None and not held.printed and self.given(held):
                raise At(frame.path, slot.line, frame.by).error("the slot \"%s\" of %s is not printed: %s prints it only in a block that does not apply here"
                                                                % (slot.name, what, part.path), fix=fix)
        if body is not None and part.said.content is not None and not body.printed and self.given(body):
            raise at.error("the body of %s is not printed: %s prints it only in a block that does not apply here" % (what, part.path), fix=fix)


def assemble(path, text, parts, host):
    """See the module docstring."""
    page = _Page(parts, host)
    page.run(read(path, text, None, host.schema), _Frame(path))
    return Assembled("".join(page.out), page.used)
