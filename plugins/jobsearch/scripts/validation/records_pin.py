"""records_pin: a 0.96.0-only stored shape on a profile not pinned to 0.96.0 is a validation problem (jobsearch 0.96.0 final review F5, dev 1117,
dev 784; design-jobsearch-0.96.0.md 3, 4 step 1).

The journal's own 0.96.0 shapes are refused at their writers (`journaling/row_kinds.py`, `journaling/role_runs.py`, `require_pin` with
`RECORDS_PIN`). Two more reach the stores through writers that have no pin check of their own: an `opportunities` row's `req_id` (`record.py
create`/`set`) and a `channels` row whose `access` is `connector` (`record.py`, the channel catalog). Every such write runs the validator and rolls
back on a new problem, so the validator is where both are refused: one problem, the pinned-ahead/pending sentence `journaling.pins.pin_missing_line`
prints, naming the pending migration.

The pin is read here with the same tolerant rule as `journaling.journal_file.pin_scan` (the highest `X.Y.Z` `min_engine` of any `profile-schema`
line; an unparseable line is skipped) because importing `journaling` from the validator would join the largest import cycle (G6). A test holds the
two readers and the two sentences equal (`tests/validation/test_records_pin.py`).

Capability module of `validate_data.py`. Python 3.9+, standard library only."""

import json
import os
import re

RECORDS_PIN = "0.96.0"
RECORDS_MIGRATION = "m_0_96_0_records_and_routes"
PIN_EVENT = "profile-schema"
_VER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def _ver(v):
    m = _VER.match(v) if isinstance(v, str) else None
    return tuple(int(g) for g in m.groups()) if m else None


def pin(root):
    """The highest `min_engine` of any `profile-schema` event in `<root>/data/runs.jsonl`, or None (no file, no readable pin)."""
    best = None
    try:
        with open(os.path.join(root, "data", "runs.jsonl"), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if PIN_EVENT not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                v = _ver(rec.get("min_engine")) if isinstance(rec, dict) and rec.get("event") == PIN_EVENT else None
                if v is not None and (best is None or v > _ver(best)):
                    best = rec["min_engine"]
    except (OSError, TypeError):
        return None
    return best


def missing_line(root, what):
    """None when the profile is pinned at or above 0.96.0, else the sentence `journaling.pins.pin_missing_line` prints for `what`."""
    have = pin(root) if root else None
    if have is not None and _ver(have) >= _ver(RECORDS_PIN):
        return None
    return ("this profile is not pinned to jobsearch %s (its pin is %s), so %s is refused: an older engine sharing the profile "
            "cannot read it, and until the pin is written this engine behaves as 0.93.0 did. The pending migration is %s; it "
            "runs at the next session start (or run `~/.claude/jobsearch/run migrate.py`), and then this call can be repeated. "
            "Nothing was written." % (RECORDS_PIN, have or "absent", what, RECORDS_MIGRATION))


def problems(root, opps, channels):
    """`[sentence]` when an `opportunities` row carries `req_id` or a `channels` row has `access: connector` and the profile is not pinned at
    0.96.0, else `[]`."""
    held = (["opportunities[%s].req_id" % o.get("id") for o in opps or () if isinstance(o, dict) and "req_id" in o]
            + ["channels[%s] access connector" % c.get("id") for c in channels or ()
               if isinstance(c, dict) and str(c.get("access") or "").strip().lower() == "connector"])
    if not held:
        return []
    line = missing_line(root, " and ".join(held[:3]) + (" and %d more" % (len(held) - 3) if len(held) > 3 else ""))
    return [line] if line else []
