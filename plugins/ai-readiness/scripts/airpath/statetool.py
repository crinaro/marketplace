"""`state`: where the run stands and what is due next, with the exact arguments of it (design 4.1, 5.4, 6, 7.3; RDC-5, RDC-12).

One section for each thing: the stage and the counts, where the report is, what the project changed, then what is due in the
order to do it: what the coordinator does itself, the person's acts, the next exchange of the interview, the dispatches to
issue, and what is only offered. Until the route of this session is confirmed there are the stage, the counts and the acts of
consent and route, and nothing a person or an agent wrote in the run. Without a run there is deletion alone.
"""

import re

from airpath import (acts, acttable, acttexts, personview, questions, quickrun, runplan, saying, scanacts, scannames,
                     starttool, where)
from airpath.saying import Section, value, words
from readiness import approve, dispatches, gitwhere, obligations, runstate, schema, states
from readiness.refusal import Refusal

COUNTED = ("sources", "sources_refused", "answers", "answers_refused", "findings", "confirmed", "disputed", "unconfirmed",
           "sessions", "renders", "calls_refused", "calls_not_attested")
NONE_OPEN = "Nothing of that act can be sent now."
NOTHING_OPEN = "No assessment is open in this session: start was not called, or it refused."
ENDED = "This run is over: the role that makes the register was given up. What it wrote can be listed and deleted."
NOT_CONFIRMED = "The account this session runs on is not confirmed, so of the run only where it stands and the acts due are shown."
FIRST_LINES = ("consent.roles", "consent.transcript")
NEEDS = ("needs", "funding_needs")
INTERVIEWS = ("interview_1", "interview_2")
DELETE = "delete_all"
HELD = {"route_record": "state.held_route", "scope_record": "state.held_scope"}
SAME_CARD = "the second part of the question above, on the same card"
AGAIN = "Offered: render again, when something was accepted or set since."
FOR_DELETION ="Only for /ai-readiness:delete-assessment, when the person has typed it:"
# 11.0, asked first (AIR-14): its card. Either answer is the person's own act (RDC-25 at `498b4fcb`), recorded before
# consent, which refuses until one is.
WHO_FIRST = ("Ask this first, before anything of consent. Send the answer as settings_set with the setting just_you, quick "
             "or group (state, act: settings_set), then this act; consent is refused until one is recorded.")
# What a run about the person alone does not ask in an act (AIR-14): who in the organization agreed (12.2 (a)), which role
# approved the account (d2) and whether they are an employee or an advisor (e). The role of consent is their own.
NOT_ASKED_ALONE = {"consent_record": {"role": "myself"}, "route_record": {"approved_by": None, "respondent": None}}
# What to bring, before the first consent (the owner, 2026-11-26): the kinds of file, how to put copies in, and what follows from none.
CONTENT = ("content.lead", "content.kinds", "content.kinds_more", "content.how", "content.none")
# Which of the six parts a person meets a phase in (A15): said when a part begins.
PARTS = (("the files, who agreed, and the account", ("consent", "route")), ("the request, and reading the files", ("scope", "sources")),
         ("the interview", ("plan", "plan_challenge", "plan_answer", "interview_1", "map", "map_crosscheck", "map_answer", "freeze",
                            "interview_2", "first_pass", "challenge", "needs", "answer", "rejoin", "funding_pass",
                            "funding_challenge", "funding_needs", "funding_answer", "funding_rejoin", "check")),
         ("reading the findings", ("person",)), ("the report", ("compose", "review", "recompose", "done")))


def state(session, call, given):
    """Where the run stands and what is due; or, with `act`, every open call of one of the person's acts."""
    if given.get("account") is not None:
        if given["act"] != "scan_choice":
            raise Refusal("arguments_invalid", why="account goes with act scan_choice only")
        if session.run is not None and session.state.scan is not None:  # the record holds the list now (read 396)
            raise Refusal("arguments_invalid", why="the scan is chosen; its list is recorded")
        session.account = scanacts.account(given["account"])  # in this process only until the yes; never on disk
    imports = personview.Imports(session, call.budget)
    items, unlisted = _items(session)
    view = personview.view(session, call, imports, items)
    chosen = session.state.scan if session.run is not None else None
    if chosen is not None and chosen["choice"] == "scan":  # after a yes only, from the record (AI-SDLC reads 396, 397)
        scannames.write(session, session.parts.texts, chosen)
    if given["act"]:
        open_acts = [] if session.run is None else acts.open_acts(view, given["act"])
        sections = _acts(session, open_acts) or [Section((words(NONE_OPEN),))]
    elif session.run is None:
        sections = [Section((words(NOTHING_OPEN),))]
    else:
        sections = _running(session, view, unlisted)
    last = _deletion(session, view) if given["act"] in (None, DELETE) else ()
    saying.put(call, [] if given["act"] == DELETE else sections, given["page"], saying.PIECE, last)
    return call.result


def confirmed(session):
    """Whether this session may be shown what the run holds."""
    return not session.flow.past("route") or session.route_open


def _items(session):
    """The files in the input folders, which consent rests on, or the refusal to list them."""
    if session.run is None:
        return None, None
    try:
        return personview.current_items(session), None
    except Refusal as refusal:
        return None, refusal


def _deletion(session, view):
    """The one call of deletion, for the person's own command; it is offered nowhere but after the report."""
    return [words(FOR_DELETION)] + [part for section in _acts(session, acts.open_acts(view, DELETE)) for part in section.parts]


def _running(session, view, unlisted):
    """The sections of a run that is open."""
    made = [_head(session), _part(session), _where(session)] + _changed(session)
    if unlisted is not None:
        made.append(Section(tuple([words("The input folders cannot be listed. refused: " + unlisted.code)]
                                  + _details(unlisted))))
    if session.flow.ended:
        return made + [Section((words(ENDED),))]
    if not confirmed(session):
        return made + [Section((words(NOT_CONFIRMED),))] + _acts(session, acts.due(view))
    due = acts.due(view)
    made += _coordinators(session) + _acts(session, [item for item in due if not item.offered])
    made += _interview(session) + _dispatches(session) + _at_work(session)
    return made + _ending(session) + _offered(due)


# where it stands


def _head(session):
    flow, header = session.flow, session.run.store.header
    counts = states.counts(session.state)
    return Section((
        words("Run %s, begun %s. Session %d. Stage: %s. Phase: %s." % (
            header["run"], header["created"][:10], session.number, flow.stage, flow.phase)),
        words("Counts: " + ", ".join("%s %d" % (name.replace("_", " "), counts[name]) for name in COUNTED) + ".")))


def _part(session):
    """The part of the assessment a person is in, as the line said when it begins; the first part is `start`'s."""
    for number, (name, phases) in enumerate(PARTS, 2):
        if session.flow.phase in phases:
            return Section((words("part: " + session.parts.texts.fill("part.line", n=number, name=name)),))
    return Section(())


def _where(session):
    place = where.locate(session.layout, session.run.store.number, session.worktree, gitwhere.Budget(session.monotonic),
                         quick=runstate.quick(session.state))
    return Section(tuple(starttool.where_parts(where.state(session.parts.texts, place))))


def _changed(session):
    """What the project loads, when it is not what was agreed to, or not what was first listed."""
    state = session.state
    if session.items is None:
        return []
    listed = session.run.store.events_by_type("project_items")
    before = state.consents[-1].terms["loaded_sha256"] if state.consents else listed[0]["body"]["list_sha256"]
    if before == session.items.digest:
        return []
    texts = session.parts.texts
    return [Section(tuple(saying.fixed(texts, "start.loaded_changed") + starttool.loaded(texts, session.items)))]


def _details(refusal):
    made = []
    for name in sorted(refusal.detail):
        given = refusal.detail[name]
        made.append(value(name, given) if isinstance(given, str) else words("%s: %s" % (name, str(given).lower())))
    return made


# what is due


def _coordinators(session):
    """What the coordinator does itself."""
    left = session.flow.left().get(obligations.COORDINATOR, [])
    if not left:
        return []
    if session.flow.phase == "sources":
        return [Section((words("Due: sources_register. %d files remain." % len(left)),))]
    return [Section((words("Due: render."),))]


def _acts(session, due):
    """The person's acts: each with its tool, its arguments as they have to be sent, and what is asked of the person."""
    return [Section(tuple(_act(session, item)), item.tool) for item in due]


def _act(session, item):
    made = [words("%ssend: %s" % ("offered, " if item.offered and item.tool != DELETE else "", item.tool))]
    act = acttable.table()[item.tool]
    made += [value(name, text) for name, text in approve.blocks(act, item.arguments)]
    if item.refusal is not None:
        made.append(words("It cannot be sent. refused: " + item.refusal.code))
        if item.refusal.code in (quickrun.CHANGED, quickrun.TOO_OLD):  # AIR-14: the quick report stands
            made += saying.fixed(session.parts.texts, "quick." + item.refusal.code, ("date",),
                                 date=item.refusal.detail["date"])
        return made + _details(item.refusal)
    made += [words("say first: " + _before(session, item.tool))]
    made += _first(session, item, act)
    asked, earlier = {arg.name: arg for arg in act.args}, None
    alone = NOT_ASKED_ALONE.get(item.tool, {}) if session.run is not None and runstate.just_you(session.state) else {}
    for name, sent in alone.items():
        made.append(words("not asked of one person: %s; %s" % (
            name, "send %s" % sent if sent else "leave it out of the call")))
    for name in [name for name in _in_order(item) if name not in alone]:
        arg = asked[name]
        same = not acttexts.ASKS.get(item.tool, {}).get(name) and arg.question and arg.question == earlier
        made.append(words("ask the person for %s: %s" % (approve.said(arg), SAME_CARD if same else _asked(session, item.tool, arg))))
        earlier = arg.question
        if name in acttexts.ONLY.get(item.tool, {}):
            other, value_of_it = acttexts.ONLY[item.tool][name]
            made.append(words("only when %s is %s" % (approve.said(asked[other]), value_of_it)))
        choices = _choices(session, item, arg)
        made.append(_card(choices))
        made += _own_words(session, choices)
    return made


def _before(session, tool):
    """The one line said before an act's prompt, in fixed words (screens page, item 4)."""
    texts = session.parts.texts
    if not acttable.prompted(tool):
        return texts.fill("prompt.from_card", act=acttexts.TELLS[tool])
    if tool == "consent_record" and session.run is not None and runstate.just_you(session.state):
        return texts.fill("prompt.before", act=acttexts.TELLS_ALONE)
    if tool in acttexts.TELLS:
        return texts.fill("prompt.before", act=acttexts.TELLS[tool])
    return texts.fill("prompt.before_confirm")


def _in_order(item):
    """What a person supplies, in the order it is asked: that of our own questions where those are all, else the prompt's."""
    ours = [name for name in acttexts.ASKS.get(item.tool, {}) if name in item.ask]
    return ours if len(ours) == len(item.ask) else item.ask


def _asked(session, tool, arg):
    """The question for what a person supplies: this plugin's own for that argument, else that of the set, in 11.0's
    just-you words where it has them and the run is about one person."""
    own = acttexts.ASKS.get(tool, {}).get(arg.name)
    name = arg.question
    if session.run is not None and runstate.just_you(session.state):
        name = questions.ROUTE_ALONE.get(name, name)
    return own or session.parts.questions.get(name).asked


def card(tool, arg):
    """The choices on the card of what a person supplies: its own, the few it may be, or the two of any other text. A word the
    record keeps short is shown in plain words with the word itself after them in brackets."""
    field = arg.field.field if arg.along else arg.field
    if arg.name in acttexts.CARDS.get(tool, {}):
        return tuple(_labeled(choice) for choice in acttexts.CARDS[tool][arg.name])
    if isinstance(field, schema.Flag):
        return tuple(reversed(approve.YES_OR_NO))
    found = tuple(_labeled(choice) for choice in approve.choices(field))
    return found or (acttexts.CHOICES["days"] if isinstance(field, schema.Day) else acttexts.CHOICES["open"])


def _labeled(choice):
    return "%s (%s)" % (acttexts.LABELS[choice], choice) if choice in acttexts.LABELS else choice


def _choices(session, item, arg):
    """A card's choices; for a decision, the results its two positions hold and no other."""
    if (item.tool, arg.name) != ("decide", "result"):
        return card(item.tool, arg)
    held = runstate.positions(session.state, session.state.findings[item.arguments["finding"]])
    made = dict.fromkeys(result or acttable.NONE for results in held.values() for result in results)
    return tuple(result.replace("_", " ") for result in made)


def _card(choices, question=None):
    """A card: its fixed question where it has one, then its choices."""
    said = [words("card question: " + question)] if question else []
    return said + [words("on the card: " + " | ".join(choices))] if question else words("on the card: " + " | ".join(choices))


def _own_words(session, choices):
    """Under a question the person answers in their own words, that the choices are only for when they cannot (A7)."""
    if tuple(choices) != acttexts.CHOICES["open"]:
        return []
    return [words("under the question: " + session.parts.texts.fill("card.own_words"))]


def _first(session, item, act):
    """What is put to the person before an act: that it would cover no file, or that an answer of theirs holds the run."""
    texts = session.parts.texts
    if item.tool == "consent_record" and not session.state.consents:
        if runstate.just_you(session.state):  # AIR-14: the work-laptop sentence, before the next question
            return saying.fixed(texts, "alone.work_laptop") + saying.fixed(texts, "alone.consent")
        who = [] if runstate.chosen(session.state) else (
            [words(WHO_FIRST)] + _card(acttexts.CHOICES["who"], session.parts.questions.get("alone-01").asked))
        if runstate.quick(session.state):  # a quick group reads no file, so nothing is said of copying files in
            return who
        empty = saying.fixed(texts, "consent.no_files") if item.arguments.get("files") == 0 else []
        return (who + empty + [line for name in CONTENT for line in saying.fixed(texts, name)]
                + _card(acttexts.CHOICES["content"], acttexts.QUESTIONS["content"])
                + [words("if they choose Show me examples, say: " + texts.fill("content.examples"))])
    if item.tool == "settings_set" and item.arguments.get("setting") == runstate.CONTINUE:
        return saying.fixed(texts, "quick.continue_says")  # AIR-14: what continuing keeps, asks and needs
    if item.tool == "scan_choice" and not item.offered and not runstate.just_you(session.state):
        return saying.fixed(texts, "alone.work_laptop")  # AIR-13 at ed1352eb: in every run, unless shown before consent
    if item.tool == "dispatch_give_up":
        return _card(acttexts.CHOICES["dispatch_give_up"], acttexts.QUESTIONS["dispatch_give_up"])
    if item.tool == "owner_accept":
        return _owners_differ(session, item)
    if item.offered or item.tool not in HELD:
        return []
    before = runstate.route_of(session.state) if item.tool == "route_record" else session.state.scope
    if before is None:
        return []
    held = {arg.name: before[arg.name] for arg in act.args if arg.typed and before.get(arg.name) is not None}
    return (saying.fixed(texts, HELD[item.tool]) + _card(acttexts.CHOICES[item.tool], acttexts.QUESTIONS[item.tool])
            + [value("recorded " + name, text) for name, text in approve.blocks(act, held)])


OWNER_QUESTION = "path-06"


def _bare(text):
    return " ".join(re.findall(r"\w+", (text or "").casefold()))


def _owners_differ(session, item):
    """Before an owner is accepted, each subject of the call whose owner two roles answered differently (review B11)."""
    made = []
    for shown in item.arguments.get("subjects", []):
        subject = shown.split(" ", 1)[0]
        said = {}
        for name, held in session.state.answers.items():
            if held["question"] == OWNER_QUESTION and held["about"].get("subject") == subject and held["text"]:
                said.setdefault(_bare(held["text"]), []).append((held["role"], name))
        if len(said) > 1:
            roles = sorted({role for answers in said.values() for role, _ in answers})
            names = sorted(name for answers in said.values() for _, name in answers)
            made += saying.fixed(session.parts.texts, "owner.differs", ("subject", "answers"), subject=subject,
                                 roles=roles, answers=", ".join(names))
    return made


def _offered(due):
    """What may be sent and nobody waits for, by its name and how often."""
    counts = {}
    for item in due:
        if item.offered:
            counts[item.tool] = counts.get(item.tool, 0) + 1
    if not counts:
        return []
    listed = ", ".join("%s (%d)" % pair for pair in counts.items())
    return [Section((words("Offered, and due to nobody: %s. state, act: with its name, returns its arguments." % listed),))]


def _interview(session):
    """The next exchange with the person, or the next need of theirs, whichever this phase is for."""
    if session.flow.phase in INTERVIEWS:
        found = session.rules.exchange(session.state, session.flow.phase)
        return [] if found is None else [_exchange(session, found)]
    if session.flow.phase in NEEDS:
        left = session.flow.left().get(obligations.PERSON, [])
        return [_need(session, left[0], len(left))] if left else []
    return []


def _exchange(session, found):
    """One exchange: what it is about, its questions in their own words, and the fixed lines that go with it."""
    texts, state = session.parts.texts, session.state
    made = [words("Due: one exchange, %d questions, each recorded by answer_record." % len(found.questions))]
    made += _about(state, found)
    for question in found.questions:
        mark = ", %s" % texts.fill("interview.added") if question.group == questions.ADDED else ""
        made += [words("question %s%s:" % (question.id, mark)), value(question.id, question.asked)]
    if not state.answers:
        made += [words(texts.fill(text_id)) for text_id in FIRST_LINES + ("interview.who",)]
    made += [words("under the questions: " + texts.fill("card.own_words"))]
    made += [words(texts.fill("interview.valid"))]
    if runstate.just_you(state):
        made += [words("If an answer says something is in place or cannot happen:"),
                 words(texts.fill("interview.follow_up_alone")), words("About you alone: no question of who would know.")]
    else:
        made += [words("If an answer says something is in place or cannot happen:"), words(texts.fill("interview.follow_up")),
                 words("After an answer of \"I don't know\", ask, and record the role named as that answer's referral:"),
                 words(texts.fill("interview.referral"))]
    if found.kind == questions.STEP:
        made += [words("Then, for last_item:"), words(texts.fill("interview.one_path"))]
    return Section(tuple(made))


def _about(state, found):
    """What every answer of an exchange is about, as `answer_record` takes it."""
    if found.kind == questions.STEP:
        return [words("item: %d" % found.target)]
    if found.kind == questions.SUBJECT:
        return [words("subject: %s" % found.target), value("the subject", state.subjects[found.target].label)]
    if found.kind != questions.PAIR:
        return []
    for labels in named_pairs(state):
        if runplan.pair_id(labels) == found.target:
            return [value("labels %d" % at, label) for at, label in enumerate(labels, 1)]
    return [words("No pair was named: give labels only when the person names two.")]


def named_pairs(state):
    """The pairs of labels somebody named, the planner's first."""
    return [made["pair"] for made in state.question_pairs] + [
        made["about"]["labels"] for made in state.answers.values() if len(made["about"]["labels"]) == 2]



def _need(session, name, count):
    record = session.state.challenges[name]
    made = [words("Due: a need, one of %d, recorded by answer_record with need: %s" % (count, name)),
            value("what is missing" if record.body["missing"] else "source", record.body["missing"] or record.body["source"]),
            value("why", record.body["text"]), value("about", session.state.findings[record.finding].content["statement"])]
    return Section(tuple(made + [words(session.parts.texts.fill("interview.valid"))]))


def _dispatches(session):
    made = []
    for due in session.flow.dispatches():
        text = "Due: token_issue, agent: %s (phase %s%s)" % (
            due.agent, due.phase, ", %d IDs" % len(due.batch) if due.batch else "")
        if due.reissue_of:
            text += ". The rest of %s; missing_model: true when the app has no such model" % due.reissue_of
        made.append(words(text + "."))
    return [Section(tuple(made))] if made else []


def _at_work(session):
    """The dispatches that were issued and are not over."""
    made, left = [], session.flow.left()
    for held in runstate.open_dispatches(session.state):
        idle = dispatches.idle_seconds(session.flow, held.id, session.run.moment(), session.last_calls.get(held.id))
        again = ". It ended short before: if it does again, token_issue with again: %s, or dispatch_give_up" % held.id
        made.append(words("At work: %s, %s, phase %s, %d left, last call %d seconds ago%s." % (
            held.id, held.agent, held.phase, len(obligations.left_of(held, left)), idle, again if held.failures else "")))
    return [Section(tuple(made))] if made else []


def _ending(session):
    """After the report: the day it is to be deleted by, and the one place where deletion is offered."""
    if not session.state.renders:
        return []
    texts = session.parts.texts
    return [Section(tuple(saying.fixed(texts, "delete.by", ("date",), date=starttool.deletion_date(session.state))
                          + saying.fixed(texts, "delete.offer") + [words(AGAIN)]))]
