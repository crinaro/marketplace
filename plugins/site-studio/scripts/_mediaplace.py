"""_mediaplace.py -- the ONE rule for where a media file is published (design-site-studio-adopt-friction section 3, dev 1101).

A media file of a piece, the home page, the about page or `content/media/` is published at the path it has under `content/` (`work/<piece>/
media/a.jpg` for `content/work/<piece>/media/a.jpg`), except that under `site.json` `mediaPaths` (schema 6, design-adopt-parity-2 section 4.6) a
home or about file is placed by its folder's pattern. The build asks this for every media file it adds (`building.mediapaths`), and the site
gate asks it where a file `publishMedia` lists is published (`sitechecks.refs`), so a listed repo path and the address the gate exempts cannot
disagree. A core file: standard library only (segmentation G5), so `building` and `sitechecks` both import it and neither imports the other.
"""
import posixpath

FOLDER_MEDIA = (("home", "content/home/media/"), ("about", "content/about/media/"))

CARD_EXTS = (".jpg", ".jpeg", ".png", ".webp")       # the kinds of picture a reference's card may be (`contentmodel.keytables.CARD_EXTS` is this tuple), in either case


def patterns(cfg):
    """`site.json` `mediaPaths` ({folder: pattern}); {} for a tree without it, or no config at all."""
    return getattr(cfg, "mediaPaths", None) or {}


def place(pattern, file, name=None):
    """The output path `pattern` gives `file` (a path under the folder's `media/`), with `{name}` read as `name`. A pattern (checked by
    `configschema.sectioncheck._media_pattern`) is two to four `/`-separated segments, each a slug or `{name}`, the last `{file}`."""
    segs = pattern.split("/")
    return "/".join([file if s == "{file}" else name if s == "{name}" else s for s in segs])


def address(repo_path, cfg):
    """The output path of the media file `repo_path`: its path with `content/` removed, a home or about file placed by `mediaPaths`."""
    pats = patterns(cfg)
    for folder, prefix in FOLDER_MEDIA:
        if folder in pats and repo_path.startswith(prefix):
            return place(pats[folder], repo_path[len(prefix):])
    parts = repo_path.split("/")
    if "references" in pats and len(parts) >= 5 and parts[:2] == ["content", "references"] and parts[3] == "media":
        return place(pats["references"], "/".join(parts[4:]), parts[2])       # a reference's media file, placed as its card is
    if len(parts) == 4 and parts[:2] == ["content", "references"] and parts[3].startswith("card."):
        ext = posixpath.splitext(parts[3])[1].lower()
        if ext in CARD_EXTS:                # 0.12.0 (dev 1108): the `card.<ext>` beside reference.json is published as `card` plus the extension in LOWER case (`references.card_out`)
            return "references/%s/card%s" % (parts[2], ext)
    for root in ("content/", "site/src/"):                # a file of `site/src/` is published at its path under it (schema 14, dev 1293)
        if repo_path.startswith(root):
            return repo_path[len(root):]
    return repo_path
