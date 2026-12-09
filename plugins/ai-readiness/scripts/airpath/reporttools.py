"""The agents' five tools over the report, and what a report is made with (design 5.1, 8.2 to 8.4; AIR-10, TM-6, TM-7).

The writer reads what may be spoken of and files its lines, each checked and refused alone; the reader reads the draft,
records what each finding changes, and may return lines once. A finding recorded as changing nothing is moved by the same
call. `facts` and `view` are what `render` builds the report with too.
"""

import functools
import json
import os

from airpath import agentreads, agenttools, agentwrites, arguments, compose, review, shown
from readiness import cleantext, runstate, schema
from readiness.refusal import Refusal

PERSONA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "reference", "persona.json")
REVIEWER = "value-reviewer"
HASH_SHOWN = 12
MOST_LINES = 90


# what the report is made with


@functools.lru_cache(maxsize=None)
def persona(path=PERSONA):
    """The description of the report's reader, with where it comes from."""
    with open(path, "rb") as handle:
        return json.loads(handle.read().decode("utf-8"))


def view(session, state=None):
    """The report's view of the run, or of a state it would have."""
    return shown.View(session.state if state is None else state, session.parts.texts, session.parts.questions)


def owed_lines(parts):
    """`lines(state)` of the plan: what the writer owes, with the texts and questions that ship."""

    def lines(state):
        return compose.owed(shown.View(state, parts.texts, parts.questions))

    return lines


def facts(session, leftovers=0):
    """What the report says of the run and the state does not hold."""
    state, questions = session.state, session.parts.questions
    return shown.Facts(
        run=session.run.store.header["run"], date=session.today, version=session.parts.version,
        questions="%d (%s)" % (questions.version, session.rules.run_hash(state)[:HASH_SHOWN]), persona=persona(),
        deletion_date=shown.deletion_date(state, session.today), leftovers=leftovers)


# reading


def confirmed_findings(session, call, given):
    """The slots, the findings a line may rest on, and the labels of the register."""
    made = compose.for_writer(view(session))
    lines = ["slot %s | %s | %s" % (slot, ", ".join(findings) or "any of the findings below", "owed" if owed else "allowed")
             for slot, findings, owed in made["slots"]]
    for one in made["findings"]:
        lines += _finding(one)
    lines += ["label " + label for label in made["labels"]]
    return agentreads.paged(call, "findings", lines, given["page"])


def _finding(one):
    return [compose.as_line(one)] + ["%s part %s" % (one["finding"], part) for part in one["parts"]]


def report_read(session, call, given):
    """To the reader: who they read as, the draft, and what still needs a record. To the writer: what came back."""
    if runstate.role(call.caller.agent) == REVIEWER:
        lines = []
        for name, text in review.reading(view(session), facts(session)):
            lines += ["[" + name + "]"] + text.split("\n")
    else:
        lines = _back(session)
    return agentreads.paged(call, "report", lines, given["page"])


def _back(session):
    """Why the lines came back, the lines, and the findings they rest on."""
    made = review.back(view(session))
    lines = ["reason: " + made["reason"]]
    lines += ["%s %s (%s): %s" % (one["line"], one["slot"], ", ".join(one["findings"]), one["text"]) for one in made["lines"]]
    for one in made["findings"]:
        lines += _finding(one)
    return lines


# writing


def report_lines(session, call, given):
    """The writer's lines, those that are only allowed first, since the last one owed closes the dispatch. Each stands or is
    refused alone."""
    rows = list(enumerate(arguments.together(given, ("texts", "slots", "findings")), 1))
    if not rows:
        raise Refusal("argument_missing", argument="texts")
    rows.sort(key=lambda row: row[1]["slots"] not in (compose.OPENING, compose.DISPUTED))
    said = []
    for number, row in rows:
        try:
            said.append((number, "line %d: %s" % (number, _line(session, call, row))))
        except Refusal as refusal:
            session.run.refused(refusal, call.by, call.tool, call.dispatch.id)
            said.append((number, "line %d: refused: %s" % (number, refusal.code)))
    for _, text in sorted(said):
        call.result.say(text)
    return agentwrites.done(session, call, "%d lines" % sum("refused" not in text for _, text in said))


def _line(session, call, row):
    """One line, recorded: its ID."""
    named = [name for name in (row["findings"] or "").replace(",", " ").split() if name]
    body = compose.check_line(view(session), row["slots"], named, row["texts"])
    made = session.next_id("draft")
    session.record("draft", dict(body, id=made, round=1 + (session.state.returned is not None)), call)
    return made


def review_record(session, call, given):
    """What a finding changes, or that it changes nothing: then it is moved, and its lines with it, in the same call."""
    body = review.check_record(view(session), given["finding"], given["act"], given["would_change"], given["reason"])
    events = [("review", body)]
    moved = review.moved_body(view(session, session.run.tried(events, call.by).state), given["finding"])
    session.run.record_all(events + ([("moved", moved)] if moved else []), call.by)
    return agentwrites.done(session, call, "%s%s" % (body["finding"], ", moved to the evidence file" if moved else ""))


def report_return(session, call, given):
    """The one return: lines that stand, and what is wrong with them."""
    body = review.check_return(view(session), given["reason"], [name for name in given["lines"] if name],
                               [name for name in given["findings"] if name])
    cleantext.clean(body["reason"], schema.REASON.limit)
    session.record("return", body, call)
    return agentwrites.done(session, call, "the return")


LINES = {"type": "object", "additionalProperties": False, "required": ["token", "texts", "slots", "findings"], "properties": {
    "token": agenttools.TOKEN,
    "texts": {"type": "array", "items": {"type": "string", "maxLength": 240}, "maxItems": MOST_LINES,
              "description": "One sentence each."},
    "slots": {"type": "array", "items": {"type": "string", "enum": compose.SLOTS, "maxLength": agenttools.WORD_LENGTH},
              "maxItems": MOST_LINES, "description": "Along with texts: the slot of each."},
    "findings": {"type": "array", "items": {"type": "string", "maxLength": 200}, "maxItems": MOST_LINES,
                 "description": "Along with texts: the finding IDs it rests on, with a comma between them."}}}
REVIEW = {"type": "object", "additionalProperties": False, "required": ["token", "finding", "act"], "properties": {
    "token": agenttools.TOKEN, "finding": agenttools.FINDING,
    "act": {"type": "string", "enum": (review.CHANGES, review.NOTHING), "maxLength": agenttools.WORD_LENGTH},
    "would_change": {"type": "string", "maxLength": review.WORDS_LENGTH, "description": "With changes: what, one sentence."},
    "reason": {"type": "string", "maxLength": review.WORDS_LENGTH, "description": "With changes_nothing: why, one sentence."}}}
RETURN = {"type": "object", "additionalProperties": False, "required": ["token", "reason", "lines"], "properties": {
    "token": agenttools.TOKEN, "reason": {"type": "string", "maxLength": review.REASON_LENGTH,
                                          "description": "What is wrong with each line."},
    "lines": {"type": "array", "items": agenttools.ID, "maxItems": 64, "description": "The IDs of the lines returned."},
    "findings": {"type": "array", "items": agenttools.ID, "maxItems": 64, "description": "Findings whose lines return too."}}}

TOOLS = {
    "confirmed_findings": (agenttools.PAGED, confirmed_findings, "Lists the slots of the report and the findings a line may "
                           "rest on.", agenttools.AGENT),
    "report_read": (agenttools.PAGED, report_read, "Returns the draft to its reader, or to the writer the lines that came "
                    "back and why.", agenttools.AGENT),
    "report_lines": (LINES, report_lines, "Files the report's lines; each is accepted or refused alone.", agenttools.AGENT),
    "review_record": (REVIEW, review_record, "Records what one finding changes, or that it changes nothing.",
                      agenttools.AGENT),
    "report_return": (RETURN, report_return, "Returns lines to the writer, once in a run.", agenttools.AGENT),
}
