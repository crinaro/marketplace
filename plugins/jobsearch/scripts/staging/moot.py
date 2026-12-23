"""moot: why a staged entry of drafts.md / cover_letters.md is over without its own `**Status:**` line saying so (design-inbound-resolution.md §8; jobsearch 0.97.0 B7c3, dev 1143).

Moved out of `precondition.py` unchanged by `split_module.py`, which has no slack under the segmentation ratchet: the anchor a `**Triggered by:** opp:<id>` line names (`_opp_anchor`), the ending the
role has reached (`_ended_because_for_opp`, `_status_on_for_opp`) and the derived state that wraps it (`MootDerived`, whose `.reason` says which half of the pipeline ended). The reason an
entry is moot because the PLAN MOVED ON is added here beside them. `precondition.py` keeps importing every moved name, so `precondition._opp_anchor` and the rest still resolve.

THE PLAN MOVED ON (design-jobsearch-0.97.0.md 15.3 dedupe 3, 15.7; PL3 plant (b)). An OPEN entry of drafts.md carries `**Source:** play:<opp id>:<step id>` once for each role it answers. When none of
those steps is any longer its role's computed next step (the plan moved on: a reply came, the person changed the plan, the role ended or left the pursuit) the entry reads as `moot-derived` with
the reason `PLAN_MOVED_ON`. It is DERIVED, every time, from the stores as they stand: nothing is stored, the person's file is not edited, and the next step's own message is drafted in its place.
`PlanSteps` reads the roles' next steps once per call (a child, `play_drafts.py --status --json`, so this module imports none of the plan path), and only when an entry names a plan step. A plan that
cannot be read hides nothing: the entry keeps the state it had.

Capability module of `precondition.py`. Python 3.9+, standard library only."""

import json
import os
import re
import subprocess
import sys

from _entry_status import is_closed

PLAN_MOVED_ON = "the plan moved on"
_PLAY_SOURCE = re.compile(r"^\*\*Source:\*\*\s*play:([^\s:]+):(\S+)\s*$", re.M | re.I)      # `planning/staged._SOURCE`'s own pattern, restated: a test holds the two equal (importing `planning` or `recording` here would close a cycle through `precondition`, G6)


def _load_jsonl_rows(root, name):
    out = []
    try:
        with open(os.path.join(root, "data", name), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def _opp_anchor(root, body):
    """The opportunity id a `**Triggered by:** opp:<id>` line names (the bold closes straight
    after the colon, as `trigger.TRIGGER_FIELD_RE` requires; dev #705), but ONLY when that id
    actually resolves in `opportunities.jsonl` — an id that does not resolve is exactly as
    unusable as no anchor at all, and must not be guessed over. `trigger.py` is imported
    LAZILY: it imports `precondition` at its own top level, so a top-level import here would
    cycle (the same reason `_brief_state` imports `brief.py` lazily)."""
    import trigger as _trigger
    m = _trigger.TRIGGER_FIELD_RE.search(body or "")
    if not m:
        return None
    try:
        t = _trigger.parse_trigger(m.group(1))
    except _trigger.TriggerError:
        return None
    opp_id = t.get("opp")
    if not opp_id:
        return None
    if any(o.get("id") == opp_id for o in _load_jsonl_rows(root, "opportunities.jsonl")):
        return opp_id
    return None


def _ended_because_for_opp(root, opp_id):
    """design-inbound-resolution.md §8 — `your_move.ended_because()` for `opp_id`, or None.
    The SAME join `cmd_format`'s own `_cell()` already performs for ordering only (its `"E"`
    cell) — this promotes it to a REPORTED state (`MOOT_DERIVED` below) rather than leaving it
    a display-only convenience. Fails open (None) on any error: this is advisory reporting,
    never a reason to refuse a read of the working set."""
    if not opp_id:
        return None
    try:
        import your_move as _ym
        import applications as _apps
        opps = _load_jsonl_rows(root, "opportunities.jsonl")
        opp = next((o for o in opps if o.get("id") == opp_id), None)
        if opp is None:
            return None
        apps_rows, _errs, _present = _apps.load(root)
        apps = _apps.group_by_opp(apps_rows).get(opp_id, [])
        return _ym.ended_because(opp, apps)
    except Exception:                                        # noqa: BLE001 — reporting only
        return None


def _status_on_for_opp(root, opp_id):
    """The newest application's own `status_on` for `opp_id`, for the derived tombstone's
    date — the same "newest application" convention `your_move.ended_because()` itself uses."""
    try:
        import applications as _apps
        apps_rows, _errs, _present = _apps.load(root)
        apps = sorted(_apps.group_by_opp(apps_rows).get(opp_id, []),
                     key=lambda a: str(a.get("date") or ""))
        return apps[-1].get("status_on") if apps else None
    except Exception:                                        # noqa: BLE001
        return None


class MootDerived(object):
    """design-inbound-resolution.md §8 — wraps the ENDING (`your_move.ended_because()`'s own
    return value) so `report()`/`draft_checks()` can tell this apart from an entry's own
    explicit MOOT Status line, the same shape `BriefHold` already uses for `brief.verdict()`.

    ⭐ public #95 (the terminal-transition cascade) adds `.reason` — a coarse category over
    `ending`, `application-terminal` (an APPLICATION itself reached a terminal status —
    rejected / closed-silence / withdrawn) or `opportunity-ended` (the ROLE ended with no
    terminal application driving it — expired / passed / unrecorded) — additive beside
    #377's own `.ending`, never replacing it: a consumer that only cares which HALF ended
    (the application side or the role side) reads `.reason`; one that wants the full
    `ended_because()` vocabulary still reads `.ending` exactly as before."""
    __slots__ = ("ending", "reason")

    # `your_move.ended_because()`'s own precedence table (its docstring) split into the two
    # halves public #95's issue named: "an application ... reaches a terminal status" vs.
    # "an opportunity ... to passed/closed". `unrecorded` can arise from either half (a
    # submitted-but-terminal opp with nothing saying why, OR a closed req with no
    # application at all) — grouped with `opportunity-ended` because in both of
    # `ended_because()`'s `unrecorded` branches the OPPORTUNITY's own stage/status is what
    # triggered the check, never a specific application's own terminal status.
    _APPLICATION_TERMINAL_ENDINGS = frozenset({"rejected", "closed-silence", "withdrawn"})

    def __init__(self, ending):
        self.ending = ending
        self.reason = (PLAN_MOVED_ON if ending == PLAN_MOVED_ON       # 0.97.0 B7c3: a third reason, for a plan message whose step is no longer next (`PlanSteps`)
                       else "application-terminal" if ending in self._APPLICATION_TERMINAL_ENDINGS
                       else "opportunity-ended")


class PlanSteps(object):
    """The next step of every pursued role, read once, and only when an entry names a plan step. It is read by running `play_drafts.py --status --json` as a CHILD, as `run_summary.py` runs
    `--summary`: the plan path imports half the engine, and an import from here would grow the segmentation cycle (G6) back through `precondition`. `today` is TEST-ONLY (the date as YYYY-MM-DD);
    omitted, the child's own clock is used."""

    def __init__(self, root, today=None):
        self.root, self.today, self.steps = root, today, False

    def _read(self):
        script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "play_drafts.py")
        argv = [sys.executable, "-X", "utf8", script, "--status", "--json"] + (["--today", self.today] if self.today else [])
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=120, env=dict(os.environ, CLAUDESEARCH_ROOT=str(self.root)), encoding="utf-8")
            return {d["opp_id"]: d.get("step") for d in json.loads(r.stdout)} if r.returncode == 0 else None
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):      # a plan that cannot be read hides nothing: the entry keeps the state it had (`NOT CHECKED ...` is not JSON)
            return None

    def moved_on(self, body):
        """True when the entry body names plan steps and every one is no longer its role's computed next step: a role with no message to draft (no plan, a plan the person handles, a plan that ended,
        a role no longer pursued) has no next step, so its entry has moved on too. False for an entry that names none, and for a plan that cannot be read."""
        pairs = [] if is_closed(body or "") else _PLAY_SOURCE.findall(body or "")
        if not pairs:
            return False
        if self.steps is False:
            self.steps = self._read()
        return self.steps is not None and all(self.steps.get(opp) != step for opp, step in pairs)
