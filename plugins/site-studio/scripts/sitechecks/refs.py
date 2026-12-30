"""refs.py -- which output files a built site references, as the site gate reads them: ONE definition of "used" that the gate's `links`
and `reachable` families and the build's media step share (design-site-studio-adopt-friction section 2.1, dev 1101).

Before this file the gate alone decided whether a published file was "referenced by any page or stylesheet", and the build published
every media file whether or not anything referenced it, so one spare photo in a `media/` folder refused every publish through
`reachable`. The build now adds every media file as it always did and then WITHHOLDS each one `referenced` does not reach
(`building/mediause.py`), through the same functions the gate calls, so the two cannot disagree.

Pure and stdlib-only: it imports nothing from `building` (segmentation G6), reads no disk, and takes the set of output paths a
reference may land on (`files`) from its caller (the built tree's file names, or the build's own output dict).

  read_ref     how one address is read: `address.Address`, the one reader; a share tag's address keeps `tree.classify`'s reading unless it is full.
  has_refresh  whether a page holds any meta refresh.
  stub_target  the address a redirect stub sends its visitor to, or None when the page is no stub (the rule from schema 13).
  resolve      the target of an address from a page (`Checker.resolve` before 0.11.0): (output path or None, fragment, problem).
  referenced   {output path} every page, stylesheet and svg of `texts` reaches. An `.svg` is read for `href`, `xlink:href` and
               `url()` and counts ONLY toward this set: a problem in one of its references is never reported, so the gate's
               `links` family sees no new finding and `reachable` can only accept more (a loosening `test_gate_only_looser` pins).
  MAYBE USED (the final review of 0.11.0, finding 1): withholding is the dangerous direction, so `referenced` also counts, toward this set
               only, every `src`, `srcset`, `poster`, `data`, `data-*` (a lazy loader's `data-src`) and `href` attribute of ANY element of a page (`<video>`, `<source>` in a
               `<picture>`, `<audio>`, `<track>`, `<object>`, `<embed>`, which the gate's `links` family does not read), and, since 0.12.0 (dev 1109), six forms more
               that a browser or a visitor follows: a form's `action`, a button's `formaction`, a `<blockquote>` or `<q>` `cite`, the obsolete `background` of `<body>` and `<table>`, a
               `<link>`'s `imagesrcset` and the `xlink:href` of an inline `<svg>` (0.11.0 withheld a file a page named only through one of them), and every output
               file whose name a script, JSON, XML or web manifest output (or a page's inline `<script>`) writes. Like an svg's references,
               these only ever ADD to `referenced`: no finding comes from them, so the gate can only accept more.
               A `/` ADDRESS AT A ROOT (0.19.0, dev 1274; design-site-studio-handmade-sites section 5, R10): in a place the gate checks it counts like
               any other address; in a MAYBE USED place it counts from schema 13 only, because 0.18.0 did not count it and an unchanged site
               keeps its bytes. On a carried file it counted before and still does.
  exempt       the `reachable` exemptions that do not depend on a reference: a page, a root file the site is served with, and a
               font licence in a folder that holds a font.
  kept_copy    a size copy of a referenced original, kept under `site.json` `images.sizes` (schema 10; design-publish-preflight 3.4).
"""

import posixpath
import re
import unicodedata
from urllib.parse import quote, unquote, urljoin, urlsplit
import _mediaplace
import _sizecopies
from contentmodel.links import url_as_browser_reads
from html.parser import HTMLParser
from sitechecks import carriedpages
from sitechecks.address import Address
from sitechecks.kinds import FONT_EXTS, ROOT_EXEMPT, is_font_licence
from sitechecks.page import parse_page, parse_srcset
from sitechecks.tree import classify

SCHEMA_STRICT = 13       # the schema a rule that is stricter than 0.18.0's starts at (design-site-studio-handmade-sites section 3)

_SVG_HREF = re.compile(r"""(?:xlink:)?href\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
_ANY_ATTR = re.compile(r"""\s(src|srcset|imagesrcset|poster|data|href|xlink:href|action|formaction|cite|background|data-[\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>"']+))""", re.I)
_INLINE_SCRIPT = re.compile(r"<script\b[^>]*>(.*?)</script\s*>", re.I | re.S)
NAMED_EXTS = (".js", ".mjs", ".json", ".xml", ".webmanifest")     # outputs whose text is read for file names (MAYBE USED)


def at_strict_schema(cfg):
    """True when the site is held to the rules that start at schema 13 (`SCHEMA_STRICT`)."""
    return (getattr(cfg, "schema", None) or 0) >= SCHEMA_STRICT


def read_ref(address, rel, kind, url):
    """(kind, rest) of the address `url` that `carriedpages.page_refs` or `css_refs` read as a `kind` on the file `rel`: `address.read`'s reading
    (`address` is an `address.Address`). A share tag (`meta`: og:url, og:image, twitter:image) of a page that is not carried needs a FULL
    address, so one with no scheme keeps `tree.classify`'s reading: at a root a `/` one is still `rootabs`, `basepath`'s finding."""
    if kind == "meta" and rel not in address.carried:
        k, rest = classify(url, address.base)
        if k in ("rootabs", "rel", "protorel"):
            return k, rest
    return address.read(rel, url)


def resolve(files, from_rel, url):
    """(target_rel or None, fragment, problem). `url` is relative or site-internal; `files` holds the output paths it may land on.
    The gate's own resolution (`Checker.resolve` called this body before 0.11.0): exact case, because Pages is case-sensitive."""
    sp = urlsplit(url)
    path = unquote(sp.path)
    frag = unquote(sp.fragment)
    if path == "":
        return (from_rel, frag, None)
    if url.startswith("/"):
        # only ever a site-internal absolute URL whose origin and base path were already removed
        joined = path.lstrip("/")
        cand = posixpath.normpath(joined) if joined else "."
        trailing = path.endswith("/") or joined == ""
    else:
        cand = posixpath.normpath(posixpath.join(posixpath.dirname(from_rel), path))
        trailing = path.endswith("/")
    if cand.startswith(".."):
        return (None, frag, "the link climbs out of the site root")
    if cand == ".":
        cand = ""
    if trailing or cand == "":
        idx = (cand + "/index.html").lstrip("/")
        if idx in files:
            return (idx, frag, None)
        miss = "no such page"
    else:
        if cand in files:
            return (cand, frag, None)
        if (cand + "/index.html") in files:
            return (cand + "/index.html", frag, None)
        idx = cand
        miss = "no such file"
    lower = dict((k.lower(), k) for k in files)
    if idx.lower() in lower:
        return (None, frag, "case differs from the file (%s); Pages is case-sensitive" % lower[idx.lower()])
    return (None, frag, miss)


def svg_refs(rel, text):
    """Every address the svg text `text` writes, as (rel, kind, url): `href` and `xlink:href` attributes, then the `url()`s and
    `@import`s of any style it carries. Read ONLY toward `referenced` (the module docstring)."""
    refs = []
    for m in _SVG_HREF.finditer(text):
        url = m.group(1) if m.group(1) is not None else m.group(2)
        if url:
            refs.append((rel, "svg", url))
    return refs + carriedpages.css_refs(rel, text)


def attr_refs(rel, text):
    """Every `src`, `srcset`, `imagesrcset`, `poster`, `data`, `href`, `xlink:href`, `action`, `formaction`, `cite`, `background` and `data-*` attribute of any element
    of the page text `text`, as (rel, "attr", url): read ONLY toward `referenced` (MAYBE USED in the module docstring)."""
    refs = []
    for m in _ANY_ATTR.finditer(text):
        value = next(g for g in m.groups()[1:] if g is not None)
        if m.group(1).lower().endswith("srcset"):
            refs.extend((rel, "attr", u) for u, _d in parse_srcset(value))
        elif value:
            refs.append((rel, "attr", value))
    return refs


def named_text(rel, text):
    """The text of `rel` a file name is looked for in: a script, JSON, XML or web manifest output whole, and a page's inline scripts."""
    low = rel.lower()
    if low.endswith(NAMED_EXTS):
        return text
    if low.endswith((".html", ".htm")):
        return "\n".join(_INLINE_SCRIPT.findall(text))
    return ""


def named(texts, files):
    """{output path} of `files` whose file name (as written, or percent-encoded) one of `texts` writes in `named_text` (MAYBE USED)."""
    blob = "\n".join(t for t in (named_text(r, x) for r, x in sorted(texts.items())) if t)
    if not blob:
        return set()
    out = set()
    for f in files:
        name = posixpath.basename(f)
        if name and (name in blob or unquote(name) in blob or name.replace(" ", "%20") in blob):
            out.add(f)
    return out


def _refs_of(rel, text):
    low = rel.lower()
    if low.endswith((".html", ".htm")):
        return carriedpages.page_refs(rel, parse_page(rel, text)) + attr_refs(rel, text)
    if low.endswith(".css"):
        return carriedpages.css_refs(rel, text)
    if low.endswith(".svg"):
        return svg_refs(rel, text)
    return []


_HEAD_TAGS = frozenset(["html", "head", "title", "base", "link", "meta", "style", "script", "noscript", "template"])
_STUB = re.compile(r"^\s*0\s*;\s*url\s*=\s*(.*)$", re.I | re.S)


class _FirstRefresh(HTMLParser):
    """The `content` of a page's first meta refresh, and whether a browser obeys it from the page's `<head>`."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.content = None
        self.in_head = False
        self._head = True           # no body content yet: a browser puts a leading <meta> in the head with or without the tag
        self._inert = []            # open <noscript>, <template> and <title>: what stands in one is not obeyed

    def handle_starttag(self, tag, attrs):
        if tag not in _HEAD_TAGS:
            self._head = False
        if tag in ("noscript", "template", "title"):
            self._inert.append(tag)
        a = dict((k, v or "") for k, v in reversed(attrs))          # a browser keeps the first of a repeated attribute
        if tag == "meta" and self.content is None and a.get("http-equiv", "").strip().lower() == "refresh":
            self.content = a.get("content", "")
            self.in_head = self._head and not self._inert

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)        # `<noscript/>` opens one: HTML has no self-closing form of it

    def handle_endtag(self, tag):
        if tag in self._inert:
            del self._inert[len(self._inert) - 1 - self._inert[::-1].index(tag):]
        elif tag in ("head", "body", "html"):
            self._head = False

    def handle_data(self, data):
        if data.strip() and not self._inert and self.cdata_elem is None:
            self._head = False


def _same_page(rel, url, files, address):
    """True when `url`, written on the page `rel`, brings a browser back to `rel`: any spelling of the site's own host included."""
    home = (address.base or "https://site.invalid") + "/"
    page = urljoin(home, quote(rel))
    try:
        to = urlsplit(urljoin(page, url_as_browser_reads(url).replace("\\", "/")))
        hosts = set(urlsplit(o).hostname for o in address.origins + (home,))
        if to.scheme not in ("http", "https") or to.hostname not in hosts:
            return False
    except ValueError:              # an address no browser can follow
        return True
    path, own = to.path or "/", urlsplit(home).path.rstrip("/")
    if own:
        if path != own and not path.startswith(own + "/"):
            return False            # the same host, outside this site
        path = path[len(own):] or "/"
    if rel.lower().endswith((".html", ".htm")) and unquote(path).lstrip("/") == rel.rpartition(".")[0]:
        return True                 # GitHub Pages opens `about.html` at `/about` too
    return resolve(files, "index.html", path)[0] == rel


def _first_refresh(text):
    """The `_FirstRefresh` of a page's source."""
    p = _FirstRefresh()
    try:
        p.feed(text)
        p.close()
    except Exception:       # noqa: BLE001 -- markup the parser cannot take is the page's own finding (`page.parse_page`)
        pass
    return p


def has_refresh(text):
    """True when the page holds any meta refresh: what excuses it below schema 13 (`checker._is_redirect`)."""
    return _first_refresh(text).content is not None


def stub_target(rel, text, files, address):
    """The address the page `rel` (source `text`) sends its visitor to, or None when it is no redirect stub, by the rule that holds from schema 13
    (design-site-studio-handmade-sites section 3, F2 and X4; dev 1274): its FIRST meta refresh stands in `<head>`, outside `<noscript>`,
    and reads `0; url=` with an address that is not the page itself. A delay, or no address, reloads the page in front of the visitor, so
    such a page is a page and is held to every page rule. `files` is the set of output paths, `address` an `address.Address`. ONE function:
    the gate (`checker`) asks it from schema 13; below it the build prints each page this would no longer excuse."""
    p = _first_refresh(text)
    m = _STUB.match(p.content or "")
    if not m or not p.in_head:
        return None
    url = m.group(1).strip().strip("'\"").strip()
    kind = classify(url, address.base)[0]
    if kind in ("empty", "fragment", "mail", "tel", "special") or _same_page(rel, url, files, address):
        return None
    return url


def referenced(texts, files, cfg, base=None):
    """The set of output paths the files of `texts` reference: `texts` is {output path: str} of every `.html`, `.htm`, `.css` and `.svg`
    output; `files` is the set of output paths a reference may land on. Each address is read as `Checker.links` reads it
    (`read_ref`, then `resolve`); only an internal or relative address that resolves with no problem names a file. Below schema 13 a `/`
    address in a MAYBE USED place of a file that is not carried is not counted (the module docstring). `base` is the
    site's address the references are read against: `tree.site_base(cfg)` unless the caller holds a better one (the build reads its
    OWN `site_url`, which stands in where `site.json` names none)."""
    address = Address(cfg, base)
    as_0180 = address.root and not at_strict_schema(cfg)
    found = set()
    for rel, text in texts.items():
        maybe = as_0180 and rel not in address.carried
        for from_rel, kind, url in _refs_of(rel, text):
            if maybe and (kind == "attr" or rel.lower().endswith(".svg")) and classify(url, None)[0] == "rootabs":
                continue
            k, rest = read_ref(address, from_rel, kind, url)
            if k not in ("rel", "internal"):
                continue
            target, _frag, problem = resolve(files, from_rel, rest if k == "internal" else url)
            if target and not problem:
                found.add(target)
    return found | named(texts, files)


def font_dirs(files):
    """The folders of `files` that hold a font file: a licence beside one travels with it."""
    return set(posixpath.dirname(r) for r in files if r.lower().endswith(FONT_EXTS))


def exempt(rel, files, cfg, fonts=None):
    """True when `rel` is held by `reachable` to no reference (the exemptions that do not depend on one; moved unedited out of
    `linking.reachable`): a page; a root file the site is served with (`kinds.ROOT_EXEMPT`, a root `favicon*` or `apple-touch-icon*`);
    and a font licence (`kinds.is_font_licence`) in a folder that holds a font (dated note 2026-11-16, dev #891). `fonts` is
    `font_dirs(files)` when the caller holds it already."""
    name = posixpath.basename(rel)
    if rel.lower().endswith((".html", ".htm")) or ("/" not in rel and name in ROOT_EXEMPT):
        return True
    if "/" not in rel and name.lower().startswith(("favicon", "apple-touch-icon")):
        return True
    if is_font_licence(name):
        return posixpath.dirname(rel) in (font_dirs(files) if fonts is None else fonts)
    return False


def listed_outputs(cfg, files):
    """The output paths `site.json` `publishMedia` (schema 11) publishes on purpose, among `files`: each listed repo path at its address
    (`_mediaplace.address`: `content/` removed, a home or about file placed by `mediaPaths`) and the size copies of each, found by the
    build's own finder (`_sizecopies.copies_of`, the namings in force). Empty without the key, so a tree 0.10.0 builds is judged as before."""
    listed = set(_mediaplace.address(unicodedata.normalize("NFC", p), cfg) for p in getattr(cfg, "publishMedia", None) or ())   # output keys are NFC
    kept = set(p for p in listed if p in files)
    for p in sorted(kept):
        kept |= _sizecopies.copies_of(p, files, cfg, getattr(cfg, "schema", None))
    return kept


def keeps_copies(cfg):
    """True under `site.json` `images.sizes` `as-written` or `held` (schema 10), the only setting `kept_copy` acts under."""
    return (getattr(cfg, "images", None) or {}).get("sizes") in ("as-written", "held")


def kept_copy(rel, referenced_set, cfg):
    """True when `rel` is a size copy of an original that a page or stylesheet references, under `images.sizes` (either value): the copy
    is kept as that picture's own, because the old site served its address and the address guard keeps it (design-publish-preflight
    section 3.4). Never true without that key. The copy is found by the build's ONE finder (`_sizecopies.is_copy`, the `sizeCopies`
    setting in force), not a naming of its own (the final review of 0.11.0, finding 3: `_COPY_NAMES` read `x.w480.jpg` as a copy of
    `x.jpg` under `any-format`). `images.sizes` is a schema-10 key, so the namings of schema 10 at least are read."""
    if not keeps_copies(cfg):
        return False
    grammar = max(getattr(cfg, "schema", None) or 0, 10)
    return _sizecopies.is_copy(rel, set(referenced_set) | {rel}, cfg, grammar)
