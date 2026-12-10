"""play_phrases: the words the person reads about a plan (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.4, 15.11.4, 15.11 rows 1.4, 2.3, 2.9; dev 1143).

Only closed TABLES, so `reach/play_draft.py` stays inside its budget and so a test can read every sentence the person can be shown. Nothing in them is a step id, an opp id, a person
id, a touch id, a token, a parameter name, a play id, a mark or a script line (PL7 scans every surface for those). A `{name}` is a person's name, a `{role}` is "<title> at <company>".

  STEP_PHRASE   keyed by STEP ID: what the next message is for. A test holds its keys equal to the union of the shipped patterns' step ids. A step id the table does not hold (a person's
                own fork) falls back to PAIR_PHRASE, keyed by `(touch_type, class)`, else to "a message to {name}"; never to the id
  WAIT_WHY      keyed by the KIND of what the plan waits for (`wait_kind`), never by the engine's own string
  ENDED         the states with nothing to draft, and what the person reads for each (`answer-unclear` has a second wording for the side door)
  NOT_DRAFTED   the reasons a due message was not drafted, in plain words
  CLASS_WORD    a recipient class said as a person would say it

Pure: no I/O. Python 3.9+, standard library only."""

STEP_PHRASE = {
    "reach-insider": "the referral ask to {name}",
    "verify-open": "asking the recruiter, {name}, whether the role is still open",
    "contact-recruiter": "your note to the recruiter, {name}, asking for a conversation",
    "chase-open": "a short follow-up to {name} on whether the role is open",
    "chase-pitch": "a short follow-up to {name} on your note",
    "contact-decider": "your note to the hiring manager, {name}, asking for a conversation",
    "chase-decider": "a short follow-up to {name} on your note",
    "ask-side": "asking {name} whether the role is open and who to talk to",
    "chase-side": "a short follow-up to {name} on who to talk to",
    "named-note": "your note to {name}, naming who pointed the way",
    "chase-named": "a short follow-up to {name} on your note",
    "identify-insider": "looking for someone inside",
    "identify-recruiter": "looking for the recruiter",
    "identify-decider": "looking for the hiring manager",
    "find-side-contact": "looking for someone beside the role",
    "apply": "applying",
}
PAIR_PHRASE = {
    ("referral-ask", "insider"): "the referral ask to {name}",
    ("first-touch", "recruiter"): "a note to the recruiter, {name}",
    ("first-touch", "decider"): "a note to the hiring manager, {name}",
    ("first-touch", "insider"): "a note to {name}",
    ("first-touch", "side-contact"): "a note to {name}",
    ("chase", "recruiter"): "a short follow-up to {name}",
    ("chase", "decider"): "a short follow-up to {name}",
    ("chase", "insider"): "a short follow-up to {name}",
    ("chase", "side-contact"): "a short follow-up to {name}",
}
FALLBACK_PHRASE = "a message to {name}"
CLASS_WORD = {"insider": "insider", "recruiter": "recruiter", "decider": "hiring manager", "side-contact": "contact beside the role"}
RESEARCH_PHRASE = {"insider": "looking for someone inside", "recruiter": "looking for the recruiter", "decider": "looking for the hiring manager",
                   "side-contact": "looking for someone beside the role"}

# the kind of thing a plan waits for -> the words after `waiting until <date>`
WAIT_WHY = {"referral": "for {name}'s answer to the referral ask", "silence": "for {name}'s answer", "search": "while looking for {cls}", "other": "for an answer"}

# a message step whose newest event does not draft (owner ruling 2026-12-08, `reach/play_draft.DRAFT_TRIGGERS`): the status label, and the run summary's one line once a silence closes
WAITING = {"silence": 'no answer from {name} after {n} days; nothing is drafted on a silence. Say "draft it" to have it drafted now',
           "event": 'drafted when you apply or when someone answers. Say "draft it" to have it drafted now',
           "contract": 'a contract role is not applied for: drafted when someone answers. Say "draft it" to have it drafted now',
           "exhausted": "every planned step has run: waiting to see whether {name} answers; nothing more is planned"}      # dev 1165: never offers "draft it"
SILENCE_LINE = '{role}: no answer from {name} after {n} days. Nothing is drafted on a silence: {phrase} waits until {name} writes, or until you say "draft it".'

_END = " Nothing more is planned for {role}; tell me if you want to try another approach or close it."
_END_PLAN = " Nothing more is planned; tell me if you want to try another approach or close it."            # dev 1165: the role is already named
ENDED = {
    "answered": "{name} answered. Replies to {name} are drafted as they come in; the plan ends when you have an interview.",
    "answer-unclear": "{name} answered but has not said yes or no to referring you. Tell me how it went and I will plan the next message.",
    "answer-unclear-side": "{name} answered. Tell me who {name} pointed you to and I will draft the note.",
    "role-not-open": "{name} said the role is not open. Nothing more is planned for {role}; tell me if you want to close it.",
    "ended-declined": "{name} declined." + _END,
    "ended-silent": "{name} has not answered{followup}." + _END,
    "plan-exhausted": "Every step planned for {role} has run." + _END_PLAN,
    "no-alternative": "{name} has not answered your message after you applied, and no one else at the company or other way to reach them is known. Nothing else is drafted for {role}; "
                      "tell me who else to write to.",
}

NOT_DRAFTED = {
    "over-cap": "more than 10 messages this run",
    "reply-first": "your reply to {name} goes first",
    "no-current": "nobody at {company} is known as the {cls} right now",
    "went-out": "a message to {name} went out on {date}; I need to know whether it was this one",
    "unreadable": "the plan could not be read",
    "not-staged": "the drafting step did not produce it",
    "no-agent": "this surface cannot draft",
    "no-plan": "no plan could be chosen yet; the next run tries again",
}
NOT_DRAFTED_LINE = '{role}: {phrase} was not drafted ({reason}). Say "draft it" to have it drafted now.'
NO_PLAN_LINE = '{role}: {phrase} was not drafted ({reason}). Say "choose a plan for {role}".'
# a staged, unsent reply holds the plan's next step for the same person until the reply is sent or its draft is discarded (dev #1143, second review item 3): the line names the person and the
# two ways out, and offers nothing, because a handed-in step for that person is refused (`planning/gather._refusal` says this same sentence). A discard is the entry's own `**Status:**` going to moot.
REPLY_FIRST_LINE = ("{role}: {phrase} waits on your reply draft to {name}. Send that reply and tell me, so I record it, or discard the draft by setting its Status to moot; "
                    "this step is drafted on the next run after either.")


ALT_CHANNEL = {"linkedin": "a LinkedIn message to {name}, since your email had no answer", "email": "an email to {name}, since your LinkedIn message had no answer"}


def alt_phrase(step_id, touch_type, cls, name, channel=None):
    """What the alternative path's message is for: the other channel to the same person (`ALT_CHANNEL`), or the step's words for another contact."""
    return ALT_CHANNEL[channel].format(name=name or "someone") if channel else phrase(step_id, touch_type, cls, name)


def phrase(step_id, touch_type=None, cls=None, name=None):
    """What the message of step `step_id` is for, with `name` in it. A step the table does not hold falls back to its `(touch_type, class)` pair, else to a plain "a message to <name>"."""
    who = name or "someone"
    return (STEP_PHRASE.get(step_id) or PAIR_PHRASE.get((touch_type, cls)) or FALLBACK_PHRASE).format(name=who)


def ended_text(state, name, role, step=None, followup=False):
    """The line the person reads for an ended state. `step` is the step of the newest message (the side door words its unclear answer differently)."""
    key = "answer-unclear-side" if state == "answer-unclear" and step in ("ask-side", "chase-side") else state
    return ENDED[key].format(name=name or "someone", role=role, followup=" your follow-up" if followup else "")


def not_drafted_line(role, phr, code, **kw):
    """The person's line for a due message that was not drafted. `code` is a key of `NOT_DRAFTED`; `kw` fills its words."""
    reason = NOT_DRAFTED[code].format(**{"name": "someone", "company": "the company", "cls": "person", "date": "an earlier day", **{k: v for k, v in kw.items() if v}})
    line = NO_PLAN_LINE if code == "no-plan" else REPLY_FIRST_LINE if code == "reply-first" else NOT_DRAFTED_LINE
    return line.format(role=role, phrase=phr, reason=reason, name=kw.get("name") or "someone")
