"""What each phase still waits for, and from whom (design 7.3's table; TM-3, TM-4).

`OWED` has one function for each phase of the grants. It returns {holder: what is left}, the holder being an agent's scoped
name, `person` or `coordinator`. A phase closes when nothing is left, so an empty phase closes at once and a phase cannot
close with one record missing. The plugin's own rules arrive as a `Plan`.
"""

from collections import namedtuple

from readiness import runstate
from readiness.refusal import Refusal

PERSON = "person"
COORDINATOR = "coordinator"
BATCH = 20
MOST_CANDIDATES = 5

# The plugin's rules, each a function of the state:
#   owed(state, phase, agent)     [(kind, subject, key)] an author still owes in a filing phase
#   register_proposed(state)      whether the subject register is all there
#   questions_due(state, phase)   the questions a person has still to be asked in that phase
#   candidates(state)             finding IDs a funding finding may be about, in order
#   lines(state)                  [(slot, (finding IDs))] the writer owes
#   needs_challenge(finding)      whether a finding is challenged at all
#   skips(state, phase)           whether a phase owes nothing in this run, whatever its rule says (None: none is skipped)
#   continues(state)              whether the run has begun its second pass (None: it never does)
Plan = namedtuple("Plan", "owed register_proposed questions_due candidates lines needs_challenge skips continues",
                  defaults=(None, None))

# A dispatch to issue. `reissue_of` is the failed dispatch whose rest it is.
Due = namedtuple("Due", "agent phase batch reissue_of")

FILING = ("first_pass", "funding_pass")
BATCHED = ("challenge", "answer", "rejoin", "funding_challenge", "funding_answer", "funding_rejoin", "check", "person")


def phase_of(grants, phase):
    """A phase's row of the grants."""
    for row in grants["phases"]:
        if row["id"] == phase:
            return row
    raise Refusal("unknown_phase")


def owed(state, phase, grants, plan):
    """What is left in a phase, as {holder: [left]}. A holder with nothing left is not in it."""
    if phase not in OWED:
        raise Refusal("unknown_phase")
    if plan.skips is not None and plan.skips(state, phase):
        return {}
    left = OWED[phase](state, phase_of(grants, phase), plan)
    return {holder: items for holder, items in left.items()
            if items and (phase in BATCHED or (holder, phase) not in state.discharged)}


def due_dispatches(state, phase, left):
    """The dispatches to issue now: one for each agent with something left and no open dispatch for it, in batches of at
    most 20 findings where the phase goes by finding."""
    due = []
    for agent, items in left.items():
        if agent in (PERSON, COORDINATOR) or agent in state.gave_up:
            continue
        opened = runstate.open_dispatches(state, agent, phase)
        failed = [made for made in state.dispatches.values() if made.closed == "failed" and made.reissued_by is None
                  and (made.agent, made.phase) == (agent, phase)]
        if phase not in BATCHED:
            if not opened:
                due.append(Due(agent, phase, [], failed[-1].id if failed else None))
            continue
        covered = {item for made in opened for item in made.batch}
        for made in failed:
            rest = [item for item in items if item in made.batch and item not in covered]
            covered.update(rest)
            if rest:
                due.append(Due(agent, phase, rest, made.id))
        rest = [item for item in items if item not in covered]
        due.extend(Due(agent, phase, rest[at:at + BATCH], None) for at in range(0, len(rest), BATCH))
    return due


def left_of(dispatch, left):
    """What of its obligations a dispatch of the current phase has still to do."""
    items = left.get(dispatch.agent, [])
    return [item for item in items if item in dispatch.batch] if dispatch.phase in BATCHED else list(items)


def subjects_of(state, phase, items):
    """The subjects some obligations of a phase are about, each once."""
    if phase in FILING:
        about = [subject for _, subject, _ in items]
    elif phase in BATCHED:
        about = [state.findings[item].subject for item in items]
    else:
        about = []
    return list(dict.fromkeys(about))


def wave_of(state, phase):
    """The findings a challenge, answer or rejoin phase is about: the first pass's, or the funding wave's only."""
    wave = "funding_pass" if phase.startswith("funding") else "first_pass"
    return [made for made in state.findings.values() if made.wave == wave]


def _consent(state, _row, _plan):
    return {PERSON: [] if state.consents else ["consent_record"]}


def _route(state, _row, _plan):
    made = runstate.route_of(state)
    return {PERSON: [] if made and made["approved"] == "yes" else ["route_record"]}


def _scope(state, _row, _plan):
    return {PERSON: [] if state.scope and state.scope["accepted"] else ["scope_record"]}


def _sources(state, _row, _plan):
    unread = [name for name, sha256 in runstate.consented_files(state, "source")
              if not runstate.settled_file(state, name, sha256)]
    unsaid = [name for name, made in state.sources.items() if made["kind"] == "file" and name not in state.described]
    return {COORDINATOR: unread, PERSON: unsaid}


def _plan(state, row, _plan):
    return {row["due"][0]: [] if state.question_order is not None else ["order"]}


def _plan_challenge(state, row, _plan):
    return {row["due"][0]: [made.id for made in state.added_questions.values() if not made.challenged]}


def _plan_answer(state, row, _plan):
    return {row["due"][0]: [made.id for made in state.added_questions.values() if made.objection and not made.answer]}


def _interview(state, row, plan):
    return {PERSON: list(plan.questions_due(state, row["id"]))}


def _map(state, row, plan):
    return {row["due"][0]: [] if plan.register_proposed(state) else ["register"]}


def _map_crosscheck(state, row, _plan):
    return {row["due"][0]: [] if state.crosscheck is not None else ["crosscheck"]}


def _map_answer(state, row, _plan):
    return {row["due"][0]: [point["id"] for point in state.crosscheck or () if point["id"] not in state.point_answers]}


def _freeze(state, _row, _plan):
    return {PERSON: [] if state.frozen else ["subjects_confirm"]}


def _first_pass(state, row, plan):
    filed = {(made.author, made.kind, made.subject, made.key) for made in state.findings.values()}
    return {agent: [triple for triple in plan.owed(state, row["id"], agent) if (agent,) + tuple(triple) not in filed]
            for agent in row["due"]}


def _challenge(state, row, _plan):
    made_by = {runstate.role(agent): agent for agent in row["due"]}
    left = {agent: [] for agent in row["due"]}
    for made in wave_of(state, row["id"]):
        if made.status in ("open", "challenged"):
            for name in runstate.missing_challengers(state, made):
                left[made_by[name]].append(made.id)
    return left


def _needs(state, row, _plan):
    answered = {made["need"] for made in state.answers.values()}
    return {PERSON: [record.id for made in wave_of(state, row["id"]) if made.status not in runstate.CLOSED
                     for record in runstate.challenges_of(state, made)
                     if record.needs_person and not record.first_look and record.id not in answered]}


def _answer(state, row, _plan):
    left = {agent: [] for agent in row["due"]}
    for made in wave_of(state, row["id"]):
        if made.status == "challenged":
            left.setdefault(made.author, []).append(made.id)
    return left


def _rejoin(state, row, _plan):
    made_by = {runstate.role(agent): agent for agent in row["due"]}
    left = {agent: [] for agent in row["due"]}
    for made in wave_of(state, row["id"]):
        if made.status == "answered":
            waiting = [runstate.role(record.challenger) for record in runstate.objections_of(state, made)
                       if record.rejoin is None]
            for name in waiting + runstate.missing_first_looks(state, made):
                left[made_by[name]].append(made.id)
    return left


def _funding_pass(state, row, plan):
    filed = {made.key for made in state.findings.values() if made.wave == row["id"]}
    return {row["due"][0]: [(None, state.findings[name].subject, name) for name in candidates(state, plan)
                            if name not in filed]}


def candidates(state, plan):
    """The findings a funding finding may be about: the plugin's list, the first five of it."""
    return list(plan.candidates(state))[:MOST_CANDIDATES]


def _check(state, row, _plan):
    return {row["due"][0]: [made.id for made in state.findings.values()
                            if made.status == "settled" and made.decision is None]}


def _person(state, row, _plan):
    return {PERSON: [] if state.person_done else ["person_done"],
            row["recheck"]["due"][0]: runstate.recheck_owed(state)}


def _lines(state, row, plan, number):
    there = [made for made in state.drafts.values() if made.round == number]
    return {row["due"][0]: [(slot,) + tuple(about) for slot, about in plan.lines(state)
                            if not any(made.slot == slot and set(about) <= set(made.findings) for made in there)
                            and not _moved(state, about)]}


def _moved(state, about):
    return bool(about) and all(state.findings[name].moved for name in about)


def _compose(state, row, plan):
    return _lines(state, row, plan, 1)


def _review(state, row, _plan):
    return {row["due"][0]: [made.id for made in state.findings.values()
                            if made.status in runstate.PRINTED and made.id not in state.reviews]}


def _recompose(state, row, plan):
    """The writer's second round: the lines that were returned, or those of the findings that were; all of them when the
    return names neither."""
    if state.returned is None:
        return {row["due"][0]: []}
    back = [(state.drafts[name].slot, set(state.drafts[name].findings)) for name in state.returned["drafts"]]
    named = set(state.returned["findings"])
    left = _lines(state, row, plan, 2)
    agent = row["due"][0]
    if back or named:
        left[agent] = [line for line in left[agent] if named & set(line[1:]) or any(
            slot == line[0] and set(line[1:]) <= about for slot, about in back)]
    return left


def _done(state, _row, _plan):
    """A report of this pass: a run continued from a quick one owes the full report after the quick one."""
    return {COORDINATOR: [] if len(state.renders) > state.quick_renders else ["render"]}


OWED = {
    "consent": _consent, "route": _route, "scope": _scope, "sources": _sources, "plan": _plan,
    "plan_challenge": _plan_challenge, "plan_answer": _plan_answer, "interview_1": _interview, "map": _map,
    "map_crosscheck": _map_crosscheck, "map_answer": _map_answer, "freeze": _freeze, "interview_2": _interview,
    "first_pass": _first_pass, "challenge": _challenge, "needs": _needs, "answer": _answer, "rejoin": _rejoin,
    "funding_pass": _funding_pass, "funding_challenge": _challenge, "funding_needs": _needs,
    "funding_answer": _answer, "funding_rejoin": _rejoin, "check": _check, "person": _person, "compose": _compose,
    "review": _review, "recompose": _recompose, "done": _done,
}
