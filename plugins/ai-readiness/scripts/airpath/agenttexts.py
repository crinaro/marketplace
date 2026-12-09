"""What an agent is shown of a run, as plain lines (design 5.3, 7.2, 7.3; RDC-8, TM-2, TM-3).

Each function returns lines for one block inside the marks; nothing here goes outside them. What a reader may see is settled
by the functions that call these: a challenger gets its own objections and no other's, an author the objections to what it
wrote, the checker neither. A line holds one record, so a page of lines can end anywhere between two of them.
"""

from airpath import questions, runplan
from readiness import runstate

BAR = " | "
NONE_SAID = "not described"


def joined(*pieces):
    """One line of the pieces that are there."""
    return BAR.join(str(piece) for piece in pieces if piece not in (None, ""))


def named(text):
    """A code as words."""
    return text.replace("_", " ")


def result_words(result):
    return "no result" if result is None else named(result)


# sources


def _files(state, role_only):
    for body in state.sources.values():
        said = runstate.nature(state, body["id"]) or {"nature": NONE_SAID, "date": None}
        made_of = "file" if body["kind"] == "file" else "record %d of import %s" % (body["record"], body["import_id"])
        yield joined(body["id"], made_of, named(said["nature"]), "dated " + said["date"] if said["date"] else "no date",
                     "pages: %d" % body["pages"], None if role_only else body["name"])


def _imports(state):
    for body in state.imports.values():
        yield joined(body["id"], "import", "stated by a role", "dated " + body["date"],
                     "unit: " + body["unit"] if body["unit"] else None,
                     "systems: " + ", ".join(body["systems"]) if body["systems"] else None)


def _about(state, about):
    if about["subject"] in state.subjects:
        return "about %s %s" % (about["subject"], state.subjects[about["subject"]].label)
    if about["subject"]:
        return "about " + about["subject"]
    if about["item"]:
        return "about step %d" % about["item"]
    return "about " + " and ".join(about["labels"]) if about["labels"] else None


def _asked(rules, state, body):
    if body["need"] is not None:
        need = state.challenges[body["need"]].body
        return "asked for %s: %s" % (body["need"], need["missing"] or need["text"])
    question = rules.question(state, body["question"])
    words = question.asked if question else ""
    return "%s %s: %s" % ("follow-up to" if body["follow_up"] else "question", body["question"], words)


def _answers(rules, state):
    for body in state.answers.values():
        said = runstate.nature(state, body["id"])
        shown = "shown working: %s, dated %s" % (named(said["nature"]), said["date"]) if said else "stated by a role"
        yield joined(body["id"], "answer", shown, "role: " + body["role"], "given " + body["date"], named(body["state"]),
                     "pages: 1", _about(state, body["about"]), _asked(rules, state, body))


def sources(rules, state, role_only):
    """Every source there is: files and imported records, what each import is, then the answers."""
    return list(_files(state, role_only)) + list(_imports(state)) + list(_answers(rules, state))


# the register


def register(state):
    return [joined(made.id, named(made.kind), "place %d" % made.order, made.label) for made in runstate.live_subjects(state)]


FACTS_QUESTION = "path-07"
FACTS_PROMPT = ("Where each subject gets its facts (question 7), as answered; two that get them from the same place may hold "
                "the same information. These are prompts to look at, not findings:")


def facts_prompts(state):
    """For the duplication analyst (review B14): each answer to question 7, by subject, as a prompt and never a finding."""
    found = ["%s (%s): %s" % (name, held["about"]["subject"], named(held["text"])) for name, held in state.answers.items()
             if held["question"] == FACTS_QUESTION and held["text"] and held["about"].get("subject")]
    return [FACTS_PROMPT] + found if found else []


def points(state):
    """The points of the cross-check, with what they were answered."""
    made = []
    for point in state.crosscheck or ():
        answer = state.point_answers.get(point["id"])
        made.append(joined(point["id"], "about " + point["subject"] if point["subject"] else None, point["text"],
                           "source " + point["source"] if point["source"] else "missing: " + point["missing"],
                           "answered: " + answer["act"] if answer else "not answered"))
    return made


# questions


def question_lines(rules, state):
    """The set's questions, then the added ones, then what was settled about order and pairs."""
    held = rules.question_set
    made = [joined(q.id, "topic " + q.topic, "put for " + q.per, q.asked)
            for name in (questions.PATH, questions.EXECUTIVE) for q in held.group(name)]
    kept = {q.id for q in rules.kept(state)}
    for q in runplan.added(state):
        asked = state.added_questions[q.id]
        standing = "asked" if q.id in kept else "not reviewed yet" if not asked.challenged else "under objection"
        made.append(joined(q.id, "added", standing, "topic " + q.topic, "put for " + q.per, q.asked))
    made += [joined("pair for " + pair["question"], " and ".join(pair["pair"])) for pair in state.question_pairs]
    return made + ([joined("order", ", ".join(state.question_order))] if state.question_order else [])


def question_objections(state):
    made = []
    for asked in state.added_questions.values():
        body = asked.objection
        if body is not None:
            made.append(joined(body["id"], "to " + asked.id, body["reason"],
                               "source " + body["source"] if body["source"] else "missing: " + body["missing"],
                               "answered: " + asked.answer["act"] if asked.answer else "not answered"))
    return made


# findings


def citation(cited, span):
    """One citation; `span` gives its words, which a run without names does not keep."""
    words = span(cited)
    return joined("cites %s page %d, characters %d to %d" % (cited["source"], cited["page"], cited["start"], cited["end"]),
                  named(cited["stance"]), "part " + cited["part"] if cited["part"] else None,
                  "quote: " + words if words is not None else "the quote is not kept")


def finding(made, span):
    """A finding as it stands now."""
    content = made.content
    lines = [joined(made.id, named(made.kind), "subject " + made.subject, "key " + made.key, "revision %d" % made.revision),
             joined("result: " + result_words(content["result"]), "basis: " + named(content["basis"])),
             "statement: " + content["statement"]]
    if content["reason"]:
        lines.append("reason: " + content["reason"])
    lines += [joined("part " + part["name"], named(part["state"]), part["text"]) for part in content["parts"]]
    return lines + [citation(cited, span) for cited in content["citations"]]


def objection(record):
    """An objection as its challenger made it."""
    body = record.body
    return joined("%s objects to %s" % (record.id, record.finding), body["text"],
                  "source " + body["source"] if body["source"] else "missing: " + body["missing"],
                  "would change: " + body["would_change"], "to: " + result_words(body["would_change_to"]),
                  "needs the person" if body["needs_person"] else None)


def answer(record):
    """What the author said to an objection."""
    if record.answer is None:
        return "no answer to %s yet" % record.id
    body = record.answer
    return joined("answer to %s: %s" % (record.id, body["act"]), body["reason"],
                  "revision %d" % body["revision"] if body["revision"] else None)


def decision(state, made):
    """What a person decided of a finding in dispute, and the two positions on record."""
    body = made.decision
    lines = [joined("decided", "result: " + result_words(body["result"]), "for the %s's position" % body["position"]),
             joined("the author's position", result_words(made.author_result))]
    return lines + [joined("the other position", objection(record)) for record in runstate.challenges_of(state, made)
                    if record.objected]
