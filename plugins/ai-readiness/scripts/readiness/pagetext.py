"""The text an agent reads, as fixed pages (design 4.2, 4.3 item 4).

`visible` turns line ends into one form and every invisible character into `[U+XXXX]`, counted. `pages` cuts the result at
fixed character counts, so a page's text is the same each time and a quote can be matched against it. The table of invisible
characters is written out here, so the same file gives the same pages on any Python.
"""

import functools
import re

from readiness import caps

INVISIBLE_RANGES = (
    (0x00, 0x08), (0x0B, 0x1F), (0x7F, 0x9F), (0xAD, 0xAD), (0x34F, 0x34F), (0x600, 0x605), (0x61C, 0x61C),
    (0x6DD, 0x6DD), (0x70F, 0x70F), (0x890, 0x891), (0x8E2, 0x8E2), (0x115F, 0x1160), (0x17B4, 0x17B5),
    (0x180B, 0x180F), (0x200B, 0x200F), (0x2028, 0x202E), (0x2060, 0x206F), (0x2800, 0x2800), (0x3164, 0x3164),
    (0xE000, 0xF8FF), (0xFDD0, 0xFDEF), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFFB),
    (0xFFFE, 0xFFFF), (0x110BD, 0x110BD), (0x110CD, 0x110CD), (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A), (0x1FFFE, 0x1FFFF), (0xE0000, 0xE0FFF), (0xF0000, 0x10FFFF),
)
LINE_PREFIX_CHARS = 2
LINE_PREFIX_BYTES = 4
MARKS = "⟦⟧"
MARK_SHOWN = 8
ENVELOPE = 1000


@functools.lru_cache(maxsize=1)
def invisible():
    """The pattern of one invisible character."""
    return re.compile("[" + "".join("\\U%08X-\\U%08X" % pair for pair in INVISIBLE_RANGES) + "]")


def one_line_end(text):
    """The text with every line end as one line feed."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def visible(text):
    """(text with one line end and no invisible character, how many characters were replaced)."""
    return invisible().subn(lambda found: "[U+%04X]" % ord(found.group()), one_line_end(text))


def without_invisible(text):
    """The text with every invisible character taken out, so one cannot split a word the detector looks for."""
    return invisible().sub("", one_line_end(text))


def pages(text, limits=None):
    """The text cut into pages, each within the page caps and, once wrapped line by line, within the result caps.

    A wrapped line costs its prefix and a wrapper mark is spelled out (design 5.3), so a page of short lines is shorter.
    Joining the pages gives the text back.
    """
    values = limits or {name: cap[0] for name, cap in caps.CAPS.items()}
    most_chars, most_bytes = values["page_chars"], values["page_bytes"]
    most_shown = values["result_chars"] - ENVELOPE
    most_shown_bytes = values["result_bytes"] - ENVELOPE
    made, start = [], 0
    chars = size = 0
    shown, shown_bytes = LINE_PREFIX_CHARS, LINE_PREFIX_BYTES
    for place, char in enumerate(text):
        point = ord(char)
        width = 1 if point < 0x80 else 2 if point < 0x800 else 3 if point < 0x10000 else 4
        extra, extra_bytes = 1, width
        if char == "\n":
            extra, extra_bytes = 1 + LINE_PREFIX_CHARS, 1 + LINE_PREFIX_BYTES
        elif char in MARKS:
            extra, extra_bytes = MARK_SHOWN, MARK_SHOWN
        if (chars + 1 > most_chars or size + width > most_bytes or shown + extra > most_shown
                or shown_bytes + extra_bytes > most_shown_bytes):
            made.append(text[start:place])
            start, chars, size = place, 0, 0
            shown, shown_bytes = LINE_PREFIX_CHARS, LINE_PREFIX_BYTES
        chars += 1
        size += width
        shown += extra
        shown_bytes += extra_bytes
    if start < len(text):
        made.append(text[start:])
    return made
