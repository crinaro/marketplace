#!/usr/bin/env python3
"""The atomic rename every gmail-multi writer of a shared file goes through (design-jobsearch-harness-neutral.md
section W.5, W2, dev 1237).

WHY. The registry (`accounts.json`) is read by the MCP server and written by `accounts.py` and `migrate.py`: two
processes touch it. A writer makes a temp file beside it and `os.replace`s it over the target, so a reader sees the
old file or the new one, never half. On Windows that rename can fail with `PermissionError` (winerror 5) when another
process holds the target open (measured by probe PW4, run 50671344895, `windows-latest`). `replace()` retries it every
50 ms for up to 2 s, then refuses loudly, naming the file (`ReplaceRefused`, a `PermissionError`, so a caller that
already catches `OSError` still does). The temp file is removed on every way out but success.

This plugin keeps its OWN copy (never shared across plugins; jobsearch's `_atomic.py` is the same rule for its own
writers). `plugins/jobsearch/scripts/check_text_io.py` pins the direct `os.replace` calls that remain, per file.

Core module: standard library only. Python 3.9+.
"""

import os
import time

REPLACE_STEP = 0.05         # seconds between tries
REPLACE_DEADLINE = 2.0      # seconds in all before it refuses


class ReplaceRefused(PermissionError):
    """The rename kept being refused until the deadline. The message names the file and why it may be held."""


def replace(tmp, path, step=None, deadline=None):
    """`os.replace(tmp, path)`, retried while it raises `PermissionError`, then refused loudly naming `path`.

    Only `PermissionError` is retried: any other error is not a held file and is raised at once. On every way out
    but success the temp file `tmp` is removed. `step` and `deadline` default to `REPLACE_STEP` and
    `REPLACE_DEADLINE`, read at call time."""
    step = REPLACE_STEP if step is None else step
    deadline = REPLACE_DEADLINE if deadline is None else deadline
    waited = 0.0
    try:
        while True:
            try:
                os.replace(tmp, path)
                return
            except PermissionError as exc:
                if waited >= deadline:
                    raise ReplaceRefused(
                        "could not replace %s: it was still refused after %.1f s (%s). Another process may "
                        "hold it open; close it and run this again." % (path, waited, exc)) from exc
                time.sleep(step)
                waited += step
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
