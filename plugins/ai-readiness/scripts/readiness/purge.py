"""What is ours in the output folder, and taking it away (design 5.5, Deletion).

`files_list` says and `delete_all` does. Neither opens a store: a file is ours by the mark its first bytes carry, or because
it is empty or cut off inside the mark and has one of the fixed names. Only the evidence and report folders are looked into,
by the walk; a link, a hard link, another user's file and a file without the mark stay, and are listed. So does a file a
system writes by itself (`names.is_leftover`), named and never opened: deletion takes only what this plugin wrote (0.1.1).
The person's own two folders are never looked into.

Order of going: reports, evidence, the key, the lock (given back first), the folders that are empty, and the ignore file only
when nothing else is left. Results are codes and shown names; the words are another module's.
"""

import re
from collections import namedtuple

from readiness import folders, names, walk
from readiness.refusal import Refusal

LOOKED_INTO = (folders.REPORT, folders.EVIDENCE)
PERSONS = (folders.SOURCES, folders.IMPORTS)
OUTPUT = "output_folder"
FIXED_NAMES = {
    folders.EVIDENCE: re.compile(r"^run-[1-9][0-9]{0,5}\.jsonl\Z"),
    folders.REPORT: re.compile(r"^(report|evidence)-[1-9][0-9]{0,5}\.html\Z"),
}
# The names this plugin gives, and the folders it makes: saying one says nothing of the person's (AI-SDLC review 408, M1).
OWN_NAMES = frozenset((folders.KEY_NAME, folders.LOCK_NAME, names.IGNORE_NAME, "scan-names.html", "ai-readiness")
                      + folders.SUBFOLDERS)
# In place of a name that is not ours, in what `files_list` and `delete_all` return (review 408, L3).
UNNAMED = "(not named)"
NOT_REACHED = ("sync", "backups", "host_transcripts", "provider_retention", "copies_by_build_deploy_or_git")

OURS, NOT_OURS, REFUSED = "ours", "not_ours", "refused"
GONE, KEPT, NOT_THERE, NOT_OUR_IGNORE, LEFT = "removed", "kept", "missing", "not_ours", "could_not"

Item = namedtuple("Item", "kind folder raw shown bytes code identity")
Listed = namedtuple("Listed", "state ours not_ours could_not not_reached")
Deleted = namedtuple("Deleted", "state removed not_ours could_not folders_removed folders_kept ignore not_reached")


def beginnings(layout):
    """The first bytes of each kind of file of ours; a temporary of any kind starts with one of them."""
    mark = layout.mark.encode("ascii")
    return (layout.mark_line, b'{"marker":"' + mark + b'"', b"<!doctype html><!-- " + mark + b" -->")


def fixed_name(folder, name):
    """Whether a name is one we give a file in this folder."""
    if folder == folders.EVIDENCE and name in (folders.KEY_NAME, folders.LOCK_NAME):
        return True
    return bool(FIXED_NAMES[folder].match(name) or folders.TEMPORARY.match(name))


def our_name(name):
    """Whether a name is one this plugin gives, or a fixed one a system writes by itself (`.DS_Store`, never `._X` or `~$X`,
    which repeat the person's own name X; AI-SDLC review 409, item 1): the only names said of a file that is not one the
    person agreed to."""
    return (name in OWN_NAMES or bool(folders.TEMPORARY.match(name)) or any(fixed.match(name) for fixed in FIXED_NAMES.values())
            or name in names.LEFTOVER_NAMES or name in names.OTHER_LEFTOVERS)


def sayable(path):
    """Whether every part of a shown name or path is `our_name`."""
    parts = [part for part in path.split("/") if part]
    return bool(parts) and all(map(our_name, parts))


def cut_off(data, layout):
    """Whether the bytes are none, or stop inside the mark."""
    return any(begins.startswith(data) for begins in beginnings(layout))


def _item(layout, folder, name):
    """One entry of a looked-into folder, judged."""
    parts = layout.parts(folder, name) if folder else layout.parts(name)
    shown = names.shown(name)
    try:
        status = layout.walk.status(parts)
        code = walk.file_problem(status)
        if not code and layout.system.owned(status) is False:
            code = "not_owned"
        if code:
            return Item(REFUSED, folder, name, shown, status.st_size, code, None)
        if names.is_leftover(name, names.OTHER_LEFTOVERS):
            return Item(NOT_OURS, folder, name, shown, status.st_size, None, walk.identity(status))
        copy = layout.walk.open_regular(parts, folders.MARK_BYTES, first_only=True)
    except Refusal as refusal:
        return Item(REFUSED, folder, name, shown, 0, refusal.code, None)
    ours = folders.carries_mark(copy.data, layout.mark) or (fixed_name(folder, name) and cut_off(copy.data, layout))
    return Item(OURS if ours else NOT_OURS, folder, name, shown, copy.status.st_size, None, copy.identity)


def _look(layout):
    """Every entry of the folders we look into, and a system's leftovers beside them, as `Item`s."""
    found = []
    for folder in LOOKED_INTO:
        try:
            listed = layout.walk.list_names(layout.parts(folder))
        except Refusal as refusal:
            if refusal.code != "missing":
                found.append(Item(REFUSED, folder, "", "", 0, refusal.code, None))
            continue
        found.extend(_item(layout, folder, name) for name in listed)
    found.extend(_item(layout, "", name) for name in layout.walk.list_names(layout.parts())
                 if names.is_leftover(name, names.OTHER_LEFTOVERS))
    return found


def _name(item):
    shown = item.shown if not item.raw or our_name(item.raw) else UNNAMED
    return "/".join(part for part in (item.folder, shown) if part)


def _listed(found, kind):
    return [_name(item) for item in found if item.kind == kind]


def files_list(layout):
    """A `Listed`: ours with sizes, what is not ours (a system's leftovers too), what could not be taken and why. Changes
    nothing."""
    state = folders.look(layout).state
    found = _look(layout) if state == "ours" else []
    return Listed(state, [(_name(item), item.bytes) for item in found if item.kind == OURS], _listed(found, NOT_OURS), [(_name(item), item.code) for item in found if item.kind == REFUSED], list(NOT_REACHED))


def delete_all(layout, lock=None):
    """Take away everything that is ours and say what went, what stays (named) and what is not reached.

    Refuses, with nothing removed, when the folder is not ours, when another session holds the lock, or when the lock passed
    in is no longer held. With no lock passed in it takes one, and gives it back.
    """
    state = folders.look(layout).state
    if state != "ours":
        return Deleted(state, [], [], [], [], [], NOT_THERE, list(NOT_REACHED))
    lock = _held(layout, lock)
    try:
        found = _look(layout)
        removed, could_not = [], [(_name(item), item.code) for item in found if item.kind == REFUSED]
        _remove(layout, [item for item in found if item.kind == OURS and not _is_lock(item)], removed, could_not)
    finally:
        if lock is not None:
            lock.release()
    _remove(layout, [item for item in found if _is_lock(item)], removed, could_not)
    gone, kept = _remove_folders(layout)
    ignore = _remove_ignore(layout, gone, kept)
    return Deleted(state, removed, _listed(found, NOT_OURS), could_not, gone, kept, ignore, list(NOT_REACHED))


def _held(layout, lock):
    """The lock this deletion runs under; None where there is no evidence folder for anyone to lock."""
    if lock is not None:
        lock.check()
        return lock
    try:
        return folders.take_lock(layout)
    except Refusal as refusal:
        if refusal.code == "missing":
            return None
        raise


def _is_lock(item):
    return item.kind == OURS and item.folder == folders.EVIDENCE and item.raw == folders.LOCK_NAME


def _remove(layout, items, removed, could_not):
    """Remove each, the key after the rest; what cannot be removed is listed and the others still go."""
    for item in sorted(items, key=lambda item: item.raw == folders.KEY_NAME):
        parts = layout.parts(item.folder, item.raw) if item.folder else layout.parts(item.raw)
        try:
            layout.walk.remove_file(parts, known=item.identity)
        except Refusal as refusal:
            could_not.append((_name(item), refusal.code))
        else:
            removed.append(_name(item))


def _remove_folders(layout):
    """The inner folders that are empty; a folder that holds anything stays, without a look at what."""
    gone, kept = [], []
    for name in LOOKED_INTO + PERSONS:
        try:
            layout.walk.remove_folder(layout.parts(name))
            gone.append(name)
        except Refusal as refusal:
            if refusal.code != "missing":
                kept.append(name)
    return gone, kept


def _remove_ignore(layout, gone, kept):
    """The ignore file, then the output folder, only when nothing else is left in it; until then git would offer the rest."""
    state = folders.ignore_state(layout)
    try:
        left = layout.walk.list_names(layout.parts())
        if [name for name in left if name != names.IGNORE_NAME]:
            kept.append(OUTPUT)
            return NOT_THERE if state == "missing" else KEPT
        if state == "foreign":
            kept.append(OUTPUT)
            return NOT_OUR_IGNORE
        if state != "missing":
            layout.walk.remove_file(layout.parts(names.IGNORE_NAME))
    except Refusal:
        kept.append(OUTPUT)
        return LEFT
    try:
        layout.walk.remove_folder(layout.parts())
    except Refusal:
        kept.append(OUTPUT)
        return _put_back(layout, state)
    gone.append(OUTPUT)
    return NOT_THERE if state == "missing" else GONE


def _put_back(layout, state):
    """Something came while the folder was going: the ignore file stands over it again."""
    if state == "missing":
        return NOT_THERE
    try:
        layout.walk.create_exclusive(layout.parts(names.IGNORE_NAME), layout.ignore_bytes)
    except Refusal:
        return LEFT
    return KEPT
