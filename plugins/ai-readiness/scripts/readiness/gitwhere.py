"""Where a project stands among git's repositories and linked copies (design 3.1, 3.2, 5.2).

It owes four answers, each from the disk alone: the nearest repository above a folder, whether a folder is a linked copy
(case 3), the linked copy of the same repository that a second folder lies in, and the other folders where an earlier output
folder may be. Of git it opens pointer files only (`.git` as a file, and `commondir`), read-only, after an `lstat`; it starts
no process. What it opens may be anywhere on the disk, because a pointer says where, so nothing it reads is returned but
folder paths.
"""

import os
import stat
import time
from typing import NamedTuple, Optional

from readiness.refusal import Refusal

BYTES_IN_ALL = 512 * 1024 * 1024
SECONDS_IN_ALL = 30.0
POINTER_BYTES = 64 * 1024
BLOCK = 1024 * 1024
TRIES = 3
POINTER_START = b"gitdir: "

PLAIN, MAIN, LINKED = 1, 2, 3


class Budget:
    """One call's bytes and seconds, on a clock the caller passes; over either, it refuses."""

    def __init__(self, monotonic=time.monotonic, seconds=SECONDS_IN_ALL, limit=BYTES_IN_ALL):
        self._monotonic = monotonic
        self._end = monotonic() + seconds
        self._left = limit

    def tick(self):
        if self._monotonic() > self._end:
            raise Refusal("over_time")

    def room(self, count):
        """Refuse a size that would not fit, before any of it is read."""
        self.tick()
        if count > self._left:
            raise Refusal("over_cap")

    def take(self, count):
        self.room(count)
        self._left -= count


class Repository(NamedTuple):
    """`state` is found, none (nothing above), gone (a pointer to nothing, and nothing else above) or unreadable."""

    state: str
    root: Optional[str] = None
    git_dir: Optional[str] = None
    common_dir: Optional[str] = None


class Spot(NamedTuple):
    """What one folder's `.git` is: `absent`, `folder`, `pointer`, `gone` (a pointer to nothing), `unreadable` (it cannot be
    looked into), `pointer_unreadable`, `not_a_pointer` (a file that says no place) or `other`. `target` is the place it is or
    says, whether or not that is there."""

    kind: str
    target: Optional[str] = None


def read_file(path, budget, limit=None):
    """A regular file's bytes: `lstat` first, the same identity once open, and never past the limit or the budget.

    Refuses with `missing`, `not_regular`, `unreadable`, `over_cap` or `over_time`. A file replaced between the two looks,
    as git replaces its index, is tried again.
    """
    for _ in range(TRIES):
        try:
            seen = os.lstat(path)
        except (FileNotFoundError, NotADirectoryError):
            raise Refusal("missing") from None
        except (OSError, ValueError):
            raise Refusal("unreadable") from None
        if not stat.S_ISREG(seen.st_mode):
            raise Refusal("not_regular")
        if limit is not None and seen.st_size > limit:
            raise Refusal("over_cap")
        budget.room(seen.st_size)
        data = _read_same(path, seen, budget, limit)
        if data is not None:
            return data
    raise Refusal("unreadable")


def _read_same(path, seen, budget, limit):
    """The bytes of the file `seen` names, or None when another file is there now."""
    blocks, count = [], 0
    try:
        with open(path, "rb", buffering=0) as handle:
            now = os.fstat(handle.fileno())
            if (now.st_dev, now.st_ino) != (seen.st_dev, seen.st_ino) or not stat.S_ISREG(now.st_mode):
                return None
            while True:
                block = handle.read(BLOCK)
                if not block:
                    return b"".join(blocks)
                count += len(block)
                if limit is not None and count > limit:
                    raise Refusal("over_cap")
                budget.take(len(block))
                blocks.append(block)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        raise Refusal("unreadable") from None


def upward(path):
    """The folder and every folder above it, to the disk's root, resolved."""
    here = os.path.realpath(path)
    while True:
        yield here
        above = os.path.dirname(here)
        if above == here:
            return
        here = above


def _there(path):
    """Whether anything has this name; a look that fails for another reason raises `OSError`."""
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def _is_repository(path):
    """As git decides it: `HEAD`, and either a `commondir` or its own `objects` and `refs`."""
    if not _there(os.path.join(path, "HEAD")):
        return False
    if _there(os.path.join(path, "commondir")):
        return True
    return _there(os.path.join(path, "objects")) and _there(os.path.join(path, "refs"))


def look(folder, budget):
    """The `Spot` of one folder. A `.git` that is a link is followed, as git follows it."""
    path = os.path.join(folder, ".git")
    try:
        seen = os.lstat(path)
        if stat.S_ISLNK(seen.st_mode):
            path = os.path.realpath(path)
            seen = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return Spot("absent")
    except (OSError, ValueError):
        return Spot("unreadable")
    if stat.S_ISDIR(seen.st_mode):
        try:
            return Spot("folder" if _is_repository(path) else "other", path)
        except OSError:
            return Spot("unreadable", path)
    if not stat.S_ISREG(seen.st_mode):
        return Spot("other")
    return _pointer(folder, path, budget)


def _pointer(folder, path, budget):
    try:
        text = read_file(path, budget, POINTER_BYTES)
    except Refusal as refusal:
        if refusal.code == "over_time":
            raise
        return Spot("pointer_unreadable")
    name = text[len(POINTER_START):].rstrip(b"\r\n")
    if not text.startswith(POINTER_START) or not name or b"\0" in name:
        return Spot("not_a_pointer")
    target = os.path.realpath(os.path.join(folder, os.fsdecode(name)))
    try:
        return Spot("pointer" if _is_repository(target) else "gone", target)
    except (OSError, ValueError):
        return Spot("pointer_unreadable", target)


def common_dir(git_dir, budget):
    """The folder a repository shares with its linked copies: its own unless it has a `commondir`."""
    try:
        text = read_file(os.path.join(git_dir, "commondir"), budget, POINTER_BYTES)
    except Refusal as refusal:
        if refusal.code == "missing":
            return git_dir
        raise
    name = text.rstrip(b"\r\n")
    if not name or b"\0" in name:
        raise Refusal("unreadable")
    return os.path.realpath(os.path.join(git_dir, os.fsdecode(name)))


def nearest(folder, budget=None):
    """The nearest repository at or above a folder, as a `Repository`.

    What is not a repository is passed over, as git run from a folder above passes it over: an empty `.git`, a pointer to
    nothing, a file that is no pointer. What cannot be read stops the look.
    """
    budget = budget or Budget()
    gone = False
    for here in upward(folder):
        budget.tick()
        spot = look(here, budget)
        if spot.kind in ("unreadable", "pointer_unreadable"):
            return Repository("unreadable", here)
        if spot.kind in ("folder", "pointer"):
            try:
                common = common_dir(spot.target, budget)
            except Refusal as refusal:
                if refusal.code == "over_time":
                    raise
                return Repository("unreadable", here)
            return Repository("found", here, spot.target, common)
        gone = gone or spot.kind == "gone"
    return Repository("gone" if gone else "none")


def _parts(path):
    """A path's root and its parts."""
    parts = []
    while True:
        path, name = os.path.split(path)
        if not name:
            return [path] + parts[::-1]
        parts.append(name)


def _up(path, steps):
    for _ in range(steps):
        path = os.path.dirname(path)
    return path


def _linked_folder(target):
    """The `<gitdir>/worktrees/<id>` of a pointer's target: the target itself, or the one its `modules` lie in.

    A name alone is not enough, since a submodule may be called `worktrees/x`: the folder must hold a `commondir`.
    """
    parts = _parts(target)
    for at in range(len(parts) - 2, 0, -1):
        rest = parts[at + 2:]
        if parts[at] != "worktrees" or (rest and (rest[0] != "modules" or len(rest) < 2)):
            continue
        folder = _up(target, len(rest))
        if _there(os.path.join(folder, "commondir")):
            return folder
    return None


def _holder_of_copies(path):
    """The folder that holds a `.claude/worktrees/` part of this path, or None."""
    folded = [part.casefold() for part in _parts(path)]
    for at in range(len(folded) - 1, 1, -1):
        if folded[at - 1:at + 1] == [".claude", "worktrees"]:
            return _up(path, len(folded) - at + 1)
    return None


def _linked_above(project_dir, budget):
    """(the copy's root, its folder under `worktrees`) for the first linked copy at or above; None when there is none.

    A pointer that cannot be read, or that cannot be followed, counts as one: (its folder, None). A submodule inside a copy
    leads to the copy's own root, which is the highest folder with the same folder under `worktrees`.
    """
    first = None
    for here in upward(project_dir):
        budget.tick()
        spot = look(here, budget)
        folder = None
        unread = spot.kind in ("pointer_unreadable", "not_a_pointer")
        if spot.kind in ("pointer", "gone", "folder"):
            try:
                folder = _linked_folder(spot.target)
            except OSError:
                unread = True
        if first is None and (unread or folder is not None):
            first = (here, folder)
        elif first is not None and folder is not None and folder == first[1]:
            first = (here, folder)
    return first


def is_linked_copy(project_dir, budget=None):
    """Case 3, from the project folder alone: a linked copy at or above it, or a `.claude/worktrees/` part in its path."""
    if _holder_of_copies(os.path.abspath(project_dir)) or _holder_of_copies(os.path.realpath(project_dir)):
        return True
    return _linked_above(project_dir, budget or Budget()) is not None


def case(project_dir, worktree=None, budget=None):
    """`LINKED` whenever the project folder is one; else `MAIN` when the hook signed a worktree; else `PLAIN`."""
    if is_linked_copy(project_dir, budget):
        return LINKED
    return MAIN if worktree else PLAIN


def _same_folder(one, other):
    """By identity, which a path's spelling cannot hide; an identity of zero proves nothing, so the paths must be equal."""
    try:
        first, second = os.stat(one), os.stat(other)
    except OSError:
        return False
    if not first.st_ino or not second.st_ino:
        return one == other
    return (first.st_dev, first.st_ino) == (second.st_dev, second.st_ino)


def worktree_of_same_repository(project_dir, cwd, budget=None):
    """The root of the linked copy `cwd` lies in, when the nearest repository of both is one repository; else None.

    This is the value the hook signs. Anything it cannot decide is None: nothing is signed.
    """
    if not isinstance(cwd, str) or not os.path.isabs(cwd):
        return None
    budget = budget or Budget()
    try:
        ours, theirs = nearest(project_dir, budget), nearest(cwd, budget)
        if ours.state != "found" or theirs.state != "found" or _linked_folder(theirs.git_dir) != theirs.git_dir:
            return None
        return theirs.root if _same_folder(ours.common_dir, theirs.common_dir) else None
    except (Refusal, OSError, ValueError):
        return None


def main_checkout(project_dir, budget=None):
    """The folder of the main checkout when the project folder is a linked copy and that folder can be found; else None.

    A repository with no files of its own, or one whose `.git` is kept elsewhere, has no folder to find this way.
    """
    budget = budget or Budget()
    found = _linked_above(project_dir, budget)
    if found is None or found[1] is None:
        return _holder_of_copies(os.path.realpath(project_dir))
    try:
        common = common_dir(found[1], budget)
    except Refusal as refusal:
        if refusal.code == "over_time":
            raise
        return None
    above = os.path.dirname(common)
    spot = look(above, budget)
    return above if spot.kind == "folder" and _same_folder(spot.target, common) else None


def earlier_places(project_dir, budget=None):
    """The folders, nearest first, where an earlier output folder may be: the folders between the project folder and its
    repository's root, that root, and for a linked copy the same places in the main checkout. Never the project folder."""
    budget = budget or Budget()
    project = os.path.realpath(project_dir)
    places = []
    repository = nearest(project, budget)
    if repository.state == "found":
        places.extend(_between(project, repository.root))
    main = main_checkout(project, budget)
    if main is not None:
        found = _linked_above(project, budget)
        inner = project[len(found[0]):].strip(os.sep) if found else ""
        mirrored = os.path.join(main, inner) if inner else main
        places.append(mirrored)
        places.extend(_between(mirrored, main))
    kept = []
    for place in places:
        if place != project and place not in kept:
            kept.append(place)
    return kept


def _between(low, high):
    """Every folder above `low` up to `high`, which is `low` itself or above it."""
    found = []
    while low != high and os.path.dirname(low) != low:
        low = os.path.dirname(low)
        found.append(low)
    return found
