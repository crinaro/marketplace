"""This plugin's rules for the order of work, over a run's state (design 7.1 to 7.4, 9; AIR-3 to AIR-6, AIR-9).

`Rules` joins the tables that know one thing each (the question set, the register, the kinds of finding, the funding rule) to
the state of a run, and `Rules.plan` is what `phases.Flow` is given. An answer says what it is about in four fields: `per`, and
then the number of a step, the ID of a subject, or the two labels of a pair; `target` reads them back. What was recorded as
the scope answers the two scope questions, so they are not put to the person twice.
"""

import re

from airpath import duplicates, funding, kinds, questions, subjects
from readiness import cleantext, obligations, runstate

MODELS = {
    "interview-planner": "sonnet", "path-mapper": "sonnet", "ownership-analyst": "sonnet", "duplication-analyst": "sonnet",
    "exposure-screener": "sonnet", "flow-and-cost-analyst": "sonnet", "bypass-challenger": "opus",
    "equivalence-advocate": "opus", "evidence-checker": "opus", "report-writer": "sonnet", "value-reviewer": "opus",
}
FIRST_PASS, FUNDING_PASS = "first_pass", "funding_pass"
WAVES = {FIRST_PASS: kinds.FIRST_PASS, FUNDING_PASS: kinds.FUNDING_WAVE}
INTERVIEW_1 = "interview_1"
# AIR-14: a run about the person alone has no request, sponsor, file, path, owner, finding, draft or reviewer. It keeps
# consent, the account, its own interview, the end of the person's part and the report.
JUST_YOU_PHASES = ("consent", "route", INTERVIEW_1, "person", "done")
# AIR-14, a quick group: the scope too, and no file, planner, register, finding, draft or reviewer. `sources` is ours to skip:
# no agent reads a file, so RDC-6's consent to read one would be asked for nothing.
QUICK_PHASES = ("consent", "route", "scope", INTERVIEW_1, "person", "done")
NOT_SETTLED = ("proposed", "open", "challenged", "answered", "open_dispute") + runstate.CLOSED


def models(agents):
    """The model each of these scoped agents asks for (6)."""
    return {name: MODELS[runstate.role(name)] for name in agents}


def no_lines(_state):
    """No line is asked of the writer."""
    return []


def register(state):
    """The subject register of a run, as `subjects` reads one."""
    held = [{"id": made.id, "kind": made.kind, "label": made.label, "label_id": made.label_id, "order": made.order}
            for made in state.subjects.values() if not made.withdrawn]
    held.sort(key=lambda item: (item["order"], subjects.number(item["id"])))
    return {"subjects": held, "used": max((subjects.number(name) for name in state.subjects), default=0), "answers": [],
            "frozen": state.frozen}


def body_of(made):
    """A finding as the tables read one: its last text, and what it is about."""
    return dict(made.content, id=made.id, kind=made.kind, subject=made.subject, key=made.key, result=made.result)


def filed(state):
    """(kind, subject, key) of every finding there is."""
    return [(made.kind, made.subject, made.key) for made in state.findings.values()]


def pair_id(labels):
    """One name for a pair of labels, whichever comes first and however they are cased; for no pair, the open one's."""
    return "+".join(sorted(cleantext.label_id(label) for label in labels)) if labels else questions.OPEN_PAIR


def target(about):
    """What an answer is about, as the question set counts it."""
    if about["per"] == questions.STEP:
        return about["item"]
    if about["per"] == questions.SUBJECT:
        return about["subject"]
    return pair_id(about["labels"]) if about["per"] == questions.PAIR else None


def superseded(state):
    """The answers a later answer to the same question, about the same thing, replaced: a correction the person made on
    reading them back (RDC-7). A follow-up adds and replaces nothing."""
    latest, made = {}, set()
    for name, held in state.answers.items():
        if held["question"] is None or held["follow_up"]:
            continue
        key = (held["question"], target(held["about"]))
        if key in latest:
            made.add(latest[key])
        latest[key] = name
    return made


def _bare(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def asked(made, number):
    """A question the planner added, as the set's own are kept; its ID is the store's."""
    body = made.body
    return questions.Question(made.id, questions.ADDED, number, body["topic"], body["per"], made.text, body["answer_kind"], "",
                              questions.AT_RUN_TIME, False)


def added(state):
    """Every question the planner added, in order, whatever became of it."""
    return tuple(asked(made, number) for number, made in enumerate(state.added_questions.values(), 1))


def skips(state, phase):
    """Whether a phase owes nothing because the run is about the person alone, or is a quick group (AIR-14)."""
    if runstate.just_you(state):
        return phase not in JUST_YOU_PHASES
    return runstate.quick(state) and phase not in QUICK_PHASES


class Rules:
    """The plugin's rules over a state; nothing is kept between calls."""

    def __init__(self, question_set, lines=no_lines, named=None):
        self.question_set = question_set
        self.lines = lines
        self.named_text = named
        self.screening = [topic for topic, _ in questions.screening_topics(question_set)]
        self._environment = questions.environment_topics(question_set)
        self._same = [question.id for question in question_set.questions if question.topic == questions.SAME_TOPIC]
        self._scope = [question.id for question in question_set.questions + questions.scope_pieces(question_set)
                       if question.topic in questions.SCOPE_TOPICS]

    def plan(self):
        """What the order of work asks of this plugin. Every finding is challenged."""
        return obligations.Plan(self.owed, self.register_proposed, self.questions_due, self.candidate_ids, self.lines,
                                runstate.always, skips, runstate.continued)

    # the register, the topics, what is owed

    def register_proposed(self, state):
        """The mapper said which subject is the last, and there is a step among them."""
        return state.registered and any(made.kind == subjects.STEP for made in runstate.live_subjects(state))

    def environment(self, state):
        """The environment topics that were put to someone."""
        put = {questions.parent_of(made["question"]) for made in state.answers.values()}
        return [topic for topic, question in self._environment if question in put]

    def pairs(self, state):
        """The pairs a person said do the same, both in the register and of one group, lower ID first."""
        ids = {(made.label_id, made.kind): made.id for made in runstate.live_subjects(state)}
        named = []
        for made in state.answers.values():
            labels = made["about"]["labels"]
            if made["question"] not in self._same or made["state"] != questions.ANSWERED or len(labels) != 2:
                continue
            first, second = [cleantext.label_id(label) for label in labels]
            named += [[ids[first, group], ids[second, group]] for group in duplicates.GROUPS
                      if (first, group) in ids and (second, group) in ids and first != second]
        return duplicates.pairs(register(state), named[:kinds.MOST_PAIRS])

    def topics(self, state):
        return {"screening": self.screening, "environment": self.environment(state), "pairs": self.pairs(state)}

    def owed(self, state, phase, agent):
        """(kind, subject, key) an author still owes in a filing phase."""
        author = runstate.role(agent)
        if phase not in WAVES or author not in kinds.AUTHORS:
            return []
        mine = [item for item in filed(state) if item[0] in kinds.AUTHORS[author]]
        listed = self.candidates(state) if phase == FUNDING_PASS else []
        last = any(made.last and made.kind == kinds.DUPLICATE for made in state.findings.values())
        return kinds.still_owed(author, register(state), self.topics(state), listed, mine, WAVES[phase], last)

    def kinds(self, state):
        """The table of kinds as this run has it, with what its answers may carry (AIR-5, AIR-12, question 17)."""
        return kinds.kinds(self.screening, self.environment(state), self.candidates(state), self.citing(state),
                           self.records(state))

    def records(self, state):
        """The IDs of the files of this run: a figure is measured only on one of them (12.3, AIR-8)."""
        return tuple(name for name, made in state.sources.items() if made["kind"] == "file")

    def citing(self, state):
        """What the citation rules need: each answer's file question and target, and the questions they name."""
        asked_by = {}
        for name, made in state.answers.items():
            found = self.question(state, made["question"]) if made["question"] else None
            if found is not None:
                asked_by[name] = (found.parent or found.id, found.target)
        file = self.question_set.questions
        could = next((q for q in file if q.group == questions.EXECUTIVE and q.asked_of), None)
        devices = {questions.COULD + target: target for target in (could.asked_of if could else ())}
        waits = next((q.id for q in file if q.group == questions.PATH and q.topic == questions.WAITS_TOPIC), None)
        computer = tuple(q.id for q in file if questions.OPERATOR in q.asked_of)
        return kinds.Citing(asked_by, computer, could.id if could else None, devices, waits)

    def candidates(self, state):
        """The funding candidates, in order: the first pass's findings that the rounds settled, ranked by the printed rule."""
        settled = {made.id for made in state.findings.values()
                   if made.wave == FIRST_PASS and made.status not in NOT_SETTLED and made.decision is None}
        return funding.candidates([body_of(made) for made in state.findings.values() if made.id in settled],
                                  subjects.order_of(register(state)), settled)

    def candidate_ids(self, state):
        return [item["finding"] for item in self.candidates(state)]

    # the interview

    def kept(self, state):
        """The added questions that are asked: the planner's that stand, then those of what 1a named (AIR-12)."""
        return self._planned(state) + self.named(state)[0]

    def _planned(self, state):
        held = {made.id for made in runstate.kept_questions(state)}
        return tuple(question for question in added(state) if question.id in held)

    def named(self, state):
        """AIR-12: what a person named in 1a and no answer to question 5 mentions, once every step has an outcome for it,
        each asked once as one of the six added questions; with (those questions, how many found no place among the six).
        """
        if self.named_text is None:
            return (), 0
        progress = self.progress(state)
        fifth = [q.id for q in self.question_set.questions if q.topic == questions.AI_TOPIC and q.per == questions.STEP]
        steps = {target(made["about"]) for made in state.answers.values() if made["about"]["per"] == questions.STEP}
        if not (progress.path_ended and fifth and steps
                and all((name, step) in progress.answers for name in fifth for step in steps)):
            return (), 0
        first = {q.id for q in self.question_set.put if q.topic == questions.COMPUTER_TOPIC}
        said = " ".join(made["text"] for made in state.answers.values() if made["question"] in fifth and made["text"])
        bare = " %s " % _bare(said)
        missing = {}
        for made in state.answers.values():
            if made["question"] in first:
                for name in made["names"]:
                    if " %s " % _bare(name) not in bare:
                        missing.setdefault(cleantext.label_id(name), name)
        room = max(questions.MOST_ADDED - len(self._planned(state)), 0)
        asked = list(missing.values())[:room]
        return tuple(questions.Question("%s-%d" % (questions.NAMED, number), questions.ADDED, number, questions.AI_TOPIC,
                                        questions.ONCE, self.named_text(name), "text", "AIR-12", questions.AT_RUN_TIME,
                                        False, follows=False)
                     for number, name in enumerate(asked, 1)), len(missing) - len(asked)

    def question_plan(self, state):
        """What the planner settled, read back from the store; a pair the person named stands beside the planner's."""
        kept = self.kept(state)
        named = [made["pair"] for made in state.question_pairs]
        named += [made["about"]["labels"] for made in state.answers.values()
                  if made["about"]["per"] == questions.PAIR and len(made["about"]["labels"]) == 2]
        pairs = tuple(dict.fromkeys(pair_id(labels) for labels in named))[:questions.MOST_PAIRS]
        return questions.Plan(kept, pairs, self._orders(state, kept))

    def exchange_ids(self, per, extra):
        """The IDs of the questions of one kind of exchange, these added ones among them."""
        return [question.id for question in questions.exchange_questions(
            self.question_set, per, questions.Plan(added=tuple(extra)))]

    def _orders(self, state, kept):
        """The planner's order of each exchange; one it left out keeps the set's."""
        orders = {}
        for per in (questions.STEP, questions.SUBJECT, questions.PAIR):
            listed = self.exchange_ids(per, kept)
            given = [name for name in state.question_order or () if name in listed]
            if listed and sorted(given) == sorted(listed):
                orders[per] = tuple(given)
        return orders

    def progress(self, state):
        """What was answered, for each question and what it was asked about. A follow-up answers nothing."""
        answers = {}
        if state.scope is not None:
            answers.update({(name, None): questions.ANSWERED for name in self._scope})
        for made in state.answers.values():
            if made["question"] is not None and not made["follow_up"]:
                answers[made["question"], target(made["about"])] = made["state"]
        ended = any(made["last_item"] and made["about"]["per"] == questions.STEP for made in state.answers.values())
        return questions.Progress(answers, ended)

    def exchange(self, state, phase):
        """The next exchange with the person in an interview phase, or None."""
        plan, progress = self.question_plan(state), self.progress(state)
        if runstate.just_you(state):
            return questions.next_just_you(self.question_set, progress) if phase == INTERVIEW_1 else None
        if runstate.quick(state):
            return questions.next_quick(self.question_set, progress) if phase == INTERVIEW_1 else None
        if phase == INTERVIEW_1:
            return questions.next_interview_1(self.question_set, progress, plan)
        listed = [(made.id, made.kind) for made in runstate.live_subjects(state)]
        return questions.next_interview_2(self.question_set, listed, progress, plan)

    def questions_due(self, state, phase):
        """The questions of the next exchange, by ID; none when the interview is over."""
        found = self.exchange(state, phase)
        return [] if found is None else [question.id for question in found.questions]

    def question(self, state, name):
        """A question that is put, or one the planner added, by ID; None for any other, a question of the file that is only
        put in pieces among them, but for the two the scope is recorded under, which are only ever shown (1 and 2)."""
        for question in self.question_set.put + added(state) + self.named(state)[0]:
            if question.id == name:
                return question
        scope = [q for q in self.question_set.group(questions.PATH) if q.id == name and q.topic in questions.SCOPE_TOPICS]
        return scope[0] if scope else None

    def topic(self, state, held):
        """The topic of the interview one answer belongs to; none for an answer to a need, or to a question no longer put."""
        question = None if held["question"] is None else self.question(state, held["question"])
        return None if question is None else questions.topic_of(question, held["about"]["per"])

    def run_hash(self, state, extra=()):
        """The hash of what this run may ask, every added question as it now reads and `extra` after them."""
        return questions.run_hash(self.question_set, added(state) + self.named(state)[0] + tuple(extra))
