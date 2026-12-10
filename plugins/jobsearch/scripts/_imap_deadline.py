"""_imap_deadline: one deadline for every IMAP step a process takes (jobsearch 0.99.0, dev 1157 / public 344; a regression of public 280 and public 146).

Why the earlier fixes did not hold: public 280 (dev 1017) capped each CREDENTIAL lookup by the caller's `--deadline-s`, and public 146 (dev 712) gave each IMAP SOCKET a 30 s
timeout. A socket timeout bounds one blocking call, not a sequence of them (Python's `socket.settimeout`), and one mailbox probe is a sequence: connect and log in, list the
folders, select All Mail, one search per address and per name term, a header fetch per hit, for every account. On a scheduled surface where the mailbox host accepts and then
stops answering, each of those waited its own 30 s, so `brief.py --for contact:<id> --deadline-s N` ran for minutes and was killed from outside.

Now a caller sets the process's deadline once (`set_deadline`, from `brief.py --deadline-s`), and every IMAP step runs inside `bounded()`: its socket timeout is the time LEFT, at
most the per-socket bound, and a step that cannot start because the deadline has passed is refused at once. Either way the error (`StepTimeout`, a `TimeoutError`) names the
mailbox, the step and the bound, and its text says "timed out", so `mail_client._classify_failure` files it as `timeout`. With no deadline set nothing changes.

Core: standard library only. Python 3.9+."""

import contextlib
import socket
import time

_STATE = {"at": None, "seconds": None}


class StepTimeout(TimeoutError):
    """One IMAP step did not answer, or could not start, within its bound."""


def set_deadline(seconds):
    """Every later IMAP step in this process must end within `seconds` from now (None clears it)."""
    _STATE["at"] = None if seconds is None else time.monotonic() + float(seconds)
    _STATE["seconds"] = None if seconds is None else float(seconds)


def step_timeout(account, step, per_socket):
    """`(seconds, said)`: the socket timeout for `step` (the time left before the deadline, at most `per_socket`) and how to say that bound. Raises `StepTimeout` when the
    deadline has already passed, naming `account` and `step`."""
    if _STATE["at"] is None:
        return per_socket, "%gs" % per_socket
    left = _STATE["at"] - time.monotonic()
    if left <= 0:
        raise StepTimeout("IMAP %s for %s timed out: the %gs deadline (--deadline-s) passed before it could start" % (step, account, _STATE["seconds"]))
    if left < per_socket:
        return left, "%.1fs left of the %gs deadline (--deadline-s)" % (left, _STATE["seconds"])
    return per_socket, "%gs" % per_socket


@contextlib.contextmanager
def bounded(conn, account, step, per_socket, host="the mail server"):
    """Run one IMAP step on `conn` with its socket timeout set by `step_timeout`; a socket timeout inside becomes a `StepTimeout` naming `account`, `step`, `host` and the
    bound. A `conn` with no socket (a test stub) is run unbounded. A `StepTimeout` from a nested step passes through unchanged."""
    seconds, said = step_timeout(account, step, per_socket)
    sock = getattr(conn, "sock", None)
    if sock is not None:
        sock.settimeout(seconds)
    try:
        yield
    except StepTimeout:
        raise
    except (socket.timeout, TimeoutError) as exc:
        raise StepTimeout("IMAP %s for %s timed out: %s did not answer within %s (%s)" % (step, account, host, said, exc or type(exc).__name__))
