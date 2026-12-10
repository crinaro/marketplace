"""play_draft: when a pursued role's NEXT MESSAGE is due, and what it says (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.2, 15.3, 15.11 rows 1.7, 2.6, 2.7, 2.9; dev 1143).

PURE: it reads no store and imports no entry point. `planning/gather.py` reads the stores and the play engine and hands this module plain rows; a test plants any role without a profile.

THE RULE. A message is drafted only for something that HAPPENED. The events of a role are a closed list (`EVENT_KINDS`), each a dated stored row: the person's decision to pursue it, a message sent, a
reply, a decline, an application, a research find (or none), a clock (a window the role's next step reads has closed), the person changing the plan in chat, and the person asking for it. Only the
DRAFT TRIGGERS draft (owner ruling 2026-12-08, dev #1143 item 7): an inbound answer (a reply, a referral decline), an application completed, and a find only when the role has a submitted
application (it supplies the contact for that application's outreach); `asked` is the person's own "draft it", an instruction, not a trigger. A silence (`clock`), a send, a lone find, a plan
change and the decision to pursue never draft: the plan still tracks them and moves its path, and the person is told it waits (`planning/gather.py`). The newest drafting event on or after the
FLOOR (the day of the 0.97.0 pin) and not after today is `e*` (`drafting`); ties go to the earlier kind of the list. A role is DUE when the plan's next step is a message, `e*` exists and one of
`due`'s three cases holds (no mark; `e*` after the mark's `trigger_on`; the same day with a different step). A standing fact (an insider known, a stage) is never an event, so a role waiting on
standing facts is never re-drafted: that is what keeps the retired timetable retired. `TOKEN_CLASS` says which of the 18 tokens of `plays.TOKEN_ARITY` is which (a test holds the two keys equal).

THE ALTERNATIVE PATH (owner ruling 2026-12-08). The APPLICATION'S MESSAGE is the first message of the role drafted for an application or a find (`app_message`: its mark's trigger is
`applied` or `found`, and the sent touch of the same step and person). When it has had no answer in `ALT_WEEKDAYS` weekdays (`add_weekdays`: Monday to Friday counted, so a Friday's
message is due the next Friday), the plan switches ONCE to another way in: a different contact on the role, else the same person on the other channel (`other_channel`), never a chase of
the same person on the same channel. An answer is a reply, a decline, a recorded outcome, an inbound message from the person, or a LinkedIn acceptance (`answered`). Once a mark with the
trigger `alternative` exists for the role, it never switches again (`alternative_due`); with no other way in, the person is told once (`no-alternative`) and nothing is drafted.

THE STATE. When the next step is not a message and the newest message of the plan was answered, declined or went unanswered, `state` names what the person is told (`ended` rows,
`reach/play_phrases.ENDED`), once: the told-mark is a `play-draft` event whose `step` is the state.

Python 3.9+, standard library only."""

import datetime
import re

QUIET_DAYS = 7           # OURS: a message with no answer, and no follow-up left in the plan, is told as `ended-silent` once it is a week old (the shipped windows are five and seven days)
EVENT_KINDS = ("pursue", "sent", "reply", "declined", "applied", "found", "none-found", "clock", "replanned", "alternative", "asked")      # the order is the tie-break: the earlier kind wins
DRAFT_TRIGGERS = ("reply", "declined", "applied", "found")   # owner ruling 2026-12-08: `pursue` left out (one entry to add back if the owner wants the referral ask drafted on the decision)
ENDED_STATES = ("answered", "answer-unclear", "role-not-open", "ended-declined", "ended-silent", "no-alternative", "plan-exhausted")                         # held equal to row_shapes.PLAY_DRAFT_ENDED by a test
ALT_WEEKDAYS = 5         # owner ruling 2026-12-08: "a trigger within 5 weekdays", once per application
APP_TRIGGERS = ("applied", "found")                  # the marks of an application's message
ANSWERED_OUTCOMES = ("replied", "declined", "meeting-booked", "accepted")                                              # a touch outcome that is an answer (`accepted`: a LinkedIn connection)
ALT_CLASSES = ("recruiter", "insider", "decider", "side-contact")                                                    # the classes another contact is looked for in, in this order
ALT_SAY = {"insider": ["referral-ask"], "recruiter": ["fit", "ask-conversation"], "decider": ["fit", "ask-conversation"], "side-contact": ["ask-open", "ask-who"]}
CLOCK_TOKENS = ("silent", "referral-resolved", "search-resolved")                                                         # the event tokens whose window can close on a day no row carries
TOKEN_CLASS = {"application-submitted": "event", "insider-known": "standing", "recruiter-known": "standing", "decider-known": "standing", "has-referral": "event",
               "referral-declined": "event", "done": "event", "replied": "event", "silent": "event", "role-open": "event", "pitch-ready": "event", "referral-resolved": "event",
               "interview-scheduled": "standing", "pursuit-closed": "standing", "recruiter-first": "event", "side-contact-known": "standing", "referrer-named": "standing",
               "search-resolved": "event"}
OPEN_STEPS = ("verify-open", "chase-open")           # a recruiter's decline of these means the role is not open; any other decline ends the approach
WHY = {"pursue": "You chose to pursue {role}; first is {phrase}.",
       "reply": "{name} replied; next is {phrase}.",
       "declined": "{name} declined the referral; next is {phrase}.",
       "sent": "Your note to {name} went out; next is {phrase}.",
       "applied": "You applied; next is {phrase}.",
       "found": "Found the {cls}, {name}; next is {phrase}.",
       "none-found": "No {cls} found; next is {phrase}.",
       "clock-search": "No {cls} found after {n} days; next is {phrase}.",
       "clock-silence": "No answer from {name} after {n} days; next is {phrase}.",
       "replanned": "You changed the plan for {role}; next is {phrase}.",
       "alternative": "Your message after you applied had no answer in %d weekdays; next is {phrase}." % ALT_WEEKDAYS,
       "asked": "You asked for it; next is {phrase}."}
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def event(kind, on, person_id=None, cls=None, n=None, window=None):
    """One event: `kind` (of `EVENT_KINDS`), `on` its day, and what the why line names (a person, a recipient class, a window of `n` days, `window` `silence` or `search`)."""
    return {"kind": kind, "on": str(on or "")[:10], "person_id": person_id, "cls": cls, "n": n, "window": window}


def events_of(opp, touches, apps, clocks, replans, today, floor):
    """Every event of one role dated from `floor` to `today`, in the list's order. `touches` are the role's rows (control rows removed), `apps` its SUBMITTED applications,
    `clocks` ready-made `clock` events (the caller computed which windows the next step reads) and `replans` the days the person changed the plan."""
    out = []
    decision = opp.get("decision") or {}
    if opp.get("verdict") == "pursue" and decision.get("on"):
        out.append(event("pursue", decision["on"]))
    for t in touches:
        if t.get("status") != "sent":
            continue
        pid, back = t.get("person_id"), t.get("responded_on")
        out.append(event("sent", t.get("date"), pid))
        if t.get("touch_type") == "referral-ask" and t.get("outcome") == "declined":
            out.append(event("declined", back or t.get("date"), pid))
        elif back:
            out.append(event("reply", back, pid))
    out += [event("applied", a.get("date")) for a in apps]
    for r in opp.get("research_log") or ():
        if r.get("find") and r.get("result") in ("found", "none"):
            out.append(event("found" if r["result"] == "found" else "none-found", r.get("date"), cls=r["find"]))
    out += list(clocks) + [event("replanned", d) for d in replans]
    keep = [e for e in out if _DAY.match(e["on"]) and (floor or "") <= e["on"] <= today]
    return sorted(keep, key=lambda e: (EVENT_KINDS.index(e["kind"]), str(e["person_id"])))


def drafting(events, applied):
    """The events that draft (`DRAFT_TRIGGERS`): a find only when `applied` (the role has a submitted application)."""
    return [e for e in events if e["kind"] in DRAFT_TRIGGERS and (e["kind"] != "found" or applied)]


def add_weekdays(day, n):
    """The day `n` weekdays (Monday to Friday) after `day`, as YYYY-MM-DD."""
    d = datetime.date.fromisoformat(str(day)[:10])
    while n > 0:
        d += datetime.timedelta(days=1)
        n -= d.weekday() < 5
    return d.isoformat()


def app_message(marks, touches):
    """`(mark, touch)` of the role's APPLICATION'S MESSAGE, or None: the first `play-draft` mark (oldest first) drafted for an application or a find, and the first sent touch of the
    same step to the same person on or after its trigger day. None until that message was sent and recorded."""
    mark = next((m for m in marks if m.get("trigger") in APP_TRIGGERS and m.get("step") not in ENDED_STATES), None)
    if mark is None:
        return None
    sent = sorted((t for t in touches if t.get("status") == "sent" and t.get("play_step") == mark.get("step") and t.get("person_id") == mark.get("person_id")
                   and str(t.get("date") or "")[:10] >= str(mark.get("trigger_on") or "")), key=lambda t: (str(t.get("date")), str(t.get("id"))))
    return (mark, sent[0]) if sent else None


def answered(touch, inbound_days, accepted_days):
    """Whether the person answered `touch`: a reply or outcome recorded on it, or an inbound message or a LinkedIn acceptance on or after the day it was sent."""
    sent = str(touch.get("date") or "")[:10]
    return bool(touch.get("responded_on")) or touch.get("outcome") in ANSWERED_OUTCOMES or any(str(d)[:10] >= sent for d in list(inbound_days) + list(accepted_days))


def alternative_due(marks, touch, was_answered, today):
    """The day the alternative path is due for `touch` (the application's message), or None: never once a mark of the role has the trigger `alternative`, never for an answered
    message, and not before `ALT_WEEKDAYS` weekdays have passed since it was sent."""
    if was_answered or any(m.get("trigger") == "alternative" for m in marks):
        return None
    day = add_weekdays(touch["date"], ALT_WEEKDAYS)
    return day if day <= today else None


def other_channel(medium, person):
    """The other channel to the same person, or None: LinkedIn after an email the person has a LinkedIn for, email after a LinkedIn message the person has an address for."""
    medium = str(medium or "")
    if medium.startswith("email") and (person or {}).get("linkedin"):
        return "linkedin"
    if medium.startswith("linkedin") and (person or {}).get("email"):
        return "email"
    return None


def newest(events):
    """`e*`: the newest event, the earlier kind of `EVENT_KINDS` winning a tie on the day; None for none."""
    return max(events, key=lambda e: (e["on"], -EVENT_KINDS.index(e["kind"])), default=None) if events else None


def same_event(x, m):
    """Whether `x` is the event mark `m` was drafted for: the same kind, day and person. A mark with no `trigger_person` (the model wrote no `contact:` on the **Trigger:** line) is
    read as unknown and falls back to the mark's recipient for a person's event (coordinator 2026-12-08)."""
    who = m.get("trigger_person") or (m.get("person_id") if x.get("person_id") else None)
    return x["kind"] == m.get("trigger") and x["on"] == (m.get("trigger_on") or "") and x.get("person_id") == who


def pick(events, marks):
    """`e*` among the events no mark of the role was drafted for: two replies the same day from two people each draft their own step, once (coordinator 2026-12-08)."""
    return newest([x for x in events if not any(same_event(x, m) for m in marks)])


def due(e, mark, step):
    """Whether the role is due a message for step `step` (design 15.3). `mark` is the newest `play-draft` row of the role, or None. No event: never. No mark: the first message was never
    drafted. An event after the mark's `trigger_on`. The same day, with the plan moved on to a different step, for an event that is not the mark's own trigger: the event that drafted the
    mark's message never drafts again when a silence moves the plan on (owner ruling 2026-12-08). The same event is the same kind AND the same person (the mark's `trigger_person`), never
    the kind alone: a second person's reply the same day drafts (review 3 item 11)."""
    if e is None:
        return False
    if mark is None:
        return True
    on = mark.get("trigger_on") or ""
    return e["on"] > on or (e["on"] == on and step != mark.get("step") and not same_event(e, mark))


def gate(opp, plan, ns):
    """What a pursued role is, for drafting: `noplan` (the plan names no play yet), `manual`, `closed`, `goal`, `touch` (the next step is a message), `work` (research or apply: not a message),
    `idle` (waiting on a date, or nothing runnable). `ns` is `plays.next_step(...).as_dict()`. A role that is not pursued, live and unfolded never reaches this function."""
    play_id = (plan or {}).get("play_id")
    if plan is None or play_id is None:
        return "noplan"
    kind = ns["kind"]
    if play_id == "manual" or kind == "manual":
        return "manual"
    if kind in ("closed", "goal-reached"):
        return "closed" if kind == "closed" else "goal"
    if kind == "step":
        return "touch" if (ns.get("detail") or {}).get("kind") == "touch" else "work"
    return "idle"


def recipient(candidates, warm_id, inbound_on):
    """The person a step's message goes to, or None. `candidates` are the person ids on the role in the step's class (already unmerged, and current employees for an insider or a decider).
    One: that person. Several: the person the warm path names when among them; else the newest inbound message first, then the id (warm_path's own tie rule)."""
    cands = sorted(set(candidates))
    if len(cands) <= 1:
        return cands[0] if cands else None
    if warm_id in cands:
        return warm_id
    return sorted(cands, key=lambda p: inbound_on.get(p) or "", reverse=True)[0]


def why_line(e, role, phrase, name, cls_word=None):
    """The one sentence naming what happened (`WHY`). `name` is the event's person, `cls_word` the recipient class said in words for a found or searched-for person."""
    kind = e["kind"]
    key = "clock-" + (e.get("window") or "silence") if kind == "clock" else kind
    return WHY[key].format(role=role, phrase=phrase, name=name or "someone", cls=cls_word or e.get("cls") or "person", n=e.get("n") or "")


def state(ns, touch, today):
    """The ended state of a role whose plan has nothing to draft, or None. `ns` is the next step's dict, `touch` the newest sent message of the plan (a row, or None). The state is read
    from the engine's own answer: `stalled`, a `waiting` whose date has passed, and (only a recruiter's decline) an `apply` step; and from the message's outcome. A role waiting on a
    date still ahead, or on a message that is due, has no state."""
    if touch is None:
        return None
    kind, step = ns["kind"], touch.get("play_step")
    declined, answered = touch.get("outcome") == "declined", bool(touch.get("responded_on"))
    if kind == "step":
        if (ns.get("detail") or {}).get("kind") == "touch" or not (declined and step in OPEN_STEPS):
            return None
    elif kind == "waiting":
        if not answered and (ns.get("until") or "") >= today:
            return None                                      # an unanswered message whose window is still open
    elif kind != "stalled":
        return None
    if declined:
        return "role-not-open" if step in OPEN_STEPS else "ended-declined"
    if answered:
        if step in ("reach-insider", "ask-side", "chase-side") and touch.get("outcome") in ("replied", "meeting-booked", "awaiting", None):
            return "answer-unclear"
        return "answered"
    return "ended-silent" if _days_between(touch.get("date"), today) >= QUIET_DAYS else None


def _days_between(day, today):
    try:
        return (datetime.date.fromisoformat(str(today)[:10]) - datetime.date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 0
