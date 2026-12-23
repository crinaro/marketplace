#!/usr/bin/env python3
"""A diagnostic log that carries NO user data — so a silent no-op is distinguishable from a bug.

⭐ WHY THIS EXISTS
------------------
`migrate.py` refuses to apply a destructive migration and deliberately does not stamp, so it will
retry next session. That is correct. But it meant **"refused" and "never ran" left identical
evidence** — no stamp, unchanged file — and there was no way to tell which had happened from the
outside. That is this project's signature failure, a missing thing reading as an empty thing, in
the very tool written to prevent it.

So: every run records that it ran and what it decided, separately from the stamp that gates retries.

⭐⭐ WHAT MAY NEVER GO IN HERE.
This log lives outside the profile repo precisely so it can be read, pasted into an issue, or
attached to a bug report without a second thought. That property only holds if it is boring:

    ALLOWED   an event name · a verdict code · a version · a COUNT · a fixed reason code
    ⛔ NEVER  a file's contents · a company, role, contact or mailbox · a comp figure ·
              a path inside the profile · anything free-text that came from the user's data

`redact()` enforces the shape by only ever writing scalars the caller passed as keyword
arguments, and by refusing values that look like prose. **A log you have to sanitise before
sharing is a log nobody shares**, and then the diagnostic value is zero.

Location (dev #151): `<profile>/.jobsearch/diagnostics.log` — per-profile state lives WITH the
profile, so two profiles on one machine cannot interleave in one file. A context with no
resolvable profile falls back to `~/.claude/jobsearch/diagnostics.log`, which is machine state —
⭐⭐ dev #394: ONLY for an installed copy. A maintainer CHECKOUT with no resolvable profile falls
to `_root.checkout_scratch_dir()` instead (`<TMPDIR>/jobsearch-checkout-diag/`), never the real
machine log — see this module's own `_default_log()`/`_default_machine_log()` docstrings. The
0.26.0 migration relocates the old machine-global log and gitignores
`.jobsearch/`, so the log is still never committed anywhere — and it still carries no user data,
so either file can be pasted into an issue as-is.

⭐ THE PATH IS OVERRIDABLE — `CLAUDESEARCH_DIAG_LOG`, same shape as `CLAUDESEARCH_LOCK_PATH`
(GitHub #9). Without this, the regression suite's own migration tests appended straight into
the REAL production log: they exercise migrations against synthetic temp fixtures, so the log
ended up recording `applied` events for schema versions never actually applied to any real
profile — actively misleading a diagnosis, which is worse than the log not existing. Set once,
before this module is imported, and every caller in-process sees it; a subprocess picks it up
fresh from the environment the same way.

Append-only, one JSON object per line, capped so it cannot grow without bound.
Python 3.9+. Standard library only.
"""

import json
import os
import re
import sys
import time

try:
    import _atomic
except ImportError:     # a lone copy of this file (the launcher's self-heal checkout copy) has no sibling
    _atomic = None


def _default_log():
    """`<state_root>/diagnostics.log` — per-profile when a genuine profile resolves (dev #151),
    the machine-global `~/.claude/jobsearch/` fallback otherwise. Resolved once at import: a
    process serves one profile for its lifetime (an MCP server most of all), and a stable path
    is what lets `guard_status()` read the same file the writers wrote.

    ⭐⭐ dev #394 — the ONE narrow exception: when `state_root()` itself fell all the way back to
    the machine-global path (no profile resolved, or a disposable one) AND this running copy is a
    maintainer CHECKOUT, redirect to `_root.checkout_scratch_dir()` instead of the real
    `~/.claude/jobsearch/`. Deliberately compares the RESULT against `_root._HOME_STATE` rather
    than gating `state_root()` itself (see that function's own comment for why: its $HOME fallback
    is also the regression suite's standard test-isolation idiom, and gating it there breaks
    tests that redirect `HOME` themselves and expect the fallback to land exactly there). A
    resolved, non-disposable PROFILE's own `.jobsearch/` is untouched either way — that write
    lands in the profile, never in real machine state, checkout or not."""
    try:
        import sys
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import _root
        # ⭐⭐ dev #618 — NEVER a path derived from an UNBOUND cwd. `state_root()` already returns
        # the machine fallback for an unbound resolution (it checks `is_unbound()` itself), but
        # this is the one module that resolves ONCE AT IMPORT and every hook imports it at the
        # same instant as `journal.py --fired` — before #618 the cwd had often just grown a
        # `data/` marker by the time this line ran, so the log landed in `<cwd>/.jobsearch/`
        # (the incident's `diagnostics.log`). State the rule here too so a future edit to
        # `state_root()` cannot silently reopen it: an unbound session logs to the machine
        # fallback (installed copy) or the checkout scratch dir, which are the two places this
        # module already treats as "not any profile" — never the directory the session is in.
        unbound = _root.is_unbound(_root.profile_root())
        root = _root._HOME_STATE if unbound else _root.state_root()
        if root == _root._HOME_STATE and not _root.is_installed_engine(_root.engine_root()):
            root = _root.checkout_scratch_dir("state")
        return os.path.join(root, "diagnostics.log")
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".claude", "jobsearch",
                            "diagnostics.log")


LOG = os.environ.get("CLAUDESEARCH_DIAG_LOG") or _default_log()
MAX_LINES = 500

# ⭐⭐ THE MACHINE-GLOBAL TWIN OF `LOG` — engine-pointer and launcher-repair events describe the
# MACHINE's install state, never any one profile's data (dev #151's own distinction, applied to
# a second class of event). `LOG` resolves via `_root.state_root()`, which PREFERS a profile
# when the caller's cwd happens to sit inside one — right for a migration or a guard event, which
# genuinely belongs to that profile, and wrong here: `~/.claude/jobsearch/run` is invoked from
# wherever an agent's cwd happens to be, so routing pointer-repair events through `state_root()`
# would scatter them across whichever profile was current at the moment, and `doctor.py`'s
# pointer section (which reads only this file) would see an incomplete, cwd-dependent slice.
# These events belong in exactly one place, unconditionally: `~/.claude/jobsearch/diagnostics.log`
# — the same file `LOG` falls back to when NO profile resolves at all.
#
# ⭐ OVERRIDABLE for the same reason `LOG` is (`CLAUDESEARCH_DIAG_LOG`, above): the regression
# suite must never let a launcher-repair test append into a real machine's log.
def _default_machine_log():
    """`~/.claude/jobsearch/diagnostics.log` for an INSTALLED copy — the one place engine-pointer
    and launcher-repair events belong (see `MACHINE_LOG`'s own docstring below). ⭐⭐ dev #394 — a
    maintainer CHECKOUT has no business writing the OWNER'S REAL machine log just because a
    shipped script happened to run from here with no override set; it gets
    `_root.checkout_scratch_dir()` instead (`TMPDIR`-based, disposable by construction). Unlike
    `_default_log()` above, this constant has no profile branch to preserve — it is ALWAYS
    machine-global by design (see `MACHINE_LOG`'s own docstring for why) — so the checkout check
    applies unconditionally, not just on a fallback. Falls back to the real path only when `_root`
    cannot even be imported (a pathological case that predates this gate) — the same defensive
    shape `_default_log()` already has."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import _root
        if not _root.is_installed_engine(_root.engine_root()):
            return os.path.join(_root.checkout_scratch_dir(), "diagnostics.log")
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), ".claude", "jobsearch", "diagnostics.log")


MACHINE_LOG = os.environ.get("CLAUDESEARCH_MACHINE_DIAG_LOG") or _default_machine_log()

# A value that is long, or contains spaces plus mixed case, is prose — and prose is where user
# data hides. Codes, versions, counts and booleans are what this log is for.
_CODE = re.compile(r"^[A-Za-z0-9_.:+-]{0,64}$")


def _now():
    """UTC, second precision, `_CODE`-safe (no spaces) so `redact()` never has to touch it."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def redact(value):
    """Return the value if it is demonstrably data-free, else a shape description."""
    if isinstance(value, bool) or isinstance(value, int):
        return value
    if value is None:
        return None
    s = str(value)
    if _CODE.match(s):
        return s
    return "<%d chars omitted>" % len(s)


def _log_to(path, event, when, fields):
    """Shared body for `log()` and `log_machine()` — the only difference between them is which
    file they write, never the shape of what gets written."""
    try:
        rec = {"event": str(event)[:64], "at": redact(when) if when else _now()}
        for k, v in sorted(fields.items()):
            rec[str(k)[:32]] = redact(v)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as fh:
                lines = fh.readlines()[-(MAX_LINES - 1):]
        lines.append(json.dumps(rec, sort_keys=True) + "\n")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(lines)
        if _atomic is not None:
            _atomic.replace(tmp, path)
        else:
            os.replace(tmp, path)       # the lone copy: the one direct rename left here, pinned in check_text_io
    except Exception:
        pass


def log(event, when=None, **fields):
    """Append one event to the (profile-preferring) diagnostics log. Best-effort and silent —
    diagnostics must never break a run.

    `when` is passed IN rather than read from the clock BY DEFAULT, so a caller that already
    knows the run's timestamp (or wants a deterministic value in a test) can supply its own and
    have it recorded exactly as given — this parameter stays; do not remove it.

    ⚠️ But a caller that has NO opinion must not leave the event untimed (GitHub #10).
    `migrate.py` never passed `when`, so every migration event in the log carried no timestamp
    at all, and the log — a ring buffer, so position cannot stand in for time either — could not
    answer "did this happen after the reboot", which is the one question an event log exists
    for. So: stamp at write time whenever the caller supplies nothing.
    """
    _log_to(LOG, event, when, fields)


def log_machine(event, when=None, **fields):
    """Same shape and same contract as `log()`, but ALWAYS appends to `MACHINE_LOG` — see that
    constant's own docstring for why engine-pointer / launcher-repair events must never be
    allowed to land in a profile's log instead."""
    _log_to(MACHINE_LOG, event, when, fields)


def tail(n=20, path=None):
    try:
        with open(path or LOG, "r", encoding="utf-8") as fh:
            return [l.rstrip("\n") for l in fh.readlines()[-n:]]
    except OSError:
        return []


def _cli():
    """`python3 _diag.py <event> [key=value ...]` — appends one event to the MACHINE log.

    Exists so a POSIX-sh caller with no Python state of its own (the generated launcher,
    `~/.claude/jobsearch/run`) can record a coded event using this module's own shape rather
    than a shell-side reinvention of it. Deliberately narrow: always `log_machine()`, never
    `log()` — the one caller this serves (the launcher) is by definition machine state, not any
    one profile's. Silent on malformed input beyond usage (this module's own rule: diagnostics
    must never break the run that calls it)."""
    argv = sys.argv[1:]
    if not argv:
        print("usage: _diag.py <event> [key=value ...]", file=sys.stderr)
        return 2
    event, fields = argv[0], {}
    for kv in argv[1:]:
        if "=" in kv:
            k, v = kv.split("=", 1)
            fields[k] = v
    log_machine(event, **fields)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
