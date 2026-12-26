"""guarding.winpaths -- the folder spellings a Windows command uses, read as Windows reads them (0.16.0, dev #1112, D3). Git Bash
writes drive C as `/c/...`; Windows Python does not. Pure text but for one check that a folder exists.
"""
import os
import re

_DRIVE = re.compile(r"^/(?:cygdrive/|mnt/)?([A-Za-z])(?:/(.*))?$", re.DOTALL)
CD = ("cd", "pushd", "chdir", "sl", "set-location", "push-location")
UNKNOWN_CD = ("popd", "pop-location")


def native(path):
    """`/c/x` as `C:/x`; a path from the shell's own root that Windows does not have (`/tmp/x`) as None; the rest unchanged."""
    if os.path.isdir(path):
        return path
    hit = _DRIVE.match(path)
    if hit:
        return "%s:/%s" % (hit.group(1).upper(), hit.group(2) or "")
    return None if path.startswith("/") and not path.startswith("//") else path


def joined(cwd, path):
    """The full folder for `path` seen from `cwd` (None when unknown), or None when it cannot be told."""
    path = native(path)
    if path is None:
        return None
    if os.path.isabs(path):
        return os.path.abspath(path)
    if os.path.splitdrive(path)[0] or cwd is None:          # `C:site` is relative to that drive's own folder
        return None
    return os.path.abspath(os.path.join(cwd, path))
