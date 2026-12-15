"""How a run's findings read on a page, and on which one each stands (design 7.2, 7.5, 8.1, 8.2; RDC-2, RDC-11, TM-7).

`View` is a state with the fixed texts and the question set it is read with. From it come a finding's effective result, whether
it is a gap, disputed or a sensitive exposure (worked out here, taken from no tag), what it is about, and its one place: the
path table, the gaps, the funding decisions, the disputed, the baseline, or the evidence file alone. The HTML of every text
somebody else wrote is made here too: escaped, labels and file names in a marked span, a sign that begins a formula marked.
Pure functions; nothing here opens a file.
"""

import datetime
import html
from collections import namedtuple

from airpath import acttexts, funding, kinds, owners, questions, subjects, wording
from readiness import rules, runstate, schema

PLUGIN = "ai-readiness"
MARK = schema.MARK + PLUGIN
KEPT_DAYS = 90

PATH, FUNDING, GAPS, DISPUTED, BASELINE, EVIDENCE = "path", "funding", "gaps", "disputed", "baseline", "evidence"
REPORT_PLACES = (PATH, FUNDING, GAPS, DISPUTED, BASELINE)

RESULTS = {"achieved": "result.1", "partly_achieved": "result.2", "described_not_shown": "result.3",
           "not_achieved": "result.4", "disputed": "result.5", "does_not_apply": "result.6", "not_checked": "result.7"}
BASES = {rules.SHOWN: "basis.shown", rules.DOCUMENTED: "basis.documented", rules.STATED: "basis.stated",
         rules.NONE: "basis.none"}
GROUNDS = (rules.SHOWN, rules.DOCUMENTED, rules.STATED)
OWNERS = {owners.ACCEPTED: "owner.accepted", owners.PROPOSED: "owner.proposed", owners.NOBODY: "owner.nobody"}

FORMULA = "=+-@\t\r＝＋－＠"
GUARD = "› "

# Our own short words for a page: headings, columns and marks. Sentences are in the fixed texts.
WORDS = {
    "late": "added late",
    "path": "The path", "gaps": "Gaps", "funding": "To decide on first",
    "disputed": "Disputed", "baseline": "Baseline", "limits": "Limits", "method": "How it was made",
    "step": "Step", "team": "Team or system", "owner": "Owner", "result": "Result and basis", "measure": "Measure",
    "value": "Value", "mark": "Mark", "role": "Role", "period": "Period", "not_confirmed": "not confirmed",
    "in_evidence": "in the evidence file", "withheld": "withheld", "undecided": "undecided", "cost": "Cost",
    "blank": "blank", "on": "on", "first": "First position, by", "second": "Second position, by",
    "person": "the person asked", "accounts": "Accounts from", "nobody_looked": "nobody looked",
    "nobody_knows": "nobody knows", "no_question": "no question asks for it", "not_filed": "nothing was filed",
    "sensitive_exposure": "sensitive exposure", "no_owner": "no owner", "duplication": "duplication", "delay": "delay",
    "none": "none", "yes": "yes", "no": "no", "not_known": "not known", "pair": "and", "whole_path": "the whole path",
    "owner_not_named": "an owner, not named", "worth_changing": "a wait the sponsor named as worth changing",
    "reach": "What you use, and what it may reach", "answers": "Your answers", "nobody": "nobody",
    "nothing_said": "nothing", "declined": "declined to answer", "not_done": "not done",
}

# What the caller knows and the state does not. `questions` names the question set as it is printed, `persona` is the persona
# file's object, `leftovers` how many of a system's own files were skipped.
Facts = namedtuple("Facts", "run date version questions persona deletion_date leftovers", defaults=(0,))


def late(subject):
    """A subject's label as a report shows it: one the person added after the list was confirmed says so (TM-2)."""
    return "%s (%s)" % (subject.label, WORDS["late"]) if subject.late else subject.label


def personal_account(state):
    """Whether the route this run went by is one person's own account: its holder recorded as the card's own choice for it
    (the owner, 2026-11-26). The run goes on as for an approved route; the report states the risk."""
    route = runstate.route_of(state)
    own = acttexts.CARDS["route_record"]["account_holder"][0]
    return route is not None and " ".join(route["account_holder"].split()).casefold() == own.casefold()


class View:
    """A state and what it is read with. `register` is the live register, `labels` ID to label, `files` name to source ID."""

    def __init__(self, state, texts, question_set):
        self.state = state
        self.texts = texts
        self.question_set = question_set
        self.role_only = bool(state.settings.get("role_only"))
        self.kinds = kinds.kinds([topic for topic, _ in questions.screening_topics(question_set)],
                                 [topic for topic, _ in questions.environment_topics(question_set)])
        live = [{"id": made.id, "kind": made.kind, "label": late(made), "label_id": made.label_id, "order": made.order}
                for made in runstate.live_subjects(state)]
        self.register = {"subjects": live, "frozen": state.frozen}
        self.order = subjects.order_of(self.register)
        self.labels = {item["id"]: item["label"] for item in live}
        self.files = {made["name"]: name for name, made in state.sources.items()}
        self.exempt = list(self.labels.values()) + list(self.files)

    def word(self, code):
        """The word for a result, a basis or an owner's state, from the fixed texts."""
        return self.texts.entry({**RESULTS, **BASES, **OWNERS}[code]).text

    def vocabulary(self):
        """The result words."""
        return [self.texts.entry(text_id).text for text_id in RESULTS.values()]


def body(finding):
    """A finding as the rules read one, with its effective result."""
    return dict(finding.content, id=finding.id, kind=finding.kind, subject=finding.subject, key=finding.key,
                result=finding.result)


def number(finding):
    """The number in a finding's ID."""
    return int(finding.id.rsplit("-", 1)[1])


def disputed(finding):
    """Whether it prints as disputed: the person disputed it, the rounds left it open, or its sources differ."""
    return finding.status in ("disputed", "open_dispute") or finding.result == "disputed"


def is_gap(view, finding):
    """Whether it is a gap by its kind's own row and its effective result."""
    return rules.is_gap(body(finding), view.kinds)


def sensitive(view, finding):
    """Whether it is a sensitive exposure: by its kind and result, or by its dispute, whatever its stored tags say."""
    if finding.kind != kinds.EXPOSURE:
        return False
    return disputed(finding) or kinds.SENSITIVE in rules.tags_of(body(finding), view.kinds)


def tagged(view, finding):
    """A finding's body with the one tag the funding rule reads."""
    return dict(body(finding), tags=[kinds.SENSITIVE] if sensitive(view, finding) else [])


def printed(view):
    """The findings a report may speak of, in the order filed."""
    return [made for made in view.state.findings.values() if made.status in runstate.PRINTED]


def changes_nothing(view):
    """The IDs of what the reviewer recorded as changing nothing, sensitive exposures apart."""
    return {name for name, record in view.state.reviews.items() if record["act"] == "changes_nothing"
            and not sensitive(view, view.state.findings[name])}


def funded(view):
    """The funding decisions to print, at most three, as `funding.printed` gives them."""
    made = list(view.state.findings.values())
    filed = [finding for finding in made if finding.kind == kinds.FUNDING]
    about_ids = {finding.key for finding in filed}
    ranked = [tagged(view, finding) for finding in made if finding.id in about_ids]
    confirmed = {finding.id for finding in made
                 if finding.status == "confirmed" and not (finding.kind == kinds.FUNDING and finding.moved)}
    return funding.printed(funding.candidates(ranked, view.order), [body(finding) for finding in filed], confirmed)


def places(view):
    """{ID: its one place} of every confirmed, disputed or openly disputed finding."""
    decisions = {item["funding"] for item in funded(view)}
    return {made.id: _place(view, made, decisions) for made in printed(view)}


def _place(view, finding, decisions):
    if finding.moved:
        return EVIDENCE
    if disputed(finding):
        return DISPUTED
    if finding.kind == kinds.STEP:
        return PATH
    if finding.kind == kinds.BASELINE:
        return BASELINE
    if finding.kind == kinds.FUNDING:
        return FUNDING if finding.id in decisions else EVIDENCE
    return GAPS if is_gap(view, finding) else EVIDENCE


def gap_order(view, finding):
    """The sorting key of a gap: the funding rule's order, then the path, then its ID. A gap with no rule comes last."""
    rule = funding.rule_of(tagged(view, finding))
    return (len(funding.RULE) if rule is None else funding.RULE.index(rule), view.order.get(finding.subject, 0),
            number(finding))


def in_place(view, place):
    """The findings of one place in print order."""
    held = places(view)
    chosen = [made for made in printed(view) if held[made.id] == place]
    if place == FUNDING:
        by_id = {made.id: made for made in chosen}
        return [by_id[item["funding"]] for item in funded(view)]
    if place in (GAPS, DISPUTED):
        return sorted(chosen, key=lambda made: gap_order(view, made))
    return sorted(chosen, key=lambda made: (view.order.get(made.subject, 0), number(made)))


def about(view, finding):
    """What a finding is about, in words: the subject's label, the pair's, the topic, the measure or the path."""
    if finding.kind == kinds.FUNDING and finding.key in view.state.findings:
        return about(view, view.state.findings[finding.key])
    if finding.kind == kinds.DUPLICATE and finding.key in view.labels:
        return "%s %s %s" % (view.labels.get(finding.subject, finding.subject), WORDS["pair"], view.labels[finding.key])
    if finding.kind in (kinds.EXPOSURE, kinds.ENVIRONMENT, kinds.BASELINE):
        return questions.topic_label(finding.key)
    return view.labels.get(finding.subject, WORDS["whole_path"])


def part(finding, name):
    """One named part of a finding, or None."""
    for held in finding.content["parts"]:
        if held["name"] == name:
            return held
    return None


def part_text(view, finding, name):
    """What a part says: its text, *nobody* or *not checked*; no owner's name in a role-only run."""
    held = part(finding, name)
    if held is None or held["state"] == rules.NOT_CHECKED:
        return view.word("not_checked")
    if held["state"] == rules.NOBODY:
        return view.word(owners.NOBODY)
    if held["text"] is None or (view.role_only and finding.kind == kinds.FIVE and name == kinds.OWNER):
        return WORDS["owner_not_named"]
    return held["text"]


def basis_of_source(view, source):
    """The most one source can be cited as, by what a person said it is; a missing one carries none."""
    if source is None:
        return rules.NONE
    if source in view.state.answers:
        return rules.SHOWN if source in view.state.demonstrations else rules.STATED
    said = runstate.nature(view.state, source)
    if said is not None and said["nature"] == "imported":
        return rules.STATED
    working = said is not None and said["nature"] in rules.SHOWING_NATURES and said["date"] is not None
    return rules.SHOWN if working else rules.DOCUMENTED


def imported(view, finding):
    """Whether a finding rests on a record of another assessment."""
    return any(view.state.sources.get(cited["source"], {}).get("kind") == "imported"
               for cited in finding.content["citations"])


def owner_rows(view):
    """`owners.states` by subject, from what the person confirmed; an answer in dispute, or with no act, gives no owner."""
    held = [made for made in printed(view) if made.kind == kinds.FIVE and not disputed(made)]
    return {item["subject"]: item for item in owners.states(
        view.register, [body(made) for made in held], view.state.owner_acceptances, view.role_only)}


def deletion_date(state, rendered_on):
    """The day by which the assessment goes: the person's, or 90 days after the render."""
    chosen = state.settings.get("deletion_date")
    if chosen:
        return chosen
    day = datetime.date(*(int(piece) for piece in rendered_on.split("-")))
    return (day + datetime.timedelta(days=KEPT_DAYS)).isoformat()


# HTML. `escape` is the only way a text gets onto a page.


def escape(text):
    """A text as inert HTML."""
    return html.escape(text, quote=True)


def guarded(text):
    """A text whose first sign could begin a formula in a spreadsheet, with a visible mark before it."""
    bare = text.lstrip("  ")
    return GUARD + text if bare and bare[0] in FORMULA else text


def label(text):
    """A label or a file's name in its marked span."""
    return '<span class="l">%s</span>' % escape(guarded(text))


def told(view, text):
    """A text somebody else wrote, as HTML: guarded, escaped, with labels and file names in a marked span.

    In a role-only run a file's name reads as its ID. No text, as a confirmation without words has, is empty.
    """
    if text is None:
        return ""
    made = []
    for piece, marked in wording.spans(guarded(text), view.exempt):
        if marked and view.role_only and piece in view.files:
            piece = view.files[piece]
        made.append('<span class="l">%s</span>' % escape(piece) if marked else escape(piece))
    return "".join(made)


def file_span(view, source):
    """A source as it is named on a page: its ID, and its file's name unless the run shows roles only."""
    made = view.state.sources.get(source)
    return escape(source) if made is None or view.role_only else "%s %s" % (escape(source), label(made["name"]))


def with_basis(view, words, basis):
    """A result, or what stands for one, with its basis beside it. There is no way to write one without the other."""
    return '<span class="r">%s</span>, <span class="b">%s</span>' % (escape(words), escape(view.word(basis)))


def result_html(view, result, basis):
    """A result code with its basis; without a result, the basis alone."""
    if result is None:
        return '<span class="b">%s</span>' % escape(view.word(basis))
    return with_basis(view, view.word(result), basis)


def standing(view, finding):
    """A finding's result with its basis, or what stands in its place: its dispute, no owner, an undecided pair."""
    basis = finding.content["basis"]
    if disputed(finding):
        return result_html(view, "disputed", basis)
    if finding.result is None and is_gap(view, finding):
        gap = {kinds.DUPLICATE: WORDS["undecided"], kinds.DELAY: WORDS["worth_changing"]}
        return with_basis(view, gap.get(finding.kind) or view.word(owners.NOBODY), basis)
    return result_html(view, finding.result, basis)


def marks(view, finding):
    """What stands behind a result: that it is possible and not seen (AIR-5), who decided, and that it rests on an import."""
    made = []
    if finding.kind == kinds.EXPOSURE and questions.is_could(finding.key):
        made.append(view.texts.fill_html("report.possible"))
    if finding.decision is not None:
        made.append(view.texts.fill_html("report.decided", role=finding.decision["decided_by"],
                                         date=finding.decision["date"]))
    if imported(view, finding):
        made.append(view.texts.fill_html("report.imported"))
    return "".join(", " + mark for mark in made)
