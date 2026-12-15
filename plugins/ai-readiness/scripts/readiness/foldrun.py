"""Everything of a run but its findings, one event at a time: consent, route, sources, questions, subjects, dispatches, report
(design 4.1, 5.2, 5.4, 7.1, 7.3, 8).

Each handler takes the state and one parsed event, refuses what is out of order, and only then changes the state. An act in
parts takes effect when every part is there against one list hash; a changed list starts over.
"""

from readiness import runstate
from readiness.refusal import Refusal

MOST_ADDED_QUESTIONS = 6


def consent(state, event):
    body = event["body"]
    parts = _with_part(state.consent_parts, body, [(body["terms"], body["files"])])
    if parts.complete():
        payloads = parts.payloads()
        terms = payloads[0][0]
        files = [item for _, part in payloads for item in part]
        if terms["files"] != len(files):
            raise Refusal("count_differs", what="files", stored=len(files))
        state.consents.append(runstate.Consent(event["seq"], body["list_sha256"], terms, files))
        parts = None
    state.consent_parts = parts


def route(state, event):
    body = event["body"]
    state.routes.append(body)
    state.route_seq = event["seq"]
    state.sessions.add(body["session"])
    state.confirmed_sessions[body["session"]] = event["seq"]


def route_confirmed(state, event):
    body = event["body"]
    if not state.routes or body["route_seq"] != state.route_seq:
        raise Refusal("route_differs")
    state.sessions.add(body["session"])
    state.confirmed_sessions[body["session"]] = state.route_seq


def scope(state, event):
    state.scope = event["body"]


def setting(state, event):
    body = event["body"]
    if body["name"] == "role_only" and state.frozen:
        raise Refusal("register_frozen")
    if body["name"] in runstate.WHO and runstate.chosen(state) is not None:
        raise Refusal("already_chosen")
    if body["name"] == runstate.CONTINUE:
        _continue(state)
    state.settings[body["name"]] = body["on"] or body["date"] or body["run"]


def _continue(state):
    """A quick run continued into a full one (AIR-14), once: the person's part and the report are owed again, and every
    answer, with its date and read-back, stays as it was."""
    if runstate.continued(state):
        raise Refusal("already_continued")
    if not runstate.quick(state) or not state.renders:
        raise Refusal("not_a_quick_report")
    state.person_done, state.quick_renders, state.quick_on = None, len(state.renders), state.rendered_on


def scan_chosen(state, event):
    """The scan, once: skipped, or what it read and found, as counts (claude-setup design r4 §5)."""
    if state.scan is not None:
        raise Refusal("scan_decided")
    body = event["body"]
    if body["choice"] == "scan" and len(body["names"]) != len(body["items"]):
        raise Refusal("scan_names_differ")  # one list of names per item, or a reader indexes past its end (review 404)
    state.scan = body


def scan_item(state, event):
    """One item of the scan confirmed or left out, once, against the scan it was shown from."""
    body, scan = event["body"], state.scan
    if scan is None or scan["choice"] != "scan" or body["digest"] != scan["digest"]:
        raise Refusal("scan_differs")
    if body["index"] > len(scan["items"]):
        raise Refusal("unknown_item", item=body["index"])
    if body["index"] in state.scan_answers:
        raise Refusal("item_answered", item=body["index"])
    state.scan_answers[body["index"]] = body["answer"]


def source(state, event):
    body = event["body"]
    runstate.new_id(state, body["id"])
    if body["kind"] == "imported":
        if body["import_id"] not in state.imports:
            raise Refusal("unknown_import", id=body["import_id"])
    else:
        if runstate.consented(state, "source", body["name"], body["sha256"]) is None:
            raise Refusal("not_consented", name=body["name"])
        if any(made["kind"] == "file" and (made["name"], made["sha256"]) == (body["name"], body["sha256"])
               for made in state.sources.values()):
            raise Refusal("already_registered", name=body["name"])
    state.ids.add(body["id"])
    state.sources[body["id"]] = body


def source_refused(state, event):
    state.sources_refused.append((event["seq"], event["body"]))


def source_described(state, event):
    """One file of one call. A call describes several, so a part holds several events; all take effect together."""
    body = event["body"]
    if body["source"] not in state.sources or state.sources[body["source"]]["kind"] != "file":
        raise Refusal("unknown_source", source=body["source"])
    parts = _with_part(state.described_parts, body, [body], again=True)
    state.described_parts = parts
    if parts.complete():
        for item in parts.payloads():
            state.described[item["source"]] = {"nature": item["nature"], "date": item["date"]}


def source_period(state, event):
    """The period one file covers, as the person said it with what it is (RDC-2, B7)."""
    body = event["body"]
    if body["source"] not in state.sources or state.sources[body["source"]]["kind"] != "file":
        raise Refusal("unknown_source", source=body["source"])
    state.periods[body["source"]] = (body["period_from"], body["period_to"])


def read_back(state, event):
    """Answers a person was shown as recorded, in parts; they count as shown when every part is in (RDC-7)."""
    body = event["body"]
    for name in body["answers"]:
        if name not in state.answers:
            raise Refusal("unknown_answer", answer=name)
    parts = _with_part(state.read_back_parts, body, list(body["answers"]))
    state.read_back_parts = parts
    if parts.complete():
        state.read_back.update(parts.payloads())


def imported(state, event):
    body = event["body"]
    runstate.new_id(state, body["id"])
    if runstate.consented(state, "import", body["name"], body["sha256"]) is None:
        raise Refusal("not_consented", name=body["name"])
    state.ids.add(body["id"])
    state.imports[body["id"]] = body


def question(state, event):
    body, dispatch = event["body"], runstate.agent_call(state, event)
    if body["act"] == "order":
        state.question_order = body["order"]
    elif body["act"] == "pair":
        state.question_pairs.append({"question": body["question"], "pair": body["pair"]})
    else:
        runstate.new_id(state, body["id"])
        if len(state.added_questions) >= MOST_ADDED_QUESTIONS:
            raise Refusal("too_many_questions", limit=MOST_ADDED_QUESTIONS)
        state.ids.add(body["id"])
        state.added_questions[body["id"]] = runstate.AddedQuestion(
            body["id"], dispatch.agent, body, body["text"])


def question_challenge(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    asked = _added(state, body["question"])
    runstate.new_id(state, body["id"])
    if asked.challenged:
        raise Refusal("already_challenged", question=asked.id)
    runstate.known_source(state, body["source"])
    state.ids.add(body["id"])
    asked.challenged = True
    if body["act"] == "objected":
        asked.objection = body


def question_answer(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    asked = _added(state, body["question"])
    if asked.objection is None or asked.objection["id"] != body["objection"]:
        raise Refusal("unknown_challenge", challenge=body["objection"])
    if asked.answer is not None:
        raise Refusal("already_answered", challenge=body["objection"])
    asked.answer = body
    if body["act"] == "reworded":
        asked.text = body["text"]


def answer(state, event):
    body = event["body"]
    runstate.new_id(state, body["id"])
    runstate.known_about(state, body["about"]["subject"])
    if body["need"] is not None:
        if body["need"] not in state.challenges or not state.challenges[body["need"]].needs_person:
            raise Refusal("unknown_need", challenge=body["need"])
        if not body["follow_up"] and any(made["need"] == body["need"] for made in state.answers.values()):
            raise Refusal("already_answered", challenge=body["need"])
    state.ids.add(body["id"])
    state.answers[body["id"]] = body


def answer_refused(state, event):
    state.answers_refused.append(event["body"])


def demonstration(state, event):
    body = event["body"]
    if body["answer"] not in state.answers or state.answers[body["answer"]]["question"] != body["question"]:
        raise Refusal("unknown_answer", answer=body["answer"])
    state.demonstrations[body["answer"]] = body


def subject(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    if state.frozen:
        raise Refusal("register_frozen")
    if body["answers"] is not None and body["answers"] not in {point["id"] for point in state.crosscheck or ()}:
        raise Refusal("unknown_challenge", challenge=body["answers"])
    if body["act"] == "propose":
        runstate.new_id(state, body["id"])
    elif body["id"] not in state.subjects or state.subjects[body["id"]].withdrawn:
        raise Refusal("unknown_subject", subject=body["id"])
    state.registered = state.registered or body["last"]
    if body["act"] == "withdraw":
        state.subjects[body["id"]].withdrawn = True
        return
    if any((other.kind, other.label_id) == (body["kind"], body["label_id"]) and other.id != body["id"]
           for other in runstate.live_subjects(state)):
        raise Refusal("label_in_use", subject=body["id"])
    state.ids.add(body["id"])
    state.subjects[body["id"]] = runstate.Subject(
        body["id"], body["kind"], body["label"], body["label_id"], body["order"])


def subject_late(state, event):
    """A subject the person added once the list was confirmed, marked late (TM-2); the list stays confirmed."""
    body = event["body"]
    if not state.frozen:
        raise Refusal("register_open")
    runstate.new_id(state, body["id"])
    if any((other.kind, other.label_id) == (body["kind"], body["label_id"]) for other in runstate.live_subjects(state)):
        raise Refusal("label_in_use", subject=body["id"])
    state.ids.add(body["id"])
    state.subjects[body["id"]] = runstate.Subject(
        body["id"], body["kind"], body["label"], body["label_id"], body["order"], late=True)


def crosscheck(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    if state.crosscheck is not None:
        raise Refusal("already_crosschecked")
    for point in body["points"]:
        runstate.new_id(state, point["id"])
        runstate.known_about(state, point["subject"])
        runstate.known_source(state, point["source"])
    if len({point["id"] for point in body["points"]}) != len(body["points"]):
        raise Refusal("id_in_use")
    state.ids.update(point["id"] for point in body["points"])
    state.crosscheck = body["points"]


def subjects_confirmed(state, event):
    body = event["body"]
    if state.frozen:
        raise Refusal("register_frozen")
    listed = {made.id: (made.order, made.label) for made in runstate.live_subjects(state)}
    for item in body["labels"]:
        if listed.get(item["id"]) != (item["order"], item["label"]):
            raise Refusal("register_differs", subject=item["id"])
    parts = _with_part(state.subject_parts, body, body["labels"])
    if parts.complete():
        shown = [item["id"] for item in parts.payloads()]
        if sorted(shown) != sorted(listed):
            raise Refusal("register_differs")
        state.frozen = True
        parts = None
    state.subject_parts = parts


def token(state, event):
    body = event["body"]
    if body["act"] == "bound":
        _bound(state, event)
    elif body["dispatch"] in state.dispatches:
        _try_again(state, event)
    else:
        _issued(state, event)


def dispatch_closed(state, event):
    """A dispatch ends. A first failure is the coordinator's to say; a second is ended by the person's act alone."""
    body = event["body"]
    made = _dispatch(state, body)
    if made.closed is not None:
        raise Refusal("already_closed", dispatch=made.id)
    if body["token"] != made.token:
        raise Refusal("token_differs", dispatch=made.id)
    if body["how"] == "failed" and (made.failures or made.agent in state.gave_up):
        raise Refusal("second_failure", dispatch=made.id)
    if (body["how"] == "given_up") != (made.agent in state.gave_up):
        raise Refusal("give_up_differs", dispatch=made.id)
    made.closed, made.left = body["how"], body["left"]


def gave_up(state, event):
    """The person gives a role up, on its second failure."""
    body = event["body"]
    made = _dispatch(state, body)
    if made.closed is not None:
        raise Refusal("already_closed", dispatch=made.id)
    if not made.failures:
        raise Refusal("not_a_second_failure", dispatch=made.id)
    if body["agent"] in state.gave_up:
        raise Refusal("role_given_up")
    for about in body["subjects"]:
        runstate.known_about(state, about)
    state.gave_up[body["agent"]] = body


def read(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    if body["token"] != event["by"]["token"]:
        raise Refusal("token_differs")
    runstate.known_source(state, body["source"])
    state.tokens[body["token"]].reads.add((body["source"], body["page"]))


def owner_acceptance(state, event):
    body = event["body"]
    for about in body["subjects"]:
        runstate.known_about(state, about)
    parts = _with_part(state.owner_parts, body, body["subjects"])
    if parts.complete():
        state.owner_acceptances.append({
            name: body[name] for name in ("owner", "accepted_by", "relation", "date")})
        state.owner_acceptances[-1]["subjects"] = parts.payloads()
        parts = None
    state.owner_parts = parts


def instruction(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    runstate.new_id(state, body["id"])
    runstate.known_source(state, body["source"])
    state.ids.add(body["id"])
    state.instructions[body["id"]] = body


def draft(state, event):
    body, dispatch = event["body"], runstate.agent_call(state, event)
    runstate.new_id(state, body["id"])
    for name in body["findings"]:
        if runstate.finding_of(state, name).status not in runstate.PRINTED:
            raise Refusal("not_printed", finding=name)
    if (body["round"] == 2) != (state.returned is not None):
        raise Refusal("round_differs", round=body["round"])
    state.ids.add(body["id"])
    state.drafts[body["id"]] = runstate.Draft(
        body["id"], dispatch.agent, body["slot"], body["findings"], body["text"], body["round"])


def review(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    if runstate.finding_of(state, body["finding"]).status not in runstate.PRINTED:
        raise Refusal("not_printed", finding=body["finding"])
    if body["finding"] in state.reviews:
        raise Refusal("already_reviewed", finding=body["finding"])
    state.reviews[body["finding"]] = body


def moved(state, event):
    body = event["body"]
    made = runstate.finding_of(state, body["finding"])
    if state.reviews.get(made.id, {}).get("act") != "changes_nothing":
        raise Refusal("not_reviewed_so", finding=made.id)
    if made.moved:
        raise Refusal("already_moved", finding=made.id)
    _known_drafts(state, body["dropped"])
    made.moved = True
    for name in body["dropped"]:
        state.drafts[name].dropped = True


def returned(state, event):
    body = event["body"]
    runstate.agent_call(state, event)
    if state.returned is not None:
        raise Refusal("already_returned")
    for name in body["findings"]:
        runstate.finding_of(state, name)
    _known_drafts(state, body["drafts"])
    state.returned = body
    for name in body["drafts"]:
        state.drafts[name].returned = True


def render(state, event):
    body = event["body"]
    if body["number"] != len(state.renders) + 1:
        raise Refusal("number_differs", stored=len(state.renders))
    state.renders.append(body)
    state.rendered_on = event["at"][:10]


def refusal(state, event):
    body = event["body"]
    counted = state.refusals.setdefault((body["tool"], body["code"], body["attested"]), [0, 0])
    counted[0] += 1


def refusal_count(state, event):
    body = event["body"]
    counted = state.refusals.setdefault((body["tool"], body["code"], body["attested"]), [0, 0])
    counted[1] = max(counted[1], body["count"])


def noted(state, event):
    state.notes.append((event["type"], event["body"]))


def _with_part(pending, body, payload, again=False):
    """The parts recorded so far with this one added: a new set when the list hash changed."""
    if pending is None or pending.sha256 != body["list_sha256"]:
        pending = runstate.Parts(body["list_sha256"], body["parts"])
    if pending.parts != body["parts"]:
        raise Refusal("parts_differ", parts=pending.parts)
    if body["part"] in pending.got and not again:
        raise Refusal("part_recorded", part=body["part"])
    got = {part: list(items) for part, items in pending.got.items()}
    got.setdefault(body["part"], []).extend(payload)
    return runstate.Parts(pending.sha256, pending.parts, got)


def _added(state, name):
    if name not in state.added_questions:
        raise Refusal("unknown_question", question=name)
    return state.added_questions[name]


def _known_drafts(state, names):
    for name in names:
        if name not in state.drafts:
            raise Refusal("unknown_draft", draft=name)


def _dispatch(state, body):
    if body["dispatch"] not in state.dispatches:
        raise Refusal("unknown_dispatch", dispatch=body["dispatch"])
    made = state.dispatches[body["dispatch"]]
    if (body["agent"], body["phase"]) != (made.agent, made.phase):
        raise Refusal("dispatch_differs", dispatch=made.id)
    return made


def _bound(state, event):
    body = event["body"]
    if body["id"] not in state.tokens or state.tokens[body["id"]].dispatch != body["dispatch"]:
        raise Refusal("token_unknown")
    made = state.tokens[body["id"]]
    if made.agent_id is not None:
        raise Refusal("token_bound")
    made.agent_id, made.last_at = body["agent_id"], event["at"]


def _new_token(state, event):
    body = event["body"]
    state.ids.add(body["id"])
    state.tokens[body["id"]] = runstate.Token(
        body["id"], body["dispatch"], body["agent"], body["sha256"], body["model"], event["at"], event["at"])


def _issued(state, event):
    """A new dispatch, or the one reissue of a failed one."""
    body = event["body"]
    runstate.new_id(state, body["id"])
    runstate.new_id(state, body["dispatch"])
    if body["agent"] in state.gave_up:
        raise Refusal("role_given_up")
    waiting = [made for made in state.dispatches.values() if made.closed == "failed" and made.reissued_by is None
               and (made.agent, made.phase) == (body["agent"], body["phase"])]
    failures = 0
    if body["reissue_of"] is not None:
        before = [made for made in waiting if made.id == body["reissue_of"]]
        if not before:
            raise Refusal("not_to_reissue", dispatch=body["reissue_of"])
        failures = before[0].failures + 1
        before[0].reissued_by = body["dispatch"]
    elif any(not made.batch or set(made.batch) & set(body["batch"]) for made in waiting):
        raise Refusal("reissue_not_named", dispatch=waiting[0].id)
    _new_token(state, event)
    state.ids.add(body["dispatch"])
    state.dispatches[body["dispatch"]] = runstate.Dispatch(
        body["dispatch"], body["agent"], body["phase"], body["batch"], body["id"], body["reissue_of"], failures)


def _try_again(state, event):
    """A fresh token for a reissue that failed again, when the person says to try again. It drops nothing."""
    body = event["body"]
    made = _dispatch(state, body)
    runstate.new_id(state, body["id"])
    if made.closed is not None:
        raise Refusal("already_closed", dispatch=made.id)
    if not made.failures:
        raise Refusal("dispatch_open", dispatch=made.id)
    if made.agent in state.gave_up:
        raise Refusal("role_given_up")
    if body["reissue_of"] != made.reissue_of or not set(body["batch"]) <= set(made.batch):
        raise Refusal("dispatch_differs", dispatch=made.id)
    _new_token(state, event)
    made.token = body["id"]


HANDLERS = {
    "consent": consent, "route": route, "route_confirmed": route_confirmed, "scope": scope, "setting": setting,
    "scan_chosen": scan_chosen, "scan_item": scan_item,
    "source": source, "source_refused": source_refused, "source_described": source_described, "source_period": source_period, "read_back": read_back, "import": imported,
    "question": question, "question_challenge": question_challenge, "question_answer": question_answer,
    "answer": answer, "answer_refused": answer_refused, "demonstration": demonstration, "subject": subject,
    "crosscheck": crosscheck, "subjects_confirmed": subjects_confirmed, "subject_late": subject_late, "token": token,
    "dispatch_closed": dispatch_closed, "gave_up": gave_up, "read": read, "owner_acceptance": owner_acceptance,
    "instruction": instruction, "draft": draft, "review": review, "moved": moved, "return": returned,
    "render": render, "refusal": refusal, "refusal_count": refusal_count, "key_replaced": noted, "folder": noted,
    "project_items": noted, "ignore_rewritten": noted,
}
