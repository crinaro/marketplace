"""The state of a run: a pure fold of its parsed events, and the counts the report prints (design 5.5, 7.3, 8.2).

No disk and no clock: the only time here is the one each event carries. `apply` refuses an event that is out of order and
then leaves the state as it was; `tried` asks whether an event would be refused without changing anything, so a caller
tries an event before the store writes it.
"""

import copy

from readiness import foldfindings, foldrun, runstate
from readiness.refusal import Refusal

PERSON_ACTS = ("consent", "route", "route_confirmed", "setting", "source_described", "read_back", "demonstration",
               "subjects_confirmed", "subject_late", "owner_acceptance",
               "confirmation", "group_confirmed", "decision", "gave_up", "import", "scan_chosen", "scan_item")
# What a person's answer on a card records, with no prompt of the host's: the request with its sponsor, and the end of the
# person's part. They are counted apart, never as prompted.
CARD_ACTS = ("scope", "person_done")
HANDLERS = {**foldrun.HANDLERS, **foldfindings.HANDLERS}


def new(needs_challenge=runstate.always):
    """The state of a run with no event."""
    return runstate.State(needs_challenge=needs_challenge)


def fold(events, needs_challenge=runstate.always):
    """The state after these events, or the first refusal."""
    state = new(needs_challenge)
    for event in events:
        apply(state, event)
    return state


def apply(state, event):
    """Add one parsed event to the state. A refused event changes nothing."""
    if event["type"] not in HANDLERS:
        raise Refusal("unknown_type")
    if event["seq"] <= state.seq:
        raise Refusal("out_of_order", seq=event["seq"])
    HANDLERS[event["type"]](state, event)
    state.seq, state.at = event["seq"], event["at"]
    by = event["by"]
    if by["token"] in state.tokens:
        state.tokens[by["token"]].last_at = event["at"]
    if event["type"] in PERSON_ACTS and by["tool_use_id"] is not None:
        state.prompts.add(by["tool_use_id"])
    if event["type"] in CARD_ACTS and by["tool_use_id"] is not None:
        state.unprompted.add(by["tool_use_id"])
    return state


def tried(state, event):
    """The state this event would give, the given one left as it is, or the refusal."""
    return apply(copied(state), event)


def copied(state):
    """A copy that shares nothing with the state but the plugin's rule."""
    return copy.deepcopy(state, {id(state.needs_challenge): state.needs_challenge})


def counts(state, challengers=runstate.CHALLENGERS):
    """Every number of the limits block that the store alone gives (8.2), zeros included.

    A call refused past the first recorded ones is counted by its last `refusal_count`, which holds the number for that
    tool and code that was counted and not stored one by one: the two are added.
    """
    found = list(state.findings.values())
    live = [made for made in found if made.status not in runstate.CLOSED]
    confirmed_about = {made.subject for made in found if made.status == "confirmed"}
    read = {source for token in state.tokens.values() for source, _ in token.reads}
    refused = {key: sum(pair) for key, pair in state.refusals.items()}
    done = state.person_done or {"operator_answered": False, "operator_confirmed": False}
    made = {
        "sources": len(state.sources),
        "sources_read": len(read & set(state.sources)),
        "sources_refused": len(state.sources_refused),
        "answers": len(state.answers),
        "answers_refused": len(state.answers_refused),
        "findings": len(found),
        "not_checked": sum(one.result == "not_checked" for one in live),
        "proposals_refused": sum(number for (tool, _, _), number in refused.items()
                                 if tool in ("finding_propose", "finding_revise")),
        "findings_refused": sum(one.status == "refused" for one in found),
        "findings_given_up": sum(one.status == "given_up" for one in found),
        "subjects_given_up": len({about for _, about in state.unfiled_subjects}),
        "open_disputes": sum(one.status == "open_dispute" for one in found),
        "decided": sum(one.decision is not None for one in found),
        "moved": sum(one.moved for one in found),
        "assessed_nothing_confirmed": len({one.subject for one in found} - confirmed_about),
        "roles_interviewed": len({one["role"] for one in state.answers.values() if one["state"] == "answered"}),
        "questions_added": len(runstate.kept_questions(state)),
        "operator_answered": done["operator_answered"],
        "operator_confirmed": done["operator_confirmed"],
        "calls_refused": sum(refused.values()),
        "calls_not_attested": sum(count for (_, _, attested), count in refused.items() if not attested),
        "acts_prompted": len(state.prompts),
        "acts_unprompted": len(state.unprompted),
        "confirm_acts_prompted": len(state.confirm_prompts),
        "findings_acted_on": sum(one.confirmation is not None for one in found),
        "sessions": len(state.sessions),
        "instructions_found": len(state.instructions),
        "renders": len(state.renders),
    }
    made.update(runstate.person_counts(state))
    made["challenges"] = {name: _by_challenger(state, name) for name in challengers}
    return made


def _by_challenger(state, name):
    mine = [record for record in state.challenges.values() if runstate.role(record.challenger) == name]
    filed = [record for record in mine if record.objected]
    answered = [record.answer["act"] for record in filed if record.answer is not None]
    rejoined = [record.rejoin["act"] for record in filed if record.rejoin is not None]
    return {"examined": len(mine), "filed": len(filed), "accepted": answered.count("accepted"),
            "revised": answered.count("revised"), "held": answered.count("held"),
            "settled": rejoined.count("settled"), "maintained": rejoined.count("maintained"),
            "first_looks": sum(record.first_look for record in mine)}
