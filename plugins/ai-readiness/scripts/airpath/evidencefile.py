"""The readable evidence file: everything behind a report, and a map of weaknesses (design 8.1, 8.2, 5.5; RDC-11, RDC-17, TM-11).

`render` writes every finding of the run whatever became of it, with who filed it, its citations, its challenges and answers,
its checks, what a person decided and confirmed and what the reviewer said; then the sources, the answers by role, the
refusals by code and the instructions found. Every character is escaped, a sign that begins a formula is marked at the start
of each line, nothing is a link, and a role-only run shows no quote, no owner's name, no answer's text and no file's name.
Pure functions from a state to text.
"""

from airpath import kinds, naming, report, reportparts, shown
from airpath.shown import WORDS, escape
from readiness import detect, runstate
from readiness.refusal import Refusal

# Our own short words of this file, as headings and before each field.
NAMES = {
    "title": "Evidence", "findings": "Findings", "sources": "Sources", "answers": "Answers, by role", "refused": "Refused",
    "instructions": "Instructions to a model, found in sources", "register": "The path as confirmed",
    "owners": "Owner acceptances", "questions": "Questions added", "given_up": "Given up", "lines": "Drafted lines",
    "statement": "Statement", "earlier": "Earlier text", "parts": "Parts", "reason": "Reason", "cites": "Cites",
    "absent": "says it is absent", "page": "page", "filed": "Filed by", "challenge": "Challenge by",
    "no_challenge": "Looked at, with no challenge, by", "first_look": "first look", "source": "source",
    "missing": "what is missing", "would_change": "What would change it", "to": "to", "answer": "Answer to",
    "rejoin": "Rejoinder to", "check": "Check", "recheck": "Check after a decision", "decision": "Decision",
    "for": "for the position of the", "person": "The person asked", "none_said": "Nobody confirmed or disputed this one.",
    "reader": "The report's reader", "where": "Stands in", "quote_withheld": "quote not shown", "nature": "said to be",
    "unread": "parts no agent is given", "text_withheld": "text not shown", "tool": "tool", "unsigned": "unsigned",
    "supports": "supports", "position": "Position", "needs": "asks the person",
}
STATES = {
    "open": "filed", "challenged": "challenged", "answered": "answered", "settled": "settled", "supported": "supported",
    "refused": "refused by the check", "confirmed": "confirmed", "disputed": "disputed by the person asked",
    "unconfirmed": "not confirmed", "given_up": "given up", "open_dispute": "left open by the rounds",
}


def _field(name, body):
    return "<p><b>%s:</b> %s</p>" % (escape(NAMES[name]), body)


def _lines(view, text):
    """A text of several lines, each guarded and escaped by itself."""
    return "<br>".join(shown.told(view, line) for line in text.split("\n"))


def _heading(name, level=2):
    return "<h%d>%s</h%d>" % (level, escape(NAMES[name]), level)


def _table(rows):
    return "<table>%s</table>" % "".join(
        "<tr>%s</tr>" % "".join("<td>%s</td>" % cell for cell in row) for row in rows) if rows else (
            "<p>%s</p>" % escape(WORDS["none"]))


def _quote(view, quote):
    if quote is None or view.role_only:
        return escape(NAMES["quote_withheld"])
    return "&quot;%s&quot;" % shown.told(view, quote)


def _source(view, name):
    return shown.file_span(view, name)


def _ground(view, body):
    """The source of a challenge, or what it says is missing."""
    if body["source"] is not None:
        return "%s %s" % (escape(NAMES["source"]), _source(view, body["source"]))
    return "%s: %s" % (escape(NAMES["missing"]), shown.told(view, body["missing"])) if body["missing"] else ""


def citation(view, cited):
    """One citation: the source, its page, whether it supports, the quote as it was found, and the part it is about."""
    stance = NAMES["absent"] if cited["stance"] == "says_absent" else NAMES["supports"]
    part = ", %s" % escape(cited["part"].replace("_", " ")) if cited["part"] else ""
    return "%s, %s %d, %s%s: %s" % (_source(view, cited["source"]), escape(NAMES["page"]), cited["page"], escape(stance), part,
                                    _quote(view, cited["quote"]))


def _content(view, finding, content, name="statement"):
    made = [_field(name, "%s %s" % (shown.told(view, content["statement"]),
                                    shown.result_html(view, content["result"], content["basis"])))]
    if content["reason"]:
        made.append(_field("reason", shown.told(view, content["reason"])))
    for held in content["parts"]:
        text = held["text"]
        if view.role_only and finding.kind == kinds.FIVE and held["name"] == kinds.OWNER:
            text = None
        made.append(_field("parts", "%s, %s%s" % (escape(held["name"].replace("_", " ")),
                                                  escape(held["state"].replace("_", " ")),
                                                  ": " + shown.told(view, text) if text else "")))
    return made + [_field("cites", citation(view, cited)) for cited in content["citations"]]


def challenge(view, record):
    """One challenge record with its answer and its rejoinder."""
    by, body = escape(runstate.role(record.challenger)), record.body
    if not record.objected:
        made = [_field("no_challenge", by + _look(record))]
    else:
        made = [_field("challenge", "%s%s, %s: %s (%s)" % (by, _look(record), escape(record.id),
                                                          shown.told(view, body["text"]), _ground(view, body))),
                _field("would_change", "%s; %s %s" % (
                    shown.told(view, body["would_change"]), escape(NAMES["to"]),
                    shown.result_html(view, record.would_change_to, shown.basis_of_source(view, body["source"]))))]
    if record.needs_person:
        made += [_field("needs", "%s %s" % (escape(name), _answer_text(view, held))) for name, held in
                 view.state.answers.items() if held["need"] == record.id]
    if record.answer is not None:
        made.append(_field("answer", "%s, %s: %s" % (escape(record.id), escape(record.answer["act"]),
                                                     shown.told(view, record.answer["reason"]))))
    if record.rejoin is not None:
        made.append(_field("rejoin", "%s, %s: %s" % (escape(record.id), escape(record.rejoin["act"]),
                                                     shown.told(view, record.rejoin["reason"]))))
    return made


def _look(record):
    return " (%s)" % escape(NAMES["first_look"]) if record.first_look else ""


def _check(view, body):
    said = escape(body["act"]) + (": " + shown.told(view, body["reason"]) if body["reason"] else "")
    return _field("recheck" if body["recheck"] else "check", said)


def _acts(view, finding):
    """What a person decided and said, and what the report's reader recorded."""
    made = []
    if finding.decision is not None:
        held = finding.decision
        made.append(_field("decision", "%s; %s %s: %s" % (
            view.texts.fill_html("report.decided", role=held["decided_by"], date=held["date"]), escape(NAMES["for"]),
            escape(held["position"]), shown.told(view, held["words"]))))
    if finding.confirmation is not None:
        held = finding.confirmation
        made.append(_field("person", "%s: %s" % (escape(held["act"]), shown.told(view, held["words"]))))
    elif finding.status not in runstate.CLOSED:
        made.append("<p>%s</p>" % escape(NAMES["none_said"]))
    record = view.state.reviews.get(finding.id)
    if record is not None:
        made.append(_field("reader", "%s: %s" % (escape(record["act"].replace("_", " ")),
                                                 shown.told(view, record["would_change"] or record["reason"]))))
    return made


def finding_html(view, finding, places):
    """One finding, whole."""
    place = places.get(finding.id)
    stands = STATES[finding.status] + (", " + (WORDS["in_evidence"] if place == shown.EVIDENCE else "report") if place else "")
    made = ["<h3>%s <span class=\"l\">%s</span></h3>" % (escape(finding.id), escape(shown.guarded(shown.about(view, finding)))),
            _field("where", "%s%s" % (escape(stands), shown.marks(view, finding))),
            _field("filed", "%s, %s" % (escape(runstate.role(finding.author)), escape(finding.dispatch)))]
    for earlier in finding.history:
        made += _content(view, finding, earlier, "earlier")
    made += _content(view, finding, finding.content)
    for record in runstate.challenges_of(view.state, finding):
        made += challenge(view, record)
    if finding.decision is not None or shown.disputed(finding):
        made += [_field("position", said) for said in reportparts.positions(view, finding)]
    made += [_check(view, body) for body in finding.checks]
    return made + _acts(view, finding)


def _answer_text(view, held):
    if held["text"] is None:
        return escape(held["state"].replace("_", " "))
    return escape(NAMES["text_withheld"]) if view.role_only else _lines(view, held["text"])


def sources(view):
    """The sources: what a person said each is, and what of it was not read."""
    rows = []
    for name, made in view.state.sources.items():
        said = runstate.nature(view.state, name)
        nature = "%s %s" % (said["nature"].replace("_", " "), said["date"] or "") if said else WORDS["not_known"]
        unread = sum(item["count"] for item in made["unread"])
        rows.append([_source(view, name), "%s %s" % (escape(NAMES["nature"]), escape(nature.strip())),
                     "%s: %d" % (escape(NAMES["unread"]), unread)])
    return _table(rows)


def answers(view):
    """The answers, by role: the question, the day, and the words unless the run shows roles only."""
    rows = []
    for name, held in view.state.answers.items():
        rows.append([escape(name), escape(held["question"] or held["need"]), "%s, %s" % (
            shown.told(view, held["role"]), escape(held["date"])), _answer_text(view, held)])
    return _table(rows)


def refusals(view):
    """What was refused, by code: files that were not read, answers, and calls."""
    # A row 0.1.0 stored may carry a name the person did not agree to: it is read through `naming`, never rewritten
    # (AI-SDLC review 410, F2).
    rows = [[escape(body["area"]), shown.label(body["name"]) if body["name"] and not view.role_only
             and naming.may_name(view.state, body["name"], body["code"]) else "",
             escape(body["code"])] for _, body in view.state.sources_refused]
    rows += [[escape("answer"), escape(body["question"] or body["need"]), escape(body["code"])]
             for body in view.state.answers_refused]
    for (tool, code, attested), pair in sorted(view.state.refusals.items(), key=lambda item: (item[0][0] or "", item[0][1:])):
        rows.append([escape(tool or WORDS["not_known"]) + ("" if attested else ", " + escape(NAMES["unsigned"])),
                     escape(code), str(sum(pair))])
    return _table(rows)


def instructions(view):
    """The instructions found in sources: where, and the words unless the run shows roles only."""
    rows = []
    for name, body in view.state.instructions.items():
        where = _source(view, body["source"]) if body["source"] else escape(WORDS["not_known"])
        rows.append([escape(name), where, _quote(view, body["quote"]),
                     shown.told(view, body["what"]) if body["what"] else ""])
    return _table(rows)


def register(view):
    """The register, in path order."""
    return _table([[str(at), escape(item["id"]), escape(item["kind"].replace("_", " ")), shown.label(item["label"])]
                   for at, item in enumerate(view.register["subjects"], 1)])


def acceptances(view):
    """Who accepted an owner's place, for which subjects, when."""
    rows = []
    for held in view.state.owner_acceptances:
        owner = WORDS["owner_not_named"] if view.role_only or held["owner"] is None else held["owner"]
        rows.append([shown.told(view, owner), "%s (%s)" % (shown.told(view, held["accepted_by"]), escape(held["relation"])),
                     escape(held["date"]), escape(", ".join(held["subjects"]))])
    return _table(rows)


def added_questions(view):
    """The questions the planner added, marked as such."""
    return _table([[escape(made.id), shown.told(view, made.text), view.texts.fill_html("interview.added")]
                   for made in runstate.kept_questions(view.state)])


def given_up(view):
    """The roles given up, with the subjects they never filed."""
    rows = [[escape(runstate.role(agent)), escape(body["phase"].replace("_", " ")), ""]
            for agent, body in view.state.gave_up.items()]
    return _table(rows + [[escape(runstate.role(agent)), escape(view.word("not_checked")), escape(about)]
                          for agent, about in view.state.unfiled_subjects])


def body(view, deletion_date):
    """The pieces of the file, in order."""
    places = shown.places(view)
    made = ["<h1>%s</h1>" % escape(NAMES["title"]),
            "<p><b>%s</b></p>" % view.texts.fill_html("evidence.map", date=deletion_date), _heading("findings")]
    for finding in sorted(view.state.findings.values(), key=shown.number):
        made += finding_html(view, finding, places)
    for name, section in (("register", register), ("owners", acceptances), ("sources", sources), ("answers", answers),
                          ("questions", added_questions), ("instructions", instructions), ("refused", refusals),
                          ("given_up", given_up)):
        made += [_heading(name), section(view)]
    drafted = [[escape(draft.id), escape(draft.slot), escape(", ".join(draft.findings)), shown.told(view, draft.text)]
               for draft in view.state.drafts.values()]
    return made + [_heading("lines"), _table(drafted)]


def render(view, deletion_date):
    """The evidence file as one HTML file, or a refusal when it holds what the detector knows."""
    for finding in view.state.findings.values():
        for text in [finding.content["statement"]] + [cited["quote"] for cited in finding.content["citations"]]:
            hits = detect.scan(text) if text else []
            if hits:
                raise Refusal("detector_hit", finding=finding.id, rule=hits[0].rule, act=report.NEW_RUN)
    return report.wrap_page(escape(NAMES["title"]), "\n".join(body(view, deletion_date)))
