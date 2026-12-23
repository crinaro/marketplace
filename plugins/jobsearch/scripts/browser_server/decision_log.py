"""The decision log of jobsearch-browser: `<profile>/.jobsearch/browser_decisions.jsonl` (design-jobsearch-harness-neutral.md
section 4.5; criterion B5b of group jobsearch-0.103.0).

Every refusal, and every call allowed through, is one JSON line. IT HOLDS NO PAGE TEXT, and that is enforced by construction, not by
care: a row keeps only the keys of `ALLOWED_KEYS`, whatever the caller passes. The keys are the lane, the tool, the verdict, the
refusal's CODE (`refusals.CODES`), a snapshot ref and its role (a fixed vocabulary), a bare host, a site name, the NAME of a page script (one of `page_scripts.NAMES`, logged only for an allowed call), and the snapshot counts
(`markers` against `refs`). An element's NAME, a page's URL beyond its host, a reason sentence and a cookie are not among them.

The directory is the one the engine's diagnostic log already lives in (`_diag.LOG`), so the profile, the unbound-session fallback and
the checkout-scratch rule (dev 394) are not decided twice. A log that cannot be written never stops a call (a refusal does not wait on
its record); `failures` counts the rows lost.

Python 3.9+, standard library only. Thread-safe.
"""

import json
import os
import threading
import time

import _diag

NAME = "browser_decisions.jsonl"
ALLOWED_KEYS = ("at", "kind", "lane", "tool", "verdict", "code", "ref", "role", "host", "site", "script", "markers", "refs", "missed")


def default_path():
    return os.path.join(os.path.dirname(_diag.LOG), NAME)


class DecisionLog:
    def __init__(self, path=None, clock=time.time):
        self.path, self.clock, self.failures, self.lock = path or default_path(), clock, 0, threading.Lock()

    def record(self, **row):
        """Append one row, keeping only `ALLOWED_KEYS`. Returns the row written (None if it could not be)."""
        kept = {k: v for k, v in row.items() if k in ALLOWED_KEYS and v not in (None, "")}
        kept.setdefault("kind", "decision")
        kept["at"] = round(self.clock(), 3)
        line = json.dumps(kept, sort_keys=True) + "\n"
        with self.lock:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
                    fh.write(line)
            except OSError:
                self.failures += 1
                return None
        return kept
