"""The one way anything is opened, listed, made, replaced or removed (design 4.2).

A `Walk` is bound to one resolved folder. Every call takes parts below it, checks each folder on the way (a real folder, no
link, no redirecting reparse point, a known identity), does its one thing, then checks every folder again and that the
resolved path still lies inside. Nothing read is returned, and nothing is written, before the last check. A folder swapped
between the two checks is `moved_while_reading`. Times, sizes and link counts of folders are not compared.

`Disk` is every system call made here; a test passes its own. `on_step(step, parts)` is called between checks; a test swaps
things there.
"""

import errno
import os
import stat
from collections import namedtuple

from readiness import names, portable
from readiness.refusal import Refusal

MAX_DEPTH = 3
MAX_ENTRIES = 10000
CHUNK = 1 << 20
MOVED_ERRORS = (errno.ENOENT, errno.ENOTDIR, errno.ELOOP, errno.ENXIO, errno.EISDIR)

OneCopy = namedtuple("OneCopy", "data identity status")
Entry = namedtuple("Entry", "raw shown status identity")
Listing = namedtuple("Listing", "entries refused leftovers")
Written = namedtuple("Written", "identity folder_synced")


class Disk:
    """The system calls the walk makes, each by the name both systems have."""

    def lstat(self, path):
        return os.lstat(path)

    def fstat(self, fd):
        return os.fstat(fd)

    def open(self, path, flags, mode=0o600):
        return os.open(path, flags, mode)

    def read(self, fd, size):
        return os.read(fd, size)

    def write(self, fd, data):
        return os.write(fd, data)

    def seek(self, fd, place):
        return os.lseek(fd, place, os.SEEK_SET)

    def fsync(self, fd):
        os.fsync(fd)

    def fsync_folder(self, path, system):
        return system.fsync_folder(path)

    def close(self, fd):
        os.close(fd)

    def entries(self, path):
        with os.scandir(path) as listed:
            for entry in listed:
                yield entry.name

    def realpath(self, path):
        return os.path.realpath(path)

    def mkdir(self, path, mode):
        os.mkdir(path, mode)

    def rmdir(self, path):
        os.rmdir(path)

    def unlink(self, path):
        os.unlink(path)

    def replace(self, source, target):
        os.replace(source, target)


def identity(status):
    """A file's or folder's identity, or the refusal of one the system does not know."""
    if not status.st_ino or not status.st_dev:
        raise Refusal("identity_unknown")
    return (status.st_dev, status.st_ino)


def inside(root, path, fold=os.path.normcase, commonpath=os.path.commonpath):
    """Whether a resolved path lies inside a resolved folder; two drives do not."""
    root = fold(root)
    try:
        return commonpath([root, fold(path)]) == root
    except ValueError:
        return False


def file_problem(status):
    """The code an `lstat` or `fstat` result is refused by as a file to read, or None."""
    if portable.redirecting(status):
        return "symlink"
    if not stat.S_ISREG(status.st_mode):
        return "not_regular"
    if not status.st_ino or not status.st_dev:
        return "identity_unknown"
    if status.st_nlink > 1:
        return "hard_link"
    return None


class OpenFile:
    """A file of ours kept open: read, append, and whether its path still names it."""

    def __init__(self, walk, parts, fd, known):
        self.walk = walk
        self.parts = tuple(parts)
        self.fd = fd
        self.identity = known

    def read(self, limit):
        """The file's first `limit` bytes."""
        self.walk.disk.seek(self.fd, 0)
        return self.walk.drain(self.fd, limit)

    def size(self):
        return self.walk.disk.fstat(self.fd).st_size

    def append(self, data):
        """Write all of `data` and force it to disk."""
        self.walk.write_all(self.fd, data)

    def same(self):
        """Whether the path, walked again, is this file."""
        try:
            return self.walk.identity_of(self.parts) == self.identity
        except Refusal:
            return False

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            self.walk.disk.close(fd)


class Walk:
    """The walk below one resolved folder."""

    def __init__(self, root, system=None, disk=None, fold=os.path.normcase, commonpath=os.path.commonpath, depth=MAX_DEPTH,
                 on_step=None):
        self.root = root
        self.system = system or portable.here()
        self.disk = disk or Disk()
        self.fold = fold
        self.commonpath = commonpath
        self.depth = depth
        self.on_step = on_step or (lambda step, parts: None)

    # paths and folders

    def path(self, parts, folder=False):
        """The path of parts below the folder, each one a plain name, not too deep and not too long."""
        if len(parts) > self.depth:
            raise Refusal("too_deep")
        for part in parts:
            if part in ("", ".", "..") or any(char in part for char in "/\\:\0"):
                raise Refusal("name_characters", name=names.shown(part))
        path = os.path.join(self.root, *parts)
        if not self.system.path_fits(path, folder):
            raise Refusal("path_too_long", name=names.shown(parts[-1] if parts else ""), length=len(path))
        return path

    def _lstat(self, path, name):
        try:
            return self.disk.lstat(path)
        except FileNotFoundError:
            raise Refusal("missing", name=names.shown(name)) from None
        except OSError:
            raise Refusal("unreadable", name=names.shown(name)) from None

    def _folder(self, path, name):
        status = self._lstat(path, name)
        if portable.redirecting(status):
            raise Refusal("symlink", name=names.shown(name))
        if not stat.S_ISDIR(status.st_mode):
            raise Refusal("not_a_folder", name=names.shown(name))
        return identity(status)

    def _folders(self, parts):
        """Check the folder and each part below it; returns what `_again` compares."""
        chain = []
        for depth in range(len(parts) + 1):
            path = self.path(parts[:depth], folder=True)
            chain.append((path, self._folder(path, parts[depth - 1] if depth else "")))
        return chain

    def _again(self, chain, path):
        """Every folder still has its type and identity, and the resolved path lies inside."""
        for folder, known in chain:
            try:
                found = self._folder(folder, "")
            except Refusal:
                found = None
            if found != known:
                raise Refusal("moved_while_reading")
        if not inside(self.disk.realpath(self.root), self.disk.realpath(path), self.fold, self.commonpath):
            raise Refusal("outside")

    # reading

    def _open(self, parts, flags):
        """A checked open file: `(fd, chain, path, status)`. The caller closes it and makes the last check."""
        path = self.path(parts)
        chain = self._folders(parts[:-1])
        name = names.shown(parts[-1])
        self.on_step("folders_checked", parts)
        before = self._lstat(path, parts[-1])
        self._refuse_file(before, name)
        self.on_step("file_checked", parts)
        try:
            fd = self.disk.open(path, flags)
        except OSError as error:
            code = "moved_while_reading" if error.errno in MOVED_ERRORS else "unreadable"
            raise Refusal(code, name=name) from None
        try:
            self.on_step("opened", parts)
            after = self.disk.fstat(fd)
            if stat.S_IFMT(after.st_mode) != stat.S_IFMT(before.st_mode) or identity(after) != identity(before):
                raise Refusal("moved_while_reading", name=name)
            self._refuse_file(after, name)
            return fd, chain, path, after
        except BaseException:
            self.disk.close(fd)
            raise

    def _same(self, path, known, name):
        """A path names the file it named, or `moved_while_reading`."""
        try:
            found = identity(self.disk.lstat(path))
        except (OSError, Refusal):
            found = None
        if found != known:
            raise Refusal("moved_while_reading", name=name)

    @staticmethod
    def _refuse_file(status, name):
        code = file_problem(status)
        if code:
            raise Refusal(code, name=name)

    def drain(self, fd, limit, tick=None):
        """At most `limit` bytes from here on."""
        out = []
        left = limit
        while left > 0:
            if tick:
                tick()
            try:
                piece = self.disk.read(fd, min(CHUNK, left))
            except OSError:
                raise Refusal("unreadable") from None
            if not piece:
                break
            out.append(piece)
            left -= len(piece)
        return b"".join(out)

    def open_regular(self, parts, limit, first_only=False, tick=None):
        """One in-memory copy of a regular file with one link, read once and returned after the last check.

        More than `limit` bytes is `over_cap`, unless `first_only` asks for the first `limit` bytes. `tick()` is called
        between pieces and may refuse, so a caller's clock can end a slow read.
        """
        parts = tuple(parts)
        fd, chain, path, status = self._open(parts, self.system.read_flags)
        try:
            data = self.drain(fd, limit if first_only else limit + 1, tick)
        finally:
            self.disk.close(fd)
        self.on_step("read", parts)
        self._again(chain, path)
        if len(data) > limit:
            raise Refusal("over_cap", name=names.shown(parts[-1]), limit=limit)
        return OneCopy(data, identity(status), status)

    def open_file(self, parts, append=False):
        """An `OpenFile` for reading and writing, or for appending, checked as a read is."""
        parts = tuple(parts)
        fd, chain, path, status = self._open(parts, self.system.append_flags if append else self.system.update_flags)
        try:
            self._again(chain, path)
        except BaseException:
            self.disk.close(fd)
            raise
        return OpenFile(self, parts, fd, identity(status))

    def status(self, parts):
        """What the system says of a path without opening it, its folders checked; `missing` when it is not there."""
        parts = tuple(parts)
        path = self.path(parts)
        chain = self._folders(parts[:-1])
        status = self._lstat(path, parts[-1] if parts else "")
        self._again(chain, path if parts and not portable.redirecting(status) else self.root)
        return status

    def identity_of(self, parts):
        """The identity of a regular file with one link."""
        status = self.status(parts)
        self._refuse_file(status, names.shown(parts[-1]))
        return identity(status)

    # listing

    def list_names(self, parts, limit=MAX_ENTRIES):
        """The raw names in a folder, in order; more than `limit` is refused."""
        parts = tuple(parts)
        chain = self._folders(parts)
        path = chain[-1][0]
        found = []
        try:
            for name in self.disk.entries(path):
                found.append(name)
                if len(found) > limit:
                    raise Refusal("too_many_entries", limit=limit)
        except OSError:
            raise Refusal("unreadable", name=names.shown(parts[-1] if parts else "")) from None
        self.on_step("listed", parts)
        self._again(chain, path)
        return sorted(found)

    def list_folder(self, parts, refused_names=(), limit=MAX_ENTRIES):
        """A `Listing`: entries that may be opened, `(shown name, code)` of each that may not, and how many leftovers.

        Nothing is opened. An entry is refused by its name, by what it is, or because two names are one after NFC and
        casefold.
        """
        parts = tuple(parts)
        chain = self._folders(parts)
        raw = self.list_names(parts, limit)
        kept = [name for name in raw if not names.is_leftover(name)]
        same = names.collisions(kept)
        entries, refused = [], []
        for name in kept:
            code, status = names.problem(name, refused_names), None
            if not code and name in same:
                code = "name_collision"
            if not code:
                code, status = self._entry(parts, name)
            if code:
                refused.append((names.shown(name), code))
            else:
                entries.append(Entry(name, names.nfc(name), status, identity(status)))
        self._again(chain, chain[-1][0])
        return Listing(entries, refused, len(raw) - len(kept))

    def _entry(self, parts, name):
        try:
            status = self._lstat(self.path(parts + (name,)), name)
        except Refusal as refusal:
            return refusal.code, None
        return file_problem(status), status

    # writing

    def write_all(self, fd, data):
        """Write every byte and force them to disk."""
        view = memoryview(data)
        try:
            while view:
                view = view[self.disk.write(fd, view):]
            self.disk.fsync(fd)
        except OSError:
            raise Refusal("write_failed") from None

    def create_exclusive(self, parts, data, mode=0o600):
        """Make a file that was not there, and write it once its folders and identity are checked again."""
        parts = tuple(parts)
        path = self.path(parts)
        chain = self._folders(parts[:-1])
        name = names.shown(parts[-1])
        self.on_step("folders_checked", parts)
        try:
            fd = self.disk.open(path, self.system.create_flags, mode)
        except FileExistsError:
            raise Refusal("exists", name=name) from None
        except OSError as error:
            code = "moved_while_reading" if error.errno in MOVED_ERRORS else "write_failed"
            raise Refusal(code, name=name) from None
        made = None
        try:
            made = self.disk.fstat(fd)
            self.on_step("created", parts)
            self._refuse_file(made, name)
            self._same(path, identity(made), name)
            self._again(chain, path)
            self.write_all(fd, data)
        except Refusal:
            self.disk.close(fd)
            self._drop(path, made)
            raise
        except BaseException:
            self.disk.close(fd)
            raise
        self.disk.close(fd)
        return Written(identity(made), self.disk.fsync_folder(chain[-1][0], self.system))

    def _drop(self, path, made):
        """Remove the file just made, if the path still names it."""
        try:
            found = self.disk.lstat(path)
            if made is not None and identity(found) == identity(made):
                self.disk.unlink(path)
        except (OSError, Refusal):
            return

    def replace_into(self, parts, name):
        """Give a file of ours its final name in the same folder, over whatever file or link has it."""
        parts = tuple(parts)
        path, target = self.path(parts), self.path(parts[:-1] + (name,))
        chain = self._folders(parts[:-1])
        shown = names.shown(name)
        known = self.identity_of(parts)
        self.on_step("folders_checked", parts)
        self._again(chain, path)
        try:
            self.disk.replace(path, target)
        except OSError:
            raise Refusal("replace_failed", name=shown) from None
        self._same(target, known, shown)
        self._again(chain, target)
        return Written(known, self.disk.fsync_folder(chain[-1][0], self.system))

    def make_folder(self, parts, mode=0o700):
        """Make a folder: True when made, False when a real folder was there."""
        parts = tuple(parts)
        path = self.path(parts, folder=True)
        chain = self._folders(parts[:-1])
        self.on_step("folders_checked", parts)
        made = True
        try:
            self.disk.mkdir(path, mode)
        except FileExistsError:
            made = False
        except OSError:
            raise Refusal("write_failed", name=names.shown(parts[-1])) from None
        self._folder(path, parts[-1])
        self._again(chain, path)
        return made

    # removing

    def remove_file(self, parts, known=None):
        """Remove a regular file with one link; with `known`, only that identity."""
        parts = tuple(parts)
        path = self.path(parts)
        chain = self._folders(parts[:-1])
        name = names.shown(parts[-1])
        found = self.identity_of(parts)
        if known is not None and found != known:
            raise Refusal("moved_while_reading", name=name)
        self.on_step("file_checked", parts)
        self._again(chain, path)
        try:
            self.disk.unlink(path)
        except OSError:
            raise Refusal("remove_failed", name=name) from None
        return self.disk.fsync_folder(chain[-1][0], self.system)

    def remove_folder(self, parts):
        """Remove an empty folder."""
        parts = tuple(parts)
        chain = self._folders(parts)
        self.on_step("folders_checked", parts)
        self._again(chain, chain[-1][0])
        try:
            self.disk.rmdir(chain[-1][0])
        except OSError:
            raise Refusal("remove_failed", name=names.shown(parts[-1] if parts else "")) from None
