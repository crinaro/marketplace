"""The project folder, the one output folder inside it, its mark, its key and its lock (design 3, 3.1, 3.3, 5.5).

`project_folder` is the one answer to "which folder", for the hook and the helper. A `Layout` is the output folder of one
plugin: the folder's name, the plugin's id and the mark are passed in. Everything on disk goes through the layout's walk.
The output folder is made in one order: the folder, its ignore file, then the folders in it. A folder of that name that does
not carry our mark is never touched.
"""

import ntpath
import os
import re
import stat
from collections import namedtuple

from readiness import names, portable, walk
from readiness.refusal import Refusal

PROJECT_VARIABLE = "CLAUDE_PROJECT_DIR"
HOME_VARIABLES = {"windows": ("USERPROFILE",)}
OTHER_HOME_VARIABLES = ("HOME",)

SOURCES, IMPORTS, EVIDENCE, REPORT = "sources", "imports", "evidence", "report"
SUBFOLDERS = (SOURCES, IMPORTS, EVIDENCE, REPORT)
KEY_NAME = "caller.key"
LOCK_NAME = "lock"
KEY_BYTES = 32
MARK = re.compile(r"^[a-z0-9][a-z0-9./ -]{2,79}$")
# The kinds of file written through a temporary: a store, the key, and a page (a report or the names page). Only these
# make a temporary's name one of ours (AI-SDLC review 412, F1): `.tmp-<any word>-<hex>` is a name anyone can give. 0.1.0
# wrote its pages as `report` and `scannames`: a leftover of those is still ours, to name and delete, and none is written
# now (review 414, N3). `\Z`, as `$` would match before a final newline (N4).
TEMPORARY_KINDS = ("key", "store", "page")
LEGACY_KINDS = ("report", "scannames")
TEMPORARY = re.compile(r"\A\.tmp-(key|store|page|report|scannames)-([0-9a-f]{8})\Z")
MARK_BYTES = 4096
MAX_MARKED = 2000
SCAN_DEPTH = 16
SCAN_ENTRIES = 10000

KEY_REPAIRS = ("key_missing", "key_format", "key_owner", "key_mode", "symlink", "hard_link")

Project = namedtuple("Project", "path home_checked owner_checked")
Standing = namedtuple("Standing", "state ignore")
Prepared = namedtuple("Prepared", "created ignore_rewritten made readers")


# the project folder


def project_folder(environ, disk=None, pathmod=os.path):
    """The project folder, absolute and resolved: the host's variable, or a refusal. Never a payload's own folder."""
    disk = disk or walk.Disk()
    value = environ.get(PROJECT_VARIABLE, "")
    if not value:
        raise Refusal("project_folder_absent")
    if "\0" in value or not pathmod.isabs(value) or (pathmod is ntpath and not pathmod.splitdrive(value)[0]):
        raise Refusal("project_folder_relative")
    path = disk.realpath(value)
    try:
        status = disk.lstat(path)
    except OSError:
        raise Refusal("project_folder_missing") from None
    if portable.redirecting(status) or not stat.S_ISDIR(status.st_mode):
        raise Refusal("project_folder_missing")
    return path


def home_folder(environ, system=None):
    """The home folder the environment names, or None when it names none."""
    system = system or portable.here()
    for variable in HOME_VARIABLES.get(system.name, OTHER_HOME_VARIABLES):
        value = environ.get(variable, "")
        if value and os.path.isabs(value):
            return value
    return None


def is_share_root(path, pathmod=os.path):
    """Whether a path is the root of a network share."""
    drive, rest = pathmod.splitdrive(path)
    if pathmod.normcase("/") == "/" or path[:2].replace("/", "\\") != "\\\\":
        return False
    parts = [part for part in re.split(r"[\\/]", drive + rest) if part]
    if parts[:1] in (["?"], ["."]):
        if parts[1:2] != ["UNC"]:
            return False
        parts = parts[2:]
    return len(parts) <= 2


def check_project(path, home, system=None, disk=None, pathmod=os.path, ismount=os.path.ismount):
    """Refuse a disk or share root, the home folder, and a folder of another user; returns a `Project`.

    `home` is None when no home folder is known, and `owner_checked` is False where the system keeps no owner: both are
    said to the person, never passed over.
    """
    system = system or portable.here()
    disk = disk or walk.Disk()
    if is_share_root(path, pathmod):
        raise Refusal("share_root")
    if pathmod.dirname(path) == path or ismount(path):
        raise Refusal("disk_root")
    status = disk.lstat(path)
    home_checked = False
    if home:
        home_checked = True
        resolved = disk.realpath(home)
        if pathmod.normcase(resolved) == pathmod.normcase(path) or _same_folder(disk, resolved, status):
            raise Refusal("home_folder")
    owned = system.owned(status)
    if owned is False:
        raise Refusal("not_owned")
    return Project(path, home_checked, owned is not None)


def _same_folder(disk, other, status):
    try:
        return walk.identity(disk.lstat(other)) == walk.identity(status)
    except (OSError, Refusal):
        return False


# the output folder


class Layout:
    """`<project>/<folder_name>/{.gitignore,sources,imports,evidence,report}` of one plugin."""

    def __init__(self, project, folder_name, plugin_id, mark, system=None, disk=None, on_step=None):
        if names.check(folder_name) != folder_name or not MARK.match(mark):
            raise ValueError("a folder name or mark that could not be ours")
        self.project = project
        self.folder_name = folder_name
        self.plugin_id = plugin_id
        self.mark = mark
        self.system = system or portable.here()
        self.disk = disk or walk.Disk()
        self.walk = walk.Walk(project, self.system, self.disk, on_step=on_step)
        self.scan_walk = walk.Walk(project, self.system, self.disk, depth=SCAN_DEPTH)

    @property
    def path(self):
        """The output folder's full path, to show a person."""
        return os.path.join(self.project, self.folder_name)

    def parts(self, *inside):
        """Parts below the project folder, for the walk."""
        return (self.folder_name,) + inside

    @property
    def ignore_bytes(self):
        """The whole content of our ignore file."""
        return b"# " + self.mark.encode("ascii") + b"\n*\n"

    @property
    def mark_line(self):
        return self.mark.encode("ascii") + b"\n"

    def put(self, folder, name, kind, data, token_bytes):
        """Write a file of ours whole: a temporary, forced to disk, then given its name. `data` carries the mark first."""
        temporary = temporary_name(kind, token_bytes)
        self.walk.create_exclusive(self.parts(folder, temporary), data)
        return self.walk.replace_into(self.parts(folder, temporary), name)


def temporary_name(kind, token_bytes):
    """A name of the fixed pattern for a file that has not got its own yet."""
    name = ".tmp-" + kind + "-" + token_bytes(4).hex()
    if kind not in TEMPORARY_KINDS or not TEMPORARY.match(name):
        raise ValueError("a temporary's kind is one of TEMPORARY_KINDS")
    return name


def carries_mark(data, mark):
    """Whether a file's first bytes are ours: a marker line, our ignore file, our JSON line or our HTML."""
    line = data.split(b"\n", 1)[0]
    ours = mark.encode("ascii")
    return (line in (ours, b"# " + ours) or line.startswith(b'{"marker":"' + ours + b'"')
            or line.startswith(b"<!doctype html><!-- " + ours + b" -->"))


def evidence_marked(layout):
    """Whether any file in the evidence folder carries our mark. A system's file named from another (`._X`, `~$X`) is not
    opened, as in the listing (AI-SDLC review 413, item 1)."""
    try:
        found = layout.walk.list_names(layout.parts(EVIDENCE), MAX_MARKED)
    except Refusal:
        return False
    for name in found:
        if names.is_leftover(name, names.OTHER_LEFTOVERS):
            continue
        try:
            copy = layout.walk.open_regular(layout.parts(EVIDENCE, name), MARK_BYTES, first_only=True)
        except Refusal:
            continue
        if carries_mark(copy.data, layout.mark):
            return True
    return False


def ignore_state(layout):
    """Our ignore file, byte for byte: exact, altered (ours, changed), missing, or foreign."""
    try:
        data = layout.walk.open_regular(layout.parts(names.IGNORE_NAME), MARK_BYTES, first_only=True).data
    except Refusal as refusal:
        return "missing" if refusal.code == "missing" else "foreign"
    if data == layout.ignore_bytes:
        return "exact"
    return "altered" if carries_mark(data, layout.mark) else "foreign"


def look(layout):
    """What stands where the output folder goes, touching nothing: absent, empty or ours; anything else refuses.

    `folder_taken` when it is a link, is not a folder, or holds anything while neither its ignore file nor a file in its
    evidence folder carries our mark.
    """
    try:
        status = layout.walk.status(layout.parts())
    except Refusal as refusal:
        if refusal.code != "missing":
            raise
        return Standing("absent", "missing")
    if portable.redirecting(status):
        raise Refusal("folder_taken", why="link")
    if not stat.S_ISDIR(status.st_mode):
        raise Refusal("folder_taken", why="not a folder")
    if not layout.walk.list_names(layout.parts()):
        return Standing("empty", "missing")
    ignore = ignore_state(layout)
    if ignore in ("exact", "altered"):
        return Standing("ours", ignore)
    if evidence_marked(layout):
        return Standing("ours", "missing" if ignore == "missing" else "altered")
    raise Refusal("folder_taken", why="not ours")


def check_ignore(layout):
    """Before every write: our ignore file is there, byte for byte."""
    state = ignore_state(layout)
    if state != "exact":
        raise Refusal("ignore_missing" if state == "missing" else "ignore_altered")


def restore_ignore(layout, store_is_ours):
    """Write a missing ignore file again, only beside a store whose content is ours: True when it was written."""
    state = ignore_state(layout)
    if state == "exact":
        return False
    if state != "missing":
        raise Refusal("ignore_altered")
    if not store_is_ours(layout):
        raise Refusal("ignore_missing")
    layout.walk.create_exclusive(layout.parts(names.IGNORE_NAME), layout.ignore_bytes)
    return True


def prepare(layout, store_is_ours, host_names=names.HOST_NAMES, created_by_us=None):
    """Make the output folder, or check the one that is ours, and return a `Prepared`.

    The folder, then the ignore file, then the folders in it. An empty folder the person made is removed and made again, so
    that we made the one in use. `store_is_ours(layout)` says whether the store's content was checked and is ours;
    `created_by_us` is what the store recorded of an earlier start, for a system that keeps no owner.
    """
    standing = look(layout)
    created = standing.state != "ours"
    if standing.state == "empty":
        layout.walk.remove_folder(layout.parts())
    rewritten = False
    if created:
        if not layout.walk.make_folder(layout.parts()):
            raise Refusal("folder_taken", why="not ours")
        layout.walk.create_exclusive(layout.parts(names.IGNORE_NAME), layout.ignore_bytes)
    else:
        rewritten = restore_ignore(layout, store_is_ours)
    refuse_instruction_names(layout, host_names)
    made = [name for name in SUBFOLDERS if layout.walk.make_folder(layout.parts(name))]
    readers = layout.system.who_can_read(layout.walk.status(layout.parts()), created_by_us=created or created_by_us)
    return Prepared(created, rewritten, made, readers)


def refuse_instruction_names(layout, host_names=names.HOST_NAMES):
    """Refuse any name inside the output folder that a host or git takes instructions from, but our own ignore file.

    Names are compared after NFC and casefold, at every depth; links are not followed. For start and for every register,
    consent and token call.
    """
    waiting = [layout.parts()]
    seen = 0
    while waiting:
        parts = waiting.pop()
        for name in layout.scan_walk.list_names(parts, SCAN_ENTRIES):
            seen += 1
            if seen > SCAN_ENTRIES:
                raise Refusal("too_many_entries", limit=SCAN_ENTRIES)
            ours = parts == layout.parts() and name == names.IGNORE_NAME
            if not ours and names.is_one_of(name, host_names):
                nested = names.is_one_of(name, (names.IGNORE_NAME,))
                raise Refusal("nested_ignore" if nested else "instruction_name", name=names.shown(name))
            if _is_folder(layout, parts + (name,)):
                waiting.append(parts + (name,))


def _is_folder(layout, parts):
    """Whether a listed entry is a real folder; one whose name cannot be walked refuses, since it cannot be looked into."""
    try:
        status = layout.disk.lstat(os.path.join(layout.project, *parts))
    except FileNotFoundError:
        return False
    except OSError:
        raise Refusal("unreadable", name=names.shown(parts[-1])) from None
    if not stat.S_ISDIR(status.st_mode) or portable.redirecting(status):
        return False
    layout.scan_walk.path(parts, folder=True)
    return True


# the lock


class Lock:
    """The lock this session holds; `check` before every append."""

    def __init__(self, layout, opened):
        self.layout = layout
        self._opened = opened

    def check(self):
        """Refuse when the lock was given back, or its path names another file now."""
        if self._opened is None or not self._opened.same():
            raise Refusal("lock_lost")

    def release(self):
        """Give the lock back and close the file, so that it can be removed."""
        if self._opened is None:
            return
        opened, self._opened = self._opened, None
        try:
            self.layout.system.unlock(opened.fd)
        finally:
            opened.close()


def take_lock(layout):
    """The lock on the evidence folder, or a refusal: `lock_held` when another session has it.

    The mark is read before locking. After locking, the path must still name the open file; if not, once more, then refuse.
    """
    for _ in range(2):
        opened = _open_lock(layout)
        try:
            if not layout.system.lock(opened.fd):
                raise Refusal("lock_held")
            lock = Lock(layout, opened)
            if opened.same():
                if opened.size() < len(layout.mark_line):
                    _complete(opened, layout.mark_line)
                return lock
        except BaseException:
            opened.close()
            raise
        lock.release()
    raise Refusal("lock_replaced")


def _open_lock(layout):
    parts = layout.parts(EVIDENCE, LOCK_NAME)
    try:
        layout.walk.create_exclusive(parts, layout.mark_line)
    except Refusal as refusal:
        if refusal.code != "exists":
            raise
    opened = layout.walk.open_file(parts)
    try:
        data = opened.read(len(layout.mark_line) + 1)
        if not layout.mark_line.startswith(data):
            raise Refusal("lock_not_ours")
        layout.walk.disk.seek(opened.fd, 0)
    except BaseException:
        opened.close()
        raise
    return opened


def _complete(opened, line):
    """Finish a lock file whose writing was cut off; the lock is held."""
    opened.walk.disk.seek(opened.fd, 0)
    opened.walk.write_all(opened.fd, line)


# the key


def key_content(layout, key):
    """The key file's bytes: the marker line, then 64 hex digits."""
    return layout.mark_line + key.hex().encode("ascii") + b"\n"


def read_key(layout):
    """The key, read by the walk: one link, the exact length and form, and owner and mode where the system has them."""
    length = len(layout.mark_line) + 2 * KEY_BYTES + 1
    try:
        copy = layout.walk.open_regular(layout.parts(EVIDENCE, KEY_NAME), length)
    except Refusal as refusal:
        codes = {"missing": "key_missing", "over_cap": "key_format"}
        raise Refusal(codes.get(refusal.code, refusal.code)) from None
    digits = copy.data[len(layout.mark_line):-1]
    if not re.match(rb"^[0-9a-f]{64}\Z", digits):
        raise Refusal("key_format")
    key = bytes.fromhex(digits.decode("ascii"))
    if copy.data != key_content(layout, key):
        raise Refusal("key_format")
    if layout.system.owned(copy.status) is False:
        raise Refusal("key_owner")
    if layout.system.private(copy.status) is False:
        raise Refusal("key_mode")
    return key


def ensure_key(layout, lock, token_bytes):
    """With the lock held: "kept", "made", or "replaced" for a key that was torn, linked, or readable by others."""
    lock.check()
    try:
        read_key(layout)
        return "kept"
    except Refusal as refusal:
        if refusal.code not in KEY_REPAIRS:
            raise
        done = "made" if refusal.code == "key_missing" else "replaced"
    layout.put(EVIDENCE, KEY_NAME, "key", key_content(layout, token_bytes(KEY_BYTES)), token_bytes)
    read_key(layout)
    return done
