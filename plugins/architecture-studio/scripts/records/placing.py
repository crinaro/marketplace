"""Which files may be replaced (design 3.2). `exports.json` lists each file a job put in place, with its hash.

A file is replaced only when it is listed and its hash is unchanged; the one before it goes to `previous/`. Any other file with that name
stops the move before anything has moved, and is named.
"""
import hashlib
import os
import shutil

from records import project, store
from records.words import Stop

LEDGER = "exports.json"


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def inside(root, rel):
    """The absolute path of `rel`, which must stay in the project and pass through no link."""
    parts = rel.replace("\\", "/").split("/")
    if os.path.isabs(rel) or ":" in rel or any(p in ("", ".", "..") for p in parts):
        raise Stop("place", "%s is not a place inside this project. Choose another name." % rel)
    at = root
    for part in parts:
        at = os.path.join(at, part)
        if os.path.islink(at):
            raise Stop("place", "%s is a link, so nothing was written there. Choose another folder." % rel)
    return at


def _previous(root, rel):
    """The next free numbered name in `previous/`."""
    stem, kind = os.path.splitext(rel.replace("\\", "/"))
    for n in range(1, 10000):
        path = project.path(root, "previous", *("%s %03d%s" % (stem, n, kind)).split("/"))
        if not os.path.exists(path):
            return path
    raise Stop("place", "there are too many earlier copies of %s. Clear some out of .architecture-studio/previous." % rel)


def place(root, job_id, moves, own=()):
    """Copy finished files into the project. `moves` is {relative target: staged path}; the staged ones stay, so a move that
    stopped half way can be finished by running it again. `own` names targets whose owner was proved another
    way (a board carries its label inside the file, and the person may edit it). Returns the relative targets, in order."""
    ledger = store.read(project.path(root, LEDGER), {"schema": 1, "files": {}})
    ready = []
    for rel in sorted(moves):
        target = inside(root, rel)
        if os.path.exists(target):
            row, now = ledger["files"].get(rel), digest(target)
            if row and row["job_id"] == job_id and now == digest(moves[rel]):
                continue
            if rel not in own and not row:
                raise Stop("place", "%s is already there and this plugin did not make it. Nothing was moved. Rename that file or choose "
                                    "another name." % rel)
            if rel not in own and now != row["sha256"]:
                raise Stop("changed", "%s has been changed since this plugin made it. Nothing was moved. Rename that file to keep it, then "
                                      "run this again." % rel)
        ready.append((rel, target))
    for rel, target in ready:
        part = target + ".part"
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(moves[rel], part)
            if os.path.exists(target):
                kept = _previous(root, rel)
                os.makedirs(os.path.dirname(kept), exist_ok=True)
                shutil.copy2(target, kept)
            store.swap(part, target)
        except OSError:
            if os.path.exists(part):
                os.remove(part)
            raise Stop("place", "%s could not be written. It may be open in another program: close it there, then run `finish` again." % rel)
        ledger["files"][rel] = {"sha256": digest(target), "job_id": job_id}
        store.write(project.path(root, LEDGER), ledger)
    return sorted(moves)
