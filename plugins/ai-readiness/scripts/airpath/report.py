"""The report as one HTML file, and what it refuses to be (design 8.1 to 8.3; RDC-2, RDC-19, RDC-20, AIR-10).

`blocks` is the whole report in print order; `render` puts it on a page with no script, no image and nothing a browser could
fetch, and refuses, naming the finding or label and the act that clears it, when there is no `person_done`, a text the
detector knows, a result with no basis beside it, a finding with no challenge record, a finding that is missing, or a count
that is not the store's. It never refuses for length. Pure functions from a state to text.
"""

import re
from collections import namedtuple

from airpath import alonereport, limits, pages, quickreport, reachreport, reportparts, shown
from readiness import detect, phases, runstate
from readiness.refusal import Refusal

POLICY = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
STYLE = (
    "@page{size:Letter;margin:15mm}"
    "body{font:9pt/11.25pt Helvetica,Arial,sans-serif;color:#111;background:#fff;max-width:186mm;margin:0 auto}"
    "@media screen{body{padding:15mm 4mm}}"
    "h1{font-size:14pt;line-height:22pt;margin:0 0 6pt}h2{font-size:10pt;line-height:12pt;margin:8pt 0 4pt}"
    "p{margin:0 0 2pt}table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:1.5pt 3pt;"
    "border-bottom:.5pt solid #999}.g{margin:0 0 4pt;break-inside:avoid}.w{font-weight:bold}.l{background:#eee}"
    ".r{font-weight:bold}h2{break-after:avoid}tr{break-inside:avoid}")
ROWS = ("row_head", "step", "measure")
RESULT = re.compile(r'<span class="r">')
PAIR = re.compile(r'<span class="r">[^<]+</span>, <span class="b">[^<]+</span>')
NEW_RUN = "settings_set"
MOST_TRIES = 4

Seen = namedtuple("Seen", "state")
Rendered = namedtuple("Rendered", "html pages words points")


def blocks(view, facts, length=(0, 0)):
    """The report's blocks, in print order: by value, the limits statements and method next to last, the closing last. A
    run about the person alone leads with their own risk instead (AIR-14)."""
    if runstate.just_you(view.state):
        return alonereport.blocks(view, facts, length)
    if runstate.quick(view.state):
        return quickreport.blocks(view, facts, length)
    return (reportparts.opening(view, facts) + reachreport.section(view, group=True) + reportparts.path(view)
            + reportparts.funding_section(view) + reportparts.gaps(view) + reportparts.disputes(view)
            + reportparts.baseline_section(view) + reportparts.statements(
                view, reachreport.leaving(view), reachreport.instead(view))
            + reportparts.method(view, facts, *length) + continued(view) + reportparts.closing(view))


def continued(view):
    """Where this run continued a quick one, that it did and the day of the quick report (AIR-14)."""
    if not runstate.continued(view.state):
        return []
    return [pages.Block("method", "text", "<p>%s</p>" % view.texts.fill_html("quick.continues",
                                                                            date=view.state.quick_on))]


def measured(view, facts):
    """The blocks with their own length printed in them, and the estimate."""
    length = (0, 0)
    for _ in range(MOST_TRIES):
        made = blocks(view, facts, length)
        estimate = pages.estimate(made)
        if length == (estimate.pages, estimate.words):
            break
        length = (estimate.pages, estimate.words)
    return made, estimate


def page(title, made):
    """One whole HTML file from blocks, rows inside tables."""
    body, in_table = [], False
    for block in made:
        if (block.kind in ROWS) != in_table:
            in_table = not in_table
            body.append("<table>" if in_table else "</table>")
        body.append('<div class="g">%s</div>' % block.html if block.kind in ("gap", "disputed") else block.html)
    if in_table:
        body.append("</table>")
    return wrap_page(title, "\n".join(body))


def wrap_page(title, body):
    """A whole HTML file around a body of ours: the mark line first, the policy first in the head."""
    return ('<!doctype html><!-- %s -->\n<html lang="en"><head><meta http-equiv="Content-Security-Policy" content="%s">'
            '<meta charset="utf-8"><title>%s</title><style>%s</style></head>\n<body>\n%s\n</body></html>\n'
            % (shown.MARK, shown.escape(POLICY), title, STYLE, body))


def render(view, facts):
    """The report, or the refusal of the first thing that stops it."""
    check(view)
    made, estimate = measured(view, facts)
    check_blocks(view, made)
    html = page(view.texts.fill_html("alone.title" if runstate.just_you(view.state) else "report.title"), made)
    check_page(view, facts, html)
    return Rendered(html, estimate.pages, estimate.words, estimate.points)


# What stops it.


def check(view):
    """Refuse for what the store shows: no end of the person's acts, a missing record, a result with no ground, a hit."""
    for block in phases.render_blocks(Seen(view.state)):
        raise block
    for finding in shown.printed(view):
        if _ungrounded(finding):
            raise Refusal("result_without_basis", finding=finding.id, act="finding_revise")
    for name, kind, text in texts(view):
        hits = detect.scan(text)
        if hits:
            raise Refusal("detector_hit", rule=hits[0].rule, act=NEW_RUN, **{kind: name})


def _ungrounded(finding):
    """Whether a finding says a result and stands on nothing. *Not checked* is the one result that may."""
    return finding.result not in (None, "not_checked") and finding.content["basis"] not in shown.GROUNDS


def texts(view):
    """Every text of the report somebody else wrote: (its finding, label or line, which of the three, the text)."""
    made = [(name, "label", text) for name, text in view.labels.items()]
    if view.state.scope is not None:
        made += [("scope", "field", view.state.scope[name]) for name in ("request", "sponsor", "accepted_by")]
    if runstate.no_finding(view.state):
        made += alonereport.answer_texts(view)
    for finding in shown.printed(view):
        made += [(finding.id, "finding", text) for text in _texts_of(view, finding)]
    for draft in runstate.kept_drafts(view.state):
        made.append((draft.id, "draft", draft.text))
    made += [(name, "answer", held["role"]) for name, held in view.state.answers.items()]
    made += [("owner", "field", held[name]) for held in view.state.owner_acceptances
             for name in ("owner", "accepted_by") if held[name]]
    return made


def _texts_of(view, finding):
    made = [finding.content["statement"], finding.content["reason"]]
    made += [held["text"] for held in finding.content["parts"]]
    made += [record.body["text"] for record in reportparts.held_to(view, finding)]
    if finding.confirmation is not None:
        made.append(finding.confirmation["words"])
    if finding.decision is not None:
        made.append(finding.decision["decided_by"])
    return [text for text in made if text]


def check_blocks(view, made):
    """Refuse a report that leaves a finding of it out, or prints one twice."""
    placed = [block.placed for block in made if block.placed]
    for name, place in shown.places(view).items():
        if placed.count(name) != (0 if place == shown.EVIDENCE else 1):
            raise Refusal("finding_not_in_its_place", finding=name, place=place, act="render")


def check_page(view, facts, html):
    """Refuse a page with a result that has no basis beside it, a count that is not the store's, or a detector hit."""
    if len(RESULT.findall(html)) != len(PAIR.findall(html)):
        raise Refusal("result_without_basis", act="render")
    wrong = limits.missing(html, view, facts.leftovers)
    if wrong:
        raise Refusal("count_differs", what=wrong[0], act="render")
    hits = detect.scan(pages.plain(html.split("<body>", 1)[1]))
    if hits:
        raise Refusal("detector_hit", rule=hits[0].rule, act=NEW_RUN)


def draft_text(view, facts):
    """The report as it stands, as plain text in print order: what its reader is given before it is rendered."""
    return "\n".join(pages.plain(block.html) for block in blocks(view, facts))
