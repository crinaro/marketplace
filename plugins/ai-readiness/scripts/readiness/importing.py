"""Reading another readiness plugin's summary or store (design 7.5, 5.5; RDC-23).

Pure functions over the bytes the walk returned; no name, path or link found inside them is ever opened. The limits on
size, depth and length of a number are applied to the characters before anything is parsed, because parsing is what they
protect. Each refusal has its own code. What is taken in becomes sources of kind imported, dated by the file's own claim,
and an imported source never carries more than a statement, whatever it says of itself.
"""

import datetime
import itertools
import json
import re
from collections import namedtuple

from readiness import citations, schema, summary
from readiness.refusal import Refusal

MAX_BYTES = 5000000
MAX_DEPTH = 12
MAX_DIGITS = 30
MAX_RECORDS = 20000
MAX_AGE_DAYS = 90
FORMAT = "json"

ANY_STRING = re.compile('"[^"]*"')
NOT_A_BRACKET = re.compile("[^][{}]+")
INSIDE_A_NUMBER = re.compile("[.eE+-]+")
DIGITS = re.compile("[0-9]+")
BLANK = " \t\r\n"
STEP = {"[": 1, "{": 1, "]": -1, "}": -1}

# What a file claims of itself. `unit` and `systems` are a summary's; a store has neither.
Header = namedtuple("Header", "schema version plugin plugin_version date unit systems")
# One record as a source: its line in the file, what it is, its text.
Record = namedtuple("Record", "number what text")
# A file read: its header, its records, and how many of each other type were left out.
Imported = namedtuple("Imported", "header records dropped")


def text_of(data):
    """The text of a file inside the size limit: strict UTF-8, a byte-order mark left off."""
    if len(data) > MAX_BYTES:
        raise Refusal("import_too_big", limit=MAX_BYTES, size=len(data))
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refusal("import_not_utf8")


def check_limits(text):
    """The depth and the length of every number, counted on the characters in a few passes, before any parsing.

    Escapes are taken out first, then every string. A backslash outside a string stops the parser where it stands, and a
    refused line ends the whole reading, so nothing the parser would reach is missed.
    """
    bare = ANY_STRING.sub('""', text.replace("\\\\", "").replace('\\"', ""))
    depth = max(itertools.accumulate(map(STEP.get, NOT_A_BRACKET.sub("", bare))), default=0)
    if depth > MAX_DEPTH:
        raise Refusal("import_too_deep", limit=MAX_DEPTH, depth=depth)
    digits = max(map(len, DIGITS.findall(INSIDE_A_NUMBER.sub("", bare))), default=0)
    if digits > MAX_DIGITS:
        raise Refusal("import_number_too_long", limit=MAX_DIGITS, digits=digits)


def _no_repeats(pairs):
    made = dict(pairs)
    if len(made) != len(pairs):
        raise Refusal("import_repeated_key")
    return made


def _no_constant(_name):
    raise Refusal("import_not_a_number")


def _value(text, line):
    """The first JSON value of a text, and where it ends."""
    decoder = json.JSONDecoder(object_pairs_hook=_no_repeats, parse_constant=_no_constant)
    try:
        return decoder.raw_decode(text, len(text) - len(text.lstrip(BLANK)))
    except Refusal as refusal:
        raise Refusal(refusal.code, line=line)
    except (ValueError, RecursionError):
        raise Refusal("import_not_json", line=line)


def _first(data):
    """The first object of a file, the file's text, and where that object ends."""
    text = text_of(data)
    check_limits(text)
    value, end = _value(text, 1)
    if type(value) is not dict:
        raise Refusal("import_not_an_object", line=1)
    return value, text, end


def _rest(text, end):
    """The objects after the first, one a line, each with its line."""
    line = text.count("\n", 0, end) + 1
    after = text[end:].split("\n")
    if after[0].strip(BLANK):
        raise Refusal("import_not_json", line=line)
    rows = after[1:] if after[-1].strip(BLANK) else after[1:-1]
    if len(rows) > MAX_RECORDS:
        raise Refusal("import_too_many_records", limit=MAX_RECORDS, count=len(rows))
    for number, row in enumerate(rows, line + 1):
        value, row_end = _value(row, number)
        if row[row_end:].strip(BLANK):
            raise Refusal("import_not_json", line=number)
        if type(value) is not dict:
            raise Refusal("import_not_an_object", line=number)
        yield number, value


def _failed(refusal, line):
    """A refusal of a strict parser of ours, under this module's own code."""
    if refusal.code.startswith("import_"):
        return refusal
    if refusal.code == "version_not_read":
        return Refusal("import_unknown_version", **refusal.detail)
    where = {"where": refusal.detail["where"]} if "where" in refusal.detail else {}
    return Refusal("import_fails_schema", why=refusal.code, line=line, **where)


def _header(first, own_plugin):
    """A file's header from its first object, and that object checked: a store's header line, or a whole summary."""
    name = first.get("schema")
    try:
        if name == schema.STORE_SCHEMA:
            made = schema.parse_header(first)
            header = Header(name, made["version"], made["plugin"], made["plugin_version"], made["created"][:10], None,
                            [])
        elif name == schema.SUMMARY_SCHEMA:
            made = summary.check(first)
            header = Header(name, made["version"], made["plugin"], made["plugin_version"], made["date"], made["unit"],
                            made["systems"])
        else:
            raise Refusal("import_unknown_schema")
    except Refusal as refusal:
        raise _failed(refusal, 1)
    if header.plugin == own_plugin:
        raise Refusal("import_not_another_plugin")
    return header, made


def check_age(date, today):
    """The file's own date against today, both as days: not ahead, and at most ninety days back."""
    age = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(date)).days
    if age < 0:
        raise Refusal("import_in_future", date=date)
    if age > MAX_AGE_DAYS:
        raise Refusal("import_too_old", date=date, limit=MAX_AGE_DAYS, days=age)


def read_header(data, own_plugin, today):
    """What the person's prompt shows: the file's own claims, with no record of a store parsed."""
    header, _made = _header(_first(data)[0], own_plugin)
    check_age(header.date, today)
    return header


def read(data, own_plugin, today, same_organization, detector):
    """A file taken in whole, or refused whole.

    `same_organization` is the person's yes, no or not_known. `detector(text)` gives the code of what it found, or None;
    it is run over the file's characters and over the texts made of it, since an escape can hide a text from the first.
    """
    if same_organization == "no":
        raise Refusal("import_other_organization")
    first, text, end = _first(data)
    header, made = _header(first, own_plugin)
    check_age(header.date, today)
    if header.schema == schema.STORE_SCHEMA:
        records, dropped = _store_records(header, first, _rest(text, end), own_plugin)
    elif text[end:].strip(BLANK):
        raise Refusal("import_not_json", line=text.count("\n", 0, end) + 1)
    else:
        records, dropped = [Record(1, "summary", "\n".join(summary.lines(made)))], {}
    for given in (text, "\n".join(record.text for record in records)):
        hit = detector(given)
        if hit is not None:
            raise Refusal("import_detector_hit", rule=hit)
    return Imported(header, records, dropped)


def _store_records(header, first, numbered, own_plugin):
    """A store's records by the projection: the kept ones as texts, the others counted."""
    kept_lines, at = [], [1]

    def values():
        for number, value in numbered:
            at[0] = number
            if value.get("type") in schema.PROJECTED:
                kept_lines.append(number)
            yield value

    try:
        kept, dropped = schema.project(first, values(), own_plugin)
    except Refusal as refusal:
        raise _failed(refusal, at[0])
    return [Record(number, event["type"], _event_text(header, event))
            for number, event in zip(kept_lines, kept)], dropped


def _event_text(header, event):
    body = event["body"]
    lines = ["A record from %s %s, dated %s by its file." % (header.plugin, header.plugin_version, header.date)]
    if event["type"] == "answer":
        about = body["about"]
        lines += ["answer to: " + (body["question"] or body["need"]), "asked: " + about["per"]]
        lines += ["about: " + name for name in [about["subject"]] + about["labels"] if name]
        lines += ["role: " + body["role"], "date: " + body["date"], "state: " + body["state"]]
        lines += [body["text"]] if body["text"] else []
    elif event["type"] == "question":
        lines += ["question: " + name for name in (body["id"], body["question"]) if name]
        lines += [body["text"]] if body["text"] else []
        lines += ["order: " + name for name in body["order"] or []] + ["about: " + name for name in body["pair"] or []]
    else:
        lines += ["source read there: " + body["name"], "kind: " + body["kind"], "pages: %d" % body["pages"]]
    return "\n".join(lines)


def import_body(import_id, name, sha256, size, imported, same_organization):
    """The body of the `import` event."""
    header = imported.header
    return {"id": import_id, "name": name, "sha256": sha256, "size": size, "plugin": header.plugin,
            "plugin_version": header.plugin_version, "schema": header.schema, "version": header.version,
            "date": header.date, "unit": header.unit, "systems": header.systems, "records": len(imported.records),
            "dropped": sum(imported.dropped.values()), "same_organization": same_organization}


def source_of(record, source_id, import_id, name, header):
    """One record as a source: (the body of its `source` event, the source a rule sees)."""
    pages = citations.page_texts(record.text)
    digest = citations.digest(record.text)
    body = {"id": source_id, "kind": citations.IMPORTED, "name": name, "sha256": digest,
            "size": len(record.text.encode("utf-8")), "format": FORMAT, "pages": len(pages),
            "characters": len(record.text), "text_sha256": digest, "unread": [], "replaced": 0, "reader": None,
            "old_reader": False, "import_id": import_id, "record": record.number}
    return body, citations.Source(source_id, citations.IMPORTED, citations.IMPORTED, header.date, tuple(pages))
