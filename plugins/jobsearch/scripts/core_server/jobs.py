"""The start-up jobs, in order (docs/design-jobsearch-harness-neutral.md section 3.1, B1; dev 1237).

`run_all` is the whole start-up and runs on ONE background thread started after `initialize` was answered, so the harness's start-up timeout (30 s on OpenCode, `MCP_TIMEOUT` on Claude
Code) never kills the server. Each job ends in an outcome (`status_file.Outcomes.record`): the file is rewritten after every one, so a person or a hook that looks mid-way sees a true partial.

  1  profile        which profile is bound, and where the state lives
  2  stamp          the version stamp; a profile stamped by a NEWER engine blocks jobs 3 to 5 (they write to it)
  3  journal_fired  `journal.py --fired`: the evidence a session existed, written before any model turn
  4  migrate        `migrate.py --hook --profile-half`: the profile half; the machine half stays a SessionStart hook (it acts on Claude Code's own install)
  5  drift_guard    `drift_guard.py`: the rulebook-staleness check
  6  connectors     `ensure_connectors.py`, on Claude Code only (claude.ai connectors exist nowhere else)
  7  node           the Node check          8  gmail-multi    the gmail-multi check        9  windows    Python, Git Bash, the two homes (Windows only)

A job that raises is a `not_checked` outcome naming the exception, never a dead thread: the next job still runs. A profile job with no profile bound is `skipped`, saying so.

Capability module: standard library, `_root`, and the sibling modules. Python 3.9+."""

import json
import os
import sys
import traceback

import _root
from core_server import engine_stamp, machine, procs, status_file

TIMEOUTS = {"journal.py": 15, "migrate.py": 60, "drift_guard.py": 15, "ensure_connectors.py": 90}
REFUSED_MARK = "Nothing was written."          # journal.pin_refusal's last sentence: a pinned-ahead profile refused, on purpose


class Ctx(object):
    """What a job reads. Every field is a seam: a test builds one over a scratch folder and a fake `run`."""

    def __init__(self, scripts_dir, engine_version, harness, profile, state_dir, home=None, config_dir=None, windows=None, env=None, run=None, session_id="", clock=None, bound=True):
        self.scripts_dir, self.engine_version, self.harness = scripts_dir, engine_version, harness
        self.profile, self.state_dir = profile, state_dir
        self.bound = bound      # False when the profile was found ONLY through the remembered pointer: `run` then does not hand a child the profile as its working directory (`binding.py --assert` would call that evidence)
        self.home = home or os.path.expanduser("~")
        self.config_dir = config_dir
        self.windows = (os.name == "nt") if windows is None else windows
        self.env = os.environ if env is None else env
        self.run = run or procs.run_script
        self.session_id = session_id
        self.clock = clock or status_file.now_iso


def detect_profile(home=None):
    """`(profile | None, state_dir)`. An unbound resolution is no profile; a disposable one (a fixture, a temp tree) keeps its state at home, as `_root.state_root` does."""
    root = _root.profile_root()
    if _root.is_unbound(root) or not _root.looks_like_profile(root):
        return None, status_file.home_state_dir(home)
    if _root.is_disposable_profile(root):
        return str(root), status_file.home_state_dir(home)
    return str(root), os.path.join(str(root), _root.STATE_DIRNAME)


def _from_script(result, what):
    """`(state, detail, lines)` for a finished child: stdout lines are the person-facing lines; a non-zero exit, a deadline or stderr noise is `not_checked`, never a quiet done."""
    if result["timed_out"] or result["error"]:
        return "not_checked", "%s did not finish: %s" % (what, result["error"]), []
    lines = [x for x in result["stdout"].splitlines() if x.strip()]
    if result["code"] != 0:
        return "not_checked", "%s exited %s: %s" % (what, result["code"], (result["stderr"] or result["stdout"]).strip()[-200:]), lines
    if result["stderr"].strip():
        return "done", "%s ran (stderr: %s)" % (what, result["stderr"].strip()[-160:]), lines
    return "done", "%s ran" % what, lines


def _hook_json(lines):
    """A `--hook` run that queued a `systemMessage` prints ONE JSON object; its message and `additionalContext` are the lines, so none is lost."""
    text = "\n".join(lines).strip()
    if not text.startswith("{"):
        return lines
    try:
        doc = json.loads(text)
    except ValueError:
        return lines
    out = [str(doc.get("systemMessage") or "")]
    extra = ((doc.get("hookSpecificOutput") or {}).get("additionalContext")) or ""
    out += extra.splitlines()
    return [x for x in out if x.strip()]


def job_profile(ctx, st):
    if ctx.profile is None:
        return "done", "no profile is bound here; state goes to %s" % ctx.state_dir, []
    return "done", "profile %s" % ctx.profile, []


def job_stamp(ctx, st):
    state, detail, lines, blocked = engine_stamp.check(ctx.state_dir, ctx.engine_version, ctx.harness, ctx.clock())
    st["blocked"] = blocked
    return state, detail, lines


def _payload(ctx):
    return json.dumps({"session_id": ctx.session_id, "cwd": ctx.profile or ""})


def job_journal_fired(ctx, st):
    result = ctx.run(ctx.scripts_dir, "journal.py", ["--fired"], cwd=ctx.profile, timeout=TIMEOUTS["journal.py"], stdin_text=_payload(ctx))
    state, detail, lines = _from_script(result, "journal.py --fired")
    if state == "done" and result["stderr"].strip():
        state = "not_checked"                       # `--fired` says "could not record" on stderr and still exits 0: a failure to record is not a done
    return ("refused" if state == "done" and any(REFUSED_MARK in x for x in lines) else state), detail, lines


def job_migrate(ctx, st):
    result = ctx.run(ctx.scripts_dir, "migrate.py", ["--hook", "--profile-half"], cwd=ctx.profile, timeout=TIMEOUTS["migrate.py"], stdin_text=_payload(ctx))
    state, detail, lines = _from_script(result, "migrate.py --profile-half")
    lines = _hook_json(lines)
    if state != "done":
        return state, detail, lines
    if any("Not stamped" in x for x in lines):
        return "pending", "a profile migration could not finish; it is offered again at the next session", lines
    if any(REFUSED_MARK in x for x in lines):
        return "refused", "the profile is pinned above this engine", lines
    return "done", detail, lines


def job_drift_guard(ctx, st):
    result = ctx.run(ctx.scripts_dir, "drift_guard.py", [], cwd=ctx.profile, timeout=TIMEOUTS["drift_guard.py"], stdin_text=_payload(ctx))
    return _from_script(result, "drift_guard.py")


def project_dir(env):
    """The folder this session has open: Claude Code's `CLAUDE_PROJECT_DIR`, else the folder it started this server in. The profile can be elsewhere."""
    return env.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def job_connectors(ctx, st):
    result = ctx.run(ctx.scripts_dir, "ensure_connectors.py", ["--project=%s" % project_dir(ctx.env)], cwd=ctx.profile, timeout=TIMEOUTS["ensure_connectors.py"], stdin_text="")
    return _from_script(result, "ensure_connectors.py")


def job_node(ctx, st):
    return machine.node_check(env=ctx.env, home=ctx.home, harness=ctx.harness)


def job_gmail(ctx, st):
    return machine.gmail_check(ctx.harness, ctx.config_dir, home=ctx.home, env=ctx.env, dirs=(project_dir(ctx.env), ctx.profile))


def job_windows(ctx, st):
    return machine.windows_check(env=ctx.env, home=ctx.home, harness=ctx.harness)


# (name, needs a profile, writes to it, only on Claude Code, only on Windows, function)
JOBS = (
    ("profile", False, False, False, False, job_profile),
    ("stamp", True, False, False, False, job_stamp),
    ("journal_fired", True, True, False, False, job_journal_fired),
    ("migrate", True, True, False, False, job_migrate),
    ("drift_guard", True, True, False, False, job_drift_guard),
    ("connectors", False, False, True, False, job_connectors),
    ("node", False, False, False, False, job_node),
    ("gmail_multi", False, False, False, False, job_gmail),
    ("windows", False, False, False, True, job_windows),
)


def run_all(ctx, out):
    """Run every job in order, recording each outcome; ends with `out.finish()`. Never raises."""
    st = {"blocked": False}
    for name, needs_profile, writes, claude_only, windows_only, fn in JOBS:
        try:
            if windows_only and not ctx.windows:
                out.record(name, "skipped", "not Windows")
            elif claude_only and ctx.harness != "claude-code":
                out.record(name, "skipped", "claude.ai connectors exist only on Claude Code (this is %s)" % ctx.harness)
            elif needs_profile and ctx.profile is None:
                out.record(name, "skipped", "no profile is bound here")
            elif writes and st["blocked"]:
                out.record(name, "skipped", "the profile was last opened by a newer jobsearch; this copy writes nothing to it")
            else:
                state, detail, lines = fn(ctx, st)
                out.record(name, state, detail, lines)
        except Exception as exc:                                                    # noqa: BLE001 - a job must never kill the thread
            out.record(name, "not_checked", "%s crashed: %s: %s" % (name, type(exc).__name__, exc), [])
            print("jobsearch-core: job %s crashed\n%s" % (name, traceback.format_exc()), file=sys.stderr)
    out.finish()
