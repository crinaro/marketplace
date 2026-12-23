"""_windows.py -- the one place site-studio says what Windows can and cannot do (dev #843; design-site-studio-details-import-windows
section 8.2, coordinator ruling W2 a.1). A core file: standard library only (segmentation G5), so every entry point and every
capability module may import it and it imports none of them. Python 3.9.

NO PERSON HAS RUN THIS ON A WINDOWS COMPUTER (UNVERIFIED). The tests patch `os.name` to "nt" on a POSIX machine, so they show only
what these functions say and return; `windows_probe.py`, run on GitHub's Windows runner, measures the rows its dated note below names
(design section 8.3).

WHAT IT HOLDS
    refusal_line(what, family)   the ONE line a refused verb prints (ruling W2 a.1):
                                 `site-studio: <what> is refused on Windows: <why>; to help lift it, run "<python>" "<probe>"`.
                                 `family` is "publish" (the only one since SS2), and `<why>` comes from that closed table. The line is one
                                 physical line, holds no URL and no issue number (the maintainers' tracker is private).
    publish_refusal_rc(what)     on Windows: mark the process refused, print the publish line to stderr, return 1; elsewhere None.
    mark_refused()               a refusal calls this BEFORE it prints, so the note below never follows it.
    NOTE, flush_note()           what a verb that RUNS says, once, to stderr, after its own output: Windows is new and UNVERIFIED,
                                 building, previewing, checking and browser steps run, publishing is refused. Printed
                                 nothing after a refusal (a refused verb's stderr holds exactly its one line) and never to stdout
                                 (the publish guard's stdout is exactly one JSON object).
    git_bash_path(env, isfile)   where Git Bash is, in the order Claude Code itself looks: CLAUDE_CODE_GIT_BASH_PATH, then a
                                 `bash.exe` under a `Git` folder on PATH, then `%ProgramFiles%\\Git\\bin\\bash.exe`; None when
                                 none is a file. A bare `System32\\bash.exe` is the WSL launcher and is not Git Bash.

Dated note, 2026-12-20 (SS2): the "browser" family and its `<why>` ("the browser connection cannot yet be proven on Windows") are gone:
`windows_probe.py` row w-1 passed on the runner after SS1's reader thread (run 50750454712, once), and every browser step now runs
on Windows. Publishing stays refused with its line unchanged (row p-7w-direct still FAILs: the guard's parser does not read
Windows-spelled paths).
"""
import ntpath
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(HERE)
PROBE = os.path.join(PLUGIN_ROOT, "scripts", "windows_probe.py")

# The closed table of reasons (ruling W2 a.1; one entry since SS2, see the dated note in the docstring).
WHY = {
    "publish": "the publish guard cannot yet be proven on Windows",
}

NOTE_NO_GIT_BASH = ("Git for Windows (Git Bash) was not found: without it site-studio's hooks fail and block Monitor and "
                    "terminal tools; install Git for Windows, then start a new session.")

# Per-process state: a refusal sets `refused`; the first `flush_note` sets `noted`.
_STATE = {"refused": False, "noted": False}


def is_windows():
    """Read at CALL time, so a test that patches `os.name` to "nt" is seen."""
    return os.name == "nt"


def _probe_command():
    return '"%s" -X utf8 "%s"' % (sys.executable or "python", PROBE)


def refusal_line(what, family):
    """The one line a refused verb prints. `what` is a fixed phrase from the caller's table (no newline), `family` one of WHY."""
    if family not in WHY:
        raise ValueError("a refusal family is one of %s; this is a fault in site-studio: update the plugin, and report it on the "
                         "plugin's GitHub issues page if it persists" % ", ".join(sorted(WHY)))
    if not isinstance(what, str) or not what or "\n" in what or "\r" in what:
        raise ValueError("a refusal names what is refused in one line; this is a fault in site-studio: update the plugin, and "
                         "report it on the plugin's GitHub issues page if it persists")
    return "site-studio: %s is refused on Windows: %s; to help lift it, run %s" % (what, WHY[family], _probe_command())


def mark_refused():
    """A refusal calls this before it prints its line: `flush_note` then prints nothing."""
    _STATE["refused"] = True


def publish_refusal_rc(what):
    """On Windows: mark the process refused, print the publish line to stderr and return 1. Elsewhere: None, nothing printed."""
    if not is_windows():
        return None
    line = refusal_line(what, "publish")
    mark_refused()
    print(line, file=sys.stderr)
    return 1


NOTE = ("site-studio on Windows is new in 0.12.0 and UNVERIFIED: building, previewing, checking and browser steps run; "
        "publishing is refused on Windows for now; to help, run " + _probe_command())


def _env_get(env, name):
    """A case-insensitive read: the Windows environment is, a dict a test passes is not."""
    for key in env:
        if key.lower() == name.lower():
            return env[key]
    return None


def git_bash_path(env=None, isfile=None):
    """The path of Git Bash's `bash.exe`, or None. `env` and `isfile` are what a test replaces (default `os.environ`, `os.path.isfile`)."""
    env = os.environ if env is None else env
    isfile = os.path.isfile if isfile is None else isfile
    named = _env_get(env, "CLAUDE_CODE_GIT_BASH_PATH")
    if named and isfile(named):
        return named
    for entry in (_env_get(env, "PATH") or "").split(";"):         # a Windows PATH is always `;`-separated
        entry = entry.strip().strip('"')
        parts = entry.replace("/", "\\").lower().split("\\")
        if entry and "git" in parts:
            candidate = ntpath.join(entry, "bash.exe")
            if isfile(candidate):
                return candidate
    base = _env_get(env, "ProgramFiles")
    if base:
        candidate = ntpath.join(base, "Git", "bin", "bash.exe")
        if isfile(candidate):
            return candidate
    return None


def flush_note(env=None, isfile=None):
    """Print the note once, to stderr, unless a refusal came first. What `atexit` runs after a verb that ran. Never stdout."""
    if _STATE["refused"] or _STATE["noted"]:
        return
    _STATE["noted"] = True
    print(NOTE, file=sys.stderr)
    if git_bash_path(env, isfile) is None:
        print(NOTE_NO_GIT_BASH, file=sys.stderr)
