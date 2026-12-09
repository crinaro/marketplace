"""Every name that one operating system has and another lacks, looked up once (design 3.3).

Owes the rest of the package one set of words for: a lock that does not wait, who owns a file, the flags a file is opened
with, forcing a folder to disk, who can read a folder, whether a path part redirects, how long a path may be, and byte
streams. `here()` is the running system; `System(...)` takes the facts as arguments, so both kinds are tested anywhere.
No other module imports `fcntl` or `msvcrt`, or names a flag or call that one system lacks.
"""

import errno
import functools
import os
import stat
import sys

from readiness.refusal import Refusal


class Native:
    """The two lock modules; each system has one of them."""

    try:
        import fcntl
    except ImportError:
        fcntl = None
    try:
        import msvcrt
    except ImportError:
        msvcrt = None


NAMES = {"darwin": "macos", "win32": "windows"}
TRIED = ("macos",)
LOCK_OFFSET = 1 << 30
WINDOWS_FILE_PATH = 259
WINDOWS_FOLDER_PATH = 247

REPARSE_ATTRIBUTE = 0x400
TAG_SYMLINK = 0xA000000C
TAG_MOUNT_POINT = 0xA0000003
TAG_NAME_SURROGATE = 0x20000000

# The first micro release of each line whose os.mkdir(mode=0o700) limits a new Windows folder: the os.mkdir pages of 3.9, 3.10
# and 3.12, the change log of 3.11. A later line has it from its first final release.
PRIVATE_MKDIR = {(3, 9): 20, (3, 10): 15, (3, 11): 10, (3, 12): 4}
PRIVATE_MKDIR_SINCE = (3, 13)

LIMITED = "limited"
NOT_LIMITED = "not limited"
NOT_KNOWN = "not known"


class System:
    """One system's facts. Every argument has the running system's value; a test passes another's."""

    def __init__(self, platform=sys.platform, version=sys.version_info, os_names=os, file_lock=Native.fcntl,
                 byte_lock=Native.msvcrt):
        self.name = NAMES.get(platform, "linux" if platform.startswith("linux") else "other")
        self.tried = self.name in TRIED
        self.version = tuple(version)
        self._file_lock = file_lock
        self._byte_lock = byte_lock
        self._user = getattr(os_names, "geteuid", None)
        self._binary = getattr(os_names, "O_BINARY", 0)
        extra = 0
        for flag in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY", "O_NOINHERIT", "O_CLOEXEC"):
            extra |= getattr(os_names, flag, 0)
        self.read_flags = os.O_RDONLY | extra
        self.update_flags = os.O_RDWR | extra
        self.append_flags = os.O_RDWR | os.O_APPEND | extra
        self.create_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | extra

    def user(self):
        """The current user's number, or None where the system has none."""
        return self._user() if self._user else None

    def owned(self, status):
        """True or False where the system says who owns a file, else None."""
        user = self.user()
        return None if user is None else status.st_uid == user

    def private(self, status):
        """Whether a file's mode keeps others out, or None where the mode does not say."""
        return None if not self._user else not status.st_mode & 0o077

    def lock(self, fd):
        """Take the exclusive lock on an open file without waiting: True, or False when another holds it."""
        try:
            if self._file_lock:
                self._file_lock.flock(fd, self._file_lock.LOCK_EX | self._file_lock.LOCK_NB)
            elif self._byte_lock:
                self._one_byte(fd, self._byte_lock.LK_NBLCK)
            else:
                raise Refusal("lock_unavailable")
        except OSError as error:
            if error.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
                return False
            raise Refusal("lock_unavailable") from None
        return True

    def unlock(self, fd):
        """Give the lock back; closing the file does too."""
        try:
            if self._file_lock:
                self._file_lock.flock(fd, self._file_lock.LOCK_UN)
            elif self._byte_lock:
                self._one_byte(fd, self._byte_lock.LK_UNLCK)
        except OSError:
            raise Refusal("lock_unavailable") from None

    def _one_byte(self, fd, what):
        """Lock or unlock one byte far past the content, since such a lock also stops others reading what it covers."""
        place = os.lseek(fd, 0, os.SEEK_CUR)
        try:
            os.lseek(fd, LOCK_OFFSET, os.SEEK_SET)
            self._byte_lock.locking(fd, what, 1)
        finally:
            os.lseek(fd, place, os.SEEK_SET)

    def fsync_folder(self, path):
        """Force a folder's entries to disk: True, or False where the system refuses to."""
        try:
            fd = os.open(path, os.O_RDONLY)
        except OSError:
            return False
        try:
            os.fsync(fd)
        except OSError:
            return False
        finally:
            os.close(fd)
        return True

    def mkdir_limits_access(self):
        """Whether this Python's `os.mkdir(path, 0o700)` limits who can read the folder, on this system."""
        if self._user:
            return True
        line = self.version[:2]
        if line in PRIVATE_MKDIR:
            return self.version[2] >= PRIVATE_MKDIR[line]
        if line < PRIVATE_MKDIR_SINCE:
            return False
        return line > PRIVATE_MKDIR_SINCE or self.version[2] > 0 or self.version[3:4] in ((), ("final",))

    def who_can_read(self, status, created_by_us=None):
        """Who can read a folder: limited, not limited or not known. With no owner to ask, it rests on who made it."""
        if self._user:
            return LIMITED if self.owned(status) and self.private(status) else NOT_LIMITED
        if not created_by_us:
            return NOT_KNOWN
        return LIMITED if self.mkdir_limits_access() else NOT_LIMITED

    def path_fits(self, path, folder=False):
        """Whether the system can open a path of this length."""
        if self.name != "windows":
            return True
        units = len(path.encode("utf-16-le", "surrogatepass")) // 2
        return units <= (WINDOWS_FOLDER_PATH if folder else WINDOWS_FILE_PATH)

    def byte_streams(self, streams=None):
        """Standard input and output, or the streams given, as byte streams with no line-end translation."""
        out = []
        for stream in streams or (sys.stdin, sys.stdout):
            raw = getattr(stream, "buffer", stream)
            if self._byte_lock and self._binary:
                self._byte_lock.setmode(raw.fileno(), self._binary)
            out.append(raw)
        return tuple(out)


def redirecting(status):
    """Whether an `lstat` result is a link, or a reparse point that stands for another name, or one that does not say."""
    if stat.S_ISLNK(status.st_mode):
        return True
    tag = getattr(status, "st_reparse_tag", 0)
    if tag in (TAG_SYMLINK, TAG_MOUNT_POINT) or tag & TAG_NAME_SURROGATE:
        return True
    return bool(getattr(status, "st_file_attributes", 0) & REPARSE_ATTRIBUTE) and not tag


@functools.lru_cache(maxsize=None)
def here():
    """The running system, looked up once."""
    return System()
