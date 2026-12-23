"""Start a lane's child in its own process group, read its pipes on threads, and stop its whole tree
(design-jobsearch-harness-neutral.md section W.7, section 4.4; criterion B5a of group jobsearch-0.103.0).

THE PLATFORM BRANCH LIVES HERE AND NOWHERE ELSE. `start` and `stop` are the only functions that know a platform; every
other module of the server asks them.

  start(argv)        POSIX: `start_new_session=True`, so the child leads a group of its own.
                     Windows: `CREATE_NEW_PROCESS_GROUP`. Pipes for stdin, stdout and stderr, in bytes.
  start_readers(...) one daemon thread per pipe, never `select`: `select` on a pipe raises on Windows (site-studio's
                     `w-1`, measured on the runner), and a pipe nobody reads fills and stalls the child.
  stop(proc)         1. close the child's stdin and wait up to 3 s (Playwright MCP exits on its own then);
                     2. stop the tree. POSIX: `os.killpg` SIGTERM, then SIGKILL after 2 s, and the group is swept even
                        when the leader exited alone, because its children outlive it. A descendant in a session of its own
                        (Playwright starts Chrome detached on POSIX) is outside that group: `descendants` lists the tree
                        before the stop, by parent id, and `_stop_strays` ends what is left of it. Windows: the leader, if it is
                        still alive, is stopped with `%SystemRoot%\\System32\\taskkill.exe /PID <pid> /T /F`, by full
                        path (Git Bash's `PATH` can hold another `taskkill`, design section W.2). `terminate()` alone
                        ends one process (DOCUMENTED) and is what the W-proc plant restores.

UNDETERMINED (read 2026-12-20, the Microsoft page for `taskkill`): it says `/t` "ends the specified process and any
child processes started by it" and says nothing about a child started detached, nor about a child whose parent has
already exited. So whether `/T` reaches a DETACHED grandchild while its parent lives is not settled by the page (it is
INFERRED yes: a detached process keeps its parent id), and a grandchild whose parent is already gone is out of its
reach by that same parent-id walk. The LW cell W-proc measures the first case with a detached grandchild (finding 2604);
the second is why `stop` closes stdin first and gives the child 3 s to close its own browser.

Python 3.9+, standard library only. `os.killpg` and `signal.SIGKILL` exist on POSIX only: they are looked up at the
call, never at import.
"""

import os
import signal
import subprocess
import threading
import time

GRACE_S = 3.0           # after stdin closes, before the tree is stopped
KILL_AFTER_S = 2.0      # after SIGTERM, before SIGKILL
CREATE_NEW_PROCESS_GROUP = 0x00000200   # subprocess.CREATE_NEW_PROCESS_GROUP, named here because it exists on Windows only


def run_text(argv, timeout=20, env=None):
    """(exit code, output text) of a system tool, stderr merged. The text is decoded as ASCII with `errors="replace"`
    so a console code page cannot change which ASCII tokens are read (design section W.2); the code is None when the
    program could not start and "timeout" after the limit."""
    try:
        done = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout)
        return done.returncode, done.stdout.decode("ascii", "replace")
    except subprocess.TimeoutExpired as exc:
        return "timeout", (exc.stdout or b"").decode("ascii", "replace")
    except OSError as exc:
        return None, "could not start %s: %s" % (argv[0] if argv else "?", type(exc).__name__)


def system32(name, environ=None):
    """`%SystemRoot%\\System32\\<name>.exe`: a system tool is always run by full path on Windows."""
    env = os.environ if environ is None else environ
    root = env.get("SystemRoot") or env.get("SYSTEMROOT") or "C:\\Windows"
    return "%s\\System32\\%s.exe" % (root.rstrip("\\"), name)


def start(argv, env=None, cwd=None, os_name=None, popen=subprocess.Popen):
    """The child, leading a process group of its own, with buffered bytes pipes on stdin, stdout and stderr (a writer to
    `stdin` flushes after each message)."""
    kw = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "env": env, "cwd": cwd}
    if (os_name or os.name) == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", CREATE_NEW_PROCESS_GROUP)
    else:
        kw["start_new_session"] = True
    return popen(argv, **kw)


def start_reader(pipe, on_line):
    """A daemon thread that calls `on_line(text)` for each line of `pipe` (decoded as UTF-8, `errors="replace"`) until
    it closes. `pipe` needs only `readline`: no file descriptor, no `select`."""
    def pump():
        try:
            for raw in iter(pipe.readline, b""):
                on_line(raw.decode("utf-8", "replace"))
        except (OSError, ValueError):
            pass   # the pipe closed under the reader: the child is gone

    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    return thread


def start_readers(child, on_stdout, on_stderr):
    """One reader thread for the child's stdout and one for its stderr: [stdout thread, stderr thread]."""
    return [start_reader(child.stdout, on_stdout), start_reader(child.stderr, on_stderr)]


def _wait(child, seconds):
    try:
        child.wait(seconds)
    except subprocess.TimeoutExpired:
        pass
    return child.poll() is not None


def _group_alive(killpg, pgid):
    try:
        killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def process_table(run=run_text):
    """{pid: (parent pid, group, start time)} from `ps`, POSIX only; empty when it cannot be read. The start time is the identity
    check: a pid that was reused since the tree was listed has another one, and is not ours to signal."""
    code, text = run(["/bin/ps" if os.path.exists("/bin/ps") else "ps", "-axo", "pid=,ppid=,pgid=,lstart="], 5)
    table = {}
    for line in text.splitlines() if code == 0 else ():
        parts = line.split(None, 3)
        if len(parts) == 4 and all(p.isdigit() for p in parts[:3]):
            table[int(parts[0])] = (int(parts[1]), int(parts[2]), parts[3].strip())
    return table


def descendants(pid, table):
    """{pid: start time} of every process below `pid`, found by parent id, so a detached one is included while its parents live."""
    found, frontier = {}, [pid]
    while frontier:
        parent = frontier.pop()
        for child, (ppid, _group, started) in table.items():
            if ppid == parent and child not in found and child != pid:
                found[child] = started
                frontier.append(child)
    return found


def _stop_strays(tree, kill_after, table_of, kill, sleep, clock):
    """SIGTERM, then SIGKILL, what is still running of `tree` (`descendants`' answer) after the group is gone. True when any was."""
    def left():
        now = table_of()
        return [p for p, started in tree.items() if p in now and now[p][2] == started]

    def signal_all(pids, sig):
        for p in pids:
            try:
                kill(p, sig)
            except (ProcessLookupError, PermissionError):
                pass

    pids = left() if tree else []
    if not pids:
        return False
    signal_all(pids, getattr(signal, "SIGTERM"))
    deadline = clock() + kill_after
    while clock() < deadline:
        sleep(0.1)
        if not left():
            return True
    signal_all(left(), getattr(signal, "SIGKILL"))
    return True


def _stop_group(child, kill_after, killpg, sleep, clock):
    """POSIX: SIGTERM the leader's group, wait, SIGKILL what is left. Returns the word for what was needed."""
    pgid = child.pid
    if not _group_alive(killpg, pgid):
        return "closed"
    term = getattr(signal, "SIGTERM")
    try:
        killpg(pgid, term)
    except ProcessLookupError:
        return "closed"
    deadline = clock() + kill_after
    while clock() < deadline:
        child.poll()   # reap the leader, so it is not a zombie member of its own group
        if not _group_alive(killpg, pgid):
            return "terminated"
        sleep(0.05)
    try:
        killpg(pgid, getattr(signal, "SIGKILL"))
    except ProcessLookupError:
        return "terminated"
    _wait(child, 2.0)
    return "killed"


def stop(child, grace=GRACE_S, kill_after=KILL_AFTER_S, os_name=None, environ=None, run=None, killpg=None,
         sleep=time.sleep, clock=time.monotonic, table_of=process_table, kill=os.kill):
    """Stop the child and everything it started. Returns "closed" (it and its group were gone after the stdin close),
    "terminated" (SIGTERM was enough), "killed" (SIGKILL was needed) or "taskkill" (Windows). The caller has already
    written back and sent `browser_close`; nothing here touches a page."""
    windows = (os_name or os.name) == "nt"
    tree = {} if windows else descendants(child.pid, table_of())   # listed while the parents live: a detached child has no other tie
    try:
        child.stdin.close()
    except (OSError, ValueError, AttributeError):
        pass
    leader_gone = _wait(child, grace)
    if windows:
        if leader_gone:
            return "closed"
        (run or run_text)([system32("taskkill", environ), "/PID", str(child.pid), "/T", "/F"], 20)
        _wait(child, 5.0)
        return "taskkill"
    how = _stop_group(child, kill_after, killpg or os.killpg, sleep, clock)
    strays = _stop_strays(tree, kill_after, table_of, kill, sleep, clock)
    return "terminated" if strays and how == "closed" else how
