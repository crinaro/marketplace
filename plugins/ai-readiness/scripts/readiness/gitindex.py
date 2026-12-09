"""Whether git tracks anything in one folder of a project (design 3.1).

It owes one answer, yes, no or unclear, with a reason that is one fixed word. It reads the nearest repository's `index` and,
when that index is split, its shared part, in standard-library code and within the call's bytes and seconds; nothing it read
leaves it. A wrong no would let a commit take what the folder holds, so whatever it cannot read cleanly is unclear.
"""

import hashlib
import os
import struct
import unicodedata
from typing import NamedTuple, Optional

from readiness import gitwhere
from readiness.refusal import Refusal

SIGNATURE = b"DIRC"
VERSIONS = (2, 3, 4)
HASHES = (("sha1", 20), ("sha256", 32))
SPARSE_FOLDER = 0o040000
MODES = (0o100644, 0o100755, 0o120000, 0o160000, SPARSE_FOLDER)
EXTENDED = 0x4000
EXTENDED_KNOWN = 0x6000
LONG_NAME = 0xFFF
KNOWN_REQUIRED = (b"link", b"sdir")
ENTRIES_PER_TICK = 4096

REASONS = (
    "listed", "not_listed", "no_repository", "pointer_gone", "no_index",
    "parse", "extension", "shared_missing", "sparse_ancestor", "over_cap", "over_time", "unreadable", "not_regular",
)


class Answer(NamedTuple):
    """`answer` is yes, no or unclear; `reason` is one of `REASONS`."""

    answer: str
    reason: str


class Unclean(Exception):
    """One reading of the bytes as an index does not hold together."""


class Parsed(NamedTuple):
    """What one clean reading found: nothing in it but flags and the shared part's id."""

    listed: bool
    sparse_ancestor: bool
    nameless: bool
    shared: Optional[bytes]
    unknown_required: bool


class Wanted:
    """The folder looked for, as git would name it, compared composed and through the fold the caller passes."""

    def __init__(self, parts, fold):
        self._fold = fold
        self.name = self._same("/".join(parts))
        self.under = self.name + "/"

    def _same(self, text):
        return unicodedata.normalize("NFC", self._fold(unicodedata.normalize("NFC", text)))

    def meets(self, raw, sparse):
        """(at or under the folder, a sparse folder above it)."""
        name = self._same(raw.decode("utf-8", "surrogateescape"))
        if sparse:
            name = name.rstrip("/")
        listed = name == self.name or name.startswith(self.under)
        return listed, sparse and not listed and self.name.startswith(name + "/")


def tracked(project_dir, folder_name, fold=str.casefold, budget=None):
    """Whether the nearest repository's index lists anything at or under `folder_name` in the project folder."""
    if not folder_name or folder_name in (".", "..") or any(mark in folder_name for mark in "/\\\0"):
        raise Refusal("folder_name")
    budget = budget or gitwhere.Budget()
    try:
        return _answer(project_dir, folder_name, fold, budget)
    except Refusal as refusal:
        return Answer("unclear", refusal.code if refusal.code in REASONS else "unreadable")


def _answer(project_dir, folder_name, fold, budget):
    project = os.path.realpath(project_dir)
    repository = gitwhere.nearest(project, budget)
    if repository.state == "none":
        return Answer("no", "no_repository")
    if repository.state == "gone":
        return Answer("no", "pointer_gone")
    if repository.state != "found":
        return Answer("unclear", "unreadable")
    try:
        data = gitwhere.read_file(os.path.join(repository.git_dir, "index"), budget)
    except Refusal as refusal:
        if refusal.code == "missing":
            return Answer("no", "no_index")
        raise
    inner = project[len(repository.root):].strip(os.sep)
    parts = [part for part in inner.split(os.sep) if part] + [folder_name]
    return _read(data, repository, Wanted(parts, fold), budget)


def _read(data, repository, wanted, budget):
    size, own = _settle(data, wanted, budget)
    if own is None:
        return Answer("unclear", "parse")
    found, clean, missing = [own], True, False
    if own.shared is not None:
        shared = _shared_part(repository, own.shared, budget)
        if shared is None:
            missing = own.nameless or any(own.shared)
        else:
            base = _clean(shared, size, wanted, budget)
            clean = base is not None and base.shared is None
            if clean:
                found.append(base)
    if any(part.listed for part in found):
        return Answer("yes", "listed")
    if not clean:
        return Answer("unclear", "parse")
    if missing:
        return Answer("unclear", "shared_missing")
    if any(part.unknown_required for part in found):
        return Answer("unclear", "extension")
    if any(part.sparse_ancestor for part in found):
        return Answer("unclear", "sparse_ancestor")
    return Answer("no", "not_listed")


def _shared_part(repository, shared, budget):
    """The shared part's bytes, from the repository's own folder or else its common one; None when in neither."""
    for folder in (repository.git_dir, repository.common_dir):
        try:
            return gitwhere.read_file(os.path.join(folder, "sharedindex." + shared.hex()), budget)
        except Refusal as refusal:
            if refusal.code != "missing":
                raise
    return None


def _settle(data, wanted, budget):
    """(hash size, clean reading), or (None, None): the size whose trailer holds, else the one size that reads cleanly.

    An index does not state its hash size, and its trailer may be all zeros, so a trailer that does not hold settles nothing.
    One that begins as an extension does is the rest of a file cut short at an extension, and is not a trailer.
    """
    for name, size in HASHES:
        if _trailer_holds(data, name, size, budget):
            return size, _clean(data, size, wanted, budget)
    read = [(size, _clean(data, size, wanted, budget)) for _, size in HASHES if not data[-size:][:4].isalpha()]
    read = [(size, parsed) for size, parsed in read if parsed is not None]
    return read[0] if len(read) == 1 else (None, None)


def _trailer_holds(data, name, size, budget):
    trailer = data[-size:]
    if len(data) < 12 + size or not any(trailer):
        return False
    digest = hashlib.new(name, usedforsecurity=False)
    body = memoryview(data)[:-size]
    for at in range(0, len(body), gitwhere.BLOCK):
        budget.tick()
        digest.update(body[at:at + gitwhere.BLOCK])
    return digest.digest() == trailer


def _clean(data, size, wanted, budget):
    """One reading with this hash size, or None when it does not hold together."""
    try:
        return _parse(data, size, wanted, budget)
    except (Unclean, struct.error, IndexError):
        return None


def _parse(data, size, wanted, budget):
    end = len(data) - size
    if end < 12 or data[:4] != SIGNATURE:
        raise Unclean
    version, count = struct.unpack_from(">II", data, 4)
    if version not in VERSIONS:
        raise Unclean
    at, before, name = 12, None, b""
    listed = ancestor = nameless = False
    for index in range(count):
        if index % ENTRIES_PER_TICK == 0:
            budget.tick()
        at, name, stage, mode = _entry(data, at, end, size, version, name)
        if not name:
            if before is not None and before[0]:
                raise Unclean
            nameless = True
        else:
            if before is not None and before >= (name, stage):
                raise Unclean
            hit, above = wanted.meets(name, mode == SPARSE_FOLDER)
            listed, ancestor = listed or hit, ancestor or above
        before = (name, stage)
    shared, unknown = _extensions(data, at, end, size, budget)
    if nameless and shared is None:
        raise Unclean
    return Parsed(listed, ancestor, nameless, shared, unknown)


def _entry(data, at, end, size, version, previous):
    """One entry: (where the next begins, its whole name, its stage, its mode)."""
    if at + 40 + size + 2 > end:
        raise Unclean
    mode, = struct.unpack_from(">I", data, at + 24)
    flags, = struct.unpack_from(">H", data, at + 40 + size)
    if mode not in MODES:
        raise Unclean
    begin, where = at, at + 40 + size + 2
    if flags & EXTENDED:
        more, = struct.unpack_from(">H", data, where)
        if version < 3 or more & ~EXTENDED_KNOWN:
            raise Unclean
        where += 2
    kept = b""
    if version == 4:
        dropped, where = _number(data, where, end)
        if dropped > len(previous):
            raise Unclean
        kept = previous[:len(previous) - dropped]
    stop = data.find(b"\0", where, end)
    if stop < 0:
        raise Unclean
    name = kept + data[where:stop]
    if min(len(name), LONG_NAME) != flags & LONG_NAME:
        raise Unclean
    following = stop + 1
    if version != 4:
        following = begin + ((stop - begin + 8) & ~7)
        if following > end or any(data[stop:following]):
            raise Unclean
    return following, name, (flags >> 12) & 3, mode


def _number(data, at, end):
    """Version 4's count of dropped bytes, in git's offset encoding: (number, where it ends)."""
    if at >= end:
        raise Unclean
    byte = data[at]
    number, at = byte & 127, at + 1
    while byte & 128:
        if at >= end or number > end:
            raise Unclean
        byte = data[at]
        number, at = ((number + 1) << 7) + (byte & 127), at + 1
    return number, at


def _extensions(data, at, end, size, budget):
    """(the shared part's id or None, whether a required extension is unknown). They must end exactly at the trailer."""
    shared, unknown = None, False
    while at < end:
        budget.tick()
        if at + 8 > end:
            raise Unclean
        name = data[at:at + 4]
        length, = struct.unpack_from(">I", data, at + 4)
        at += 8
        if at + length > end or not all(0x20 < byte < 0x7F for byte in name):
            raise Unclean
        if name == b"link":
            if shared is not None or length < size:
                raise Unclean
            shared = data[at:at + size]
        elif not name[:1].isupper() and name not in KNOWN_REQUIRED:
            unknown = True
        at += length
    if at != end:
        raise Unclean
    return shared, unknown
