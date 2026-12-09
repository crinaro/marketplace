"""`findings_list` and `questions_list`: what a person is shown before acting on it (design 5.3, 7.3; RDC-12).

A finding is returned whole, in as many blocks as it takes, and what this process has returned since the finding last changed
is remembered: `person_done` is refused until every finding was. A finding too long for one page is returned in pieces, and
counts as returned when all of them were.
"""

from airpath import agenttexts, fixedtext, kinds, saying, shown
from airpath.saying import Section, words
from readiness import runstate

EMPTY = "There is no finding."


def _fill(session, text_id, **values):
    return session.parts.texts.fill(text_id, **values)


def _word(session, prefix, code):
    """A code in the person's words: its fixed text where there is one, else the code with spaces."""
    text_id = prefix + code
    return session.parts.texts.entry(text_id).text if text_id in session.parts.texts.ids() else agenttexts.named(code)


def _result(session, result):
    return session.parts.texts.entry(shown.RESULTS[result]).text


def _basis(session, basis):
    return session.parts.texts.entry(shown.BASES[basis]).text


def _cited(session, cited):
    """One source a finding cites, as a person reads it: what it is, how it stands, and its words where the run keeps them."""
    state, source = session.state, cited["source"]
    said = runstate.nature(state, source)
    what = _word(session, "finding.", said["nature"]) if said else _fill(session, "finding.not_said")
    if said and said["date"]:
        what += ", " + fixedtext.dated("date", said["date"])
    if source in state.sources and state.sources[source]["kind"] == "file" and not session.role_only:
        what = state.sources[source]["name"] + ", " + what
    how = _word(session, "finding.", cited["stance"])
    if session.role_only or not cited["quote"]:
        return _fill(session, "finding.cited_unkept", source=source, what=what, how=how)
    return _fill(session, "finding.cited", source=source, what=what, how=how, quote=cited["quote"])


def _challenger(session, record):
    return _word(session, "challenger.", runstate.role(record.challenger).replace("-", "_"))


def _objection(session, record):
    """One challenge, as a person reads it."""
    body, who = record.body, _challenger(session, record)
    if not record.objected:
        return [_fill(session, "finding.looked", challenger=who)]
    made = [_fill(session, "finding.objects", challenger=who, text=body["text"], change=body["would_change"],
                  to=_result(session, record.would_change_to) if record.would_change_to else agenttexts.result_words(None))]
    if body["missing"]:
        made.append(_fill(session, "finding.missing", challenger=who, missing=body["missing"]))
    if record.answer is not None:
        made.append(_fill(session, "finding.answered", act=_word(session, "act.", record.answer["act"]),
                          reason=record.answer["reason"]))
    if record.rejoin is not None:
        made.append(_fill(session, "finding.rejoined", challenger=who, act=_word(session, "act.", record.rejoin["act"]),
                          reason=record.rejoin["reason"]))
    return made


def _results(session, results):
    return ", ".join(_result(session, one) if one else agenttexts.result_words(None) for one in results)


def lines(session, made):
    """A finding as a person reads it: plain words from the fixed texts, IDs kept because the prompt names them (screens
    page, item 1). Both positions where it is in dispute."""
    state, content = session.state, made.content
    about = state.subjects[made.subject].label if made.subject in state.subjects else _fill(session, "finding.whole_path")
    what = _word(session, "kind.", made.kind)
    if made.kind in (kinds.EXPOSURE, kinds.ENVIRONMENT, kinds.BASELINE):
        what += " (" + agenttexts.named(made.key) + ")"
    head = _fill(session, "finding.head", id=made.id, what=what, about=about)
    listed = [_fill(session, "finding.says", statement=content["statement"])]
    basis = _basis(session, content["basis"])
    listed.append(_fill(session, "finding.result", result=_result(session, made.result), basis=basis) if made.result
                  else _fill(session, "finding.no_result", basis=basis))
    listed += list(dict.fromkeys(_cited(session, cited) for cited in content["citations"]))
    if content["reason"]:
        listed.append(_fill(session, "finding.why_unchecked", reason=_word(session, "reason.", content["reason"])))
    for part in content["parts"]:
        name = _word(session, "part.", part["name"])
        if part["state"] == "answered" and part["text"]:
            listed.append(_fill(session, "finding.part", part=name, text=agenttexts.named(part["text"])))
        else:
            listed.append(_fill(session, "finding.part_nobody" if part["state"] == "nobody" else "finding.part_unchecked",
                                part=name))
    if made.status == "open_dispute":
        positions = runstate.positions(state, made)
        listed.append(_fill(session, "finding.dispute", author=_results(session, positions["author"]),
                            challengers=_results(session, positions["challenger"])))
    for record in runstate.challenges_of(state, made):
        listed += _objection(session, record)
    if made.decision is not None:
        held = made.decision
        listed.append(_fill(session, "finding.decided", who=held["decided_by"], date=held["date"],
                            position=_word(session, "position.", held["position"]), words=held["words"]))
    if made.confirmation is not None and made.confirmation["words"] is None:
        listed.append(_fill(session, "finding.yours_unworded", act=_word(session, "act.", made.confirmation["act"])))
    elif made.confirmation is not None:
        listed.append(_fill(session, "finding.yours", act=_word(session, "act.", made.confirmation["act"]),
                            words=made.confirmation["words"]))
    return listed + [head]


def findings_list(session, call, given):
    """Every finding, or one; a page of them."""
    state = session.state
    held = [runstate.finding_of(state, given["finding"])] if given["finding"] else list(state.findings.values())
    sections = []
    for made in held:
        sections += saying.split(saying.chunks(made.id, lines(session, made)), made.id, call.result.nonce)
    returned = saying.put(call, sections or [Section((words(EMPTY),))], given["page"])
    call.result.text()
    for section in returned:
        if section.about is not None:
            _note(session, *section.about)
    return call.result


def _note(session, finding, at, pieces):
    """Remember that a piece of a finding was returned; and the finding, once all of it was since it last changed."""
    session.listed[finding, at] = session.state.seq
    since = min(session.listed.get((finding, one), 0) for one in range(1, pieces + 1))
    if since >= session.state.findings[finding].changed:
        session.listed[finding] = since


def questions_list(session, call, given):
    """The questions of this run, those added marked, with the objections to these and what was settled."""
    texts = agenttexts.question_lines(session.rules, session.state) + agenttexts.question_objections(session.state)
    saying.put(call, [Section((part,)) for part in saying.chunks("questions", texts)], given["page"])
    return call.result
