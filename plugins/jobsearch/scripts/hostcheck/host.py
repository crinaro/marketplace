"""The host check behind `doctor.py`'s HOST section (jobsearch 0.103.0, design-jobsearch-harness-neutral.md B8, section W.1, W.3, W.4).

One module of `hostcheck/` (design-component-segmentation.md section 5): a capability module, standard library only, Python 3.9+. It reads the machine and
never assumes it: a thing it cannot look at is `NOT CHECKED` with the reason, never a quiet ok. Every argument of `check_platform` is a test seam."""

import ntpath
import os
import re
import shutil
import subprocess
import sys

OK, WARN, BAD = "  ok  ", " warn ", " FAIL "          # doctor.py's three words, kept equal by tests/test_hooks_exec_form.py

# ⭐ jobsearch 0.103.0 (design-jobsearch-harness-neutral.md B8, §W.1, §W.3, §W.4) — the host the plugin runs on, reported and never assumed.
# The hooks run in EXEC FORM (`command` + `args`, no shell), which Claude Code before 2.1.139 silently does not run (probe P9, TESTED: on 2.1.138 an exec-form
# hook did not run and an exit-2 guard did not block, so every guard failed OPEN); and a guard's `onFailure: "block"` needs 2.1.295 (DOCUMENTED; probe P8, TESTED
# on 2.1.305). So the two floors are named here, once, and `tests/test_hooks_exec_form.py` holds them equal to what hooks.json actually uses.
EXEC_FORM_FLOOR = (2, 1, 139)
ONFAILURE_FLOOR = (2, 1, 295)
NODE_FLOOR = 20                       # Playwright MCP asks for Node.js 20 or newer (DOCUMENTED); jobsearch-browser reads the pinned package's own `engines.node`
PYTHON_FLOOR = (3, 9)
# The variables each harness has Git Bash named in, tried first; the default is Claude Code's. OpenCode's loader names Git Bash in SHELL from
# the same order (plugins/*/opencode/index.ts, dev 1237), so on OpenCode its own variable comes first, then Claude Code's.
GIT_BASH_VARS = {"opencode": ("OPENCODE_GIT_BASH_PATH", "CLAUDE_CODE_GIT_BASH_PATH")}


def app_name(harness=None):
    """The program a person restarts after installing something: OpenCode on OpenCode, else the Claude app."""
    return "OpenCode" if harness == "opencode" else "the Claude app"


def restart_after(harness=None):
    return "after installing it, restart %s" % app_name(harness)


def harness_of_env(env):
    """`opencode` when `env` is a command OpenCode's shell tool runs (it sets OPENCODE=1 there: anomalyco/opencode@v2.5.1
    packages/core/src/tool/plugin/shell.ts:569), else None. A script such as `doctor.py` has no MCP client to name its harness."""
    return "opencode" if next((v for k, v in (env or {}).items() if k.upper() == "OPENCODE"), None) == "1" else None


def _dotted(v):
    return ".".join(str(n) for n in v)


def _version_in(text):
    """The first `a.b.c` in `text` as a tuple of ints, or None."""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def _run_text(argv, timeout=10):
    """`(returncode, stdout)` of a short probe command, or `(None, reason)` when it cannot run. Text is read as UTF-8, never the code page."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    return r.returncode, (r.stdout or "").strip()


run_text = _run_text                  # the public name: `jobsearch-core`'s Node check runs its probes the same way (core_server/machine.py)


def _git_bash_path(env, isfile, harness=None):
    """Git Bash's `bash.exe`, found in the order Claude Code documents: CLAUDE_CODE_GIT_BASH_PATH, a `Git` folder on PATH, then %ProgramFiles%\\Git\\bin.
    On OpenCode, OPENCODE_GIT_BASH_PATH is tried first (`GIT_BASH_VARS`), as the OpenCode loader's own copy of this order does."""
    def get(name):
        return next((env[k] for k in env if k.lower() == name.lower()), None)
    for var in GIT_BASH_VARS.get(harness, ("CLAUDE_CODE_GIT_BASH_PATH",)):
        named = get(var)
        if named and isfile(named):
            return named
    for entry in (get("PATH") or "").split(";"):
        entry = entry.strip().strip('"')
        if entry and "git" in entry.replace("/", "\\").lower().split("\\"):
            candidate = ntpath.join(entry, "bash.exe")
            if isfile(candidate):
                return candidate
    base = get("ProgramFiles")
    if base and isfile(ntpath.join(base, "Git", "bin", "bash.exe")):
        return ntpath.join(base, "Git", "bin", "bash.exe")
    return None


def _same_folder(a, b):
    def norm(p):
        return p.replace("\\", "/").rstrip("/").lower()
    return norm(a) == norm(b)


def _claude_code_row(run):
    """The Claude Code version row: its version against the two floors the hooks need."""
    floors = "Claude Code %s or later (exec form) and %s or later (onFailure block)" % (_dotted(EXEC_FORM_FLOOR), _dotted(ONFAILURE_FLOOR))
    rc, out = run(["claude", "--version"])
    v = _version_in(out) if rc == 0 else None
    if v is None:
        why = ("`claude --version` printed nothing readable (%s)" % (out or "no output")) if rc == 0 else "`claude` could not be run (%s)" % out
        return (WARN, "Claude Code version", "NOT CHECKED: %s; jobsearch's hooks need %s" % (why, floors))
    if v < EXEC_FORM_FLOOR:
        return (BAD, "Claude Code version", "%s is below %s: an exec-form hook silently does not run there, so every guard fails OPEN and the session-start "
                "notices vanish; update Claude Code" % (_dotted(v), _dotted(EXEC_FORM_FLOOR)))
    if v < ONFAILURE_FLOOR:
        return (WARN, "Claude Code version", "%s runs the hooks (exec form needs %s), but onFailure block needs %s: a guard that crashes lets the call run "
                "instead of blocking it; update Claude Code" % (_dotted(v), _dotted(EXEC_FORM_FLOOR), _dotted(ONFAILURE_FLOOR)))
    return (OK, "Claude Code version", "%s (exec form needs %s, onFailure block needs %s)" % (_dotted(v), _dotted(EXEC_FORM_FLOOR), _dotted(ONFAILURE_FLOOR)))


def check_platform(env=None, run=None, windows=None, isfile=None, which=None, python=None, home=None, harness=None):
    """The host: Claude Code's version against the two floors the hooks need, Node, and on Windows Git Bash, Python and the home check. Every argument is a test
    seam (defaults: the real process). A thing that cannot be looked at is `NOT CHECKED` with its reason, never a quiet ok.
    `harness` defaults to `harness_of_env(env)`: on OpenCode the hooks do not run, so no Claude Code floor applies, and every restart names OpenCode (dev 1237)."""
    env = os.environ if env is None else env
    harness = harness or harness_of_env(env)
    run = run or _run_text
    windows = (os.name == "nt") if windows is None else windows
    isfile = isfile or os.path.isfile
    which = which or shutil.which
    python = python or sys.version_info[:3]
    if harness == "opencode":
        rows = [(OK, "Harness", "OpenCode: jobsearch's hooks do not run here, so the Claude Code floors do not apply")]
    else:
        rows = [_claude_code_row(run)]
    rc, out = run(["node", "--version"])
    nv = _version_in(out) if rc == 0 else None
    if nv is None:
        rows.append((WARN, "Node", "NOT CHECKED: `node` could not be run (%s); the browser server needs Node.js %d or newer%s"
                     % (out or "no output", NODE_FLOOR, ("; " + restart_after(harness)) if windows else "")))
    elif nv[0] < NODE_FLOOR:
        rows.append((WARN, "Node", "%s is below %d, which Playwright MCP asks for" % (_dotted(nv), NODE_FLOOR)))
    else:
        rows.append((OK, "Node", _dotted(nv)))
    if not windows:
        return rows
    return rows + windows_rows(env, run, isfile, which, python, home, harness)


def windows_rows(env, run, isfile, which, python, home=None, harness=None):
    """The Windows half of `check_platform`: Python (and `python3` on PATH), Git Bash, and the home check (Git Bash's home against Windows').

    Its own function so `jobsearch-core` (`core_server/`, B1) asks exactly these three questions of the machine and never carries a second copy of them.
    Every argument is a test seam, as in `check_platform`; `env`, `run`, `isfile`, `which` and `python` have no default here.
    `harness` (the MCP client's name) picks the Git Bash variables and the program a line says to restart: OpenCode, else the Claude app."""
    rows, app, restart = [], app_name(harness), restart_after(harness)
    floor = _dotted(PYTHON_FLOOR)
    if python[:2] < PYTHON_FLOOR:
        rows.append((BAD, "Python", "%s is below %s; install Python %s or newer with the Python install manager, then restart %s" % (_dotted(python), floor, floor, app)))
    elif which("python3") is None:
        rows.append((BAD, "Python", "NOT READY: `python3` is not on PATH; jobsearch's hooks and servers start `python3`. Install Python %s or newer with the Python install "
                     "manager; %s" % (floor, restart)))
    else:
        rows.append((OK, "Python", "%s, `python3` resolves to %s" % (_dotted(python), which("python3"))))
    bash = _git_bash_path(env, isfile, harness)
    if bash is None:
        rows.append((BAD, "Git Bash", "NOT READY: jobsearch on Windows needs Git for Windows (Git Bash) for its skills; %s" % restart))
        rows.append((WARN, "home check", "NOT CHECKED: it runs Git Bash, which was not found"))
        return rows
    rows.append((OK, "Git Bash", bash))
    py_home = home or os.path.expanduser("~")
    rc, out = run([bash, "-c", "cd ~ && pwd -W"])
    if rc != 0 or not out:
        rows.append((WARN, "home check", "NOT CHECKED: Git Bash's home could not be read (%s)" % (out or "no output")))
    elif _same_folder(out, py_home):
        rows.append((OK, "home check", "Git Bash and Windows share the home folder %s" % py_home))
    else:
        rows.append((BAD, "home check", "NOT READY: Git Bash's home (%s) is not Windows' home (%s); jobsearch's skills look for their launcher in the first and it is "
                     "in the second. Remove the HOME variable you set, or set it to %s, then restart %s" % (out, py_home, py_home, app)))
    return rows
