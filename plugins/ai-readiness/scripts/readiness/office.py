"""What the two Office readers share: namespaces, the kinds that are not read, and the collector (design 4.3 item 3)."""

from readiness.refusal import Refusal

NAMESPACES = {
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main": "w",
    "http://purl.oclc.org/ooxml/wordprocessingml/main": "w",
    "http://schemas.openxmlformats.org/spreadsheetml/2006/main": "s",
    "http://purl.oclc.org/ooxml/spreadsheetml/main": "s",
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships": "r",
    "http://purl.oclc.org/ooxml/officeDocument/relationships": "r",
    "http://schemas.openxmlformats.org/officeDocument/2006/math": "m",
    "http://purl.oclc.org/ooxml/officeDocument/math": "m",
    "http://schemas.openxmlformats.org/markup-compatibility/2006": "mc",
    "http://schemas.openxmlformats.org/drawingml/2006/main": "a",
    "http://purl.oclc.org/ooxml/drawingml/main": "a",
    "http://schemas.openxmlformats.org/package/2006/relationships": "rel",
    "http://schemas.openxmlformats.org/package/2006/content-types": "ct",
}
UNREAD_KINDS = (
    "alternate_chunks", "alternate_content", "charts", "comments", "connections", "custom_xml", "drawing_text",
    "embedded_objects", "external_relationships", "field_codes", "formula_text", "hidden_columns", "hidden_rows",
    "hidden_sheets", "hidden_text", "images", "other_parts", "other_text", "phonetic_text", "pivot_data", "properties",
    "reusable_blocks", "tracked_deletions", "tracked_insertions", "unused_strings",
)
RELATIONSHIP_KINDS = {"aFChunk": "alternate_chunks", "glossaryDocument": "reusable_blocks"}
CONTENT_TYPES = (
    ("relationships+xml", "machinery"),
    ("printersettings", "machinery"),
    ("obfuscatedfont", "machinery"),
    ("font", "machinery"),
    ("theme", "machinery"),
    ("customxmlproperties", "machinery"),
    ("diagramlayout", "machinery"),
    ("diagramstyle", "machinery"),
    ("diagramcolors", "machinery"),
    ("styles", "machinery"),
    ("chartstyle", "machinery"),
    ("chartcolorstyle", "machinery"),
    ("numbering+xml", "machinery"),
    ("calcchain", "machinery"),
    ("websettings", "machinery"),
    ("commentsextended", "machinery"),
    ("commentsids", "machinery"),
    ("commentsextensible", "machinery"),
    ("sheetmetadata", "machinery"),
    ("comments", "comments"),
    ("person+xml", "silent"),
    ("people+xml", "silent"),
    ("settings+xml", "silent"),
    ("pivot", "pivot_data"),
    ("connections+xml", "connections"),
    ("querytable", "connections"),
    ("table+xml", "silent"),
    ("properties+xml", "properties"),
    ("glossary", "reusable_blocks"),
    ("chart+xml", "charts"),
    ("chartsheet", "charts"),
    ("chartex+xml", "charts"),
    ("chartshapes", "drawing_text"),
    ("vmldrawing", "drawing_text"),
    ("drawing+xml", "drawing_text"),
    ("diagram", "drawing_text"),
    ("externallink", "external_relationships"),
    ("oleobject", "embedded_objects"),
    ("activex", "embedded_objects"),
    ("image/", "images"),
)


class Collected:
    """The text agents get, the text only the detector gets, and the counts of what is not read."""

    def __init__(self, budget):
        self._budget = budget
        self._read = []
        self._unread = []
        self._counts = {}

    def take(self, text):
        """Add to what agents read."""
        self._budget.add_scanned(len(text))
        self._read.append(text)

    def skip(self, text):
        """Add to what only the detector runs over."""
        self._budget.add_scanned(len(text))
        self._unread.append(text)

    def count(self, kind, number=1):
        """Count something that is not read, under one of the closed set of names."""
        if kind not in UNREAD_KINDS:
            raise ValueError("no such kind: " + kind)
        if number:
            self._counts[kind] = self._counts.get(kind, 0) + number

    def result(self):
        """(text, unread text, counts by name in name order)."""
        return "".join(self._read), "".join(self._unread), {kind: self._counts[kind] for kind in sorted(self._counts)}


def is_on(value):
    """An on/off attribute: absent means on."""
    if value is None:
        return True
    return value.strip().lower() not in ("0", "false", "off", "none")


def number(value, most):
    """A count or an index of a part, refused when it is not one."""
    text = (value or "").strip()
    if not text.isascii() or not text.isdigit() or len(text) > 9 or int(text) > most:
        raise Refusal("office_malformed")
    return int(text)
