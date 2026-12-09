"""The report of a run about the person alone (AIR-14 at `3bfb39ce`; `OWN 2026-11-30 (just you or a group)`).

At its head, that the person chose just you (AIR-14), and the account with 12.9's just-you sentence beside it, whatever the
account, followed by R3 and R5 in its just-you words where the person said the account is their own (12.9, RDC-5). Until
AIR-13 is built it opens with the connections as the person named them, then a fixed sentence for each kind their answer
names and, once, what a kind can allow in general; there is no fixed set of connections (the owner, 2026-12-05; AI-SDLC
withdrew AIR-14's enumerated set the same day). Then the other answers and what one person is not asked, read *not checked*
(AIR-5, AIR-6); the limits without roles, RDC-3 in the words its row gives for one person, and that nobody else read it;
how it was made; and 12.4 last.

Review 386 (AIR-14): an answer, or a sentence chosen from it, prints only where an approved read-back covers that answer
(an answer's text is never changed: a correction is a new answer, which a read-back covers again); anything else reads
*not checked*. A typed answer prints only as `You said: "…"`, on one line, at most 300 characters, escaped and guarded.
Nothing here reads a setting or a file: every fact is the person's answer. Pure functions from the view to blocks.
"""

import re

from airpath import questions, reachreport, reportparts, shown
from airpath.pages import Block
from airpath.shown import WORDS, escape, guarded
from readiness import runstate
from readiness.refusal import Refusal

# The kinds of connection the question names, in its order, and the sentence each is given (alone-02, 11.0's 1b).
CONNECTIONS = (("email", "connect.email"), ("files and documents", "connect.files"), ("code", "connect.code"),
               ("calendar", "connect.calendar"), ("chat", "connect.chat"), ("the browser or the computer", "connect.browser"),
               ("databases", "connect.data"), ("another", "connect.other"))
CONNECTIONS_ID = "alone-02"
# The limits a run about the person alone leaves out: no role was named, no advisor ran it. Two are put in the words their
# rows give for one person: RDC-3's "by you", and RDC-16 without its clause about the organization.
NOT_TRUE_ALONE = ("limits.roles", "advisor.copy", "advisor.unenforced", "advisor.agreement")
INSTEAD = {"limits.supplied": "alone.supplied", "limits.session_typed": "alone.session_typed"}
# How a typed answer prints (AIR-14, review 386), and its longest.
YOU_SAID, SAID_MOST = 'You said: "%s"', 300
# 12.9's sentences a run about one person prints beside a personal account: R1, R2 and R4 never.
PERSONAL_ALONE = ("personal.r3", "alone.r5")
STATES = {questions.NOBODY: "nobody", questions.NOT_KNOWN: "not_known", questions.NOTHING: "nothing_said",
          questions.DECLINED: "declined", questions.NOT_DONE: "not_done"}


def blocks(view, facts, length=(0, 0)):
    """The report's blocks, in print order: the account, the connections, the other answers, the limits, how it was made,
    the closing."""
    return (opening(view, facts) + reach(view) + answers(view)
            + reportparts.statements(view, NOT_TRUE_ALONE + reachreport.leaving(view),
                                     dict(INSTEAD, **reachreport.instead(view)))
            + [Block("limits", "statement", "<p>%s</p>" % view.texts.fill_html("alone.no_review"))]
            + reportparts.method(view, facts, *length) + reportparts.closing(view))


def opening(view, facts):
    """The title, whose setup it speaks of and that the person chose it, the run, and the account with 12.9's just-you
    sentence beside it, and R3 and R5 after it where the account is personal."""
    texts, route = view.texts, runstate.route_of(view.state) or {}
    account = texts.fill_html("alone.account", holder=route.get("account_holder") or WORDS["not_known"],
                              service=route.get("service") or WORDS["not_known"],
                              contract=route.get("contract") or WORDS["not_known"])
    return [Block("head", "title", "<h1>%s</h1>" % texts.fill_html("alone.title")),
            Block("head", "text", "<p>%s %s</p>" % (texts.fill_html("alone.scope"), texts.fill_html("alone.chose"))),
            Block("head", "text", "<p>%s</p>" % texts.fill_html("report.run", run=facts.run, date=facts.date,
                                                                version=facts.version, questions=facts.questions)),
            Block("head", "text", "<p>%s</p>" % " ".join([account, texts.fill_html("alone.personal")] + [
                texts.fill_html(name) for name in PERSONAL_ALONE if shown.personal_account(view.state)]))]


def latest(view):
    """{question id: its last answer, with its ID as `id`}, a correction made on reading back replacing what it corrected."""
    made = {}
    for name, held in view.state.answers.items():
        if held["question"] is not None and not held["follow_up"] and known(view, held["question"]):
            made[held["question"]] = dict(held, id=name)
    return made


def checked(view, held):
    """Whether an approved read-back covers this answer (review 386); one that does not is printed *not checked*."""
    return held["id"] in view.state.read_back


def you_said(text):
    """A typed answer as the report prints it: `You said: "…"`, on one line, at most 300 characters, guarded and escaped."""
    one = guarded(" ".join(text.split()))
    if len(one) > SAID_MOST:
        one = one[:SAID_MOST - 1].rstrip() + "\u2026"
    return escape(YOU_SAID % one)


def said(view, question_id, held):
    """One question as it was put to the person, and their answer as they said it, or the word for its state; *not checked*
    where no approved read-back covers it."""
    put = view.question_set.get(question_id).asked
    if not checked(view, held):
        answer = escape(view.texts.fill("result.7"))
    elif held["state"] == questions.ANSWERED:
        answer = you_said(held["text"])
    else:
        answer = escape(WORDS[STATES[held["state"]]])
        if held["state"] == questions.NOT_DONE and held["text"]:
            answer = "%s: %s" % (answer, you_said(held["text"]))
    return "<p><b>%s</b> %s</p>" % (escape(put), answer)


def kinds_named(text):
    """The kinds of connection an answer names, in the question's order."""
    said = " %s " % " ".join(re.findall(r"\w+", text.casefold()))
    return [text_id for label, text_id in CONNECTIONS if " %s " % " ".join(re.findall(r"\w+", label)) in said]


def connections(view):
    """What follows the person's own words on connections: for each kind their answer names, its sentence, then once what
    a kind can allow in general; or that they said none, or did not say. Nothing where no approved read-back covers the
    answer, so no sentence is chosen from words the person was not shown (review 386)."""
    texts = view.texts
    held = next((one for name, one in latest(view).items() if questions.parent_of(name) == CONNECTIONS_ID), None)
    if held is None:
        return [texts.fill_html("alone.connection_unknown")]
    if not checked(view, held):
        return []
    if held["state"] != questions.ANSWERED:
        return [texts.fill_html("alone.no_connection" if held["state"] == questions.NOTHING
                                else "alone.connection_unknown")]
    named = kinds_named(held["text"])
    if not named:
        return []
    return ([texts.fill_html("connect.lead")] + [texts.fill_html(text_id) for text_id in named]
            + [texts.fill_html("alone.kinds_general")])


def reach(view):
    """What it opens with: where the person chose the scan, "What Claude can reach from here" (AIR-13); else the connections
    the person named, and what each kind may reach."""
    if reachreport.scanned(view.state):
        return reachreport.section(view, group=False)
    texts, held = view.texts, latest(view)
    made = [Block("reach", "heading", "<h2>%s</h2>" % escape(WORDS["reach"]))]
    connected = next((name for name in held if questions.parent_of(name) == CONNECTIONS_ID), None)
    if connected:
        made.append(Block("reach", "answer", said(view, connected, held[connected])))
    following = connections(view)
    if following:
        made.append(Block("reach", "text", "<p>%s</p>" % " ".join(following)))
    made.append(Block("reach", "text", "<p>%s</p>" % texts.fill_html("alone.not_read")))
    return made


def answers(view):
    """Every other answer, in the order it was given, less the connections where the report opened with them (AIR-14: with
    the scan it opens with what the scan read, and the connections are an answer like any other); then what one person is not
    asked, each read *not checked*."""
    held, opened = latest(view), not reachreport.scanned(view.state)
    rest = [name for name in held if not (opened and questions.parent_of(name) == CONNECTIONS_ID)]
    unchecked = escape(view.texts.fill("result.7"))
    return ([Block("answers", "heading", "<h2>%s</h2>" % escape(WORDS["answers"]))]
            + [Block("answers", "answer", said(view, name, held[name])) for name in rest]
            + [Block("answers", "text", "<p>%s</p>" % view.texts.fill_html("alone.not_asked"))]
            + [Block("answers", "answer", "<p><b>%s</b> %s</p>" % (escape(view.question_set.get(name).asked), unchecked))
               for name in questions.NOT_ASKED_ALONE])


def known(view, question_id):
    """Whether the set holds this question; an answer to one it does not is left out, never shown by its ID."""
    try:
        view.question_set.get(question_id)
    except Refusal:
        return False
    return True


def answer_texts(view):
    """Every answer's words, for the detector before the report is made: (answer id, "answer", text)."""
    return [(name, "answer", held["text"]) for name, held in view.state.answers.items() if held["text"]]
