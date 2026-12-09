"""play_choice_write: the ONE writer of a role's approach (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.10.1, 15.10.3, 15.10.5; dev 1143).

`write_choice` puts one role on one approach, by the engine (`play_choice.py --apply`: `by: engine`, a rule of the decision table) or by the person's word in a chat
session (`play_choice.py --set ... --attended`: `by: person`, rule `said`). It writes, in this order, under the write lock and through the stores' own primitives:

  1. the `plays` row of the pattern, ONLY when no `plays` row has that id (the caller built it with `plays.adopt()`, which a package module may not import); an existing
     row, tuned or forked by the person, is never touched;
  2. the plan the role goes on, by the kind of the plan it governs by now:
        search, play, or none   the plan `play-<pattern>` (`subject_kind: play`, `goal` and `approach` null, ADR-031 decision 12), created only when absent; the role's
                                `plan_id` is set to it;
        opportunity             that plan's `play_id` is set (the person's own `goal` and `approach` stay on it);
        company                 by the engine, that plan's `play_id` is set, so the company's other roles take the same approach; by the person, the role alone is re-keyed
                                to `play-<pattern>`, and the company's other roles keep theirs;
     and the role's `plan_assigned_on` is today, so the new approach's clocks start now;
  3. the `play-chosen` journal event, LAST. A re-run that finds the stores already in the state it would write adds only the event, so a partial write completes and nothing is
     written twice (one event per role, plan and day: `journaling/row_shapes.check_play_chosen_once`).

The stores are saved in that order and judged by the whole-store validator, before and after: a write that introduced a problem is put back, byte for byte, in every store it
touched (`two_stores.restore_all`). By the engine, a role whose governing plan already names a play is NEVER changed: the chooser chooses once.

Capability module of `play_choice.py` (an entry point over `recording/`). Python 3.9+, standard library only."""

import copy
import datetime
from journaling.journal_file import append, read
from journaling.pins import MESSAGING_MIGRATION, MESSAGING_PIN, require_pin
from journaling.row_shapes import _check_play_chosen_row, check_play_chosen_once
from journaling.tables import JournalError
from recording import two_stores
from recording.common import _plans_mod
from recording.row_checks import new_problems, validate
from recording.store_files import LockError, _load_or_empty, find, load, lock_is_held, release_lock, snapshot, take_lock

EVENT = "play-chosen"
CHOICE_STORES = ("plays", "plans", "opportunities")


def play_plan_row(pattern):
    """The plan `play-<pattern>`: every key a governing plan carries, null except its identity, its play and its status."""
    return {"id": _plans_mod().play_plan_id(pattern), "subject_kind": _plans_mod().PLAY_KIND, "subject_id": pattern, "outcomes": None, "goal": None, "approach": None, "cadence": None,
            "status": "active", "play_id": pattern, "resolves_when": None, "resolved_on": None, "resolution": None, "targets": None, "note": None}


def _plan_edit(opp, cur, pattern, by, plans, today):
    """`(the plan id the role is on afterwards, refusal)`: the plans-side edit of the module docstring's table, applied in place to `plans` and `opp`; `plan_assigned_on` moves
    only when something does."""
    kind = (cur or {}).get("subject_kind")
    if by == "engine" and cur is not None and cur.get("play_id") not in (None, pattern):
        return None, "the plan %s already names a play (%s); the engine chooses once" % (cur["id"], cur["play_id"])
    if kind == "opportunity" or (kind == "company" and by == "engine"):
        if cur.get("play_id") != pattern:
            cur["play_id"], opp["plan_assigned_on"] = pattern, today
        return cur["id"], None
    target = _plans_mod().play_plan_id(pattern)
    if find(plans, target) is None:
        plans.append(play_plan_row(pattern))
    if opp.get("plan_id") != target:
        opp["plan_id"], opp["plan_assigned_on"] = target, today
    return target, None


def _save(rows_of, before, changed):
    """Save the `changed` stores in order and judge them. None when they landed, else the sentence for the refusal (every store is back)."""
    _rc, _o, _e, pre = validate()
    failed = two_stores.save_in_order([(s, rows_of[s]) for s in changed], before)
    if failed:
        return "\n".join(failed)
    rc, _out, _err, post = validate()
    added = new_problems(pre, post) if rc != 0 else []
    if added == []:
        return None
    ok = two_stores.restore_all(before)
    return "a write that introduced %s was refused%s" % ("; ".join(added) if added else "a problem the validator could not name",
                                                        " and put back" if ok else "; ROLLBACK FAILED, " + two_stores.unrecoverable_line(before))


def _event(root, rec):
    """`(wrote, problem)`: the event is written, or is already there (`wrote` False, no problem), or `problem` names what stopped it."""
    try:
        _check_play_chosen_row(rec)
        require_pin(root, "a play-chosen event", MESSAGING_PIN, MESSAGING_MIGRATION)
        check_play_chosen_once(read(root), rec)
        append(root, rec)
    except JournalError as e:
        return (False, None) if "already exists" in str(e) else (False, str(e))
    return True, None


def write_choice(root, opp_id, pattern, rule, by, person_id, today, plays_row=None, already_locked=False, wait=10):
    """Put `opp_id` on `pattern` (a shipped pattern id or `manual`). Returns `(status, line)`: `wrote`, `completed` (only the event was missing), `already` (nothing to write) or
    `refused` (nothing written, or everything put back). `plays_row` is the row `plays.adopt()` built, written only when no `plays` row has the id."""
    if already_locked:
        if not lock_is_held():
            return "refused", "--already-locked, but NOBODY holds the run lock"
    else:
        try:
            take_lock("play_choice.py %s %s" % (opp_id, pattern), wait=wait)
        except LockError as e:
            return "refused", str(e)
    try:
        rows = {"opportunities": load("opportunities"), "plans": load("plans"), "plays": _load_or_empty("plays")}
        opp = find(rows["opportunities"], opp_id)
        if opp is None:
            return "refused", "no such role %r" % opp_id
        before = {s: snapshot(s) for s in CHOICE_STORES}
        was = copy.deepcopy(rows)
        plan_id, refusal = _plan_edit(opp, find(rows["plans"], opp.get("plan_id")), pattern, by, rows["plans"], today)
        if refusal:
            return "refused", refusal
        if pattern != _plans_mod().MANUAL_PLAY and find(rows["plays"], pattern) is None:
            if plays_row is None:
                return "refused", "no plays row %r to adopt" % pattern
            rows["plays"].append(plays_row)
        changed = [s for s in CHOICE_STORES if rows[s] != was[s]]
        if changed:
            refused = _save(rows, {s: before[s] for s in changed}, changed)
            if refused:
                return "refused", refused
        at = "%sT%s" % (today, datetime.datetime.now().strftime("%H:%M:%S"))
        wrote, problem = _event(root, {"event": EVENT, "at": at, "opp_id": opp_id, "plan_id": plan_id, "play_id": pattern, "rule": rule, "by": by, "person_id": person_id})
        if problem:
            return "wrote" if changed else "refused", "the play-chosen event was not written (%s)%s" % (problem, "; the stores are, and the next run adds it" if changed else "")
        return ("wrote" if changed else "completed" if wrote else "already"), plan_id
    finally:
        if not already_locked:
            release_lock()
