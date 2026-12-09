"""The marks around every text the helper did not write itself (design 5.3), and how long a result may be (4.2, 5.3).

A result is the helper's own words plus data blocks. A block opens with a mark that carries a number made for this call,
puts a prefix on every line whatever character breaks it, and closes with the same number. The two mark characters inside
the data are replaced, so data cannot close its own block. `unwrapped_text` is that same text without the prefix: the text
a quote is matched against.
"""

import re
import unicodedata
from collections import namedtuple

from readiness.refusal import Refusal

OPEN_MARK = "\u27e6"
CLOSE_MARK = "\u27e7"
REPLACED = {0x27E6: "[U+27E6]", 0x27E7: "[U+27E7]"}
PREFIX = "\u2502 "
LINE_BREAK = re.compile("\r\n|[\n\x0b\x0c\r\x1c\x1d\x1e\x85\u2028\u2029]")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,59}", re.ASCII)
NONCE = re.compile(r"[0-9a-f]{16}", re.ASCII)
NONCE_BYTES = 8

Limits = namedtuple("Limits", "field field_bytes cut total total_bytes")
COORDINATOR = Limits(field=600, field_bytes=36000, cut=True, total=30000, total_bytes=36000)
AGENT = Limits(field=20000, field_bytes=24000, cut=False, total=30000, total_bytes=36000)
ERROR = Limits(field=600, field_bytes=8000, cut=True, total=8000, total_bytes=8000)


def new_nonce(token_bytes):
    """The number of one call's marks: 64 bits from the source given."""
    return token_bytes(NONCE_BYTES).hex()


def lines_of(text):
    """The lines of a text, on every character that breaks a line anywhere."""
    return LINE_BREAK.split(text)


def unwrapped_text(text):
    """A text as it is shown, without the prefix: NFC, one kind of line break, the mark characters replaced."""
    return "\n".join(lines_of(unicodedata.normalize("NFC", text).translate(REPLACED)))


def bytes_of(text):
    """The length in UTF-8 bytes."""
    return len(text.encode("utf-8", "surrogatepass"))


def block(name, text, nonce, note=""):
    """One data block. `name` and `note` are the helper's own words; `text` is anybody's."""
    if not NAME.fullmatch(name) or not NONCE.fullmatch(nonce):
        raise ValueError("a block has a plain name and a nonce of 16 hex digits")
    shown = "\n".join(PREFIX + line for line in unwrapped_text(text).split("\n"))
    return "%sDATA %s %s%s%s\n%s\n%sEND %s%s" % (OPEN_MARK, nonce, name, note, CLOSE_MARK, shown, OPEN_MARK, nonce,
                                                 CLOSE_MARK)


class Result:
    """One tool result being put together: `say` for the helper's own words, `data` for everything else."""

    def __init__(self, nonce, limits):
        if not NONCE.fullmatch(nonce):
            raise ValueError("a nonce is 16 hex digits")
        self.nonce = nonce
        self.limits = limits
        self.parts = []

    def say(self, text):
        """Add the helper's own words, which hold no mark."""
        if any(mark in text for mark in (OPEN_MARK, CLOSE_MARK, PREFIX[0])):
            raise ValueError("the helper's own words hold no mark")
        self.parts.append(text)
        return self

    def data(self, name, text):
        """Add one block. A field over the limit is cut where the reader is told so, or refused."""
        shown = unwrapped_text(text)
        note = ""
        if len(shown) > self.limits.field or bytes_of(shown) > self.limits.field_bytes:
            if not self.limits.cut:
                raise Refusal("field_too_long", limit=self.limits.field, length=len(shown), bytes=bytes_of(shown))
            note = ", first %d of %d characters" % (self.limits.field, len(shown))
            shown = shown[:self.limits.field]
        self.parts.append(block(name, shown, self.nonce, note))
        return self

    def text(self):
        """The result, or a refusal when it is over the total."""
        whole = "\n".join(self.parts)
        if len(whole) > self.limits.total or bytes_of(whole) > self.limits.total_bytes:
            raise Refusal("result_too_long", limit=self.limits.total, length=len(whole), bytes=bytes_of(whole))
        return whole


def refusal_text(refusal, nonce, sentence=""):
    """A refusal as a result: the fixed sentence, the code, numbers and flags as they are, any text in a block."""
    result = Result(nonce, ERROR)
    if sentence:
        result.say(sentence)
    result.say("refused: " + refusal.code)
    for name in sorted(refusal.detail):
        value = refusal.detail[name]
        if isinstance(value, str):
            result.data(name, value)
        else:
            result.say("%s: %s" % (name, str(value).lower()))
    try:
        return result.text()
    except Refusal:
        return "refused: " + refusal.code


def page_fits(page, limits=AGENT):
    """Whether a page is inside its own limits and, with its marks and prefixes, leaves 1,000 for the helper's words."""
    wrapped = page.count("\n") * len("\n" + PREFIX) + len(page) - page.count("\n") + 200
    wrapped_bytes = bytes_of(page) + (page.count("\n") + 1) * bytes_of(PREFIX) + 200
    return (len(page) <= limits.field and bytes_of(page) <= limits.field_bytes
            and wrapped <= limits.total - 1000 and wrapped_bytes <= limits.total_bytes - 1000)


def pages(text, limits=AGENT):
    """The pages of a text: each fits one result, and ends at a line's end when a line ends in its second half."""
    rest = unwrapped_text(text)
    made = []
    while rest:
        low, high = 1, min(len(rest), limits.field)
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if page_fits(rest[:middle], limits) else (low, middle - 1)
        if low < len(rest):
            line_end = rest.rfind("\n", low // 2, low)
            low = line_end + 1 if line_end >= 0 else low
        made.append(rest[:low])
        rest = rest[low:]
    return made


def outside(result):
    """What of a result stands outside the marks, read line by line as strictly as a reader could.

    A line of a block without the prefix is outside; a block that is never closed, or a mark inside one, is an error.
    """
    kept, closing = [], None
    for line in lines_of(result):
        if closing is None:
            opened = re.fullmatch("%sDATA ([0-9a-f]{16}) [A-Za-z0-9_., -]+%s" % (OPEN_MARK, CLOSE_MARK), line)
            if opened:
                closing = "%sEND %s%s" % (OPEN_MARK, opened.group(1), CLOSE_MARK)
            else:
                kept.append(line)
        elif line == closing:
            closing = None
        elif not line.startswith(PREFIX):
            kept.append(line)
        elif OPEN_MARK in line or CLOSE_MARK in line:
            raise ValueError("a mark inside a block")
    if closing is not None:
        raise ValueError("a block is not closed")
    return "\n".join(kept)


def leaks(result, seeded):
    """Which of these seeded strings stand outside the marks of a result."""
    plain = outside(result)
    return [text for text in seeded if text in plain]
