"""The one place a settings file is changed (part 2 design 2.3): read, compared, written beside, then renamed over the old one.

A step names a file, the bytes it must hold now and the bytes it is to hold; None is "no such file". Steps are made together
or not at all. A file that is a link, is not the person's, or changed since it was read is left as it is. No copy of a
settings file is kept on the disk, because one can hold a key.
"""

import os
import stat
from collections import namedtuple

from reach.disk import Disk, Unread, flags
from reach.refusal import Refusal

CAP = 2 << 20
OWN_FOLDER = ".claude"
Step = namedtuple("Step", "path before after")

CHANGED = "A settings file is not as it was when this was planned, so nothing was changed. Run /ai-readiness:check again."
UNREADABLE = ("A settings file is a link, belongs to another account, or could not be read, so nothing was changed. Use the steps by hand in "
              "the report.")
FAILED = "A settings file could not be written, so nothing was changed. Use the steps by hand in the report."
HALF = ("One of two settings files was changed, and the other could not be. The first could not be put back. Look at "
        ".claude/settings.local.json in the open project and at settings.json in your settings folder.")


def read(path, disk=None):
    """The bytes of a settings file, or None when there is none."""
    try:
        return (disk or Disk()).read(path, CAP, True)
    except Unread as unread:
        if unread.code == "absent":
            return None
        raise Refusal("settings_unreadable", UNREADABLE) from None


def _folder(path, make):
    """A handle on the folder a file is in, and whether it was made now."""
    parent, made = path.rpartition("/")[0], False
    try:
        return Disk().folder(parent), made
    except Unread as unread:
        above, _, name = parent.rpartition("/")
        if unread.code != "absent" or not make or name != OWN_FOLDER:
            raise
    handle = Disk().folder(above)
    try:
        os.mkdir(name, 0o755, dir_fd=handle)
    finally:
        os.close(handle)
    return Disk().folder(parent), True


def _new(folder, name, data, mode):
    """A new file beside the old one, read back before it is used."""
    handle = os.open(name, flags("O_RDWR", "O_CREAT", "O_EXCL"), 0o600, dir_fd=folder)
    try:
        left = data
        while left:
            left = left[os.write(handle, left):]
        os.fchmod(handle, mode)
        os.fsync(handle)
        os.lseek(handle, 0, os.SEEK_SET)
        back = b""
        while len(back) <= len(data):
            piece = os.read(handle, 1 << 16)
            if not piece:
                break
            back += piece
        if back != data:
            raise OSError("not as written")
    finally:
        os.close(handle)


def _put(step, token):
    """One step; returns the folder made for it, or None. The file is compared again just before it is replaced."""
    folder, made = _folder(step.path, step.after is not None)
    parent, _, name = step.path.rpartition("/")
    temporary = ".%s.ai-readiness-%s.tmp" % (name, token(8).hex())
    try:
        if os.fstat(folder).st_uid != os.geteuid():
            raise Refusal("settings_unreadable", UNREADABLE)
        if step.after is None:
            if read(step.path) != step.before:
                raise Refusal("settings_changed", CHANGED)
            os.unlink(name, dir_fd=folder)
            return None
        mode = 0o600 if step.before is None else stat.S_IMODE(os.stat(name, dir_fd=folder, follow_symlinks=False).st_mode)
        try:
            _new(folder, temporary, step.after, mode)
            if read(step.path) != step.before:
                raise Refusal("settings_changed", CHANGED)
            os.rename(temporary, name, src_dir_fd=folder, dst_dir_fd=folder)
        except BaseException:
            try:
                os.unlink(temporary, dir_fd=folder)
            except OSError:
                pass
            if made:
                _remove([parent])
            raise
    finally:
        os.close(folder)
    return parent if made else None


def back(steps):
    """The steps that undo these, last first."""
    return [Step(step.path, step.after, step.before) for step in reversed(steps)]


def make(steps, token, made=()):
    """Every step, or none: each file is compared first, and a step that fails puts back the ones before it. `made` are folders
    an earlier call made, removed at the end when they are empty. Returns the folders made now."""
    for step in steps:
        if read(step.path) != step.before:
            raise Refusal("settings_changed", CHANGED)
    done, folders = [], []
    try:
        for step in steps:
            new = _put(step, token)
            done.append(step)
            folders += [new] if new else []
    except (OSError, Unread, Refusal) as error:
        try:
            for step in back(done):
                _put(step, token)
            _remove(folders)
        except (OSError, Unread, Refusal):
            raise Refusal("settings_half", HALF) from None
        if isinstance(error, Refusal):
            raise
        raise Refusal("settings_failed", FAILED) from None
    _remove(made)
    return folders


def _remove(folders):
    """Folders this made, when nothing is in them."""
    for path in folders:
        try:
            above, _, name = path.rpartition("/")
            handle = Disk().folder(above)
            try:
                os.rmdir(name, dir_fd=handle)
            finally:
                os.close(handle)
        except (OSError, Unread):
            continue
