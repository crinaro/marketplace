"""navmenus.py -- the `nav` family of the site gate on a site that sets `menus` (schema 13; design-site-studio-handmade-sites section 7, dev 1274). A
mixin of `checker.Checker`. Without `menus`, `pagemeta.nav` runs 0.18.0's rule and nothing here is asked.

It works from `site.json`, never from another page, so a menu typed by hand is held to it like a printed one:

  1. every held page but the 404 is on at least one menu (`menucheck.menus_on`, the build's own rule);
  2. every menu a page is on stands in a `<nav>` of that page that a visitor is shown. The home page has a `<nav>` with links, as before;
  3. EVERY `<nav>` is judged: its links are one of the page's menus, the same (label, address) pairs in the same order. One other form passes: a
     contents list, whose links all go to a `#` place on the same page (`links` checks that the places exist). An empty `<nav>` is a finding;
  4. the 404 page needs no menu, and a `<nav>` on it is one of the site's menus, or a contents list;
  5. every held page links to the home page (`pagemeta.links_home`, today's rule), and `reachable` is unchanged.

THERE IS NO WAIVER, and none may be added: a page cannot leave the rules, and what `site.json` declares about its menus the build prints.

HOW A `<nav>` IS READ (`navs_of`). One inside another counts with the outer one. A LABEL is the link's visible text, spaces collapsed: not the text of
an element with `aria-hidden="true"` or `hidden`, nor of one a browser prints nothing of (`_NOT_SHOWN`: a script, a `<template>`, an svg's `<title>`).
An `alt` text and an `aria-label` are not visible text, so a link that is only a picture has no label and equals no item. An `<area>` is a link with
no label. An ADDRESS is compared after `Checker.read` and `resolve`, so any spelling of a page is that page; a `?query` or a `#place` makes it another
address. A `<nav>` inside a `<template>` or `<noscript>`, or hidden, is judged like any other, and no menu STANDS in it. Markup is read as a
browser reads it where a reading could hide a link: the first of a repeated attribute counts, `<nav/>` opens a `<nav>`, and an end tag does not
reach out of a `<template>`. A tag that is never closed is `structure`'s finding too.

NOT SEEN: what a stylesheet or a script hides, shows or adds, and links in an element that is no `<nav>` (`role="navigation"` included)."""

import unicodedata
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

from configschema.menucheck import item_key, menus_on, page_key
from sitechecks.address import OTHER
from sitechecks.page import _TRACKED, _VOID

_NOT_SHOWN = frozenset(["template", "noscript", "script", "style", "title", "desc", "metadata", "textarea", "iframe", "object", "video", "audio", "canvas",
                        "select", "datalist", "noembed", "noframes", "xmp", "plaintext"])
_BREAKS = frozenset(["br", "div", "p", "li", "ul", "ol", "dl", "dt", "dd", "section", "article", "header", "footer", "aside", "table", "tr", "td", "th",
                     "h1", "h2", "h3", "h4", "h5", "h6"])          # a reader sees a space or a new line here
_FOREIGN = ("svg", "math")
NOT_FOUND = "404.html"


class Nav(object):
    """One outermost `<nav>`: `links` is [(label, href)] in page order, `shown` False when a menu cannot stand in it."""

    def __init__(self, shown):
        self.shown, self.held = shown, []          # held: [(href, [text])]

    @property
    def links(self):
        """See the class docstring."""
        return [(plain("".join(text)), href) for href, text in self.held]


class _NavReader(HTMLParser):
    """Every `<nav>` of one page (the module docstring says how)."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.navs = []
        self._stack = []            # (tag, whether it hides what is in it)
        self._nav = None            # (the open Nav, its place in the stack)
        self._link = None           # (the open link's (href, [text]), its place in the stack)

    def _hidden(self):
        return any(hides for _tag, hides in self._stack[self._nav[1] + 1 if self._nav else 0:])

    def _say(self, text):
        if self._link and not self._hidden():
            self._link[0][1].append(text)

    def handle_starttag(self, tag, attrs):
        a = dict((k, v or "") for k, v in reversed(attrs))          # a browser keeps the first of a repeated attribute
        if tag in _BREAKS:
            self._say(" ")
        href = a.get("href", a.get("xlink:href")) if tag in ("a", "area") else None
        if tag == "area" and href is not None and self._nav:
            self._nav[0].held.append((href, []))
        if tag in _VOID:
            return
        shown = not self._hidden()
        hides = tag in _NOT_SHOWN or "hidden" in a or a.get("aria-hidden", "").strip().lower() == "true"
        self._stack.append((tag, hides))
        if tag == "nav" and not self._nav:
            nav = Nav(shown and not hides)
            self.navs.append(nav)
            self._nav = (nav, len(self._stack) - 1)
            if self._link:                      # a link around the <nav> is a link in it
                nav.held.append(self._link[0])
        elif tag == "a":                        # a link ends where the next one starts
            self._link = ((href, []), len(self._stack) - 1) if href is not None else None
            if self._link and self._nav:
                self._nav[0].held.append(self._link[0])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID and any(t in _FOREIGN for t, _h in self._stack):
            self.handle_endtag(tag)             # elsewhere the `/` means nothing: `<nav/>` opens one

    def handle_endtag(self, tag):
        if tag in _BREAKS:
            self._say(" ")
        for i in range(len(self._stack) - 1, -1, -1):
            here = self._stack[i][0]
            if here == tag:
                del self._stack[i:]
                if self._nav and self._nav[1] >= i:
                    self._nav = None
                if self._link and self._link[1] >= i:
                    self._link = None
                return
            if tag not in _NOT_SHOWN and (here in _NOT_SHOWN or (here in _TRACKED and tag not in _TRACKED)):
                return                          # it does not reach out of a <template>, and a </span> does not close a <nav>

    def handle_data(self, data):
        self._say(data)


def plain(text):
    """A label as it is compared: spaces collapsed, in NFC."""
    return unicodedata.normalize("NFC", " ".join(text.split()))


def navs_of(source):
    """[Nav] of the page text `source`, in page order."""
    p = _NavReader()
    try:
        p.feed(source)
        p.close()
    except Exception:       # noqa: BLE001 -- markup the parser cannot take is the page's own finding (`page.parse_page`)
        pass
    return p.navs


def _shown(pair):
    """One (label, address) for a message."""
    label, where = pair
    if isinstance(where, tuple):
        page, query, place = where
        where = page + ("?" + query if query else "") + ("#" + place if place else "")
    return "'%s' (%s)" % (label, where) if label else "a link with no visible text (%s)" % where


def difference(want, got):
    """How the links `got` differ from the menu's links `want`, in words; "" when they are equal."""
    if want == got:
        return ""
    out = [word + ", ".join(_shown(p) for p in pairs) for word, pairs in (
        ("missing ", [p for p in want if p not in got]), ("extra ", [p for p in got if p not in want])) if pairs]
    return "; ".join(out) or "the same links in another order, or one of them twice"


class NavMenuChecks(object):
    """The `nav` family under `menus` (a mixin of `Checker`)."""

    def address_of(self, rel, url):
        """What the address `url` on the page `rel` leads to, equal for every spelling of one address: (output path, query, place) for a page or file
        of this site, else the full address as text."""
        k, rest = self.read(rel, url)
        if k == "fragment":
            return rel, "", unquote(rest)
        if k in ("rel", "internal"):
            path = rest if k == "internal" else url
            target, place, problem = self.resolve(rel, path)
            return url if problem else (target, urlsplit(path).query, place)
        if k == "mail":
            return "mailto:" + rest
        if k in ("external", OTHER):
            try:
                u = urlsplit(rest)
                return u._replace(netloc=u.netloc.lower(), path=u.path or "/").geturl()
            except ValueError:              # an address no browser can follow is its own text
                return rest
        return url

    def menu_links(self):
        """{menu name: [(label, address)]} of `site.json`, as `address_of` writes an address. An item whose page is not in the tree equals no link."""
        built = dict((page_key(rel), rel) for rel in sorted(self.pages) if rel != "index.html")
        built[page_key("index.html")] = "index.html"
        out = {}
        for name, menu in self.cfg.menus.items():
            out[name] = [(plain(i["label"]), self.address_of("index.html", i["url"]) if item_key(i) is None
                          else (built.get(item_key(i), "no page " + item_key(i)), "", "")) for i in menu["items"]]
        return out

    def nav_by_menus(self):
        """The rules of the module docstring over every held page."""
        fam = "nav"
        home = self.pages.get("index.html")
        if home is None:
            return
        menus = self.menu_links()
        if not any(n.links for n in navs_of(home.source)):
            self.r.add(fam, "index.html", "the home page has no primary navigation")
        for rel in self.held_pages:
            self.links_home(rel)
            mine = menus_on(self.cfg.menus, rel)
            navs = [(n.shown, [(label, self.address_of(rel, href)) for label, href in n.links]) for n in navs_of(self.pages[rel].source)]
            if rel == NOT_FOUND:
                mine = list(menus)              # any of the site's menus may stand on it, and none has to
            else:
                if not mine:
                    self.r.add(fam, rel, "no menu covers this page: add it to a menu's `on` in site.json")
                for name in mine:
                    if not any(shown and links == menus[name] for shown, links in navs):
                        self.r.add(fam, rel, "the menu %s is on this page, and no nav element that a visitor is shown holds exactly its links" % name)
            for i, (_shown_nav, links) in enumerate(navs):
                self._judge(rel, "%d of %d" % (i + 1, len(navs)), links, mine, menus)
        self.r.count(fam, len(self.held_pages))

    def _judge(self, rel, which, links, mine, menus):
        """Rule 3 for one `<nav>` of the page `rel`: `links` its pairs, `mine` the menus it may be, `menus` every menu's pairs."""
        fam = "nav"
        if not links:
            self.r.add(fam, rel, "nav element %s holds no link" % which)
            return
        if any(links == menus[name] for name in mine) or all(self._is_place(rel, where) for _label, where in links):
            return
        other = next((name for name in menus if links == menus[name]), None)
        if other:
            why = "it is the menu %s, whose `on` leaves this page out" % other
        elif not mine:
            why = "the page is on none"
        else:
            near = max(mine, key=lambda name: len([p for p in links if p in menus[name]]))
            why = "against the menu %s: %s" % (near, difference(menus[near], links))
        self.r.add(fam, rel, "nav element %s is no menu of this page: %s" % (which, why))

    @staticmethod
    def _is_place(rel, where):
        """True for a `#` place on the page `rel` itself."""
        return isinstance(where, tuple) and where[0] == rel and not where[1] and bool(where[2])
