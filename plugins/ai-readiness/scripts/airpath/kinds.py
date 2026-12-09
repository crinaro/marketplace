"""The kinds of finding this plugin keeps, and what each author owes (design 7.2, 7.3, 7.4; AIR-3 to AIR-5, AIR-8, AIR-9,
AIR-12).

One table, built as `rules.Kind`s: who writes a kind, what it is about, how many a run may hold, the results an author may
propose, its keys, its named parts, the rule that makes it a gap and the tag the helper gives. Topics of the questions
arrive as arguments, so this module reads no question file. `owed` turns the frozen register, the topics and the funding
candidates into the list each author has to meet; `rules.missing` takes it from there. Every function is pure.

What a finding may cite, as a `Citing` the caller builds from its run (`check_cited`): no finding rests on the answers about
one person's computer alone (AIR-12); what COULD happen on a device is never cited for whether personal accounts ARE used:
that is the device's own finding, a possible exposure (AIR-5); a delay cites what the sponsor said (question 17).

A baseline figure (AIR-8) is marked under section 12.3: *measured* only with the ID of a file of the run as its record, the
period and the day it was read; *reported as measured* by a role with no record; otherwise *estimated*, with the role and
the basis. The record part takes only the IDs of the run's files, so the script check refuses *measured* with none.
"""

from readiness import rules
from readiness.refusal import Refusal

from airpath import subjects

STEP = "step"
FIVE = "five_answers"
DUPLICATE = "duplicate"
EXPOSURE = "exposure"
ENVIRONMENT = "environment"
BASELINE = "baseline"
FUNDING = "funding"
DELAY = "delay"
NAMES = (STEP, FIVE, DUPLICATE, EXPOSURE, ENVIRONMENT, BASELINE, FUNDING, DELAY)

FIRST_PASS = "first_pass"
FUNDING_WAVE = "funding_wave"
WAVES = {STEP: FIRST_PASS, FIVE: FIRST_PASS, DUPLICATE: FIRST_PASS, EXPOSURE: FIRST_PASS, ENVIRONMENT: FIRST_PASS,
         BASELINE: FIRST_PASS, FUNDING: FUNDING_WAVE, DELAY: FIRST_PASS}
AUTHORS = {
    "path-mapper": (STEP, DELAY), "ownership-analyst": (FIVE,), "duplication-analyst": (DUPLICATE,),
    "exposure-screener": (EXPOSURE, ENVIRONMENT), "flow-and-cost-analyst": (BASELINE, FUNDING),
}

SENSITIVE = "sensitive_exposure"
GAP_RESULTS = ("not_achieved", "partly_achieved", "described_not_shown")
ALL_RESULTS = ("achieved", "partly_achieved", "described_not_shown", "not_achieved", "disputed", "not_checked",
               "does_not_apply")

STEP_KEY = "step"
FIVE_KEY = "answers"
STEP_PARTS = ("team", "system", "agents", "wait", "accounts")
WAIT = "wait"
FIVE_PARTS = ("owner", "facts", "decision", "work", "builder")
OWNER = FIVE_PARTS[0]
OWNER_LIMIT = 60

NONE_KEY = "none"
FIRST_DOES = "first"
SECOND_DOES = "second"
NEEDED = "needed"
NEEDED_DECIDED = "needed_decided"
NOT_NEEDED_DECIDED = "not_needed_decided"
UNDECIDED = "undecided"
WHO_DECIDED = "who_decided"
WHY = "why"
DECIDER = "decider"
MOST_PAIRS = 6

MEASURES = ("arrivals", "unsuccessful", "elapsed_typical", "elapsed_slow", "handoffs", "re_entries", "reconciliations",
            "running_cost", "rework")
VALUE = "value"
UNIT = "unit"
MARK = "mark"
ROLE = "role"
PERIOD = "period"
RECORD = "record"
READ_ON = "read_on"
BASIS = "basis"
MEASURED, REPORTED, ESTIMATED = "measured", "reported_measured", "estimated"
MARKS = (MEASURED, REPORTED, ESTIMATED)
COST = "cost"
MOST_CANDIDATES = 5

# A delay the sponsor names as worth changing is a gap (requirements section 2): filed on the step that waits, or as `none`
# on the path where the sponsor named none or was not asked.
WORTH = "worth_changing"
WHY_WORTH = "why"
MOST_DELAYS = 10
PERSONAL = "personal_accounts"


class Citing:
    """What the citation rules know of a run: {answer ID: (file question ID, target)}; the IDs of the file questions about one
    person's computer; that of the one put about devices; {could topic: its device}; that of the sponsor's question of waits."""

    def __init__(self, asked_by, computer, could, devices, waits):
        self.asked_by, self.computer, self.could, self.devices, self.waits = asked_by, computer, could, devices, waits

ANSWERED_ONLY = (rules.ANSWERED,)


def _step_parts():
    return tuple(rules.Part(name) for name in STEP_PARTS)


def _five_parts():
    return tuple(rules.Part(name, limit=OWNER_LIMIT, owner=True) if name == OWNER else rules.Part(name)
                 for name in FIVE_PARTS)


def _duplicate_parts():
    return (
        rules.Part(FIRST_DOES), rules.Part(SECOND_DOES),
        rules.Part(NEEDED, ANSWERED_ONLY, (NEEDED_DECIDED, NOT_NEEDED_DECIDED, UNDECIDED), cited=()),
        rules.Part(WHO_DECIDED), rules.Part(WHY, (rules.ANSWERED, rules.NOT_CHECKED), cited=(rules.ANSWERED,)),
        rules.Part(DECIDER))


def _duplicate_needs():
    return (rules.Need(NEEDED, NEEDED_DECIDED, (WHO_DECIDED, WHY)),
            rules.Need(NEEDED, NOT_NEEDED_DECIDED, (WHO_DECIDED, WHY)))


def _baseline_parts(records):
    """Value, unit, mark, role and period always; the record (a file of the run, cited), the day it was read and the basis
    as the mark needs them (12.3). With no file in the run there is no record to name."""
    record = (rules.Part(RECORD, (rules.ANSWERED, rules.NOT_CHECKED), tuple(records), cited=ANSWERED_ONLY) if records
              else rules.Part(RECORD, (rules.NOT_CHECKED,), cited=()))
    return (
        rules.Part(VALUE, ANSWERED_ONLY, cited=ANSWERED_ONLY), rules.Part(UNIT, ANSWERED_ONLY, cited=()),
        rules.Part(MARK, ANSWERED_ONLY, MARKS, cited=()),
        rules.Part(ROLE, ANSWERED_ONLY, limit=OWNER_LIMIT, cited=()), rules.Part(PERIOD, ANSWERED_ONLY, cited=()),
        record, rules.Part(READ_ON, (rules.ANSWERED, rules.NOT_CHECKED), cited=()),
        rules.Part(BASIS, (rules.ANSWERED, rules.NOT_CHECKED), cited=()))


def _baseline_needs():
    return (rules.Need(MARK, MEASURED, (RECORD, READ_ON)), rules.Need(MARK, ESTIMATED, (BASIS,)))


def _delay_parts():
    return (rules.Part(WAIT, ANSWERED_ONLY, cited=ANSWERED_ONLY),
            rules.Part(WHY_WORTH, (rules.ANSWERED, rules.NOT_CHECKED), cited=(rules.ANSWERED,)))


def delay_key(subject, key, context):
    """The key of a delay: `worth_changing` on a step, or `none` on the path; never both in one run."""
    filed = [tuple(item) for item in context.filed if tuple(item)[0] == DELAY]
    if subject == subjects.PATH:
        return key == NONE_KEY and not [item for item in filed if item[1] != subjects.PATH]
    return (key == WORTH and context.subjects.get(subject) == subjects.STEP
            and (DELAY, subjects.PATH, NONE_KEY) not in filed)


def check_cited(kind, key, cited, citing):
    """Refuse what these cited sources may not carry. `cited` are the IDs of the cited sources; a file has no question."""
    held = [citing.asked_by.get(name, (None, None)) for name in cited]
    parents = [parent for parent, _ in held]
    if cited and all(parent in citing.computer for parent in parents):
        raise Refusal("computer_answers_alone")
    if kind == EXPOSURE and key == PERSONAL and citing.could in parents:
        raise Refusal("could_is_not_do")
    if kind == DELAY and cited and citing.waits not in parents:
        raise Refusal("delay_cites_the_sponsor")


def _citing(kind, citing):
    """A kind whose keys also put its citations to `check_cited`: the rules call the keys with the cited sources."""
    keys = kind.keys

    def named(subject, key, context):
        found = keys(subject, key, context) if callable(keys) else key in keys
        if found:
            check_cited(kind.name, key, list(context.sources), citing)
        return found
    return kind._replace(keys=named)


def pair_key(subject, key, context):
    """The key of a duplicate: `none` on the path, else the second subject of a pair of systems or of teams.

    A pair is filed once, lower ID first; "none seen" and a pair never stand together.
    """
    pairs = [tuple(item) for item in context.filed if tuple(item)[0] == DUPLICATE and tuple(item)[1] != subjects.PATH]
    if subject == subjects.PATH:
        return key == NONE_KEY and not pairs
    group = context.subjects.get(key)
    if group not in (subjects.SYSTEM, subjects.TEAM) or group != context.subjects.get(subject) or key == subject:
        return False
    if (DUPLICATE, subjects.PATH, NONE_KEY) in [tuple(item) for item in context.filed]:
        return False
    return subjects.number(subject) < subjects.number(key)


def _funding_keys(candidates):
    held = {(item["subject"], item["finding"]) for item in candidates}
    return lambda subject, key, _context: (subject, key) in held


def kinds(screening, environment, candidates=(), citing=None, records=()):
    """The table, by name: `screening` and `environment` are the topic IDs of the questions; `candidates` the funding list;
    `citing`, when given, what the citation rules need of the run; `records` the IDs of the run's files, which alone may be a measured figure's record."""
    groups = subjects.GROUPS
    made = {kind.name: kind for kind in (
        rules.Kind(STEP, (subjects.STEP,), 10, (None, "disputed"), (STEP_KEY,), parts=_step_parts()),
        rules.Kind(FIVE, groups, 22, (None, "disputed"), (FIVE_KEY,), parts=_five_parts(),
                   gap_parts=(rules.GapPart(OWNER, rules.NOBODY),)),
        rules.Kind(DUPLICATE, (subjects.PATH, subjects.SYSTEM, subjects.TEAM), MOST_PAIRS, (None, "disputed"), pair_key,
                   parts=_duplicate_parts(), needs=_duplicate_needs(), bare_keys=(NONE_KEY,),
                   gap_parts=(rules.GapPart(NEEDED, rules.ANSWERED, UNDECIDED),)),
        rules.Kind(EXPOSURE, (subjects.PATH,), max(5, len(screening)), ALL_RESULTS, tuple(screening),
                   bare_keys=tuple(screening),
                   gap_results=GAP_RESULTS, tags=((SENSITIVE, GAP_RESULTS + ("disputed",)),)),
        rules.Kind(ENVIRONMENT, (subjects.PATH,), 10, ALL_RESULTS, tuple(environment), bare_keys=tuple(environment),
                   gap_results=GAP_RESULTS),
        rules.Kind(BASELINE, (subjects.PATH,), len(MEASURES), (None, "not_checked"), MEASURES,
                   parts=_baseline_parts(records), needs=_baseline_needs(), dates=(READ_ON,), bare_results=("not_checked",)),
        rules.Kind(FUNDING, (subjects.PATH,) + groups, MOST_CANDIDATES, (None,), _funding_keys(candidates),
                   parts=(rules.Part(COST, (rules.ANSWERED, rules.NOT_CHECKED)),)),
        rules.Kind(DELAY, (subjects.PATH, subjects.STEP), MOST_DELAYS, (None, "disputed", "not_checked"), delay_key,
                   parts=_delay_parts(), bare_keys=(NONE_KEY,), bare_results=("not_checked",),
                   gap_parts=(rules.GapPart(WAIT, rules.ANSWERED),)),
    )}
    return made if citing is None else {name: _citing(kind, citing) for name, kind in made.items()}


def author_of(kind):
    """The agent that writes a kind."""
    for author, written in AUTHORS.items():
        if kind in written:
            return author
    raise Refusal("unknown_kind")


def wave_of(kind):
    """The wave a kind is filed in: the first pass, or the funding wave that follows `rejoin`."""
    if kind not in WAVES:
        raise Refusal("unknown_kind")
    return WAVES[kind]


def _members(register):
    return register["subjects"] if type(register) is dict else list(register)


def _owed_of(kind, members, topics, candidates):
    if kind == STEP:
        return [(STEP, item["id"], STEP_KEY) for item in members if item["kind"] == subjects.STEP]
    if kind == FIVE:
        return [(FIVE, item["id"], FIVE_KEY) for item in members]
    if kind == DUPLICATE:
        named = [tuple(pair) for pair in topics.get("pairs", ())]
        return [(DUPLICATE, first, second) for first, second in named] or [(DUPLICATE, subjects.PATH, NONE_KEY)]
    if kind == EXPOSURE:
        return [(EXPOSURE, subjects.PATH, topic) for topic in topics["screening"]]
    if kind == ENVIRONMENT:
        return [(ENVIRONMENT, subjects.PATH, topic) for topic in topics["environment"]]
    if kind == BASELINE:
        return [(BASELINE, subjects.PATH, measure) for measure in MEASURES]
    if kind == DELAY:
        return [(DELAY, subjects.PATH, NONE_KEY)]
    return [(FUNDING, item["subject"], item["finding"]) for item in candidates[:MOST_CANDIDATES]]


def owed(author, register, topics, candidates, wave=None):
    """What `author` has to file, as (kind, subject, key) in the order owed.

    `register` is the frozen register (or its subjects in path order); `topics` is `{screening, environment}` where
    environment holds only the topics put to someone, and may hold `pairs`, the pairs the person named, each (first,
    second) as `duplicates.pairs` gives them; `candidates` are the funding candidates; `wave` limits it to one wave.
    """
    if author not in AUTHORS:
        raise Refusal("unknown_author")
    members = _members(register)
    made = []
    for kind in AUTHORS[author]:
        if wave is None or WAVES[kind] == wave:
            made += _owed_of(kind, members, topics, candidates)
    return made


def still_owed(author, register, topics, candidates, filed, wave=None, last_pair=True):
    """What `author` still has to file. Where no pair was named, the pairs found stand in for "none seen" once the
    last one is filed as the last. A delay filed on a step stands in for `none` on the path."""
    owes = owed(author, register, topics, candidates, wave)
    pairs = [tuple(item) for item in filed if tuple(item)[0] == DUPLICATE and tuple(item)[1] != subjects.PATH]
    if pairs and last_pair and not topics.get("pairs"):
        owes = [item for item in owes if item[0] != DUPLICATE]
    if any(tuple(item)[0] == DELAY and tuple(item)[1] != subjects.PATH for item in filed):
        owes = [item for item in owes if item[0] != DELAY]
    return rules.missing(owes, filed)
