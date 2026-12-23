#!/usr/bin/env python3
"""
WHERE AM I RUNNING, AND WHAT CAN I ACTUALLY DO?

WHY THIS EXISTS
---------------
The candidate, 2026-08-04: *"I want a multi-agent experience that's distributed."* The architecture
is not "make the coordinator run everywhere." It is: **the repo is the coordinator, and sessions are
workers that attach to it with different capabilities.** A worker must therefore be able to answer
*what can I do here?* before it claims work.

    ⚠️ THE POINT IS TO STOP GUESSING. An implicit capability means a run tries and reports the
    failure afterwards. That is fine for one machine and useless for routing — you cannot decide who
    should take a task by having everyone attempt it.

## What it probes, and how — never by assumption

    repo        the git repo is present and readable        (the bus itself)
    python      scripts run                                 (deterministic core)
    keychain    the OS credential store has IMAP creds      (Gmail scans — any platform,
                                                             token name kept for queue compat)
    browser     Node is installed AND a saved browser sign-in exists, so jobsearch-browser can run (research, board sweeps, LinkedIn)

`chrome` was a capability until 0.103.0 and is no longer probed. A stored `requires: [chrome]` row is
still read: `deferred.py` takes it as `browser`.

Usage:
    python3 scripts/whoami.py              # human-readable capability report
    python3 scripts/whoami.py --json       # machine-readable, for routing
    python3 scripts/whoami.py --can browser # exit 0 if capable, 1 if not

Python 3.9+. Standard library only.
"""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys

import os, sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root as _profile_root
from browser_server import node as _node, state as _state
ENGINE_SCRIPTS = os.path.dirname(os.path.realpath(__file__))

ROOT = _profile_root()

# Capability -> the queued-work `requires` token. Keep these stable; they are written into
# data/pending_actions.jsonl and a rename would orphan every queued item.
CAPABILITIES = ("repo", "python", "keychain", "browser")


def _has_repo():
    return os.path.isdir(os.path.join(ROOT, ".git")) and \
        os.path.exists(os.path.join(ROOT, "data", "opportunities.jsonl"))


def _has_python():
    return os.path.exists(os.path.join(ENGINE_SCRIPTS, "validate_data.py"))


def _has_keychain():
    """The OS credential store (Keychain / PasswordVault / secret-service) holds an IMAP
    credential — the same cross-platform store mail_client.py actually reads.

    ⭐ THE TOKEN NAME STAYS "keychain" DELIBERATELY, even though the probe is no longer
    macOS-only: the token is written into data/pending_actions.jsonl `requires`, and renaming
    it would orphan every queued item (or force a deferred.py alias/migration). Only the BODY
    changed. Before this, the probe answered False on every non-Mac, so a capable Linux or
    Windows worker declined Gmail work it could do — a capability reading as absent is
    indistinguishable from one that is.

    On macOS this checks the SERVICE's presence and never touches the secret. On the other
    backends the store's read API is the only probe, so the value is read and immediately
    discarded — never printed, never logged (credentials.has_credential)."""
    if platform.system() == "Darwin":
        if not shutil.which("security"):
            return False
        try:
            r = subprocess.run(["security", "find-generic-password", "-s", "claudesearch-imap"],
                               capture_output=True, timeout=10)
            return r.returncode == 0
        except Exception:
            return False
    try:
        import credentials as _credentials
        import profile as _profile
        return any(_credentials.has_credential(a) for a in _profile.mailboxes())
    except Exception:
        return False


def _has_browser():
    """jobsearch-browser (0.103.0, the plugin's own browser: lanes, a saved sign-in) can run here: Node is found (`PATH`, then the folders the server itself looks in) AND a saved sign-in
    file exists (`~/.config/jobsearch/browser/state.json`). EXISTENCE ONLY: the file is never opened here, so a probe never reads a cookie. A worker with Node and no sign-in must not
    claim `requires: browser` work and learn only at its first `page_open` (finding 2638). Whether the sign-in is still good for a site is the runtime's answer (`NOT READY`), never this probe's."""
    return _node.find_node()[0] is not None and os.path.isfile(_state.state_path(_node.browser_dir()))


PROBES = {
    "repo": _has_repo,
    "python": _has_python,
    "keychain": _has_keychain,
    "browser": _has_browser,
}


def probe():
    caps = {}
    for name in CAPABILITIES:
        try:
            caps[name] = bool(PROBES[name]())
        except Exception:
            caps[name] = False
    return caps


def worker_id(caps):
    """A stable-ish name for this environment, used as `claimed_by` on queued work. The host is what tells two workers apart; a stored
    `claimed_by` in the older `desktop:` / `cloud:` form is a plain string and still reads."""
    kind = "worker" if caps.get("repo") else "unknown"
    try:
        host = socket.gethostname().split(".")[0][:20]
    except Exception:
        host = "host"
    return "%s:%s" % (kind, host)


def main():
    ap = argparse.ArgumentParser(description="What can this environment actually do?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--can", metavar="CAPABILITY",
                    help="Exit 0 if capable, 1 if not. Use in a run before claiming work.")
    args = ap.parse_args()

    caps = probe()

    if args.can:
        if args.can not in CAPABILITIES:
            print("Unknown capability %r. Known: %s" % (args.can, ", ".join(CAPABILITIES)))
            return 2
        return 0 if caps[args.can] else 1

    if args.json:
        print(json.dumps({"worker": worker_id(caps), "capabilities": caps}, indent=2))
        return 0

    print("WORKER — %s" % worker_id(caps))
    print("=" * 66)
    for name in CAPABILITIES:
        mark = "yes" if caps[name] else "NO "
        note = ""
        if name == "keychain":
            note = "  Gmail scans; a credentials-placement decision, not a hard lock"
        print("  %-10s %s%s" % (name, mark, note))

    print("\n  WHAT THIS WORKER MAY CLAIM")
    if caps["repo"] and caps["browser"]:
        print("    Everything, browser work included (jobsearch-browser), LinkedIn too%s." % ("" if caps["keychain"] else "; Gmail scans excepted"))
        print("    A stored `requires: [chrome]` item (the retired extension) reads as `requires: [browser]`: claim it like any other.")
    elif caps["repo"]:
        print("    Research, drafting, scripts, dashboard, git — everything EXCEPT")
        print("    browser work (no Node or no saved sign-in here)%s." % ("" if caps["keychain"] else " and Gmail scans"))
        print("    Leave `requires: [browser]` items, and a stored `requires: [chrome]` item (it reads as browser), for a worker that has the browser; do not attempt them.")
    else:
        print("    Nothing — no repo. This is a control surface (read, decide, approve),")
        print("    not a worker.")
    print("\n  Route queued work with:  python3 scripts/deferred.py --claimable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
