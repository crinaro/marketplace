"""What a run's events add up to, as plain data (design 5.5, 7).

The shapes `states.fold` fills, and the questions asked of them that need no plan and no grants: which challenger a result
brings in (7.3), what a token is worth, what is consented, kept or dropped. Nothing here changes a state.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from readiness.refusal import Refusal

BYPASS = "bypass-challenger"
ADVOCATE = "equivalence-advocate"
CHALLENGERS = (BYPASS, ADVOCATE)
CHECKER = "evidence-checker"

REQUIRED_CHALLENGERS = {
    "achieved": (BYPASS,),
    "partly_achieved": (BYPASS, ADVOCATE),
    "not_achieved": (ADVOCATE,),
    "described_not_shown": (ADVOCATE,),
    "disputed": (BYPASS, ADVOCATE),
    "does_not_apply": (BYPASS, ADVOCATE),
    "not_checked": (BYPASS, ADVOCATE),
    None: (BYPASS, ADVOCATE),
}
MOST_FINDINGS = 68

STATUSES = ("proposed", "open", "challenged", "answered", "settled", "open_dispute", "supported", "refused", "confirmed",
            "disputed", "unconfirmed", "given_up")
CLOSED = ("refused", "given_up")
PRINTED = ("confirmed", "disputed", "open_dispute")


WHO = ("just_you", "quick", "group")
CONTINUE = "continue_full"


def just_you(state):
    """Whether the run is about the person alone (a setting recorded before consent, fixed once consent is recorded)."""
    return bool(state.settings.get("just_you"))


def quick(state):
    """Whether the run is a quick group (AIR-14): chosen before consent, and not continued into a full run since."""
    return bool(state.settings.get("quick")) and not state.settings.get(CONTINUE)


def continued(state):
    """Whether a quick run was continued into a full one (AIR-14): the store's second pass."""
    return bool(state.settings.get(CONTINUE))


def no_finding(state):
    """Whether this scope holds no finding and no token: just you, or a quick group not continued (AIR-14)."""
    return just_you(state) or quick(state)


def chosen(state):
    """Which of `WHO` the person recorded as their own act before consent, or None."""
    return next((name for name in WHO if state.settings.get(name)), None)


def always(_finding):
    """Every finding is challenged."""
    return True


def role(agent):
    """An agent's name without the plugin it belongs to."""
    return agent.rsplit(":", 1)[-1]


def required_challengers(result):
    """The challengers a result brings in (7.3)."""
    if result not in REQUIRED_CHALLENGERS:
        raise Refusal("unknown_result")
    return REQUIRED_CHALLENGERS[result]


@dataclass
class Parts:
    """A person's act in parts: what each recorded part holds, against one list hash (5.4)."""
    sha256: str
    parts: int
    got: Dict[int, List[Any]] = field(default_factory=dict)

    def complete(self):
        return len(self.got) == self.parts

    def payloads(self):
        return [item for part in sorted(self.got) for item in self.got[part]]


@dataclass
class Consent:
    seq: int
    list_sha256: str
    terms: Dict[str, Any]
    files: List[Dict[str, Any]]


@dataclass
class Dispatch:
    """One agent sent to one phase. `failures` counts the failed dispatches this one reissues."""
    id: str
    agent: str
    phase: str
    batch: List[str]
    token: str
    reissue_of: Optional[str] = None
    failures: int = 0
    closed: Optional[str] = None
    left: int = 0
    reissued_by: Optional[str] = None


@dataclass
class Token:
    id: str
    dispatch: str
    agent: str
    sha256: str
    model: str
    issued_at: str
    last_at: str
    agent_id: Optional[str] = None
    reads: Set[Tuple[str, int]] = field(default_factory=set)


@dataclass
class Challenge:
    id: str
    finding: str
    challenger: str
    revision: int
    objected: bool
    first_look: bool
    needs_person: bool
    would_change_to: Optional[str]
    body: Dict[str, Any]
    answer: Optional[Dict[str, Any]] = None
    rejoin: Optional[Dict[str, Any]] = None


@dataclass
class Finding:
    """A finding with its revisions. `content` is the last text; `result` is the author's unless a person decided."""
    id: str
    kind: str
    subject: str
    key: str
    author: str
    dispatch: str
    wave: str
    seq: int
    content: Dict[str, Any]
    result: Optional[str]
    author_result: Optional[str]
    first_result: Optional[str]
    last: bool = False
    status: str = "open"
    revision: int = 0
    changed: int = 0
    history: List[Dict[str, Any]] = field(default_factory=list)
    challenges: List[str] = field(default_factory=list)
    checks: List[Dict[str, Any]] = field(default_factory=list)
    decision: Optional[Dict[str, Any]] = None
    confirmation: Optional[Dict[str, Any]] = None
    moved: bool = False


@dataclass
class Subject:
    id: str
    kind: str
    label: str
    label_id: str
    order: int
    withdrawn: bool = False
    late: bool = False


@dataclass
class AddedQuestion:
    id: str
    author: str
    body: Dict[str, Any]
    text: str
    challenged: bool = False
    objection: Optional[Dict[str, Any]] = None
    answer: Optional[Dict[str, Any]] = None


@dataclass
class Draft:
    id: str
    author: str
    slot: str
    findings: List[str]
    text: str
    round: int
    returned: bool = False
    dropped: bool = False


@dataclass
class State:
    """Everything a run's events say. `needs_challenge` is the plugin's, and is the same for every event."""
    needs_challenge: Callable[[Finding], bool] = field(default=always, compare=False)
    seq: int = 0
    at: Optional[str] = None
    ids: Set[str] = field(default_factory=set)
    consent_parts: Optional[Parts] = None
    consents: List[Consent] = field(default_factory=list)
    routes: List[Dict[str, Any]] = field(default_factory=list)
    route_seq: int = 0
    sessions: Set[int] = field(default_factory=set)
    confirmed_sessions: Dict[int, int] = field(default_factory=dict)
    scope: Optional[Dict[str, Any]] = None
    settings: Dict[str, Any] = field(default_factory=dict)
    sources: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    sources_refused: List[Tuple[int, Dict[str, Any]]] = field(default_factory=list)
    described_parts: Optional[Parts] = None
    described: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    imports: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    added_questions: Dict[str, AddedQuestion] = field(default_factory=dict)
    question_order: Optional[List[str]] = None
    question_pairs: List[Dict[str, Any]] = field(default_factory=list)
    answers: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    answers_refused: List[Dict[str, Any]] = field(default_factory=list)
    demonstrations: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    read_back_parts: Optional[Parts] = None
    read_back: Set[str] = field(default_factory=set)
    subjects: Dict[str, Subject] = field(default_factory=dict)
    registered: bool = False
    crosscheck: Optional[List[Dict[str, Any]]] = None
    point_answers: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    subject_parts: Optional[Parts] = None
    frozen: bool = False
    tokens: Dict[str, Token] = field(default_factory=dict)
    dispatches: Dict[str, Dispatch] = field(default_factory=dict)
    gave_up: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    discharged: Set[Tuple[str, str]] = field(default_factory=set)
    unfiled_subjects: List[Tuple[str, str]] = field(default_factory=list)
    findings: Dict[str, Finding] = field(default_factory=dict)
    challenges: Dict[str, Challenge] = field(default_factory=dict)
    owner_parts: Optional[Parts] = None
    owner_acceptances: List[Dict[str, Any]] = field(default_factory=list)
    instructions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    person_done: Optional[Dict[str, Any]] = None
    drafts: Dict[str, Draft] = field(default_factory=dict)
    reviews: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    returned: Optional[Dict[str, Any]] = None
    renders: List[Dict[str, Any]] = field(default_factory=list)
    quick_renders: int = 0
    rendered_on: Optional[str] = None
    quick_on: Optional[str] = None
    refusals: Dict[Tuple[Optional[str], str, bool], List[int]] = field(default_factory=dict)
    prompts: Set[str] = field(default_factory=set)
    unprompted: Set[str] = field(default_factory=set)
    periods: Dict[str, Any] = field(default_factory=dict)
    confirm_prompts: Set[str] = field(default_factory=set)
    grouped: Dict[str, str] = field(default_factory=dict)
    group_sizes: List[Tuple[str, List[str]]] = field(default_factory=list)
    group_rejections: List[Dict[str, Any]] = field(default_factory=list)
    notes: List[Tuple[str, Dict[str, Any]]] = field(default_factory=list)
    scan: Optional[Dict[str, Any]] = None
    scan_answers: Dict[int, str] = field(default_factory=dict)


def finding_of(state, finding_id):
    """A finding by its ID, or a refusal."""
    if finding_id not in state.findings:
        raise Refusal("unknown_finding", finding=finding_id)
    return state.findings[finding_id]


def challenges_of(state, finding):
    """A finding's challenge records, in order."""
    return [state.challenges[challenge] for challenge in finding.challenges]


def objections_of(state, finding):
    """The first-round challenges of a finding that object to it."""
    return [record for record in challenges_of(state, finding) if record.objected and not record.first_look]


def challenged_by(state, finding):
    """The roles that have put a record on a finding, a first look included."""
    return {role(record.challenger) for record in challenges_of(state, finding)}


def missing_challengers(state, finding):
    """The roles the first round still owes a finding a record from, by the result it was filed with."""
    if not state.needs_challenge(finding):
        return []
    there = challenged_by(state, finding)
    return [name for name in required_challengers(finding.first_result) if name not in there]


def missing_first_looks(state, finding):
    """The roles a changed result brings in for a first look, which have put no record on the finding."""
    if finding.author_result == finding.first_result or not state.needs_challenge(finding):
        return []
    there = challenged_by(state, finding)
    return [name for name in required_challengers(finding.author_result) if name not in there]


def positions(state, finding):
    """The results of the two recorded positions on a finding: the author's, and those the challengers held to."""
    against = [record.would_change_to for record in challenges_of(state, finding) if record.objected and (
        record.first_look or (record.rejoin is not None and record.rejoin["act"] == "maintained"))]
    return {"author": [finding.author_result], "challenger": against}


def recheck_owed(state):
    """The findings a person decided that the checker has not seen since."""
    return [finding.id for finding in state.findings.values() if finding.decision and finding.status == "settled"]


def consented(state, area, name, sha256):
    """The number of the first complete consent that named this file with this digest, or None."""
    for consent in state.consents:
        if any((item["area"], item["name"], item["sha256"]) == (area, name, sha256) for item in consent.files):
            return consent.seq
    return None


def consented_files(state, area):
    """The (name, digest) pairs of one area that the latest complete consent names."""
    if not state.consents:
        return []
    return [(item["name"], item["sha256"]) for item in state.consents[-1].files if item["area"] == area]


def settled_file(state, name, sha256):
    """Whether a consented source file has been registered, or refused since it was consented to."""
    if any(source["kind"] == "file" and (source["name"], source["sha256"]) == (name, sha256)
           for source in state.sources.values()):
        return True
    since = consented(state, "source", name, sha256) or 0
    return any(seq > since and refused["area"] == "source" and refused["name"] == name
               for seq, refused in state.sources_refused)


def nature(state, source):
    """What a person said a source or an answer is, with its date: {nature, date}, or None."""
    if source in state.described:
        return state.described[source]
    if source in state.demonstrations:
        shown = state.demonstrations[source]
        return {"nature": shown["nature"], "date": shown["shown_on"]}
    if source in state.sources and state.sources[source]["kind"] == "imported":
        return {"nature": "imported", "date": state.imports[state.sources[source]["import_id"]]["date"]}
    return None


def route_of(state):
    """The route last recorded, or None."""
    return state.routes[-1] if state.routes else None


def route_open(state, session):
    """Whether this session may go past the route acts: the last route is approved, and this session holds to it."""
    made = route_of(state)
    return made is not None and made["approved"] == "yes" and state.confirmed_sessions.get(session) == state.route_seq


def live_subjects(state):
    """The register as it stands, in the order it is shown."""
    return sorted((subject for subject in state.subjects.values() if not subject.withdrawn),
                  key=lambda subject: (subject.order, subject.id))


def open_dispatches(state, agent=None, phase=None):
    """The dispatches not closed, of an agent and a phase when they are named."""
    return [dispatch for dispatch in state.dispatches.values() if dispatch.closed is None
            and agent in (None, dispatch.agent) and phase in (None, dispatch.phase)]


def agent_call(state, event):
    """The dispatch an agent's event belongs to, or a refusal (5.2).

    The signed agent and agent ID must be the ones its token is bound to, and the dispatch must be open.
    """
    by = event["by"]
    if by["caller"] != "agent":
        raise Refusal("not_an_agent")
    token = state.tokens.get(by["token"])
    if token is None:
        raise Refusal("token_unknown")
    if token.agent != by["agent"]:
        raise Refusal("token_of_another_agent")
    if token.agent_id is None:
        raise Refusal("token_not_bound")
    if token.agent_id != by["agent_id"]:
        raise Refusal("token_of_another_agent")
    dispatch = state.dispatches[token.dispatch]
    if dispatch.closed or dispatch.token != token.id or dispatch.agent in state.gave_up:
        raise Refusal("token_dead", dispatch=dispatch.id)
    return dispatch


def in_batch(dispatch, finding):
    """Refuse a finding outside the batch a dispatch names."""
    if finding.id not in dispatch.batch:
        raise Refusal("not_in_batch", finding=finding.id, dispatch=dispatch.id)


def known_source(state, source):
    """Refuse an ID that is neither a source nor an answer."""
    if source is not None and source not in state.sources and source not in state.answers:
        raise Refusal("unknown_source", source=source)


def known_about(state, about):
    """Refuse a subject ID that is not in the register. A word stands for what is about no single subject."""
    if about is not None and "-" in about and (about not in state.subjects or state.subjects[about].withdrawn):
        raise Refusal("unknown_subject", subject=about)


def new_id(state, made):
    """Refuse an ID that is already used."""
    if made in state.ids:
        raise Refusal("id_in_use", id=made)


def kept_questions(state):
    """The added questions that are asked: challenged once, not objected to or reworded, and none of a planner that was
    given up (7.3)."""
    return [question for question in state.added_questions.values()
            if question.challenged and question.author not in state.gave_up and (
                question.objection is None
                or (question.answer is not None and question.answer["act"] == "reworded"))]


def kept_drafts(state):
    """The writer's lines that stand: neither dropped with a moved finding nor returned, and none of a writer that was
    given up (7.3)."""
    return [draft for draft in state.drafts.values()
            if not draft.dropped and not draft.returned and draft.author not in state.gave_up]


def person_counts(state):
    """What `person_done` repeats: findings confirmed, disputed (by the person, or left as an open dispute), and
    supported with no act."""
    def having(*statuses):
        return sum(finding.status in statuses for finding in state.findings.values())
    return {"confirmed": having("confirmed"), "disputed": having("disputed", "open_dispute"),
            "unconfirmed": having("supported", "unconfirmed")}
