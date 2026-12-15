"""The page of the scan's names, on this computer only (claude-setup design r7 §5; the coordinator's ruling (b) on review A
finding 1, 2026-12-08).

Before the person is asked to approve the scan's lines, the helper writes `evidence/scan-names.html` in the assessment's
folder, beside the run's own record and its key, never in `report/`, which a group's report may be shared from (the
coordinator, 2026-12-08): every line of the list, in the prompt's order and with its numbers, each with the names of the servers, plugins or
hooks behind it. The prompt shows counts and names this page's path, so the person sees what they approve while the names
never enter a tool's arguments or what it returns. The page is written whole each time the list is asked for, by the walk,
under the mark, so deleting the assessment deletes it.
"""

from airpath import report, scanacts
from airpath.shown import escape
from readiness import folders, schema
from readiness import store as stores

KIND = "page"


def page(texts, scan):
    """The page for a scan's stored record, written only after the person's yes: every line, numbered as the prompt
    numbers it, with its names; and the account connectors as the record keeps them (`scan["account"]`, the first 40, and
    `scan["account_more"]`), never as the process holds them (the 0.1.0 re-test, finding A; AI-SDLC reads 396 and 397)."""
    body = "<h1>%s</h1>" % texts.fill_html("scan_names.title")
    if scan.get("items"):
        rows = []
        for index, (item, names) in enumerate(zip(scan["items"], scan["names"]), 1):
            said = "%d. %s" % (index, scanacts.line(item))
            rows.append("<li>%s: %s</li>" % (escape(said), escape(", ".join(map(scanacts.guarded, names))) if names
                                              else escape(texts.fill("scan_names.none"))))
        body += "<p>%s</p><ul>%s</ul>" % (texts.fill_html("scan_names.intro"), "".join(rows))
    listed, more = scan.get("account"), scan.get("account_more")
    body += "<h2>%s</h2>" % texts.fill_html("scan_names.account")
    if listed is None:
        body += "<p>%s</p>" % texts.fill_html("scan_names.account_not_received")
    elif not listed:
        body += "<p>%s</p>" % texts.fill_html("scan_names.account_empty")
    else:
        rows = ["<li>%s</li>" % escape(scanacts.guarded(name)) for name in listed]
        if more:
            rows.append("<li>%s</li>" % texts.fill_html("reach.account_more", n=str(more)))
        body += "<ul>%s</ul>" % "".join(rows)
    return report.wrap_page(texts.fill_html("scan_names.title"), body)


def write(session, texts, scan):
    """Write the page over the one before it, our ignore file there first (a missing one is written again, with an event,
    as `rendertool` does); nothing of it is returned."""
    if folders.restore_ignore(session.layout, stores.store_is_ours):
        session.run.record("ignore_rewritten", {"reason": "missing"}, schema.no_caller())
    session.layout.put(folders.EVIDENCE, scanacts.NAMES_PAGE, KIND, page(texts, scan).encode("utf-8"),
                       session.token_bytes)
