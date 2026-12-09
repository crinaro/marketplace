"""The agents' tools that write a subject, a question, a point or an instruction found (design 5.1, 7.1, 7.3, 9; RDC-9, AIR-1, AIR-2).

Each builds one event's body from flat arguments, puts every free text through the same checks, and records it; the order of
work refuses what is out of turn. IDs are the helper's: no argument sets one. Lists that run along each other stand for the
records the arguments cannot hold, one for each point. `done` and `ours` are shared with the tools that write findings.
"""

from airpath import arguments, questions, runplan, subjects
from readiness import caps, citations, cleantext, obligations, schema
from readiness.refusal import Refusal

POINTS_PHASE = "map_answer"
EXCHANGES = (questions.STEP, questions.SUBJECT, questions.PAIR)


def done(session, call, what):
    """What a write returns: the ID, and how much the dispatch still owes."""
    call.result.say("Recorded: %s." % what)
    if call.dispatch.closed is not None:
        return call.result.say("Nothing is left to do: this dispatch is closed.")
    return call.result.say("Left to do: %d." % len(obligations.left_of(call.dispatch, session.flow.left())))


def one_of(given, first, second, code):
    """Refuse unless exactly one of two arguments is there."""
    if (given[first] is None) == (given[second] is None):
        raise Refusal(code, neither=given[first] is None)


def ours(given, *names):
    """Texts of an agent's own, for the checks every free text goes through."""
    limits = {"reason": schema.REASON.limit, "text": schema.REASON.limit, "missing": schema.QUOTE.limit,
              "would_change": schema.WORDS.limit}
    return [(name, given[name], limits[name], True) for name in names]


# subjects


def subject_propose(session, call, given):
    register = runplan.register(session.state)
    points = [point["id"] for point in session.state.crosscheck or ()]
    answering = call.dispatch.phase == POINTS_PHASE
    if answering and given["answers"] is None:
        raise Refusal("point_not_named")
    session.check_texts([("label", given["label"], cleantext.LABEL_LIMIT, False)])
    more = {"answers": given["answers"], "points": points, "last": bool(given["last"])}
    if given["act"] == "propose":
        if given["kind"] is None or given["label"] is None:
            raise Refusal("argument_missing", argument="kind" if given["kind"] is None else "label")
        body = subjects.propose(register, given["kind"], given["label"], given["order"], **more)
    elif given["subject"] is None:
        raise Refusal("argument_missing", argument="subject")
    elif given["act"] == "change":
        body = subjects.change(register, given["subject"], given["label"], given["order"], **more)
    else:
        body = subjects.withdraw(register, given["subject"], **more)
    if (answering or body["last"]) and not _steps_after(register, body):
        raise Refusal("register_needs_a_step")
    session.record("subject", body, call)
    return done(session, call, body["id"])


def _steps_after(register, body):
    """Whether a step is in the register once this is recorded."""
    others = [item["id"] for item in register["subjects"] if item["kind"] == subjects.STEP and item["id"] != body["id"]]
    return bool(others) or (body["kind"] == subjects.STEP and body["act"] != "withdraw")


def crosscheck_record(session, call, given):
    rows = arguments.together(given, ("texts", "subjects", "sources", "missing"))
    first = int(session.next_id("point").split("-")[1])
    points = []
    for at, row in enumerate(rows):
        one_of({"source": row["sources"], "missing": row["missing"]}, "source", "missing", "point_needs_source_or_missing")
        session.check_texts(ours({"reason": row["texts"], "missing": row["missing"]}, "reason", "missing"))
        points.append({"id": cleantext.make_id("point", first + at), "subject": row["subjects"], "text": row["texts"],
                       "source": row["sources"], "missing": row["missing"]})
    session.record("crosscheck", {"points": points}, call)
    return done(session, call, "%d points" % len(points))


# questions


def _question_body(act, **more):
    names = ("id", "text", "topic", "per", "answer_kind", "set_sha256", "order", "question", "pair")
    return dict(dict.fromkeys(names), act=act, **more)


def _checked_question(session, standing, text, per, topic):
    """An added question's text by the set's own rule, and what every text goes through."""
    def seen(value):
        hit = session.checks_of_text().detector(value)
        if hit is not None:
            raise Refusal("detector_hit", field="text", rule=hit)

    return questions.check_added(session.parts.questions, standing, text, per, topic,
                                 lambda value: cleantext.clean(value, schema.STATEMENT.limit), seen)


def question_propose(session, call, given):
    if given["act"] == "order":
        return _order(session, call, given)
    if given["act"] == "pair":
        return _pair(session, call, given)
    for name in ("text", "topic", "per"):
        if given[name] is None:
            raise Refusal("argument_missing", argument=name)
    made = _checked_question(session, runplan.added(session.state), given["text"], given["per"], given["topic"])
    made = made._replace(id=session.next_id("question"), answer_kind=given["answer_kind"] or made.answer_kind)
    session.record("question", _question_body("add", id=made.id, text=made.text, topic=made.topic, per=made.per,
                                              answer_kind=made.answer_kind,
                                              set_sha256=session.rules.run_hash(session.state, (made,))), call)
    return done(session, call, made.id)


def _pair(session, call, given):
    same = [q.id for q in session.parts.questions.questions if q.topic == questions.SAME_TOPIC]
    if len(given["pair"]) != 2 or None in given["pair"]:
        raise Refusal("pair_wrong_shape")
    labels = [cleantext.label(label) for label in given["pair"]]
    session.check_texts([("pair", label, cleantext.LABEL_LIMIT, False) for label in labels])
    known = {runplan.pair_id(made["pair"]) for made in session.state.question_pairs}
    if runplan.pair_id(labels) in known or cleantext.label_id(labels[0]) == cleantext.label_id(labels[1]):
        raise Refusal("pair_repeated")
    if len(known) >= questions.MOST_PAIRS:
        raise Refusal("too_many_pairs", limit=questions.MOST_PAIRS)
    session.record("question", _question_body("pair", question=same[0], pair=labels), call)
    return done(session, call, "the pair")


def _order(session, call, given):
    """The order of the questions inside an exchange: the whole of each exchange it touches, and of no other question."""
    added = runplan.added(session.state)
    order = given["order"]
    if not order or None in order or len(set(order)) != len(order):
        raise Refusal("order_not_allowed")
    placed = 0
    for per in EXCHANGES:
        listed = session.rules.exchange_ids(per, added)
        named = [name for name in order if name in listed]
        placed += len(named)
        if named:
            questions.check_order(session.parts.questions, per, named, added)
    if placed != len(order):
        raise Refusal("order_not_allowed")
    session.record("question", _question_body("order", order=order), call)
    return done(session, call, "the order")


def question_challenge(session, call, given):
    objected = given["act"] == "objected"
    if objected:
        one_of(given, "source", "missing", "challenge_needs_source_or_missing")
    elif any(given[name] is not None for name in ("reason", "source", "missing")):
        raise Refusal("nothing_to_say")
    session.check_texts(ours(given, "reason", "missing"))
    made = session.next_id("objection")
    session.record("question_challenge", {"id": made, "question": given["question"], "act": given["act"],
                                          "reason": given["reason"], "source": given["source"],
                                          "missing": given["missing"]}, call)
    return done(session, call, made)


def answer_question(session, call, given):
    state = session.state
    if given["act"] not in ("reworded", "withdrawn", "held") or given["revision"] is not None:
        raise Refusal("answer_not_allowed")
    if (given["act"] == "reworded") != (given["text"] is not None):
        raise Refusal("answer_not_as_said")
    made = [asked for asked in state.added_questions.values() if (asked.objection or {}).get("id") == given["challenge"]]
    if not made:
        raise Refusal("unknown_challenge")
    asked, sha256 = made[0], None
    if given["text"] is not None:
        others = tuple(question for question in runplan.added(state) if question.id != asked.id)
        _checked_question(session, others, given["text"], asked.body["per"], asked.body["topic"])
        sha256 = questions.run_hash(session.parts.questions, [
            question._replace(text=given["text"]) if question.id == asked.id else question
            for question in runplan.added(state)])
    session.record("question_answer", {"objection": given["challenge"], "question": asked.id, "act": given["act"],
                                       "reason": given["reason"], "text": given["text"], "set_sha256": sha256}, call)
    return done(session, call, given["challenge"])


def instruction_report(session, call, given):
    """An instruction found in a text: what it stands in, its words as the page has them, and what it asks for."""
    state, source, quote = session.state, given["source"], given["quote"]
    if quote is None and given["what"] is None:
        raise Refusal("instruction_says_nothing")
    limit = caps.CAPS["instruction_reports"][0]
    if sum(made["source"] == source for made in state.instructions.values()) >= limit:
        raise Refusal(caps.CAPS["instruction_reports"][1], limit=limit)
    session.check_texts([("quote", quote, schema.QUOTE.limit, False), ("what", given["what"], schema.QUOTE.limit, False)])
    body = dict.fromkeys(("source", "page", "quote", "start", "end", "span_sha256"))
    if quote is not None:
        if source is None:
            raise Refusal("argument_missing", argument="source")
        found = citations.resolve({"source": source, "page": given["page"], "quote": quote, "stance": citations.SUPPORTS},
                                  session.material.sources(state, [source], call.budget))
        kept = citations.for_store(found, session.role_only)
        body = {name: kept[name] for name in body}
    made = session.next_id("instruction")
    session.record("instruction", dict(body, id=made, source=source, page=body["page"] or given["page"],
                                       what=given["what"]), call)
    return done(session, call, made)

