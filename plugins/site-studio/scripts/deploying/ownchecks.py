"""deploying.ownchecks -- runs the commands `site.json` `checks` names, before a publish (design-site-studio-full-site section 4.2, dev 1293).
`configschema/checkskey.py` reads the key, `building/declared.py` prints it, `reviews/dryrun.py` records it. Only this module starts a command.

A check is the person's OWN code, run on their computer with their login and network. Nothing here contains it. The rules stop accidents and
surprises: what runs is what was committed and shown, it cannot hang a publish, and a check that could not run is never a pass.

STABLE SIGNATURES:

  for_record(repo)                       -> {} without checks, else {"checks": [...], "tree": hex}: what the dry run adds to its record
  unseen_note(repo)                      -> the dry run's line in OpenCode when the commands were never shown there, else None
  before_publish(repo, digest, out_dir, out)   `--confirm`, before the clone that is pushed exists: refuses a list or a commit that is not the
      recorded one, and in OpenCode a list nobody was shown; then runs them. Without checks it does nothing
  run_alone(repo, show=None, ...)        `deploy.py --checks`: the same checks, publishing nothing
  planned(repo), run(plan, repo, out_dir, out)   what the commit asks for, and the run itself; `run` raises `DeployError` at the first failure

The list is read from the COMMIT, never from the folder. The seen record is `<git folder>/site-studio/checks-seen.json`: it can't be committed,
and every worktree of the clone shares it. It holds the list and the blob of each committed file a command names. LIMITS: a file that a named file
reads is not followed, and a program that leaves its process group on purpose (`setsid`) is not found on macOS and Linux."""

import hashlib
import json
import os
import posixpath
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections import namedtuple

import _windows
from building import declared
from configschema import checkskey, diagnostics, model
from deploying import checkgroup
from deploying.constants import EXIT_OK
from deploying.gitrun import DeployError, _git
from deploying.prepare import prepare, print_warnings
from guarding import permit
from reviews import dryrun

BUILT_ENV = "SITE_STUDIO_BUILT"
MINUTE = 60.0                 # seconds; a test makes a minute short
TOTAL_MINUTES = 5             # all the checks together: `--confirm` also waits for Pages, and Claude Code stops a command at 10 minutes
POLL = 0.05
TAIL_LINES, TAIL_BYTES, LINE_MAX = 20, 65536, 300
SEEN_REL = os.path.join("site-studio", "checks-seen.json")
OWN_STATE = ".site-studio/"   # left out of the recorded tree: the review's own commit comes between a dry run and a publish
_GIT_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_PREFIX")
_BATCH = 50                   # files read from git at once, so a repository of videos is never all in memory

Entry = namedtuple("Entry", "mode kind sha path")
Plan = namedtuple("Plan", "head checks entries tree")


# ---------------------------------------------------------------- what the commit asks for

def _entries(repo, head):
    raw = _git(repo, "ls-tree", "-r", "-z", "--full-tree", head, raw=True)
    out = []
    for rec in raw.split(b"\0"):
        if rec:
            meta, _tab, path = rec.partition(b"\t")
            out.append(Entry(*(meta.decode("ascii").split() + [path.decode("utf-8", "surrogateescape")])))
    return out


def _tree_of(entries):
    """One hash of every committed path, mode and content but site-studio's own state."""
    h = hashlib.sha256()
    for e in entries:
        if not e.path.startswith(OWN_STATE):
            h.update(("%s %s %s\0" % (e.mode, e.sha, e.path)).encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def planned(repo):
    """The `Plan` of the commit at HEAD. Without checks the files are not read."""
    head = _git(repo, "rev-parse", "HEAD").strip()
    try:
        checks = model.parse_text(_git(repo, "show", head + ":site/site.json", raw=True).decode("utf-8")).checks
    except (diagnostics.SiteConfigError, UnicodeDecodeError) as e:
        raise DeployError("the committed site/site.json could not be read: %s. Fix it, commit it and run the dry run again" % e)
    if not checks:
        return Plan(head, [], [], "")
    entries = _entries(repo, head)
    return Plan(head, checks, entries, _tree_of(entries))


def for_record(repo):
    """See the module docstring."""
    plan = planned(repo)
    return {"checks": plan.checks, "tree": plan.tree} if plan.checks else {}


# ---------------------------------------------------------------- the seen record

def _seen_path(repo):
    return os.path.join(os.path.abspath(os.path.join(repo, _git(repo, "rev-parse", "--git-common-dir").strip())), SEEN_REL)


def _key(word):
    """A word of a command as the path it would name from the top of the repository. Letter case is ignored, as macOS and Windows ignore it."""
    return posixpath.normpath(word.replace("\\", "/")).casefold() if word else ""


def _to_see(plan):
    """What a yes to these commands is a yes to: the list, and the content of each committed file a word names (`x`, `./x` or `--opt=x`)."""
    words = {_key(w) for c in plan.checks for word in c["run"] for w in (word, word.partition("=")[2])}
    return {"v": 1, "checks": plan.checks, "files": {e.path: e.sha for e in plan.entries if _key(e.path) in words}}


def is_seen(repo, plan):
    """True when the seen record holds exactly this. A record that cannot be read is a record of nothing."""
    try:
        with open(_seen_path(repo), "r", encoding="utf-8") as fh:
            return json.load(fh) == _to_see(plan)
    except (OSError, ValueError):
        return False


def _write_seen(repo, plan):
    path = _seen_path(repo)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".new", "w", encoding="utf-8", newline="\n") as fh:
            json.dump(_to_see(plan), fh, indent=2, sort_keys=True)
        os.replace(path + ".new", path)
    except OSError as e:
        raise DeployError("could not record that the site's own checks were shown (%s); nothing ran. Make the repository's .git folder writable, then try again" % e)


def _show_words(plan):
    return [shlex.join(c["run"]) for c in plan.checks]


def _alone_line(plan):
    """The command that runs the checks alone. OpenCode's question shows a command line and nothing else, so the commands stand in it."""
    return "deploy.py --checks " + " ".join("--show %s" % shlex.quote(w) for w in _show_words(plan))


def unseen_note(repo):
    """See the module docstring."""
    if not permit.in_opencode():
        return None
    plan = planned(repo)
    if not plan.checks or is_seen(repo, plan):
        return None
    return "before the publish, OpenCode has to show you the site's own checks once: run `%s`" % _alone_line(plan)


# ---------------------------------------------------------------- one command

def _fail(check, why, tail=()):
    lines = ["the check \"%s\" %s. Nothing was published" % (declared.shown(check["name"]), why)]
    if tail:
        lines += ["its last lines:"] + ["  | " + line for line in tail]
    return DeployError("\n".join(lines))


def _find(name):
    """`name` on PATH by `shutil.which`, one folder at a time: asked for a bare name, `which` looks in the current folder first on Windows."""
    windows = _windows.is_windows()
    endings = [e for e in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";") if e] if windows else []
    names = [name] if not windows or os.path.splitext(name)[1].lower() in [e.lower() for e in endings] else [name + e for e in endings]
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        folder = folder.strip('"') if windows else folder
        for one in names if os.path.isabs(folder) else ():
            hit = shutil.which(os.path.join(folder, one))
            if hit:
                return hit
    return None


def program(check):
    """The program a check starts, as a full path, or a refusal that names the check."""
    word = check["run"][0]
    if _windows.is_windows() and word.lower() == "python3":
        found = sys.executable            # Windows often has no `python3`, or one that only opens the Store
    elif os.path.isabs(word):
        found = shutil.which(word)
    elif os.path.dirname(word) or "/" in word or "\\" in word:
        raise _fail(check, "starts %s, a path in the site's folder. Name the program that runs it first, such as [\"bash\", \"%s\"]"
                    % (declared.shown(word), declared.shown(word)))
    else:
        found = _find(word)
    if not found:
        raise _fail(check, "could not run: there is no program %s on this computer. Install it, or change the check in site/site.json" % declared.shown(word))
    if _windows.is_windows() and os.path.splitext(found.rstrip(". "))[1].lower() in (".cmd", ".bat"):
        raise _fail(check, "starts %s, a batch file, which Windows runs through a shell. Name the program it starts, such as node" % declared.shown(found))
    return found


def _plain(path):
    return path.replace("\\", "/").casefold()


def _inside(value, folder):
    value, folder = os.path.normcase(value), os.path.normcase(folder)
    return value == folder or value.startswith(folder + os.sep)


def child_env(repo, site, built):
    """The environment of a check: the person's own, without the marks of an approved publish and without a variable that names the repository."""
    drop = _GIT_ENV + (permit.ENV, permit.OPENCODE_ENV, "PWD", "OLDPWD")
    env = {k: v for k, v in os.environ.items() if k.upper() not in drop and not (os.path.isabs(v) and (_inside(v, repo) or _inside(os.path.realpath(v), repo)))}
    env.setdefault("PYTHONUNBUFFERED", "1")          # so a check that is stopped has still said where it was
    env.update({permit.IN_CHECK_ENV: "1", BUILT_ENV: built, "PWD": site, "GIT_CEILING_DIRECTORIES": os.path.dirname(site)})
    return env


def _write_blobs(repo, entries, dest):
    data, pos = _git(repo, "cat-file", "--batch", input=("\n".join(e.sha for e in entries) + "\n").encode("ascii"), raw=True), 0
    for e in entries:
        end = data.index(b"\n", pos)
        head = data[pos:end].split()
        if len(head) != 3 or head[1] != b"blob":
            raise DeployError("could not read %s from the commit; check the repository with `git fsck`" % declared.shown(e.path))
        size = int(head[2])
        full = os.path.join(dest, *e.path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data[end + 1:end + 1 + size])
        os.chmod(full, 0o755 if e.mode == "100755" else 0o644)
        pos = end + 1 + size + 1


def copy_commit(repo, entries, dest):
    """The commit's files in `dest`, and nothing else. A link is the small file that holds its target, as git writes one where links are off, so
    it can't lead out of the folder. A submodule is an empty folder, as in a fresh clone."""
    os.makedirs(dest)
    for e in entries:
        if any(s in ("", ".", "..") or s.lower() == ".git" or (os.sep == "\\" and ("\\" in s or ":" in s)) for s in e.path.split("/")):
            raise DeployError("the commit holds a path that can't be copied safely: %s. Rename it, then commit" % declared.shown(e.path))
        if e.kind == "commit":
            os.makedirs(os.path.join(dest, *e.path.split("/")), exist_ok=True)
    blobs = [e for e in entries if e.kind == "blob"]
    for i in range(0, len(blobs), _BATCH):
        _write_blobs(repo, blobs[i:i + _BATCH], dest)


def _tail(path):
    """The last lines of what a check printed, each made safe to print on one line."""
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, os.path.getsize(path) - TAIL_BYTES))
            text = fh.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [declared.shown(line, LINE_MAX) for line in text.splitlines()[-TAIL_LINES:]]


class _Interrupt:
    """While checks run, a signal that would end this program is only noted, so the running check is always ended first. Main thread only."""

    NAMES = ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK")

    def __init__(self):
        self.hit, self.old = False, {}

    def _note(self, _signum, _frame):
        self.hit = True

    def __enter__(self):
        if threading.current_thread() is threading.main_thread():
            for sig in [getattr(signal, n) for n in self.NAMES if hasattr(signal, n)]:
                if signal.getsignal(sig) not in (signal.SIG_IGN, None):
                    self.old[sig] = signal.signal(sig, self._note)
        return self

    def __exit__(self, *_exc):
        for sig, was in self.old.items():
            signal.signal(sig, was)


def _run_one(check, argv, cwd, env, output, seconds, interrupt):
    """Starts one check and ends its whole process group, whatever happened. Raises `DeployError` unless it exited 0 and left nothing running."""
    with open(output, "wb") as sink:
        try:
            group = checkgroup.start(argv, cwd, env, sink)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            raise _fail(check, "could not start: %s. Run its command yourself to see why" % declared.shown(str(e)))
        late = False
        try:
            until = time.monotonic() + seconds
            while group.proc.poll() is None and not interrupt.hit and not late:
                time.sleep(POLL)
                late = time.monotonic() >= until and group.proc.poll() is None
            ended = group.proc.poll() is not None
            left = ended and not group.empties(checkgroup.SETTLE)
        finally:
            gone = group.end()
    if not gone:
        raise _fail(check, "left a program running that could not be stopped. Look for it in your list of running programs, then stop it", _tail(output))
    if interrupt.hit:
        raise _fail(check, "was stopped before it finished", _tail(output))
    if late:
        raise _fail(check, "was still running after %s, so it was stopped. Make it quicker, or give it more `minutes` in site/site.json (5 is the most)" % _span(seconds), _tail(output))
    if left:
        raise _fail(check, "ended but left a program running, which was stopped. A check must wait for what it starts", _tail(output))
    if group.proc.returncode != 0:
        raise _fail(check, "failed (exit %d): fix what it names, in the site or in the check" % group.proc.returncode, _tail(output))


def _span(seconds):
    return declared.plural(int(round(seconds / MINUTE)), "minute") if seconds >= MINUTE else declared.plural(int(round(seconds)), "second")


# ---------------------------------------------------------------- all of them

def run(plan, repo, out_dir, out):
    """Each check in order, in its own fresh copy of the commit and of the built site. The first that does not pass raises `DeployError`."""
    programs = []
    for check in plan.checks:             # all of them before any runs: a missing program is said at once
        if any(re.search(re.escape(_plain(repo)) + r"(?![\w.-])", _plain(word)) for word in check["run"]):
            raise _fail(check, "names your own folder %s. A check runs in a copy of the commit: write the path from the top of the repository" % repo)
        programs.append(program(check))
    until = time.monotonic() + TOTAL_MINUTES * MINUTE
    with _Interrupt() as interrupt:
        for check, exe in zip(plan.checks, programs):
            print("running the check \"%s\": %s" % (declared.shown(check["name"]), checkskey.shown(check)), file=out, flush=True)
            work = os.path.realpath(tempfile.mkdtemp(prefix="ss-check-"))
            try:
                site, built = os.path.join(work, "site"), os.path.join(work, "built")
                copy_commit(repo, plan.entries, site)
                shutil.copytree(out_dir, built)
                left = until - time.monotonic()
                if left <= 0:
                    raise _fail(check, "did not start: the checks together may take %d minutes. Make them quicker, or remove one" % TOTAL_MINUTES)
                _run_one(check, [exe] + check["run"][1:], site, child_env(repo, site, built), os.path.join(work, "output.txt"),
                         min(left, checkskey.minutes(check) * MINUTE), interrupt)
            except OSError as e:
                raise _fail(check, "could not be prepared: %s. Make room on the disk, then try again" % declared.shown(str(e)))
            finally:
                shutil.rmtree(work, ignore_errors=True)
            print("passed: %s" % declared.shown(check["name"]), file=out, flush=True)
        if interrupt.hit:
            raise DeployError("stopped after the site's own checks. Nothing was published; run it again to publish")


def before_publish(repo, digest, out_dir, out):
    """See the module docstring."""
    plan = planned(repo)
    refusal = dryrun.checks_refusal(repo, digest, plan.checks, plan.tree)
    if refusal:
        raise DeployError(refusal)
    if not plan.checks:
        return
    if permit.in_opencode():
        if not is_seen(repo, plan):
            raise DeployError("OpenCode has not shown you the site's own checks as they are now, so nothing ran and nothing was published. Run `%s`, "
                              "then publish again" % _alone_line(plan))
    elif os.environ.get("CLAUDECODE"):     # Claude Code's publish question showed the commands, and this runs only after the yes
        _write_seen(repo, plan)
    run(plan, repo, out_dir, out)


def run_alone(repo, show=None, hooks=None, build_fn=None, out=None):
    """See the module docstring. Our own gates run first (`prepare`), and the commands must be the ones the last dry run recorded."""
    out = out or sys.stdout
    repo, _cfg, work, out_dir, result, _note = prepare(repo, hooks, build_fn)
    try:
        print_warnings(result, out)
        declared.show(result, out)
        plan = planned(repo)
        if not plan.checks:
            raise DeployError("site.json names no checks, so there is nothing to run. Add `checks` to site/site.json first")
        refusal = dryrun.checks_refusal(repo, result.digest, plan.checks, plan.tree)
        if refusal:
            raise DeployError(refusal)
        if show is None and permit.in_opencode():
            raise DeployError("OpenCode's question shows only the command line, so the checks must stand in it. Nothing ran. Run `%s`" % _alone_line(plan))
        if show is not None and list(show) != _show_words(plan):
            raise DeployError("the commands after --show are not the site's checks. Nothing ran. Run `%s`" % _alone_line(plan))
        if permit.in_opencode() or os.environ.get("CLAUDECODE"):
            _write_seen(repo, plan)
        run(plan, repo, out_dir, out)
        print("%s passed. Nothing was published" % declared.plural(len(plan.checks), "check"), file=out)
        return EXIT_OK
    finally:
        shutil.rmtree(work, ignore_errors=True)
