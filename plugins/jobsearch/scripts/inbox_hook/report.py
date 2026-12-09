"""The pending-inbox line a hook prints, and the marker that says whether the coordinator armed the watcher (dev #1144).

WHY. A plugin update or `/reload-plugins` silently disarms the mod's `jobsearch_watch` watcher (module state is lost on a
reload), and the "drain the queue every turn" fallback lived only in the coordinator skill's prose, which drifted after
compaction. This module is what a COMMAND hook (hooks.json, UserPromptSubmit and SessionStart `compact`) prints so the
session sees the queue without model memory.

WHAT IT PRINTS, and when:
  - NOTHING when no inbox row is pending (no noise on every prompt), when nothing is bound as a profile, or when the
    inbox file does not exist (a new profile has none; saying nothing claims nothing).
  - `jobsearch: N pending inbox item(s) (M urgent); watcher: <state>. ...` when rows are pending.
  - `NOT CHECKED` plus the reason when the inbox cannot be read; and, when some lines are unreadable, the count it could
    read AND how many lines it skipped. A missing thing is never reported as an empty one.

THE WATCHER STATE is read from a marker, never guessed. The mod cannot write a file (its trust gate forbids it), so a
PostToolUse hook on the `jobsearch_watch` tool writes `<state_root>/watch/<session>` when the tool's answer says it armed:
  - no marker for this session            -> `watcher: off` (this session never armed it through the tool);
  - marker from another plugin version    -> `watcher: off` (an update followed by a reload disarms it);
  - marker from this version              -> `watcher: armed <time>` plus the stated limit: a `/reload-plugins` on the SAME
    version also disarms the mod and nothing a command hook can see shows it. Never printed as a bare `on`.
A false `off` costs one `jobsearch_watch` call (the tool answers `already armed`); a false `on` is the incident.

Python 3.9+. Standard library only. Exit codes belong to the entry point: a hook never fails a prompt.
"""

import datetime
import json
import os
import re

MARKER_DIR = "watch"
ARM_TOOL_SUFFIX = "jobsearch_watch"


def read_rows(path):
    """(rows, skipped, error): `error` is a reason string when the file exists and cannot be read at all."""
    rows, skipped = [], 0
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    skipped += 1
                    continue
                if isinstance(row, dict):
                    rows.append(row)
                else:
                    skipped += 1
    except FileNotFoundError:
        return [], 0, None
    except (OSError, UnicodeDecodeError) as e:
        return [], 0, "%s: %s" % (type(e).__name__, str(e)[:80])
    return rows, skipped, None


def replay(rows):
    """inbox.py's fold, copied: the newest record per `id` wins and an `_ack` marks it handled. A package module cannot import
    an entry point (rule G5), so `test_inbox_watch_hook.py` pins this equal to `inbox.replay` on the same rows."""
    state = {}
    for r in rows:
        rid = r.get("id")
        if not rid or rid == "_README":
            continue
        if rid in state and r.get("kind") == "_ack":
            state[rid] = dict(state[rid], status="handled", acked_at=r.get("acked_at"))
        elif r.get("kind") != "_ack":
            state[rid] = r
    return list(state.values())


def counts(rows):
    """(pending, urgent), counted the way the panel counts them (`panel.sec_inbox`)."""
    pending = [r for r in replay(rows) if r.get("status") == "pending"]
    return len(pending), sum(1 for r in pending if r.get("urgency") == "high")


def session_key(session):
    return re.sub(r"[^A-Za-z0-9_-]", "", str(session or ""))[:64] or "nosession"


def marker_path(state_dir, session):
    return os.path.join(state_dir, MARKER_DIR, session_key(session))


def plugin_version(engine_dir):
    try:
        with open(os.path.join(engine_dir, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            return str(json.load(fh).get("version") or "")
    except (OSError, ValueError):
        return ""


def read_marker(state_dir, session):
    try:
        with open(marker_path(state_dir, session), encoding="utf-8") as fh:
            doc = json.load(fh)
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def watcher_text(marker, version):
    if not marker:
        return "watcher: off (this session has not armed it)"
    armed_at, was = str(marker.get("armed_at") or "?"), str(marker.get("version") or "")
    if was and version and was != version:
        return "watcher: off (armed under %s, and the plugin is now %s: a reload disarms it)" % (was, version)
    return ("watcher: armed %s (a /reload-plugins on the same version also disarms it and cannot be seen from here)"
            % armed_at)


def line(pending, urgent, skipped, watcher):
    head = "jobsearch: %d pending inbox item(s)%s; %s." % (pending, " (%d urgent)" % urgent if urgent else "", watcher)
    tail = " Coordinator session: call jobsearch_watch if the watcher is off (a scheduled run never does), then drain the queue this turn."
    skew = " NOT CHECKED: %d unreadable line(s) in data/inbox.jsonl were skipped, so the count may be low." % skipped if skipped else ""
    return head + tail + skew


def compose(root, state_dir, session, version):
    """The lines to print for one prompt, [] when there is nothing to say."""
    rows, skipped, error = read_rows(os.path.join(root, "data", "inbox.jsonl"))
    if error:
        return ["jobsearch: NOT CHECKED: the inbox could not be read (%s), so pending items are unknown." % error]
    pending, urgent = counts(rows)
    if not pending:
        if skipped:
            return ["jobsearch: NOT CHECKED: %d unreadable line(s) in data/inbox.jsonl were skipped and no readable "
                    "row is pending, so pending items are unknown." % skipped]
        return []
    return [line(pending, urgent, skipped, watcher_text(read_marker(state_dir, session), version))]


def armed_by(tool_name, response):
    """True when the PostToolUse payload is the arming tool and its answer says it armed (never a refusal)."""
    if not str(tool_name or "").endswith(ARM_TOOL_SUFFIX):
        return False
    text = json.dumps(response, default=str).lower()
    return "armed" in text and "not armed" not in text


def write_marker(state_dir, session, version, now=None):
    path = marker_path(state_dir, session)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    stamp = (now or datetime.datetime.now()).isoformat(timespec="seconds")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"armed_at": stamp, "version": version}, fh)
    return path
