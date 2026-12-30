"""The secret scan: a fixed list of files, opened after its own yes, searched for the shapes of `detect.every` (part 2 design 3).

Small files first, then Claude's conversations, newest first, for at most `SECONDS`. A value lives only while its line is
searched. What is kept is its kind, where it was, and a keyed digest that says "the same one" within this run; the key is
made for the run and goes with it.
"""

import codecs
import datetime
import hashlib
import json
import re
import time
from collections import Counter, OrderedDict, namedtuple

from reach import detect, places
from reach.disk import FILE, FOLDER, Disk, Unread

SECONDS, LEVELS, ENTRIES, MOST_SECRETS = 60.0, 7, 200000, 5000
OVERLAP, MOST_LINE = 8192, 32 << 20
STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?Z\Z")
NAMES_A_SECRET = re.compile(r"pass|pwd|secret|token|credential|api.?key|access.?key|private.?key", re.IGNORECASE)
MOVED, DATABASE, BINARY = "conversations_moved", "database", "binary"

Place = namedtuple("Place", "path line project when")      # a line in a file; or, in a conversation, the project and the time


class Secret:
    """One secret: what shape it had and every place that holds it. Never the value."""

    def __init__(self, kind, group):
        self.kind, self.group, self.places = kind, group, OrderedDict()


class Result:
    """What one scan found."""

    def __init__(self):
        self.secrets = OrderedDict()   # digest: Secret
        self.opened = 0
        self.unjudged = []             # (kind, path) of a sign-in file with no known shape in it
        self.unopened = OrderedDict()  # why: the paths
        self.conversations = self.conversations_read = 0
        self.oldest = None             # when the oldest conversation file read was last written
        self.stopped = self.full = False

    def group(self, name):
        return [one for one in self.secrets.values() if one.group == name]

    def not_opened(self):
        return Counter({why: len(paths) for why, paths in self.unopened.items()})


class Scan:
    """One scan, over what one look found."""

    def __init__(self, found, config, key, disk=None, clock=time.monotonic, seconds=SECONDS):
        self.found, self.config, self.key = found, config, key
        self.disk, self.clock, self.ends = disk or Disk(), clock, clock() + seconds
        self.result = Result()
        self.seen = set()

    def run(self):
        """Every place in order; the time decides how far back the conversations go."""
        home = self.found.home
        for name in places.SHELL_FILES:
            self.file(home + "/" + name)
        for one in self.found.files + self.found.others + self.found.elsewhere:
            if one.result != "absent":
                self.file(one.path)
        for kind, path in self.found.signins:
            self.sign_in(kind, path)
        if self.config is None:
            self.skip(MOVED, home + "/.claude")
        else:
            self.conversations()
        return self.result

    def late(self):
        """Whether the time is up."""
        self.result.stopped = self.result.stopped or self.clock() > self.ends
        return self.result.stopped

    def skip(self, why, path):
        self.result.unopened.setdefault(why, []).append(path)

    # one file

    def file(self, path, conversation=None):
        """Search one file; returns how many secrets it held, or None when it was not opened. `conversation` is when it was written."""
        if path in self.seen or self.late():
            return None
        self.seen.add(path)
        count = 0
        try:
            pieces = self.disk.pieces(path)
            first = next(pieces, b"")
            if b"\0" in first:
                self.skip(BINARY, path)
                return None
            self.result.opened += 1
            both = _again(first, pieces)
            if conversation is None:
                hits = ((hit, Place(path, line, None, None)) for hit, line in self.text(both, path.endswith("/.netrc")))
            elif ".jsonl" in path.rpartition("/")[2]:
                hits = self.records(both, path, conversation)
            else:
                hits = ((hit, Place(path, None, None, conversation)) for hit, _line in self.text(both, False))
            for hit, place in hits:
                self.keep(hit, place)
                count += 1
        except Unread as unread:
            if unread.code != "absent":
                self.skip(unread.code, path)
            return None
        return count

    def keep(self, hit, place):
        """A hit, under its digest. In a conversation a file counts once; elsewhere every line does."""
        digest = hashlib.blake2b(hit.value.encode("utf-8", "replace"), key=self.key, digest_size=16).digest()
        if digest not in self.result.secrets:
            if len(self.result.secrets) >= MOST_SECRETS:
                self.result.full = True
                return
            self.result.secrets[digest] = Secret(hit.id, hit.group)
        one = self.result.secrets[digest]
        if hit.group == detect.KNOWN and one.group != detect.KNOWN:
            one.kind, one.group = hit.id, hit.group
        one.places.setdefault((place.path, place.line), place)

    def text(self, pieces, netrc):
        """The hits of a plain text and the line of each, read in overlapping windows."""
        decoder, held, line = codecs.getincrementaldecoder("utf-8")("replace"), "", 1
        waiting = next(pieces, None)
        while waiting is not None and not self.late():
            following = next(pieces, None)
            held = detect.cleaned(held + decoder.decode(waiting, following is None))
            for hit in detect.every(held, netrc):
                if following is None or hit.left > OVERLAP:
                    yield hit, line + hit.line
            if following is not None:
                line += held.count("\n", 0, max(len(held) - OVERLAP, 0))
                held = held[-OVERLAP:]
            waiting = following

    def records(self, pieces, path, written):
        """The hits of a conversation: each line is read as JSON and each text in it is searched as the person saw it."""
        project = None
        for data in _lines(pieces):
            if self.late():
                return
            try:
                record = json.loads(data.decode("utf-8", "replace"))
            except (ValueError, RecursionError):
                record = data.decode("utf-8", "replace")
            when = written
            if isinstance(record, dict):
                named = record.get("cwd") or record.get("project")
                project = named if isinstance(named, str) else project
                when = _stamp(record.get("timestamp")) or written
            for text in _texts(record):
                for hit in detect.every(text):
                    yield hit, Place(path, None, project, when)

    # the list

    def sign_in(self, kind, path):
        """One sign-in file: what is in it is reported, and one with no known shape is said to be unjudged."""
        if path.endswith(places.NOT_TEXT):
            if self.disk.exists(path):
                self.skip(DATABASE, path)
        elif self.file(path) == 0:
            self.result.unjudged.append((kind, path))

    def conversations(self):
        """Every conversation file under the settings folder, newest first."""
        files = []
        self.under(self.config + "/" + places.CONVERSATIONS, 0, files)
        for path, below in ((self.config + "/" + places.PASTES, None), (self.config, places.TYPED)):
            files += [(when, path + "/" + name) for name, kind, when in self.listed(path) if kind == FILE and below in (None, name)]
        self.result.conversations = len(files)
        for when, path in sorted(files, reverse=True):
            if self.late():
                return
            read = self.file(path, when)
            if read is not None and not self.result.stopped:
                self.result.conversations_read += 1
                self.result.oldest = when

    def listed(self, path):
        try:
            return self.disk.dated(path, ENTRIES)
        except Unread as unread:
            if unread.code != "absent":
                self.skip(unread.code, path)
            return []

    def under(self, folder, level, files):
        """The conversation files below one folder: records, and large outputs kept beside them."""
        for name, kind, when in self.listed(folder):
            path = folder + "/" + name
            if kind == FOLDER and level < LEVELS and not self.late():
                self.under(path, level + 1, files)
            elif kind == FILE and (".jsonl" in name or "/%s/" % places.SPILLED in path) and len(files) < ENTRIES:
                files.append((when, path))


def _again(first, rest):
    """A first piece already taken, then the others."""
    yield first
    yield from rest


def _lines(pieces):
    """The lines of a file; one longer than `MOST_LINE` comes in overlapping parts."""
    held, size = [], 0
    for piece in pieces:
        parts = piece.split(b"\n")
        for part in parts[:-1]:
            yield b"".join(held + [part])
            held, size = [], 0
        held.append(parts[-1])
        size += len(parts[-1])
        if size > MOST_LINE:
            whole = b"".join(held)
            yield whole
            held, size = [whole[-OVERLAP:]], OVERLAP
    if held:
        yield b"".join(held)


def _texts(record):
    """Every text in a record. A short one whose key names a secret comes with that key. Left out: an image's own data, and the
    signature Claude Code keeps with its thinking."""
    waiting = [("", record)]
    while waiting:
        key, value = waiting.pop()
        if isinstance(value, dict):
            image = value.get("type") == "base64"
            waiting.extend((name, held) for name, held in value.items() if name != "signature" and not (image and name == "data"))
        elif isinstance(value, list):
            waiting.extend((key, held) for held in value)
        elif isinstance(value, str) and len(value) > 3:
            yield value
            if len(value) <= 400 and not re.search(r"\s", value) and NAMES_A_SECRET.search(key):
                yield "%s\": \"%s\"" % (key, value)


def _stamp(value):
    """A record's own time as seconds, from either form Claude Code writes."""
    if isinstance(value, str) and STAMP.match(value):
        try:
            return datetime.datetime.strptime(value[:19] + "+0000", "%Y-%m-%dT%H:%M:%S%z").timestamp()
        except (ValueError, OverflowError):
            return None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 1e12 < value < 1e13:
        return value / 1000
    return None
