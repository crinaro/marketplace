"""The archive guard for Office files (design 4.2 caps, 4.3 item 1). It works on bytes in memory and writes nothing.

The end-of-directory record and the directory are read from the raw bytes before `zipfile` sees them, and `zipfile` must then
agree with that reading. Parts are inflated here with `zlib`, because `zipfile` stops at the size an entry declares and so
cannot tell that the data goes on.
"""

import io
import re
import struct
import unicodedata
import zipfile
import zlib

from readiness.refusal import Refusal

END = b"PK\x05\x06"
END64 = b"PK\x06\x07"
END_SIZE = 22
CENTRAL = b"PK\x01\x02"
CENTRAL_SIZE = 46
LOCAL = b"PK\x03\x04"
LOCAL_SIZE = 30
STORED = 0
DEFLATED = 8
ENCRYPTED_FLAGS = 0x1 | 0x40 | 0x2000
LATER_SIZES = 0x8
UTF8_NAME = 0x800
NO_SIZE = 0xFFFFFFFF
NO_COUNT = 0xFFFF
COMPRESSED_PIECE = 16 * 1024
EXPANDED_PIECE = 64 * 1024
DRIVE = re.compile(r"^[A-Za-z]:")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
LIBRARY_CODES = (
    (zipfile.LargeZipFile, "archive_zip64"),
    (zipfile.BadZipFile, "archive_malformed"),
    (NotImplementedError, "archive_unsupported"),
    (struct.error, "archive_malformed"),
    (zlib.error, "archive_damaged"),
    (EOFError, "archive_damaged"),
    (RecursionError, "archive_malformed"),
    (UnicodeError, "archive_name"),
    ((ValueError, OverflowError, KeyError, IndexError, OSError), "archive_malformed"),
)


def library_code(error):
    """The refusal code for an exception of the standard library's archive code."""
    for kind, code in LIBRARY_CODES:
        if isinstance(error, kind):
            return code
    return "archive_malformed"


class Entry:
    """One directory entry, as the raw bytes have it."""

    __slots__ = ("name", "raw_name", "flags", "method", "crc", "compressed", "size", "header", "start")


class Archive:
    """`Archive(data, budget)`: the checked directory, and the parts by name."""

    def __init__(self, data, budget):
        self._data = data
        self._budget = budget
        try:
            self.entries = _checked_entries(data, budget)
            _agrees_with_library(data, self.entries)
        except Refusal:
            raise
        except Exception as error:
            raise Refusal(library_code(error)) from None
        self._by_key = {_key(name): name for name in self.entries}

    def names(self):
        """Every part's name, folders left out, in directory order."""
        return [name for name in self.entries if not name.endswith("/")]

    def find(self, name):
        """The part's name as stored, or None; part names do not differ by case."""
        return self._by_key.get(_key(name))

    def read(self, name):
        """One part's bytes, counted while they come out."""
        entry = self.entries[name]
        self._budget.check("expanded_part", entry.size)
        self._budget.tick()
        try:
            if entry.method == STORED:
                return self._stored(entry)
            return self._inflated(entry)
        except Refusal:
            raise
        except Exception as error:
            raise Refusal(library_code(error)) from None

    def _stored(self, entry):
        if entry.compressed != entry.size:
            raise Refusal("archive_size_differs")
        self._budget.add_expanded(entry.size)
        part = bytes(self._data[entry.start:entry.start + entry.compressed])
        if zlib.crc32(part) != entry.crc:
            raise Refusal("archive_damaged")
        return part

    def _inflated(self, entry):
        stop = entry.start + entry.compressed
        stream = zlib.decompressobj(-zlib.MAX_WBITS)
        place, waiting, made, total = entry.start, b"", [], 0
        while not stream.eof:
            if not waiting:
                if place >= stop:
                    raise Refusal("archive_size_differs")
                waiting = self._data[place:min(place + COMPRESSED_PIECE, stop)]
                place += len(waiting)
            piece = stream.decompress(waiting, EXPANDED_PIECE)
            waiting = stream.unconsumed_tail
            total += len(piece)
            if total > entry.size:
                raise Refusal("archive_size_differs")
            self._budget.add_expanded(len(piece))
            self._budget.check_ratio(total, place - entry.start - len(waiting))
            self._budget.tick()
            made.append(piece)
        if total != entry.size or place != stop or stream.unused_data:
            raise Refusal("archive_size_differs")
        part = b"".join(made)
        if zlib.crc32(part) != entry.crc:
            raise Refusal("archive_damaged")
        return part


def _key(name):
    return unicodedata.normalize("NFC", name).casefold()


def _checked_entries(data, budget):
    place = _end_of_directory(data)
    disk, directory_disk, here, count, size, offset = struct.unpack_from("<HHHHII", data, place + 4)
    if NO_COUNT in (disk, directory_disk, here, count) or NO_SIZE in (size, offset):
        raise Refusal("archive_zip64")
    if data[max(place - 20, 0):place].startswith(END64):
        raise Refusal("archive_zip64")
    budget.check("archive_entries", max(here, count))
    if disk or directory_disk or here != count or offset + size != place:
        raise Refusal("archive_malformed")
    entries, seen, at = {}, set(), offset
    for _ in range(count):
        entry, at = _directory_entry(data, at, place)
        _check_name(entry.name)
        key = _key(entry.name.rstrip("/"))
        if key in seen:
            raise Refusal("archive_duplicate_name")
        seen.add(key)
        entries[entry.name] = entry
    if at != place:
        raise Refusal("archive_malformed")
    for entry in entries.values():
        _check_local(data, entry, offset)
    _check_overlap(entries, offset)
    return entries


def _end_of_directory(data):
    place = data.rfind(END, max(len(data) - END_SIZE - 0xFFFF, 0))
    if place < 0 or len(data) - place < END_SIZE:
        raise Refusal("archive_malformed")
    if struct.unpack_from("<H", data, place + 20)[0] != len(data) - place - END_SIZE:
        raise Refusal("archive_malformed")
    return place


def _directory_entry(data, at, stop):
    if at + CENTRAL_SIZE > stop or data[at:at + 4] != CENTRAL:
        raise Refusal("archive_malformed")
    (_, _, flags, method, _, _, crc, compressed, size, name_size, extra_size, comment_size, disk, _, _,
     header) = struct.unpack_from("<HHHHHHIIIHHHHHII", data, at + 4)
    after = at + CENTRAL_SIZE + name_size + extra_size + comment_size
    if after > stop or disk:
        raise Refusal("archive_malformed")
    if NO_SIZE in (compressed, size, header):
        raise Refusal("archive_zip64")
    if flags & ENCRYPTED_FLAGS:
        raise Refusal("archive_encrypted")
    if method not in (STORED, DEFLATED):
        raise Refusal("archive_method")
    entry = Entry()
    entry.flags, entry.method, entry.crc = flags, method, crc
    entry.compressed, entry.size, entry.header = compressed, size, header
    entry.raw_name = bytes(data[at + CENTRAL_SIZE:at + CENTRAL_SIZE + name_size])
    entry.name = entry.raw_name.decode("utf-8" if flags & UTF8_NAME else "cp437")
    return entry, after


def _check_name(name):
    parts = name[:-1].split("/") if name.endswith("/") else name.split("/")
    if (not name or CONTROL.search(name) or "\\" in name or name.startswith("/") or DRIVE.match(name)
            or any(part in ("", ".", "..") for part in parts)):
        raise Refusal("archive_name")


def _check_local(data, entry, directory):
    at = entry.header
    if at + LOCAL_SIZE > directory or data[at:at + 4] != LOCAL:
        raise Refusal("archive_malformed")
    flags, method = struct.unpack_from("<HH", data, at + 6)
    crc, compressed, size, name_size, extra_size = struct.unpack_from("<IIIHH", data, at + 14)
    name = data[at + LOCAL_SIZE:at + LOCAL_SIZE + name_size]
    if flags & ENCRYPTED_FLAGS:
        raise Refusal("archive_encrypted")
    if method != entry.method or bytes(name) != entry.raw_name:
        raise Refusal("archive_malformed")
    if not flags & LATER_SIZES and (crc, compressed, size) != (entry.crc, entry.compressed, entry.size):
        raise Refusal("archive_size_differs")
    entry.start = at + LOCAL_SIZE + name_size + extra_size


def _check_overlap(entries, directory):
    ordered = sorted(entries.values(), key=lambda entry: entry.header)
    for place, entry in enumerate(ordered):
        after = ordered[place + 1].header if place + 1 < len(ordered) else directory
        if entry.start + entry.compressed > after:
            raise Refusal("archive_overlap")


def _agrees_with_library(data, entries):
    with zipfile.ZipFile(io.BytesIO(data)) as opened:
        seen = [(info.filename, info.header_offset, info.compress_size, info.file_size, info.compress_type)
                for info in opened.infolist()]
    ours = [(entry.name, entry.header, entry.compressed, entry.size, entry.method) for entry in entries.values()]
    if seen != ours:
        raise Refusal("archive_malformed")
