"""connector_fallback: carries the connector's reason from the preflight to the row the browser fallback writes (jobsearch 0.97.0, dev 1125; design 3.12).

The preflight (`connector_sweep.py preflight`, run by the dispatching session) is the one place that knows why a board's connector cannot be used, and it
prints that as the `FALLBACK browser` line for a board that also has a browser access (Indeed). The browser's hand-back that follows is a different process,
run by an agent, and its `roles` row (`deferred.py --add-roles`) names the board as REACHED. Nothing joins the two but this file:

    note(root, run_id, entry, code)        the preflight: `code` a preflight `CODES` word keeps `{run, reason}` for the entry, None (the connector is
                                           covered) removes it, so a run where the connector worked leaves nothing for the row to copy
    reason_fields(root, run_id, reached_ids, pinned)
                                           `--add-roles`: `{"connector_reason": code}` when exactly one reason is kept for THIS run among the channels the
                                           batch reached by the browser, and the profile is pinned at 0.97.0, else `{}`

One small file per board under `<profile>/.jobsearch/connectors/` (beside the board's binding, the preflight's other kept fact), overwritten by each run's
preflight, so it never grows. A reason kept for another run is never copied: the run id is part of the fact. `reason_fields` gives `{}` for two different
reasons in one batch rather than choosing one; that cannot happen today (Indeed is the only board with both a connector and a browser access, and
`tests/test_indeed_connector_reason.py` holds that), and a second such board is a design change, not a guess.

Imports no entry point. Python 3.9+, standard library only."""

import json
import os

import _atomic
import _root
from searching.connector_preflight import CODES      # the preflight's own words; `journaling.connector_reason.CODES` is the same set (tests/searching/test_connector_fallback.py)


def _path(root, entry):
    return os.path.join(root, _root.STATE_DIRNAME, "connectors", entry + ".fallback.json")


def note(root, run_id, entry, code):
    """Keep `{run, reason}` for `entry` (a preflight `CODES` word), or remove what is kept when `code` is None (the connector was covered this run)."""
    path = _path(root, entry)
    if code is None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    if code not in CODES:
        raise ValueError("%r is not a connector reason (%s)" % (code, ", ".join(sorted(CODES))))
    _atomic.write_text(path, json.dumps({"run": run_id, "reason": code}) + "\n")


def _kept(root, run_id, entry):
    try:
        with open(_path(root, entry), encoding="utf-8") as fh:
            row = json.load(fh)
    except (OSError, ValueError):
        return None
    return row["reason"] if isinstance(row, dict) and row.get("run") == run_id and row.get("reason") in CODES else None


def reason_fields(root, run_id, reached_ids, pinned):
    """`{"connector_reason": code}` or `{}`, as the module docstring says."""
    if not pinned:
        return {}
    codes = {c for c in (_kept(root, run_id, e) for e in reached_ids or ()) if c}
    return {"connector_reason": next(iter(codes))} if len(codes) == 1 else {}
