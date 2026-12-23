"""One lane's Playwright MCP child as a JSON-RPC client (design-jobsearch-harness-neutral.md section 4.1 and W.7; criterion B5b of group
jobsearch-0.103.0).

`RpcChild` wraps the `Popen` that `proc.start` returned. The child's stdout is read on its own thread (`proc.start_readers`; never
`select`, which raises on a pipe on Windows), each line a JSON-RPC message; a response is matched to its request by id and wakes the
thread that asked, so several calls to one child (a lane's call and the proxy's own write-back) never read each other's answers. Its
stderr is read on a thread too, because a pipe nobody reads fills and stalls the child; only the last few lines are kept, in memory,
for an error message.

Any attribute the wrapper does not define (`poll`, `wait`, `pid`, `stdin`) is the process's own, so `proc.stop` and `LaneSet` take an
`RpcChild` as they would a `Popen`.

What it raises, all `NotReady` (the message IS the person-facing line):
  ChildGone      the process exited, or its stdin closed, before it answered (the lane starts again on its next call);
  ChildTimeout   it did not answer in time (a hung page).
  ChildError     it answered with a JSON-RPC error.
The `isError` of a tool RESULT is not an exception: the proxy passes it on.

Python 3.9+, standard library only.
"""

import itertools
import json
import threading
import time
from collections import deque

from browser_server import proc
from browser_server.notready import NotReady

PROTOCOL = "2025-06-18"
CALL_TIMEOUT_S = 120.0


class ChildGone(NotReady):
    pass


class ChildTimeout(NotReady):
    pass


class ChildError(NotReady):
    pass


class _Slot:
    def __init__(self):
        self.event, self.msg = threading.Event(), None


class RpcChild:
    def __init__(self, popen_child, start_readers=proc.start_readers, clock=time.monotonic):
        self.proc, self.clock = popen_child, clock
        self.pending, self.ids = {}, itertools.count(1)
        self.lock, self.write_lock = threading.Lock(), threading.Lock()
        self.stderr_tail = deque(maxlen=6)
        self.readers = start_readers(popen_child, self._on_line, self._on_error_line)

    def __getattr__(self, name):
        if name == "proc":
            raise AttributeError(name)
        return getattr(self.proc, name)

    def _on_line(self, line):
        try:
            msg = json.loads(line)
        except ValueError:
            return
        if not isinstance(msg, dict) or ("result" not in msg and "error" not in msg):
            return   # a notification, or a request of the child's own: nothing here answers it
        with self.lock:
            slot = self.pending.pop(msg.get("id"), None)
        if slot is not None:
            slot.msg = msg
            slot.event.set()

    def _on_error_line(self, line):
        if line.strip():
            self.stderr_tail.append(line.strip()[:200])

    def last_words(self):
        """What a child that has ended said on stderr. Its reader thread may still be behind, so it is given a second to finish."""
        if self.readers:
            self.readers[-1].join(1.0)
        return self.tail() or "no message"

    def tail(self):
        return " | ".join(self.stderr_tail)

    def release(self):
        """Close the child's output pipes once it has been stopped (the reader threads end with them)."""
        for pipe in (self.proc.stdout, self.proc.stderr):
            try:
                pipe.close()
            except (OSError, ValueError, AttributeError):
                pass

    def _send(self, msg):
        data = (json.dumps(msg) + "\n").encode("utf-8")
        with self.write_lock:
            try:
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
            except (OSError, ValueError):
                raise ChildGone("NOT READY: jobsearch-browser's browser has stopped (%s)" % self.last_words())

    def notify(self, method, params=None):
        self._send({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def request(self, method, params=None, timeout=CALL_TIMEOUT_S):
        """The `result` of one request. Raises `ChildGone`, `ChildTimeout` or `ChildError`."""
        rid = next(self.ids)
        slot = _Slot()
        with self.lock:
            self.pending[rid] = slot
        try:
            self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
            deadline = self.clock() + timeout
            while not slot.event.wait(0.1):
                if self.proc.poll() is not None and not slot.event.wait(0.3):
                    raise ChildGone("NOT READY: jobsearch-browser's browser stopped before it answered (%s)" % self.last_words())
                if self.clock() > deadline:
                    raise ChildTimeout("NOT READY: jobsearch-browser's browser did not answer %s in %d s" % (method, timeout))
        finally:
            with self.lock:
                self.pending.pop(rid, None)
        if "error" in slot.msg:
            raise ChildError("NOT READY: jobsearch-browser's browser refused %s: %s" % (method, (slot.msg["error"] or {}).get("message", "")[:160]))
        return slot.msg.get("result") or {}

    def initialize(self, timeout=60.0):
        """The MCP handshake: `initialize`, then the `initialized` notification."""
        result = self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                             "clientInfo": {"name": "jobsearch-browser", "version": "0.1.0"}}, timeout)
        self.notify("notifications/initialized")
        return result

    def call_tool(self, name, arguments=None, timeout=CALL_TIMEOUT_S):
        """The result of `tools/call` (a dict with `content`, maybe `isError`)."""
        return self.request("tools/call", {"name": name, "arguments": arguments or {}}, timeout)


def start(argv, env=None, cwd=None, popen_start=proc.start, handshake_timeout=60.0):
    """Start a lane's child and complete the handshake. A child that dies or does not answer is stopped and refused with its last
    stderr line, never left running. The shape `LaneSet(start=...)` wants."""
    child = RpcChild(popen_start(argv, env=env, cwd=cwd))
    try:
        child.initialize(handshake_timeout)
    except NotReady as exc:
        tail = child.tail()
        proc.stop(child, grace=0.5)
        child.release()
        raise NotReady("NOT READY: jobsearch-browser's browser did not start (%s)" % (tail or str(exc).replace("NOT READY: ", "")))
    return child
