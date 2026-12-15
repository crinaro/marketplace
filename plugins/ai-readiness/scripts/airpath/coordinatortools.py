"""The coordinator's eleven tools as the host lists them, and the three that send, close and list (design 5.1, 5.5, 6, 7.3).

`token_issue` is the only place a token's text is returned: the brief is composed here, whole, and the store keeps a hash.
`dispatch_close` ends what the host reports as over, once for each dispatch. `files_list` says what deletion would take and
what it cannot reach, and needs no run.
"""

import functools

from airpath import (acts, acttable, answertool, findingstool, personview, questions, rendertool, saying, scanacts,
                     sourcestool, starttool, statetool)
from airpath.saying import Section, words
from readiness import purge, schema
from readiness.refusal import Refusal

COORDINATOR = "coordinator"
FAILED = "failed"
ID_LENGTH = 20


# dispatches


def token_issue(session, call, given):
    """A token for what is due of an agent, or anew for a dispatch that ended short twice, as the whole of its brief."""
    if (given["agent"] is None) == (given["again"] is None):
        raise Refusal("agent_or_again")
    missing = bool(given["missing_model"])
    if given["again"]:
        made = session.run.try_again(given["again"], call.by, session.last_calls.get(given["again"]), missing)
    else:
        made = session.run.issue(given["agent"], call.by, missing)
    held, token = session.state.dispatches[made.dispatch], session.state.tokens[made.token]
    batch = token_batch(session, made.token)
    call.result.say("agent: %s" % held.agent).say("model: %s" % token.model).say("dispatch: %s" % held.id)
    call.result.say("The brief, whole, to the line before the end:")
    call.result.say(brief(made.text, held.phase, batch))
    return call.result.say("End of the brief.")


def token_batch(session, token):
    """The findings a token names."""
    issued = [event["body"] for event in session.run.store.events_by_type("token")
              if event["body"]["id"] == token and event["body"]["act"] == "issued"]
    return issued[0]["batch"]


def brief(text, phase, batch):
    """What an agent is sent: the token, the phase, the IDs, and nothing else."""
    lines = ["Token: " + text, "Phase: " + phase]
    return "\n".join(lines + (["IDs: " + ", ".join(batch)] if batch else []))


def dispatch_close(session, call, given):
    """End a dispatch the host reports as over with something left."""
    session.run.close_failed(given["dispatch"], call.by, session.last_calls.get(given["dispatch"]))
    made = session.state.dispatches[given["dispatch"]]
    left = session.flow.left().get(made.agent, [])
    return call.result.say("Closed: %s, %d left. Next: token_issue, agent: %s." % (made.id, len(left), made.agent)
                           if left else "Closed: %s. Next: state." % made.id)


def group_take_out(session, call, given):
    """A group the person rejected at the prompt (the path's steps, the baseline's figures or a topic), and the finding they
    want out if they named one (RDC-12). Only a group `state` offers now can be rejected; it is not composed again as it was,
    and that finding is confirmed alone."""
    offered = [item for item in acts.open_acts(personview.view(session, call), "confirm_group")
               if item.arguments.get("list") == given["list"]]
    if not offered:
        raise Refusal("no_such_group")
    members = [text.split(" ", 1)[0] for item in offered for text in item.arguments["findings"]]
    if given["finding"] is not None and given["finding"] not in members:
        raise Refusal("not_in_group", finding=given["finding"])
    session.record("group_rejected", {"list": given["list"], "finding": given["finding"]}, call)
    return call.result.say("Recorded: the group %s is not shown again as it was%s. Next: state." % (
        given["list"], "" if given["finding"] is None else "; %s is confirmed on its own" % given["finding"]))


# what is ours


def files_list(session, call, given):
    """What deletion would take, what stays, what could not go, and what it does not reach."""
    texts, found = session.parts.texts, purge.files_list(session.layout)
    ours = ["%s | %d bytes" % item for item in found.ours]
    sections = [Section((words(texts.fill("delete.wrote", n=len(ours))),))]
    sections += [Section((part,)) for part in saying.chunks("ours", ours)]
    sections += _named("Not written by this plugin, and not taken:", "not ours", found.not_ours)
    sections += _named("Cannot be taken:", "cannot go", ["%s | %s" % item for item in found.could_not])
    sections.append(Section(tuple(saying.fixed(texts, "delete.your_copies") + not_reached(texts))))
    saying.put(call, sections, given["page"])
    return call.result


def _named(text, name, listed):
    if not listed:
        return []
    return [Section((words(text),))] + [Section((part,)) for part in saying.chunks(name, listed)]


def not_reached(texts):
    """What deletion does not reach, as parts."""
    return saying.fixed(texts, "delete.reaches") + [words("- " + text) for text in texts.not_reached()]


NOTHING = {"type": "object", "additionalProperties": False, "required": [], "properties": {}}
PAGE = {"type": "integer", "minimum": 1, "maximum": 9999, "description": "Which page; the first when left out."}
PAGED = {"type": "object", "additionalProperties": False, "required": [], "properties": {"page": PAGE}}
FINDINGS = {"type": "object", "additionalProperties": False, "required": [], "properties": {
    "finding": {"type": "string", "maxLength": ID_LENGTH, "description": "One finding's ID; every finding when left out."},
    "page": PAGE}}
ANSWER = {"type": "object", "additionalProperties": False, "required": ["state", "role", "date"], "properties": {
    "question": {"type": "string", "maxLength": 60, "description": "The ID of the question it answers."},
    "need": {"type": "string", "maxLength": ID_LENGTH, "description": "Or of the need it answers."},
    "state": {"type": "string", "enum": questions.OUTCOMES, "maxLength": 20,
              "description": "answered and not_done carry a text (for not_done, the reason); the others none."},
    "text": {"type": "string", "maxLength": answertool.TEXT_LENGTH, "description": "Their words, as they said them."},
    "role": {"type": "string", "maxLength": schema.ROLE.limit, "description": "The role of whoever said it."},
    "date": {"type": "string", "maxLength": 10, "description": "Year-month-day."},
    "item": {"type": "integer", "minimum": 1, "maximum": questions.MOST_STEPS, "description": "The step, as state gives it."},
    "subject": {"type": "string", "maxLength": ID_LENGTH, "description": "The subject, as state gives it."},
    "labels": {"type": "array", "items": {"type": "string", "maxLength": 60}, "maxItems": 2,
               "description": "The two of a pair, as state gives them or as the person names them."},
    "follow_up": {"type": "boolean", "description": "Yes when it adds to an answer already recorded."},
    "last_item": {"type": "boolean", "description": "Yes when the person said this step is the last."},
    "names": {"type": "array", "items": {"type": "string", "maxLength": 60}, "maxItems": questions.MOST_NAMES,
              "description": "For 1a only: each program, site or tool the person named, in their words."},
    "referral": {"type": "string", "maxLength": schema.ROLE.limit,
                 "description": "With not_known only: the role the person said would know."}}}
TOKEN = {"type": "object", "additionalProperties": False, "required": [], "properties": {
    "agent": {"type": "string", "maxLength": 120, "description": "The scoped agent name, as state gives it."},
    "again": {"type": "string", "maxLength": ID_LENGTH, "description": "Or a dispatch that ended short twice, when the person "
                                                                      "says to try again."},
    "missing_model": {"type": "boolean", "description": "Yes when the app had no such model the first time."}}}
TAKE_OUT = {"type": "object", "additionalProperties": False, "required": ["list"], "properties": {
    "list": {"type": "string", "maxLength": 20, "description": "The check code of the group the person rejected."},
    "finding": {"type": "string", "maxLength": ID_LENGTH, "description": "The finding they want out, if they named one."}}}
CLOSE = {"type": "object", "additionalProperties": False, "required": ["dispatch", "how"], "properties": {
    "dispatch": {"type": "string", "maxLength": ID_LENGTH, "description": "The dispatch's ID."},
    "how": {"type": "string", "enum": (FAILED,), "maxLength": 20, "description": "failed: the host says the agent ended."}}}


@functools.lru_cache(maxsize=None)
def tools():
    """The twelve, as a `session.Session` takes them."""
    state = dict(PAGED, properties={"page": PAGE, "act": {
        "type": "string", "enum": tuple(acttable.table()), "maxLength": 60,
        "description": "One of the person's acts: every call of it that may be sent now, with its arguments."},
        "account": {"type": "array", "default": None, "maxItems": scanacts.ACCOUNT_SENT,
                    "items": {"type": "string", "maxLength": scanacts.ACCOUNT_NAME},
                    "description": "With act scan_choice only: the names of the connectors of the person's Claude account that "
                    "this session can use, from its own list, as it lists them; an empty list when it has none."}})
    return {
        "start": (NOTHING, starttool.start, "Opens the assessment of this project, or makes the first, and returns what a "
                  "person should know before agreeing to anything.", COORDINATOR),
        "state": (state, statetool.state, "Says where the run stands and returns what is due next, in order, with the exact "
                  "arguments of each act.", COORDINATOR),
        "folder_list": (PAGED, sourcestool.folder_list, "The two input folders: names and sizes of the files a consent "
                        "covers, counts of the rest; each file is read only to fingerprint it.", COORDINATOR),
        "sources_register": (NOTHING, sourcestool.sources_register, "Reads the consented files in order, as far as its time "
                             "goes, and says how many remain.", COORDINATOR),
        "answer_record": (ANSWER, answertool.answer_record, "Records one answer of a person to one question or need.",
                          COORDINATOR),
        "questions_list": (PAGED, findingstool.questions_list, "Lists the questions of this run and the objections to those "
                           "added.", COORDINATOR),
        "findings_list": (FINDINGS, findingstool.findings_list, "Returns findings whole, each with its challenges and both "
                          "positions of a dispute.", COORDINATOR),
        "token_issue": (TOKEN, token_issue, "Returns a scoped agent name, a model and a brief for one dispatch that is due.",
                        COORDINATOR),
        "dispatch_close": (CLOSE, dispatch_close, "Ends a dispatch whose agent ended with something left, once.",
                           COORDINATOR),
        "group_take_out": (TAKE_OUT, group_take_out, "Records that the person rejected a group (the path, the baseline or one "
                           "topic), and the finding they want out of it; the group comes again without it, or not at all.", COORDINATOR),
        "render": (NOTHING, rendertool.render, "Writes the report and the evidence file of this run.", COORDINATOR),
        "files_list": (PAGED, files_list, "Lists what this plugin wrote here, and what deleting it would not reach.",
                       COORDINATOR),
    }
