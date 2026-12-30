"""What the helper does before it reads a byte of input: keep a few variables, empty the rest, bar network and programs.

An audit hook raises on every event of a network connection, of starting a program and of `ctypes`. It cannot be removed
once added, so a test that wants the real one runs it in a process of its own.
"""

import sys

from reach.refusal import Refusal

KEPT = ("CLAUDE_PROJECT_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_CHILD_SESSION", "HOME")
EVENTS = frozenset((
    "subprocess.Popen", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn", "os.spawn", "os.system", "os.startfile",
    "pty.spawn", "_winapi.CreateProcess", "_winapi.OpenProcess", "_winapi.CreateNamedPipe",
))
PREFIXES = ("socket.", "ctypes.")


def take_environment(environ):
    """The few variables the helper needs, read out; the environment is empty after, so no token stays in it."""
    kept = {name: environ[name] for name in KEPT if name in environ}
    environ.clear()
    return kept


def forbidden(event):
    """Whether an audit event is one the helper may never raise."""
    return event in EVENTS or event.startswith(PREFIXES)


def hook(event, _arguments):
    """The audit hook: it refuses a forbidden event and returns for every other."""
    if forbidden(event):
        raise Refusal("forbidden_event")


def begin(environ, add_hook=sys.addaudithook):
    """The environment taken, then the hook added. Returns what the environment held."""
    kept = take_environment(environ)
    add_hook(hook)
    return kept
