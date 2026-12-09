"""A list a person approves over several calls (design 5.4).

A list that does not fit one prompt is split, never lengthened. Each call says which part of how many it is and carries the
list's hash; the act takes effect when every part is recorded against the same hash, and a list that changed has another
hash, so it starts over. The state holds what was recorded; nothing is kept here.
"""

import hashlib

from readiness import callers
from readiness.refusal import Refusal

MOST_PARTS = 99
SHORT_HASH = 16
LONGEST_PART = "99 of 99"


def list_hash(value):
    """The hash of a list: SHA-256 of its canonical JSON."""
    return hashlib.sha256(callers.canonical(value)).hexdigest()


def part_text(part, parts):
    """Which part a call is, as the person reads it."""
    return "%d of %d" % (part, parts)


def pack(items, fits):
    """The items in order, in as few groups as fit. `fits(group)` says whether a call could carry a group.

    An item that fits no call alone is a refusal that names its place: it cannot be shown, so it cannot be approved.
    """
    groups = []
    for place, item in enumerate(items, 1):
        if groups and fits(groups[-1] + [item]):
            groups[-1].append(item)
        elif fits([item]):
            groups.append([item])
        else:
            raise Refusal("item_too_long", item=place)
    if len(groups) > MOST_PARTS:
        raise Refusal("too_many_parts", limit=MOST_PARTS, parts=len(groups))
    return groups


def recorded(pending, sha256, parts):
    """The numbers of the parts already recorded of this list. `pending` is the state's, or None; another list has none."""
    if pending is None or (pending.sha256, pending.parts) != (sha256, parts):
        return set()
    return set(pending.got)
