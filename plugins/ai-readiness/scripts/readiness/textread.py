"""Bytes of one chosen file, read to text and pages (design 4.2, 4.3). Nothing here touches a disk.

The format is settled by the extension and by the content, and both must agree. Text formats are strict UTF-8, with a
byte-order mark accepted and dropped. JSON is parsed only to refuse what is not JSON, after its depth and its digits have been
counted on the text.
"""

import json
import re
from xml.parsers import expat

from readiness import ooxml, pagetext
from readiness.refusal import Refusal

TEXT_FORMATS = ("txt", "md", "csv", "json")
OFFICE_FORMATS = ("docx", "xlsx")
MACRO_ENABLED = ("docm", "dotm", "xlsm", "xltm", "xlam")
ARCHIVE_START = b"PK\x03\x04"
OTHER_STARTS = (
    b"PK\x03\x04", b"PK\x05\x06", b"%PDF-", b"\xd0\xcf\x11\xe0", b"{\\rtf", b"\x1f\x8b", b"\x89PNG", b"\xff\xd8\xff",
    b"GIF8", b"BZh", b"7z\xbc\xaf", b"Rar!", b"\x7fELF", b"MZ\x90", b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe", b"bplist00",
    b"SQLite format 3", b"\xfd7zXZ", b"OggS", b"RIFF", b"%!PS",
)
JSON_TOKEN = re.compile(r'\\.|["\[\]{}]|[0-9]+', re.DOTALL)
TICK_EVERY = 100000
READER_FLOOR = (2, 7, 2)


class Reading:
    """One file as read: what agents get, what only the detector gets, and what was not read.

    `text` and `pages` hold no invisible character; `invisible` counts those replaced. `scan_text` is the text as decoded and
    `excluded` the text of the parts not read; the detector runs over both. `unread` counts those parts by name. `expat` is
    the XML reader's version where one was used, and `old_reader` is true below 2.7.2 (D-13).
    """

    __slots__ = ("format", "text", "pages", "invisible", "scan_text", "excluded", "unread", "expat", "old_reader")


def format_of(name, data):
    """The format a file has by its extension and by its content, or a refusal when they differ or neither is known."""
    extension = name.rpartition(".")[2].lower() if "." in name else ""
    if extension in MACRO_ENABLED:
        raise Refusal("macro_enabled")
    if extension not in TEXT_FORMATS + OFFICE_FORMATS:
        raise Refusal("unknown_format")
    if extension in OFFICE_FORMATS:
        if not data.startswith(ARCHIVE_START):
            raise Refusal("format_mismatch")
    elif data.startswith(OTHER_STARTS):
        raise Refusal("format_mismatch")
    return extension


def read(name, data, budget, expat_version=None):
    """The `Reading` of one file's bytes, or a refusal. The caller runs the detector before any of it is shown."""
    budget.begin_file()
    budget.check("raw_file", len(data))
    reading = Reading()
    reading.format = format_of(name, data)
    reading.excluded, reading.unread, reading.expat, reading.old_reader = "", {}, None, False
    if reading.format in OFFICE_FORMATS:
        reading.expat = tuple(expat_version or expat.version_info)
        reading.old_reader = reading.expat < READER_FLOOR
        reading.scan_text, reading.excluded, reading.unread = ooxml.read_office(reading.format, data, budget)
    else:
        reading.scan_text = decode(data)
        budget.add_scanned(len(reading.scan_text))
        if reading.format == "json":
            check_json(reading.scan_text, budget)
    budget.tick()
    budget.check("source_chars", len(reading.scan_text))
    reading.text, reading.invisible = pagetext.visible(reading.scan_text)
    budget.check("source_chars", len(reading.text))
    reading.pages = pagetext.pages(reading.text, budget.limits)
    budget.tick()
    return reading


def decode(data):
    """Strict UTF-8, one leading mark dropped. Anything else is one refusal, `not_utf8`, whose words are 'save as UTF-8'."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data:
        raise Refusal("not_utf8")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise Refusal("not_utf8") from None
    return text[1:] if text.startswith("\ufeff") else text


def check_json(text, budget):
    """Refuse text that is not JSON. Depth and digits are counted before the parser runs; the value is thrown away."""
    depth, quoted = 0, False
    for count, found in enumerate(JSON_TOKEN.finditer(text)):
        token = found.group()
        if count % TICK_EVERY == 0:
            budget.tick()
        if token == '"':
            quoted = not quoted
        elif quoted:
            continue
        elif token in ("[", "{"):
            depth += 1
            budget.check("json_depth", depth)
        elif token in ("]", "}"):
            depth -= 1
        elif token[0] != "\\":
            budget.check("json_digits", len(token))
    try:
        json.loads(text, object_pairs_hook=_single_keys, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise Refusal("not_json") from None


def _single_keys(pairs):
    made = dict(pairs)
    if len(made) != len(pairs):
        raise Refusal("json_duplicate_key")
    return made


def _no_constant(_):
    raise Refusal("json_not_a_number")
