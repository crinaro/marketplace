"""The package of a .docx or .xlsx file: its part types, its relationships, and every part that is not read (design 4.3 item 3).

`read_office` checks the archive and the declared types, gives the main part to its reader, and then goes over the rest of the
package: each kind of content agents do not get is counted by name, and its text goes to the detector only. Not seen at all:
text hidden by color, size or a number format, text inside images and inside embedded binary files.
"""

import posixpath

from readiness import docxread, xlsxread, xmlguard, zipguard
from readiness.office import CONTENT_TYPES, Collected, NAMESPACES, RELATIONSHIP_KINDS
from readiness.refusal import Refusal

TYPES_PART = "[Content_Types].xml"
MAIN_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
}
READERS = {"docx": docxread.read, "xlsx": xlsxread.read}


class _Types:
    """The content types part."""

    def __init__(self):
        self.by_extension = {}
        self.by_part = {}

    def start(self, name, attributes):
        kind = attributes.get("ContentType", "").strip().lower()
        if name == "ct:Default":
            self.by_extension[attributes.get("Extension", "").lower()] = kind
        elif name == "ct:Override":
            self.by_part[attributes.get("PartName", "").lstrip("/").casefold()] = kind

    def end(self, name):
        pass

    def text(self, data):
        pass


class _Relationships:
    """One relationships part: (id, last word of the type, target, is external)."""

    def __init__(self):
        self.rows = []

    def start(self, name, attributes):
        if name == "rel:Relationship":
            kind = attributes.get("Type", "").rstrip("/").rpartition("/")[2]
            self.rows.append((attributes.get("Id", ""), kind, attributes.get("Target", ""),
                              attributes.get("TargetMode", "Internal").lower() == "external"))

    def end(self, name):
        pass

    def text(self, data):
        pass


class Package:
    """The checked archive with its content types and relationships."""

    def __init__(self, data, budget):
        self.budget = budget
        self.archive = zipguard.Archive(data, budget)
        self.done = set()
        self._types = _Types()
        self._rows = {}
        types = self.archive.find(TYPES_PART)
        if types is None:
            raise Refusal("office_malformed")
        self.parse(types, self._types)

    def parse(self, name, handler):
        """Read one part with a handler, once the checks before the parser pass."""
        self.done.add(name)
        xmlguard.parse(self.archive.read(name), handler, self.budget, NAMESPACES)

    def content_type(self, name):
        """The declared type of a part, or an empty string."""
        known = self._types.by_part.get(name.casefold())
        if known is None:
            known = self._types.by_extension.get(posixpath.splitext(name)[1][1:].lower(), "")
        return known

    def relationships(self, name):
        """The rows of a part's relationships, `""` for the package's own."""
        if name not in self._rows:
            folder, base = posixpath.split(name)
            part = self.archive.find(posixpath.join(folder, "_rels", base + ".rels"))
            handler = _Relationships()
            if part is not None:
                self.parse(part, handler)
            self._rows[name] = handler.rows
        return self._rows[name]

    def target(self, name, where):
        """The stored name of a relationship's part, or None when the package has no such part."""
        joined = posixpath.normpath(where if where.startswith("/") else posixpath.join("/" + posixpath.dirname(name), where))
        return self.archive.find(joined.lstrip("/"))

    def all_relationships(self):
        """(part, rows) for every relationships part in the package."""
        for part in self.archive.names():
            folder, base = posixpath.split(part)
            if base.endswith(".rels") and posixpath.basename(folder) == "_rels":
                name = posixpath.join(posixpath.dirname(folder), base[:-5])
                yield name, self.relationships(name)


class _Loose:
    """A part that is not read: its text and its attribute values, for the detector, and how many items of a kind it has."""

    def __init__(self, collected, item=None):
        self._collected = collected
        self._item = item
        self.items = 0
        self.words = False
        self._held = False

    def start(self, name, attributes):
        local = name.rpartition(":")[2]
        if self._item is not None and local in self._item:
            self.items += 1
        for key, value in attributes.items():
            if value:
                self._collected.skip(key.rpartition(":")[2] + '="' + value + '"\n')

    def end(self, name):
        local = name.rpartition(":")[2]
        if local in ("p", "si", "comment", "threadedComment") or (self._held and local != "t"):
            self._collected.skip("\n")
        self._held = False

    def text(self, data):
        self._held = True
        self.words = self.words or bool(data.strip())
        self._collected.skip(data)


def read_office(kind, data, budget):
    """(text, text of what is not read, counts of what is not read) for the bytes of one .docx or .xlsx file."""
    package = Package(data, budget)
    _refuse_macros(package)
    main = _main_part(package, MAIN_TYPES[kind])
    collected = Collected(budget)
    READERS[kind](package, main, collected)
    _external(package, collected)
    _others(package, collected)
    return collected.result()


def _refuse_macros(package):
    for part in package.archive.names():
        kind = package.content_type(part)
        if "macroenabled" in kind or "vbaproject" in kind or "macrosheet" in kind or part.lower().endswith("vbaproject.bin"):
            raise Refusal("macro_enabled")


def _main_part(package, wanted):
    for _, kind, where, external in package.relationships(""):
        if kind == "officeDocument" and not external:
            part = package.target("", where)
            if part is None:
                raise Refusal("office_malformed")
            if package.content_type(part) != wanted:
                raise Refusal("format_mismatch")
            return part
    raise Refusal("office_malformed")


def _external(package, collected):
    for _, rows in package.all_relationships():
        for _, _, where, external in rows:
            if external:
                collected.count("external_relationships")
                collected.skip(where + "\n")


def _kind_of(package, part, by_relationship):
    if part in by_relationship:
        return by_relationship[part]
    declared = package.content_type(part)
    for words, kind in CONTENT_TYPES:
        if words in declared:
            return kind
    if declared.endswith(("+xml", "/xml")):
        return "custom_xml" if part.lower().startswith("customxml/") else "other_parts"
    return "embedded_objects"


def _others(package, collected):
    """Count and scan every part no reader took; a part that cannot pass the checks refuses the file."""
    by_relationship = {}
    for name, rows in package.all_relationships():
        for _, kind, where, external in rows:
            if kind in RELATIONSHIP_KINDS and not external:
                by_relationship[package.target(name, where)] = RELATIONSHIP_KINDS[kind]
    for part in package.archive.names():
        if part in package.done:
            continue
        kind = _kind_of(package, part, by_relationship)
        if kind == "machinery":
            continue
        declared = package.content_type(part)
        if kind in ("images", "embedded_objects"):
            collected.count(kind)
        elif kind == "alternate_chunks":
            collected.count(kind)
            _scan_raw(package, part, collected)
        elif "vmldrawing" in declared:
            _vml(package, part, collected)
        else:
            _loose(package, part, kind, collected)


def _loose(package, part, kind, collected):
    items = {"comments": ("comment", "threadedComment")}.get(kind)
    handler = _Loose(collected, items)
    package.parse(part, handler)
    collected.skip("\n")
    if kind == "silent":
        return
    if items:
        collected.count(kind, handler.items)
    elif kind != "drawing_text" or handler.words:
        collected.count(kind)


def _vml(package, part, collected):
    """An old drawing part, often not well formed: held to the checks before a parser, then scanned with no parser."""
    package.done.add(part)
    collected.skip(xmlguard.checked(package.archive.read(part), package.budget).decode("utf-8") + "\n")


def _scan_raw(package, part, collected):
    """A chunk of another format: scanned as text where it is text. One that is itself an archive is only counted."""
    package.done.add(part)
    data = package.archive.read(part)
    if not data.startswith(zipguard.LOCAL):
        collected.skip(data.decode("utf-8", "replace") + "\n")
