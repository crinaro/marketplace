"""The sections of the report, each as blocks of HTML (design 8.1, 8.2; RDC-2, RDC-19, RDC-20, RDC-22, AIR-1, AIR-9, AIR-10).

Every section is a function of the view, and of what the caller knows where it prints that. Fixed sentences come from the
fixed texts and stand once; a finding stands in the one section `shown.places` gives it, and elsewhere by its ID. No
argument sets how a section is worded or ordered.
"""

from airpath import baseline, compose, kinds, limits, owners, shown, subjects
from airpath.pages import EXEMPT, Block
from airpath.shown import WORDS, escape
from readiness import rules, runstate

LIMITS_FIRST = ("limits.supplied", "limits.data", "limits.recorded", "limits.session_typed", "limits.roles", "advisor.copy",
                "advisor.unenforced", "advisor.agreement")
# 12.9: the gap for a personal account is worded by R2 and R3.
PERSONAL_ROUTE = ("personal.r2", "personal.r3")
METHOD_LAST = ("method.reader", "method.no_reader", "method.no_writer", "method.length", "method.topic_groups")
REVIEWER = "value-reviewer"
# 12.4's sentences after the catalog's (`OWN 2026-12-01 (positioning)`), in every report.
OWNER = ("closing.owner", "closing.owner_aim")


def _heading(section, word):
    return Block(section, "heading", "<h2>%s</h2>" % escape(word))


def _text(section, kind, body, css="", **more):
    return Block(section, kind, "<p%s>%s</p>" % (' class="%s"' % css if css else "", body), **more)


def _row(section, kind, cells, **more):
    return Block(section, kind, "<tr>%s</tr>" % "".join("<td>%s</td>" % cell for cell in cells), **more)


def _head_row(section, words):
    return Block(section, "row_head", "<tr>%s</tr>" % "".join("<th>%s</th>" % escape(WORDS[word]) for word in words))


def _line(view, slot, finding):
    """The writer's line for a finding in a slot, as a marked span, or nothing."""
    draft = compose.line_of(view, slot, finding.id)
    return "" if draft is None else ' <span class="w">%s</span>' % shown.told(view, draft.text)


def opening(view, facts):
    """Title, scope, run, the one line of what a funding decision rests on, and at most three opening lines: page one, before
    the path and what to decide on first (AIR-10, A14). Every other count is under "How it was made"."""
    texts, scope = view.texts, view.state.scope
    made = [Block("head", "title", "<h1>%s</h1>" % texts.fill_html("report.title")),
            _text("head", "text", texts.fill_html("report.scope", request=scope["request"])),
            _text("head", "text", texts.fill_html("report.sponsor", sponsor=scope["sponsor"]) + " "
                  + texts.fill_html("report.run", run=facts.run, date=facts.date, version=facts.version,
                                    questions=facts.questions)),
            _text("head", "text", texts.fill_html(limits.RESTS_ON, **limits.rests_on(view)))]
    for draft in compose.standing(view, compose.OPENING):
        ids = ", ".join(escape(name) for name in draft.findings)
        made.append(_text("head", "line", "%s (%s)" % (shown.told(view, draft.text), ids), "w",
                          findings=tuple(draft.findings)))
    return made


def path(view):
    """The path table: one row a step, in path order, whatever was confirmed of it."""
    steps = [item for item in view.register["subjects"] if item["kind"] == subjects.STEP]
    if not steps:
        return []
    held = owner_cells(view)
    made = [_heading("path", WORDS["path"]), _head_row("path", ("step", "team", "owner", "result"))]
    return made + [_step_row(view, item, held) for item in steps]


def _of_subject(view, kind, subject):
    return [made for made in view.state.findings.values()
            if made.kind == kind and made.subject == subject and made.status not in runstate.CLOSED]


def _step_row(view, item, held):
    filed = _of_subject(view, kinds.STEP, item["id"])
    places = shown.places(view)
    cells = [shown.label(item["label"])]
    placed, known = None, False
    if not filed:
        cells += [escape(view.word("not_checked")), held[item["id"]], ""]
    elif places.get(filed[0].id) == shown.PATH:
        step, placed, known = filed[0], filed[0].id, True
        cells[0] += " " + escape(step.id)
        cells += ["%s; %s" % tuple(shown.told(view, shown.part_text(view, step, name)) for name in ("team", "system")),
                  held[item["id"]], shown.standing(view, step) + shown.marks(view, step)]
    else:
        cells += [_elsewhere(view, filed[0], places), held[item["id"]], ""]
    empty = not known and item["id"] not in _subjects_with_owner(view)
    return _row("path", "step", cells, placed=placed, findings=(placed,) if placed else (), empty=empty)


def _elsewhere(view, finding, places):
    """Where a finding stands that is not in this table."""
    place = places.get(finding.id)
    if place == shown.DISPUTED:
        return "%s, %s" % (escape(view.word("disputed")), escape(finding.id))
    if place is None:
        return escape(WORDS["not_confirmed"])
    return "%s, %s" % (escape(WORDS["in_evidence"]), escape(finding.id))


def _subjects_with_owner(view):
    return {subject for subject, row in shown.owner_rows(view).items() if row["finding"] is not None}


def owner_cells(view):
    """{subject: the owner's cell}: the owner and whether they accepted, *nobody*, *not checked*, or the dispute."""
    made = {}
    for subject, row in shown.owner_rows(view).items():
        filed = _of_subject(view, kinds.FIVE, subject)
        if row["finding"] is None:
            made[subject] = escape(view.word("not_checked")) if not filed else _elsewhere(view, filed[0], shown.places(view))
            continue
        cell = escape(view.word(row["state"]))
        if row["owner"] is not None:
            cell = "%s, %s" % (shown.told(view, row["owner"]), cell)
        elif row["state"] in (owners.ACCEPTED, owners.PROPOSED):
            cell = "%s, %s" % (escape(WORDS["owner_not_named"]), cell)
        made[subject] = "%s (%s)" % (cell, escape(row["finding"]))
    return made


def funding_section(view):
    """The printed rule, then at most three decisions with the organization's own cost or a blank."""
    texts = view.texts
    made = [_heading("funding", WORDS["funding"]),
            _text("funding", "rule", " ".join(texts.fill_html(name) for name in texts.ids("report.funding")))]
    for item in shown.funded(view):
        finding = view.state.findings[item["funding"]]
        cost = shown.part(finding, kinds.COST)
        stated = cost is not None and cost["state"] == rules.ANSWERED
        head = '%d. <b>%s</b> <span class="l">%s</span>: %s, %s %s; %s. %s: %s' % (
            item["place"], escape(finding.id), escape(shown.guarded(shown.about(view, finding))),
            escape(WORDS[item["rule"]]), escape(WORDS["on"]), escape(item["finding"]),
            shown.result_html(view, finding.result, finding.content["basis"]), escape(WORDS["cost"]),
            shown.told(view, cost["text"]) if stated else escape(WORDS["blank"]))
        made.append(Block("funding", "decision", "<p>%s.%s</p><p>%s</p>" % (
            head, _line(view, compose.FUNDING, finding), shown.told(view, finding.content["statement"])),
            finding.id, (finding.id,)))
    return made


def ways(view):
    """The one line of ways to close a gap, the five in their fixed order."""
    return '<p class="%s">%s %s.</p>' % (EXEMPT, view.texts.fill_html("report.ways"),
                                         escape("; ".join(view.texts.approaches())))


def _headed(view, finding):
    """A finding's own head: its ID, what it is about, its result with the basis beside it."""
    return '<b>%s</b> <span class="l">%s</span>: %s%s' % (
        escape(finding.id), escape(shown.guarded(shown.about(view, finding))), shown.standing(view, finding),
        shown.marks(view, finding))


def gaps(view):
    """Every confirmed gap in full, in the order of the funding rule, each with the five ways to close it."""
    found = shown.in_place(view, shown.GAPS)
    made = [_heading("gaps", WORDS["gaps"])]
    if shown.personal_account(view.state):
        made.append(_text("gaps", "text", " ".join(view.texts.fill_html(name) for name in PERSONAL_ROUTE)))
    if not found:
        return made + [_text("gaps", "text", view.texts.fill_html("report.no_gap"))]
    for finding in found:
        made.append(Block("gaps", "gap", "<p>%s.%s</p><p>%s</p>%s" % (
            _headed(view, finding), _line(view, compose.GAP, finding), shown.told(view, finding.content["statement"]),
            ways(view)), finding.id, (finding.id,)))
    return made


def disputes(view):
    """Every disputed finding in full, with both positions; a disputed gap has the ways to close it too."""
    found = shown.in_place(view, shown.DISPUTED)
    if not found:
        return []
    made = [_heading("disputed", WORDS["disputed"])]
    for finding in found:
        html = "<p>%s.%s</p>%s" % (_headed(view, finding), _line(view, compose.DISPUTED, finding),
                                   "".join("<p>%s</p>" % said for said in positions(view, finding)))
        if shown.is_gap(view, finding):
            html += ways(view)
        made.append(Block("disputed", "disputed", html, finding.id, (finding.id,)))
    return made


def positions(view, finding):
    """What each side of a dispute says, as HTML: the author's, then the challengers', the person's, or the sources'."""
    basis = finding.content["basis"]
    made = ["%s %s: %s: %s" % (
        escape(WORDS["first"]), escape(runstate.role(finding.author)), shown.result_html(view, finding.author_result, basis),
        shown.told(view, finding.content["statement"]))]
    if finding.status == "disputed":
        made.append("%s %s: %s" % (escape(WORDS["second"]), escape(WORDS["person"]),
                                   shown.told(view, finding.confirmation["words"])))
    made += [_other_position(view, record) for record in held_to(view, finding)]
    if len(made) == 1:
        cited = list(dict.fromkeys(item["source"] for item in finding.content["citations"]))
        made.append("%s %s" % (escape(WORDS["accounts"]), ", ".join(shown.file_span(view, name) for name in cited)))
    return made


def held_to(view, finding):
    """The challenges whose position stands against a finding: maintained in the rejoin, or made in a first look."""
    return [record for record in runstate.challenges_of(view.state, finding) if record.objected and (
        record.first_look or (record.rejoin is not None and record.rejoin["act"] == "maintained"))]


def _other_position(view, record):
    basis = shown.basis_of_source(view, record.body["source"])
    return "%s %s: %s: %s" % (
        escape(WORDS["second"]), escape(runstate.role(record.challenger)),
        shown.result_html(view, record.would_change_to, basis), shown.told(view, record.body["text"]))


def baseline_section(view):
    """Nine measures, each a figure with its mark, role and period, or not checked with the reason."""
    live = {made.key: made for made in view.state.findings.values()
            if made.kind == kinds.BASELINE and made.status not in runstate.CLOSED}
    places = shown.places(view)
    here = [shown.body(made) for made in live.values() if places.get(made.id) == shown.BASELINE]
    made = [_heading("baseline", WORDS["baseline"]),
            _head_row("baseline", ("measure", "value", "mark", "role", "period"))]
    for row in baseline.rows(here):
        finding = live.get(row["measure"])
        name = escape(row["measure"].replace("_", " "))
        if row["finding"] is None and finding is not None:
            cells, placed = [name, _elsewhere(view, finding, places), "", "", ""], None
        else:
            cells, placed = _measure_cells(view, row, name, finding), row["finding"]
        made.append(_row("baseline", "measure", cells, placed=placed, findings=(placed,) if placed else (),
                         empty=row["finding"] is None and finding is None))
    return made


def _mark_cell(view, row):
    """A figure's mark as 12.3 words it: measured from a file of the run and the day it was read; reported as measured with no
    record; or estimated, by whom and on what basis."""
    mark = row[kinds.MARK]
    if mark == kinds.MEASURED:
        return view.texts.fill_html("baseline.measured", record=row[kinds.RECORD], date=row[kinds.READ_ON])
    if mark == kinds.REPORTED:
        return view.texts.fill_html("baseline.reported", role=row[kinds.ROLE])
    return "%s %s" % (view.texts.fill_html("baseline.estimated", role=row[kinds.ROLE]), shown.told(view, row[kinds.BASIS]))


def _measure_cells(view, row, name, finding):
    if row["state"] == baseline.FIGURE:
        return ["%s %s" % (name, escape(row["finding"])),
                shown.told(view, "%s %s" % (row[kinds.VALUE], row[kinds.UNIT]))
                + ", " + shown.standing(view, finding), _mark_cell(view, row)] + [
                    shown.told(view, row[column]) for column in (kinds.ROLE, kinds.PERIOD)]
    if row["state"] == baseline.WITHHELD:
        return ["%s %s" % (name, escape(row["finding"])), escape(WORDS["withheld"]), "", "", ""]
    if row["finding"] is None:
        return [name, "%s: %s" % (escape(view.word("not_checked")), escape(WORDS[row["reason"]])), "", "", ""]
    return ["%s %s" % (name, escape(row["finding"])),
            "%s: %s" % (shown.standing(view, finding), escape(WORDS.get(row["reason"], row["reason"] or ""))), "", "", ""]


def statements(view, leaving=(), instead=None):
    """The limits statements, next to last: what is supplied, recorded and kept, then what the tools do not cover; those
    `leaving` names, which are not true of this run, left out, and each `instead` names put in the words it gives."""
    instead = instead or {}
    ids = [instead.get(name, name) for name in view.texts.ids("report.limits") if name not in leaving]
    first = [instead.get(name, name) for name in LIMITS_FIRST if instead.get(name, name) in ids]
    rest = [name for name in ids if name not in first]
    return [_heading("limits", WORDS["limits"])] + [
        _text("limits", "statement", "\n".join(view.texts.fill_html(name, **_counted(view, name)) for name in names))
        for names in (first, rest) if names]


def _counted(view, name):
    """The count a statement holds: of what was recorded, the acts the host was asked to prompt for (12.8)."""
    return {"n": len(view.state.prompts)} if "n" in view.texts.entry(name).placeholders else {}


def read_by_a_model(view):
    """Whether the reviewer read the report and was not given up."""
    return bool(view.state.reviews) and not any(runstate.role(agent) == REVIEWER for agent in view.state.gave_up)


def method(view, facts, pages=0, words=0):
    """How it was made: every count of RDC-20 from the store, then the method note (the model family, who read it, how long
    it is)."""
    texts = view.texts
    made = [texts.fill_html(name) for name in texts.ids("report.method") if name not in METHOD_LAST + limits.PERSONAL]
    if not any(compose.standing(view, slot) for slot in compose.SLOTS):
        made.append(texts.fill_html("method.no_writer"))
    if any(group == "topic" for group, _ in view.state.group_sizes):
        made.append(texts.fill_html("method.topic_groups"))
    if read_by_a_model(view):
        made.append(texts.fill_html("method.reader", source=facts.persona["source"].rstrip(". "),
                                    read=WORDS["yes" if facts.persona["read_by_someone_in_role"] else "no"]))
    else:
        made.append(texts.fill_html("method.no_reader"))
    made.append(texts.fill_html("method.length", pages=pages, words=words))
    return [_heading("method", WORDS["method"]), Block("method", "counts", limits.block_html(view, facts.leftovers)),
            _text("method", "text", "\n".join(made))]


def closing(view):
    """The closing section, last and the same in every report (12.4): its first sentence, then the links in order and only
    those with an address, each sentence as given with its address made the link. They rest on no finding and recommend
    nothing."""
    links = view.texts.links()
    if not links:
        return []
    made = [_heading("closing", view.texts.fill("closing.heading")),
            _text("closing", "text", view.texts.fill_html("closing.next"))]
    for at, link in enumerate(links):
        beside = " " + escape(link.beside) if link.beside else ""
        made.append(_text("closing", "link", _linked(link) + beside))
        if at == 0:
            made.append(_text("closing", "text", " ".join(view.texts.fill_html(name) for name in OWNER)))
    return made


def _linked(link):
    """A link's sentence with the address it holds as the link; a sentence that holds none is the link whole."""
    address = link.url[len("mailto:"):] if link.url.startswith("mailto:") else link.url
    before, found, after = link.label.partition(address)
    if not found:
        return '<a href="%s">%s</a>.' % (escape(link.url), escape(link.label))
    return '%s<a href="%s">%s</a>%s' % (escape(before), escape(link.url), escape(address), escape(after))
