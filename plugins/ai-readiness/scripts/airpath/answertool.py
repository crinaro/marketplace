"""`answer_record`: one answer to one question, as it was said (design 4.4, 7.3, 9; RDC-10, TM-1).

An answer says which question or which need of the person's it is to, what it is about, who gave it and when. A question put
to one person or about one device, or in parts, is answered under the ID it is put with (`path-01b.sponsor.2`), never under
its file question's; one whose note says there is no follow-up takes none (1a). Its text goes
through the detector before anything is stored: what it knows is refused, and the refusal is an event with a rule and a line
and never the words. An answer that says nothing more than its state has no text.

After every "I don't know", one more question asks which role would know (section 11); the role the person names is kept on
that answer as its `referral`, cleaned as a role is, and only on an answer whose state is not known. The report lists each
referral with the roles not interviewed.
"""

from airpath import questions, runplan
from readiness import cleantext, detect, rules, runstate, schema, unknowns
from readiness.refusal import Refusal

WITH_TEXT = (questions.ANSWERED, questions.NOT_DONE)
ASKED_GROUPS = (questions.PATH, questions.EXECUTIVE)
TEXT_LENGTH = 4000
SECRET = "secret_answer"
CODES = {"secret": "secret_found"}
OTHER_CODE = "record_found"


def answer_record(session, call, given):
    """Record one answer, or refuse it."""
    if (given["question"] is None) == (given["need"] is None):
        raise Refusal("question_or_need")
    question = _asked(session, given)
    _searched(session, call, given)
    about = _about(session, question, given)
    _checked(session, given)
    names = _names(question, given)
    referral = _referral(given)
    if given["text"] is not None:
        call.budget.add_text(len(given["text"]))
    made = session.next_id("answer")
    session.record("answer", {
        "id": made, "question": given["question"], "need": given["need"], "about": about,
        "follow_up": bool(given["follow_up"]), "state": given["state"], "role": given["role"], "date": given["date"],
        "text": given["text"], "last_item": bool(given["last_item"]), "names": names, "referral": referral}, call)
    return call.result.say("Recorded: %s. Next: state." % made)


# what it is to, and about


def _asked(session, given):
    """The question it answers, of those that are asked; None for a need of the person's, which has to be one."""
    if given["need"] is not None:
        record = session.state.challenges.get(given["need"])
        if record is None or not record.needs_person:
            raise Refusal("unknown_need")
        return None
    question = session.rules.question(session.state, given["question"])
    kept = {asked.id for asked in session.rules.kept(session.state)}
    alone = runstate.just_you(session.state)
    asked = (question.id in questions.JUST_YOU_ASKED if alone else question.topic != questions.WHO_TOPIC and (
        question.group in ASKED_GROUPS or question.id in kept)) if question is not None else False
    if not asked:
        raise Refusal("question_unknown")
    if runstate.quick(session.state) and not questions.in_quick(question):
        raise Refusal("not_in_quick")  # AIR-14: a quick group is asked what its list holds, and nothing else
    if alone and given.get("referral") is not None:  # AIR-14: "Which role would know?" is not asked of one person
        raise Refusal("not_expected", argument="referral")
    if question.topic in questions.SCOPE_TOPICS and question.group == questions.PATH:
        raise Refusal("asked_at_scope")
    return question


def _about(session, question, given):
    """What the answer is about, in the four fields of the store; what is asked once is about nothing."""
    per = questions.ONCE if question is None else question.per
    if given["last_item"] and per != questions.STEP:
        raise Refusal("not_expected", argument="last_item")
    made = _fields(per, given)
    if question is not None:
        if given["follow_up"] and not question.follows:
            raise Refusal("no_follow_up")
        _follow_up(session, given, made)
    return made


def _fields(per, given):
    wanted = {questions.STEP: "item", questions.SUBJECT: "subject", questions.PAIR: "labels"}.get(per)
    for name in ("item", "subject", "labels"):
        if given[name] and name != wanted:
            raise Refusal("not_expected", argument=name)
        if not given[name] and name == wanted and per != questions.PAIR:
            raise Refusal("argument_missing", argument=name)
    return {"per": per, "item": given["item"], "subject": given["subject"], "labels": _labels(given["labels"])}


def _labels(given):
    """The two labels of a pair, as they are stored; none for the one exchange that names no pair."""
    if not given:
        return []
    if len(given) != 2 or None in given:
        raise Refusal("pair_wrong_shape")
    labels = [cleantext.label(label) for label in given]
    if cleantext.label_id(labels[0]) == cleantext.label_id(labels[1]):
        raise Refusal("pair_repeated")
    return labels


def _follow_up(session, given, about):
    if given["follow_up"] and (given["question"], runplan.target(about)) not in session.rules.progress(session.state).answers:
        raise Refusal("nothing_to_follow")


# the text


def _searched(session, call, given):
    """The detector, before anything is stored. What it knows is recorded by rule and line, and never the words."""
    for text in (given["text"], given["role"], given.get("referral")) + tuple(given["labels"]) + tuple(given["names"] or ()):
        hits = detect.scan(text) + detect.scan_table(text) if text else []
        if hits:
            found = {"rule": hits[0].rule, "line": max(hits[0].line, 1)}
            session.record("answer_refused", dict(found, question=given["question"], need=given["need"],
                                                  code=CODES.get(hits[0].kind, OTHER_CODE)), call)
            raise Refusal(SECRET, **found)


def _checked(session, given):
    """Clean, inside its length, with a text exactly where the state has one; a date that is a day and not ahead."""
    if (given["text"] is not None) != (given["state"] in WITH_TEXT):
        raise Refusal("text_not_as_said", state=given["state"])
    if given["text"] is not None:
        cleantext.clean(given["text"], TEXT_LENGTH, many_lines=True)
    cleantext.clean(given["role"], schema.ROLE.limit)
    _said(given)
    rules.check_day(given["date"], session.today, "answer_date")
    runstate.known_about(session.state, given["subject"])
    session.check_texts([("label", label, cleantext.LABEL_LIMIT, False) for label in given["labels"]])


def _names(question, given):
    """What a person named as on their computer (1a, AIR-12): each once, as a label, and only with an answer that says it."""
    if not given["names"]:
        return []
    if question is None or question.topic != questions.COMPUTER_TOPIC:
        raise Refusal("not_expected", argument="names")
    if given["state"] != questions.ANSWERED:
        raise Refusal("names_without_answer")
    if len(given["names"]) > questions.MOST_NAMES:
        raise Refusal("too_many_names", limit=questions.MOST_NAMES)
    made, seen = [], set()
    for name in given["names"]:
        label = cleantext.label(name)
        if unknowns.names_nothing(label):
            raise Refusal("nothing_said", field="names")
        if cleantext.label_id(label) in seen:
            raise Refusal("name_repeated")
        seen.add(cleantext.label_id(label))
        made.append(label)
    return made


def _referral(given):
    """The role who would know, after "I don't know" and never after anything else; a role that names nobody is refused."""
    referral = given.get("referral")
    if referral is None:
        return None
    if given["state"] != questions.NOT_KNOWN:
        raise Refusal("not_expected", argument="referral")
    cleantext.clean(referral, schema.ROLE.limit)
    if unknowns.names_nothing(referral):
        raise Refusal("nothing_said", field="referral")
    return referral


def _said(given):
    """A role that is one, and an answer that says something: what says nothing has a state of its own."""
    if unknowns.names_nothing(given["role"]):
        raise Refusal("nothing_said", field="role")
    if given["text"] is not None and unknowns.says_nothing(given["text"]):
        raise Refusal("state_instead", field="text")
