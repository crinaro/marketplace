"""The questions of a run: the set that ships, which is asked next, and what a planner may add (design 9, 7.3).

The set lives in `reference/questions.json` and nowhere else. `load` reads it strictly and refuses one whose content hash
differs. The rest are pure functions: the store's fold supplies what was answered, what the planner settled and the frozen
register; nothing here keeps state. An exchange is what is put to the person in one turn; its questions are answered and
stored one by one.

A question of the file may be put to more than one person, about more than one device or once for each figure of an answer
(`asked_of`: 1a and 1b to whoever runs the assessment and, apart, to the sponsor; 17, 17a and 17b to the sponsor; 3a once
for each of three devices; 13a after each of 13's two figures), and may be in parts (`parts`: 1, 1b, 1c, 2 and 15 of 11.1,
1, 2a and 3a of 11.2), each answered and stored on its own (AIR-12, AIR-5, AIR-8). A part is a sentence of the text, or
what a "(Then: ...)" note asks. Each of those is a question that is PUT, with an ID of its own, `<id>.<target>`,
`<id>.<target>.<part>` or `<id>.<part>`, and as its words the verbatim piece of the text that is its part.
`QuestionSet.put` is what the interview asks from; the file's questions are what is hashed, shown and given. This is
question set version 3 (requirements section 11 at a15c2ba0, crinaro/ai-sdlc PR 201).
"""

import hashlib
import json
import os
import re
from typing import Dict, NamedTuple, Optional, Tuple

from airpath import wording
from readiness.refusal import Refusal

SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "reference", "questions.json")
SCHEMA = 2

PATH, EXECUTIVE, CONSENT, ROUTE, ADDED, JUST_YOU = "path", "executive", "consent", "route", "added", "just_you"
GROUPS = {PATH: 17, EXECUTIVE: 15, CONSENT: 3, ROUTE: 7, JUST_YOU: 14}
AS_GIVEN, OURS, AT_RUN_TIME = "as_given", "ours_draft", "added"
SOURCES = {PATH: (AS_GIVEN,), EXECUTIVE: (AS_GIVEN,), CONSENT: (AS_GIVEN, OURS), ROUTE: (AS_GIVEN, OURS),
           JUST_YOU: (AS_GIVEN, OURS)}
GIVEN = re.compile(r"^(?:12\.2\.(?:[a-g]|c2|d2)|11\.0(?:\.(?:c2|d|g|1a|1b|1b\.on|x[0-9]{1,2}a?))?)$")
LETTERS = ("", "a", "b", "c")

ONCE, STEP, SUBJECT, PAIR = "once", "step", "subject", "pair"
PERS = (ONCE, STEP, SUBJECT, PAIR)
ANSWER_KINDS = ("text", "outcome", "role", "date", "yes_no_not_known", "employee_or_advisor")

ANSWERED, NOBODY, NOT_KNOWN, DECLINED = "answered", "nobody", "not_known", "declined"
NOTHING, NOT_DONE = "nothing", "not_done"
OUTCOMES = (ANSWERED, NOBODY, NOT_KNOWN, NOTHING, NOT_DONE, DECLINED)

# Who or what a question is put to or about (AIR-12, AIR-5): whoever runs the assessment, the sponsor, three devices.
OPERATOR, SPONSOR = "operator", "sponsor"
DEVICES = ("work_computer", "work_phone", "own_device")
FIGURES = ("typical", "slow")
TARGETS = (OPERATOR, SPONSOR) + DEVICES + FIGURES
DEVICE_WORDS = {"work_computer": "a work computer", "work_phone": "a work phone",
                "own_device": "someone's own phone or computer"}
COULD = "could_"
NO_FOLLOW_UP = "No follow-up."

SUBJECT_KINDS = ("step", "system", "agent_team")
SCREENING = 5
MOST_STEPS = 10
MOST_PAIRS = 6
MOST_ADDED = 6
ADDED_LENGTH = 240
COMPUTER_TOPIC = "computer_in_use"
AI_TOPIC = "ai_in_use"
MOST_NAMES = 10
NAMED = "named"
OPEN_PAIR = "open"
SCOPE_TOPICS = ("request", "sponsor", "sponsor_agreed")
WAITS_TOPIC = "waits_worth_changing"
# Asked once the register is frozen, after the subjects, so that "the path we confirmed" is one (4a, AIR-8).
AFTER_FREEZE = ("handoffs",)
SAME_TOPIC, KEPT_TOPIC = "same_information_or_work", "kept_on_purpose"

# AIR-14, a run about the person alone: 11.0 is the first question and is recorded as the run's setting, never as an answer.
# Every other question is put in 11.0's just-you words (`f8df9313`), its own questions of the set: 1a, 1b, then the
# connections the person may look at, as a question of its own, then 1, 2, 2a, 3, 4, 10 and 11 of 11.2. 12.2's (c2), (d)
# and (g) have just-you words too, put on the account's card in place of the group's (`ROUTE_ALONE`).
WHO_TOPIC, CONNECTIONS_TOPIC = "just_you_or_group", "connections_on"
JUST_YOU_ASKED = ("alone-03", "alone-04", "alone-02", "alone-05", "alone-06", "alone-07", "alone-08", "alone-09",
                  "alone-10", "alone-11")
ROUTE_ALONE = {"route-03": "alone-12", "route-04": "alone-13", "route-07": "alone-14"}
# What 11.2 asks a group that one person is not asked, read *not checked* in their report (AIR-5, AIR-6).
NOT_ASKED_ALONE = ("exec-03a", "exec-05", "exec-06", "exec-07", "exec-08", "exec-09", "exec-12", "exec-13", "exec-14",
                   "exec-15")
# AIR-14 at `ed1352eb`, a quick group: of 11.1, 1, 1a and 1b to whoever runs this only, 2, 3, 4 and 5 for each step, 13
# with 13a, and 17; nothing of 11.2. Its step loop stops at the owner's cap (`OWN 2026-12-06 (quick step cap)`).
QUICK_ASKED = ("path-01", "path-01a", "path-01b", "path-02", "path-03", "path-04", "path-05", "path-13", "path-13a",
               "path-17")
OPERATOR_ONLY = ("path-01a", "path-01b")
QUICK_CAP = 5

FIELDS = ("id", "group", "number", "letter", "topic", "per", "text", "answer_kind", "row", "source", "given", "note",
          "asked_of", "parts")
PART_FIELDS = ("only", "start", "topic")
LISTS = ("asked_of", "parts")
TOPIC = re.compile(r"^[a-z][a-z_]{1,39}$")
ROW = re.compile(r"^(AIR|RDC)-[0-9]{1,2}$")
# A note to whoever asks is a bracketed sentence of its own, not one in quotation marks; "(Then: ...)" holds a question.
NOTE = re.compile(r'(?:^|(?<=[.?:]))\s*\((?!")[^()]+\)')
THEN = re.compile(r"\(Then: ([^()]+)\)")


class Part(NamedTuple):
    """One part of a question: what it is about, the words it starts with in what is asked, and whom alone it is put to."""

    topic: str
    start: str
    only: str


class Question(NamedTuple):
    """`text` is exact. `note` says the text holds a bracketed note to whoever asks; `asked` leaves every one out.

    The fields after `note` are the file's for a question of the set (its letter, the id of a sentence given as written,
    its targets and parts) and, for a question that is put, where it comes from: the file question, its target, its part,
    and whether a follow-up line may follow an answer to it.
    """

    id: str
    group: str
    number: int
    topic: str
    per: str
    text: str
    answer_kind: str
    row: str
    source: str
    note: bool
    letter: str = ""
    given: Optional[str] = None
    asked_of: Tuple[str, ...] = ()
    parts: Tuple[Part, ...] = ()
    parent: Optional[str] = None
    target: Optional[str] = None
    part: int = 0
    follows: bool = True

    @property
    def asked(self):
        """The words put to the person: each note left out, what a "(Then: ...)" asks kept."""
        return " ".join(NOTE.sub(" ", THEN.sub(r"\1", self.text)).split()) if self.note else self.text

    @property
    def follow_up(self):
        """Whether an answer that something is in place or cannot happen is followed by our own line."""
        return self.answer_kind == "outcome"

    @property
    def label(self):
        """Its number as the document gives it: 1a, 17."""
        return "%d%s" % (self.number, self.letter)


class QuestionSet(NamedTuple):
    version: int
    hash: str
    questions: Tuple[Question, ...]

    def group(self, name):
        """The questions of one group, in order, as the file has them."""
        return tuple(q for q in self.questions if q.group == name)

    @property
    def put(self):
        """Every question that is put to someone, in order: the file's, each one with targets as its pieces."""
        return tuple(made for question in self.questions for made in expand(question))

    def get(self, question_id):
        """The question of this id, of the file or one that is put, or a refusal."""
        for question in self.questions + self.put:
            if question.id == question_id:
                return question
        raise Refusal("question_unknown")


class Plan(NamedTuple):
    """What the planner settled: standing added questions, the pairs, and an order for the questions of one exchange."""

    added: Tuple[Question, ...] = ()
    pairs: Tuple[str, ...] = ()
    orders: Dict[str, Tuple[str, ...]] = {}


class Progress(NamedTuple):
    """What the store's fold says was answered.

    `answers` maps (question id, target) to an outcome. A target is None for a question asked once, 1 to 10 for a step, a
    subject's id, or a pair's id. `path_ended` is whether the person said the last step was the end.
    """

    answers: Dict[Tuple[str, object], str] = {}
    path_ended: bool = False


class Exchange(NamedTuple):
    """One turn with the person: what it is about, for which target, and the questions still owed in it.

    `again` says some questions of it were answered and these were left out: they are put once more (AIR-3), and one left
    out again is recorded as not known.
    """

    kind: str
    target: object
    questions: Tuple[Question, ...]
    again: bool = False


# the set


def _invalid(why):
    return Refusal("questions_invalid", why=why)


def _once(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _invalid("a key twice")
    return found


def content_hash(questions):
    """The hash of a list of questions, every field of each."""
    listed = [as_record(question) for question in questions]
    text = json.dumps(listed, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(data):
    """The question set of these bytes, or a refusal."""
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_once)
    except (UnicodeDecodeError, ValueError):
        raise _invalid("not JSON") from None
    if not isinstance(raw, dict) or sorted(raw) != ["hash", "questions", "schema", "version"]:
        raise _invalid("keys of the file")
    if raw["schema"] != SCHEMA or type(raw["version"]) is not int or not isinstance(raw["questions"], list):
        raise _invalid("schema or version")
    questions = tuple(_question(item) for item in raw["questions"])
    _check_set(questions)
    if raw["hash"] != content_hash(questions):
        raise Refusal("question_set_changed")
    return QuestionSet(raw["version"], raw["hash"], questions)


def shipped(path=SHIPPED):
    """The set in the package."""
    with open(path, "rb") as handle:
        return load(handle.read())


def _typed(item):
    """A question with every field there, of its type, and of a known kind."""
    if not isinstance(item, dict) or sorted(item) != sorted(FIELDS):
        raise _invalid("fields of a question")
    if type(item["number"]) is not int or type(item["note"]) is not bool:
        raise _invalid("a number or a flag")
    if item["given"] is not None and not isinstance(item["given"], str):
        raise _invalid("a text field")
    if any(not isinstance(item[name], str) for name in FIELDS if name not in ("number", "note", "given") + LISTS):
        raise _invalid("a text field")
    if not all(isinstance(item[name], list) for name in LISTS) or not all(isinstance(t, str) for t in item["asked_of"]):
        raise _invalid("a list field")
    parts = tuple(_part(one) for one in item["parts"])
    question = Question(**dict(item, asked_of=tuple(item["asked_of"]), parts=parts))
    if question.per not in PERS or question.answer_kind not in ANSWER_KINDS or not TOPIC.match(question.topic):
        raise _invalid("a field's value")
    return question._replace(follows=NO_FOLLOW_UP not in question.text)


def _part(item):
    if not isinstance(item, dict) or sorted(item) != sorted(PART_FIELDS) or not all(isinstance(v, str) for v in item.values()):
        raise _invalid("fields of a part")
    if not TOPIC.match(item["topic"]):
        raise _invalid("a part's topic")
    return Part(item["topic"], item["start"], item["only"])


def _question(item):
    question = _typed(item)
    good = (question.source in SOURCES.get(question.group, ()) and ROW.match(question.row)
            and question.text and question.text == question.text.strip() and "\n" not in question.text)
    given_ok = (question.given is None if question.group in (PATH, EXECUTIVE) or question.source == OURS
                else bool(question.given and GIVEN.match(question.given)))
    noted = bool(NOTE.search(question.text) or THEN.search(question.text))
    if not good or not given_ok or question.note != noted or question.letter not in LETTERS:
        raise _invalid("a field's value")
    _check_targets(question)
    return question


def _check_targets(question):
    """Targets and parts only on what is asked once; targets each once and known; two parts or more, each found in order
    in its text, and one put to one target alone only where there are targets."""
    if (question.asked_of or question.parts) and question.per != ONCE:
        raise _invalid("targets of a question")
    if len(set(question.asked_of)) != len(question.asked_of) or not set(question.asked_of) <= set(TARGETS):
        raise _invalid("targets of a question")
    if question.parts and len(question.parts) < 2:
        raise _invalid("parts of a question")
    if any(part.only and part.only not in question.asked_of for part in question.parts):
        raise _invalid("parts of a question")
    try:
        pieces(question)
    except ValueError:
        raise _invalid("parts of a question") from None


def pieces(question):
    """The words of each part as they are asked, in order: verbatim pieces of `asked` that make it up whole."""
    words, starts = question.asked, [part.start for part in question.parts]
    if not starts:
        return ()
    if starts[0] != "" or "" in starts[1:] or len(set(starts)) != len(starts):
        raise ValueError("starts")
    at = [0] + [words.find(start) for start in starts[1:]]
    if -1 in at or at != sorted(at) or len(set(at)) != len(at):
        raise ValueError("order")
    return tuple(words[begin:end].strip() for begin, end in zip(at, at[1:] + [len(words)]))


def expand(question):
    """The questions that are put for one of the file: itself, or one for each target and part it is put for."""
    made, words = [], pieces(question)
    if not question.asked_of:
        return tuple(_piece(question, None, number, part.topic, text)
                     for number, (part, text) in enumerate(zip(question.parts, words), 1)) or (question,)
    for target in question.asked_of:
        if not question.parts:
            made.append(_piece(question, target, 0, question.topic, question.asked))
            continue
        for number, (part, text) in enumerate(zip(question.parts, words), 1):
            if part.only in ("", target):
                made.append(_piece(question, target, number, part.topic, text))
    return tuple(made)


def _piece(question, target, number, topic, text):
    name = question.id + ("" if target is None else "." + target) + (".%d" % number if number else "")
    return question._replace(id=name, topic=topic, text=text, note=False, given=None, asked_of=(), parts=(),
                             parent=question.id, target=target, part=number)


def _check_set(questions):
    for name, count in GROUPS.items():
        if [q.number for q in questions if q.group == name and not q.letter] != list(range(1, count + 1)):
            raise _invalid("the questions of " + name)
        lettered = {}
        for q in questions:
            if q.group == name and q.letter:
                lettered.setdefault(q.number, []).append(q.letter)
        if any(n not in range(1, count + 1) or letters != sorted(set(letters)) for n, letters in lettered.items()):
            raise _invalid("the lettered questions of " + name)
    shared = {}
    for q in questions:
        if q.given is not None and shared.setdefault(q.given, q.text) != q.text:
            raise _invalid("one given question with two texts")
    texts = [q.text for q in questions if q.given is None] + list(shared.values())
    put = [q.id for q in questions] + [q.id for one in questions for q in expand(one) if q.parent]
    for values in (put, texts, [q.topic for q in questions]):
        if len(set(values)) != len(values):
            raise _invalid("an id, a topic or a text twice")


def screening_topics(question_set):
    """[(topic, question id)] of the exposure screening, one finding each (AIR-5). A question put about several devices
    is one topic for each device, `could_<device>`, with the first part put about it as its question; one in parts is one
    topic, with its first part as its question (1 and 2a of 11.2)."""
    made = []
    for q in question_set.group(EXECUTIVE):
        if q.number > SCREENING:
            continue
        if not q.asked_of:
            made.append((q.topic, expand(q)[0].id))
            continue
        for target in q.asked_of:
            first = next(one for one in expand(q) if one.target == target)
            made.append((COULD + target, first.id))
    return made


def environment_topics(question_set):
    """[(topic, question id)] of the environment questions, one finding each (AIR-6)."""
    return [(q.topic, q.id) for q in question_set.group(EXECUTIVE) if q.number > SCREENING]


def is_could(topic):
    """Whether an exposure topic asks what could happen on a device, and not what does (AIR-5)."""
    return topic.startswith(COULD) and topic[len(COULD):] in DEVICES


def topic_label(topic):
    """A topic as a person reads it; a device's topic by the words its question names the device with."""
    if is_could(topic):
        return "personal AI accounts, on " + DEVICE_WORDS[topic[len(COULD):]]
    return topic.replace("_", " ")


def topic_of(question, per):
    """The topic of the interview an answer to `question` belongs to, by the name its exchange has: the scope, whoever runs
    this, the steps, the pairs, the baseline, the sponsor, the executive questions, the added ones, the subjects (RDC-7)."""
    if per in (STEP, SUBJECT, PAIR):
        return per
    if question.group in (EXECUTIVE, ADDED, JUST_YOU):
        return question.group
    if question.topic in SCOPE_TOPICS:
        return "scope"
    return question.target if question.target in (OPERATOR, SPONSOR) else "baseline"


def parent_of(question_id):
    """The ID of the file question a question that is put comes from: `path-01b` of `path-01b.sponsor.2`."""
    return question_id.split(".", 1)[0] if isinstance(question_id, str) else question_id


# which is next


def _owed(questions, target, progress):
    """The questions of one exchange that have no outcome yet. Question 12 is not owed where 11 found nothing."""
    same = [q.id for q in questions if q.topic == SAME_TOPIC]
    moot = any(progress.answers.get((question_id, target), ANSWERED) != ANSWERED for question_id in same)
    return tuple(q for q in questions if (q.id, target) not in progress.answers and not (moot and q.topic == KEPT_TOPIC))


def _first(kind, targets, questions, progress):
    for target in targets:
        owed = _owed(questions, target, progress)
        if owed:
            return Exchange(kind, target, owed, len(owed) < len(_owed(questions, target, Progress())))
    return None


def _singles(kind, questions, progress):
    for question in questions:
        found = _first(kind, (None,), (question,), progress)
        if found:
            return found
    return None


def _targeted(kind, questions, progress, targets=TARGETS, keep=lambda piece: True):
    """What is asked once, in order: an exchange a question, holding its parts, and one for each target of a question with
    targets. Only the pieces `keep` takes are put."""
    for question in questions:
        groups = [expand(question)] if not question.asked_of else [
            tuple(one for one in expand(question) if one.target == target) for target in question.asked_of
            if target in targets]
        for put in groups:
            found = _first(kind, (None,), tuple(one for one in put if keep(one)), progress)
            if found:
                return found
    return None


def scope_pieces(question_set):
    """What the scope is: the request, its sponsor and whether the sponsor agreed, each put on its own (11.1, 1 and 2)."""
    return tuple(q for q in question_set.put if q.group == PATH and q.topic in SCOPE_TOPICS)


def exchange_questions(question_set, per, plan=Plan()):
    """The questions of one step, subject or pair exchange, added ones included, in the planner's order when it gave one."""
    listed = [q for q in question_set.group(PATH) if q.per == per] + [q for q in plan.added if q.per == per]
    order = plan.orders.get(per)
    if order is None:
        return tuple(listed)
    check_order(question_set, per, order, plan.added)
    return tuple(sorted(listed, key=lambda q: list(order).index(q.id)))


def check_order(question_set, per, order, added=()):
    """Refuse an order that is not exactly the questions of that exchange. What is asked once keeps the set's order."""
    if per == ONCE or per not in PERS:
        raise Refusal("order_not_allowed")
    if sorted(order) != sorted(q.id for q in exchange_questions(question_set, per, Plan(added=tuple(added)))):
        raise Refusal("order_incomplete")


def next_consent(question_set, progress):
    """The consent questions still owed, as one exchange, or None."""
    return _first(CONSENT, (None,), question_set.group(CONSENT), progress)


def next_route(question_set, progress):
    """The route questions still owed, as one exchange, or None."""
    return _first(ROUTE, (None,), question_set.group(ROUTE), progress)


def next_scope(question_set, progress):
    """The request, then its sponsor, then whether the sponsor agreed: one exchange each."""
    return _singles("scope", scope_pieces(question_set), progress)


def _next_step(question_set, progress, plan):
    questions = exchange_questions(question_set, STEP, plan)
    ids = {q.id for q in questions}
    begun = max([target for question_id, target in progress.answers if question_id in ids] or [0])
    found = _first(STEP, range(1, begun + 1), questions, progress)
    if found or (progress.path_ended and begun):
        return found
    if begun >= MOST_STEPS:
        raise Refusal("narrow_the_request", limit=MOST_STEPS)
    return Exchange(STEP, begun + 1, questions)


def _next_pair(question_set, progress, plan):
    if len(plan.pairs) > MOST_PAIRS:
        raise Refusal("too_many_pairs", limit=MOST_PAIRS)
    return _first(PAIR, plan.pairs or (OPEN_PAIR,), exchange_questions(question_set, PAIR, plan), progress)


def next_interview_1(question_set, progress, plan=Plan()):
    """The next exchange before the register exists, or None when every question of it has an outcome.

    Scope; 1a and 1b to whoever runs this (AIR-12); one exchange a step until the person says the path has ended, 3b, 4,
    5, 11 and 12 with 3; one a pair, where a planner added a question put for a pair; the baseline (the rest of 1, 1c, 13
    and 13a after each of its figures, 14 to 16); the sponsor's own (1a and 1b again, apart, then 17, 17a and 17b); the
    executive questions in order, 3a once for each device; then what was added to be asked once. 4a waits for the register (`next_interview_2`).
    """
    path = [q for q in question_set.group(PATH) if q.per == ONCE and q.topic not in AFTER_FREEZE]
    people = [q for q in path if set(q.asked_of) & {OPERATOR, SPONSOR}]
    rest = [q for q in path if q not in people]
    return (next_scope(question_set, progress)
            or _targeted(OPERATOR, people, progress, (OPERATOR,))
            or _next_step(question_set, progress, plan)
            or _next_pair(question_set, progress, plan)
            or _targeted("baseline", rest, progress, keep=lambda piece: piece.topic not in SCOPE_TOPICS)
            or _targeted(SPONSOR, people, progress, (SPONSOR,))
            or _targeted(EXECUTIVE, question_set.group(EXECUTIVE), progress)
            or _singles(ADDED, [q for q in plan.added if q.per == ONCE], progress))


def just_you_questions(question_set):
    """The questions a run about the person alone asks, in the order they are put (AIR-14)."""
    return [question_set.get(name) for name in JUST_YOU_ASKED]


def next_just_you(question_set, progress):
    """The next exchange of a run about the person alone, or None: one question an exchange, in 11.0's just-you words."""
    return _singles(JUST_YOU, just_you_questions(question_set), progress)


def in_quick(question):
    """Whether a quick group is asked this question, or this piece of one (AIR-14): the sponsor is not asked 1a and 1b."""
    parent = question.parent or question.id
    return parent in QUICK_ASKED and not (parent in OPERATOR_ONLY and question.target == SPONSOR)


def next_quick(question_set, progress, cap=QUICK_CAP):
    """The next exchange of a quick group, or None: `next_interview_1` with what a quick group is not asked left out, and
    no step past `cap` begun. Scope; 1a and 1b to whoever runs this; 3, 4 and 5 for each step; the rest of 1, 13 and 13a;
    the sponsor's 17."""
    path = [q for q in question_set.group(PATH) if q.per == ONCE and q.topic not in AFTER_FREEZE]
    people = [q for q in path if set(q.asked_of) & {OPERATOR, SPONSOR}]
    rest = [q for q in path if q not in people]
    return (next_scope(question_set, progress)
            or _targeted(OPERATOR, people, progress, (OPERATOR,), keep=in_quick)
            or _quick_step(question_set, progress, cap)
            or _targeted("baseline", rest, progress, keep=lambda piece: piece.topic not in SCOPE_TOPICS and in_quick(piece))
            or _targeted(SPONSOR, people, progress, (SPONSOR,), keep=in_quick))


def _quick_step(question_set, progress, cap):
    asked = tuple(q for q in exchange_questions(question_set, STEP) if in_quick(q))
    ids = {q.id for q in asked}
    begun = max([target for question_id, target in progress.answers if question_id in ids] or [0])
    found = _first(STEP, range(1, begun + 1), asked, progress)
    if found or (progress.path_ended and begun) or begun >= cap:
        return found
    return Exchange(STEP, begun + 1, asked)


def not_asked_quick(question_set):
    """What a quick group is not asked, computed and never typed (AIR-14.q): each file question of 11.1 and 11.2, once for
    each person or device it is put to, of which no piece is asked; [(question, target)] in the set's order."""
    made = []
    for question in question_set.group(PATH) + question_set.group(EXECUTIVE):
        for target in question.asked_of or (None,):
            pieces = [one for one in expand(question) if target is None or one.target == target]
            if not any(in_quick(one) for one in pieces):
                made.append((question, target))
    return made


def next_interview_2(question_set, register, progress, plan=Plan()):
    """The next exchange about a confirmed subject, or None. `register` is [(subject id, kind)] in its frozen order.

    The five questions of a subject are one question in five parts (AIR-3): what an answer left out is put again once.
    Then 4a, about the path the person confirmed.
    """
    targets = [subject for subject, kind in register if kind in SUBJECT_KINDS]
    after = [q for q in question_set.group(PATH) if q.topic in AFTER_FREEZE]
    return (_first(SUBJECT, targets, exchange_questions(question_set, SUBJECT, plan), progress)
            or _targeted("baseline", after, progress))


# what a planner may add


def check_added(question_set, standing, text, per, topic, clean, detect):
    """One added question, or a refusal. `standing` are those added before it, whatever became of them.

    `clean(text)` and `detect(text)` refuse by raising; `detect` may return a true value instead.
    """
    if len(standing) >= MOST_ADDED:
        raise Refusal("too_many_added", limit=MOST_ADDED)
    if per not in PERS:
        raise Refusal("question_per")
    if topic not in {q.topic for q in question_set.questions if q.group in (PATH, EXECUTIVE)}:
        raise Refusal("question_topic")
    if not isinstance(text, str) or len(text) > ADDED_LENGTH:
        raise Refusal("question_too_long", limit=ADDED_LENGTH)
    clean(text)
    if detect(text):
        raise Refusal("detected")
    if _bare(text) in {_bare(q.asked) for q in question_set.questions + question_set.put + tuple(standing)}:
        raise Refusal("question_repeated")
    if text != text.strip() or not text.endswith("?") or text.count("?") != 1 or "\n" in text:
        raise Refusal("question_form")
    wording.check(text, wording.QUESTION)
    number = len(standing) + 1
    return Question("added-%d" % number, ADDED, number, topic, per, text, "text", "", AT_RUN_TIME, False)


def _bare(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def run_hash(question_set, added=()):
    """The hash of what this run may ask: every field of the set and of every added question (RDC-18)."""
    return content_hash(question_set.questions + tuple(added))


def as_record(question):
    """A question as a plain mapping of its file's fields, for the store and the hash."""
    made = {name: getattr(question, name) for name in FIELDS}
    made["asked_of"] = list(question.asked_of)
    made["parts"] = [{"topic": part.topic, "start": part.start, "only": part.only} for part in question.parts]
    return made


def from_record(record):
    """An added question read back from the store, strictly."""
    question = _typed(record)
    if question.group != ADDED or question.source != AT_RUN_TIME or not 1 <= question.number <= MOST_ADDED:
        raise _invalid("not an added question")
    if question.id != "added-%d" % question.number or question.note or question.row or question.letter:
        raise _invalid("not an added question")
    if question.given is not None or question.asked_of or question.parts:
        raise _invalid("not an added question")
    return question
