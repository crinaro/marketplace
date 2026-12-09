"""The files a person put in the two input folders: listed before consent, read after it (design 4.1, 4.2, 4.4).

`listing` gives, for one folder, the name (NFC), size and SHA-256 of each file the walk lets through, the files it refuses with
a code each, the system leftovers counted apart, and a hash of the list. Nothing is decoded, parsed or returned but that: a
file is read once into memory to be hashed, and the bytes are dropped. `new_since` says what a consent covers. `read_consented`
opens a consented file as one in-memory copy, refuses it unless the copy has the consented digest, and only then decodes,
parses and runs the detector, counting the text once. `page` serves a fixed page of a read file: the file is hashed again
every time, and the pages come from a cache by digest, or are parsed once when the cache is empty (after a restart).

Every refusal here is a `Refusal` with its own code. Nothing here knows a folder's name or a plugin: the layout and the host's instruction
names come in as arguments.
"""

import hashlib
import json
from collections import namedtuple
from collections.abc import Mapping

from readiness import caps, cleantext, detect, folders, names, textread
from readiness.refusal import Refusal

AREAS = {"source": folders.SOURCES, "import": folders.IMPORTS}
SOURCE_AREA = "source"
IMPORT_FORMATS = ("json", "jsonl")
LIST_MARK = "readiness-list/1\n"
RAW_FILE = caps.CAPS["raw_file"][1]
CALL_SECONDS = caps.CAPS["call_seconds"][1]

Item = namedtuple("Item", "area name size sha256")
Refused = namedtuple("Refused", "area name code rule line")
Scan = namedtuple("Scan", "area items refused leftovers sha256")
Since = namedtuple("Since", "covered unread changed gone refused")
Parsed = namedtuple("Parsed", "format pages characters text_sha256 unread replaced reader old_reader")
Read = namedtuple("Read", "item format pages characters text_sha256 unread replaced reader old_reader")
Page = namedtuple("Page", "number of text")


class PageCache:
    """Parsed files by digest and extension, kept in memory only; a new one is what a restart leaves."""

    def __init__(self):
        self._parsed = {}

    def get(self, key):
        return self._parsed.get(key)

    def put(self, key, parsed):
        self._parsed[key] = parsed

    def __len__(self):
        return len(self._parsed)


def current(since):
    """Whether a consent still covers everything in the folders and nothing else has come, changed or gone."""
    return not (since.unread or since.changed or since.gone or since.refused)


# items and the list hash


def item_of(value):
    """An `Item` from one or from a mapping of its four fields, checked; anything else is refused."""
    if isinstance(value, Item):
        found = value
    elif isinstance(value, Mapping) and set(value) == set(Item._fields):
        found = Item(*(value[field] for field in Item._fields))
    else:
        raise Refusal("item_malformed")
    if (found.area not in AREAS or type(found.name) is not str or type(found.size) is not int or found.size < 0
            or type(found.sha256) is not str or len(found.sha256) != 64
            or any(char not in "0123456789abcdef" for char in found.sha256)):
        raise Refusal("item_malformed")
    return found


def list_hash(items):
    """The hash of a list of files, over area, name, size and digest of each, in a fixed order. Nothing else is in it."""
    rows = sorted(tuple(item_of(item)) for item in items)
    lines = [json.dumps(list(row)) for row in rows]
    return hashlib.sha256((LIST_MARK + "\n".join(lines)).encode("ascii")).hexdigest()


def item_body(item):
    """One file as a consent event holds it."""
    return dict(item_of(item)._asdict())


def consent_files(items):
    """The `files` of a consent event for these items, in name order."""
    return [item_body(item) for item in sorted(items, key=lambda each: (each.area, each.name))]


# listing


def extension(name):
    """The lower-case text after the last dot of a name, or an empty text."""
    return name.rpartition(".")[2].lower() if "." in name else ""


def format_problem(area, name):
    """The code a name is refused by in this area for its extension alone, or None."""
    kind = extension(name)
    if kind in textread.MACRO_ENABLED:
        return "macro_enabled"
    wanted = IMPORT_FORMATS if area == "import" else textread.TEXT_FORMATS + textread.OFFICE_FORMATS
    return None if kind in wanted else "unknown_format"


def _folder_of(area):
    if area not in AREAS:
        raise Refusal("unknown_area")
    return AREAS[area]


def _name_hit(shown):
    hits = detect.scan(shown)
    if not hits:
        return None
    return ("secret_found" if hits[0].kind == "secret" else "record_found"), hits[0].rule


def _clean_name(shown):
    try:
        return cleantext.clean(shown, names.NAME_LIMIT)
    except Refusal:
        return None


def _refused(area, shown, code):
    """A refused entry. A name that holds a secret or a record is not repeated; one that cannot be stored is not either."""
    found = _name_hit(shown)
    if found:
        return Refused(area, None, found[0], found[1], None)
    return Refused(area, _clean_name(shown), code, None, None)


def refused_entry(area, name, refusal):
    """A `Refused` for a `Refusal` raised while reading a file: its code, and the rule and line a detector hit gave."""
    base = _refused(area, names.shown(name), refusal.code)
    if base.rule:
        return base
    line = refusal.detail.get("line")
    rule = refusal.detail.get("rule")
    return base._replace(rule=rule if isinstance(rule, str) else None, line=line if isinstance(line, int) and line >= 1 else None)


def _name_code(area, shown):
    code = format_problem(area, shown)
    if code:
        return code
    return None if _clean_name(shown) else "name_not_clean"


def _open(layout, parts, budget):
    """One in-memory copy of a file, the clock ticking between pieces; over the cap is that cap's own code."""
    try:
        return layout.walk.open_regular(parts, budget.limits["raw_file"], tick=budget.tick)
    except Refusal as refusal:
        if refusal.code == "over_cap":
            raise Refusal(RAW_FILE, limit=budget.limits["raw_file"]) from None
        raise


def _hashed(layout, area, folder, entry, budget):
    """The `Item` of one entry, or its `Refused`. A cap on the whole call or on all the files ends the listing."""
    budget.begin_file()
    try:
        budget.add_file(entry.status.st_size)
    except Refusal as refusal:
        if refusal.code != RAW_FILE:
            raise
        return _refused(area, entry.shown, refusal.code)
    try:
        copy = _open(layout, layout.parts(folder, entry.raw), budget)
    except Refusal as refusal:
        if refusal.code == CALL_SECONDS:
            raise
        return _refused(area, entry.shown, refusal.code)
    if len(copy.data) != entry.status.st_size:
        return _refused(area, entry.shown, "moved_while_reading")
    return Item(area, entry.shown, len(copy.data), hashlib.sha256(copy.data).hexdigest())


def listing(layout, area, budget, host_names=names.HOST_NAMES):
    """The `Scan` of one input folder: files that may be read, files refused with a code, leftovers, and the list's hash.

    Raises when the folder cannot be walked, when there are more files than the cap or more bytes than the cap in all, or
    when the call's time is gone. A file over its own caps or time is refused alone.
    """
    folder = _folder_of(area)
    found = layout.walk.list_folder(layout.parts(folder), host_names)
    refused = [_refused(area, shown, code) for shown, code in found.refused]
    items = []
    for entry in found.entries:
        code = _name_code(area, entry.shown)
        if code or _name_hit(entry.shown):
            refused.append(_refused(area, entry.shown, code or "secret_found"))
            continue
        made = _hashed(layout, area, folder, entry, budget)
        (items if isinstance(made, Item) else refused).append(made)
    items.sort(key=lambda each: each.name)
    refused.sort(key=lambda each: (each.name or "", each.code))
    return Scan(area, items, refused, found.leftovers, list_hash(items))


def new_since(scans, consented):
    """What a consent covers of one listing or several: covered, unread, changed, gone, and refused now.

    `consented` is the consent's files, as items or as mappings. A file is unread when no consent names it, changed when its
    size or digest is not the consented one, gone when it is not in the folder, refused when the listing now refuses it.
    Only the areas that were listed are compared.
    """
    scans = [scans] if isinstance(scans, Scan) else list(scans)
    areas = {scan.area for scan in scans}
    named = {(item.area, item.name): item for item in (item_of(each) for each in consented) if item.area in areas}
    covered, unread, changed, seen = [], [], [], set()
    for scan in scans:
        for item in scan.items:
            seen.add((item.area, item.name))
            was = named.get((item.area, item.name))
            if was is None:
                unread.append(item)
            elif (was.size, was.sha256) == (item.size, item.sha256):
                covered.append(item)
            else:
                changed.append(item)
    refused = [each for scan in scans for each in scan.refused if (each.area, each.name) in named]
    stopped = {(each.area, each.name) for each in refused}
    gone = [item for key, item in sorted(named.items()) if key not in seen and key not in stopped]
    return Since(covered, unread, changed, gone, refused)


# reading


def _raw_name(layout, item, host_names):
    """The name on disk of a consented file: the one entry whose NFC form is the consented name."""
    names.check(item.name, host_names)
    code = format_problem(item.area, item.name)
    if code:
        raise Refusal(code, name=names.shown(item.name))
    found = _name_hit(item.name)
    if found:
        raise Refusal(found[0], rule=found[1], line=detect.NAME_LINE)
    kept = [raw for raw in layout.walk.list_names(layout.parts(_folder_of(item.area))) if not names.is_leftover(raw)]
    same = [raw for raw in kept if names.nfc(raw) == item.name]
    if not same:
        raise Refusal("missing", name=names.shown(item.name))
    if len(same) > 1 or same[0] in names.collisions(kept):
        raise Refusal("name_collision", name=names.shown(item.name))
    return same[0]


def copy_consented(layout, entry, budget, host_names=names.HOST_NAMES):
    """The bytes of a consented file, from one in-memory copy that has the consented size and digest, else a refusal.

    Nothing is decoded here. This is what a reader of imports uses; `read_consented` and `page` go through it.
    """
    item = item_of(entry)
    raw = _raw_name(layout, item, host_names)
    copy = _open(layout, layout.parts(_folder_of(item.area), raw), budget)
    if len(copy.data) != item.size or hashlib.sha256(copy.data).hexdigest() != item.sha256:
        raise Refusal("changed_since_consent", name=names.shown(item.name))
    return copy.data


def _parse(name, data, budget, expat_version):
    reading = textread.read(name, data, budget, expat_version)
    detect.refuse_hits(detect.scan_source(name, reading.scan_text, reading.excluded), names.shown(name))
    if not reading.pages:
        raise Refusal("no_text", name=names.shown(name))
    reader = ".".join(str(part) for part in reading.expat) if reading.expat else None
    return Parsed(reading.format, reading.pages, len(reading.text), hashlib.sha256(reading.text.encode("utf-8")).hexdigest(),
                  dict(reading.unread), reading.invisible, reader, reading.old_reader)


def _parsed(layout, entry, budget, cache, expat_version, host_names):
    """(item, parsed) of a consented source: its bytes checked against the digest first, parsed once per digest."""
    item = item_of(entry)
    if item.area != SOURCE_AREA:
        raise Refusal("not_a_source", name=names.shown(item.name))
    budget.begin_file()
    data = copy_consented(layout, item, budget, host_names)
    key = (item.sha256, extension(item.name))
    parsed = cache.get(key)
    if parsed is None:
        parsed = _parse(item.name, data, budget, expat_version)
        cache.put(key, parsed)
    return item, parsed


def read_consented(layout, entry, budget, cache, expat_version=None, host_names=names.HOST_NAMES):
    """The `Read` of a consented source, its characters counted once toward the total given to agents.

    Order: one in-memory copy, its digest against the consent's, then decode, parse, detector, and only then the count. A
    file that is refused leaves the total as it was.
    """
    item, parsed = _parsed(layout, entry, budget, cache, expat_version, host_names)
    budget.add_text(parsed.characters)
    return Read(item, *parsed)


def page(layout, entry, number, cache, budget, expat_version=None, text_sha256=None, host_names=names.HOST_NAMES):
    """One fixed page of a consented source. The file is hashed again; the pages come from the cache, or are parsed once.

    With `text_sha256` (the stored source's), a text that differs is refused: a reader that changed since. Nothing is counted.
    """
    if type(number) is not int or number < 1:
        raise Refusal("no_such_page")
    _, parsed = _parsed(layout, entry, budget, cache, expat_version, host_names)
    if text_sha256 is not None and parsed.text_sha256 != text_sha256:
        raise Refusal("text_changed")
    if number > len(parsed.pages):
        raise Refusal("no_such_page", pages=len(parsed.pages))
    return Page(number, len(parsed.pages), parsed.pages[number - 1])


# event bodies


def source_body(read, source_id):
    """The body of a `source` event for a file read, with the ID the store gave it."""
    return {
        "id": source_id, "kind": "file", "name": read.item.name, "sha256": read.item.sha256, "size": read.item.size,
        "format": read.format, "pages": len(read.pages), "characters": read.characters, "text_sha256": read.text_sha256,
        "unread": [{"what": what, "count": count} for what, count in sorted(read.unread.items())],
        "replaced": read.replaced, "reader": read.reader, "old_reader": read.old_reader, "import_id": None, "record": None}


def refused_body(refused):
    """The body of a `source_refused` event for one `Refused`."""
    return dict(refused._asdict())
