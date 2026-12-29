"""The message cadence's cron read from a profile's `config.json`, for the panel's "next run" (jobsearch 0.97.0; moved out of `panel.py` by B4s, dev 1143).

`message_cron(root)` is the cron `drift.message_cron` builds from `cadence.messages`, or None when `config.json` cannot be read or holds no valid
message cadence: an unreadable cadence reads as no next run, never a guess. It only reads.

`mode(root)` is `run_mode.here` for the same file (0.105.0): on demand there is no next run to show. A `config.json` that cannot be read is a schedule with
no known next run, as before; a `cadence.runs` value that cannot be read is a `ValueError` the panel prints as NOT CHECKED.

Capability module of `panel.py`. Python 3.9+, standard library only."""

import json
import os

from scheduling import _cadence_cfg as _cc, drift as _drift, run_mode as _run_mode


def message_cron(root):
    """The message cadence's cron for the profile at `root` (`0 8,15 * * 1-5`), or None when it cannot be read."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            return _drift.message_cron(_cc.messages(json.load(fh)))
    except (OSError, ValueError):
        return None


def mode(root):
    """`scheduled` or `on-demand` for the profile at `root`, as this install runs it."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError):
        cfg = {}
    return _run_mode.here(cfg)
