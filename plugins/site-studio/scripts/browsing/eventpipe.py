"""browsing.eventpipe: Chrome's event pipe, read by one thread into a queue on every OS (SS1, 2026-12-20; docs/design-jobsearch-harness-neutral.md
W.7 and W.9). There is no `select` here: Windows cannot `select` a pipe handle.

The thread owns the blocking read and nothing else: it never closes the fd (`Browser._teardown` does, after `join`) and never takes a lock.
It is a daemon, so a Chrome that will not let go of its end cannot hold the interpreter open."""

import os
import queue
import threading

from browsing.errors import BrowserError

CHUNK = 262144


class EventPipe(object):
    """`EventPipe(fd)` starts reading at once. `read(timeout)` answers the next bytes, or b"" when none came in time; once the connection
    has ended and every byte read before the end was handed over, each `read` raises the same `BrowserError`."""

    def __init__(self, fd):
        self._fd = fd
        self._q = queue.Queue()
        self._lost = None
        self.thread = threading.Thread(target=self._pump, name="chrome-event-pipe", daemon=True)
        self.thread.start()

    def _pump(self):
        while True:
            try:
                chunk = os.read(self._fd, CHUNK)
            except OSError as e:
                self._q.put(("lost", "lost the connection to Chrome: %s" % e))
                return
            if not chunk:
                self._q.put(("lost", "Chrome closed the connection"))
                return
            self._q.put(("data", chunk))

    def read(self, timeout):
        if self._lost is None:
            try:
                kind, value = self._q.get(timeout=timeout)
            except queue.Empty:
                return b""
            if kind == "data":
                return value
            self._lost = value
        raise BrowserError(self._lost)

    def join(self, seconds):
        """Wait for the thread to end; False when something still holds Chrome's end of the pipe."""
        self.thread.join(timeout=seconds)
        return not self.thread.is_alive()
