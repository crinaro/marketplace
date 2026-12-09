"""The writer's lines: which are owed, what each is checked for, and which stand (design 8.2, 8.3; AIR-10, TM-6, TM-7).

One line a gap and one a funding decision are owed; at most three opening lines, and one for each disputed finding in the
slot for those, may come with them. Every line rests on findings of the report, says nothing they do not, and is dropped when
all of them are moved. After a return only the lines it names are owed again. A slot with no line keeps its finding.
"""

from collections import namedtuple

from airpath import shown, wording
from readiness import cleantext, detect, runstate
from readiness.refusal import Refusal

GAP, FUNDING, DISPUTED, OPENING = "gap", "funding", "disputed", "opening"
SLOTS = (GAP, FUNDING, DISPUTED, OPENING)
MOST_OPENING = 3

# One slot: what it is called, the findings a line of it has to name, and whether it is owed or only allowed.
Slot = namedtuple("Slot", "slot findings owed")


def slots(view):
    """The slots of the report as it stands, the opening ones first and the rest in print order."""
    made = [Slot(OPENING, (), False)] * MOST_OPENING
    made += [Slot(FUNDING, _of_decision(view, finding), True) for finding in shown.in_place(view, shown.FUNDING)]
    made += [Slot(GAP, (finding.id,), True) for finding in shown.in_place(view, shown.GAPS)]
    return made + [Slot(DISPUTED, (finding.id,), False) for finding in shown.in_place(view, shown.DISPUTED)]


def _of_decision(view, finding):
    """A funding decision's own finding, and the one it is about unless that one is disputed."""
    under = view.state.findings[finding.key]
    return (finding.id,) if shown.disputed(under) else (finding.id, under.id)


def owed(view):
    """[(slot, (finding IDs))] the writer owes, as the plan of a run asks for them.

    After a return this also holds the lines that were only allowed and came back.
    """
    made = [(slot.slot, slot.findings) for slot in slots(view) if slot.owed]
    if view.state.returned is not None:
        made += [(draft.slot, tuple(draft.findings)) for draft in view.state.drafts.values()
                 if draft.returned and draft.slot in (OPENING, DISPUTED)]
    return made


def returned(view):
    """The lines and findings a return named, in the order drafted: what the second round may write again."""
    if view.state.returned is None:
        return [], set()
    return ([view.state.drafts[name] for name in view.state.returned["drafts"]],
            set(view.state.returned["findings"]))


def _is_returned(view, slot, findings):
    back, named = returned(view)
    if not back and not named:
        return True
    return bool(named & set(findings)) or any(
        draft.slot == slot and set(draft.findings) == set(findings) for draft in back)


def texts_of(view, findings):
    """Everything the findings themselves say: the texts a line's numbers, dates and names have to come from."""
    made = []
    for name in findings:
        finding = view.state.findings[name]
        made += [finding.content["statement"], finding.content["reason"], shown.about(view, finding)]
        made += [shown.part_text(view, finding, held["name"]) for held in finding.content["parts"]]
        if finding.decision is not None:
            made += [finding.decision["decided_by"], finding.decision["date"]]
    return [text for text in made if text]


def results_of(view, findings):
    """The result words a line about these findings may use."""
    made = []
    for name in findings:
        finding = view.state.findings[name]
        code = "disputed" if shown.disputed(finding) else finding.result
        made += [view.word(code)] if code else []
    return made


def check_line(view, slot, findings, text):
    """Refuse a writer's line for the first thing wrong with it, else the body of its event, less ID and round."""
    if slot not in SLOTS:
        raise Refusal("line_slot_unknown")
    if not findings:
        raise Refusal("line_without_finding")
    if len(set(findings)) != len(findings):
        raise Refusal("line_finding_repeated")
    _check_findings(view, findings)
    _check_slot(view, slot, tuple(findings))
    text = cleantext.clean(text, wording.LINE_LENGTH)
    hits = detect.scan(text)
    if hits:
        raise Refusal("detector_hit", rule=hits[0].rule)
    wording.check_line(text, texts_of(view, findings), list(view.labels.values()), results_of(view, findings),
                       view.vocabulary(), exempt=list(view.files))
    if slot == DISPUTED and view.word("disputed") not in wording.result_words(text, view.vocabulary()):
        raise Refusal("line_softens_dispute")
    return {"slot": slot, "findings": list(findings), "text": text}


def _check_findings(view, findings):
    for name in findings:
        finding = view.state.findings.get(name)
        if finding is None or finding.status not in runstate.PRINTED:
            raise Refusal("line_finding_not_in_report", finding=name)
        if finding.moved:
            raise Refusal("line_finding_moved", finding=name)


def _check_slot(view, slot, findings):
    disputes = [name for name in findings if shown.disputed(view.state.findings[name])]
    if slot != DISPUTED and disputes:
        raise Refusal("line_disputed_elsewhere", finding=disputes[0])
    if slot == OPENING:
        wanted = findings
    else:
        wanted = next((made.findings for made in slots(view) if made.slot == slot and set(made.findings) & set(findings)), ())
    if set(wanted) != set(findings):
        raise Refusal("line_slot_differs", slot=slot)
    second = view.state.returned is not None
    if second and not _is_returned(view, slot, findings):
        raise Refusal("line_not_returned", slot=slot)
    there = [draft for draft in runstate.kept_drafts(view.state)
             if draft.slot == slot and draft.round == 1 + second and set(draft.findings) == set(findings)]
    if slot == OPENING:
        back = [draft for draft in returned(view)[0] if draft.slot == slot and set(draft.findings) == set(findings)]
        if len(standing(view, OPENING)) >= MOST_OPENING or (back and len(there) >= len(back)):
            raise Refusal("too_many_opening_lines", limit=MOST_OPENING)
    elif there:
        raise Refusal("line_already_there", slot=slot)


def standing(view, slot):
    """The lines of a slot that print: kept, none whose findings have all moved, the last round's for the same findings."""
    held = {}
    for draft in runstate.kept_drafts(view.state):
        if draft.slot == slot and not all(view.state.findings[name].moved for name in draft.findings):
            at = (draft.id,) if slot == OPENING else tuple(sorted(draft.findings))
            if at not in held or held[at].round <= draft.round:
                held[at] = draft
    return list(held.values())[:MOST_OPENING] if slot == OPENING else list(held.values())


def line_of(view, slot, finding_id):
    """The line that stands for a finding in a slot, or None."""
    return next((draft for draft in standing(view, slot) if finding_id in draft.findings), None)


def dropped_with(view, finding_id):
    """The IDs of the kept lines that have no finding left once this one is moved too."""
    moved = {made.id for made in view.state.findings.values() if made.moved} | {finding_id}
    return [draft.id for draft in runstate.kept_drafts(view.state)
            if finding_id in draft.findings and set(draft.findings) <= moved]


def for_writer(view):
    """What `confirmed_findings` returns: each slot with its findings, and of each finding what a line may rest on.

    A moved finding is not among them. `slots` is [(slot, (IDs), owed)], `findings` one dict a finding.
    """
    made = slots(view)
    second = view.state.returned is not None
    if second:
        made = [slot for slot in made if slot.slot != OPENING and _is_returned(view, slot.slot, slot.findings)]
        made += [Slot(OPENING, tuple(draft.findings), True) for draft in returned(view)[0] if draft.slot == OPENING]
    findings = [made_of(view, finding) for finding in shown.printed(view) if not finding.moved]
    return {"slots": [tuple(slot) for slot in made], "findings": findings, "labels": list(view.labels.values())}


def as_line(made):
    """One finding of `made_of` as a line of text."""
    return "%(finding)s %(about)s: %(result)s, %(basis)s. %(statement)s" % made


def draft_line(draft):
    """One drafted line with its ID, its slot and what it rests on."""
    return "%s %s (%s): %s" % (draft.id, draft.slot, ", ".join(draft.findings), draft.text)


def made_of(view, finding):
    """One finding as the writer and the reviewer read it, by its words."""
    code = "disputed" if shown.disputed(finding) else finding.result
    return {"finding": finding.id, "about": shown.about(view, finding), "statement": finding.content["statement"],
            "result": view.word(code) if code else shown.WORDS["none"], "basis": view.word(finding.content["basis"]),
            "parts": ["%s: %s" % (held["name"], shown.part_text(view, finding, held["name"]))
                      for held in finding.content["parts"]]}
