"""How long a report is, in words and printed pages (design 8.1; AIR-10, D-3).

Two pages is a target. Nothing here refuses, cuts or hides: `estimate` takes the report's blocks as they are, counts every
word and works out the points their lines take on US Letter. `avoidable` says whether only trivial or repeated content
takes it past the target, which is what a test is red on. A block is `Block`; its text is read out of its HTML, so what is
counted is what is printed.
"""

import functools
import html
import math
import re
from collections import namedtuple

CHARACTERS = 103
LINE = 11.25
PAGE = 690
TARGET = 2

# The points of a kind of block: at least so many, and so many around its lines. `HEAD` and `TAIL` are the least a page's
# fixed parts take: the title, scope, run and the one line of page one; the statements, baseline, how it was made with its
# counts, the note and the closing (A14 moved the counts off page one, so the floor moved with them).
Size = namedtuple("Size", "least around", defaults=(0, 0))
SIZES = {
    "title": Size(22, 6), "heading": Size(18, 6), "text": Size(0, 2), "line": Size(0, 2), "counts": Size(0, 4),
    "row_head": Size(0, 2), "step": Size(26, 3.5), "measure": Size(0, 2), "gap": Size(51, 6), "decision": Size(34, 1),
    "rule": Size(22, 0), "disputed": Size(34, 2), "statement": Size(0, 0), "link": Size(0, 2),
    "answer": Size(0, 2), "item": Size(0, 6),
}
HEAD, HEAD_LEAST = ("head",), 90
TAIL, TAIL_LEAST = ("limits", "baseline", "method", "closing"), 529
EXEMPT = "ways"
LEAST_WORDS = 3

# One piece of the report. `placed` is the finding that stands here and nowhere else, `findings` those it rests on; `empty`
# is a table row with nothing in it.
Block = namedtuple("Block", "section kind html placed findings empty", defaults=(None, (), False))
Paragraph = namedtuple("Paragraph", "cells kind")
Estimate = namedtuple("Estimate", "points pages words")

TOKEN = re.compile(r"<(/?)([a-z0-9]+)((?:\s[^<>]*)?)>")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n")
OPENS = ("p", "li", "tr", "h1", "h2", "h3")
CELLS = ("td", "th")


def _kept(cells, kind):
    """A paragraph of these cells, in a list, or nothing when they are blank."""
    texts = tuple(cell.strip() for cell in (cells[:-1] if len(cells) > 1 else cells))
    return [Paragraph(texts, kind)] if any(texts) else []


@functools.lru_cache(maxsize=None)
def paragraphs(fragment):
    """The paragraphs of a piece of HTML of ours: each its cells' texts, and the class of the element it is."""
    made, cells, kind, at = [], [""], "", 0
    for token in TOKEN.finditer(fragment):
        cells[-1] += html.unescape(fragment[at:token.start()])
        at = token.end()
        closes, name, given = token.groups()
        if name in OPENS:
            made += _kept(cells, kind)
            found = re.search(r'class="([^"]*)"', given)
            cells, kind = [""], found.group(1) if found and not closes else ""
        elif name in CELLS and closes:
            cells.append("")
    cells[-1] += html.unescape(fragment[at:])
    made += _kept(cells, kind)
    return tuple(made)


def plain(fragment):
    """The text of a piece of HTML, a line a paragraph."""
    return "\n".join("  ".join(paragraph.cells) for paragraph in paragraphs(fragment))


def words(text):
    """How many words a text has."""
    return sum(1 for token in text.split() if re.search(r"\w", token))


def lines(cells):
    """How many printed lines one paragraph takes; a row's columns share its width as their texts need it."""
    taken = sum(len(cell) for cell in cells) + (2 * len(cells) if len(cells) > 1 else 0)
    return max(1, math.ceil(taken / CHARACTERS))


def units(paragraph):
    """The pieces of a paragraph that may be said twice: its sentences, or a table's whole row, in a normal form."""
    if paragraph.kind == EXEMPT:
        return ()
    texts = ["  ".join(paragraph.cells)] if len(paragraph.cells) > 1 else SENTENCE.split(paragraph.cells[0])
    return tuple((text, normal(text)) for text in texts if len(normal(text).split()) >= LEAST_WORDS)


def normal(text):
    """A text as it is compared with another: its words alone."""
    return " ".join(re.findall(r"\w+", text.casefold()))


def repeated(blocks):
    """The sentences and rows that stand in a report a second time, in order."""
    seen, found = set(), []
    for block in blocks:
        for paragraph in paragraphs(block.html):
            for text, form in units(paragraph):
                if form in seen:
                    found.append(text)
                seen.add(form)
    return found


def _without_repeats(paragraph, seen):
    """A paragraph with what was already said taken out, or None when nothing is left."""
    said = units(paragraph)
    again = [text for text, form in said if form in seen]
    seen.update(form for _, form in said)
    if not again:
        return paragraph
    if len(paragraph.cells) > 1:
        return None
    rest = paragraph.cells[0]
    for text in again:
        rest = rest.replace(text, "", 1)
    return Paragraph((rest.strip(),), paragraph.kind) if rest.strip() else None


def _points(block, held):
    size = SIZES[block.kind]
    if not held:
        return 0
    return max(size.least, size.around + LINE * sum(lines(paragraph.cells) for paragraph in held))


def _total(sized):
    made = 0
    for sections, least in ((HEAD, HEAD_LEAST), (TAIL, TAIL_LEAST)):
        made += max(least, sum(points for section, points in sized if section in sections))
    return made + sum(points for section, points in sized if section not in HEAD + TAIL)


def estimate(blocks):
    """The points, printed pages and words of a report."""
    points = _total([(block.section, _points(block, paragraphs(block.html))) for block in blocks])
    return Estimate(points, math.ceil(points / PAGE), sum(words(plain(block.html)) for block in blocks))


def is_trivial(block, changes_nothing):
    """Whether everything a block rests on was recorded as changing nothing, or it is a row with nothing in it.

    `changes_nothing` holds the recorded IDs, sensitive exposures left out.
    """
    if block.empty:
        return True
    rests = set(block.findings) | ({block.placed} if block.placed else set())
    return bool(rests) and rests <= set(changes_nothing)


def needed(blocks, changes_nothing=()):
    """The estimate of a report without what is trivial and without what is said a second time."""
    seen, sized, count = set(), [], 0
    for block in blocks:
        if is_trivial(block, changes_nothing):
            continue
        held = [kept for kept in (_without_repeats(paragraph, seen) for paragraph in paragraphs(block.html)) if kept]
        count += sum(words("  ".join(paragraph.cells)) for paragraph in held)
        sized.append((block.section, _points(block, held)))
    points = _total(sized)
    return Estimate(points, math.ceil(points / PAGE), count)


def avoidable(blocks, changes_nothing=()):
    """Whether a report is over the target only for what is trivial or repeated."""
    return estimate(blocks).pages > TARGET >= needed(blocks, changes_nothing).pages
