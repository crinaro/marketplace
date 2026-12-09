"""Who answers for each step, system and agent team, and whether they said so themselves (design 7.5; RDC-11, AIR-3).

The owner is the first part of a `five_answers` finding, as a role gave it, and it stays *proposed* until that person or
their lead accepts it, dated, naming the subjects (`owner_accept`). The other states are *nobody* (one who would know
says that no such person exists) and *not checked*. In a role-only run no owner's name is held or shown: the owner
part has no text and no state record carries one. Pure functions over the register, finding bodies and acceptance
bodies, so a stale acceptance, whose owner is no longer the finding's, counts for nothing.
"""

from readiness import cleantext, rules
from readiness.refusal import Refusal

from airpath import kinds, subjects

PROPOSED = "proposed"
ACCEPTED = "accepted"
NOBODY = "nobody"
NOT_CHECKED = "not_checked"
STATES = (PROPOSED, ACCEPTED, NOBODY, NOT_CHECKED)
RELATIONS = ("owner", "lead")
REQUEST = ("owner", "accepted_by", "relation", "date", "subjects")
MOST_SUBJECTS = 30


def _owner_part(finding):
    for part in finding["parts"]:
        if part["name"] == kinds.OWNER:
            return part
    return None


def _members(register):
    return register["subjects"] if type(register) is dict else list(register)


def _five(findings):
    return {finding["subject"]: finding for finding in findings if finding["kind"] == kinds.FIVE}


def _accepted(subject, owner, acceptances, role_only):
    """The latest acceptance of this owner for this subject. A role-only run holds no owner to compare."""
    found = None
    for acceptance in acceptances:
        if subject in acceptance["subjects"] and (role_only or acceptance["owner"] == owner):
            found = acceptance
    return found


def _state(item, finding, acceptances, role_only):
    made = {"subject": item["id"], "kind": item["kind"], "state": NOT_CHECKED, "owner": None, "accepted_by": None,
            "relation": None, "date": None, "finding": None, "disputed": False}
    if finding is None:
        return dict(made, reason="no_finding")
    made.update(finding=finding["id"], disputed=finding["result"] == "disputed")
    part = _owner_part(finding)
    if part is None or part["state"] == rules.NOT_CHECKED:
        return made
    if part["state"] == rules.NOBODY:
        return dict(made, state=NOBODY)
    held = _accepted(item["id"], part["text"], acceptances, role_only)
    made.update(state=PROPOSED, owner=None if role_only else part["text"])
    if held is not None:
        made.update(state=ACCEPTED, accepted_by=held["accepted_by"], relation=held["relation"], date=held["date"])
    return made


def states(register, findings, acceptances, role_only=False):
    """One record for every step, system and agent team, in path order. A subject with no finding is not checked."""
    filed = _five(findings)
    return [_state(item, filed.get(item["id"]), list(acceptances), role_only) for item in _members(register)]


def counts(held):
    """How many subjects are in each state."""
    return {state: sum(item["state"] == state for item in held) for state in STATES}


def check_accept(register, findings, acceptances, request, today, role_only=False):
    """The body of an `owner_acceptance` event that `request` would make, or a refusal.

    `request` is `{owner, accepted_by, relation, date, subjects}`: who is accepted, the role that accepts, whether that
    is the owner or their lead, the day, and the subjects it is for. Each subject must have an owner proposed that is the
    one named; in a role-only run no owner is named.
    """
    if type(request) is not dict or set(request) != set(REQUEST):
        raise Refusal("acceptance_wrong_shape")
    if request["relation"] not in RELATIONS:
        raise Refusal("acceptance_relation_unknown")
    accepted_by = cleantext.clean(request["accepted_by"], kinds.OWNER_LIMIT)
    rules.check_day(request["date"] if type(request["date"]) is str else "", today, "acceptance")
    named = request["subjects"]
    if type(named) is not list or not 1 <= len(named) <= MOST_SUBJECTS:
        raise Refusal("acceptance_names_no_subject")
    if len(set(named)) != len(named):
        raise Refusal("acceptance_subject_repeated")
    owner = _check_owner(request["owner"], role_only)
    held = {item["subject"]: item for item in states(register, findings, acceptances, role_only)}
    for subject in named:
        _check_subject(subject, held, findings, owner, role_only)
    chosen = [item["id"] for item in _members(register) if item["id"] in named]
    return {"owner": owner, "accepted_by": accepted_by, "relation": request["relation"], "date": request["date"],
            "subjects": chosen}


def _check_owner(owner, role_only):
    if role_only:
        if owner is not None:
            raise Refusal("owner_name_in_role_only")
        return None
    return cleantext.clean(owner, kinds.OWNER_LIMIT)


def _check_subject(subject, held, findings, owner, role_only):
    if subject not in held:
        raise Refusal("acceptance_subject_unknown")
    state = held[subject]["state"]
    if state == ACCEPTED:
        raise Refusal("acceptance_already_given", subject=subject)
    if state != PROPOSED:
        raise Refusal("acceptance_no_owner_to_accept", subject=subject, state=state)
    if not role_only and _owner_part(_five(findings)[subject])["text"] != owner:
        raise Refusal("acceptance_owner_differs", subject=subject)
