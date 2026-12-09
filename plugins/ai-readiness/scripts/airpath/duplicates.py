"""Pairs of systems or teams doing the same work, and whether anybody decided to keep both (design 7.2; AIR-4).

A pair is two systems or two teams of the register, named lower ID first. A pair that was decided has who decided it and
why, and is no gap; an undecided one is. One finding on `path` says none was seen. The shape of a finding lives in
`kinds`; this module reads findings and pairs. Pure functions over plain values.
"""

from readiness import rules
from readiness.refusal import Refusal

from airpath import kinds, subjects

NONE_SEEN = "none_seen"
DECIDED = "decided"
UNDECIDED = "undecided"
DISPUTED = "disputed"
GROUPS = (subjects.SYSTEM, subjects.TEAM)


def _needed(finding):
    for part in finding["parts"]:
        if part["name"] == kinds.NEEDED:
            return part["text"]
    return None


def standing(finding):
    """Where one duplicate finding stands: none seen on this path, decided, undecided, or disputed between sources."""
    if finding["kind"] != kinds.DUPLICATE:
        raise Refusal("not_a_duplicate")
    if finding["key"] == kinds.NONE_KEY:
        return NONE_SEEN
    if finding["result"] == "disputed":
        return DISPUTED
    return UNDECIDED if _needed(finding) == kinds.UNDECIDED else DECIDED


def is_gap(finding):
    """Only an undecided pair is a gap: decided with who and why is not, and "none seen" is not."""
    return rules.is_gap(finding, {kinds.DUPLICATE: kinds.kinds((), ())[kinds.DUPLICATE]})


def pairs(register, named):
    """The pairs a person named, each as (first, second) lower ID first, once each, in the order named.

    Both must be live subjects of one group, systems or teams; at most as many as a run may hold.
    """
    groups = {item["id"]: item["kind"] for item in (register["subjects"] if type(register) is dict else register)}
    made = []
    for pair in named:
        if type(pair) not in (list, tuple) or len(pair) != 2:
            raise Refusal("pair_wrong_shape")
        first, second = sorted(pair, key=subjects.number)
        if first == second or first not in groups or second not in groups:
            raise Refusal("pair_not_in_register")
        if groups[first] != groups[second] or groups[first] not in GROUPS:
            raise Refusal("pair_not_of_one_group")
        if (first, second) not in made:
            made.append((first, second))
    if len(made) > kinds.MOST_PAIRS:
        raise Refusal("too_many_pairs", limit=kinds.MOST_PAIRS)
    return made


def summary(findings):
    """What the duplicate findings add up to: whether none was seen, the pairs with where each stands, the gaps."""
    held = [finding for finding in findings if finding["kind"] == kinds.DUPLICATE]
    pair_findings = [finding for finding in held if finding["key"] != kinds.NONE_KEY]
    return {
        "none_seen": any(finding["key"] == kinds.NONE_KEY for finding in held),
        "pairs": [{"finding": finding["id"], "pair": (finding["subject"], finding["key"]), "standing": standing(finding)}
                  for finding in pair_findings],
        "gaps": [finding["id"] for finding in pair_findings if is_gap(finding)],
    }
