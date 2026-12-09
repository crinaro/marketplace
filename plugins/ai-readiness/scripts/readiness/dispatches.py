"""Issuing, closing, reissuing and giving up a dispatch (design 5.2, 6, 7.3; TM-4).

Each function checks and returns the body of the event the caller appends; `pending` returns the events the helper owes by
itself, and the caller appends them until there is none. Times are event times (`YYYY-MM-DDTHH:MM:SSZ`): `now` is given, and
a token's last call is the later of its last event and what this process remembers. A coordinator can never drop an
obligation: it can fail a dispatch once, which reissues the rest, and only the person's act gives a role up.
"""

import datetime

from readiness import cleantext, obligations, runstate
from readiness.refusal import Refusal

LIVE_SECONDS = 120


def issue(flow, agent, sha256, models, missing_model=False):
    """The `token` body of the first dispatch due of an agent, its reissues first.

    `models` is the model each agent asks for. `missing_model` is a reissue's: the dispatch failed for lack of the model,
    so the assessors' is asked for instead (6). A role holds to that for the rest of the run.
    """
    wanted = [made for made in flow.dispatches() if made.agent == agent]
    if not wanted:
        raise Refusal("dispatch_not_due")
    made = wanted[0]
    if missing_model and made.reissue_of is None:
        raise Refusal("not_a_reissue")
    return _token(flow, cleantext.make_id("dispatch", len(flow.state.dispatches) + 1), made, sha256,
                  _model(flow, agent, models, missing_model))


def bind(flow, token, agent_id):
    """The `token` body of a token's first use."""
    made = flow.state.tokens.get(token)
    if made is None:
        raise Refusal("token_unknown")
    if made.agent_id is not None:
        raise Refusal("token_bound")
    return dict(_empty(token, made.dispatch), act="bound", agent_id=agent_id)


def close_failed(flow, dispatch, now, last_call=None):
    """The `dispatch_closed` body when the host reports the agent ended with something left: once per dispatch."""
    made = _open(flow, dispatch)
    left = _left(flow, made)
    if not left:
        raise Refusal("nothing_left", dispatch=made.id)
    if made.failures:
        raise Refusal("second_failure", dispatch=made.id, act="dispatch_give_up")
    _not_live(flow, made, now, last_call)
    return _closed(made, "failed", len(left))


def try_again(flow, dispatch, sha256, models, now, last_call=None, missing_model=False):
    """The `token` body when the person says to try a twice failed dispatch again: a new token, the same obligations."""
    made = _open(flow, dispatch)
    _second_failure(made)
    left = _left(flow, made)
    if not left:
        raise Refusal("nothing_left", dispatch=made.id)
    _not_live(flow, made, now, last_call)
    batch = left if made.phase in obligations.BATCHED else []
    due = obligations.Due(made.agent, made.phase, batch, made.reissue_of)
    return _token(flow, made.id, due, sha256, _model(flow, made.agent, models, missing_model))


def give_up(flow, dispatch, now, last_call=None):
    """The `gave_up` body the person is asked to approve: the agent, and the subjects its remaining work is about."""
    made = _open(flow, dispatch)
    _second_failure(made)
    _not_live(flow, made, now, last_call)
    items = flow.owed().get(made.agent, [])
    return {"dispatch": made.id, "agent": made.agent, "phase": made.phase,
            "subjects": obligations.subjects_of(flow.state, flow.phase, items)}


def pending(flow):
    """The (type, body) of every event the helper owes now: dispatches that are over, and what a role given up leaves.

    The caller appends and applies them and asks again, until this is empty.
    """
    made = [("dispatch_closed", body) for body in _over(flow)]
    for agent, items in flow.owed().items():
        if agent in flow.state.gave_up:
            by_finding = flow.phase in obligations.BATCHED
            made.append(("given_up_role", {
                "agent": agent, "phase": flow.phase, "findings": list(items) if by_finding else [],
                "subjects": [] if by_finding else obligations.subjects_of(flow.state, flow.phase, items)}))
    return made


def consequences(flow):
    """What giving up has cost, for the note and the limits block (7.3)."""
    return {"ended": flow.ended, "fixed_questions_only": flow.fixed_questions_only,
            "no_drafted_lines": flow.no_drafted_lines, "no_model_read": flow.no_model_read,
            "roles": sorted(flow.state.gave_up)}


def assessors_model(flow, models):
    """The alias the assessors ask for."""
    return models[flow.due_in("first_pass")[0]]


def same_tier(flow, models):
    """The roles whose reissue asked for the assessors' alias instead of their own, for the method note (TM-9)."""
    alias = assessors_model(flow, models)
    return sorted({made.agent for made in flow.state.tokens.values()
                   if made.model == alias and models.get(made.agent) != alias})


def idle_seconds(flow, dispatch, now, last_call=None):
    """Whole seconds since the dispatch's token last called."""
    token = flow.state.tokens[flow.state.dispatches[dispatch].token]
    last = max([token.last_at] + ([last_call] if last_call else []))
    return int((_moment(now) - _moment(last)).total_seconds())


def _over(flow):
    """The closing bodies of the open dispatches that are over."""
    for made in runstate.open_dispatches(flow.state):
        left = _left(flow, made)
        if made.agent in flow.state.gave_up:
            yield _closed(made, "given_up", len(left))
        elif flow.ended:
            yield _closed(made, "phase_closed", len(left))
        elif not left:
            yield _closed(made, "met", 0)


def _left(flow, made):
    """What a dispatch has still to do. A phase closes only when nothing is left, so a past one leaves nothing."""
    if made.phase != flow.phase:
        return []
    return obligations.left_of(made, flow.owed())


def _open(flow, dispatch):
    made = flow.state.dispatches.get(dispatch)
    if made is None:
        raise Refusal("unknown_dispatch")
    if made.closed is not None:
        raise Refusal("already_closed", dispatch=made.id)
    return made


def _second_failure(made):
    if not made.failures:
        raise Refusal("not_a_second_failure", dispatch=made.id, act="dispatch_close")


def _not_live(flow, made, now, last_call):
    idle = idle_seconds(flow, made.id, now, last_call)
    if idle < LIVE_SECONDS:
        raise Refusal("dispatch_live", dispatch=made.id, idle=idle, limit=LIVE_SECONDS)


def _moment(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def _model(flow, agent, models, missing_model):
    if missing_model or agent in same_tier(flow, models):
        return assessors_model(flow, models)
    return models[agent]


def _empty(token, dispatch):
    return {"id": token, "dispatch": dispatch, "act": None, "sha256": None, "agent": None, "phase": None, "batch": None,
            "model": None, "reissue_of": None, "agent_id": None}


def _token(flow, dispatch, due, sha256, model):
    made = _empty(cleantext.make_id("token", len(flow.state.tokens) + 1), dispatch)
    made.update(act="issued", sha256=sha256, agent=due.agent, phase=due.phase, batch=list(due.batch), model=model,
                reissue_of=due.reissue_of)
    return made


def _closed(made, how, left):
    return {"dispatch": made.id, "token": made.token, "agent": made.agent, "phase": made.phase, "how": how,
            "left": left}
