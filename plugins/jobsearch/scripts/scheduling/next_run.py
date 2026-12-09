"""The message cadence's cron read from a profile's `config.json`, for the panel's "next run" (jobsearch 0.97.0; moved out of `panel.py` by B4s, dev 1143).

`message_cron(root)` is the cron `drift.message_cron` builds from `cadence.messages`, or None when `config.json` cannot be read or holds no valid
message cadence: an unreadable cadence reads as no next run, never a guess. It only reads.

Capability module of `panel.py`. Python 3.9+, standard library only."""

import json
import os

from scheduling import _cadence_cfg as _cc, drift as _drift


def message_cron(root):
    """The message cadence's cron for the profile at `root` (`0 8,15 * * 1-5`), or None when it cannot be read."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            return _drift.message_cron(_cc.messages(json.load(fh)))
    except (OSError, ValueError):
        return None
