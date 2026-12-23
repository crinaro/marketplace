"""The version stamp (docs/design-jobsearch-harness-neutral.md section 3.1 job 2, case V-stamp; dev 1237).

Two harnesses can open one profile (Claude Code and OpenCode), and an older engine must never write to data a newer one has already reshaped. So the first thing `jobsearch-core` does with
a profile is read `<state>/engine_stamp.json` (`{"engine_version", "harness", "at"}`):
  * the stamp's version is NEWER than this engine's -> write nothing, and say `NOT READY: this profile was last opened by jobsearch <v> on <harness>; this copy is <w>. Update jobsearch
    here, or use <harness>`; the caller then runs no job that writes to the profile;
  * equal, older or absent -> write the stamp (this version, this harness, now);
  * an unreadable stamp is replaced and the detail says so (a corrupt file must not lock a person out of their own profile);
  * an engine version that cannot be read as three integers writes nothing and answers `not_checked`: a stamp nobody can compare is worse than none.

Capability module: `_atomic`, `floor.version_of`. Python 3.9+."""

import json
import os

import _atomic
from core_server import floor

NAME = "engine_stamp.json"


def read(state_dir):
    """`(doc | None, why)`: the stamp, `(None, "absent")` or `(None, "unreadable")`."""
    try:
        with open(os.path.join(state_dir, NAME), "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return None, "absent"
    except (OSError, ValueError):
        return None, "unreadable"
    return (doc, None) if isinstance(doc, dict) else (None, "unreadable")


def check(state_dir, engine_version, harness, now):
    """`(state, detail, lines, blocked)`: this job's outcome and whether the profile may be written to. Writes the stamp when it may."""
    mine = floor.version_of(engine_version)
    if mine is None:
        return "not_checked", "this engine's version %r cannot be read, so the stamp was neither compared nor written" % (engine_version,), [], False
    doc, why = read(state_dir)
    theirs = floor.version_of(str(doc.get("engine_version"))) if doc else None
    if theirs is not None and theirs > mine:
        other = doc.get("harness") or "another harness"
        line = ("NOT READY: this profile was last opened by jobsearch %s on %s; this copy is %s. Update jobsearch here, or use %s"
                % (doc["engine_version"], other, engine_version, other))
        return "not_ready", "stamped by %s (newer than %s)" % (doc["engine_version"], engine_version), [line], True
    try:
        _atomic.write_json(os.path.join(state_dir, NAME), {"engine_version": engine_version, "harness": harness, "at": now})
    except OSError as exc:
        return "not_checked", "the stamp could not be written (%s: %s)" % (type(exc).__name__, exc), [], False
    if why == "absent":
        note = "first stamp"
    elif why == "unreadable":
        note = "replaced an unreadable stamp"
    else:
        note = "stamp current" if theirs == mine else "updated from %s" % (doc.get("engine_version"),)
    return "done", "%s: %s on %s" % (note, engine_version, harness), [], False
