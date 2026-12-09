"""The agents' tools that write a finding, a challenge, an answer or a check (design 5.1, 7.2, 7.3; RDC-2, TM-3 to TM-5).

Each builds one event's body from flat arguments, puts every free text through the same checks, and records it; the order of
work refuses what is out of turn. IDs, revisions, rounds and tags are the helper's: no argument sets one. Lists that run along
each other stand for the records the arguments cannot hold: one for each citation, one for each part.
"""

from airpath import agentwrites, arguments, kinds, runplan
from readiness import citations, cleantext, rules, runstate
from readiness.refusal import Refusal

REJOIN_PHASES = ("rejoin", "funding_rejoin")
CONTENT = ("statement", "result", "basis", "reason", "citations", "parts", "tags")


def _content(given):
    """What an author says of a finding, as the script check reads it."""
    cited = arguments.together(given, ("sources", "pages", "quotes", "stances", "cited_for"))
    parts = arguments.together(given, ("parts", "part_states", "part_texts"))
    if any(row["quotes"] is None for row in cited):
        raise Refusal("argument_missing", argument="quotes")
    if any(row["part_states"] is None for row in parts):
        raise Refusal("argument_missing", argument="part_states")
    return {
        "statement": given["statement"], "result": given["result"], "basis": given["basis"] or rules.NONE,
        "reason": given["reason"],
        "citations": [{"source": row["sources"], "page": row["pages"], "quote": row["quotes"],
                       "stance": row["stances"] or citations.SUPPORTS, "part": row["cited_for"]} for row in cited],
        "parts": [{"name": row["parts"], "state": row["part_states"], "text": row["part_texts"]} for row in parts]}


def _context(session, call, given):
    return session.context([name for name in given["sources"] if name is not None], call.budget)


def finding_propose(session, call, given):
    author, kind = runstate.role(call.caller.agent), given["kind"]
    if kind not in kinds.AUTHORS[author]:
        raise Refusal("kind_not_yours", kind=kind)
    if kinds.wave_of(kind) != runplan.WAVES[call.dispatch.phase]:
        raise Refusal("kind_not_in_this_wave", kind=kind)
    proposed = dict(_content(given), kind=kind, subject=given["subject"], key=given["key"])
    body = rules.check_finding(proposed, _context(session, call, given))
    made = session.next_id("finding")
    session.record("finding", dict(body, id=made, last=bool(given["last"]), token=call.token.id,
                                    dispatch=call.dispatch.id), call)
    return agentwrites.done(session, call, made)


def finding_revise(session, call, given):
    """A new text for a challenged finding; what it is about stays."""
    made = runstate.finding_of(session.state, given["finding"])
    if made.author != call.dispatch.agent:
        raise Refusal("not_the_author", finding=made.id)
    runstate.in_batch(call.dispatch, made)
    filed = {"kind": made.kind, "subject": made.subject, "key": made.key}
    body = rules.check_revision(filed, _content(given), _context(session, call, given))
    content = {name: body[name] for name in CONTENT}
    session.record("revision", dict(content, finding=made.id, revision=made.revision + 1, challenge=given["challenge"],
                                    token=call.token.id, dispatch=call.dispatch.id), call)
    return agentwrites.done(session, call, "%s revision %d" % (made.id, made.revision))


def challenge_file(session, call, given):
    """An objection, or that the finding was examined: the first needs a source or a missing one and what would change the
    result; the second, that this token read every page the finding cites."""
    state = session.state
    made = runstate.finding_of(state, given["finding"])
    runstate.in_batch(call.dispatch, made)
    first_look = call.dispatch.phase in REJOIN_PHASES
    if given["act"] == "objected":
        agentwrites.one_of(given, "source", "missing", "challenge_needs_source_or_missing")
        for name in ("text", "would_change", "would_change_to"):
            if given[name] is None:
                raise Refusal("challenge_needs", argument=name)
    elif any(given[name] is not None for name in ("text", "source", "missing", "would_change", "would_change_to")):
        raise Refusal("nothing_to_say")
    else:
        reads = [{"token": call.token.id, "source": source, "page": page}
                 for source, page in state.tokens[call.token.id].reads]
        citations.check_examined(made.content["citations"], reads, call.token.id, bool(state.sources or state.answers))
    session.check_texts(agentwrites.ours(given, "text", "missing", "would_change"))
    name = session.next_id("challenge")
    session.record("challenge", {
        "id": name, "finding": made.id, "revision": made.revision, "act": given["act"], "text": given["text"],
        "source": given["source"], "missing": given["missing"], "would_change": given["would_change"],
        "would_change_to": given["would_change_to"], "needs_person": bool(given["needs_person"]),
        "first_look": first_look}, call)
    return agentwrites.done(session, call, name)


def challenge_answer(session, call, given):
    """The answer to an objection to a finding, to a point of the cross-check, or to an objection to an added question."""
    name, act = given["challenge"], given["act"]
    session.check_texts(agentwrites.ours(given, "reason"))
    if name.startswith(cleantext.ID_PREFIXES["objection"] + "-"):
        return agentwrites.answer_question(session, call, given)
    if act not in (("accepted", "held") if name.startswith(cleantext.ID_PREFIXES["point"] + "-")
                   else ("accepted", "revised", "held")):
        raise Refusal("answer_not_allowed")
    if (act == "revised") != (given["revision"] is not None) or given["text"] is not None:
        raise Refusal("answer_not_as_said")
    record = session.state.challenges.get(name)
    session.record("challenge_answer", {"challenge": name, "finding": record.finding if record else None, "act": act,
                                        "reason": given["reason"], "revision": given["revision"]}, call)
    return agentwrites.done(session, call, name)


def challenge_rejoin(session, call, given):
    record = session.state.challenges.get(given["challenge"])
    if record is None:
        raise Refusal("unknown_challenge")
    session.check_texts(agentwrites.ours(given, "reason"))
    session.record("challenge_rejoin", {
        "challenge": record.id, "finding": record.finding, "revision": session.state.findings[record.finding].revision,
        "act": given["act"], "reason": given["reason"]}, call)
    return agentwrites.done(session, call, record.id)


def check_record(session, call, given):
    made = runstate.finding_of(session.state, given["finding"])
    if given["act"] == "refused" and given["reason"] is None:
        raise Refusal("argument_missing", argument="reason")
    session.check_texts(agentwrites.ours(given, "reason"))
    session.record("check", {"finding": made.id, "revision": made.revision, "act": given["act"], "reason": given["reason"],
                             "recheck": made.decision is not None}, call)
    return agentwrites.done(session, call, made.id)
