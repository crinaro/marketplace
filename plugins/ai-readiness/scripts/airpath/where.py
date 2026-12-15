"""Where the report is, in words (design 3.2; D-7): the three cases' texts for `start`, `folder_list`, `state` and `render`.

The case is `readiness.gitwhere.case`: a project folder that is itself a linked copy is case 3 whatever else is said, and the
path the hook signed can only turn case 1 into case 2. Which text is shown by which tool is read from the fixed texts' own
`shown` lists (`reference/fixedtext.json`); this module holds no sentence. Every text carries the full path, and what is not our
own words, a path or a name, comes back as a value apart from the words around it, so that the tool that sends it can put it
inside the marks of `readiness.wrap`.
"""

import os
from typing import NamedTuple, Optional, Tuple

from readiness import folders, gitwhere
from readiness.refusal import Refusal

from airpath import fixedtext

START, FOLDER_LIST, STATE, RENDER, CONSENT = "start", "folder_list", "state", "render", "consent"
TOOLS = (START, FOLDER_LIST, STATE, RENDER, CONSENT)
PLAIN, MAIN, LINKED = gitwhere.PLAIN, gitwhere.MAIN, gitwhere.LINKED
LABELS = {PLAIN: "where.label_folder", MAIN: "where.label_main", LINKED: "where.label_linked"}
WORDS, VALUE = "words", "value"


class Place(NamedTuple):
    """What the texts are about. `name`, `path`, `earlier` and `moved_from` are shown values (`fixedtext.shown_path`).

    `path` is the output folder's full path, `report` the report's file name. `earlier` is where an earlier assessment was
    found, or None. `is_new` is True only when none was found anywhere. `moved_from` is the name an assessment says it was
    made in when that is not this folder, else an empty string.
    """

    case: int
    name: str
    path: str
    report: str
    earlier: Optional[str] = None
    is_new: bool = False
    moved_from: str = ""


class Part(NamedTuple):
    """`kind` is `words` (the plugin's own) or `value` (a path or a name, with the placeholder's name in `name`)."""

    kind: str
    text: str
    name: str = ""


class Line(NamedTuple):
    id: str
    parts: Tuple[Part, ...]
    plain: str


class Where(NamedTuple):
    tool: str
    case: int
    lines: Tuple[Line, ...]


def report_name(number, quick=False):
    """The report's file name for run `number`; a quick group's is marked, and kept when the run is continued (AIR-14)."""
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise Refusal("report_number")
    return ("report-%d-quick.html" if quick else "report-%d.html") % number


def locate(layout, number, worktree=None, budget=None, look_earlier=False, moved_from="", quick=False):
    """The `Place` of an output folder. `worktree` is the path the hook signed, or None; `quick` names a quick group's report.

    With `look_earlier` the folders where an earlier assessment may be are looked at, by name and mark only (for `start`).
    """
    case = gitwhere.case(layout.project, worktree, budget)
    earlier, is_new = None, False
    if look_earlier:
        earlier = find_earlier(layout, budget)
        is_new = earlier is None and not _holds_ours(layout)
    return Place(case, fixedtext.shown_path(os.path.basename(layout.project)), fixedtext.shown_path(layout.path),
                 report_name(number, quick), None if earlier is None else fixedtext.shown_path(earlier), is_new,
                 fixedtext.shown_path(moved_from) if moved_from else "")


def _holds_ours(layout):
    """Whether this folder's own output folder is ours: a started assessment is continued, not new."""
    try:
        return folders.look(layout).state == "ours"
    except (Refusal, OSError, ValueError):
        return False


def find_earlier(layout, budget=None):
    """The nearest place, other than the project folder, where an output folder of ours is; None when there is none."""
    for place in gitwhere.earlier_places(layout.project, budget):
        other = folders.Layout(place, layout.folder_name, layout.plugin_id, layout.mark, layout.system, layout.disk)
        if _holds_ours(other):
            return place
    return None


def _values(place):
    return {
        "where.folder": {"name": place.name, "path": place.path},
        "where.open": {"report": place.report},
        "where.linked": {"report": place.report},
        "where.earlier": {"path": place.earlier or ""},
        "where.moved": {"name": place.moved_from},
    }


# Every text of `where`, in the order they are said.
ORDER = ("where.folder", "where.main", "where.linked", "where.linked_evidence", "where.earlier", "where.none", "where.moved",
         "where.open")


def _wanted(place):
    """The texts this place calls for, in the order they are said."""
    whether = (True, place.case == MAIN, place.case == LINKED, place.case == LINKED, place.earlier is not None,
               place.is_new and place.earlier is None, bool(place.moved_from), True)
    return tuple(zip(ORDER, whether))


def ids(texts, tool):
    """Every text `tool` can say for some place, in order: those of `ORDER` whose `shown` holds it."""
    return tuple(text_id for text_id in ORDER if tool in texts.entry(text_id).shown)


def _line(texts, text_id, values):
    """One text as words and values. `fill` is asked first: a missing, unknown or unclean value is a refusal."""
    plain = texts.fill(text_id, **values)
    pieces = fixedtext.PLACEHOLDER.split(texts.entry(text_id).text)
    parts = tuple(Part(VALUE, values[piece], piece) if at % 2 else Part(WORDS, piece)
                  for at, piece in enumerate(pieces) if at % 2 or piece)
    return Line(text_id, parts, plain)


def words(texts, tool, place):
    """The texts of one tool for a place, as a `Where`."""
    if tool not in TOOLS:
        raise Refusal("where_tool")
    values = _values(place)
    lines = tuple(_line(texts, text_id, values.get(text_id, {})) for text_id, wanted in _wanted(place)
                  if wanted and tool in texts.entry(text_id).shown)
    return Where(tool, place.case, lines)


def start(texts, place):
    """What `start` says: the folder and, for a linked copy, its warning; where an earlier assessment is, or that this one is
    new; and a copy's name. A signed path does not reach `start`, so the second case is not said here."""
    return words(texts, START, place)


def folder_list(texts, place):
    """What `folder_list` says: the same, and the second case when the hook signed a path."""
    return words(texts, FOLDER_LIST, place)


def state(texts, place):
    """What `state` says, whenever asked."""
    return words(texts, STATE, place)


def render(texts, place):
    """What `render` says: as `state`, and for a linked copy the note on the evidence file."""
    return words(texts, RENDER, place)


def consent(texts, place):
    """What the consent prompt repeats of a copied folder: the name it was made in, when it was made elsewhere."""
    return words(texts, CONSENT, place)


def label(texts, case):
    """The folder's kind in the consent prompt's own words."""
    if case not in LABELS:
        raise Refusal("where_case")
    return texts.fill(LABELS[case])


def plain(where):
    """The whole of it as one text, a line to each sentence."""
    return "\n".join(line.plain for line in where.lines)


def add_to(result, where):
    """Put it into a `wrap.Result`: the plugin's words as its own, every path and name as data."""
    for line in where.lines:
        for part in line.parts:
            if part.kind == VALUE:
                result.data(part.name, part.text)
            else:
                result.say(part.text)
    return result
