"""The token table and the text helpers a page is expanded with: which tokens exist and where, comment
stripping, NFC, relative links between output pages, and the title and description a hand-made page gives itself."""

import hashlib
import html
import posixpath
import re
import unicodedata

from contentmodel.links import esc
from pageparts.places import decode_refs


# ---------------------------------------------------------------- text helpers

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)

_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)

_STYLE_BLOCK = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.S | re.I)

_TOKEN = re.compile(r"\{\{\s*([A-Za-z]+)(?::([^{}\s]+))?\s*\}\}")

TOKEN_RE = _TOKEN       # the one token syntax: adopt reads it from here, so it cannot disagree with the build

# Every token the build expands, and where it is allowed (design-site-fidelity section 4.2). `_Builder.expand`
# reads this table to decide what a token is, and `adopt.py` reads it (through `token_known`) to decide what
# the build would refuse, so there is ONE rule and nothing for adopt to copy:
#   value    a text value, in every file that is token-expanded
#   nav      the site nav, in every file that is token-expanded
#   link     `{{link:<page>}}`, in every file that is token-expanded
#   featured the featured cards, in site/src pages and the layout (never a Markdown body)
#   home     `{{home:<part>}}`, a part of content/home.md, in site/src pages only (schema 3, design-site-fidelity
#            section 6.1); the argument names the part, and a part the page does not have is refused
#   layout   a value the layout alone receives
TOKEN_SCOPES = {
    "siteUrl": "value", "siteTitle": "value", "name": "value", "year": "value", "root": "value", "assetVersion": "value",
    "nav": "nav", "navLinks": "nav", "link": "link", "featured": "featured", "home": "home",
    "title": "layout", "pageTitle": "layout", "description": "layout", "content": "layout",
}

# The schema a token is first read at (template-fidelity 1.4, design section 3.2): below it the token is
# unknown, as it was in 0.3.x. A token not named here is read at every schema. `assetVersion` is schema 6's
# (design-adopt-parity-2 section 3.2): ten hex digits that change when a `site/src` stylesheet or script does
# (`asset_version`), for a layout that writes `site.css?v={{assetVersion}}`.
TOKEN_SINCE = {"navLinks": 4, "assetVersion": 6}

ASSET_EXTS = (".css", ".js", ".mjs")
ASSET_VERSION_DIGITS = 10


def asset_version(served):
    """`{{assetVersion}}` (schema 6): the first ten hex digits of the sha256 of the bytes the build serves for every
    `site/src` stylesheet and script (`.css`, `.js`, `.mjs`), in path order. `served` is {source path: the bytes the build
    publishes for it}; any other path in it (a page, a piece, `site.json`) is not read, so the value changes when one
    byte of a stylesheet or script does, and only then. Path order, not the order of `served`, so the same files give the
    same value whatever order the disk lists them in."""
    h = hashlib.sha256()
    for path in sorted(p for p in served if p.startswith("site/src/") and p.lower().endswith(ASSET_EXTS)):
        h.update(served[path])
    return h.hexdigest()[:ASSET_VERSION_DIGITS]

# The size-copy namings schema 3 reads IN ADDITION to `<stem>-<w>w.<ext>` (design-site-fidelity section 5.3, I-3) live in
# `_sizecopies` since 0.11.0 (dev 1098), where the build and the site gate both read them; re-bound here so importers are unchanged.
from _sizecopies import SIZE_COPY_SHAPES  # noqa: E402,F401


def token_known(name, layout=False, schema=None):
    """True when the build expands `{{name...}}` in a page, or in the layout when `layout` is true, at
    `schema` (None: the newest the build reads, which is what every caller without a tree schema asked
    before 0.4.0). A true answer is not "it will build": `{{link}}` with no page is still refused, by the
    build, with its fix. A token a later schema added (`TOKEN_SINCE`) is unknown below it (design
    template-fidelity section 3.2, named change R4 row 8): adopt passes the converted tree's schema."""
    scope = TOKEN_SCOPES.get(name)
    if schema is not None and TOKEN_SINCE.get(name, 0) > schema:
        return False
    if scope == "home":
        return not layout        # a site/src page only: the layout refuses it (section 6.1)
    return scope is not None and (scope != "layout" or bool(layout))


_SECTION = re.compile(r"\{\{\s*#page:([^{}\s]+)\s*\}\}|\{\{\s*/page\s*\}\}")


def strip_html_comments(text):
    """HTML comments out, and CSS comments out of inline <style> blocks."""
    text = _HTML_COMMENT.sub("", text)
    return _STYLE_BLOCK.sub(lambda m: m.group(1) + _CSS_COMMENT.sub("", m.group(2)) + m.group(3), text)


def strip_css_comments(text):
    return _CSS_COMMENT.sub("", text)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def _page_dir(out_path):
    """The linkable key of an output page: its directory for .../index.html, else the file."""
    if out_path == "index.html":
        return ""
    if out_path.endswith("/index.html"):
        return out_path[:-len("/index.html")]
    return out_path


def _line_of(origin, token_text, nth):
    """The 1-based line of the `nth` (from 0) occurrence of `token_text` in `origin`, the file as the person
    wrote it, or None. The page is expanded after its comments are stripped, so the position in the expanded
    text is not a line of the file; counting the identical tokens before this one finds the right one."""
    at = -1
    for _ in range(nth + 1):
        at = origin.find(token_text, at + 1)
        if at < 0:
            return None
    return origin.count("\n", 0, at) + 1


def rel_link(from_out, to_out):
    """A relative link from one output file to another page or file. Directory pages link
    to `dir/`; a file links to itself."""
    from_dir = posixpath.dirname(from_out) or "."
    target = _page_dir(to_out) or "."
    is_dir = to_out == "index.html" or to_out.endswith("/index.html")
    r = posixpath.relpath(target, from_dir)
    if r == ".":
        return "./"
    return r + "/" if is_dir else r


# ---------------------------------------------------------------- a hand-made page's own title and description

_MARK = re.compile(r"<!--|<(/?)([A-Za-z][^\s/>]*)")
_ATTR = re.compile(r"[\s/]*([^\s/>][^\s/>=]*)(?:\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]*))?")
_TAG_END = re.compile(r"[\s/]*>")
_TEXT_ONLY = ("script", "style", "title", "textarea", "xmp", "iframe", "noembed", "noframes")      # no tag is read inside one
_OTHER_TREES = ("svg", "math", "template")                      # a <title> in one is not the page's
_CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _own_words(text):
    """(title, description) of the page `text` as written in it, character references and all: its first `title` element, and the `content` of
    its first `meta` named description; None for one it does not have. Tags and quoted values are read as a browser reads them, so neither is
    taken from a script, a drawing or a comment, and a value ends at its own quote (design-site-studio-handmade-sites section 3, F1)."""
    title = description = None
    pos, inside = 0, 0
    while title is None or description is None:
        m = _MARK.search(text, pos)
        if not m or m.group(0) == "<!--":           # the build has taken out every comment that ends
            break
        closing, tag, pos, attrs = m.group(1), m.group(2).lower(), m.end(), {}
        while not _TAG_END.match(text, pos):
            a = _ATTR.match(text, pos)
            if not a:
                return title, description
            raw = a.group(2) or ""
            attrs.setdefault(a.group(1).lower(), raw[1:-1] if raw[:1] in ("\"", "'") and raw[-1:] == raw[:1] and len(raw) > 1 else raw)
            pos = a.end()
        end = _TAG_END.match(text, pos)
        pos = end.end()
        if tag in _OTHER_TREES:
            inside = max(0, inside - 1) if closing else inside + (0 if "/" in end.group(0) else 1)
        elif closing:
            continue
        elif tag in _TEXT_ONLY:
            close = re.compile("</%s(?=[\\s/>])" % tag, re.I).search(text, pos)
            if not close:
                break
            if tag == "title" and title is None and not inside:
                title = text[pos:close.start()]
            pos = close.start()
        elif tag == "meta" and description is None and not inside and attrs.get("name", "").strip().lower() == "description":
            description = attrs.get("content", "")
    return title, description


def _read_refs(raw, read):
    """`raw` with its character references read by `read`; one that writes a control character leaves a space."""
    plain = read(raw)
    return plain if plain == raw else _CONTROL.sub(" ", plain)


def _meta_title(text):
    """The page's title as a browser shows it, plain; None when it has none."""
    raw = _own_words(text)[0]
    if raw is None:
        return None
    plain = _read_refs(re.sub(r"\s+", " ", raw).strip(), html.unescape)
    return re.sub(r"[ \t\n\f\r]+", " ", plain).strip(" ")


def _meta_description(text):
    """The page's own description, plain; None when it has none."""
    raw = _own_words(text)[1]
    return None if raw is None else _read_refs(raw.strip(), decode_refs)


def share_text(plain, page):
    """`plain`, a title or a description read from the page `page`, as an attribute's text: escaped once. Two braces the page wrote as
    character references are written as references again, so no token appears in a published page."""
    text = esc(plain)
    return text if "{{" in page else text.replace("{{", "&#123;&#123;")
