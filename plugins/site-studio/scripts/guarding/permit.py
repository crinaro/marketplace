"""guarding.permit -- on Windows and in OpenCode, the proof that the publish guard asked about THIS command (0.16.0, dev #1112;
docs/design-site-studio-windows-publish.md, D4 to D7). Claude Code on macOS and Linux uses none of it: `refusal_rc` answers None there.

WHY. On Windows a publish can reach the shell without the guard having asked: a hook that timed out, a machine without Git Bash, a
command shape nobody listed. So the publish verb checks too. When the guard asks, it issues a permit: a random code, one file per
publish the command holds (`issue`), and the code goes into the command the person is shown (`rewritten`, through the hook's
`updatedInput`). The verb goes on only when its environment carries a code whose file names this publish (`take`), and a file is
claimed by a rename, so one ask allows one publish. When the person says no, the rewritten command never runs, the model never sees
the code, and a retry in any other shape carries none.

TWO OTHER WAYS ON, each a person or another guard:
  - a yes typed at a real terminal (`typed_yes`): a tool call, a pipe and a scheduled run have none;
  - `child_env`: a publish the person already allowed (`adopt.py apply`) starts `deploy.py --confirm` for the digest it built.

IN OPENCODE (`OPENCODE=1` and no `CLAUDECODE`), on every system (0.19.2, dev #1290): site-studio's loader asks, and OpenCode goes on without
a plugin it could not load, saying so only in its log. So the loader sets `OPENCODE_ENV` in the environment of a command the person allowed,
after the yes and before it starts, and the verb refuses without it. It lasts as long as that command, and a program the command starts has
it too. The refusal never names it.

WHAT IT DOES NOT PROVE: that the person said yes to a prompt another plugin or hook of theirs answers for them, or anything against
a model that writes a permit file by hand. The guard, the dry-run record and the review record state the same limit.
"""
import hashlib
import json
import os
import re
import sys
import time
import uuid

import _windows

ENV = "SITE_STUDIO_ASK"
OPENCODE_ENV = "SITE_STUDIO_OPENCODE_ASKED"   # the OpenCode registry's `guard.proof`; a maintainers' test holds the two equal
OPENCODE_UNASKED = ("OpenCode started it without site-studio's question, so site-studio is probably not loaded in this session. Quit OpenCode, open it "
                    "again and check that typing /site-studio lists its commands, then try again; or publish from Claude Code")
OPENCODE_DECLINED = _windows.WHY["declined"] + "; run it again and type yes if you want it"
IN_CHECK_ENV = "SITE_STUDIO_IN_CHECK"          # set for a command of the site's own (`deploying/ownchecks.py`): a check never changes what the public can see (dev 1293)
CHECKS_EFFECT = "runs your own code on this computer, with your login"
MAX_AGE = 12 * 3600                      # seconds a prompt may wait for its answer
REWRITABLE = ("Bash", "PowerShell")      # the tools whose command the harness lets a hook change (Monitor ignores `updatedInput`)
_CODE = re.compile(r"[0-9a-f]{32}\Z")
CODE_NOTE = " (site-studio puts a one-time code, %s, in front of the command: it is how the publish knows you were asked.)" % ENV
NOT_REWRITABLE = ("On Windows site-studio publishes only through Claude's PowerShell or Bash tool, where it can ask you and show that it "
                  "asked. Run the same command there.")


def folder(env=None):
    """Where the permits are: the person's own local folder, the same for the guard and the verb whichever shell started them."""
    env = os.environ if env is None else env
    base = env.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "site-studio", "asked")


def _path(where, code, kind, subject):
    name = hashlib.sha256(("%s\0%s" % (kind, subject)).encode("utf-8")).hexdigest()[:16]
    return os.path.join(where, "%s-%s.json" % (code, name))


def _sweep(where, now):
    """Remove files older than any prompt may wait. Best effort: a file in use stays for the next time."""
    for name in os.listdir(where):
        path = os.path.join(where, name)
        try:
            if now - os.path.getmtime(path) > MAX_AGE:
                os.remove(path)
        except OSError:
            pass


def issue(grants, env=None, now=None):
    """Write one permit per `(kind, subject)` and return the code. Raises when one cannot be written (the guard then denies)."""
    now = time.time() if now is None else now
    where, code = folder(env), uuid.uuid4().hex
    os.makedirs(where, exist_ok=True)
    _sweep(where, now)
    for kind, subject in sorted(set(grants)):
        with open(_path(where, code, kind, subject), "x", encoding="utf-8") as fh:
            json.dump({"v": 1, "kind": kind, "subject": subject, "at": now}, fh)
    return code


def _shape_ok(got, kind, subject, now):
    return (isinstance(got, dict) and set(got) == {"v", "kind", "subject", "at"} and got["v"] == 1 and got["kind"] == kind
            and got["subject"] == subject and type(got["at"]) in (int, float) and -60 <= now - got["at"] <= MAX_AGE)


def take(kind, subject, env=None, now=None):
    """True when this process carries a live permit for exactly this publish; the permit is used up. A file that cannot be claimed
    (already used, held open) or read, a wrong shape, and one from the future or too old are all False."""
    env = os.environ if env is None else env
    now = time.time() if now is None else now
    code = env.get(ENV) or ""
    if not _CODE.match(code):
        return False
    path = _path(folder(env), code, kind, subject)
    claimed = "%s.%s.used" % (path, uuid.uuid4().hex)
    try:
        os.rename(path, claimed)
        with open(claimed, "r", encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return False
    try:
        os.remove(claimed)
    except OSError:
        pass                              # it is renamed already, so it can never be claimed again
    return _shape_ok(got, kind, subject, now)


def rewritten(tool_name, tool_input, code):
    """`tool_input` with the code set in front of the command, in that tool's own shell. Every other field is kept."""
    lead = "$env:%s='%s'; " if tool_name == "PowerShell" else "export %s=%s; "
    return dict(tool_input, command=lead % (ENV, code) + tool_input["command"])


def asked(payload, env, grants, reason):
    """(decision, reason, updated input) of an ask on Windows: the permit is issued and its code put into the command the person is
    shown. A tool whose command a hook cannot change is denied, with the way on."""
    tool, ti = payload.get("tool_name"), payload.get("tool_input")
    if tool not in REWRITABLE or not isinstance(ti, dict) or not isinstance(ti.get("command"), str):
        return "deny", NOT_REWRITABLE, None
    return "ask", reason + CODE_NOTE, rewritten(tool, ti, issue(grants, env))


def child_env(kind, subject, env=None):
    """The environment for a publish the person has already allowed, started by this one; None (inherit) off Windows."""
    if not _windows.is_windows():
        return None
    env = dict(os.environ if env is None else env)
    env[ENV] = issue([(kind, subject)], env)
    return env


def _is_tty(stream):
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def typed_yes(what, stdin=None, stderr=None, effect="changes what the public can see"):
    """None without a terminal, else whether the person typed `yes`. The end of the input is a no."""
    stdin, stderr = stdin or sys.stdin, stderr or sys.stderr
    if not (_is_tty(stdin) and _is_tty(stderr)):
        return None
    stderr.write("site-studio: %s %s. Type yes to go on: " % (what, effect))
    stderr.flush()
    return stdin.readline().strip().lower() == "yes"


def in_opencode(env=None):
    """True when OpenCode's shell tool started this process, and Claude Code did not."""
    env = os.environ if env is None else env
    return env.get("OPENCODE") == "1" and not env.get("CLAUDECODE")


def needs_proof(env=None):
    """True where a public write goes on only with proof of an ask."""
    return _windows.is_windows() or in_opencode(env)


def opencode_line(what, why):
    return "site-studio: %s did not run: %s" % (what, why)


def in_check_rc(what, env=None):
    """1 after one line on stderr when a site's own check started this process, on every system; else None."""
    if not (os.environ if env is None else env).get(IN_CHECK_ENV):
        return None
    _windows.mark_refused()
    print("site-studio: %s did not run: one of the site's own checks started it, and a check can't change what the public can see" % what, file=sys.stderr)
    return 1


def refusal_rc(what, kind, subject="", env=None):
    """The one checkpoint of every public write: None to go on; where proof is needed and there is none, one line on stderr and 1. Inside a
    site's own check it always refuses."""
    rc = in_check_rc(what, env)
    if rc is not None:
        return rc
    if not needs_proof(env):
        return None
    env = os.environ if env is None else env
    opencode = in_opencode(env)
    if env.get(OPENCODE_ENV) == "1" if opencode else take(kind, subject, env):
        return None
    typed = typed_yes(what, effect=CHECKS_EFFECT) if kind == "checks" else typed_yes(what)
    if typed:
        return None
    if opencode:
        _windows.mark_refused()
        why = OPENCODE_DECLINED if typed is False else OPENCODE_UNASKED      # each says what to do next
        print(opencode_line(what, why), file=sys.stderr)
        return 1
    why = "declined" if typed is False else ("unasked" if _windows.git_bash_path(env) else "git-bash")
    _windows.mark_refused()
    print(_windows.refusal_line(what, why), file=sys.stderr)
    return 1
