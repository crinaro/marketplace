"""_windows.py -- the one place site-studio says what Windows can and cannot do (dev #843; design-site-studio-details-import-windows
section 8.2, coordinator ruling W2 a.1). A core file: standard library only (segmentation G5), so every entry point and every
capability module may import it and it imports none of them. Python 3.9.

NO PERSON HAS RUN THIS ON A WINDOWS COMPUTER (UNVERIFIED). The tests patch `os.name` to "nt" on a POSIX machine, so they show only
what these functions say and return; `windows_probe.py`, run on GitHub's Windows runner, measures the rows its dated note below names
(design section 8.3).

WHAT IT HOLDS
    refusal_line(what, family)   the ONE line a refused verb prints: `site-studio: <what> is refused on Windows: <why>`. `family` is a key
                                 of WHY. One physical line, with no URL and no issue number (the maintainers' tracker is private).
    mark_refused()               a refusal calls this BEFORE it prints, so the note below never follows it.
    NOTE, flush_note()           what a verb that RUNS says, once, to stderr, after its own output. Nothing after a refusal (a refused
                                 verb's stderr holds exactly its one line) and never to stdout (the publish guard's stdout is exactly one
                                 JSON object).
    git_bash_path(env, isfile)   where Git Bash is: CLAUDE_CODE_GIT_BASH_PATH; then `bash.exe` in a folder on PATH under `Git`, or in the
                                 `Git\\bin` beside it (an installer puts only `Git\\cmd` on PATH); then `%ProgramFiles%\\Git` and
                                 `%LOCALAPPDATA%\\Programs\\Git` (an install for one person). None when none is a file. A bare
                                 `System32\\bash.exe` is the WSL launcher and is not Git Bash.

Dated note, 2026-12-24 (0.16.0, dev #1112): publishing runs on Windows, and WHICH publish may run is `guarding/permit.py`: this file only
words the refusal of one nobody was asked about. The blanket publish refusal of 0.12.0 to 0.15.1 (`publish_refusal_rc`) is gone, as the
"browser" family went in SS2 (2026-12-20).
"""
import ntpath
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(HERE)

# The closed table of reasons a publish is refused on Windows (guarding/permit.py picks one).
WHY = {
    "unasked": ("site-studio has no sign that you were asked about it; run it through Claude's PowerShell or Bash tool and allow it "
                "there, or run it yourself in a PowerShell window and type yes"),
    "git-bash": ("Git for Windows (Git Bash) was not found, and site-studio needs it to ask you first; install it, start the app again, "
                 "then try again"),
    "declined": "you did not type yes; nothing was changed",
}

NOTE_NO_GIT_BASH = ("Git for Windows (Git Bash) was not found: without it site-studio's hooks fail and block Monitor and "
                    "terminal tools; install Git for Windows, then start a new session.")

# Per-process state: a refusal sets `refused`; the first `flush_note` sets `noted`.
_STATE = {"refused": False, "noted": False}


def is_windows():
    """Read at CALL time, so a test that patches `os.name` to "nt" is seen."""
    return os.name == "nt"


def refusal_line(what, family):
    """The one line a refused verb prints. `what` is a fixed phrase from the caller's table (no newline), `family` one of WHY."""
    if family not in WHY:
        raise ValueError("a refusal family is one of %s; this is a fault in site-studio: update the plugin, and report it on the "
                         "plugin's GitHub issues page if it persists" % ", ".join(sorted(WHY)))
    if not isinstance(what, str) or not what or "\n" in what or "\r" in what:
        raise ValueError("a refusal names what is refused in one line; this is a fault in site-studio: update the plugin, and "
                         "report it on the plugin's GitHub issues page if it persists")
    return "site-studio: %s is refused on Windows: %s" % (what, WHY[family])


def mark_refused():
    """A refusal calls this before it prints its line: `flush_note` then prints nothing."""
    _STATE["refused"] = True


NOTE = ("site-studio on Windows is new: it was tested on GitHub's Windows machines, and publishing from Windows (0.16.0) has not been "
        "tried on a personal PC. Publishing asks you first; if no question appears, nothing is published")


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
        if entry and "git" in parts:                                # an installer puts only `Git\\cmd` on PATH; bash.exe is in `Git\\bin`
            for candidate in (ntpath.join(entry, "bash.exe"), ntpath.normpath(ntpath.join(entry, "..", "bin", "bash.exe"))):
                if isfile(candidate):
                    return candidate
    for name, below in (("ProgramFiles", ()), ("LOCALAPPDATA", ("Programs",))):      # for every user, then for this one
        base = _env_get(env, name)
        candidate = ntpath.join(base, *(below + ("Git", "bin", "bash.exe"))) if base else ""
        if candidate and isfile(candidate):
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
