"""warning_hold: has LinkedIn warned since this run began? (jobsearch 0.94.0, dev 1064; docs/design-role-first.md 19.6 WN2)

Capability module of `route.py` (through `rungs.run_cli`): `route.py --next --step posting-read-linkedin --run <id>` prints `NEXT held ... REASON linkedin-warning` for a role whose run
began before the newest `linkedin-warning` row of the journal, so the run opens no further LinkedIn page; and (jobsearch 0.95.4, dev 1103) `REASON linkedin-unread` for a role of a run whose
LinkedIn work ended on `UNREAD_STOP_AFTER` unreadable pages in a row (`journaling.search_state.unread_streak`, copied here as `unread_end` on the same terms as the warning rule).

THE RULE IS `journaling.search_state.warning_for_run`, AND THIS IS A COPY OF IT, ON PURPOSE. This package may not import `journaling`: `route.py` is imported by `validate_data.py` and
`channels_due.py`, so an import of `journaling` from here put those into one import cycle and grew the largest cycle of the plugin (G6, measured). The copy is small (the last warning
in the file; applies when it was appended after the run's `start` row; a run with no `start` row on record is treated as begun before every warning, the safe direction) and is held
equal to the original by `tests/browser_fallback/test_warning_hold.py`, which runs both over the same journals, so the two cannot drift.

It reads the journal file TOLERANTLY: a missing file is no warning (as `journal.read`), a line that is not JSON is NOT CHECKED (`ValueError`, which `run_cli` prints as `!! NO NEXT RUNG`:
a journal that cannot be read protects nothing, and a posting must not slip through it). It does not validate rows: `journal.read` does, and the writer refuses a bad one.

Python 3.9+. Standard library only."""

import datetime
import json
import os

JOURNAL = os.path.join("data", "runs.jsonl")      # `journaling.journal_file.JOURNAL` under the profile root (a test holds the two equal)
UNREAD_STOP_AFTER = 3                             # `journaling.search_state.UNREAD_STOP_AFTER` (a test holds the two equal)


def _rows(root):
    """Every row of the journal under `root`, in file order. `ValueError` on a line that is not a JSON object."""
    out = []
    try:
        with open(os.path.join(root, JOURNAL), encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    raise ValueError("%s line %d is not valid JSON: a journal that cannot be read protects nothing" % (JOURNAL, n))
                if not isinstance(rec, dict):
                    raise ValueError("%s line %d is not a row" % (JOURNAL, n))
                out.append(rec)
    except FileNotFoundError:
        pass
    return out


def _utc(row):
    """`journaling.search_state.utc_of`: the aware UTC `datetime` of a row (its `at_utc`, else its naive `at` read as machine-local time), or None."""
    for field in ("at_utc", "at"):
        try:
            d = datetime.datetime.fromisoformat(str(row.get(field)))
        except (TypeError, ValueError):
            continue
        if field == "at_utc" and d.tzinfo is None:
            continue
        return d.astimezone(datetime.timezone.utc)
    return None


def _valid_clear(on, warn):
    """`journaling.search_state._valid_on`: attended, naming the date of the warning before it, and not stamped (UTC) before that warning."""
    a, b = _utc(on), _utc(warn)
    return on.get("attended") is True and on.get("warning") == str(warn.get("at") or "")[:10] and not (a is not None and b is not None and a < b)


def last_clear(recs):
    """`journaling.search_state.last_clear_position`: the file position of the last VALID `linkedin-search-on` row, or -1."""
    warn, at = None, -1
    for i, r in enumerate(recs):
        if r.get("event") == "linkedin-warning":
            warn = r
        elif r.get("event") == "linkedin-search-on" and warn is not None and _valid_clear(r, warn):
            at = i
    return at


def warning_applies(recs, run):
    """The `linkedin-warning` row that applies to run `run` in `recs`, or None: the LAST warning in the file appended AFTER the owner's last valid clear (`linkedin-search-on`; dev 1138) and, for a
    run with a `start` row on record, AFTER that run's earliest `start` row, by ANY run. A run with NO `start` row on record is judged on warning rows carrying its own `run_id` only (dev 1138).
    Position in the file decides, never a stamp (a clock set back stamps a later row earlier). The same answer as `journaling.search_state.warning_for_run`, which skips a legacy `unclear` row
    the same way (0.96.1, dev 1128: doubt written before 0.95.4 ends no run)."""
    cleared, last, first_start = last_clear(recs), None, None
    for i, r in enumerate(recs):
        if r.get("event") == "start" and r.get("run_id") == run:
            first_start = i
            break
    for i, r in enumerate(recs):
        if i <= cleared or r.get("event") != "linkedin-warning" or r.get("kind") == "unclear":
            continue
        if first_start is None and run and r.get("run_id") != run:      # no id at all names no run to judge: the newest uncleared warning applies (as the original)
            continue
        last = (i, r)
    if last is None:
        return None
    return last[1] if first_start is None or last[0] > first_start else None


def unread_end(recs, run):
    """The `linkedin-search-page` `step: unread` row at which run `run` reached `UNREAD_STOP_AFTER` unreadable pages in a row (an ordinary page, `step: page` or `read`, resets the count),
    or None. The same answer as `journaling.search_state.unread_end_for_run` (held equal by a test)."""
    n = 0
    for r in recs:
        if r.get("event") != "linkedin-search-page" or r.get("run_id") != run:
            continue
        if r.get("step") == "unread":
            n += 1
            if n >= UNREAD_STOP_AFTER:
                return r
        elif r.get("step") in ("page", "read"):
            n = 0
    return None


def held(root, run):
    """The warning that holds a LinkedIn posting of run `run` under profile root `root`, or None. `ValueError` when the journal cannot be read."""
    return warning_applies(_rows(root), run)


def held_reason(root, run):
    """`linkedin-warning` when a warning holds a LinkedIn posting of run `run`, `linkedin-unread` when the run's LinkedIn work ended on unreadable pages, else None. `ValueError` when the
    journal cannot be read."""
    recs = _rows(root)
    if warning_applies(recs, run):
        return "linkedin-warning"
    return "linkedin-unread" if unread_end(recs, run) else None
