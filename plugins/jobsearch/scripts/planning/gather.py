"""gather: which pursued roles are due a message, and which are drafted, named or told (jobsearch 0.97.0 B7c2; design-jobsearch-0.97.0.md 15.2 to 15.5, 15.11; dev 1143).

`build(root, today, owed, cap, only)` reads the stores through the play engine (`plays.Context`, `plays.next_step`, reached through `recording/common._plays_mod()`: nothing imports an
entry point), the journal (the floor, the marks, the person's own plan changes) and `outreach/drafts.md` (`planning/staged.py`), and asks `reach/play_draft.py` the pure questions. It
returns ONE answer in which every pursued role is in exactly one bucket, so nothing is dropped for being unplaceable (PL5):

    sources       due, a recipient named, no open draft: handed to the drafter (at most `cap`)
    drafted       an open entry of `outreach/drafts.md` already answers its next step
    not_drafted   due, and named instead of drafted, with its reason (`reach/play_phrases.NOT_DRAFTED`) and the command the SESSION runs (never printed to the person)
    ended         the plan has nothing to draft and says why (`play_phrases.ENDED`); `told` is True once its told-mark exists
    rows          one line of state per pursued role, for `/jobsearch:status`

`staged_lines(root, today)` is the dashboard's own read (B7c3): for each open staged entry that answers a plan step, the words the Messages section prints.

A failure of the plan path (a store, the journal, the pin, `warm_path.py`) is `PlanPathError`: the caller degrades only the play sources (15.11.5). `only="<opp id>:<step id>"` is the
hand-in: it computes that role alone, refuses (`HandInRefused`) unless the step is the role's computed next step, and bypasses only the due test and the floor (trigger `asked`).

Capability module of `play_drafts.py`. Python 3.9+, standard library only."""

import json
import os
import subprocess
import sys
from choosing.run import pursued
from journaling.journal_file import read as read_journal
from journaling.pins import MESSAGING_PIN, earliest_pin_at
from planning import staged
from pursuits import choose_play
from reach import play_draft as pd, play_phrases as ph, standing_rows
from reach.follow_stop import ordinary
from reach.recipients import PATH_TYPE_CLASS
from recording.common import _plays_mod
from recording.play_draft_event import mark_of
from recording.profile_paths import ENGINE_SCRIPTS
from validation.vocab import SUBMITTED_APP_STATUS

LIVE_APP_STATUS = SUBMITTED_APP_STATUS - {"rejected", "closed"}     # an application still being considered: a rejected, closed or withdrawn one drafts nothing more (review 3 item 1)

CAP = 10                      # `reach/draft_sources.MAX_REPLIES`: one dispatch carries at most ten messages


class PlanPathError(Exception):
    """A store, the journal, the pin or a child the plan path needs could not be read. The play sources degrade; nothing else does."""


class NoPin(PlanPathError):
    """The profile has not been migrated to 0.97.0, so it has no floor and no plan path yet. The run summary says nothing for it (there is nothing to report); the packet still says NOT CHECKED."""


class HandInRefused(ValueError):
    """A handed-in `play:<opp id>:<step id>` that is not the role's computed next step, or whose role is not one the plan drafts for."""


def world(root, today):
    """The stores, the journal and the drafts file, read once. `PlanPathError` for anything unreadable, and for a profile with no 0.97.0 pin (it has no floor)."""
    try:
        plays = _plays_mod()
        ctx, recs = plays.Context(root), read_journal(root)
    except Exception as e:                                           # noqa: BLE001 -- a store that cannot be read is said, never read as nothing
        raise PlanPathError("%s: %s" % (type(e).__name__, str(e)[:120]))
    pin = earliest_pin_at(recs, MESSAGING_PIN)
    if pin is None:
        raise NoPin("the profile has no 0.97.0 pin yet")
    found, readable = staged.entries(root)
    if not readable:
        raise PlanPathError("outreach/drafts.md could not be read")
    return {"root": root, "today": today, "plays": plays, "ctx": ctx, "recs": recs, "floor": pin[:10], "drafts": found}


def warm_actions(root, today):
    """`warm_path.py --json` as a child (read-only; it reaches `plays.py` by import, so it is never imported here). `PlanPathError` when it fails."""
    argv = [sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, "warm_path.py"), "--json", "--today", today]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, env=dict(os.environ, CLAUDESEARCH_ROOT=str(root)), timeout=180, encoding="utf-8")
        if r.returncode:
            raise PlanPathError("the warm-path route could not be derived (exit %d)" % r.returncode)
        return json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        raise PlanPathError("the warm-path route could not be derived (%s)" % type(e).__name__)


def route_of(actions, opp_id, person_id):
    """The route `warm_path.py` names for this person on this role, as a phrase for the drafter; `direct` when none does."""
    for a in actions:
        if opp_id in a.get("opp_ids", ()) and a.get("person_id") == person_id:
            return "%s%s for roles %s" % (a["kind"], " via %s" % a["via"] if a.get("via") else "", ", ".join(a["opp_ids"]))
    return "direct (no warm route names this person)"


def _person(W, pid):
    g = W["ctx"].graph
    try:
        row = g.resolve_person(pid)
    except Exception:                                                # noqa: BLE001 -- a merge cycle: the id as stored
        row = None
    return row if row and row.get("status") != "merged" else None


def _name(W, pid):
    p = _person(W, pid) or next((p for p in W["ctx"].people if p.get("id") == pid), None)
    return (p or {}).get("name") or "someone"


def _role(W, o):
    c = next((c for c in W["ctx"].graph.stores["companies"] if c.get("id") == o.get("company_id")), None)
    return "%s at %s" % (o.get("title") or "the role", (c or {}).get("name") or "the company")


def candidates(W, o, cls):
    """The person ids on role `o` in class `cls`: unmerged, and for an insider or a decider a CURRENT employee of the company (ADR-041)."""
    out = []
    for inv in W["ctx"].involvements_by_opp.get(o["id"], ()):
        p = _person(W, inv.get("person_id")) if PATH_TYPE_CLASS.get(inv.get("path_type")) == cls else None
        if p and (cls in ("side-contact", "recruiter") or standing_rows.is_current(p, o.get("company_id"), W["today"])):
            out.append(p["id"])
    return out


def _inbound_on(W, pid):
    days = [str(m.get("sent_on") or "")[:10] for m in W["ctx"].graph.messages_for_person(pid) if m.get("direction") == "inbound"]
    return max(days) if days else None


def _days(W, o, play, name):
    return W["plays"]._resolve_param_days(play, name, o, W["ctx"], W["today"])


def clocks_for(W, o, play, step):
    """The `clock` events of the windows `step`'s own gates read that have closed (design 15.11 row 1.7): a `silent:` window, a `referral-resolved` window and a `search-resolved` window."""
    P, ctx, today, out = W["plays"], W["ctx"], W["today"], []
    for tok in step.get("when") or []:
        neg, name, args = P.parse_token(tok)
        if neg or name not in pd.CLOCK_TOKENS or pd.TOKEN_CLASS[name] != "event":
            continue
        if name == "silent":
            m = P._matching_touches(o["id"], args[0], play, ctx, today)
            if m and not m[-1].get("responded_on"):
                n = _days(W, o, play, args[1])
                out.append(pd.event("clock", P._add_days(m[-1].get("date"), n), m[-1].get("person_id"), n=n, window="silence"))
        elif name == "referral-resolved":
            resolved, close, why = P._referral_resolved(o, args[0], args[1], play, ctx, today)
            if resolved and close and why.startswith("silent:"):
                ask = P._matching_touches(o["id"], "reach-insider", play, ctx, today)
                out.append(pd.event("clock", close, ask[-1].get("person_id") if ask else None, n=_days(W, o, play, args[0]), window="silence"))
            elif resolved and close:
                out.append(pd.event("clock", close, cls="insider", n=_days(W, o, play, args[1]), window="search"))
        elif not P.class_known(o["id"], args[0], ctx) and not [a for a in ctx.apps_by_opp.get(o["id"], ()) if a.get("status") in SUBMITTED_APP_STATUS]:
            resolved, close, _why = P._search(o, args[0], args[1], play, ctx, today)
            if resolved and close:
                out.append(pd.event("clock", close, cls=args[0], n=_days(W, o, play, args[1]), window="search"))
    return out


def _plan_touch(W, o, play):
    """The newest sent message of the plan (its `play_step` names a touch step of the play), or None."""
    steps = {s["id"] for s in play.get("steps") or [] if (s.get("do") or {}).get("kind") == "touch"}
    sent = [t for t in ordinary(W["ctx"].touches_by_opp.get(o["id"], ())) if t.get("status") == "sent" and t.get("play_step") in steps and str(t.get("date") or "")[:10] <= W["today"]]
    return max(sent, key=lambda t: (str(t.get("date")), str(t.get("id"))), default=None)


def _events(W, o, play, step_id, floor):
    """The events of role `o` from `floor` to today, the clocks being those the gates of step `step_id` read (none for None)."""
    ctx = W["ctx"]
    apps = [a for a in ctx.apps_by_opp.get(o["id"], ()) if a.get("status") in LIVE_APP_STATUS and a.get("date") and not choose_play.contract_role(o.get("engagement_type"))]
    # review 3 item 1: only a live application drafts; a contract role's never does (owner ruling 2026-12-08)
    replans = [str(r["at"])[:10] for r in W["recs"] if r.get("event") == "play-chosen" and r.get("opp_id") == o["id"] and r.get("by") == "person"]
    step = next((s for s in (play or {}).get("steps") or [] if s.get("id") == step_id), None)
    clocks = clocks_for(W, o, play, step) if step else []
    return pd.events_of(o, ordinary(ctx.touches_by_opp.get(o["id"], ())), apps, clocks, replans, W["today"], floor)


def _event_name(W, o, e):
    if e.get("person_id"):
        return _name(W, e["person_id"])
    ids = candidates(W, o, e["cls"]) if e.get("cls") else []
    return _name(W, ids[0]) if ids else "someone"


def _choice_why(W, o):
    """`(approach phrase, why the approach was chosen)`: the closed words of `pursuits/choose_play`, from the role's newest `play-chosen` event."""
    plan = W["ctx"].plans_by_id.get(o.get("plan_id")) or {}
    ev = [r for r in W["recs"] if r.get("event") == "play-chosen" and r.get("opp_id") == o["id"]]
    pick = ev[-1] if ev else {}
    play_id = plan.get("play_id") or pick.get("play_id")
    who = _name(W, pick["person_id"]) if pick.get("person_id") else "someone"
    why = choose_play.CHOICE_WHY.get(pick.get("rule"), "").format(name=who, engagement=o.get("engagement_type") or "")
    return choose_play.APPROACH.get(play_id, "an approach of your own"), why


def describe(W, o, step, trigger, on, person_id):
    """`(step phrase, why line)` of a message drafted for `trigger` on `on`, from the stores as they stand (the run summary prints them after the event was recorded)."""
    plan = W["ctx"].plans_by_id.get(o.get("plan_id")) or {}
    play = W["ctx"].plays_by_id.get(plan.get("play_id")) or {}
    do = next((s.get("do") or {} for s in play.get("steps") or [] if s.get("id") == step), {})
    phr = ph.phrase(step, do.get("touch_type"), do.get("to"), _name(W, person_id))
    e = next((e for e in _events(W, o, play, step, W["floor"]) if e["kind"] == trigger and e["on"] == on), None) or pd.event(trigger, on)
    return phr, pd.why_line(e, _role(W, o), phr, _event_name(W, o, e), ph.CLASS_WORD.get(e.get("cls")))


def staged_lines(root, today):
    """`({title: [(name, role, phrase, why)]}, notes)`: what the Messages section prints for every OPEN entry of `outreach/drafts.md` that answers a plan step (design 15.4): who it goes to, the
    role, the step phrase and the why line, one tuple per `**Source:**` line, all from `describe`. Read-only, and never an id, a token or a script line. An entry it cannot describe (the plan path
    unreadable, a role no longer on record, no `**Trigger:**` line) is left OUT and named in `notes`, so the page lists it as a plain reply: a draft is never hidden for a plan it cannot read."""
    found, readable = staged.entries(root)
    mine = [e for e in found if e["open"]] if readable else []
    if not mine:
        return {}, []
    try:
        W = world(root, today)
    except NoPin:
        return {}, []
    except PlanPathError as e:
        return {}, ["next messages could not be described (%s); the drafts are listed as replies" % e]
    opps, out, notes = {o["id"]: o for o in W["ctx"].opps}, {}, []
    for e in mine:
        try:
            if len(e["triggers"]) != len(e["pairs"]) or not e["to"] or any(opp not in opps for opp, _step in e["pairs"]):
                raise ValueError("an entry the plan cannot place")
            out.setdefault(e["title"], [(_name(W, e["to"]), _role(W, opps[opp]), *describe(W, opps[opp], step, kind, on, e["to"]))
                                        for (opp, step), (kind, on) in zip(e["pairs"], e["triggers"])])
        except Exception as x:                                       # noqa: BLE001 -- said in `notes`; the entry is then a plain reply, never hidden
            notes.append("next messages: %r could not be described (%s)" % (e["title"], str(x)[:80]))
    return out, notes


def _wait_text(W, o, ns, touch):
    """`waiting until <date> <WAIT_WHY>`, from the KIND of what the plan waits for, never the engine's string."""
    why = str(ns.get("why") or "")
    name = _name(W, touch["person_id"]) if touch and touch.get("person_id") else "them"
    kind = "referral" if why.startswith(("silent:reach-insider", "response window")) else "silence" if why.startswith("silent:") else "search" if "search window" in why else "other"
    cls = next((w for k, w in ph.RESEARCH_PHRASE.items() if k.split("-")[0] in why), "someone").replace("looking for ", "")
    return "waiting until %s %s" % (ns.get("until"), ph.WAIT_WHY[kind].format(name=name, cls=cls))


def _actions(W):
    """`warm_path.py --json`, read once per run and only when a step needs it (a tie between candidates, or a source's route)."""
    if "actions" not in W:
        W["actions"] = warm_actions(W["root"], W["today"])
    return W["actions"]


def _warm_person(W, opp_id):
    return next((a.get("person_id") for a in _actions(W) if opp_id in a.get("opp_ids", ())), None)


def _row(W, o, mark, owed, hand_in=False):
    """One pursued role's answer (module docstring). `bucket` is `source`, `drafted`, `not_drafted`, `ended`, `waiting`, `manual` or `goal`."""
    ctx, today, P = W["ctx"], W["today"], W["plays"]
    plan = ctx.plans_by_id.get(o.get("plan_id"))
    play = ctx.plays_by_id.get((plan or {}).get("play_id"))
    row = {"opp_id": o["id"], "role": _role(W, o), "plan_id": (plan or {}).get("id"), "play_id": (plan or {}).get("play_id"), "bucket": "waiting", "label": "waiting for something to happen",
           "next": "nothing yet", "phrase": "the next message", "e": None}
    row["approach"], row["choice_why"] = _choice_why(W, o)
    try:
        ns = P.next_step(plan, play, o, ctx, today).as_dict()
    except Exception as e:                                           # noqa: BLE001 -- an unreadable plan is named, never silent
        ns = {"kind": "stalled", "why": str(e)[:80], "detail": None, "cause": "error"}
    g = pd.gate(o, plan, ns)
    if g == "noplan":
        return dict(row, bucket="not_drafted", code="no-plan", command="play_choice.py --apply --opp %s" % o["id"], next="the next message", label="NOT DRAFTED (no plan chosen yet)")
    if g in ("manual", "goal", "closed"):
        return dict(row, bucket="manual" if g == "manual" else "goal", label="you handle each message yourself" if g == "manual" else "goal reached",
                    next="nothing: it is yours" if g == "manual" else "nothing: the goal is reached")
    alt = _alternative(W, o, play, row, owed)
    if alt is not None and hand_in and alt.get("state") == "no-alternative":   # review 4 (item 8): "draft it" always drafts: the plan's next step, and the one told line
        row["no_route"] = alt["text"]
    elif alt is not None:
        return alt
    touch = _plan_touch(W, o, play)
    if g in ("work", "idle"):
        state = pd.state(ns, touch, today)
        if state:
            e = pd.newest(_events(W, o, play, None, W["floor"]))
            name = _name(W, touch["person_id"]) if touch.get("person_id") else "someone"
            told = bool(mark and mark.get("step") == state and e and mark.get("trigger_on", "") >= e["on"])
            text = ph.ended_text(state, name, row["role"], touch.get("play_step"), followup=str(touch.get("play_step") or "").startswith("chase"))
            return dict(row, bucket="ended", state=state, told=told, e=e, due=bool(e and not told), person_id=touch.get("person_id"), name=name, text=text, label=text, next="nothing more is planned")
        if g == "work":
            do = ns["detail"] or {}
            return dict(row, next=ph.RESEARCH_PHRASE.get(do.get("find"), ph.STEP_PHRASE["apply"]) if do.get("kind") == "research" else ph.STEP_PHRASE["apply"])
        if ns["kind"] == "stalled" and ns.get("cause") == "exhausted":       # dev 1165 (public 346): every step ran; nothing is planned, nothing to "draft it"
            return _exhausted(W, o, play, mark, touch, row)
        if ns["kind"] == "stalled":
            return dict(row, bucket="not_drafted", code="unreadable", command="play_drafts.py --status --json", next="the next message", label="NOT DRAFTED (the plan could not be read)")
        if ns["kind"] == "waiting":
            return dict(row, label=_wait_text(W, o, ns, touch), next="waiting for a date")
        return row
    return _touch_row(W, o, play, ns, mark, owed, row, hand_in)


def _exhausted(W, o, play, mark, touch, row):
    """dev 1165 (public 346): a plan whose every step has run, with no clock pending, and no ended state of its own (`pd.state`). With no message sent on the plan it is the ended
    state `plan-exhausted`, told once like the others; with a message still inside its quiet window (`pd.QUIET_DAYS`) it waits, and `ended-silent` follows. Never `not_drafted`:
    "draft it" would draft a message the plan never called for."""
    if touch is not None:
        name = _name(W, touch["person_id"]) if touch.get("person_id") else "someone"
        return dict(row, label=ph.WAITING["exhausted"].format(name=name), next="nothing more is planned")
    e = pd.newest(_events(W, o, play, None, W["floor"]))
    told = bool(mark and mark.get("step") == "plan-exhausted" and e and mark.get("trigger_on", "") >= e["on"])
    text = ph.ended_text("plan-exhausted", None, row["role"])
    return dict(row, bucket="ended", state="plan-exhausted", told=told, e=e, due=bool(e and not told), person_id=None, name=None, text=text, label=text, next="nothing more is planned")


def _touch_row(W, o, play, ns, mark, owed, row, hand_in):
    """The row of a role whose next step is a message: drafted, waiting for an event, or due (a source, or named instead of drafted)."""
    ctx, today = W["ctx"], W["today"]
    step, do = ns["step"], ns["detail"] or {}
    cls, cands = do.get("to"), candidates(W, o, do.get("to"))
    pid = pd.recipient(cands, _warm_person(W, o["id"]) if len(set(cands)) > 1 else None, {p: _inbound_on(W, p) for p in cands})
    name = _name(W, pid) if pid else "someone"
    phr = ph.phrase(step, do.get("touch_type"), cls, name)
    row.update(step=step, phrase=phr, next=phr, to=cls, touch_type=do.get("touch_type"), person_id=pid, name=name, line="play:%s:%s" % (o["id"], step))
    own = staged.open_steps(W["drafts"], o["id"])
    if step in own:
        return dict(row, bucket="drafted", title=own[step], label="draft staged (drafts.md, %s)" % own[step])
    evs = [] if hand_in else _events(W, o, play, step, W["floor"])
    e = pd.event("asked", today) if hand_in else pd.pick(pd.drafting(evs, _applied(W, o)), [r for r in W["recs"] if r.get("event") == "play-draft" and r.get("opp_id") == o["id"]])
    if not hand_in and not pd.due(e, mark, step):
        if mark and mark.get("step") == step:
            return dict(row, label="drafted %s, not sent" % str(mark["at"])[:10])
        return dict(row, **_waiting(W, o, evs))
    row.update(e=e, trigger=e["kind"], trigger_on=e["on"], trigger_person=e.get("person_id"), why=pd.why_line(e, row["role"], phr, _event_name(W, o, e), ph.CLASS_WORD.get(e.get("cls"))))
    if pid is None:
        return dict(row, bucket="not_drafted", code="no-current", cls=ph.CLASS_WORD.get(cls, cls), command=None)
    went = [t for t in ordinary(ctx.touches_by_opp.get(o["id"], ())) if mark and mark.get("step") == step and t.get("status") == "sent" and t.get("person_id") == pid
            and str(t.get("date") or "")[:10] >= str(mark["at"])[:10]]
    if went:
        return dict(row, bucket="not_drafted", code="went-out", date=str(went[-1]["date"])[:10], command="record.py set %s play_step %s" % (went[-1].get("id"), step))
    if pid in owed:
        return dict(row, bucket="not_drafted", code="reply-first", command=None)
    return dict(row, bucket="source")


def _other_way(W, o, play, t):
    """`(step, class, person id, channel, say, touch_type)` of the alternative path from the silent touch `t`, or None: another contact on the role (`pd.ALT_CLASSES`, current employees
    for an insider or a decider; ties as `pd.recipient`), on the play's own touch step for that class when it has one; else the same person on the other channel."""
    steps = [s for s in play.get("steps") or [] if (s.get("do") or {}).get("kind") == "touch"]
    others = [(p, cls) for cls in pd.ALT_CLASSES for p in candidates(W, o, cls) if p != t.get("person_id")]
    if others:
        ids = sorted({p for p, _c in others})
        to = pd.recipient(ids, _warm_person(W, o["id"]) if len(ids) > 1 else None, {p: _inbound_on(W, p) for p in ids})
        cls = next(c for p, c in others if p == to)
        step = next((s for s in steps if s["do"].get("to") == cls and s["id"] != t.get("play_step")), None)
        return (step["id"] if step else "alternative", cls, to, None, pd.ALT_SAY[cls], step["do"].get("touch_type") if step else "first-touch")
    channel = pd.other_channel(t.get("medium"), _person(W, t.get("person_id")))
    if channel is None:
        return None
    own = next((s for s in steps if s["id"] == t.get("play_step")), {})
    say = [e if isinstance(e, str) else e.get("content") for e in own.get("say") or [] if isinstance(e, str)]
    return (t["play_step"], (own.get("do") or {}).get("to"), t["person_id"], channel, say, t.get("touch_type") or "first-touch")


def _alternative(W, o, play, row, owed):
    """The row of a role whose APPLICATION'S MESSAGE went unanswered for `pd.ALT_WEEKDAYS` weekdays (`reach/play_draft` THE ALTERNATIVE PATH), or None: a source to another contact or
    channel, `drafted` once its entry is staged, `not_drafted` while a reply to that person goes first, or the told state `no-alternative` when there is no other way in."""
    ctx, today = W["ctx"], W["today"]
    marks = [r for r in W["recs"] if r.get("event") == "play-draft" and r.get("opp_id") == o["id"]]
    found = pd.app_message(marks, ordinary(ctx.touches_by_opp.get(o["id"], ())))
    if found is None or not play or not _applied(W, o):
        return None
    t = found[1]
    pid = t["person_id"]
    day = pd.alternative_due(marks, t, pd.answered(t, *_answers(W, t)), today)
    if day is None:
        return None
    e, silent = pd.event("alternative", day, pid, n=pd.ALT_WEEKDAYS), _name(W, pid)
    pick = _other_way(W, o, play, t)
    if pick is None:
        text = ph.ended_text("no-alternative", silent, row["role"])
        return dict(row, bucket="ended", state="no-alternative", told=False, e=e, due=True, person_id=pid, name=silent, text=text, label=text, next="nothing more is planned")
    step, cls, to, channel, say, touch_type = pick
    name = _name(W, to)
    phr = ph.alt_phrase(step, touch_type, cls, name, channel)
    row.update(step=step, phrase=phr, next=phr, to=cls, touch_type=touch_type, person_id=to, name=name, line="play:%s:%s" % (o["id"], step), alt_say=say, channel=channel)
    own = staged.open_steps(W["drafts"], o["id"])
    if step in own:
        return dict(row, bucket="drafted", title=own[step], label="draft staged (drafts.md, %s)" % own[step])
    row.update(e=e, trigger="alternative", trigger_on=day, why=pd.why_line(e, row["role"], phr, silent))
    if to in owed:
        return dict(row, bucket="not_drafted", code="reply-first", command=None)
    return dict(row, bucket="source")


def _answers(W, t):
    """`(replies, acceptances)`: the days the person of touch `t` answered (review 4 C, D; owner: an email reply from the person counts). An email only as an INBOUND message from them,
    which `pd.answered` takes on or after the day `t` was sent; a LinkedIn answer only from the sweep's own rows, its `REPLIED` probe (`by` linkedin-runner) or a `linkedin-accepted` row.
    brief.py's `thread:` probe comes from a `(from:X OR to:X)` query, so it cannot tell the person's reply from the candidate's own mail, and never counts. Every id is resolved
    through merges first: the touch may carry an id merged since, the sweep writes the survivor's."""
    who = lambda raw: (_person(W, raw) or {}).get("id") or raw      # noqa: E731
    pid = who(t["person_id"])
    mail = [str(m.get("sent_on") or "")[:10] for m in W["ctx"].graph.messages_for_person(pid) if m.get("direction") == "inbound"]
    sweep = [str(r["result"])[len("thread:"):][:10] for r in W["recs"] if r.get("event") == "probe" and r.get("by") == "linkedin-runner" and r.get("medium") == "linkedin"
             and str(r.get("result") or "").startswith("thread:") and who(str(r.get("subject") or "")[len("contact:"):]) == pid]
    return mail + sweep, [str(r.get("on")) for r in W["recs"] if r.get("event") == "linkedin-accepted" and who(r.get("person_id")) == pid]


def _applied(W, o):
    """Whether role `o` has a LIVE application (`LIVE_APP_STATUS`): a find drafts only then (`reach/play_draft.drafting`), and so does the alternative path. A rejected, closed or withdrawn
    application drafts nothing (review 3 item 1); a passed or expired role is never pursued (`choosing.run.pursued`). A CONTRACT role (`choose_play.contract_role`) never has one:
    first contact with an agency or client is not applying, so neither a find nor the alternative path drafts for it, only an answer or "draft it" (owner ruling 2026-12-08)."""
    return not choose_play.contract_role(o.get("engagement_type")) and any(a.get("status") in LIVE_APP_STATUS for a in W["ctx"].apps_by_opp.get(o["id"], ()))


def _waiting(W, o, evs):
    """The label of a message step that is not due: after a closed silence window, who has not answered and that nothing is drafted on a silence (`silence_on` the day it closed, for the
    run summary's one line); else that it is drafted on an application or an answer. Never a NOT DRAFTED line: nothing was due (owner ruling 2026-12-08)."""
    quiet = [e for e in evs if e["kind"] == "clock" and e.get("window") == "silence"]
    if not quiet:
        return {"label": ph.WAITING["contract" if choose_play.contract_role(o.get("engagement_type")) else "event"]}
    e = max(quiet, key=lambda e: e["on"])
    name = _event_name(W, o, e)
    return {"label": ph.WAITING["silence"].format(name=name, n=e.get("n") or ""), "silence_on": e["on"], "silent_name": name, "silent_n": e.get("n") or ""}


def _refusal(row, want):
    """Why a handed-in step is not a message the plan can draft now (for the session: it names the step)."""
    if row["bucket"] == "source":
        return "the role's next message is %s, not %s" % (row.get("step"), want)
    if row["bucket"] == "not_drafted" and row.get("code") == "reply-first":          # the same sentence the person was shown (dev #1143, second review item 3)
        return ph.not_drafted_line(row["role"], row["phrase"], "reply-first", name=row.get("name"))
    return "%s: %s" % (row["role"], {"drafted": "a draft for it is already staged (%s)" % row.get("title"), "not_drafted": "it cannot be drafted now (%s)" % row.get("code"),
                                    "ended": "its plan has nothing to draft", "manual": "that role is yours to handle", "goal": "that role needs no message"}
                      .get(row["bucket"], "its next step is not a message"))


def build(root, today, owed=(), cap=CAP, only=None, finish=True):
    """The one answer (module docstring). `owed` are the person ids who wrote and are owed a reply this run (their reply goes first); `cap` how many sources the dispatch has room for;
    `only` is `<opp id>:<step id>`, the hand-in; `finish` False skips the drafter's `say` and `route` (a status line and a summary need only the buckets, and `warm_path.py` is not
    run for them). `PlanPathError` and `HandInRefused` propagate."""
    W = world(root, today)
    todo = [o for o in sorted(W["ctx"].opps, key=lambda o: str(o.get("id"))) if pursued(o)]
    if only:
        opp_id, _sep, want = only.partition(":")
        todo = [o for o in todo if o["id"] == opp_id]
        if not todo:
            raise HandInRefused("%s is not a pursued role the plan drafts for" % opp_id)
    rows = [_row(W, o, mark_of(W["recs"], o["id"]), set(owed), hand_in=bool(only)) for o in todo]
    if only and (rows[0]["bucket"] != "source" or (rows[0].get("step") != want and rows[0].get("trigger") != "alternative" and not rows[0].get("no_route"))):   # review 3/4 item 8
        raise HandInRefused(_refusal(rows[0], want))
    live = sorted((r for r in rows if r["bucket"] == "source"), key=lambda r: (r["e"]["on"], r["opp_id"]))
    for r in live[cap:]:
        r.update(bucket="not_drafted", code="over-cap", command=None)
    if finish:
        _finish(W, live[:cap], {o["id"]: o for o in todo})
    return {"rows": rows, "sources": [r for r in rows if r["bucket"] == "source"], "drafted": [r for r in rows if r["bucket"] == "drafted"],
            "not_drafted": [r for r in rows if r["bucket"] == "not_drafted"], "ended": [r for r in rows if r["bucket"] == "ended"],
            "told": [r["no_route"] for r in rows if r.get("no_route")]}                    # review 4 (item 8): the one line of a hand-in that found no other route


def _finish(W, sources, by_id):
    """Fill each source's `say` and `route`, and the hand to the same person (dedupe 4), once the cap has chosen them. A step whose `say` cannot be read is named, not dropped."""
    if not sources:
        return
    P = W["plays"]
    for r in sources:
        o = by_id[r["opp_id"]]
        plan = W["ctx"].plans_by_id.get(o.get("plan_id"))
        if r.get("alt_say") is not None:                             # the alternative path's message: its own words, never the plan's next step
            r.update(say=r["alt_say"], route=route_of(_actions(W), o["id"], r["person_id"]))
            continue
        try:
            brief = P.compose_brief(W["root"], o["id"], plan, W["ctx"].plays_by_id.get(plan["play_id"]), W["ctx"], W["today"])
            if brief.get("error"):
                raise P.PlayError(brief["error"])
        except P.PlayError:
            r.update(bucket="not_drafted", code="unreadable", command="play_drafts.py --status --json")
            continue
        r.update(say=brief.get("say") or [], route=route_of(_actions(W), o["id"], r["person_id"]))
    left = [r for r in sources if r["bucket"] == "source"]
    for r in left:
        r["with"] = [x["line"] for x in left if x is not r and x["person_id"] == r["person_id"]]
