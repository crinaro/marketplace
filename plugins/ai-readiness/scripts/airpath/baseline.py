"""The baseline of one path: nine measures, each with a mark, a role and a period or not shown at all (design 7.2; AIR-8,
requirements 12.3).

The script check does not store a figure without them (`kinds` allows no other state for those parts, and a measured one
needs a file of the run as its record and the day it was read). This module is the second hand at the other end: what the
renderer is given is read again, so a stored body that lacks one still prints as withheld and never as a figure. A figure
marked measured whose record is not the source its record part cites, or that has no day it was read, is withheld; an
estimated one with no basis too. A measure with no finding reads as not checked.
"""

from readiness.refusal import Refusal

from airpath import kinds

FIGURE = "figure"
NOT_CHECKED = "not_checked"
WITHHELD = "withheld"
NO_QUESTION = ()
NEEDED_PARTS = (kinds.VALUE, kinds.UNIT, kinds.MARK, kinds.ROLE, kinds.PERIOD)
BY_MARK = {kinds.MEASURED: (kinds.RECORD, kinds.READ_ON), kinds.REPORTED: (), kinds.ESTIMATED: (kinds.BASIS,)}


def _held(finding):
    return {part["name"]: part for part in finding["parts"]}


def _blank(part):
    return part is None or part["state"] != "answered" or type(part["text"]) is not str or not part["text"].strip()


def _missing(finding):
    held = _held(finding)
    gone = [name for name in NEEDED_PARTS if _blank(held.get(name))]
    if kinds.MARK in gone:
        return gone
    mark = held[kinds.MARK]["text"]
    if mark not in kinds.MARKS:
        return gone + [kinds.MARK]
    gone += [name for name in BY_MARK[mark] if _blank(held.get(name))]
    if mark == kinds.MEASURED and kinds.RECORD not in gone:
        cited = {item["source"] for item in finding.get("citations", ()) if item.get("part") == kinds.RECORD}
        if held[kinds.RECORD]["text"] not in cited:
            gone.append(kinds.RECORD)
    return gone


def row(finding):
    """One measure as the report may show it: a figure, not checked with its reason, or withheld with what is missing.

    A figure carries its mark and what the mark needs: the record and the day it was read, or the basis; never both."""
    measure = finding["key"]
    if finding["kind"] != kinds.BASELINE or measure not in kinds.MEASURES:
        raise Refusal("not_a_baseline_finding")
    if finding["result"] == NOT_CHECKED:
        return {"measure": measure, "state": NOT_CHECKED, "reason": finding["reason"], "finding": finding["id"]}
    gone = _missing(finding)
    if gone:
        return {"measure": measure, "state": WITHHELD, "missing": gone, "finding": finding["id"]}
    held = _held(finding)
    made = {name: held[name]["text"] for name in NEEDED_PARTS + BY_MARK[held[kinds.MARK]["text"]]}
    return dict(made, measure=measure, state=FIGURE, finding=finding["id"])


def rows(findings):
    """All nine measures in order. One with no finding is not checked, and says why: nobody filed it."""
    filed = {finding["key"]: finding for finding in findings if finding["kind"] == kinds.BASELINE}
    made = []
    for measure in kinds.MEASURES:
        if measure in filed:
            made.append(row(filed[measure]))
        else:
            reason = "no_question" if measure in NO_QUESTION else "not_filed"
            made.append({"measure": measure, "state": NOT_CHECKED, "reason": reason, "finding": None})
    return made
