"""cmds: the work of `play_drafts.py` (jobsearch 0.97.0 B7c2; design-jobsearch-0.97.0.md 15.3 to 15.5, 15.11.4, 15.11.5; dev 1143).

    cmd_json     the sources the drafter is handed, as JSON, with the roles named instead of drafted and the states told (`dispatch_packet.py --drafts` reads it as a child)
    cmd_status   one line per pursued role for `/jobsearch:status`; `--json` is the session's own form, with the commands a person is never shown
    cmd_record   the `play-draft` event of every STAGED entry (from its `**Source:**` and `**Trigger:**` lines, never recomputed) and the told-mark of every state the person is about to read
    summary_lines  the run summary's lines about plans: what was drafted this run, what was named instead, what was told

Nothing the person reads here carries a step id, an opp id, a person id, a touch id, a token, a parameter, a play id, a mark or a script line (design 15.11.4): the person's lines are built from
`reach/play_phrases` and the stored NAMES. The session's form (`--status --json`) is the only place a command appears.

Capability module of `play_drafts.py`. Python 3.9+, standard library only."""

import json
import sys
from journaling.journal_file import read as read_journal
from planning import gather as G
from reach import play_phrases as ph
from recording import play_draft_event as ev
from recording.store_files import LockError, lock_is_held, release_lock, take_lock
from reach.play_draft import ENDED_STATES

NOT_CHECKED = "NOT CHECKED: next messages (%s)"


def _company(r):
    return r["role"].rpartition(" at ")[2]


def _line(r):
    """The person's line for a role named instead of drafted."""
    return ph.not_drafted_line(r["role"], r["phrase"], r["code"], name=r.get("name"), company=_company(r), cls=r.get("cls"), date=r.get("date"))


def _source(r):
    keys = ("opp_id", "step", "role", "plan_id", "play_id", "touch_type", "to", "person_id", "name", "phrase", "say", "route", "why", "trigger", "trigger_on", "trigger_person", "line", "channel")
    return dict({k: r.get(k) for k in keys}, kind="play", id="%s:%s" % (r["opp_id"], r["step"]), **{"with": r.get("with") or []})


def _named(r):
    return {"opp_id": r["opp_id"], "step": r.get("step"), "reason": r["code"], "line": _line(r), "command": r.get("command")}


def payload(root, today, owed=(), cap=G.CAP, only=None):
    """The JSON of `--json`: `sources`, `drafted`, `not_drafted` and `ended`. `PlanPathError` and `HandInRefused` propagate."""
    b = G.build(root, today, owed=owed, cap=cap, only=only)
    return {"today": today, "sources": [_source(r) for r in b["sources"]],
            "drafted": [{"opp_id": r["opp_id"], "step": r.get("step"), "title": r.get("title")} for r in b["drafted"]],
            "not_drafted": [_named(r) for r in b["not_drafted"]],
            "ended": [{"opp_id": r["opp_id"], "state": r["state"], "text": r["text"], "person_id": r.get("person_id"), "plan_id": r["plan_id"], "play_id": r["play_id"], "told": r["told"],
                       "due": r["due"], "trigger": (r["e"] or {}).get("kind"), "trigger_on": (r["e"] or {}).get("on")} for r in b["ended"]], "told": b["told"]}


def cmd_json(root, args, today):
    try:
        print(json.dumps(payload(root, today, args.owed, args.cap, args.only), indent=1))
    except G.HandInRefused as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 2
    except G.PlanPathError as e:
        print(NOT_CHECKED % e, file=sys.stderr)
        return 3
    return 0


def status_lines(root, today):
    """`/jobsearch:status`'s lines: one per pursued role (module docstring), and the why line under it when the role has one."""
    out = []
    for r in G.build(root, today, finish=False)["rows"]:
        out.append("%s · plan: %s (%s) · next: %s · %s" % (r["role"], r["approach"], r["choice_why"], r["next"], _state_text(r)))
        if r.get("why"):
            out.append("  %s" % r["why"])
    return out


def _state_text(r):
    if r["bucket"] == "not_drafted":
        return "NOT DRAFTED (%s)" % ph.NOT_DRAFTED[r["code"]].format(name=r.get("name") or "someone", company=_company(r), cls=r.get("cls") or "person", date=r.get("date") or "")
    if r["bucket"] == "source":
        return "due: not drafted yet"
    return r["label"]


def cmd_status(root, args, today):
    try:
        if args.json_out:
            b = G.build(root, today, finish=False)
            doc =[{"opp_id": r["opp_id"], "step": r.get("step"), "state": r["bucket"], "reason": r.get("code"), "command": r.get("command") or
                    ("dispatch_packet.py --drafts --source play:%s:%s" % (r["opp_id"], r["step"]) if r["bucket"] in ("source", "not_drafted") and r.get("step") else None)} for r in b["rows"]]
            print(json.dumps(doc, indent=1))
        else:
            print("\n".join(status_lines(root, today)) or "No role is being pursued.")
    except G.PlanPathError as e:
        print(NOT_CHECKED % e)
        return 0
    return 0


def _rows_to_write(W, b, today):
    """`(rows, notes)`: the `play-draft` rows of the staged entries (their `**Source:**` and `**Trigger:**` lines, never recomputed), then the told-marks of the due states; `notes` the
    `NOT RECORDED` lines of an entry that cannot be written (no plan on record, no trigger on the entry)."""
    out, notes = [], []
    opps = {o["id"]: o for o in W["ctx"].opps}
    for e in W["drafts"]:
        for i, (opp_id, step) in enumerate(e["pairs"]):
            o = opps.get(opp_id)
            plan = W["ctx"].plans_by_id.get((o or {}).get("plan_id")) or {}
            role = G._role(W, o) if o else "a role that is no longer on record"
            if o is None or not plan.get("play_id"):
                notes.append("NOT RECORDED: %s (the role has no plan on record)" % role)
            elif i >= len(e["triggers"]) or not e["to"]:
                notes.append("NOT RECORDED: %s (no trigger on the entry)" % role)
            else:
                kind, on = e["triggers"][i]
                who = (e.get("trigger_people") or [None] * (i + 1))[i]
                if str(who or "").startswith("!"):          # review 4 (11a nit): still covered, on the recipient fallback, so it never drafts twice; the person is not recorded
                    notes.append("NOT RECORDED: %s (the **Trigger:** line's person %r is not contact:<id>; the draft is recorded for its recipient)" % (role, who[1:]))
                    who = None
                out.append(ev.row(opp_id, plan["id"], plan["play_id"], step, e["to"], kind, on, today, who))
    for r in b["ended"]:
        if r["due"]:
            out.append(ev.row(r["opp_id"], r["plan_id"], r["play_id"], r["state"], r.get("person_id") or "unknown", r["e"]["kind"], r["e"]["on"], today, r["e"].get("person_id")))
    return out, notes


def cmd_record(root, args, today):
    """Write what was staged. Exit 0 when nothing was refused for a reason a person must read; the lines go to the session."""
    try:
        W = G.world(root, today)
        b = G.build(root, today, finish=False)
    except G.PlanPathError as e:
        print(NOT_CHECKED % e)
        return 0
    rows, notes = _rows_to_write(W, b, today)
    names = {o["id"]: G._role(W, o) for o in W["ctx"].opps}
    if args.already_locked:
        if not lock_is_held():
            print("REFUSED: --already-locked, but NOBODY holds the run lock. Nothing was written.")
            return 1
    else:
        try:
            take_lock("play_drafts.py --record", wait=10)
        except LockError as e:
            print("REFUSED: %s. Nothing was written." % e)
            return 1
    wrote = 0
    try:
        for rec in rows:
            status, line = ev.record(root, rec, already_locked=True)
            wrote += status == "wrote"
            if status == "refused":
                notes.append("NOT RECORDED: %s (%s)" % (names.get(rec["opp_id"], "a role"), line))
    finally:
        if not args.already_locked:
            release_lock()
    print("\n".join(notes + ["RECORDED: %d next-message event(s)" % wrote]))
    return 0


def cmd_summary(root, args, today):
    """`--summary`: print `summary_lines` for the run window `args.start_at`..`args.as_of`, one per line (a profile with no journal to read prints nothing)."""
    try:
        recs = read_journal(root)
    except Exception:                                                # noqa: BLE001 -- the summary says so in plain words (summary_lines names the unreadable plan path)
        recs = []
    print("\n".join(summary_lines(root, recs, args.start_at, args.as_of, today)))
    return 0


def summary_lines(root, recs, start_at, as_of, today):
    """The run summary's lines about plans (module docstring), `[]` when there is nothing to say. `recs` are the journal's rows, the window `start_at`..`as_of`."""
    if not root:
        return []                                                    # a summary replayed with no profile has no plan to read
    try:
        W = G.world(root, today)
        b = G.build(root, today, finish=False)
    except G.NoPin:
        return []                                                    # not migrated yet: there is no plan path to report on
    except Exception as e:                                           # noqa: BLE001 -- the run summary must never fail for the plan: it says so, in plain words
        return ["Next messages from your plans could not be worked out this run (%s); replies were drafted as usual." % (e if isinstance(e, G.PlanPathError) else "an unexpected error")]
    opps = {o["id"]: o for o in W["ctx"].opps}
    made = [r for r in recs if r.get("event") == "play-draft" and start_at <= str(r.get("at")) <= as_of and r.get("step") not in ENDED_STATES]
    out = []
    if made:
        out.append("NEXT MESSAGES: %d drafted from plans" % len(made))
        for r in made:
            o = opps.get(r["opp_id"])
            if o is not None:
                phr, why = G.describe(W, o, r["step"], r["trigger"], r["trigger_on"], r["person_id"])
                out.append("  %s: %s · %s" % (G._role(W, o), phr, why))
    for r in b["not_drafted"] + b["sources"]:
        out.append(_line(dict(r, code=r.get("code") or "not-staged")))
    for r in b["rows"]:                                              # said once: on the run whose window holds the day the silence closed
        if r.get("silence_on") and str(start_at)[:10] <= r["silence_on"] <= str(as_of)[:10]:
            out.append(ph.SILENCE_LINE.format(role=r["role"], name=r["silent_name"], n=r["silent_n"], phrase=r["phrase"]))
    for m in recs:                                                   # the told no-other-way-in line: said once, on the run that recorded it (the row is gone after the mark)
        if m.get("event") == "play-draft" and m.get("step") == "no-alternative" and start_at <= str(m.get("at")) <= as_of and m.get("opp_id") in opps:
            out.append(ph.ended_text("no-alternative", G._name(W, m["person_id"]), G._role(W, opps[m["opp_id"]])))
    for r in b["ended"]:
        if r.get("state") == "no-alternative":
            continue
        mark = next((m for m in reversed(recs) if m.get("event") == "play-draft" and m.get("opp_id") == r["opp_id"]), None)
        if mark and mark.get("step") == r["state"] and start_at <= str(mark.get("at")) <= as_of:
            out.append(r["text"])
    return out
