#!/usr/bin/env python3
"""hook.py -- the ONE Python entry point of site-studio's hooks (0.12.0, dev #843; design-site-studio-details-import-windows 8.2).
Python 3.9, standard library only.

    python3 hook.py session-start      the SessionStart hook: when the session's project holds site/site.json that mentions
                                       site-studio, print doctor's one line and sync_main's at most one; always exit 0
    python3 hook.py pre-tool-use       the PreToolUse hook: read the payload from stdin; unless it names a publish verb start
                                       nothing and exit 0; else run the publish guard and exit 0 or 2

WHY IT EXISTS. hooks.json's commands used to start `doctor.py`, `sync_main.py` and `publish_guard.py` as three programs, each through a
hard-coded `python3`, which a Windows machine often lacks (it has `python` or `py`). The commands in hooks.json keep their shell
pre-filters (so a payload that names no publish verb starts no Python at all, S1) and now find an interpreter that is 3.9 or newer
among `python3`, `python` and `py`, then run this one file, which starts the three as programs with that same interpreter (`sys.executable`). They are
entry points, and nothing imports an entry point (segmentation G5.L2), so this file imports none of them and relays what each prints.

THE FILTER IS REPEATED HERE as a defence (case-insensitive, the same four shapes as hooks.json's `case` patterns), so a change to the
shell pattern can never let a payload skip the guard it would have reached. FAIL CLOSED, as the guard is: any exception in
`pre-tool-use` prints one line to stderr and exits 2.

STDOUT. On `pre-tool-use` stdout is exactly what the guard prints (one JSON object, or nothing): this script never prints the Windows
note, and is not an entry point that registers it (tests/test_windows_note.py lists it as an exception with that reason).

UNVERIFIED under the harness on every OS: a plugin hook runs the INSTALLED copy, and nothing here runs under Claude Code (P-7).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# The four payload shapes that start the guard (hooks.json's `case` patterns, case-insensitive; `.` of a glob is a literal dot).
FILTER = re.compile(r"deploy\.py|adopt\.py.*report|adopt\.py.*apply|repos\.py.*(create-public|first-publish)", re.IGNORECASE | re.DOTALL)


def names_a_publish_verb(text):
    return bool(FILTER.search(text))


def _utf8(stream):
    try:
        stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _program(script, args, env, stdin_text, timeout):
    """Run `script` (a sibling entry point) with this interpreter; (returncode, stdout, stderr), both decoded as UTF-8. Raises on a launch fault or a timeout."""
    child = dict(os.environ)
    child.update(env or {})
    child["PYTHONIOENCODING"] = "utf-8"
    done = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, script)] + list(args), input=stdin_text, env=child, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8", errors="replace")
    return done.returncode, done.stdout, done.stderr


def session_start(env=None, out=None):
    """doctor's hook line and sync_main's, each as its own program; 0 always. Silent unless site/site.json mentions site-studio."""
    env = os.environ if env is None else env
    out = sys.stdout if out is None else out
    try:
        project = env.get("CLAUDE_PROJECT_DIR") or "."
        path = os.path.join(project, "site", "site.json")
        if not os.path.isfile(path):
            return 0
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            if "site-studio" not in fh.read():
                return 0
        for script in ("doctor.py", "sync_main.py"):
            try:
                _rc, said, _err = _program(script, ["--hook"], {"CLAUDE_PROJECT_DIR": project}, "", 60)
                out.write(said)
            except (Exception, SystemExit):       # a failing check never fails the session
                pass
    except Exception:
        pass
    return 0


def pre_tool_use(stdin=None, env=None):
    """0 when the payload names no publish verb, else the guard's decision: 0, or 2. Any fault is 2."""
    try:
        raw = (stdin or sys.stdin).read()
        if not names_a_publish_verb(raw):
            return 0
        rc, said, err = _program("publish_guard.py", [], env, raw, 45)
        sys.stdout.write(said)
        sys.stderr.write(err)
        return 0 if rc == 0 else 2
    except BaseException as exc:                   # fail CLOSED, like the guard
        sys.stderr.write("site-studio: the publish guard could not run (%s: %s); blocked\n" % (type(exc).__name__, exc))
        return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in ("session-start", "pre-tool-use"):
        sys.stderr.write("usage: hook.py session-start|pre-tool-use\n")
        return 2
    _utf8(sys.stdin)
    if argv[0] == "session-start":
        return session_start()
    return pre_tool_use()


if __name__ == "__main__":
    sys.exit(main())
