#!/usr/bin/env python3
"""platform_check.py -- the one Windows hook every site-studio entry point shares (dev #835; reshaped at 0.12.0, dev #843,
design-site-studio-details-import-windows 8.2). Python 3.9, standard library only.

Each entry point's `main` begins:

    rc = platform_check.windows_refusal_rc("build.py")
    if rc is not None:
        return rc

Dated note, 2026-12-02 (0.12.0, dev #843, coordinator ruling W2 a): this function NO LONGER REFUSES. Windows builds, previews and
checks now, so the entry point goes on; what it does on `nt` is register `_windows.flush_note` with `atexit` (once per process), so
a verb that RUNS prints the one-paragraph note (new in 0.12.0, UNVERIFIED; publishing and browser steps are refused) once, to
stderr, after its own output. A verb that is refused marks itself (`_windows.mark_refused`) and its stderr holds exactly its one
refusal line. The name is kept so that no entry file is edited for the change, and the return is always None, so the unchanged
`if rc is not None: return rc` lines never fire. It reads `os.name` at CALL time (a test patches it to "nt"); on any other
platform it does nothing.
"""
import atexit
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _windows  # noqa: E402

_REGISTERED = {"done": False}


def is_windows():
    return os.name == "nt"


def windows_refusal_rc(prog=None):
    """Always None. On Windows: arrange for the note to print once at exit (after a refusal it prints nothing)."""
    if is_windows() and not _REGISTERED["done"]:
        _REGISTERED["done"] = True
        atexit.register(_windows.flush_note)
    return None
