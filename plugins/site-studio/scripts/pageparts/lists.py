"""lists: the lists of a hand-made site, `site/lists/<name>.html`, each a run of items that `{{each:name part="card"}}` prints through a part
(design-site-studio-full-site section 4.7, dev 1293; schema 14). `calls` reads the file; `assembly` prints it.

STABLE SIGNATURES:

  get(parts, name, at)         -> `List(name, path, items)`, `items` the file's `pieces.Item`s in order; or a refusal at `at`, the `{{each:}}` that names it.
                                 Each list is read once in a build and kept in `parts.lists`. Its markup is never kept: an item's links are those of the page that prints it.
  names(files)                 -> every list's name, sorted.
  entry(name)                  the list in a chain of calls, as a cycle's refusal shows it. No part's name holds a space, so it is never taken for a part.
  clash(listed, args, at)      refuses an item that gives a name `args`, the values of the `{{each:}}`, gives too: at the item's line, used by `at`.
  seen(parts, listed, part)    remember what each item gives that `part` does not print, for `unread_notes`. Another part may print it, so it is no fault.
  unread_notes(parts)          -> a note for each value, slot or body of an item that no part printing the list printed, once every page is built."""

from collections import namedtuple

from configschema.configkeys import LISTS_FOLDER
from configschema.sitetext import PART_NAME_RE
from contentmodel.frontmatter import decode_text
from pageparts import calls
from pageparts.pieces import At, Item

List = namedtuple("List", "name path items")


def names(files):
    """See the module docstring."""
    cut = [p[len(LISTS_FOLDER):-len(".html")] for p in files if p.startswith(LISTS_FOLDER) and p.endswith(".html")]
    return sorted(n for n in cut if PART_NAME_RE.match(n))


def entry(name):
    """See the module docstring."""
    return "the list %s" % name


def get(parts, name, at):
    """See the module docstring."""
    if name not in parts.lists:
        path = LISTS_FOLDER + name + ".html"
        if path not in parts.files:
            have = names(parts.files)
            raise at.error("{{each:%s}} names no list: there is no %s" % (name, path), fix="add the file, or use one of: " + ", ".join(have) if have else "add the file")
        items = tuple(p for p in calls.read(path, decode_text(parts.files[path], path), at, parts.schema) if isinstance(p, Item))
        if not items:
            raise At(path, 1, at).error("the list holds no item", fix="add an {{item name=\"value\"}}, or take out the {{each:%s}}" % name)
        parts.lists[name] = List(name, path, items)
    return parts.lists[name]


def clash(listed, args, at):
    """See the module docstring."""
    for item in listed.items:
        both = [n for n in args if n in item.args or any(slot.name == n for slot in item.slots)]
        if both:
            raise At(listed.path, item.line, at).error("the item gives \"%s\", and so does {{each:%s}}" % (both[0], listed.name), fix="remove one of the two")


def seen(parts, listed, part):
    """See the module docstring."""
    said = part.said
    for item in listed.items:
        given = [(name, name in said.values or name in said.asked) for name in item.args]
        given += [("#slot:" + slot.name, slot.name in said.slots) for slot in item.slots]
        if any(getattr(p, "html", "x").strip() for p in item.body or ()):
            given.append(("", said.content is not None))
        for name, printed in given:
            key = (listed.path, item.line, name)
            parts.unread[key] = parts.unread.get(key, True) and not printed


def unread_notes(parts):
    """See the module docstring."""
    out = []
    for (path, line, name), unread in sorted(parts.unread.items()):
        if unread:
            what = "the item's body" if not name else "{{%s}}" % name if name.startswith("#") else "\"%s\"" % name
            out.append("%s:%d: no part that prints this list prints %s" % (path, line, what))
    return out
