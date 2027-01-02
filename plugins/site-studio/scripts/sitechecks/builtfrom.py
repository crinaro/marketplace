"""builtfrom.py -- which files a page with findings was put together from (design-site-studio-handmade-sites section 6.4, dev 1274).

A finding names a BUILT page, and since 0.19.0 a hand-made page may be put together from parts, so the line to mend can stand in another file. For each
page that has a finding and uses parts, the gate adds one note: `about/index.html is built from site/src/about/index.html, site/parts/layout.html`.
A note never adds or removes a finding.

  notes(paths, cfg, repo)   -> [note], one per output path of `paths` (sorted, once each) whose source under `repo` uses a part or a list. Without a repo, or for
                               a page `sitetext.uses_forms` is false of, nothing is known and nothing is said. `calls.built_from` finds the files."""

import os
import unicodedata

from configschema.configkeys import LISTS_FOLDER, PARTS_FOLDER
from configschema.sitetext import uses_forms
from pageparts.calls import built_from

_SRC = "site/src/"


def _read(repo, path):
    with open(os.path.join(repo, *path.split("/")), "rb") as fh:
        return fh.read()


def _sources(repo):
    """{output path: repo path} of the hand-made pages; an output path is in NFC, as the build writes it."""
    top, out = os.path.join(repo, "site", "src"), {}
    for folder, _dirs, names in os.walk(top):
        for name in names:
            if name.lower().endswith((".html", ".htm")):
                rel = os.path.relpath(os.path.join(folder, name), top).replace(os.sep, "/")
                out[unicodedata.normalize("NFC", rel)] = _SRC + rel
    return out


def _shared(repo, folder):
    """{repo path: bytes} of the files in `folder`, `site/parts/` or `site/lists/`."""
    top = os.path.join(repo, *folder.strip("/").split("/"))
    names = os.listdir(top) if os.path.isdir(top) else []
    return dict((folder + n, _read(repo, folder + n)) for n in sorted(names) if os.path.isfile(os.path.join(top, n)))


def notes(paths, cfg, repo):
    """See the module docstring."""
    if not paths or not repo:
        return []
    parts = _shared(repo, PARTS_FOLDER)
    if not parts:
        return []
    if cfg.schema >= 14:
        parts.update(_shared(repo, LISTS_FOLDER))
    sources, out = _sources(repo), []
    for rel in sorted(set(paths)):
        path = sources.get(rel)
        if path is None:
            continue
        data = _read(repo, path)
        if uses_forms(cfg, data.decode("utf-8", "replace")):
            files = built_from(path, dict(parts, **{path: data}), cfg.schema)
            if len(files) > 1:
                out.append("%s is built from %s" % (rel, ", ".join(files)))
    return out
