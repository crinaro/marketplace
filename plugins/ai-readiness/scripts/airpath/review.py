"""What the report's reader is given, what they may record, and the one return (design 8.4, 7.3; TM-7).

`reading` is what `report_read` returns in review: the reader's description with where it comes from, the draft in print
order, the confirmed findings that will stand in the evidence file alone, the drafted lines and what still needs a record.
`back` is what it returns to the writer after the return. A finding recorded as changing nothing is moved, and its lines
with it; a sensitive exposure is not, and which finding is one is worked out here and taken from no tag.
"""

from airpath import compose, report, shown
from readiness import cleantext, detect, runstate
from readiness.refusal import Refusal

CHANGES, NOTHING = "changes", "changes_nothing"
WORDS_LENGTH = 200
REASON_LENGTH = 300


def reading(view, facts):
    """[(name, text)] in the order to read."""
    reader = facts.persona
    places = shown.places(view)
    rest = [compose.made_of(view, made) for made in shown.printed(view) if places[made.id] == shown.EVIDENCE]
    return [
        ("persona", reader["text"]),
        ("persona source", reader["source"]),
        ("persona read by somebody in that role", shown.WORDS["yes" if reader["read_by_someone_in_role"] else "no"]),
        ("draft", report.draft_text(view, facts)),
        ("in the evidence file only", "\n".join(compose.as_line(one) for one in rest)),
        ("drafted lines", "\n".join(compose.draft_line(draft) for draft in runstate.kept_drafts(view.state))),
        ("findings to record", "\n".join(due(view))),
    ]


def due(view):
    """The findings with no record yet, in print order, those of the evidence file last."""
    ordered = [made.id for place in shown.REPORT_PLACES + (shown.EVIDENCE,) for made in shown.in_place(view, place)]
    return [name for name in ordered if name not in view.state.reviews]


def back(view):
    """What the writer is given after the return: why, the lines it named and their findings; nothing else of the draft."""
    if view.state.returned is None:
        raise Refusal("nothing_returned")
    drafts, named = compose.returned(view)
    ids = list(dict.fromkeys([name for draft in drafts for name in draft.findings] + sorted(named)))
    return {"reason": view.state.returned["reason"],
            "lines": [{"line": draft.id, "slot": draft.slot, "findings": list(draft.findings), "text": draft.text}
                      for draft in drafts],
            "findings": [compose.made_of(view, view.state.findings[name]) for name in ids]}


def _text(text, limit, field):
    if not text:
        raise Refusal("review_needs_" + field)
    cleantext.clean(text, limit)
    hits = detect.scan(text)
    if hits:
        raise Refusal("detector_hit", rule=hits[0].rule)
    return text


def _in_report(view, finding_id):
    finding = view.state.findings.get(finding_id)
    if finding is None or finding.status not in runstate.PRINTED:
        raise Refusal("finding_not_in_report", finding=finding_id)
    return finding


def check_record(view, finding_id, act, would_change=None, reason=None):
    """The body of a `review` event, or a refusal: one record a finding, with its one sentence."""
    if act not in (CHANGES, NOTHING):
        raise Refusal("review_act_unknown")
    finding = _in_report(view, finding_id)
    if finding_id in view.state.reviews:
        raise Refusal("already_reviewed", finding=finding_id)
    if (reason if act == CHANGES else would_change) is not None:
        raise Refusal("review_field_not_expected", act=act)
    if act == CHANGES:
        would_change = _text(would_change, WORDS_LENGTH, "would_change")
    else:
        reason = _text(reason, WORDS_LENGTH, "reason")
        if shown.sensitive(view, finding):
            raise Refusal("sensitive_exposure_stays", finding=finding_id)
    return {"finding": finding_id, "act": act, "would_change": would_change, "reason": reason}


def moved_body(view, finding_id):
    """The body of the `moved` event a record of `changes_nothing` brings, with the lines that go along; or None."""
    record, finding = view.state.reviews.get(finding_id), view.state.findings.get(finding_id)
    if record is None or record["act"] != NOTHING or finding.moved or shown.sensitive(view, finding):
        return None
    return {"finding": finding_id, "dropped": compose.dropped_with(view, finding_id)}


def check_return(view, reason, drafts, findings=()):
    """The body of the one `return` event, or a refusal. It names lines that stand, and says what is wrong with them."""
    if view.state.returned is not None:
        raise Refusal("return_used")
    if not drafts:
        raise Refusal("return_names_no_line")
    there = {draft.id for slot in compose.SLOTS for draft in compose.standing(view, slot)}
    for name in drafts:
        if name not in there:
            raise Refusal("line_not_in_draft", line=name)
    if len(set(drafts)) != len(drafts):
        raise Refusal("return_repeats_line")
    for name in findings:
        _in_report(view, name)
    return {"reason": _text(reason, REASON_LENGTH, "reason"), "findings": list(dict.fromkeys(findings)),
            "drafts": list(drafts)}
