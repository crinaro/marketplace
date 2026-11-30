"""_sizecopies.py -- the ONE rule for what a size copy is (design-site-studio-adopt-friction section 5, dev 1098).

A size copy sits beside its original in the same folder. The namings are `<stem>-<w>w<ext>` always, and, from schema 3, the
`SIZE_COPY_SHAPES` namings too (`<stem>.w<NNN><ext>`); under `sizeCopies: "any-format"` (schema 6) the extension of a
`.wNNN` copy may be any of `SIZE_COPY_EXTS` as well as the original's. The build reads these to write an image's `srcset`
(`building.markdownenv.img_tag`, `building.references.size_copies`) and the site gate's `performance` family reads them to
decide whether an image over the size budget "has no size copies" (`sitechecks.budgets`). Before this file the gate kept a
second copy of the rule that knew neither `any-format` nor the shapes the build reads, so it refused a tree the build served
with copies. Both now read this module, so a change to a naming is made once and cannot leave the check behind.

A core file: standard library only (segmentation G5), so `sitechecks` and `building` both import it and neither imports the
other. Every function takes the config and the schema the caller holds, and reads nothing from disk: `files` is whatever
set of paths the caller resolves against (the build's media map, or a built tree's file list).
"""
import posixpath
import re

SIZE_COPY_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".avif")

# The size-copy namings schema 3 reads IN ADDITION to `<stem>-<w>w.<ext>` (design-site-fidelity section 5.3, I-3):
# a copy sits beside its original and its file keeps its name and its public URL, so nothing is renamed and no
# image address changes. Each pattern takes (stem, extension); below schema 3 such a file is a plain media file.
SIZE_COPY_SHAPES = ((r"^%s\.w(\d+)%s$", ".wNNN"),)

NAMED_SCHEMA = 3        # the first schema that reads `SIZE_COPY_SHAPES`


def any_format(cfg):
    """True under `sizeCopies: "any-format"`: a size copy may carry another raster extension than its original."""
    return getattr(cfg, "sizeCopies", None) == "any-format"


def reads_named(grammar):
    """True when `grammar` (the tree's schema) reads the `SIZE_COPY_SHAPES` namings."""
    return (grammar or 0) >= NAMED_SCHEMA


def copy_shapes(stem, ext, named=True, any_format=False):
    """The size-copy namings of an image `<stem><ext>`, compiled, group 1 the width: `<stem>-NNNw<ext>` always; the
    `SIZE_COPY_SHAPES` namings too when `named` (schema 3 and above), whose extension under `any_format` (`sizeCopies:
    any-format`) may be any of `SIZE_COPY_EXTS` as well as the original's. `img_tag` and `size_copies` both read it."""
    s, e = re.escape(stem), re.escape(ext)
    shapes = [re.compile(r"^%s-(\d+)w%s$" % (s, e))]
    if named:
        if any_format:
            e = "(?:%s)" % "|".join([e] + [re.escape(x) for x in SIZE_COPY_EXTS if x != ext])
        shapes += [re.compile(pat % (s, e)) for pat, _name in SIZE_COPY_SHAPES]
    return shapes


def copies_of(path, files, cfg, grammar):
    """The paths in `files` that are size copies of the image `path`, found by `copy_shapes` under the `sizeCopies` setting of
    `cfg` and the schema `grammar`: the same folder, and a name one of the shapes matches. The set is empty for a path with no
    copy (no shape matches the original's own name, so `path` is never one of its copies)."""
    folder, base = posixpath.split(path)
    stem, ext = posixpath.splitext(base)
    shapes = copy_shapes(stem, ext, reads_named(grammar), any_format(cfg))
    lead = (folder + "/" if folder else "") + stem          # every shape begins with it: a cheap filter before the regexes
    return set(f for f in files if f.startswith(lead) and posixpath.dirname(f) == folder
               and any(r.match(posixpath.basename(f)) for r in shapes))


def originals_of(path, cfg, grammar):
    """The paths `path` could be a size copy of, by name alone: `<stem><ext>` for a `-NNNw` or `.wNNN` copy, and under
    `any-format` the `.wNNN` copy's stem with each of `SIZE_COPY_EXTS`. Whether one of them exists is `is_copy`'s question."""
    stem, ext = posixpath.splitext(path)
    out = []
    m = re.match(r"^(?P<stem>.+)-\d+w$", stem)
    if m:
        out.append(m.group("stem") + ext)
    if reads_named(grammar):
        m = re.match(r"^(?P<stem>.+)\.w\d+$", stem)
        if m:
            out.append(m.group("stem") + ext)
            if any_format(cfg):
                out += [m.group("stem") + e for e in SIZE_COPY_EXTS if e != ext]
    return out


def is_copy(path, files, cfg, grammar):
    """True when `path` is a size copy of an original that is in `files`: some `originals_of(path)` is there and
    `copies_of` finds `path` among its copies, so this and `copies_of` cannot disagree."""
    return any(o != path and o in files and path in copies_of(o, files, cfg, grammar) for o in originals_of(path, cfg, grammar))


def namings_text(ext, cfg, grammar):
    """The namings in force for an image whose extension is `ext`, for a message: `<stem>-<width>w.png, <stem>.wNNN.png`, and
    under `any-format` `<stem>.wNNN.png|.jpg|...; sizeCopies: any-format`. The same decisions as `copy_shapes`."""
    out = "<stem>-<width>w%s" % ext
    if reads_named(grammar):
        exts = ext
        if any_format(cfg):
            exts = "|".join([ext] + [x for x in SIZE_COPY_EXTS if x != ext])
        out += ", <stem>.wNNN%s" % exts
    if any_format(cfg):
        out += "; sizeCopies: any-format"
    return out
