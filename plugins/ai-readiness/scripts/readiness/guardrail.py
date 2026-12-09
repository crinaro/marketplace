"""What the helper does before it reads a byte of input: empty its environment, then bar network and process events (design 3.5).

`take_environment` reads the few variables the helper needs and empties the environment, so a token the host passes in is
not there for anything that runs later. `install` adds an audit hook that raises on every event of a network connection or of
starting, replacing or forking a process, and on every `ctypes` event. It does not raise on the builtin `exec` event, which
every import fires. An audit hook cannot be removed once added: nothing here removes one, and a test that wants the real thing
runs it in a process of its own. The hook does not see a direct `_posixsubprocess` call; the import allow-list does (that test
reads the shape of the code and nothing more). The recorder and the function that adds the hook are arguments, so the rest is
tested in process with no hook added.
"""

import sys

from readiness import folders, portable
from readiness.refusal import Refusal

SYSTEM_VARIABLES = ("SYSTEMROOT",)
EVENTS = frozenset((
    "subprocess.Popen", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn", "os.spawn", "os.system", "os.startfile",
    "pty.spawn", "_winapi.CreateProcess", "_winapi.OpenProcess", "_winapi.CreateNamedPipe",
))
PREFIXES = ("socket.", "ctypes.")
EVENT_CHARACTERS = 200


def take_environment(environ, system=None, extra=()):
    """What the program may know of its environment, read out of it; the environment is empty after.

    The project folder, the home folder's variable and the system's own folder where a system has one come first; `extra`
    names more, such as the plugin's own folder. Everything else the host passes goes with the rest.
    """
    system = system or portable.here()
    home = folders.HOME_VARIABLES.get(system.name, folders.OTHER_HOME_VARIABLES)
    wanted = (folders.PROJECT_VARIABLE,) + home + SYSTEM_VARIABLES + tuple(extra)
    kept = {name: environ[name] for name in wanted if name in environ}
    environ.clear()
    return kept


def forbidden(event):
    """Whether an audit event is one the helper may never raise."""
    return event in EVENTS or event.startswith(PREFIXES)


def make_hook(record=None):
    """The audit hook: it raises `forbidden_event` for a forbidden event and returns for every other.

    `record(event)` is told first. A recorder that fails changes nothing: the event is refused all the same.
    """

    def hook(event, args):
        if not forbidden(event):
            return
        if record is not None:
            try:
                record(event)
            except Exception:
                pass
        raise Refusal("forbidden_event", event=event[:EVENT_CHARACTERS])

    return hook


def install(record=None, add_hook=sys.addaudithook):
    """Add the hook, once the caller has finished its own start-up; returns it. `add_hook` is `sys.addaudithook`."""
    hook = make_hook(record)
    add_hook(hook)
    return hook


def begin(environ, record=None, add_hook=sys.addaudithook, system=None, extra=()):
    """The helper's first step: the environment taken, then the hook added. Returns what the environment held."""
    kept = take_environment(environ, system, extra)
    install(record, add_hook)
    return kept
