"""The one module that touches the disk to look (design 10.3). Every step opens from its parent's handle and follows no link.

A folder is opened from the handle of the folder above it, and what is checked (its owner, its volume, whether it is only a
cloud placeholder) is read from that same handle before it is listed. So a folder swapped for a link in between cannot be
listed. `System` is every system call made here; a test passes its own and counts.
"""

import errno
import os
import stat
from collections import namedtuple

PLACEHOLDER = 0x40000000  # SF_DATALESS: the content is not on this disk
CHUNK, PIECE = 1 << 16, 1 << 20

Entry = namedtuple("Entry", "name kind")
FOLDER, FILE, LINK, OTHER = "folder", "file", "link", "other"


def flags(*names):
    """The named `os` flags together. A system without one still starts the helper, which then says it is not a Mac."""
    wanted = 0
    for name in ("O_NOFOLLOW", "O_CLOEXEC") + names:
        wanted |= getattr(os, name, 0)
    return wanted


class Unread(Exception):
    """Something that was not read, with its result code."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class System:
    """The system calls the look makes."""

    def open(self, name, flags, parent=None):
        return os.open(name, flags, dir_fd=parent)

    def close(self, handle):
        os.close(handle)

    def fstat(self, handle):
        return os.fstat(handle)

    def lstat(self, name, parent):
        return os.stat(name, dir_fd=parent, follow_symlinks=False)

    def read(self, handle, size):
        return os.read(handle, size)

    def readlink(self, name, parent):
        return os.readlink(name, dir_fd=parent)

    def listing(self, handle):
        with os.scandir(handle) as found:
            for entry in found:
                yield entry

    def user(self):
        return os.geteuid()


def code_of(error):
    """The result code of a system error."""
    if error.errno in (errno.ENOENT, errno.ENOTDIR):
        return "absent"
    if error.errno in (errno.ELOOP, errno.EMLINK):
        return "link"
    if error.errno in (errno.EACCES, errno.EPERM):
        return "refused"
    return "error"


def kind_of(mode):
    """What an entry is, by its mode."""
    if stat.S_ISLNK(mode):
        return LINK
    if stat.S_ISDIR(mode):
        return FOLDER
    return FILE if stat.S_ISREG(mode) else OTHER


class Disk:
    """Opens, lists and reads by handle."""

    def __init__(self, system=None):
        self.system = system or System()

    def _open(self, name, flags, parent):
        try:
            return self.system.open(name, flags, parent)
        except OSError as error:
            code = code_of(error)
            if code == "absent" and error.errno == errno.ENOTDIR and self.is_link(name, parent):
                code = "link"
            raise Unread(code) from None

    def is_link(self, name, parent):
        """Whether a name is a link; a name that cannot be asked about is not said to be one."""
        try:
            return stat.S_ISLNK(self.system.lstat(name, parent).st_mode)
        except OSError:
            return False

    def folder(self, path):
        """A handle on an absolute path, opened one part at a time from the root, no part of it a link."""
        handle = self._open("/", flags("O_DIRECTORY"), None)
        for part in [part for part in path.split("/") if part]:
            try:
                following = self._open(part, flags("O_DIRECTORY"), handle)
            finally:
                self.system.close(handle)
            handle = following
        return handle

    def checked(self, path, volume=None):
        """A handle on a folder to list: on this volume, this user's, and really on the disk, each read from the handle."""
        handle = self.folder(path)
        try:
            found = self.system.fstat(handle)
            if volume is not None and found.st_dev != volume:
                raise Unread("other_volume")
            if found.st_uid != self.system.user():
                raise Unread("other_owner")
            if getattr(found, "st_flags", 0) & PLACEHOLDER:
                raise Unread("placeholder")
        except OSError:
            self.system.close(handle)
            raise Unread("error") from None
        except Unread:
            self.system.close(handle)
            raise
        return handle

    def close(self, handle):
        self.system.close(handle)

    def volume(self, handle):
        """The volume an open folder is on."""
        return self.system.fstat(handle).st_dev

    def entries(self, handle, limit):
        """At most `limit` entries of an open folder, as `(name, kind)`; a name that is not text is left out."""
        found = []
        try:
            for entry in self.system.listing(handle):
                if len(found) >= limit:
                    break
                try:
                    entry.name.encode("utf-8")
                except UnicodeEncodeError:
                    continue
                if entry.is_symlink():
                    kind = LINK
                elif entry.is_dir(follow_symlinks=False):
                    kind = FOLDER
                else:
                    kind = FILE if entry.is_file(follow_symlinks=False) else OTHER
                found.append(Entry(entry.name, kind))
        except OSError as error:
            raise Unread(code_of(error)) from None
        return found

    def exists(self, path, kinds=(FILE, FOLDER)):
        """Whether something of these kinds has this name, asked without opening it. Its folders are opened by handle."""
        parent, _, name = path.rpartition("/")
        try:
            handle = self.folder(parent)
        except Unread:
            return False
        try:
            return kind_of(self.system.lstat(name, handle).st_mode) in kinds
        except OSError:
            return False
        finally:
            self.system.close(handle)

    def step(self, path):
        """What a path's last name is: a link's own text, "" for anything else that is there, None when it is not."""
        parent, _, name = path.rpartition("/")
        try:
            handle = self.folder(parent)
        except Unread:
            return None
        try:
            return self.system.readlink(name, handle) if kind_of(self.system.lstat(name, handle).st_mode) == LINK else ""
        except OSError:
            return None
        finally:
            self.system.close(handle)

    def _regular(self, path, mine):
        """A handle on an ordinary file that is really on the disk, with no link on the way and one name, and its state.
        `mine` True refuses a file another user owns."""
        parent, _, name = path.rpartition("/")
        folder = self.folder(parent)
        try:
            handle = self._open(name, flags("O_NONBLOCK"), folder)
        finally:
            self.system.close(folder)
        try:
            state = self.system.fstat(handle)
            if not stat.S_ISREG(state.st_mode):
                raise Unread("not_a_file")
            if state.st_nlink > 1:
                raise Unread("link")
            if mine and state.st_uid != self.system.user():
                raise Unread("other_owner")
            if getattr(state, "st_flags", 0) & PLACEHOLDER:
                raise Unread("placeholder")
        except OSError as error:
            self.system.close(handle)
            raise Unread(code_of(error)) from None
        except Unread:
            self.system.close(handle)
            raise
        return handle, state

    def read(self, path, cap, mine=None):
        """The bytes of one settings file, no larger than `cap` and the same before and after."""
        handle, before = self._regular(path, mine)
        try:
            if before.st_size > cap:
                raise Unread("too_large")
            data = b""
            while len(data) <= cap:
                piece = self.system.read(handle, CHUNK)
                if not piece:
                    break
                data += piece
            after = self.system.fstat(handle)
        except OSError as error:
            raise Unread(code_of(error)) from None
        finally:
            self.system.close(handle)
        if len(data) > cap:
            raise Unread("too_large")
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or len(data) != after.st_size:
            raise Unread("changing")
        return data

    def pieces(self, path, size=PIECE):
        """The bytes of one file of this user's, a piece at a time, up to the size it has now; it may go on growing."""
        handle, state = self._regular(path, True)
        try:
            left = state.st_size
            while left > 0:
                piece = self.system.read(handle, min(size, left))
                if not piece:
                    break
                left -= len(piece)
                yield piece
        except OSError as error:
            raise Unread(code_of(error)) from None
        finally:
            self.system.close(handle)

    def dated(self, path, limit):
        """What a folder of this user's holds, as `(name, kind, when last written)`."""
        handle, found = self.checked(path), []
        try:
            for entry in self.entries(handle, limit):
                try:
                    found.append((entry.name, entry.kind, self.system.lstat(entry.name, handle).st_mtime))
                except OSError:
                    continue
        finally:
            self.system.close(handle)
        return found
