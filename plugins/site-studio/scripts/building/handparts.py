"""handparts: a hand-made page put together from its parts, site text and menus by the build (design-site-studio-handmade-sites sections 6 and 7,
dev 1274; design-site-studio-full-site section 4, dev 1293). `pageparts` reads the forms; this module answers it for the site being built.

    page(b, path, text)      -> `assembly.Assembled(text, parts)` of the page file `path`, whose decoded text is `text` (comments still in). Call it
                                only for a page `sitetext.uses_forms` is true of; every other page takes the path it took in 0.18.0.
    unused_notes(b)          -> one note for each file of `site/parts/` and, from schema 14, of `site/lists/` that no page uses, and for each thing an item of
                                a list gives that no part printing the list printed, after every page is built. Below schema 13 (14) the folder is not
                                read, so nothing is said about it.

`b` is the `_Builder`; its `hand_parts` is the one `calls.Parts` of the build, so each part is read once and never kept for the next build."""

from building import menus
from building.outcomes import BuildError
from building.tokens import nfc
from configschema.configkeys import LISTS_FOLDER, PARTS_FOLDER
from configschema.menucheck import is_on
from pageparts import assembly, calls, lists


class _PageHost(assembly.Host):
    """What the build answers for the one page `path`. Every refusal is made by the place it stands in, a part's line included."""

    def __init__(self, b, path):
        self.b, self.out = b, nfc(path[len("site/src/"):])
        self.schema = b.cfg.schema
        self.at_root, self.site_text = b.cfg.served_at_root(), b.cfg.text
        self.escaped = b.token_place(self.out, featured=True)
        self.unescaped = b.token_place(self.out, escape=False)
        self.held = False                   # the build itself printed a held picture (`_Builder.link_held`)

    def plain(self, token, at):
        """See `assembly.Host`."""
        return self.b.token_html(token.name, token.arg, self.unescaped, at.error)

    def printed(self, token, at):
        """See `assembly.Host`."""
        if token.name == "home" and self.b.token_read("home", self.escaped):
            return self._built(at, self.b.home_part, token.arg, self.out, at.path, at.line, True)
        return self._built(at, self.b.token_html, token.name, token.arg, self.escaped, at.error)

    def menu(self, token, at):
        """See `assembly.Host`."""
        menus.named(self.b.cfg, token.arg, "{{%s:%s}}" % (token.name, token.arg), at.error)
        return self._built(at, menus.html, self.b, token.arg, "item" if token.name == "menu" else "link", self.out)

    def keep(self, section, at):
        """See `assembly.Host`."""
        if section.kind == "menu":
            return is_on(menus.named(self.b.cfg, section.name, "{{#menu:%s}}" % section.name, at.error), self.out)
        return self.b.section_applies(section.name, self.escaped.keys, at.error)

    def _built(self, at, make, *args):
        """The markup `make(*args)` returns; a refusal the build words itself is given the place."""
        try:
            markup = make(*args)
        except BuildError as e:
            said = str(e)
            raise at.error(said[len(at.where()) + 2:] if said.startswith(at.where() + ": ") else said, fix=e.fix or "fix what is named above")
        self.held = self.held or self.b.prints_held(markup)
        return markup


def page(b, path, text):
    """See the module docstring."""
    host = _PageHost(b, path)
    made = assembly.assemble(path, text, b.hand_parts, host)
    return made._replace(text=b.link_held(made.text, "", host.out)) if host.held else made


def unused_notes(b):
    """See the module docstring."""
    if b.cfg.siteKind == "portfolio" or b.cfg.schema < 13:
        return []
    left = set(PARTS_FOLDER + name + ".html" for name in b.hand_parts.names())
    if b.cfg.schema >= 14:
        left.update(LISTS_FOLDER + name + ".html" for name in lists.names(b.files))
    for info in b.pages.values():
        left.difference_update(info.get("parts", ()))
    for info in b.pages.values():               # a part named only in a block that does not apply is in use all the same
        if not left:
            break
        if info["kind"] == "site":
            left.difference_update(calls.built_from(info["source"], b.files, b.cfg.schema))
    notes = ["%s: no page uses this %s" % (path, "list" if path.startswith(LISTS_FOLDER) else "part") for path in sorted(left)]
    return notes + lists.unread_notes(b.hand_parts)
