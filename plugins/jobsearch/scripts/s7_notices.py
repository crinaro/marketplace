"""The S7 start-up notices file: `<profile>/.jobsearch/s7_notices.json` (design docs/design-opencode-gmail-jobsearch.md section 2.3, 5.3 item 4).

On Claude Code a start-up job speaks to the person through SessionStart JSON. OpenCode has no such channel, so the lines a start job would have
shown (a pinned-ahead refusal, a migration that could not finish, a refreshed rulebook) are written to this file, which the loader puts ahead of a
jobsearch command's text. One document, one entry per SOURCE (a script's name), so two start jobs never overwrite each other: a writer replaces
its own entry and leaves the others as they are.

    {"schema": 1, "sources": {"migrate.py": {"at": "2026-12-21T09:00:00Z", "lines": ["...", "..."]}}}

`write` with no lines removes the source's entry (a run with nothing to say clears what an earlier run said), and removes the file when no
source is left. Text is UTF-8, written with `newline="\\n"` through `_atomic`. Standard library only; a profile that is not a directory is a
refusal by name, never a write into the working directory.
"""

import json
import os
import time

import _atomic

REL = os.path.join(".jobsearch", "s7_notices.json")
SCHEMA = 1


def path_for(profile):
    return os.path.join(profile, REL)


def read(profile):
    """The document as a dict (`{"schema": 1, "sources": {}}` when there is none or it cannot be read as one)."""
    try:
        with open(path_for(profile), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        doc = None
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or not isinstance(doc.get("sources"), dict):
        return {"schema": SCHEMA, "sources": {}}
    return doc


def write(profile, source, lines, now=None):
    """Replace `source`'s lines (blank ones dropped). -> the path written, or None when the file was removed or there was nothing to do."""
    if not profile or not os.path.isdir(profile):
        raise ValueError("s7_notices: %r is not a profile directory" % (profile,))
    lines = [str(x).rstrip() for x in lines if str(x).strip()]
    doc = read(profile)
    if lines:
        doc["sources"][source] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "lines": lines}
    else:
        doc["sources"].pop(source, None)
    path = path_for(profile)
    if not doc["sources"]:
        if os.path.exists(path):
            os.unlink(path)
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _atomic.write_json(path, doc)
    return path
