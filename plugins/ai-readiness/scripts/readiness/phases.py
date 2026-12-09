"""The order of a run: the phase it is in, what is due, what may be called, and what stops the report (design 5.1, 7.3, 8.3).

`Flow` folds events into a state and moves through the grants' phases. Within a pass it only moves forward: a later consent, a
later route or a late answer never reopens a phase. A phase with nothing left closes at once, and a phase with something left
does not close; a role given up ends what it still owed and the run goes on. A run has at most two passes: the plan's
`continues` starts the second once (a quick run continued into a full one, AIR-14), at the first phase, and every phase the
state already meets closes at once. `entered` is the current pass's.
"""

import copy

from readiness import obligations, runstate, states
from readiness.refusal import Refusal

PHASE_OF_SEAL = "first_pass"
MAP = "map"
PLAN = "plan"
COMPOSE = "compose"
REVIEW = "review"
PERSON = "person"
AFTER_THE_END = ("start", "state", "files_list", "delete_all")

# The tool that writes each event. An event the helper writes by itself has none.
EVENT_TOOLS = {
    "consent": "consent_record", "route": "route_record", "route_confirmed": "route_confirm", "scope": "scope_record",
    "scan_chosen": "scan_choice", "scan_item": "scan_confirm",
    "setting": "settings_set", "source_described": "sources_describe", "import": "import_file", "read_back": "answers_read_back", "group_confirmed": "confirm_group",
    "question": "question_propose", "question_challenge": "question_challenge", "question_answer": "challenge_answer",
    "answer": "answer_record", "answer_refused": "answer_record", "demonstration": "answer_demonstration",
    "subject": "subject_propose", "crosscheck": "crosscheck_record", "subjects_confirmed": "subjects_confirm", "subject_late": "subject_add_late", "group_rejected": "group_take_out",
    "gave_up": "dispatch_give_up", "read": "source_read", "finding": "finding_propose", "revision": "finding_revise",
    "challenge": "challenge_file", "challenge_answer": "challenge_answer", "challenge_rejoin": "challenge_rejoin",
    "check": "check_record", "confirmation": "confirm", "decision": "decide", "owner_acceptance": "owner_accept",
    "instruction": "instruction_report", "person_done": "person_done", "draft": "report_lines",
    "review": "review_record", "return": "report_return", "render": "render",
}


class Flow:
    """A run in hand: its state and the phase it is in. `entered` says after which event each phase was reached."""

    def __init__(self, grants, plan):
        self.grants = grants
        self.plan = plan
        self.state = states.new(plan.needs_challenge)
        self.order = [row["id"] for row in grants["phases"]]
        self.phase = self.order[0]
        self.entered = {self.phase: 0}
        self.passes = 1

    def apply(self, event):
        """Add one parsed event, or refuse it and stay as before; then move on past every phase with nothing left."""
        self._gate(event)
        states.apply(self.state, event)
        if self.passes == 1 and self.plan.continues is not None and self.plan.continues(self.state):
            self.passes, self.phase = 2, self.order[0]
            self.entered = {self.phase: self.state.seq}
        self._advance()
        return self

    def tried(self, event):
        """The flow this event would give, this one left as it is, or the refusal."""
        made = copy.copy(self)
        made.state, made.entered = states.copied(self.state), dict(self.entered)
        return made.apply(event)

    @property
    def stage(self):
        return obligations.phase_of(self.grants, self.phase)["stage"]

    @property
    def ended(self):
        """Whether the run is over without a report: the role that makes the register was given up (7.3)."""
        return any(agent in self.state.gave_up for agent in self.due_in(MAP))

    @property
    def fixed_questions_only(self):
        return any(agent in self.state.gave_up for agent in self.due_in(PLAN))

    @property
    def no_drafted_lines(self):
        return any(agent in self.state.gave_up for agent in self.due_in(COMPOSE))

    @property
    def no_model_read(self):
        return any(agent in self.state.gave_up for agent in self.due_in(REVIEW))

    def due_in(self, phase):
        """The agents a phase waits for, by the grants."""
        return [name for name in obligations.phase_of(self.grants, phase)["due"] if name in self.grants["agents"]]

    def owed(self):
        """What the current phase's rule still lacks, {holder: [left]}, whether or not the run has ended."""
        return obligations.owed(self.state, self.phase, self.grants, self.plan)

    def left(self):
        """What the current phase waits for, {holder: [left]}; nothing once the run has ended."""
        return {} if self.ended else self.owed()

    def dispatches(self):
        """The dispatches to issue now."""
        return obligations.due_dispatches(self.state, self.phase, self.left())

    def past(self, phase):
        return self.order.index(self.phase) > self.order.index(phase)

    def later_files(self):
        """The files first named by a consent recorded after the first pass closed: {(area, name, digest)}."""
        first = self.order[self.order.index(PHASE_OF_SEAL) + 1]
        if first not in self.entered:
            return set()
        before, after = set(), set()
        for consent in self.state.consents:
            named = {(item["area"], item["name"], item["sha256"]) for item in consent.files}
            (after if consent.seq > self.entered[first] else before).update(named)
        return after - before

    def _advance(self):
        while not self.ended and self.phase != self.order[-1] and not self.left():
            self.phase = self.order[self.order.index(self.phase) + 1]
            self.entered[self.phase] = self.state.seq

    def _gate(self, event):
        """Refuse an event its phase, its holder or the plan does not allow (the order the fold alone cannot see)."""
        kind, body, by = event["type"], event["body"], event["by"]
        tool = EVENT_TOOLS.get(kind)
        if kind == "source":
            tool = "import_file" if body["kind"] == "imported" else "sources_register"
        if kind == "token" and body["act"] == "issued":
            tool = "token_issue"
        if tool is None:
            self._gate_helper(kind, body)
            return
        row = self.grants["tools"][tool]
        if self.ended and tool not in AFTER_THE_END:
            raise Refusal("run_ended", tool=tool)
        caller = by["agent"] if by["caller"] == "agent" else by["caller"]
        if caller not in row["holders"]:
            raise Refusal("not_a_holder", tool=tool)
        if kind in ("token", "finding") and runstate.no_finding(self.state):  # AIR-14 (review 386): no finding, no token
            raise Refusal("just_you_no_finding" if runstate.just_you(self.state) else "quick_no_finding")
        if kind == "setting":
            _setting_phase(row, body["name"], self)
        elif not _open_in(row, self.phase):
            raise _wrong_stage(tool, row, self)
        if row["token"]:
            made = runstate.agent_call(self.state, event)
            if made.phase != self.phase:
                raise Refusal("token_dead", dispatch=made.id)
        if kind == "token":
            self._gate_token(body)
        if kind == "finding":
            self._gate_finding(body, by["agent"])

    def _gate_helper(self, kind, body):
        if kind == "dispatch_closed" and body["how"] == "met":
            made = self.state.dispatches.get(body["dispatch"])
            if made and made.phase == self.phase and obligations.left_of(made, self.owed()):
                raise Refusal("not_met", dispatch=made.id)
        if kind == "given_up_role":
            items = self.owed().get(body["agent"], [])
            named = items if self.phase in obligations.BATCHED else []
            if body["phase"] != self.phase or not items or set(body["findings"]) != set(named):
                raise Refusal("not_owed")

    def _gate_token(self, body):
        """A token is issued only for a dispatch that is due, whole; or anew for an open reissue (7.3)."""
        if body["phase"] != self.phase:
            raise Refusal("dispatch_not_due")
        if body["dispatch"] in self.state.dispatches:
            made = self.state.dispatches[body["dispatch"]]
            rest = obligations.left_of(made, self.left())
            if body["batch"] != (rest if self.phase in obligations.BATCHED else []):
                raise Refusal("dispatch_not_due")
        elif obligations.Due(body["agent"], body["phase"], body["batch"], body["reissue_of"]) not in self.dispatches():
            raise Refusal("dispatch_not_due")

    def _gate_finding(self, body, agent):
        if agent not in self.due_in(self.phase):
            raise Refusal("not_due")
        if self.phase != PHASE_OF_SEAL and body["key"] not in obligations.candidates(self.state, self.plan):
            raise Refusal("not_a_candidate")


def play(events, grants, plan):
    """The flow after these events, or the first refusal."""
    flow = Flow(grants, plan)
    for event in events:
        flow.apply(event)
    return flow


def due(flow):
    """What is next, for `state`: the phase, its stage, the dispatches to issue, and the acts due of the person and the
    coordinator as (tool or question, what about)."""
    left = flow.left()
    row = obligations.phase_of(flow.grants, flow.phase)
    made = {"phase": flow.phase, "stage": row["stage"], "ended": flow.ended, "dispatches": flow.dispatches(),
            "open": [item.id for item in runstate.open_dispatches(flow.state)], "person": [], "coordinator": []}
    people = left.get(obligations.PERSON, [])
    if flow.phase == PERSON:
        made["person"] = _person_acts(flow)
    elif flow.phase == "sources":
        made["person"] = [("sources_describe", item) for item in people]
        made["coordinator"] = [("sources_register", item) for item in left.get(obligations.COORDINATOR, [])]
    else:
        made["person"] = [(row["acts"][0], item) for item in people]
        made["coordinator"] = [(row["acts"][0], item) for item in left.get(obligations.COORDINATOR, [])]
    return made


def _person_acts(flow):
    found = flow.state.findings.values()
    acts = [("confirm", made.id) for made in found if made.status == "supported"]
    acts += [("decide", made.id) for made in found if made.status == "open_dispute"]
    return acts + [("person_done", "person_done")]


def before_route(grants):
    """The tools a session may call before its route is confirmed."""
    return sorted(name for name, row in grants["tools"].items() if row["before_route"])


def tool_allowed(tool, flow, session, listing=None, setting=None):
    """Nothing when the tool answers now, else a refusal that names the stage it needs (5.1, 4.1).

    `session` is this helper process's number; `listing` is the digest of the folder's list as it is now; `setting` is the
    one setting `settings_set` is asked for.
    """
    row = flow.grants["tools"].get(tool)
    if row is None:
        raise Refusal("unknown_tool")
    if flow.ended and tool not in AFTER_THE_END:
        raise Refusal("run_ended", tool=tool)
    if flow.past("route") and not row["before_route"] and not runstate.route_open(flow.state, session):
        made = runstate.route_of(flow.state)
        raise Refusal("route_not_confirmed" if made["approved"] == "yes" else "route_not_approved", tool=tool)
    if setting is not None or tool == "settings_set":
        _setting_phase(row, setting, flow)
        return
    if not _open_in(row, flow.phase):
        raise _wrong_stage(tool, row, flow)
    for condition, limited in row["when"].items():
        if flow.phase in limited and not _holds(condition, flow, listing):
            raise Refusal("condition_not_met", tool=tool, condition=condition, stage=flow.stage)


def _open_in(row, phase):
    return row["phases"] == "all" or phase in row["phases"]


def _wrong_stage(tool, row, flow):
    """The refusal of a tool out of its stage: the next stage it answers in, or the last when that is past."""
    ahead = [phase for phase in flow.order[flow.order.index(flow.phase):] if phase in row["phases"]]
    wanted = ahead[0] if ahead else row["phases"][-1]
    return Refusal("stage_not_open" if ahead else "stage_over", tool=tool, now=flow.stage,
                   needs=obligations.phase_of(flow.grants, wanted)["stage"])


def _setting_phase(row, setting, flow):
    phases = row["when"].get("setting:%s" % setting)
    if phases is None:
        raise Refusal("unknown_setting")
    if flow.phase not in phases:
        raise _wrong_stage("settings_set", {"phases": phases}, flow)


def _holds(condition, flow, listing):
    if condition == "dispatch_due":
        return bool(flow.dispatches() or runstate.open_dispatches(flow.state, phase=flow.phase))
    if condition == "recheck":
        return bool(runstate.open_dispatches(flow.state, phase=flow.phase))
    if condition == "later_consent":
        return bool(flow.later_files())
    if condition == "sources_changed":
        return bool(flow.state.consents) and listing is not None and listing != flow.state.consents[-1].list_sha256
    raise Refusal("unknown_condition")


def check_person_done(flow, listed):
    """Refuse `person_done` while a recheck is open or a finding's text has changed since `findings_list` returned it.

    `listed` is this process's memory, {finding ID: the number of the last event when it was returned}.
    """
    if flow.phase != PERSON:
        raise _wrong_stage("person_done", flow.grants["tools"]["person_done"], flow)
    waiting = runstate.recheck_owed(flow.state)
    if waiting or runstate.open_dispatches(flow.state, phase=PERSON):
        raise Refusal("recheck_open", act="check_record", **({"finding": waiting[0]} if waiting else {}))
    for made in flow.state.findings.values():
        if made.status not in runstate.CLOSED and listed.get(made.id, 0) < made.changed:
            raise Refusal("finding_not_listed", finding=made.id, act="findings_list")


def render_blocks(flow, counted=None, has_result=lambda made: made.result is not None):
    """Everything that stops the report, as refusals that name the finding and the act that clears it (8.3).

    `counted` is what the report is about to print of `states.counts`; `has_result` says which findings print a result.
    The renderer adds its own: a detector hit and its wording rules.
    """
    blocks = []
    if flow.state.person_done is None:
        blocks.append(Refusal("person_not_done", act="person_done"))
    for made in flow.state.findings.values():
        if made.status not in runstate.PRINTED:
            continue
        absent = runstate.missing_challengers(flow.state, made) + runstate.missing_first_looks(flow.state, made)
        if absent:
            blocks.append(Refusal("no_challenge_record", finding=made.id, challenger=absent[0], act="challenge_file"))
        if made.status != "open_dispute" and not any(
                item["act"] == "supported" and item["revision"] == made.revision
                and item["recheck"] == (made.decision is not None) for item in made.checks):
            blocks.append(Refusal("no_check_record", finding=made.id, act="check_record"))
        if has_result(made) and not made.content["basis"]:
            blocks.append(Refusal("result_without_basis", finding=made.id, act="finding_revise"))
    stored = states.counts(flow.state)
    for what, count in (counted or {}).items():
        if stored.get(what) != count:
            blocks.append(Refusal("count_differs", what=what, act="render"))
    return blocks


def check_render(flow, counted=None):
    """Refuse to render while anything stops the report, with the first thing that does."""
    if not _open_in(flow.grants["tools"]["render"], flow.phase):
        raise _wrong_stage("render", flow.grants["tools"]["render"], flow)
    for block in render_blocks(flow, counted):
        raise block
