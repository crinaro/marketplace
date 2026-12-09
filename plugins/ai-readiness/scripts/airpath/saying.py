"""A coordinator's result put together: our words, somebody's text in blocks, and pages that fit (design 4.2, 5.3; RDC-8).

A `Part` is the helper's own words or a named text of anybody's; a `Section` is parts that stay on one page. `fixed` is a fixed
sentence as parts: the sentence whole, with `<name>` where a value goes, and after it each value in a block of that name, so
that no name or path is ever said in the helper's own words and no block stands inside a sentence. `put` fills a result with one page of sections.
"""

from collections import namedtuple

from airpath import fixedtext
from readiness import wrap
from readiness.refusal import Refusal

WORDS, VALUE = "words", "value"
FIELD = 560
ROOM = (26000, 31000)
PIECE = (10000, 15000)
NO_NAMES = "none"
PLACE = "<%s>"

Part = namedtuple("Part", "kind text name", defaults=("",))
# `about` is whatever the caller wants back of a page that was returned.
Section = namedtuple("Section", "parts about", defaults=(None,))


def words(text):
    """The helper's own words."""
    return Part(WORDS, text)


def value(name, text):
    """Anybody's text, under a name of ours."""
    return Part(VALUE, text, name)


def fixed(texts, text_id, own=(), **values):
    """A fixed sentence as parts. A number, and a value named in `own`, stands in the sentence; a list of names is given in
    blocks after it, and any other value in one. `fill` is asked first: a missing or unclean value is a refusal."""
    texts.fill(text_id, **{name: given if not isinstance(given, list) else NO_NAMES for name, given in values.items()})
    line, after = "", {}
    for at, piece in enumerate(fixedtext.PLACEHOLDER.split(texts.entry(text_id).text)):
        if not at % 2:
            line += piece
            continue
        given = fixedtext.dated(piece, values[piece])
        if given == [] or piece in own or isinstance(given, int):
            line += NO_NAMES if given == [] else str(given)
            continue
        line += PLACE % piece
        after[piece] = chunks(piece, given) if isinstance(given, list) else [value(piece, given)]
    return sentence(line, after)


def sentence(line, after):
    """A sentence with `<name>` where a value goes, and the values of those names after it, once each."""
    return [words(line.strip())] + [part for parts in after.values() for part in parts]


def refusal(texts, code, detail):
    """`start`'s sentence for a refusal as parts; the one for any other where this code has none or lacks what it needs."""
    text_id = fixedtext.START + code
    if text_id in texts.ids() and text_id != fixedtext.OTHER:
        wanted = texts.entry(text_id).placeholders
        if all(detail.get(name, "") != "" for name in wanted):
            return fixed(texts, text_id, ("needed", "known"), **{name: detail[name] for name in wanted})
    return fixed(texts, fixedtext.OTHER, ("code",), code=code)


def chunks(name, lines):
    """Lines as values, as many of them in each as a field holds whole."""
    made = []
    for line in lines:
        joined = made[-1] + "\n" + line if made else line
        if made and len(wrap.unwrapped_text(joined)) <= FIELD:
            made[-1] = joined
        else:
            made.append(line)
    return [value(name, text) for text in made]


def add(result, parts):
    """Put parts into a `wrap.Result`, in order."""
    for part in parts:
        if part.kind == VALUE:
            result.data(part.name, part.text)
        else:
            result.say(part.text)
    return result


def size(parts, nonce):
    """(characters, bytes) of these parts in a result."""
    text = "\n".join(add(wrap.Result(nonce, wrap.COORDINATOR), parts).parts)
    return len(text) + 1, wrap.bytes_of(text) + 1


def split(parts, about, nonce):
    """Parts as sections no larger than a piece, in order; `about` of each is (about, which, of how many)."""
    held = [[]]
    for part in parts:
        if held[-1] and not _fits(size(held[-1] + [part], nonce), PIECE):
            held.append([])
        held[-1].append(part)
    return [Section(tuple(group), (about, at, len(held))) for at, group in enumerate(held, 1)]


def _fits(used, room):
    return used[0] <= room[0] and used[1] <= room[1]


def pages(sections, nonce, room=ROOM, taken=(0, 0)):
    """The sections, as many on a page as fit and in order; `taken` is what the first page holds besides."""
    made, used = [[]], taken
    for section in sections:
        own = size(section.parts, nonce)
        used = (used[0] + own[0], used[1] + own[1])
        if made[-1] and not _fits(used, room):
            made.append([])
            used = own
        made[-1].append(section)
    return made


def put(call, sections, number, room=ROOM, last=()):
    """One page of sections in a call's result; the sections on it are returned. More than one page says which it is. `last`
    are parts that end the first page, however many there are."""
    nonce = call.result.nonce
    made = pages(sections, nonce, room, size(last, nonce))
    number = number or 1
    if number > len(made):
        raise Refusal("no_such_page", pages=len(made))
    if len(made) > 1:
        call.result.say("Page %d of %d. Ask for the others with page." % (number, len(made)))
    for section in made[number - 1]:
        add(call.result, section.parts)
    add(call.result, last if number == 1 else ())
    return made[number - 1]
