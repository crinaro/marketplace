"""This machine's id for one profile (core: standard library only). Moved whole out of `journaling/journal_file.py` in jobsearch 0.105.0 (dev 1265)."""

import os
import re
import subprocess

_MACHINE_RE = re.compile(r"^[0-9a-f]{32}$")                    # == journaling.row_shapes._MACHINE_RE, pinned by test_strategy_review
MACHINE_FILE = "jobsearch-machine"


def _git_common_dir(root):
    """The absolute `git rev-parse --git-common-dir` of the profile, or None when git cannot answer (not a repository, no
    git on PATH, a timeout). The machine file lives THERE, which is never pushed, so a synced profile has one id per
    machine."""
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--git-common-dir"],
                           capture_output=True, text=True, timeout=10, encoding="utf-8")
    except (OSError, subprocess.SubprocessError):
        return None
    out = (r.stdout or "").strip()
    if r.returncode != 0 or not out:
        return None
    return out if os.path.isabs(out) else os.path.normpath(os.path.join(root, out))


def machine_id(root, create=False):
    """This machine's id for the profile at `root`: the content of `<git common dir>/jobsearch-machine` (a random
    `uuid4().hex`), or None when absent / unreadable / not a repository. `create=True` writes it when absent, only
    when git names a common dir (N10); a write that fails is None, never fatal. STATED LIMIT: a profile directory COPIED
    to another machine copies this file with it, so two machines can share an id; only the profile's git remote
    (ADR-012) is the supported way to move a profile."""
    gdir = _git_common_dir(root)
    if gdir is None:
        return None
    p = os.path.join(gdir, MACHINE_FILE)
    try:
        with open(p, encoding="utf-8") as fh:
            v = fh.read().strip()
        if _MACHINE_RE.match(v):
            return v
    except OSError:
        pass
    if not create:
        return None
    try:
        import uuid
        v = uuid.uuid4().hex
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(v + "\n")
        return v
    except OSError:
        return None
