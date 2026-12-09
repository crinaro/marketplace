"""`render`: the two files, written once everything that stops a report has been asked (design 8.1, 3.1, 3.2, 5.5).

The counts not stored yet are stored first, so that page one equals the store. Both files are made in memory, tried against
the order of work, and only then written, by the walk, each whole under a name of the run; the event comes last. A report
rendered again takes the place of the one before it.
"""

import hashlib

from airpath import evidencefile, limits, report, reporttools, saying, starttool, where
from airpath.saying import Section, words
from readiness import folders, gitwhere, phases, runstate, schema
from readiness import store as stores

KIND = "report"


def evidence_name(number, quick=False):
    """The evidence file's name for a run; a quick group's is marked, as its report is."""
    return ("evidence-%d-quick.html" if quick else "evidence-%d.html") % number


def render(session, call, _given):
    """Write the report and the evidence file of this run, and say where they are, how long, and until when."""
    leftovers = sum(scan.leftovers for scan in session.scan())
    session.run.counters.flush(session.flow.phase)
    session.run.catch_up()
    phases.check_render(session.flow)
    view, facts = reporttools.view(session), reporttools.facts(session, leftovers)
    made = report.render(view, facts)
    number, quick = session.run.store.number, runstate.quick(session.state)
    pages = {where.report_name(number, quick): made.html,
             evidence_name(number, quick): evidencefile.render(view, facts.deletion_date)}
    data = {name: text.encode("utf-8") for name, text in pages.items()}
    digests = [hashlib.sha256(text).hexdigest() for text in data.values()]
    body = {"number": len(session.state.renders) + 1, "report_sha256": digests[0], "evidence_sha256": digests[1],
            "pages": made.pages, "words": made.words, "deletion_date": facts.deletion_date}
    session.run.tried([("render", body)], call.by)
    _write(session, data)
    session.record("render", body, call)
    saying.put(call, _said(session, view, facts, made, list(data)), None)
    return call.result


def _write(session, data):
    """Both files by the walk, our ignore file there first: a missing one is written again, with an event."""
    if folders.restore_ignore(session.layout, stores.store_is_ours):
        session.run.record("ignore_rewritten", {"reason": "missing"}, schema.no_caller())
    for name, text in data.items():
        session.layout.put(folders.REPORT, name, KIND, text, session.token_bytes)


def _said(session, view, facts, made, files):
    texts = session.parts.texts
    place = where.locate(session.layout, session.run.store.number, session.worktree, gitwhere.Budget(session.monotonic),
                         quick=runstate.quick(session.state))
    ending = (saying.fixed(texts, "delete.by", ("date",), date=facts.deletion_date)
              + saying.fixed(texts, "evidence.apart") + saying.fixed(texts, "delete.offer"))
    counted = saying.chunks("counts", limits.filled(view, facts.leftovers))
    return [Section((words(texts.fill("render.written", report=files[0], evidence=files[1], pages=made.pages,
                                      words=made.words)),)), Section(tuple(starttool.where_parts(where.render(texts, place)))),
            Section(tuple(ending))] + [Section((part,)) for part in counted]
