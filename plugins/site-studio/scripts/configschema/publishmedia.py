"""publishmedia: `site.json` `publishMedia`, the files published on purpose though nothing uses them (schema 11, dev 1101), and the files of
`site/src/` it also takes from schema 14 (design-site-studio-full-site section 4.1, dev 1293).

STABLE SIGNATURES:

  publish_media_shape(path)            a file of a media folder (schema 11); the shape `adopt.py setting publishMedia` takes, and the only one it takes
  source_shape(path)                   a picture, font, PDF or video of `site/src/` (schema 14, hub and custom). An allow list: the `reachable` check is
                                       what stops a file nobody meant to publish, so a page, a data file or an archive is never let past it
  publish_media_check(raw, col, schema, kind)   the checked list; every fault goes to `col`
  source_entries(cfg)                  the `site/src/` paths of `cfg.publishMedia`: the schema-14 reasons
  source_problems(cfg, files)          what only the tree can say: an svg that holds a script"""

import re
import unicodedata

from _mediaplace import CARD_EXTS
from configschema.configkeys import PUBLISH_MEDIA_FOLDERS, SOURCE_FOLDER, SOURCE_MEDIA_EXTS
from configschema.diagnostics import make_problem
from configschema.valuecheck import _bad, _kind, _shown

_KINDS = "a picture, font, PDF or video whose name does not start with a dot"
_SVG_CODE = re.compile(rb"<\s*(?:[\w.-]+:)?(?:script|foreignObject|handler|listener)\b|\son[a-z]+\s*=|javascript\s*:|<!ENTITY", re.I)


def publish_media_shape(path):
    """True when `path` is a file of one of the media folders `publishMedia` may name (`configkeys.PUBLISH_MEDIA_FOLDERS`): a piece's,
    the home page's, the about page's, a reference's (a piece-shaped path under `content/references/`, or any picture of a card's kind in a reference's folder) or the shared `content/media/`.
    Every segment is a name: no empty segment, no `.` or `..`."""
    parts = path.split("/")
    if len(parts) < 3 or parts[0] != "content" or any(seg in ("", ".", "..") for seg in parts):
        return False
    if parts[1] == "media":
        return True
    if parts[1] == "references" and len(parts) >= 4 and parts[-1].lower().endswith(CARD_EXTS):
        return True       # 0.12.0 (dev 1108): every card `ref.card_path` can resolve (the `card.<ext>` beside reference.json in any case, an `image` file of the folder or a sub-folder), so a withheld card can always be kept
    if parts[1] in ("home", "about") and parts[2] == "media":
        return len(parts) >= 4
    return len(parts) >= 5 and parts[3] == "media"


def source_shape(path):
    """See the module docstring."""
    parts = path.split("/")
    return (path.startswith(SOURCE_FOLDER) and len(parts) >= 3 and not any(seg == "" or seg.startswith(".") for seg in parts)
            and path.lower().endswith(SOURCE_MEDIA_EXTS))


def _source_fault(path, schema):
    """(why, expected, fix) for a `site/src/` entry that is not taken, or None."""
    if not source_shape(path):
        return ("which is not " + _KINDS, _KINDS, "link the file from a page, or remove the entry: a page or a data file that nothing links to is never published")
    if schema < 14:
        return ("which needs \"schema\": 14", "schema 14", "set \"schema\": 14 in site/site.json (a save by site-studio does this)")
    return None


def publish_media_check(raw, col, schema, kind):
    """`publishMedia` (schema 11): a list of repo paths of files in a media folder, each once; from schema 14 also a file of `site/src/` (`source_shape`). Every fault is recorded in `col` naming the
    entry and its fix. Whether an entry names a file of the build input is `treeschema.publish_media_problems`, which has the tree."""
    if not isinstance(raw, list):
        col.run(_bad, "publishMedia", "a list of repo paths", raw)
        return []
    out, seen = [], set()
    for i, v in enumerate(raw):
        if not isinstance(v, str) or not v.strip():
            col.add("site.json: 'publishMedia[%d]' must be a repo path (text), got %s" % (i, _kind(v) if not isinstance(v, str) else "an empty string"),
                    "publishMedia[%d]" % i, _kind(v), "a repo path", "write the file's repo path, such as content/work/<piece>/media/<file>")
        elif any(c in v for c in "*?[]{}") or v.endswith("/"):
            col.add("site.json: 'publishMedia' names %s, which is a folder or a pattern, not a file" % _shown(v), "publishMedia[%d]" % i,
                    _shown(v), "a file", "list each file by its own repo path")
        elif v.startswith(SOURCE_FOLDER) and kind != "portfolio":
            fault = _source_fault(v, schema)
            if fault:
                col.add("site.json: 'publishMedia' names %s, %s" % (_shown(v), fault[0]), "publishMedia[%d]" % i, _shown(v), fault[1], fault[2])
            elif v in seen:
                col.add("site.json: 'publishMedia' lists %s twice" % _shown(v), "publishMedia[%d]" % i, _shown(v), "each file once", "remove the repeated entry")
            else:
                seen.add(v)
                out.append(v)
        elif not publish_media_shape(v):
            col.add("site.json: 'publishMedia' names %s, which is not a file in %s" % (_shown(v), PUBLISH_MEDIA_FOLDERS), "publishMedia[%d]" % i,
                    _shown(v), "a file in a media folder", "list a file that is in one of those folders")
        elif v in seen:
            col.add("site.json: 'publishMedia' lists %s twice" % _shown(v), "publishMedia[%d]" % i, _shown(v), "each file once",
                    "remove the repeated entry")
        else:
            seen.add(v)
            out.append(v)
    return out


def source_entries(cfg):
    """See the module docstring."""
    return [p for p in getattr(cfg, "publishMedia", None) or () if p.startswith(SOURCE_FOLDER)]


def source_problems(cfg, files):
    """See the module docstring."""
    listed = set(unicodedata.normalize("NFC", p) for p in source_entries(cfg) if p.lower().endswith(".svg"))
    out = []
    for path in sorted(files or ()) if listed else ():
        if unicodedata.normalize("NFC", path) in listed and _SVG_CODE.search(files[path]):
            out.append(make_problem("site/site.json: publishMedia names %s, which holds a script: an svg like that is a page" % path, "site/site.json", path,
                                    "an svg with no script", "take the script out, or remove it from publishMedia"))
    return out
