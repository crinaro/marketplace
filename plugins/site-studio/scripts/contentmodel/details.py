"""details: detail pages (D1) and the resume's entry ids (R1), both schema 12 (design-site-studio-details-import-windows sections 3.1 and 3.4;
dev 886, dev 878, dev 874). Pure: it reads no file and runs no command.

A DETAIL PAGE is a sub-folder of a piece that holds an `index.md`: `content/<portfolio>/<piece>/<detail>/index.md` builds
`<portfolio>/<piece>/<detail>/`. It is recognised only at schema 12, and only when the person named it: the piece's `details:` lists the folder, or (a
piece with no `details:`) the detail's own front matter has an `order:`. Any other sub-folder stays the stray it is at every schema, warned on every build
(`strays.stray_warnings`), so raising the schema for another feature never publishes a folder nobody named.

    recognised(piece, files, schema)   the names of the sub-folders that are detail pages, drafts included (the stray check asks this)
    load(piece, files, drafts)         the `Detail` objects the build prints, ordered; a draft one only under `drafts`
    Detail                             one detail page: source, folder, slug, meta, body, first_line, title, order, layout, summary

A RESUME ENTRY is a heading of the resume Markdown. Its id is the heading's trailing `{#id}` (Pandoc's grammar; stripped from the text), else the slug
Pandoc derives from the heading's text. A piece's `resume: <id>` names one entry, an explicit id first, then a derived slug:

    split_id(text)        (text without a trailing {#id}, the id or None)
    derive_id(text)       Pandoc's identifier for a heading's text
    resolve(entries, key) the entry a `resume:` value names, or a ContentError that lists the resume's entries

`entries` come from `content.resume_entries`, which finds the headings the way the renderer does. A duplicate id is refused where it matters (two
explicit ids alike, or a derived slug that names two entries), never numbered, since a later edit would move the numbers."""

import posixpath
import re
from collections import namedtuple

from configschema.configkeys import DETAIL_KEYS, DETAIL_LAYOUTS
from contentmodel.errors import ContentError
from contentmodel.frontmatter import _check_keys, _need_str, decode_text, parse_front_matter
from contentmodel.grammar import _OPEN, body_start_line
from contentmodel.keytables import SLUG_RE

DETAIL_RESERVED = ("media",)        # a piece's own media folder is never a detail


class Detail(object):
    """One detail page of a piece: `<piece folder>/<slug>/index.md`."""

    def __init__(self, piece, slug, source, meta, body, first_line=1):
        self.piece = piece              # the Piece it belongs to
        self.slug = slug
        self.source = source
        self.folder = posixpath.dirname(source)
        self.meta = meta
        self.body = body
        self.first_line = first_line
        self.title = meta["title"]
        self.draft = meta.get("draft", False)
        self.order = meta.get("order")
        self.layout = meta.get("layout")
        self.summary = meta.get("summary", "")

    @property
    def key(self):
        return "%s/%s/%s" % (self.piece.portfolio, self.piece.slug, self.slug)

    @property
    def out(self):
        """The page's output path."""
        return "%s/%s/%s/index.html" % (self.piece.portfolio, self.piece.slug, self.slug)


# ---------------------------------------------------------------- recognition (D1)

def _candidates(piece, files):
    """The sub-folder names of the piece folder that hold an `index.md`, sorted: a folder starting `_` is source material, and `media` is the piece's own."""
    prefix = piece.folder + "/"
    names = set()
    for path in files:
        if path.startswith(prefix):
            parts = path[len(prefix):].split("/")
            if len(parts) == 2 and parts[1] == "index.md" and not parts[0].startswith("_") and parts[0] not in DETAIL_RESERVED:
                names.add(parts[0])
    return sorted(names)


def listed(piece):
    """The piece's `details:` as a list of names, or None when it has none. A value that is not a list of text is refused naming the piece."""
    if "details" not in piece.meta:
        return None
    value = piece.meta["details"]
    if not isinstance(value, list) or not value or not all(isinstance(v, str) and v.strip() for v in value):
        raise ContentError("%s: front matter 'details' must be a list of detail folder names" % piece.source, path=piece.source,
                           fix="write details as a list of the piece's sub-folder names, one each, such as - t-plans")
    names = [v.strip() for v in value]
    for name in names:
        if names.count(name) > 1:
            raise ContentError("%s: front matter 'details' lists %s twice" % (piece.source, name), path=piece.source,
                               fix="list each detail folder once")
    return names


def _front_has_order(path, files):
    """True when the detail's own front matter holds `order`; False for any front matter that cannot be read (the loader never reads an unnamed folder)."""
    try:
        meta, _body = parse_front_matter(decode_text(files[path], path), path)
    except ContentError:
        return False
    return "order" in meta


def recognised(piece, files, schema):
    """The names of the sub-folders of `piece` that are detail pages at `schema`, drafts included, sorted: none below schema 12. With a `details:` list,
    the folders it names that exist (a name with no folder is the loader's refusal); without one, every folder whose own front matter has `order:`."""
    if schema < 12:
        return []
    try:
        named = listed(piece)
    except ContentError:
        return []                       # the loader refuses it, naming the piece
    have = _candidates(piece, files)
    if named is not None:
        return sorted(n for n in named if n in have)
    return [n for n in have if _front_has_order("%s/%s/index.md" % (piece.folder, n), files)]


# ---------------------------------------------------------------- loading (D1)

def _one_line(meta, key, path):
    value = _need_str(meta, key, path)
    if "\n" in value:
        raise ContentError("%s: front matter '%s' must be one line of text" % (path, key), path=path,
                           fix="write %s as one line" % key)
    return value


def _validate(piece, slug, path, files, ordered_by_piece):
    text = decode_text(files[path], path)
    meta, body = parse_front_matter(text, path)
    _check_keys(meta, DETAIL_KEYS, path)
    _need_str(meta, "title", path, required=True)
    if "draft" in meta and not isinstance(meta["draft"], bool):
        raise ContentError("%s: front matter 'draft' must be true or false" % path, path=path, fix="write draft: true or draft: false")
    if "order" in meta:
        if isinstance(meta["order"], bool) or not isinstance(meta["order"], int):
            raise ContentError("%s: front matter 'order' must be a whole number" % path, path=path,
                               fix="write order as a whole number, such as order: 2, or remove it")
        if ordered_by_piece:
            raise ContentError("%s: front matter 'order' is not used here: use one ordering, the piece's `details:` already orders %s"
                               % (path, slug), path=path, fix="remove order from this detail, or remove details from the piece")
    if "layout" in meta and meta["layout"] not in DETAIL_LAYOUTS:
        raise ContentError("%s: front matter 'layout' must be %s" % (path, " or ".join('"%s"' % x for x in DETAIL_LAYOUTS)), path=path,
                           fix="write layout: timeline, or remove layout")
    if "summary" in meta:
        _one_line(meta, "summary", path)
    if meta.get("layout") == "timeline" and not any((_OPEN.match(line.rstrip()) or [None, ""])[1] == "gallery" for line in body.split("\n")):
        raise ContentError("%s: layout: timeline needs a :::gallery of the steps" % path, path=path,
                           fix="add a :::gallery block whose rows are the steps (an image and its caption each), or remove layout")
    return Detail(piece, slug, path, meta, body, body_start_line(text))


def load(piece, files, drafts=False):
    """The detail pages of `piece` the build prints, in order: the `details:` order when the piece has one, else `order` ascending with ties by folder name.
    A draft detail is left out unless `drafts`. Every refusal names the file: a `details:` entry with no such folder, a name that is no slug, a detail
    that cannot be read, an `order:` on a detail the piece's `details:` lists. Call it at schema 12 only (`recognised` is [] below)."""
    named = listed(piece)
    have = _candidates(piece, files)
    if named is not None:
        for name in named:
            if name not in have:
                raise ContentError("%s: front matter 'details' names %s, and %s/%s/index.md is not there" % (piece.source, name, piece.folder, name),
                                   path=piece.source, fix="add the detail's index.md, or remove %s from details" % name)
        chosen = named
    else:
        chosen = [n for n in have if _front_has_order("%s/%s/index.md" % (piece.folder, n), files)]
    out = []
    for name in chosen:
        if not SLUG_RE.match(name):
            raise ContentError("%s/%s: a detail folder name must be lower-case letters, digits and hyphens" % (piece.folder, name),
                               path="%s/%s/" % (piece.folder, name), fix="rename the folder to lower-case letters, digits and hyphens")
        out.append(_validate(piece, name, "%s/%s/index.md" % (piece.folder, name), files, named is not None))
    if named is None:
        out.sort(key=lambda d: (d.order, d.slug))
    return [d for d in out if drafts or not d.draft]


# ---------------------------------------------------------------- the resume's entry ids (R1)

Entry = namedtuple("Entry", "level text explicit derived line")     # one heading: its level, text (id stripped), `{#id}` or None, derived slug, file line

_TRAILING_ID = re.compile(r"\s*\{#([A-Za-z][A-Za-z0-9_.:-]*)\}\s*$")
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_EMPHASIS = re.compile(r"[*`\\]+")


def split_id(text):
    """(text without a trailing `{#id}`, the id), or (text, None) when it has none. The id is Pandoc's grammar: it starts with a letter and holds
    letters, digits and `_ . : -`."""
    m = _TRAILING_ID.search(text)
    if not m:
        return text, None
    return text[:m.start()].rstrip(), m.group(1)


def plain_text(text):
    """A heading's text with its Markdown formatting taken off (a link keeps its words, emphasis and code marks go): what a link TO the entry says."""
    return _EMPHASIS.sub("", _LINK.sub(lambda m: m.group(1), text)).strip()


def derive_id(text):
    """Pandoc's identifier for a heading's text: formatting removed, only alphanumerics and `_ - .` kept, spaces turned into hyphens, lowercased,
    everything before the first letter dropped, and `section` when nothing is left. (A duplicate is the caller's: this module refuses it, never numbers it.)"""
    plain = plain_text(text)
    out, pending = [], False
    for ch in plain.strip().lower():
        if ch.isspace():
            pending = bool(out)
        elif ch.isalnum() or ch in "-._":
            if pending:
                out.append("-")
            pending = False
            out.append(ch)
    word = "".join(out)
    first = next((i for i, ch in enumerate(word) if ch.isalpha()), None)
    return word[first:] if first is not None else "section"


def entry_ids(entries):
    """The ids the resume's entries answer to, sorted and unique: each entry's explicit id, else its derived slug."""
    return sorted(set(e.explicit or e.derived for e in entries))


def check_unique(entries, where):
    """Refuse two entries whose explicit `{#id}` is the same (two elements would share one `id`)."""
    seen = {}
    for e in entries:
        if e.explicit is None:
            continue
        if e.explicit in seen:
            raise ContentError("%s:%d: the heading id {#%s} is already used by the heading at line %d" % (where, e.line, e.explicit, seen[e.explicit]),
                               path=where, lineno=e.line, fix="give each resume heading its own {#id}")
        seen[e.explicit] = e.line


def resolve(entries, key, where, source):
    """The entry a piece's `resume: <key>` names: the entry whose explicit `{#id}` is `key`, else the one entry whose derived slug is `key`. `where`
    names the resume file, `source` the piece. A key naming no entry, or a derived slug that names several, is a ContentError that lists the entries."""
    for e in entries:
        if e.explicit == key:
            return e
    hits = [e for e in entries if e.explicit is None and e.derived == key]
    if len(hits) == 1:
        return hits[0]
    ids = ", ".join(entry_ids(entries)) or "none"
    if hits:
        raise ContentError("%s: resume: %s names several resume entries (lines %s); give the one you mean its own {#id}"
                           % (source, key, ", ".join(str(h.line) for h in hits)), path=source,
                           fix="write {#%s} after the heading you mean in %s" % (key, where))
    raise ContentError("%s: resume: %s names no resume entry; the resume's entries are: %s" % (source, key, ids), path=source,
                       fix="use one of those ids, or add {#%s} after the heading in %s" % (key, where))
