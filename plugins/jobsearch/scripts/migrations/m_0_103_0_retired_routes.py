"""Migration 0.103.0: `m_0_103_0_retired_routes()`, whose own docstring says what it does and why.

One module per registered migration (design-component-segmentation.md §5): listed in `registry.py`, frozen once released (§5.5).

SELF-CONTAINED, ON PURPOSE. It imports no other migration and no entry point: the retired names it looks for, the fold of the queue and the
three gap reasons are a frozen copy kept here (a later change to what the engine reads must never change what a released migration does).
Its one journal write goes through the journal's own `append`, so the journal's refusals (a tracked fixture, an unbound root, a profile pinned
above this engine) hold for it too."""

import datetime
import json
import os
import re
from journaling.journal_file import append as journal_append
from journaling.tables import JournalError

VERSION = "0.103.0"
BY = "migration 0.103.0"

# KEYED "0.103.0" (design-jobsearch-harness-neutral.md 4.6, brief P3): 0.102.0 is the newest PUBLISHED jobsearch release at the branch base
# (`jobsearch--v0.102.0` is tagged), so a profile stamped "0.102.0" (or lower) fires a migration keyed "0.103.0" through pending_for()'s strict
# `<`. Re-verify the key at the moment 0.103.0 is cut. It runs after the UTF-8 migration (the two files it reads must be UTF-8 by then).
PRE_SUFFIX = ".pre-0.103.0-routes"             # the original of a file this appends to is kept beside it, as `<file>.pre-0.103.0-routes`
JOURNAL = ("data", "runs.jsonl")
QUEUE = ("data", "pending_actions.jsonl")
PENDING = "  ⏳ 0.103.0 PENDING -- %s. This runs again next session."

# THE THREE GAP REASONS whose only closer was the Desktop pane: `close_pane_gaps` (keyed on scope AND reason, in `linkedin_sweep.py`) closed
# `pane-hidden` and `pane-unreadable` when a later pass read with the pane displayed, and a `pane-held` gap named a pane lock that no longer exists.
# 0.103.0 retired the pane and that closer with it, so an open gap of these reasons would stand in `journal.py --check` for ever, owing a pass that
# can no longer be run that way. The pass IS owed to the browser route (the owed LinkedIn pass is its own queue row, read on jobsearch-browser).
GAP_REASONS = ("pane-hidden", "pane-held", "pane-unreadable")
GAP_NOTE = "the Desktop pane is retired (0.103.0); the original gap row is kept, and the next pass reads on jobsearch-browser"

# THE RETIRED NAMES a free-text pending action may still carry. A worker acts on a free-text row's `what`, so one naming a script or flag that is
# gone would fail where it is claimed, with nothing to close it. (A row built by the engine from a template never names one; `requires: chrome`
# is not here: `deferred.can_run` reads it as `browser`, so a worker with the browser claims it and that is its closer.)
RETIRED_NAMES = re.compile(r"pane_probe|panel_retry|paint_gate|pane_line|--resource\s+pane\b|--pane(?:-state|-line)?\b|--pick-browser\b")  # retired-terms: ok: the names this migration reads out of stored text
REROUTE_NOTE = " [0.103.0: the Desktop pane's scripts are retired; open and read the page with jobsearch-browser (page_open, page_read) instead.]"
SPECIAL_KINDS = ("_done", "_claim", "_release", "_withheld", "_unquarantine", "_sibling")


def _path(profile, parts):
    return os.path.join(profile, *parts)


def _now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def _read_rows(path):
    """`(rows, bad, error)`: every line of a JSONL file as `(line number, object)`, the line numbers that are not a JSON object (left as they are, named
    by the caller), and why the file could not be read at all (None when it could, or when it is simply absent)."""
    rows, bad = [], []
    try:
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    bad.append(n)
                    continue
                if isinstance(rec, dict):
                    rows.append((n, rec))
                else:
                    bad.append(n)
    except FileNotFoundError:
        return [], [], None
    except (OSError, UnicodeError) as e:
        return [], [], "data/%s could not be read as UTF-8 text (%s), so it was left as it is" % (os.path.basename(path), e)
    return rows, bad, None


def _open_gaps(rows):
    """`(gaps, odd)`: the OPEN `gap` rows (no later `gap-closed` for the id) whose reason is one of `GAP_REASONS`, oldest first, and the line numbers of a
    row of those reasons that carries no usable `gap_id` (it cannot be closed by id, so it is named and left)."""
    closed = {r.get("gap_id") for _n, r in rows if r.get("event") == "gap-closed"}
    gaps, odd = [], []
    for n, r in rows:
        if r.get("event") != "gap" or r.get("reason") not in GAP_REASONS:
            continue
        if not isinstance(r.get("gap_id"), str) or not r["gap_id"]:
            odd.append(n)
        elif r["gap_id"] not in closed:
            gaps.append(r)
    seen, out = set(), []
    for g in sorted(gaps, key=lambda g: g.get("at") or ""):
        if g["gap_id"] not in seen:
            seen.add(g["gap_id"])
            out.append(g)
    return out, odd


def _fold(rows):
    """The queue as `deferred.replay` folds it (a frozen copy): the newest non-special row per id wins, and the special rows fold onto it."""
    state = {}
    for _n, r in rows:
        rid, kind = r.get("id"), r.get("kind")
        if not rid:
            continue
        if kind == "_done" and rid in state:
            state[rid] = dict(state[rid], status="done", done_at=r.get("done_at"))
            if r.get("closed_as"):
                state[rid]["closed_as"] = r["closed_as"]
        elif kind == "_sibling" and rid in state:
            sibs = list(state[rid].get("siblings") or [])
            if r.get("url") and not any(s.get("url") == r["url"] for s in sibs):
                sibs.append({"url": r["url"], "location": r.get("location")})
            state[rid] = dict(state[rid], siblings=sibs)
        elif kind == "_claim" and rid in state:
            state[rid] = dict(state[rid], claimed_by=r.get("claimed_by"), claimed_at=r.get("claimed_at"), withheld_because=None)
        elif kind == "_release" and rid in state:
            state[rid] = dict(state[rid], claimed_by=None, claimed_at=None)
        elif kind == "_withheld" and rid in state:
            state[rid] = dict(state[rid], withheld_because=r.get("because"))
        elif kind == "_unquarantine" and rid in state:
            state[rid] = dict(state[rid], quarantine=None)
        elif kind not in SPECIAL_KINDS:
            state[rid] = r
    return list(state.values())


def _stale_actions(rows):
    """The folded PENDING free-text rows (`kind: action`) whose `what` or `why` names a retired script or flag, and that no earlier run of this migration
    re-routed (the marker `rerouted_by` is the proof, so a second run finds none)."""
    return [r for r in _fold(rows)
            if r.get("kind") == "action" and r.get("status") == "pending" and not r.get("rerouted_by")
            and RETIRED_NAMES.search("%s %s" % (r.get("what") or "", r.get("why") or ""))]


def _rerouted(item):
    """The row that replaces `item` (same id, so the newest wins): the browser route, the original text and requirement kept beside it."""
    row = dict(item)
    row["what_original"] = item.get("what")
    row["requires_original"] = list(item.get("requires") or [])
    reqs = ["browser" if r == "chrome" else r for r in (item.get("requires") or [])]
    row["requires"] = reqs if "browser" in reqs else reqs + ["browser"]
    row["what"] = "%s%s" % (item.get("what") or "", REROUTE_NOTE)
    row["rerouted_by"] = VERSION
    return row


def _preserve(path):
    """Keep the original bytes as `<path>.pre-0.103.0-routes`, created with O_EXCL and never over a copy already there. Returns None when the copy is the
    original (or a PREFIX of the file now, the original of an earlier run that stopped part way, since both files only ever grow by appending), else why not."""
    copy = path + PRE_SUFFIX
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as e:
        return "%s cannot be read to be kept (%s)" % (os.path.basename(path), e)
    try:
        fd = os.open(copy, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    except FileExistsError:
        try:
            with open(copy, "rb") as fh:
                held = fh.read()
        except OSError as e:
            return "%s exists and cannot be read (%s)" % (os.path.basename(copy), e)
        return None if data.startswith(held) else "%s holds bytes this file does not start with, and a kept original is never overwritten" % os.path.basename(copy)
    except OSError as e:
        return "the original could not be kept as %s (%s)" % (os.path.basename(copy), e)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        with open(copy, "rb") as fh:
            if fh.read() != data:
                raise OSError("the copy does not match the original")
    except OSError as e:
        try:
            os.remove(copy)             # a copy that failed its check must not pass for the true original later
        except OSError:
            pass
        return "the original could not be kept as %s (%s)" % (os.path.basename(copy), e)
    return None


def _close_gaps(profile, gaps, at):
    """Append one `gap-closed` row per gap, through the journal's own `append`. Returns `[(gap id, why not)]` for each it could not."""
    failed = []
    for g in gaps:
        try:
            journal_append(profile, {"event": "gap-closed", "gap_id": g["gap_id"], "at": at, "closed_by": BY, "was": g.get("reason"), "note": GAP_NOTE})
        except (JournalError, OSError) as e:
            failed.append((g["gap_id"], str(e)))
    return failed


def _append_rows(path, rows):
    """Append whole JSON lines to the queue (never glued onto an unterminated last line). Raises OSError."""
    with open(path, "rb") as fh:
        tail = fh.read()[-1:]
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        if tail and tail != b"\n":
            fh.write("\n")
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def m_0_103_0_retired_routes(profile, apply_it, now=None):
    """0.103.0 -- a stored value whose only closer was the Desktop pane, the pane lock or the Chrome route is routed to jobsearch-browser (brief P3, dev 1237).

    WHAT EACH STORED VALUE IS NOW CLOSED BY (the three the pane's retirement left without a closer are handled here; the rest is proved by tests that run the readers):
      * a gap whose reason is `pane-hidden`, `pane-held` or `pane-unreadable`: NOTHING closed it once `close_pane_gaps` went. This appends one `gap-closed` row per
        open gap (the gap row itself is never touched: the journal is append-only), saying the pane is retired. The pass the gap owed is the owed LinkedIn pass row, read on jobsearch-browser.
      * a pending free-text action whose text names a retired script or flag: a worker acts on its text and the script is gone. A same-id row replaces it (the queue folds
        newest-wins), carrying `what_original` and `requires_original` (the original value, kept), `requires` read as `browser` and a line saying how to do it now.
      * a queue row with `requires: chrome` (the owed LinkedIn pass, a `read-jd` item, a free-text action) is NOT touched: `deferred.can_run` reads `chrome` as `browser`, so the
        worker that has jobsearch-browser claims it, `--settle` and `linkedin_sweep.py record` close the first two as before. Its tests are `tests/test_retired_routes_close.py`.

    ⭐ PRESERVE, THEN TRANSFORM, THEN QUERY. `data/runs.jsonl` and `data/pending_actions.jsonl` are each copied to `<file>.pre-0.103.0-routes` (O_EXCL, checked, only when that
    file is about to be written) before anything is appended; the success condition is what the disk says afterwards (every gap reads closed, every stale action reads re-routed).
    IDEMPOTENT: a closed gap is not open, a re-routed row carries `rerouted_by`, so a second run writes nothing and says nothing. A profile holding none of these values is untouched, byte for byte.
    A line that is not a JSON object, a gap row with no id, or a file that cannot be read as UTF-8 is LEFT as it is and NAMED, and the result is PENDING (never "0 done"); the rows around it are still done.
    `now` is a TEST SEAM. Returns `(done, message)`."""
    at = now or _now()
    jpath, qpath = _path(profile, JOURNAL), _path(profile, QUEUE)
    jrows, jbad, jerr = _read_rows(jpath)
    qrows, qbad, qerr = _read_rows(qpath)
    problems = [e for e in (jerr, qerr) if e]
    gaps, odd = _open_gaps(jrows)
    stale = _stale_actions(qrows)
    problems += ["data/runs.jsonl line %d (not a JSON object; left as it is)" % n for n in jbad]
    problems += ["data/runs.jsonl line %d (a pane gap row with no gap id; left open)" % n for n in odd]
    problems += ["data/pending_actions.jsonl line %d (not a JSON object; left as it is)" % n for n in qbad]
    if not gaps and not stale:
        return (False, PENDING % ("; ".join(problems) + ", and nothing else needed doing")) if problems else (True, "")
    if not apply_it:
        bits = []
        if gaps:
            bits.append("would close %d open gap(s) of a retired pane reason (each original row is kept; data/runs.jsonl is kept as <file>%s first)" % (len(gaps), PRE_SUFFIX))
        if stale:
            bits.append("would re-route %d pending action(s) that name a retired script to the browser route (the original text is kept in the row)" % len(stale))
        if problems:
            bits.append("could not be done: %s" % "; ".join(problems))
        return True, "  " + "; ".join(bits)
    closed, rerouted = 0, 0
    if gaps:
        why = _preserve(jpath)
        failed = [(None, why + ", so NOTHING was written to it")] if why else _close_gaps(profile, gaps, at)
        problems += ["%s (%s)" % (g or "data/runs.jsonl", w) for g, w in failed]
        after, _b, err = _read_rows(jpath)
        still = {g["gap_id"] for g in _open_gaps(after)[0]}
        closed = len([g for g in gaps if g["gap_id"] not in still])
        if err or (not failed and still & {g["gap_id"] for g in gaps}):
            problems.append("data/runs.jsonl does not read back with every gap closed")
    if stale:
        why = _preserve(qpath)
        if why:
            problems.append("data/pending_actions.jsonl (%s, so NOTHING was written to it)" % why)
        else:
            try:
                _append_rows(qpath, [_rerouted(r) for r in stale])
            except OSError as e:
                problems.append("data/pending_actions.jsonl (the re-route could not be written: %s)" % e)
        after, _b, _e = _read_rows(qpath)
        left = {r["id"] for r in _stale_actions(after)}
        rerouted = len([r for r in stale if r["id"] not in left])
        if left & {r["id"] for r in stale}:
            problems.append("data/pending_actions.jsonl does not read back with every action re-routed")
    if problems:
        head = "%d gap(s) closed, %d action(s) re-routed" % (closed, rerouted) if closed or rerouted else "nothing changed"
        return False, PENDING % ("%s, but %d thing(s) could not be: %s" % (head, len(problems), "; ".join(problems)))
    bits = []
    if closed:
        bits.append("%d open gap(s) of a retired pane reason were closed (the pane is retired; each original row is kept)" % closed)
    if rerouted:
        bits.append("%d pending action(s) that named a retired script now say to use jobsearch-browser (the original text is kept in the row)" % rerouted)
    return True, "  ✅ Retired routes (0.103.0) -- %s; the originals are kept beside the files as <file>%s." % ("; ".join(bits), PRE_SUFFIX)
