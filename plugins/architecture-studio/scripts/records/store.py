"""JSON files, read strictly and written whole."""
import json
import os
import time

from records.words import Stop


def read(path, missing=None):
    """The object in `path`; `missing` when there is no such file. A file that is there and cannot be read stops the job."""
    try:
        with open(path, encoding="utf-8-sig") as h:
            got = json.load(h)
    except FileNotFoundError:
        return missing
    except (OSError, ValueError):
        raise Stop("settings", "%s is there but cannot be read. Rename it, then run this again." % os.path.basename(path))
    if not isinstance(got, dict):
        raise Stop("settings", "%s does not hold what it should. Rename it, then run this again." % os.path.basename(path))
    return got


def swap(source, target, tries=5, pause=0.4):
    """os.replace, tried again for the moment OneDrive or a virus scanner holds the file."""
    for left in range(tries - 1, -1, -1):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if not left:
                raise
            time.sleep(pause)


def write(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as h:
        json.dump(value, h, indent=1, ensure_ascii=False, sort_keys=True)
        h.write("\n")
    swap(path + ".tmp", path)
