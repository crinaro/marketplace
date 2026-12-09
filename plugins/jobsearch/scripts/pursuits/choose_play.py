"""play_choice: which approach a pursued role is put on, chosen for the person (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.10.1, 15.11 rows 1.8 and 2.10; dev 1143).

PURE: no store is read here and nothing is written. The entry point `play_choice.py` gathers the FACTS about one role (each token evaluated through `plays.evaluate`, each
class through `reach/recipients.class_known`, a current employee with a tie through `reach/standing_rows.is_current`) and `choose` answers from them. A fact this module
needs is a key of the dict it is given, so a test plants any role without a profile.

THE TABLE IS A FIRST-HIT DECISION TABLE (DMN's First hit policy, design 15.10 prior art): the rows overlap on purpose (an insider and a recruiter can both be known), and
their ORDER is the priority. `CHOICE_TABLE` is closed and ordered, and the last row always matches, so `choose` never raises for want of a row. Nothing here reads a prior choice: once
a role's governing plan names a play, `play_choice.py --apply` never asks again (so a plan cannot flap), and a person's word in chat (`--set`) is the only other writer.

    row  rule id           when                                              pattern
    C1   contract          engagement_type is stored and is not full-time    contract-direct
    C2   referral          has-referral                                      referral-first
    C3   insider           insider-known                                     referral-first
    C4   known-at-company  a current employee of the company with a tie      referral-first
    C5   recruiter-first   recruiter-first (a recruiter was already written)  recruiter-direct
    C6   recruiter         recruiter-known                                   recruiter-direct
    C7   side-contact      side-contact-known                                side-door
    C8   default           always                                            referral-first

`decider-known` is read by no row (no shipped pattern writes to a hiring manager before a full-time application, QP6). An absent `engagement_type` is not C1: it is read as stored and
never inferred from a title (15.11 row 2.10 (5)). `APPROACH` and `CHOICE_WHY` are the closed words the person reads: never a pattern id, a rule id or a token.

Capability module of `play_choice.py`. Python 3.9+, standard library only."""

APPROACH = {"referral-first": "a referral first, then the recruiter", "recruiter-direct": "the recruiter first",
            "contract-direct": "straight to the hiring manager", "side-door": "ask someone beside the role who to talk to",
            "manual": "you handle each message yourself"}

# rule id -> the sentence, with {name} (the person the matching fact names) and {engagement} filled in; the words the person reads after `plan: <approach>`.
CHOICE_WHY = {"contract": "A {engagement} engagement, so no application: straight to the hiring manager.",
              "referral": "{name} already agreed to refer you.",
              "insider": "You know {name} there.",
              "known-at-company": "You know {name} there.",
              "recruiter-first": "You already wrote to the recruiter, {name}.",
              "recruiter": "The recruiter, {name}, is known.",
              "side-contact": "{name} can point you to the right person.",
              "default": "Nobody known there yet: first find someone inside.",
              "said": "You asked for this approach."}

# (rule id, pattern, the fact key it tests). C1 tests `engagement_type`, C4 tests `employee`, the rest test a token in `facts["tokens"]`; C8 tests nothing.
CHOICE_TABLE = (("contract", "contract-direct", "engagement_type"),
                ("referral", "referral-first", "has-referral"),
                ("insider", "referral-first", "insider-known"),
                ("known-at-company", "referral-first", "employee"),
                ("recruiter-first", "recruiter-direct", "recruiter-first"),
                ("recruiter", "recruiter-direct", "recruiter-known"),
                ("side-contact", "side-door", "side-contact-known"),
                ("default", "referral-first", None))
# the person each rule's `{name}` is: the fact key of `facts["names"]`
NAMED_BY = {"referral": "insider", "insider": "insider", "known-at-company": "employee", "recruiter-first": "recruiter", "recruiter": "recruiter", "side-contact": "side-contact"}


def contract_role(engagement_type):
    """Whether a role is a CONTRACT role (C1): its stored `engagement_type` is not full-time, never inferred from a title. Owner ruling 2026-12-08: such a role is drafted for only
    on the person's "draft it" or an answer (`planning/gather`); first contact with an agency or client is not applying."""
    return engagement_type not in (None, "", "full-time")


def _holds(key, facts):
    if key is None:
        return True
    if key == "engagement_type":
        return contract_role(facts.get("engagement_type"))
    if key == "employee":
        return bool(facts.get("employee"))
    return key in (facts.get("tokens") or ())


def choose(facts):
    """`{pattern, rule, why, approach, person_id}` for the first row of `CHOICE_TABLE` the `facts` satisfy. `facts` is `{engagement_type, tokens: [true tokens], employee: bool,
    names: {key: (person_id, name)}}`; `person_id` is the id of the person the rule's `{name}` is, or None."""
    for rule, pattern, key in CHOICE_TABLE:
        if _holds(key, facts):
            who = (facts.get("names") or {}).get(NAMED_BY.get(rule)) or (None, "someone")
            why = CHOICE_WHY[rule].format(name=who[1], engagement=facts.get("engagement_type") or "")
            return {"pattern": pattern, "rule": rule, "why": why, "approach": APPROACH[pattern], "person_id": who[0] if rule in NAMED_BY else None}
    raise AssertionError("CHOICE_TABLE's last row matches every role")       # unreachable: C8 holds for any facts
