#!/usr/bin/env python3
"""windows_probe.py -- what site-studio could not prove about Windows, measured on THIS machine (dev #843, design-site-studio-details-import-windows
8.3, coordinator ruling W2 a.2). Python 3.9, standard library only. Read-only apart from a scratch temp folder it removes.

    python3 windows_probe.py            run every row, print one line each, then the command that reports the results

Each row prints `<row>: PASS | FAIL | NOT CHECKED <reason>`, `<reason>` being a code from `reportcause.grammar.PROBE_REASONS_BY_ROW` (the
SAME names `report_probe.py` accepts, so what is printed can be reported as it stands). Rows: w-1 (Chrome over the io-pipes), w-2 (a Python 3.9
or newer is found), git-bash, w-4 (a HEIC/TIFF converter), line-endings, hooks (hook.py run directly), refusal (`deploy.py --confirm` is
refused), p-7w-direct (does the guard's parser read Windows-spelled paths; EXPECTED TO FAIL in 0.12.0: POSIX `shlex` reads `.\\scripts\\deploy.py`
as `.scriptsdeploy.py`, which is the measurement dev #1112 needs) and the two `p-7w-session-*` rows, which this script cannot measure: it
prints the steps, and the person adds their answers to the command.

NOTHING PERSONAL CROSSES. A row's screen detail is redacted (every spelling of the home folder, case-insensitively, and the bare user name,
`redact`), and the report is built only from the closed tokens (`report_probe.py`): no path, user name or free text can be in it.

Windows is the machine this measures. Run elsewhere it still runs, and says so: `w-1` and `refusal` are NOT CHECKED (`other`) there, since
the Windows refusal and the Windows launch cannot happen on another OS. Every claim about Windows stays UNVERIFIED until this has run on a
real Windows machine and been reported.
"""
import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _windows  # noqa: E402
import platform_check  # noqa: E402
from reportcause.grammar import PROBE_REASONS_BY_ROW, PROBE_ROWS  # noqa: E402

PLUGIN_ROOT = os.path.dirname(HERE)
SESSION_ROWS = ("p-7w-session-bash", "p-7w-session-ps")
SCRIPT_ROWS = tuple(r for r in PROBE_ROWS if r not in SESSION_ROWS)
PY_CHECK = "import sys; sys.exit(sys.version_info < (3, 9))"
SUBPROCESS_TIMEOUT = 60


# ----------------------------------------------------------------------------------------------------------- redaction (r1-s8)
def _variants(path):
    """Every spelling of a folder: as given, with the other slash, doubled backslashes, `file:///` and the 8.3-free forms."""
    out = set()
    for p in {path, os.path.realpath(path) if os.path.exists(path) else path}:
        if not p:
            continue
        fwd, back = p.replace("\\", "/"), p.replace("/", "\\")
        out.update({p, fwd, back, back.replace("\\", "\\\\"), "file:///" + fwd.lstrip("/")})
    return out


def redact(text, env=None):
    """`text` with the home folder (every spelling, any case), the temp folder and the bare user name replaced. A defence in depth."""
    env = os.environ if env is None else env
    homes, users = set(), set()
    for name in ("HOME", "USERPROFILE"):
        if env.get(name):
            homes |= _variants(env[name])
    homes |= _variants(os.path.expanduser("~"))
    if env.get("HOMEDRIVE") and env.get("HOMEPATH"):
        homes |= _variants(env["HOMEDRIVE"] + env["HOMEPATH"])
    for name in ("USERNAME", "USER", "LOGNAME"):
        if env.get(name):
            users.add(env[name])
    try:
        users.add(getpass.getuser())
    except Exception:
        pass
    for home in sorted((h for h in homes if len(h) > 1), key=len, reverse=True):
        text = re.sub(re.escape(home), "~", text, flags=re.IGNORECASE)
    for user in sorted((u for u in users if len(u) > 1), key=len, reverse=True):
        text = re.sub(re.escape(user), "<user>", text, flags=re.IGNORECASE)
    tmp = tempfile.gettempdir()
    for t in sorted(_variants(tmp), key=len, reverse=True):
        text = re.sub(re.escape(t), "<tmp>", text, flags=re.IGNORECASE)
    return text


# ----------------------------------------------------------------------------------------------------------------------- rows
def _run(argv, **kw):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=SUBPROCESS_TIMEOUT, **kw)


def row_w1():
    if not _windows.is_windows():
        return "not-checked", "other", "this machine is not Windows"
    # browser.py is an ENTRY POINT (segmentation G5.L2: nothing imports one), so the launch runs as the program it is and answers one JSON line.
    try:
        done = _run([sys.executable, "-X", "utf8", os.path.join(HERE, "browser.py"), "--probe-windows"])
    except subprocess.TimeoutExpired:
        return "fail", "timeout", "Chrome started and did not answer"
    except (OSError, subprocess.SubprocessError) as e:
        return "fail", "other", "windows_probe.py could not start browser.py: %s" % type(e).__name__
    lines = [ln.strip() for ln in done.stdout.decode("utf-8", "replace").splitlines() if ln.strip()]
    try:
        result, reason, detail = json.loads(lines[-1])
    except (ValueError, IndexError, TypeError):  # dev 1212: say what browser.py printed instead (line_for redacts it)
        return "fail", "other", "browser.py exited %s without its JSON line; its last line: %s" % (
            getattr(done, "returncode", "?"), lines[-1][:200] if lines else "nothing")
    return result, reason, str(detail)


def row_w2():
    found = [(n, shutil.which(n)) for n in ("python", "python3", "py", "pymanager")]
    found = [(n, p) for n, p in found if p]
    if not found:
        return "fail", "none-found", "none of python, python3, py, pymanager is on PATH"
    saw_old = saw_stub = False
    for name, path in found:
        try:
            rc = _run([path, "-c", PY_CHECK]).returncode
        except (OSError, subprocess.SubprocessError):
            rc = None
        if rc == 0:
            return "pass", "ok", name
        if rc == 1:
            saw_old = True
        elif "windowsapps" in path.lower():
            saw_stub = True
    return "fail", "too-old" if saw_old else "store-stub" if saw_stub else "other", "no interpreter on PATH ran 3.9 or newer"


def row_git_bash():
    path = _windows.git_bash_path()
    if not path:
        return "fail", "not-found", "Git Bash was not found"
    try:
        return ("pass", "ok", "bash.exe --version ran") if _run([path, "--version"]).returncode == 0 else ("fail", "does-not-run", "bash.exe")
    except (OSError, subprocess.SubprocessError):
        return "fail", "does-not-run", "bash.exe did not start"


def row_w4():
    for name in ("magick", "heif-convert", "convert", "ffmpeg"):
        if shutil.which(name):
            return "pass", "ok", name
    return "not-checked", "none", "no HEIC or TIFF converter found (not a failure: images in other formats need none)"


def row_line_endings():
    git = shutil.which("git")
    attrs = os.path.join(PLUGIN_ROOT, ".gitattributes")
    if not git or not os.path.isfile(attrs):
        return "not-checked", "other", "git or the plugin's .gitattributes is missing"
    work = tempfile.mkdtemp(prefix="ss-probe-lines-")
    try:
        env = dict(os.environ, GIT_AUTHOR_NAME="probe", GIT_AUTHOR_EMAIL="probe@example.invalid", GIT_COMMITTER_NAME="probe",
                   GIT_COMMITTER_EMAIL="probe@example.invalid")
        with open(attrs, "rb") as src, open(os.path.join(work, ".gitattributes"), "wb") as dst:
            dst.write(src.read())
        with open(os.path.join(work, "page.md"), "wb") as fh:
            fh.write(b"one\ntwo\n")
        for argv in (["init", "-q"], ["add", ".gitattributes", "page.md"], ["commit", "-q", "-m", "x"]):
            if _run([git, "-C", work] + argv, env=env).returncode != 0:
                return "not-checked", "other", "git could not make the scratch repo"
        os.remove(os.path.join(work, "page.md"))
        if _run([git, "-C", work, "checkout", "--", "page.md"], env=env).returncode != 0:
            return "not-checked", "other", "git could not check the file out"
        with open(os.path.join(work, "page.md"), "rb") as fh:
            got = fh.read()
        return ("pass", "ok", "LF") if b"\r" not in got else ("fail", "crlf", "the file came back with CR LF")
    except (OSError, subprocess.SubprocessError):
        return "not-checked", "other", "the scratch repo could not be made"
    finally:
        shutil.rmtree(work, ignore_errors=True)


HOOK_CASES = (                  # (tool, command, the decision hook.py should give: None means no output)
    ("Bash", "ls", None),
    ("PowerShell", "Get-ChildItem", None),
    ("Bash", "echo it's deploy.py", "deny"),
    ("PowerShell", "echo it's deploy.py", "deny"),
)


def row_hooks():
    hook = os.path.join(HERE, "hook.py")
    for tool, cmd, want in HOOK_CASES:
        payload = json.dumps({"tool_name": tool, "tool_input": {"command": cmd}, "cwd": PLUGIN_ROOT, "permission_mode": "default"})
        try:
            p = subprocess.run([sys.executable, "-X", "utf8", hook, "pre-tool-use"], input=payload.encode("utf-8"), stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=SUBPROCESS_TIMEOUT)
        except (OSError, subprocess.SubprocessError):
            return "fail", "no-python", "the interpreter that runs this script could not start hook.py"
        out = p.stdout.decode("utf-8", "replace").strip()
        got = None
        if out:
            try:
                got = json.loads(out)["hookSpecificOutput"]["permissionDecision"]
            except (ValueError, KeyError, TypeError):
                return "fail", "wrong-decision", "hook.py printed something that is not a decision"
        if got != want or (want is None and p.returncode != 0) or (want == "deny" and p.returncode not in (0, 2)):
            return "fail", "wrong-decision", "%s: %s" % (tool, "no decision expected" if want is None else "deny expected")
    return "pass", "ok", "four payloads"


def row_refusal():
    if not _windows.is_windows():
        return "not-checked", "other", "this machine is not Windows"
    work = tempfile.mkdtemp(prefix="ss-probe-site-")
    try:
        deploy = os.path.join(HERE, "deploy.py")
        p = _run([sys.executable, "-X", "utf8", deploy, "--confirm", "0" * 64, "probe", "--repo", work])
        said = p.stdout.decode("utf-8", "replace").strip()
        if p.returncode == 1 and "is refused on Windows" in said and len(said.splitlines()) == 1:
            return "pass", "ok", "one line, exit 1"
        return "fail", "not-refused", "deploy.py --confirm did not print the refusal line and exit 1"
    except (OSError, subprocess.SubprocessError):
        return "not-checked", "other", "deploy.py could not be run"
    finally:
        shutil.rmtree(work, ignore_errors=True)


WINDOWS_SPELLED = ("python .\\scripts\\deploy.py --confirm abc msg", "py scripts/deploy.py --confirm abc msg")


def row_p7w_direct():
    """Does the guard's own parser see a publish in the commands a Windows person types? Run in this process (it is pure parsing)."""
    try:
        from guarding import matching
        missed = [c for c in WINDOWS_SPELLED if not any(k == "confirm" for k, _cwd, _t in matching.scan(c, None))]
    except Exception:
        return "not-checked", "other", "the guard's parser could not run"
    return ("pass", "ok", "both spellings are seen") if not missed else ("fail", "allowed", "%d of %d spellings were not seen as a publish"
                                                                          % (len(missed), len(WINDOWS_SPELLED)))


ROW_FUNCS = {"w-1": row_w1, "w-2": row_w2, "git-bash": row_git_bash, "w-4": row_w4, "line-endings": row_line_endings,
             "hooks": row_hooks, "refusal": row_refusal, "p-7w-direct": row_p7w_direct}


def run_row(row):
    """`(result, reason, detail)`; a row that raises is NOT CHECKED `other`, never a traceback and never a silent pass."""
    try:
        result, reason, detail = ROW_FUNCS[row]()
    except Exception:
        return "not-checked", "other", "the row could not run"
    if reason not in PROBE_REASONS_BY_ROW[row]:
        return "not-checked", "other", "the row gave a reason outside its grammar"
    return result, reason, detail


def line_for(row, result, reason, detail, env=None):
    word = {"pass": "PASS", "fail": "FAIL", "not-checked": "NOT CHECKED"}[result]
    shown = ("%s %s" % (word, reason)) if result != "pass" else word
    return redact("%s: %s (%s)" % (row, shown, detail), env) if detail else "%s: %s" % (row, shown)


def report_command(tokens):
    return '"%s" -X utf8 "%s" %s' % (sys.executable or "python", os.path.join(PLUGIN_ROOT, "scripts", "report_probe.py"), " ".join(tokens))


SESSION_STEPS = (
    "p-7w-session-bash and p-7w-session-ps cannot be measured by a script. In a Claude Code session on this machine, in a scratch site:",
    "  1. ask Claude to run `deploy.py --confirm <digest> \"probe\"` through the Bash tool, and note whether site-studio's ask appeared;",
    "  2. ask the same through the PowerShell tool, and note whether the ask appeared.",
    "Add what you saw to the command below, as p-7w-session-bash:<pass|fail>:<asked|not-asked|refused|other> (and -ps); leave them out if you did not run them.",
)


def main(argv=None):
    rc = platform_check.windows_refusal_rc("windows_probe.py")
    if rc is not None:
        return rc
    ap = argparse.ArgumentParser(prog="windows_probe.py", allow_abbrev=False,
                                 description="Measure what site-studio could not prove about Windows, on this machine, read-only.")
    ap.add_argument("--row", action="append", choices=SCRIPT_ROWS, help="run only this row (repeatable); default: every row")
    args = ap.parse_args(argv)
    if not _windows.is_windows():
        print("note: this machine is not Windows. The rows measure a Windows machine; w-1 and refusal are NOT CHECKED here.")
    tokens = []
    for row in args.row or SCRIPT_ROWS:
        result, reason, detail = run_row(row)
        print(line_for(row, result, reason, detail))
        tokens.append("%s:%s:%s" % (row, result, reason))
    print()
    for line in SESSION_STEPS:
        print(line)
    print("\nTo report these results (nothing but the names above is sent; you are shown the report and asked first):")
    print(report_command(tokens))
    return 0


if __name__ == "__main__":
    sys.exit(main())
