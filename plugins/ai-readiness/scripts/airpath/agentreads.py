"""The agents' reading tools (design 5.1 to 5.3, 7.2 to 7.4; RDC-8, TM-2).

What a tool returns is limited by the token of the call: an author sees its own findings, a challenger or the checker the
findings its dispatch names, and nobody another's. Everything that is not a count, an ID or a fixed word of ours is inside the
marks, in pages that fit a result. A page of a source is recorded as read before it is returned, once for each token.
"""

from airpath import agenttexts
from readiness import obligations, runstate, wrap
from readiness.refusal import Refusal

DUPLICATES = "duplication-analyst"
MAPPER = "path-mapper"
POINTS_PHASE = "map_answer"
NOTHING = "There is nothing to show."


def paged(call, name, lines, number):
    """These lines as one block, a page of them when they do not fit one result."""
    if not lines:
        return call.result.say(NOTHING)
    made = wrap.pages("\n".join(lines), call.result.limits)
    number = number or 1
    if number > len(made):
        raise Refusal("no_such_page", pages=len(made))
    return call.result.say("Page %d of %d." % (number, len(made))).data(name, made[number - 1])


def sources_index(session, call, given):
    return paged(call, "sources", agenttexts.sources(session.rules, session.state, session.role_only), given["page"])


def source_read(session, call, given):
    """One page. The result is whole before the read is recorded, so a page that could not be returned was not read."""
    source, number = given["source"], given["page"] or 1
    text, pages = session.material.page(session.state, source, number, call.budget)
    result = call.result.say("Page %d of %d of the source asked for." % (number, pages)).data("page %d" % number, text)
    result.text()
    if (source, number) not in session.state.tokens[call.token.id].reads:
        session.record("read", {"token": call.token.id, "source": source, "page": number, "pages": pages}, call)
    return result


def subjects_read(session, call, given):
    state = session.state
    lines = agenttexts.register(state)
    call.result.say("The register is confirmed." if state.frozen else "The register is not confirmed yet.")
    if runstate.role(call.caller.agent) == MAPPER and call.dispatch.phase == POINTS_PHASE:
        lines += agenttexts.points(state)
    if runstate.role(call.caller.agent) == DUPLICATES:
        lines += agenttexts.facts_prompts(state)
    return paged(call, "subjects", lines, given["page"])


def _span(session, call):
    """A citation's words: those kept, or in a run that keeps none the page's own, read again."""
    def words(cited):
        if cited["quote"] is not None:
            return cited["quote"]
        try:
            return session.material.span(session.state, cited, call.budget)
        except Refusal:
            return None
    return words


def _scope(call, held):
    """Of these findings, those a dispatch that goes by finding names."""
    if call.dispatch.phase not in obligations.BATCHED:
        return held
    return [made for made in held if made.id in call.dispatch.batch]


def own_findings(session, call, given):
    """What the author still owes, what it filed, and the objections to it."""
    state = session.state
    left = obligations.left_of(call.dispatch, session.flow.left())
    if call.dispatch.phase in obligations.FILING:
        lines = [agenttexts.joined("owed", agenttexts.named(kind or "funding"), "subject " + subject, "key " + key)
                 for kind, subject, key in left]
    else:
        lines = [agenttexts.joined("owed", "an answer to each objection to " + name) for name in left]
    mine = [made for made in state.findings.values() if made.author == call.dispatch.agent]
    for made in _scope(call, mine):
        lines += agenttexts.finding(made, _span(session, call))
        for record in runstate.objections_of(state, made):
            lines += [agenttexts.objection(record), agenttexts.answer(record)]
    return paged(call, "own findings", lines, given["page"])


def batch_findings(session, call, given):
    """The findings the token names: for a challenger with its own objections and their answers, for the checker with what a
    person decided."""
    state, span = session.state, _span(session, call)
    lines = []
    for name in call.dispatch.batch:
        made = runstate.finding_of(state, name)
        lines += agenttexts.finding(made, span)
        for record in runstate.challenges_of(state, made):
            if record.objected and record.challenger == call.dispatch.agent:
                lines += [agenttexts.objection(record), agenttexts.answer(record)]
        if made.decision is not None and runstate.role(call.dispatch.agent) == runstate.CHECKER:
            lines += agenttexts.decision(state, made)
    return paged(call, "findings", lines, given["page"])


def funding_candidates(session, call, given):
    """The candidates, in the helper's order, each with the finding it stands on."""
    lines = []
    for item in session.rules.candidates(session.state):
        lines.append(agenttexts.joined("candidate %d" % item["rank"], agenttexts.named(item["rule"]),
                                       "subject " + item["subject"], "key " + item["finding"]))
        lines += agenttexts.finding(session.state.findings[item["finding"]], _span(session, call))
    return paged(call, "candidates", lines, given["page"])


def questions_read(session, call, given):
    """The questions, and to the planner and the one who objected, the objections."""
    lines = agenttexts.question_lines(session.rules, session.state)
    return paged(call, "questions", lines + agenttexts.question_objections(session.state), given["page"])
