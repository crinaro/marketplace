"""A finding from its filing to the person's act, one event at a time (design 7.3; TM-3 to TM-5).

Each handler takes the state and one parsed event, refuses what is out of order, and only then changes the state. The order
is the design's diagram: open, challenged, answered, settled or open dispute, supported or refused, and what the person
said. There are two rounds, the challenge with its answer and the rejoin; no event starts a third.
"""

from readiness import runstate
from readiness.refusal import Refusal

WAVES = ("first_pass", "funding_pass")
CONTENT = ("statement", "result", "basis", "reason", "citations", "parts", "tags")


def finding(state, event):
    """A finding the script check let through."""
    body, dispatch = event["body"], runstate.agent_call(state, event)
    if (body["token"], body["dispatch"]) != (event["by"]["token"], dispatch.id):
        raise Refusal("token_differs", dispatch=dispatch.id)
    if dispatch.phase not in WAVES:
        raise Refusal("not_a_filing_phase", phase=dispatch.phase)
    runstate.new_id(state, body["id"])
    if len(state.findings) >= runstate.MOST_FINDINGS:
        raise Refusal("too_many_findings", limit=runstate.MOST_FINDINGS)
    runstate.known_about(state, body["subject"])
    _known_citations(state, body)
    triple = (body["kind"], body["subject"], body["key"])
    if any((made.kind, made.subject, made.key) == triple and made.author == dispatch.agent
           for made in state.findings.values()):
        raise Refusal("already_filed", subject=body["subject"])
    made = runstate.Finding(
        id=body["id"], kind=body["kind"], subject=body["subject"], key=body["key"], author=dispatch.agent,
        dispatch=dispatch.id, wave=dispatch.phase, seq=event["seq"], content=_content(body), result=body["result"],
        author_result=body["result"], first_result=body["result"], last=body["last"],
        changed=event["seq"])
    if not state.needs_challenge(made):
        made.status = "settled"
    state.ids.add(made.id)
    state.findings[made.id] = made


def challenge(state, event):
    """A challenger's one record on a finding: in the first round, or the first look a changed result brings."""
    body, dispatch = event["body"], runstate.agent_call(state, event)
    made = runstate.finding_of(state, body["finding"])
    runstate.new_id(state, body["id"])
    runstate.in_batch(dispatch, made)
    name = runstate.role(dispatch.agent)
    if name not in runstate.CHALLENGERS:
        raise Refusal("not_a_challenger")
    _same_revision(made, body)
    if name in runstate.challenged_by(state, made):
        raise Refusal("already_challenged", finding=made.id)
    if body["first_look"]:
        if made.status != "answered":
            raise Refusal("round_not_open", finding=made.id, status=made.status)
        wanted = runstate.missing_first_looks(state, made)
    else:
        if made.status not in ("open", "challenged") or _answered_any(state, made):
            raise Refusal("round_over", finding=made.id, status=made.status)
        wanted = runstate.missing_challengers(state, made)
    if name not in wanted:
        raise Refusal("not_this_challenger", finding=made.id)
    objected = body["act"] == "objected"
    if objected:
        runstate.known_source(state, body["source"])
    else:
        _read_every_citation(state, event["by"]["token"], made)
    state.ids.add(body["id"])
    state.challenges[body["id"]] = runstate.Challenge(
        id=body["id"], finding=made.id, challenger=dispatch.agent, revision=made.revision, objected=objected,
        first_look=body["first_look"], needs_person=body["needs_person"], would_change_to=body["would_change_to"],
        body=body)
    made.challenges.append(body["id"])
    if body["first_look"]:
        _after_rejoin(state, made)
    elif runstate.objections_of(state, made):
        made.status = "challenged"
    elif not runstate.missing_challengers(state, made):
        made.status = "settled"


def revision(state, event):
    """An author's new text for a challenged finding, one for each objection at most."""
    body, dispatch = event["body"], runstate.agent_call(state, event)
    made = runstate.finding_of(state, body["finding"])
    if (body["token"], body["dispatch"]) != (event["by"]["token"], dispatch.id):
        raise Refusal("token_differs", dispatch=dispatch.id)
    _authors_turn(state, made, dispatch)
    if body["revision"] != made.revision + 1:
        raise Refusal("revision_differs", finding=made.id, revision=made.revision)
    open_ones = [record.id for record in runstate.objections_of(state, made) if record.answer is None]
    if body["challenge"] is not None and body["challenge"] not in open_ones:
        raise Refusal("not_an_open_challenge", finding=made.id)
    if made.revision >= len(runstate.objections_of(state, made)):
        raise Refusal("too_many_revisions", finding=made.id)
    _known_citations(state, body)
    made.history.append(dict(made.content, revision=made.revision))
    made.content = _content(body)
    made.result = made.author_result = body["result"]
    made.revision = body["revision"]
    made.changed = event["seq"]


def challenge_answer(state, event):
    """An author's one answer to a challenge of a finding, or the mapper's to a point of the cross-check."""
    body, dispatch = event["body"], runstate.agent_call(state, event)
    if body["challenge"].startswith("X-"):
        _point_answer(state, body)
        return
    if body["challenge"] not in state.challenges:
        raise Refusal("unknown_challenge", challenge=body["challenge"])
    record = state.challenges[body["challenge"]]
    made = state.findings[record.finding]
    if body["finding"] != made.id:
        raise Refusal("finding_differs", finding=made.id)
    if record.answer is not None:
        raise Refusal("already_answered", challenge=record.id)
    if not record.objected or record.first_look:
        raise Refusal("nothing_to_answer", challenge=record.id)
    _authors_turn(state, made, dispatch)
    if body["act"] == "revised":
        if body["revision"] > made.revision or body["revision"] <= record.revision:
            raise Refusal("revision_differs", finding=made.id, revision=made.revision)
    record.answer = body
    if all(other.answer is not None for other in runstate.objections_of(state, made)):
        made.status = "answered"


def challenge_rejoin(state, event):
    """A challenger's last word on its own challenge: settled, or maintained."""
    body, dispatch = event["body"], runstate.agent_call(state, event)
    if body["challenge"] not in state.challenges:
        raise Refusal("unknown_challenge", challenge=body["challenge"])
    record = state.challenges[body["challenge"]]
    made = state.findings[record.finding]
    if body["finding"] != made.id:
        raise Refusal("finding_differs", finding=made.id)
    if record.challenger != dispatch.agent:
        raise Refusal("not_the_challenger", challenge=record.id)
    if record.rejoin is not None:
        raise Refusal("already_rejoined", challenge=record.id)
    if record.answer is None:
        raise Refusal("not_answered", challenge=record.id)
    if made.status != "answered":
        raise Refusal("round_not_open", finding=made.id, status=made.status)
    runstate.in_batch(dispatch, made)
    _same_revision(made, body)
    record.rejoin = body
    _after_rejoin(state, made)


def check(state, event):
    """The checker's one record on a settled finding, or on one a person decided."""
    body, dispatch = event["body"], runstate.agent_call(state, event)
    made = runstate.finding_of(state, body["finding"])
    if runstate.role(dispatch.agent) != runstate.CHECKER:
        raise Refusal("not_the_checker")
    runstate.in_batch(dispatch, made)
    if made.status != "settled":
        raise Refusal("not_settled", finding=made.id, status=made.status)
    _same_revision(made, body)
    if body["recheck"] != (made.decision is not None):
        raise Refusal("recheck_differs", finding=made.id)
    made.checks.append(body)
    made.status = "supported" if body["act"] == "supported" else "refused"


def decision(state, event):
    """A person's decision of an open dispute, for one of the two recorded positions. It goes back to the checker."""
    body = event["body"]
    made = runstate.finding_of(state, body["finding"])
    if made.status != "open_dispute":
        raise Refusal("not_an_open_dispute", finding=made.id, status=made.status)
    _same_revision(made, body)
    if any(runstate.role(agent) == runstate.CHECKER for agent in state.gave_up):
        raise Refusal("no_checker_left", finding=made.id)
    if body["result"] not in runstate.positions(state, made)[body["position"]]:
        raise Refusal("not_a_position", finding=made.id)
    made.decision = body
    made.result = body["result"]
    made.status = "settled"
    made.changed = event["seq"]


def confirmation(state, event):
    """A person's act on one supported finding. Several may share one prompt (D-5)."""
    body = event["body"]
    made = runstate.finding_of(state, body["finding"])
    if made.status != "supported":
        raise Refusal("not_supported", finding=made.id, status=made.status)
    _same_revision(made, body)
    if body["result"] != made.result or body["basis"] != made.content["basis"]:
        raise Refusal("result_differs", finding=made.id)
    made.confirmation = body
    made.status = "confirmed" if body["act"] == "confirm" else "disputed"
    state.confirm_prompts.add(body["prompt"])


def group_confirmed(state, event):
    """Which findings a person confirmed as one group, by the prompt that confirmed them; each one's own confirmation comes
    first (RDC-12)."""
    body = event["body"]
    for name in body["findings"]:
        made = runstate.finding_of(state, name)
        if made.confirmation is None or made.confirmation["prompt"] != body["prompt"] or made.confirmation["act"] != "confirm":
            raise Refusal("not_confirmed_together", finding=name)
    state.grouped.update({name: body["group"] for name in body["findings"]})
    state.group_sizes.append((body["group"], list(body["findings"])))


def group_rejected(state, event):
    """A group a person rejected at the prompt, as the session says, with the finding they wanted out if they named one:
    it is not composed again as it was, and that finding is confirmed alone (RDC-12)."""
    body = event["body"]
    if body["finding"] is not None:
        made = runstate.finding_of(state, body["finding"])
        if made.confirmation is not None:
            raise Refusal("already_confirmed", finding=made.id)
    if any(held == body for held in state.group_rejections):
        raise Refusal("already_rejected")
    state.group_rejections.append(body)


def person_done(state, event):
    """The end of the person's acts, with the counts the store itself gives."""
    body = event["body"]
    if state.person_done is not None:
        raise Refusal("already_done")
    waiting = runstate.recheck_owed(state)
    if waiting:
        raise Refusal("recheck_open", finding=waiting[0])
    for what, count in runstate.person_counts(state).items():
        if body[what] != count:
            raise Refusal("count_differs", what=what, stored=count)
    for made in state.findings.values():
        if made.status == "supported":
            made.status = "unconfirmed"
    state.person_done = body


def given_up_role(state, event):
    """What a role that was given up leaves undone: its findings end here, its unfiled subjects are not checked."""
    body = event["body"]
    if body["agent"] not in state.gave_up:
        raise Refusal("not_given_up")
    ended = [runstate.finding_of(state, name) for name in body["findings"]]
    for made in ended:
        if made.status not in ("open", "challenged", "answered", "settled"):
            raise Refusal("not_in_hand", finding=made.id, status=made.status)
    for about in body["subjects"]:
        runstate.known_about(state, about)
    for made in ended:
        made.status = "given_up"
    state.discharged.add((body["agent"], body["phase"]))
    state.unfiled_subjects.extend((body["agent"], about) for about in body["subjects"])


def _content(body):
    return {name: body[name] for name in CONTENT}


def _known_citations(state, body):
    for cited in body["citations"]:
        runstate.known_source(state, cited["source"])


def _same_revision(made, body):
    if body["revision"] != made.revision:
        raise Refusal("revision_differs", finding=made.id, revision=made.revision)


def _answered_any(state, made):
    return any(record.answer is not None for record in runstate.objections_of(state, made))


def _read_every_citation(state, token, made):
    reads = state.tokens[token].reads
    for cited in made.content["citations"]:
        if (cited["source"], cited["page"]) not in reads:
            raise Refusal("unread_citation", finding=made.id, source=cited["source"], page=cited["page"])


def _authors_turn(state, made, dispatch):
    """Refuse unless the author of a finding may answer now: it is challenged, and no first-round record is missing."""
    if made.author != dispatch.agent:
        raise Refusal("not_the_author", finding=made.id)
    if made.status != "challenged":
        raise Refusal("round_not_open", finding=made.id, status=made.status)
    if runstate.missing_challengers(state, made):
        raise Refusal("challenge_missing", finding=made.id)
    runstate.in_batch(dispatch, made)


def _point_answer(state, body):
    points = {point["id"] for point in state.crosscheck or ()}
    if body["challenge"] not in points:
        raise Refusal("unknown_challenge", challenge=body["challenge"])
    if body["finding"] is not None:
        raise Refusal("finding_differs")
    if body["challenge"] in state.point_answers:
        raise Refusal("already_answered", challenge=body["challenge"])
    state.point_answers[body["challenge"]] = body


def _after_rejoin(state, made):
    """Settle a finding, or leave it an open dispute, once every objection is rejoined and every first look is there."""
    objections = runstate.objections_of(state, made)
    if any(record.rejoin is None for record in objections) or runstate.missing_first_looks(state, made):
        return
    against = runstate.positions(state, made)["challenger"]
    made.status = "open_dispute" if against else "settled"


HANDLERS = {
    "finding": finding, "challenge": challenge, "revision": revision, "challenge_answer": challenge_answer,
    "challenge_rejoin": challenge_rejoin, "check": check, "decision": decision, "confirmation": confirmation, "group_confirmed": group_confirmed, "group_rejected": group_rejected,
    "person_done": person_done, "given_up_role": given_up_role,
}
