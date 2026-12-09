"""What page one counts about calls: refusals, calls nobody signed, and tool-use IDs already used (design 5.2; TM-1).

The first 200 refusals of a run are stored one by one. After that a refusal only raises a number, by tool, code and whether
the call was signed; the number is stored when it has doubled and at every phase close, so a flood adds a few lines.
`count` in a `refusal_count` event is how many refusals of that kind were counted and not stored one by one, so far in the
run. A session that ends between two such events loses what it counted since; `flush` before printing, and the page equals
the store.
"""

from collections import namedtuple

from readiness import schema
from readiness.refusal import Refusal

STORED_ONE_BY_ONE = 200
SIGNED = ("main", "agent")

Kind = namedtuple("Kind", "tool code attested")


def tally(events):
    """The refusals these events hold, by `Kind`: how many were stored one by one, and the last number of the others."""
    stored, counted = {}, {}
    for event in events:
        if event["type"] not in ("refusal", "refusal_count"):
            continue
        body = event["body"]
        kind = Kind(body["tool"], body["code"], body["attested"])
        if event["type"] == "refusal":
            stored[kind] = stored.get(kind, 0) + 1
        else:
            counted[kind] = body["count"]
    return stored, counted


def totals(events):
    """How many refusals of each `Kind` the store holds: what page one prints."""
    stored, counted = tally(events)
    kinds = sorted(set(stored) | set(counted), key=lambda kind: (kind.tool or "", kind.code, kind.attested))
    return {kind: stored.get(kind, 0) + counted.get(kind, 0) for kind in kinds}


def not_attested(events):
    """How many refused calls nobody had signed; every unsigned call but the one that starts is refused."""
    return sum(count for kind, count in totals(events).items() if not kind.attested)


class Counters:
    """The counts of one open store. `tools` are our tools' names; a call to any other is counted without a name."""

    def __init__(self, store, tools):
        self.store = store
        self._tools = frozenset(tools)
        stored, self._written = tally(store.events)
        self._stored = sum(stored.values())
        self._counted = dict(self._written)
        self._used = set()
        self._seen = 0
        self._note_uses()

    def _note_uses(self):
        for event in self.store.events[self._seen:]:
            if event["by"]["tool_use_id"] is not None:
                self._used.add(event["by"]["tool_use_id"])
        self._seen = len(self.store.events)

    @property
    def attested(self):
        """How many signed calls are known: every one of this session, and those of earlier ones that left an event."""
        self._note_uses()
        return len(self._used)

    def use(self, tool_use_id):
        """Note a signed call's tool-use ID, once its signature was checked; a reused one is refused."""
        self._note_uses()
        if tool_use_id in self._used:
            raise Refusal("tool_use_reused")
        self._used.add(tool_use_id)

    def refused(self, code, by, tool=None, phase=None, finding=None, dispatch=None):
        """Record a refusal: an event while there is room, then a number."""
        kind = Kind(tool if tool in self._tools else None, code, by["caller"] in SIGNED)
        if self._stored < STORED_ONE_BY_ONE:
            self.store.append("refusal", dict(
                tool=kind.tool, code=code, attested=kind.attested, phase=phase, finding=finding, dispatch=dispatch), by)
            self._stored += 1
            return
        self._counted[kind] = self._counted.get(kind, 0) + 1
        if self._counted[kind] >= 2 * self._written.get(kind, 0):
            self._write(kind, phase)

    def flush(self, phase=None):
        """At every phase close, and before a report: store each number that changed since it was stored."""
        for kind, count in list(self._counted.items()):
            if count != self._written.get(kind, 0):
                self._write(kind, phase)

    def _write(self, kind, phase):
        self.store.append("refusal_count", dict(
            tool=kind.tool, code=kind.code, attested=kind.attested, count=self._counted[kind], phase=phase),
            schema.no_caller())
        self._written[kind] = self._counted[kind]
