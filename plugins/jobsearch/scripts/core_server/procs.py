"""One engine script as one child process (docs/design-jobsearch-harness-neutral.md section 3.3, B1; dev 1237).

The only place `jobsearch-core` starts a child. The rules, each one a defect somewhere else:
  * ARGV, NEVER A SHELL: the command is `[python, "-X", "utf8", <scripts dir>/<name>, *args]`, so an argument holding `;`, `$(...)` or a quote is one argument and nothing more;
  * NO INHERITED STDIN: the server's own stdin is the MCP wire. A child that read it would swallow the client's next request, so stdin is always a pipe this module closes (it carries
    `stdin_text`, empty by default; a hook-shaped script gets its JSON payload there);
  * A DEADLINE: `timeout` seconds, then the child is killed and the result says `timed_out`; a start-up job and a `run` call can never hang the server;
  * TEXT IS UTF-8: the parent names the encoding it reads with, and the child is STARTED in Python's UTF-8 mode (`-X utf8`, 3.7+): on Windows a script's stdout and stderr are
    otherwise the ANSI code page, and a script that prints U+2B50 dies with UnicodeEncodeError (run 50917409943, dev 1237). Only a hook or a server reconfigures its own stdio, so
    the flag is how every other script gets UTF-8; `check_text_io.py` (family `utf8-start`) refuses an argv here without it.

Capability module: standard library only. Python 3.9+."""

import os
import subprocess
import sys

RUN_TIMEOUT = 120               # seconds a `run` call may take (design section 3.2)
OUTPUT_LIMIT = 200000           # characters of stdout or stderr handed back; the rest is cut and the cut is said


def _cut(text):
    text = text or ""
    if len(text) <= OUTPUT_LIMIT:
        return text
    return text[:OUTPUT_LIMIT] + "\n[cut: %d more characters]" % (len(text) - OUTPUT_LIMIT)


def _text(value):
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")


def run_script(scripts_dir, name, args=(), cwd=None, timeout=RUN_TIMEOUT, stdin_text="", env=None, python=None):
    """Run `<scripts_dir>/<name>`; `{"code", "stdout", "stderr", "timed_out", "error"}` (`code` None when it did not run or did not finish). Never raises."""
    path = os.path.join(scripts_dir, name)
    argv = [python or sys.executable, "-X", "utf8", path] + [str(a) for a in args]
    try:
        r = subprocess.run(argv, cwd=cwd or None, input=stdin_text or "", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        return {"code": None, "stdout": _cut(_text(exc.stdout)), "stderr": _cut(_text(exc.stderr)), "timed_out": True, "error": "no answer in %s s" % timeout}
    except OSError as exc:
        return {"code": None, "stdout": "", "stderr": "", "timed_out": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"code": r.returncode, "stdout": _cut(r.stdout), "stderr": _cut(r.stderr), "timed_out": False, "error": None}
