"""`jobsearch-core`: the two tools and the start-up thread (docs/design-jobsearch-harness-neutral.md sections 3.1 to 3.3, W-floor, R-enum, B1; dev 1237).

`Core` is what `protocol.serve` talks to.
  initialize      records `clientInfo` (the harness name, and the floor line a Claude Code below 2.1.139 is owed) and answers; `after_initialize` then starts the jobs on one thread
  status          the start-up outcomes, every NOT READY line, jobsearch-browser's sites, and what is waiting (`status_text.build`)
  run             `{script, args}`: one engine script from the generated enum, as a child process with argv and no shell, the profile as working directory, 120 s

EVERY tool result carries the floor line first when the client is a Claude Code below the floor (W-floor): `status` and `run` alike, as separate leading text.
`run` refuses a script outside the enum as an `isError` result naming the rule (R-enum); the client-side `enum` in `inputSchema` is a hint, this check is the control. It also
refuses `voice_check.py --use-as-written`: that is the candidate's own yes, recorded only by the session they are in, through the launcher (dev 1260).

Capability module: sibling modules, `_root`. Python 3.9+."""

import json
import os
import threading

import _engine_version
import _root
from core_server import floor, jobs, machine, procs, run_enum, status_file, status_text
from core_server.protocol import UnknownTool

RUN_SCRIPTS = run_enum.SCRIPTS
JOIN_FOR_STATUS = 8             # seconds `status` waits for a running start-up before answering with what it has


def engine_version_of(scripts_dir):
    return _engine_version.version(os.path.dirname(scripts_dir), "")


def default_ctx(scripts_dir, harness):
    profile, state_dir = jobs.detect_profile()
    return jobs.Ctx(scripts_dir, engine_version_of(scripts_dir), harness, profile, state_dir, session_id=os.environ.get("CLAUDE_CODE_SESSION_ID", ""), bound=_bound())


def _bound():
    """Whether this server's own resolution of the profile rests on evidence, as `binding.py --assert` reads it: `CLAUDESEARCH_ROOT`, or a profile marker at or above the working directory. The remembered pointer
    alone is not evidence. Re-derived here from `_root` because `binding.py` is an entry point and a package never imports one (segmentation G5.L2)."""
    if os.environ.get("CLAUDESEARCH_ROOT"):
        return True
    cur = os.path.abspath(os.getcwd())
    while True:
        if _root.looks_like_profile(cur):
            return True
        parent = os.path.dirname(cur)
        if parent == cur:
            return False
        cur = parent


def tool_specs():
    return [
        {"name": "status", "description": "jobsearch's start-up outcomes and every NOT READY line (this server, gmail-multi, jobsearch-browser), then what is waiting. Call it first, every session.",
         "inputSchema": {"type": "object", "properties": {}}},
        {"name": "run", "description": "Run one jobsearch engine script by name, with the profile as working directory. Arguments are passed as argv, never through a shell; 120 s limit.",
         "inputSchema": {"type": "object", "properties": {"script": {"type": "string", "enum": list(RUN_SCRIPTS), "description": "an engine script the agents call"},
                                                          "args": {"type": "array", "items": {"type": "string"}, "description": "its arguments, one string each"},
                                                          "root": {"type": "string", "description": "the profile root the dispatching session named, when this session was not started inside the profile (what the CLAUDESEARCH_ROOT= prefix did for a shell call)"}},
                         "required": ["script"]}},
    ]


def _text(text, is_error=False):
    out = {"content": [{"type": "text", "text": text}]}
    if is_error:
        out["isError"] = True
    return out


class Core(object):
    def __init__(self, scripts_dir, make_ctx=None, spawn=None):
        self.scripts_dir = scripts_dir
        self._make_ctx = make_ctx or default_ctx
        self._spawn = spawn or (lambda fn: _start_thread(fn))
        self.client_info, self.harness, self.floor_line = None, "unknown", None
        self.ctx, self.out, self.thread = None, None, None

    def initialize(self, params):
        info = params.get("clientInfo")
        self.client_info = info if isinstance(info, dict) else None
        name = (info or {}).get("name") if isinstance(info, dict) else None
        self.harness = name.strip().lower() if isinstance(name, str) and name.strip() else "unknown"
        self.floor_line = floor.floor_line(self.client_info)
        return {}

    def _ensure(self):
        if self.ctx is None:
            self.ctx = self._make_ctx(self.scripts_dir, self.harness)
            self.out = status_file.Outcomes(self.ctx.state_dir, self.ctx.engine_version, self.harness, self.ctx.profile, clock=self.ctx.clock, session_id=self.ctx.session_id)
        return self.ctx

    def after_initialize(self):
        if self.thread is None:
            ctx = self._ensure()
            self.thread = self._spawn(lambda: jobs.run_all(ctx, self.out))

    def wait(self, seconds):
        """Let the start-up thread finish before the process exits (the client closed stdin): a short-lived session still leaves a COMPLETE `core_status.json`."""
        if self.thread is not None and hasattr(self.thread, "join"):
            self.thread.join(seconds)

    def tools(self):
        return tool_specs()

    def call(self, name, args):
        if name not in ("status", "run"):
            raise UnknownTool(name)
        self._ensure()
        result = self._status() if name == "status" else self._run(args)
        if self.floor_line:
            result["content"].insert(0, {"type": "text", "text": self.floor_line})
        return result

    def _run(self, args):
        script, argv = args.get("script"), args.get("args", [])
        if script not in RUN_SCRIPTS:
            return _text("REFUSED by jobsearch-core: %r is not a script the agents call. `run` starts only these %d: %s" % (script, len(RUN_SCRIPTS), ", ".join(RUN_SCRIPTS)), True)
        if not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
            return _text("REFUSED by jobsearch-core: `args` must be a list of strings, one per argument", True)
        if script == "voice_check.py" and any(a.startswith("--u") for a in argv):      # `--use-as-written` and every abbreviation argparse takes
            return _text("REFUSED by jobsearch-core: `voice_check.py --use-as-written` records the candidate's own yes, so no agent can run it. Hand the finding back instead.", True)
        cwd, env = self.ctx.profile if self.ctx.bound else None, None
        root = args.get("root")
        if root is not None:
            cwd, env, refusal = self._named_root(root)
            if refusal:
                return _text(refusal, True)
        r = self.ctx.run(self.ctx.scripts_dir, script, argv, cwd=cwd, timeout=procs.RUN_TIMEOUT, **({"env": env} if env else {}))
        body = {"exit_code": r["code"], "stdout": r["stdout"], "stderr": r["stderr"]}
        if r["timed_out"] or r["error"]:
            body["error"] = r["error"]
        return _text(json.dumps(body, ensure_ascii=False), bool(r["timed_out"] or r["error"]))

    def _named_root(self, root):
        """`(cwd, env, refusal)` for a `run` call that names its profile: the child gets `CLAUDESEARCH_ROOT=<root>` and the root as its working directory, which `binding.py` reads as evidence (the `env` signal), exactly what the old `CLAUDESEARCH_ROOT=<root>` prefix on a shell call did. A root that is not a profile is refused: naming a folder must never bind it."""
        if not isinstance(root, str) or not root.strip():
            return None, None, "REFUSED by jobsearch-core: `root` must be the profile root, a non-empty string"
        full = os.path.abspath(os.path.expanduser(root))
        if not _root.looks_like_profile(full):
            return None, None, "REFUSED by jobsearch-core: %s is not a job-search profile (no profile marker in it); `run` does not bind a folder that is not one" % full
        env = dict(self.ctx.env)
        env["CLAUDESEARCH_ROOT"] = full
        return full, env, None

    def _live(self, doc):
        """Machine checks that are cheap reads and must answer even while start-up is still on its slow jobs (a cell that asks `status` at once needs the Git Bash line)."""
        ctx, lines = self.ctx, []
        if ctx.windows:
            lines += machine.windows_check(env=ctx.env, home=ctx.home, harness=ctx.harness)[2]
        for name, fn in (("node", jobs.job_node), ("gmail_multi", jobs.job_gmail)):
            if name not in doc["jobs"]:
                lines += fn(ctx, {})[2]
        return lines

    def _status(self):
        if self.thread is not None and hasattr(self.thread, "join"):
            self.thread.join(JOIN_FOR_STATUS)
        ctx = self.ctx
        doc = self.out.snapshot()
        panel = (None, "no profile is bound here")
        if ctx.profile:
            r = ctx.run(ctx.scripts_dir, "panel.py", ["--text", "--full"], cwd=ctx.profile, timeout=30)
            panel = (r["stdout"].strip(), None) if r["code"] == 0 and r["stdout"].strip() else (None, "panel.py gave nothing (%s)" % (r["error"] or "exit %s" % r["code"]))
        browser = machine.browser_status(ctx.home)
        return _text(status_text.build(doc, self._live(doc), browser, panel, self.out.write_error))


def _start_thread(fn):
    t = threading.Thread(target=fn, name="jobsearch-core-startup", daemon=True)
    t.start()
    return t
