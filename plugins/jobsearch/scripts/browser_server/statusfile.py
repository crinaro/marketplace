"""`~/.config/jobsearch/browser/status.json`: what jobsearch-browser tells `jobsearch-core`'s `status` and the setup skill (design-
jobsearch-harness-neutral.md section 4.3, "status lists every signed-in site with its last good use"; criterion B5b).

THE SCHEMA IS BINDING, one reader depends on it:

    {"schema": 1, "at": "<UTC ISO, to the second>", "not_ready": ["NOT READY: ..." , ...],
     "sites": {"<domain>": {"signed_in": true|false, "last_good_use": "<UTC ISO>"|null}, ...}}

`not_ready` is the lines the server would answer a call with right now (Node, the pinned runtime, the saved sign-in), empty when it is
ready. A site is `signed_in` when the saved state holds an unexpired cookie for it and no result has shown the site's sign-in page
since the sign-in was saved. `last_good_use` is the last time a call on that site passed without a sign-out, kept across runs.

Nothing secret is in it: no cookie, no page text. It is written through `_atomic` (a reader never sees half a file) and only when
something other than `at` changed, with a last-good-use that moves at most once a minute, so a busy lane is not a busy disk.

Python 3.9+, standard library only. Thread-safe.
"""

import calendar
import json
import os
import threading
import time

import _atomic
import _textio

NAME = "status.json"
SCHEMA = 1
MIN_GOOD_USE_STEP_S = 60.0


def iso(moment):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))


def epoch(text):
    """Seconds since the epoch for a moment `iso` wrote, or None."""
    try:
        return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None


def path_in(browser_dir):
    return os.path.join(browser_dir, NAME)


def load(browser_dir):
    """The last written document, or None when there is none or it is not ours (never raises)."""
    try:
        doc = json.loads(_textio.read_text(path_in(browser_dir)))
    except (OSError, ValueError, _textio.NotUtf8Text):
        return None
    return doc if isinstance(doc, dict) and doc.get("schema") == SCHEMA and isinstance(doc.get("sites"), dict) else None


class StatusFile:
    def __init__(self, browser_dir, sites, clock=time.time):
        """`sites` is the domains the file reports on, in order."""
        self.dir, self.sites, self.clock = browser_dir, tuple(sites), clock
        self.lock = threading.Lock()
        prior = load(browser_dir) or {"sites": {}}
        self.last_good = {s: (prior["sites"].get(s) or {}).get("last_good_use") for s in self.sites}
        self.prior_at = prior.get("at")
        self.prior_out = {s: (prior["sites"].get(s) or {}).get("signed_in") is False for s in self.sites}
        self.written = None
        self.good_at = {}

    def was_signed_out(self, site):
        """True when the last run saw `site` sign the person out (the caller compares the saved state's date with `prior_at`)."""
        return self.prior_out.get(site, False)

    def good_use(self, site):
        """Note a call on `site` that passed. Returns True when the stored moment moved (the caller then rewrites the file)."""
        now = self.clock()
        if now - self.good_at.get(site, 0.0) < MIN_GOOD_USE_STEP_S:
            return False
        self.good_at[site] = now
        self.last_good[site] = iso(now)
        return True

    def write(self, not_ready, signed_in):
        """Write the document for `not_ready` (lines) and `signed_in` ({domain: bool}). Returns True when a file was written."""
        doc = {"schema": SCHEMA, "at": "", "not_ready": list(not_ready),
               "sites": {s: {"signed_in": bool(signed_in.get(s)), "last_good_use": self.last_good.get(s)} for s in self.sites}}
        with self.lock:
            key = json.dumps(doc, sort_keys=True)
            if key == self.written:
                return False
            doc["at"] = iso(self.clock())
            _atomic.write_json(path_in(self.dir), doc)
            self.written = key
        return True
