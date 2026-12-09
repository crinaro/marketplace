"""Taking hold of the one output folder: the lock, then the key, whatever else is wrong with it (design 3, 3.1, 5.2, 5.5).

A folder that is not ours is left as it is. One of ours is locked and has a usable key before anything in it is refused, so a
tracked folder or an altered ignore file can still be listed and deleted. Nothing is made where the folder would be refused
anyway. What is wrong comes back as `problem`, for the caller to raise once it has kept hold of the lock.
"""

from collections import namedtuple

from readiness import folders, gitindex, gitwhere
from readiness import store as stores
from readiness.refusal import Refusal

FOLDER_NAME = "ai-readiness"

# `key` is kept, made or replaced. `prepared` is None when the folder could not be prepared; `problem` says why not.
Folder = namedtuple("Folder", "layout lock key_state project prepared problem")


def tracked(project, budget=None):
    """Refuse when git lists this folder, or when its list cannot be read for sure."""
    found = gitindex.tracked(project, FOLDER_NAME, budget=budget)
    if found.answer == "yes":
        raise Refusal("git_tracked")
    if found.answer != "no":
        raise Refusal("git_unclear", reason=found.reason)


def _refused(call, *arguments):
    """The refusal a call raises, or None."""
    try:
        call(*arguments)
    except Refusal as refusal:
        return refusal
    return None


def hold(environ, plugin, mark, token_bytes, system=None, disk=None, monotonic=None):
    """The project's output folder, made or found ours, with its lock held and its key usable."""
    project = folders.project_folder(environ, disk)
    checked = folders.check_project(project, folders.home_folder(environ, system), system, disk)
    layout = folders.Layout(project, FOLDER_NAME, plugin, mark, system=system, disk=disk)
    ours = folders.look(layout).state == "ours"
    problem = _refused(tracked, project, gitwhere.Budget(monotonic) if monotonic else None)
    if problem and not ours:
        raise problem
    prepared = None
    try:
        prepared = folders.prepare(layout, stores.store_is_ours)
    except Refusal as refusal:
        problem = refusal
    lock = _locked(layout, problem)
    try:
        key_state = folders.ensure_key(layout, lock, token_bytes)
    except BaseException:
        lock.release()
        raise
    return Folder(layout, lock, key_state, checked, prepared, problem)


def _locked(layout, problem):
    """The lock. Where the folder for it is not there, what kept the folder from being prepared is the thing to say."""
    try:
        return folders.take_lock(layout)
    except Refusal as refusal:
        if problem is not None and refusal.code == "missing":
            raise problem from None
        raise


def new_key(layout, lock, token_bytes):
    """Another key in the place of the one there, for a new run."""
    lock.check()
    layout.put(folders.EVIDENCE, folders.KEY_NAME, "key", folders.key_content(layout, token_bytes(folders.KEY_BYTES)),
               token_bytes)
    return folders.read_key(layout)
