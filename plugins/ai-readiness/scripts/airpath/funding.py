"""Which gaps may be put to a funding decision, in which order, and which are printed (design 7.4; AIR-9).

The helper, not an author, lists the candidates by the printed rule: a sensitive exposure; then work with no owner; then
an undecided duplicate; then a delay, that is a wait on a step that the sponsor named as worth changing (question 17), a
gap by the requirements' own definition, stated by a role or shown. A wait nobody named so is no gap. Ties go by place on the
path, then by the finding's ID, so the same findings give the same list in any order they arrive. At most five go to the
analyst; the report prints the first three whose own finding and underlying finding are both confirmed. None is a result.
Pure functions over finding bodies.
"""

from readiness import cleantext, rules
from readiness.refusal import Refusal

from airpath import duplicates, kinds, subjects

NO_OWNER = "no_owner"
DUPLICATION = "duplication"
DELAY = "delay"
RULE = (kinds.SENSITIVE, NO_OWNER, DUPLICATION, DELAY)
MOST_LISTED = kinds.MOST_CANDIDATES
MOST_PRINTED = 3
WAIT_BASES = (rules.STATED, rules.SHOWN)


def _part(finding, name):
    for part in finding["parts"]:
        if part["name"] == name:
            return part
    return None


def _id_number(finding_id):
    prefix = cleantext.ID_PREFIXES["finding"] + "-"
    if type(finding_id) is not str or not finding_id.startswith(prefix) or not finding_id[len(prefix):].isdigit():
        raise Refusal("not_a_finding_id")
    return int(finding_id[len(prefix):])


def rule_of(finding):
    """The rule that makes a finding a candidate (a word of `RULE`), or None."""
    kind = finding["kind"]
    if kind == kinds.EXPOSURE:
        return kinds.SENSITIVE if kinds.SENSITIVE in finding["tags"] else None
    if kind == kinds.FIVE:
        owner = _part(finding, kinds.OWNER)
        return NO_OWNER if owner is not None and owner["state"] == rules.NOBODY else None
    if kind == kinds.DUPLICATE:
        return DUPLICATION if duplicates.standing(finding) == duplicates.UNDECIDED else None
    if kind == kinds.DELAY:
        wait = _part(finding, kinds.WAIT)
        stated = wait is not None and wait["state"] == rules.ANSWERED and finding["basis"] in WAIT_BASES
        return DELAY if stated else None
    return None


def _place(order, subject):
    places = order if type(order) is dict else {name: at for at, name in enumerate(order, 1)}
    if subject == subjects.PATH:
        return 0
    if subject not in places:
        raise Refusal("finding_off_path")
    return places[subject]


def candidates(findings, order, eligible=None):
    """At most five candidates as `{finding, subject, rule, rank}`, the first being the one to fund first.

    `order` is the path order, a list of subject IDs or a dict of ID to place; `eligible`, when given, holds the IDs of
    findings that may be listed (those the rounds have settled and nobody gave up).
    """
    held = []
    for finding in findings:
        rule = rule_of(finding)
        if rule is not None and (eligible is None or finding["id"] in eligible):
            held.append((RULE.index(rule), _place(order, finding["subject"]), _id_number(finding["id"]), finding, rule))
    held.sort(key=lambda item: item[:3])
    return [{"finding": item[3]["id"], "subject": item[3]["subject"], "rule": item[4], "rank": at}
            for at, item in enumerate(held[:MOST_LISTED], 1)]


def printed(listed, funding, confirmed, most=MOST_PRINTED):
    """The candidates to print, in listed order: the first `most` whose funding finding and underlying one are confirmed."""
    own = {(finding["subject"], finding["key"]): finding["id"] for finding in funding if finding["kind"] == kinds.FUNDING}
    made = []
    for item in listed:
        funded = own.get((item["subject"], item["finding"]))
        if funded is not None and funded in confirmed and item["finding"] in confirmed:
            made.append({"funding": funded, "finding": item["finding"], "subject": item["subject"],
                         "rule": item["rule"], "place": len(made) + 1})
    return made[:most]
