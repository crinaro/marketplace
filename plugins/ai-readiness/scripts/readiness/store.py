"""The store of one run: a header line, then one event a line, each forced to disk (design 5.5; outside changes, 3.1).

`Store.append` is the only way anything is recorded. Before each write it asks, in this order: is the lock still ours, does
the file still have the size and the last line we left, is our ignore file there. Every line carries the SHA-256 of the line
before it, without its line feed, so a torn or edited line is named and the store is not opened. The last line has nothing
after it, and no link says who made a file. State is a fold of `Store.events`, made elsewhere. Nothing in a store is ever
opened as a path.
"""

import datetime
import hashlib
import os
import re
from collections import namedtuple

from readiness import cleantext, folders, names, schema, walk
from readiness.refusal import Refusal

PREFIX = "run-"
STORE_NAME = re.compile(r"^run-([1-9][0-9]{0,5})\.jsonl\Z")
MAX_RUN = 999999
MAX_STORE_BYTES = 64 << 20

Facts = namedtuple("Facts", "plugin_version grants_sha256 questions_version questions_sha256")
Parsed = namedtuple("Parsed", "header events last size identity")
Sibling = namedtuple("Sibling", "header events dropped")
Origin = namedtuple("Origin", "name elsewhere same_path same_identity")


# names and small values


def run_id(number):
    return PREFIX + str(number)


def store_name(number):
    return run_id(number) + ".jsonl"


def moment(when):
    """An aware time as it is stored: UTC, whole seconds."""
    if when.tzinfo is None:
        raise ValueError("a time without its zone")
    return when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def identity_text(identity):
    return "%d:%d" % tuple(identity)


def digest(line):
    """What the next line's `prev` holds: the SHA-256 of a line without its line feed."""
    return hashlib.sha256(line).hexdigest()


def by_caller(caller, token=None):
    """The `by` of an event a signed caller made."""
    agent = caller.kind == "agent"
    return {"caller": caller.kind, "agent": caller.agent if agent else None,
            "agent_id": caller.agent_id if agent else None, "token": token, "tool_use_id": caller.tool_use_id}


def shown_path(path):
    """A path as it is stored, for a person to read and never opened: NFC, each refused character a question mark."""
    return cleantext.BAD_CHARACTER.sub("?", names.nfc(path))[:schema.PATH.limit]


def project_record(layout):
    """The header's `project`: the project folder's name, path and identity."""
    name = shown_path(names.shown(os.path.basename(layout.project)))
    return {"name": name if name.strip() else "?", "path": shown_path(layout.project),
            "identity": identity_text(walk.identity(layout.walk.status(())))}


# the runs of a folder


def runs(layout):
    """The run numbers in the evidence folder; a `run-*` name of any other form is refused by name."""
    found = []
    for name in layout.walk.list_names(layout.parts(folders.EVIDENCE)):
        if not names.fold(name).startswith(PREFIX):
            continue
        match = STORE_NAME.match(name)
        if not match:
            raise Refusal("conflict_copy", name=names.shown(name))
        found.append(int(match.group(1)))
    return sorted(found)


def next_run(layout):
    """The number the next run gets."""
    number = (runs(layout) or [0])[-1] + 1
    if number > MAX_RUN:
        raise Refusal("too_many_runs", limit=MAX_RUN)
    return number


def store_is_ours(layout):
    """Whether the newest store is ours and sound from its first line to its last: what `folders.prepare` asks."""
    try:
        found = runs(layout)
        return bool(found) and bool(read_run(layout, found[-1]))
    except Refusal:
        return False


# reading


def _lines(data):
    if not data:
        raise Refusal("store_empty")
    if not data.endswith(b"\n"):
        raise Refusal("store_torn", line=data.count(b"\n") + 1)
    return data[:-1].split(b"\n")


def _named(line, call, *args):
    """A call whose refusal names the line."""
    try:
        return call(*args)
    except Refusal as refusal:
        raise Refusal(refusal.code, **dict(refusal.detail, line=line)) from None


def _chain(lines, parse_one):
    """Every event line: its place and its link checked, then parsed. A wrong link names the line it should match."""
    made = []
    for seq in range(1, len(lines)):
        record = _named(seq + 1, schema.load_line, lines[seq])
        if record.get("seq") != seq:
            raise Refusal("chain_broken", line=seq + 1, why="seq")
        if record.get("prev") != digest(lines[seq - 1]):
            raise Refusal("chain_broken", line=seq, link=seq + 1, why="prev")
        made.append(_named(seq + 1, parse_one, record))
    return made


def parse(data, plugin):
    """A store's bytes as `(header, events, last line)`, or the refusal of the first wrong line."""
    lines = _lines(data)
    header = _named(1, schema.parse_header, _named(1, schema.load_line, lines[0]), plugin)
    return header, _chain(lines, schema.parse_event), lines[-1]


def parse_sibling(data, own_plugin):
    """Another plugin's store, by the projection of `schema.project`; its caller limits the size and the depth."""
    lines = _lines(data)
    header = _named(1, schema.load_line, lines[0])
    parsed = _named(1, schema.parse_header, header)
    kept, dropped = schema.project(header, _chain(lines, lambda record: record), own_plugin)
    return Sibling(parsed, kept, dropped)


def read_run(layout, number):
    """One run of ours as it stands on disk, whole and checked."""
    try:
        copy = layout.walk.open_regular(layout.parts(folders.EVIDENCE, store_name(number)), MAX_STORE_BYTES)
    except Refusal as refusal:
        if refusal.code != "over_cap":
            raise
        raise Refusal("store_too_large", limit=MAX_STORE_BYTES) from None
    header, events, last = parse(copy.data, layout.plugin_id)
    if header["run"] != run_id(number):
        raise Refusal("run_renamed", name=store_name(number), made_as=header["run"])
    return Parsed(header, events, last, len(copy.data), copy.identity)


# opening and making


def open_run(layout, lock, now, number):
    """A run of ours, to continue; one that was finished opens the same way."""
    lock.check()
    return Store(layout, lock, now, number, read_run(layout, number))


def open_latest(layout, lock, now):
    """The newest run of ours, or None when there is none."""
    found = runs(layout)
    return open_run(layout, lock, now, found[-1]) if found else None


def create(layout, lock, now, token_bytes, facts):
    """A new run with the next number; its header is written whole under a temporary name, then given its own."""
    lock.check()
    folders.check_ignore(layout)
    number = next_run(layout)
    header = schema.parse_header(dict(
        marker=layout.mark, schema=schema.STORE_SCHEMA, version=schema.STORE_VERSIONS[-1], plugin=layout.plugin_id,
        plugin_version=facts.plugin_version, grants_sha256=facts.grants_sha256, run=run_id(number), created=moment(now()),
        questions_version=facts.questions_version, questions_sha256=facts.questions_sha256,
        project=project_record(layout)), layout.plugin_id)
    data = schema.dump_line(header)
    written = layout.put(folders.EVIDENCE, store_name(number), "store", data, token_bytes)
    return Store(layout, lock, now, number, Parsed(header, [], data[:-1], len(data), written.identity))


class Store:
    """One run, open for appending under the lock. `events` is read by others and changed only here."""

    def __init__(self, layout, lock, now, number, parsed):
        self.layout = layout
        self.lock = lock
        self.number = number
        self.header = parsed.header
        self.events = []
        self._now = now
        self._parts = layout.parts(folders.EVIDENCE, store_name(number))
        self._last = parsed.last
        self._size = parsed.size
        self._identity = parsed.identity
        self._ended = None
        self._by_type = {}
        for event in parsed.events:
            self._keep(event)

    def _keep(self, event):
        self.events.append(event)
        self._by_type.setdefault(event["type"], []).append(event)

    def events_by_type(self, *types):
        """The events of these types, in the order they were written."""
        for name in types:
            if name not in schema.EVENTS:
                raise ValueError("no such event type: " + name)
        if len(types) == 1:
            return list(self._by_type.get(types[0], ()))
        return [event for event in self.events if event["type"] in types]

    def origin(self):
        """Where this store was made, against the project it is in now; a difference is reported, never refused.

        The same path with the same file number is the same folder, whatever number the system gave the disk this time.
        """
        made, here = self.header["project"], project_record(self.layout)
        same_path = made["path"] == here["path"]
        same_number = made["identity"].split(":")[1] == here["identity"].split(":")[1]
        return Origin(made["name"], not (same_path and same_number), same_path, made["identity"] == here["identity"])

    def append(self, type_name, body, by):
        """Record one event and return it. A refusal before the write leaves the file as it was."""
        self.lock.check()
        if self._ended:
            raise Refusal(self._ended, why="ended")
        try:
            opened = self.layout.walk.open_file(self._parts, append=True)
        except Refusal as refusal:
            raise Refusal("store_changed", why=refusal.code) from None
        try:
            moved = self._compare(opened)
            if moved:
                self._line(opened, "folder", moved, schema.no_caller())
            if folders.restore_ignore(self.layout, lambda layout: True):
                self._line(opened, "ignore_rewritten", {"reason": "missing"}, schema.no_caller())
            return self._line(opened, type_name, body, by)
        finally:
            opened.close()

    def _compare(self, opened):
        """The file is as we left it; the body of a `folder` event when it is so under another identity, else None."""
        if opened.size() != self._size:
            raise Refusal("store_changed", why="size")
        opened.walk.disk.seek(opened.fd, self._size - len(self._last) - 1)
        if opened.walk.drain(opened.fd, len(self._last) + 1) != self._last + b"\n":
            raise Refusal("store_changed", why="last line")
        if opened.identity == self._identity:
            return None
        parse(opened.read(self._size + 1), self.layout.plugin_id)
        before, self._identity = self._identity, opened.identity
        return {"change": "store_replaced", "path": shown_path(self.layout.path),
                "identity_before": identity_text(before), "identity_after": identity_text(opened.identity)}

    def _line(self, opened, type_name, body, by):
        event = schema.make_event(len(self.events) + 1, moment(self._now()), type_name, by, digest(self._last), body)
        data = schema.dump_line(event)
        if len(data) - 1 > schema.MAX_LINE_BYTES:
            raise Refusal("line_too_long", limit=schema.MAX_LINE_BYTES, length=len(data) - 1)
        if self._size + len(data) > MAX_STORE_BYTES:
            raise Refusal("store_full", limit=MAX_STORE_BYTES)
        try:
            opened.append(data)
        except BaseException:
            self._ended = "store_write_failed"
            raise
        if not opened.same():
            self._ended = "store_changed"
            raise Refusal("store_changed", why="moved while writing")
        self._last = data[:-1]
        self._size += len(data)
        self._keep(event)
        return event
