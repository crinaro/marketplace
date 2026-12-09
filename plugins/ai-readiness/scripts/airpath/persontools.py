"""The person's sixteen acts as tools: what the host's prompt showed is what is recorded (design 5.4; RDC-11, RDC-12, RDC-25).

Nineteen are prompted for. The two of `acttable.CARD` are recorded from the person's answer on a card, without a prompt; the
grants put them on the coordinator's side, and they are read and checked here as every act is.

Every act goes one way: what came over the wire in plain words is taken back to its short names; `acts` composes what may be
sent now, compares the call with it argument by argument, and gives the events; those are recorded together, all of them tried before the first is written. Three do more. An import brings its
records as sources in the same act. A new run closes this one and begins the next with its own key. Deletion needs no run,
takes away what is ours, and leaves a session that answers `start` and nothing else.
"""

import functools

from airpath import acts, acttable, coordinatortools, personview, saying
from airpath.saying import Section, words
from readiness import approve, callers, cleantext, importing, purge, runstate
from readiness.refusal import Refusal

PERSON_ACT = "person_act"
WITH_ITEMS = ("consent_record",)
NEW_RUN = "new_run"
NEXT = "Next: state."


def act(session, call, given):
    """One act of the person's, recorded."""
    given = taken(call.tool, given)
    imports = personview.Imports(session, call.budget)
    items = personview.current_items(session) if call.tool in WITH_ITEMS else None
    events = _events(call, given, personview.view(session, call, imports, items))
    if call.tool == "settings_set" and given["setting"] == NEW_RUN:
        return call.result.say("Begun: %s, with a key of its own. %s" % (session.new_run(call.by), NEXT))
    if call.tool == "import_file":
        events = events + _records(session, call, events[0][1], imports)
    session.run.record_all(events, call.by)
    saying.add(call.result, _said(session, call.tool, given))
    return call.result.say(NEXT)


def taken(tool, given):
    """A call's arguments under their short names; it may be no longer than a prompt can show."""
    callers.check_plain(given)
    callers.check_act_length(given)
    return approve.unwire(acttable.table()[tool], given)


def _events(call, given, view):
    """The events of a call; a refusal names its argument as the prompt does."""
    try:
        return acts.event_for(call.tool, given, view, call.caller)
    except Refusal as refusal:
        raise approve.in_words(acttable.table()[call.tool], refusal) from None


def _records(session, call, taken, imports):
    """The `source` events of an import, its text counted toward what agents may be given; over that, it is refused whole."""
    found, made = imports.read[taken["name"]], []
    first = int(session.next_id("source").split("-")[1])
    for at, record in enumerate(found.records):
        call.budget.add_text(len(record.text))
        body, _ = importing.source_of(record, cleantext.make_id("source", first + at), taken["id"], taken["name"],
                                      found.header)
        made.append(("source", body))
    return made


def _said(session, tool, given):
    """What was recorded: the act, its part, and what a person should know of it."""
    made = [words("Recorded: %s." % tool)]
    if "part" in given:
        made.append(words("Part %s. A list takes effect when all its parts are recorded." % given["part"]))
    if tool == "import_file":
        held = list(session.state.imports.values())[-1]
        made.append(words("Taken in: %s, %d records; %d of other kinds left out." % (
            held["id"], held["records"], held["dropped"])))
    if tool == "route_record" and not runstate.route_open(session.state, session.number):
        made += saying.fixed(session.parts.texts, "refused.route")
    return made


def delete_all(session, call, given):
    """Take away everything of ours, and say what went, what could not, and what is not reached."""
    _events(call, taken(call.tool, given), personview.view(session, call))
    texts, done = session.parts.texts, purge.delete_all(session.layout, session.lock)
    session.close()
    made = saying.fixed(texts, "delete.done", files=len(done.removed), leftovers=done.leftovers)
    if done.could_not:
        made += saying.fixed(texts, "delete.failed", names=["%s (%s)" % item for item in done.could_not])
    if done.not_ours:
        made += saying.fixed(texts, "delete.not_ours", names=list(done.not_ours))
    made += saying.fixed(texts, "delete.your_copies")
    if done.ignore == purge.KEPT:
        made += saying.fixed(texts, "delete.ignore_kept")
    parts = made + coordinatortools.not_reached(texts)
    saying.put(call, [Section((part,)) for part in parts], None)
    return call.result


@functools.lru_cache(maxsize=None)
def tools():
    """The sixteen, as a `session.Session` takes them."""
    made = {}
    for one in map(approve.declare, acttable.table().values()):
        function = delete_all if one["name"] == "delete_all" else act
        made[one["name"]] = (one["inputSchema"], function, one["description"], PERSON_ACT)
    return made
