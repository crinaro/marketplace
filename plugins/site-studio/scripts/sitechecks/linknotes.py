"""linknotes.py -- what a built site's addresses ask of the place it is served from, counted once for the build's printed lines and for the
publish step's refusal (design-site-studio-handmade-sites sections 4 and 5, dev 1274). It reports; it refuses nothing.

STABLE SIGNATURES. `texts` is {output path: str} of the site's `.html`, `.htm`, `.css`, `.js` and `.mjs` outputs (others are not read);
`files` is the set of every output path; `cfg` is the `SiteConfig`.

  needs_root(texts, files, cfg) -> [RootLink(page, url, refused)]: the addresses that work only when the site is served at a root: each `/`
      address, and each relative address of a path `otherSites` lists. `refused` is True when 0.18.0's gate refused that address where it
      stands, so an unchanged site cannot hold one; False for a `/` address on a carried page and for a SEEN place, which 0.18.0 let through.
      The publish step counts every row from schema 13, and only the `refused` rows below it. A SEEN address that names nothing here is left
      out (`names_nothing` has it). [] for a site that is not at a root.
  names_nothing(texts, files, cfg) -> [NoTarget(page, url)]: the addresses in SEEN places that start with `/` or name this site's own host, and
      name no page, file, folder with files in it or listed path. Printed, never refused. [] for a site that is not at a root.
  other_links(texts, cfg) -> [OtherUse(entry, links, page)]: one row per `otherSites` entry in its written order: how many addresses go there
      and the first page (by path) that holds one; `links` 0 and `page` None when none does.
  names(files, rest) -> True when `rest`, a path from the site root, names a page, a file, or a folder that holds published files
      (`'/img/' + name`): the rule for a path a script writes.
  script_paths(text) -> the `/` paths the text of a script uses (the `basepath` family's own pattern).

PLACES. CHECKED: what the gate resolves (`carriedpages.page_refs`, `css_refs`, the `/` paths in a `.js` output). SEEN: every other attribute
that holds an address (`<form action>`, `<area>`, `<video>`, `<audio>`, `<source>`, `<object>`, `<embed>`, svg `<use>`, `formaction`, `cite`,
`poster`, `data-*`), inline scripts, `.mjs` outputs, and this site's own host in another spelling (`https://WWW.`, `:443`, `https:/x/`)
anywhere. SHARE: an `og:` or `twitter:` address, where a `/` address is a finding at a root too, so only a carried page's counts.
PARTIAL: a path a script puts together, or writes in a form `script_paths` does not know (an `import`), is not seen."""

import posixpath
import re
from collections import namedtuple
from urllib.parse import unquote, urlsplit

from contentmodel.links import url_as_browser_reads
from sitechecks import carriedpages, refs
from sitechecks.address import OTHER, Address
from sitechecks.page import Page, parse_srcset
from sitechecks.tree import classify

RootLink = namedtuple("RootLink", "page url refused")
NoTarget = namedtuple("NoTarget", "page url")
OtherUse = namedtuple("OtherUse", "entry links page")

CHECKED, SHARE, SEEN = "checked", "share", "seen"
_SCRIPT_PATH = re.compile(r"""(?:src|href|fetch|url|location(?:\.href)?)\s*[=(:]\s*['"](/[A-Za-z0-9_.-][^'"]*)['"]""")
_ADDRESS_ATTRS = frozenset(["src", "srcset", "imagesrcset", "href", "xlink:href", "action", "formaction", "poster", "data", "cite",
                            "background"])
_READ_BY_THE_GATE = frozenset([("a", "href"), ("img", "src"), ("img", "srcset"), ("script", "src"), ("link", "href"), ("iframe", "src")])
_HTTP = re.compile(r"^(https?):([/\\]*)(.*)$", re.I | re.S)
_ONE_SLASH = re.compile(r"^https:[/\\](?![/\\])", re.I)
_PORT = {"http": "80", "https": "443"}


def script_paths(text):
    """See the module docstring."""
    return [m.group(1) for m in _SCRIPT_PATH.finditer(text)]


def names(files, rest):
    """See the module docstring."""
    target, _frag, problem = refs.resolve(files, "index.html", rest)
    if target and not problem:
        return True
    folder = posixpath.normpath(unquote(urlsplit(rest).path)).strip("/")
    return folder not in ("", ".") and any(f.startswith(folder + "/") for f in files)


class _SeenPage(Page):
    """A page as the gate reads it, and every address attribute the gate does not read."""

    def __init__(self, rel, source):
        Page.__init__(self, rel, source)
        self.seen = []

    def handle_starttag(self, tag, attrs):
        Page.handle_starttag(self, tag, attrs)
        for name, value in attrs:
            if not value or (tag, name) in _READ_BY_THE_GATE:
                continue
            if name in ("srcset", "imagesrcset"):
                self.seen.extend(u for u, _d in parse_srcset(value))
            elif name in _ADDRESS_ATTRS or (name.startswith("data-") and not re.search(r"\s", value.strip())):
                self.seen.append(value)


def _page_places(rel, text):
    page = _SeenPage(rel, text)
    try:
        page.feed(text)
        page.finish()
    except Exception:       # noqa: BLE001 -- markup the parser cannot take is the gate's own finding (`page.parse_page`)
        pass
    out = [(url, SHARE if kind == "meta" else CHECKED) for _rel, kind, url in carriedpages.page_refs(rel, page)]
    return out + [(url, SEEN) for url in page.seen + script_paths("\n".join(page.script_text))]


def _places(texts):
    """(page, url, place) of every address in `texts`, by path and then in reading order."""
    for rel in sorted(texts):
        low = rel.lower()
        if carriedpages.is_page(rel):
            found = _page_places(rel, texts[rel])
        elif low.endswith(".css"):
            found = [(url, CHECKED) for _rel, _kind, url in carriedpages.css_refs(rel, texts[rel])]
        elif low.endswith((".js", ".mjs")):
            found = [(url, SEEN if low.endswith(".mjs") else CHECKED) for url in script_paths(texts[rel])]
        else:
            continue
        for url, place in found:
            yield rel, url, place


def _respelt(address, url):
    """The path of an address on this site's own host that is not spelled as the site spells it, read as a browser reads it on an https page,
    else None. `https:/x/`, with one slash, is the path `/x/` on the page's own host."""
    m = _HTTP.match(url_as_browser_reads(url))
    if not m:
        return None
    scheme, slashes, rest = m.group(1).lower(), m.group(2), m.group(3)
    if len(slashes) < 2:
        return "/" + rest if scheme == "https" and slashes else None
    authority = re.split(r"[/\\?#]", rest, maxsplit=1)[0]
    host, _colon, port = authority.rpartition("@")[2].lower().partition(":")
    if host not in [urlsplit(o).netloc.lower() for o in address.origins] or port not in ("", _PORT[scheme]):
        return None
    tail = rest[len(authority):]
    return "/" + (tail[1:] if tail[:1] in ("/", "\\") else tail)


def _read(address, page, url):
    """(kind, rest, respelt): `Address.read`, after the site's own host in another spelling is read as that host."""
    kind, rest = address.read(page, url)
    path = _respelt(address, url) if kind == "external" else None
    if path is None:
        return kind, rest, False
    kind, rest = address.read(page, path)
    return kind, rest, True


def needs_root(texts, files, cfg):
    """See the module docstring."""
    if not cfg.served_at_root():
        return []
    address = Address(cfg)
    found = {}
    for page, url, place in _places(texts):
        carried = page in address.carried
        if place == SHARE and not carried:
            continue
        written = classify(url, None)[0]
        kind, rest, respelt = _read(address, page, url)
        slash = written == "rootabs" or bool(_ONE_SLASH.match(url_as_browser_reads(url)))
        if kind not in ("internal", OTHER) or not (slash or (kind == OTHER and written == "rel")):
            continue
        if place == SEEN or respelt:
            if kind != OTHER and not names(files, rest):
                continue
            refused = False
        else:
            refused = not (slash and carried and not page.lower().endswith(".js"))
        found[(page, url)] = found.get((page, url), False) or refused
    return [RootLink(page, url, refused) for (page, url), refused in found.items()]


def names_nothing(texts, files, cfg):
    """See the module docstring."""
    if not cfg.served_at_root():
        return []
    address = Address(cfg)
    found = {}
    for page, url, place in _places(texts):
        if classify(url, None)[0] not in ("rootabs", "external"):
            continue
        kind, rest, respelt = _read(address, page, url)
        if (place == SEEN or respelt) and kind == "internal" and not names(files, rest):
            found[NoTarget(page, url)] = True
    return list(found)


def other_links(texts, cfg):
    """See the module docstring."""
    address = Address(cfg)
    if not address.entries:
        return []
    uses = dict((e, []) for e in address.entries)
    for page, url, _place in _places(texts):
        entry = address.entry(page, url)
        if entry:
            uses[entry].append(page)
    return [OtherUse(e, len(uses[e]), uses[e][0] if uses[e] else None) for e in address.entries]
