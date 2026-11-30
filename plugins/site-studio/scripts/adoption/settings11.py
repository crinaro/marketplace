"""adoption.settings11 -- the one setting site-studio 0.11.0 adds: `publishMedia` (design-site-studio-adopt-friction 4.2, dev 1101). Part of the `adoption` package
behind the entry point `adopt.py`; `settings.py` was 732 of 800 lines, so the writer lives here, on the `settings10.py` pattern. A LEAF: it imports nothing of
`settings`, `candidates`, `choose` or `measure` (those call it).

  publishMedia   the media files the person keeps PUBLISHED though no page of the converted site uses them. Since 0.11.0 a build publishes only the media a page uses
                 (`building.mediause`), and an old builder that copied every media file served addresses the converted build no longer makes; parity lists those as
                 RELEASED at the publish ask (`adoption.release`), and this setting is the way to keep one. It is CHOSEN, never measured: `adopt.py setting publishMedia
                 <repo path>[,<repo path>...]` adds the files to the list (a second call adds, it never replaces: `--clear` forgets the list), and `apply` writes the list into
                 the converted `site/site.json` as `publishMedia` at schema 11, so the decision is committed with the conversion (R2-s1). A file kept is not in the record
                 `apply` writes (`release.record_files`), and the build publishes it at its old address.

The value is a sorted list of repo paths, each once, each a file of a media folder (`model.publish_media_shape`, the build's own shape test) that exists in the basis tree
or is a path the last parity printed as released (a conversion that moves a folder prints the path the converted tree holds).
"""

from configschema import configkeys, model

from adoption.base import Refused

NAME = "publishMedia"
NAMES = (NAME,)
GLOB_CHARS = "*?[]{}"


def is_v11(name):
    """True for the setting this module owns."""
    return name == NAME


def parse_chosen(name, text):
    """The value for `adopt.py setting publishMedia TEXT`: the repo paths in `TEXT` (comma-separated), sorted, each once. Refuses a folder, a pattern, a file that is no media
    file of a piece, the home page, the about page, a reference or `content/media/`, and a path listed twice; `--clear` is the way to forget the list (a value of `false` is not)."""
    paths = [t.strip() for t in (text or "").split(",") if t.strip()]
    if not paths or text.strip() == "false":
        raise Refused("%s takes the repo path of a media file to keep published, such as `content/work/<piece>/media/<file>` (several with commas between them); "
                      "`adopt.py setting %s --clear` forgets the list" % (name, name))
    if len(set(paths)) != len(paths):
        raise Refused("%s lists %s twice; give each file once" % (name, next(p for p in paths if paths.count(p) > 1)))
    for p in paths:
        if p.endswith("/") or any(c in p for c in GLOB_CHARS):
            raise Refused("%s cannot name %s: it is a folder or a pattern, and the list names each file by its own repo path; "
                          "pass each file's repo path, such as `content/work/<piece>/media/<file>`, with commas between them" % (name, p))
        if not model.publish_media_shape(p):
            raise Refused("%s cannot name %s: it is not a file in %s; pass the repo path of a file in one of those folders, "
                          "as `adopt.py parity` prints it" % (name, p, configkeys.PUBLISH_MEDIA_FOLDERS))
    return sorted(paths)


def merged(existing, value):
    """The list a choice leaves: `existing` (the plan's `publishMedia` row, or None) and the new `value`, sorted, each once. A second `setting publishMedia` ADDS, so keeping
    a second file never releases the first."""
    return sorted(set(list((existing or {}).get("value") or ()) + list(value)))


def chosen(tree, plan, value):
    """`value` (parse_chosen's) added to the plan's list and checked: each file is one the basis tree holds, or a path the last parity's `release` block printed (the converted
    tree's, for a folder the conversion moves). Raises Refused naming the first that is neither."""
    known = set(r["source"] for r in ((plan.get("parity") or {}).get("release") or ()))
    for p in value:
        if not (tree.exists(p) or p in known):
            raise Refused("%s cannot name %s: it is not a file of the tree adopt is converting (commit it first, or copy the path the parity block printed); "
                          "run `adopt.py parity` to list what would be released" % (NAME, p))
    return merged((plan.get("settings") or {}).get(NAME), value)


def chosen_lines(name, value):
    """What `adopt.py setting publishMedia ...` adds to its one line."""
    return (["publishMedia: %d file(s) stay published at their old addresses (written into site/site.json at schema 11 by `apply`), and are not released at the "
             "publish ask; `adopt.py parity` measures the tree with them" % len(value)] if name == NAME and value else [])


def apply_site(d, settings, name, value, notes):
    """Write the `publishMedia` list into site.json's dict `d` and say so in `notes["settings"]`; True when `name` is this setting (an empty value writes nothing)."""
    if name != NAME:
        return False
    if value:
        d[NAME] = sorted(value)
        notes["settings"].append("publishMedia: %d media file(s) published though no page uses them (%s)" % (len(value), ", ".join(sorted(value))))
    return True
