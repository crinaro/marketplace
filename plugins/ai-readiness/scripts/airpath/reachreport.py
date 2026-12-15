""""What Claude can reach from here": the scan's confirmed items in the report (AIR-13, 12.10 at crinaro/ai-sdlc 8967863c).

For just you it is the report's first part, and for a group the part after page one. It opens with 12.10's plain sentence,
then always the sentence on what the scan did not read, AIR-13's interpretation sentence once, the files read and the ones
not read, our sentence naming what else is not read, and the connectors of the person's Claude account as the session listed
them (or that it listed none). Then 12.10's list: before it the order rule and the sentence on making one change at a time;
then, for each kind with a confirmed line, in 12.10's order of kinds, one sentence for each line (its counts and scope and, in
the person's own report, the names of its entries) followed by what that kind allows and the one change, each said once;
the scope sentences once, for the scopes shown; how many lines were left out; the date the sentences were read, once; and
12.10's last sentence (the 0.1.0 test session, 2026-12-08: names shown, the shared advice said once, a line one sentence).
A report about a group (a full or quick group run) is shared, so it names nothing: no entry and no account connector, only
how many connectors were listed (review A, 2026-12-08, findings 1 and 2). A run whose scan was skipped shows nothing here,
and its limits say nothing of the configuration was read. Pure functions from the view to blocks.
"""

from airpath import scanacts
from airpath.pages import Block
from airpath.shown import escape
from readiness import configscan

HEADING = "What Claude can reach from here"
# An item's date is the oldest read date of the section 10 rows it rests on (12.10 at ed1352eb); W3 to W9 were all re-read
# on this date, so it holds for every kind. The release re-reads them.
DOCS_READ = "2026-12-06"
FILES = {"F1": "~/.claude/settings.json", "F2": "~/.claude.json, the MCP servers set for you",
         "F3": "~/.claude.json, the MCP servers for this project", "F4": ".mcp.json in this project",
         "F5": ".claude/settings.json in this project", "F6": ".claude/settings.local.json in this project"}
# AI-SDLC's wording, 2026-12-07: the label as 12.10 quotes it.
SAVED = ("the copy in the repository's top folder, where Claude Code saves each rule you accept with \"Yes, and don't ask "
         "again\", was not opened, so those rules are not counted")
RESULTS = {
    "read": "read",
    "read_partly": "read in part: some settings were in a shape the scan could not count, so counts from this file may be low",
    "absent": "not there",
    "no_project_entry": "no entry found under the folder names this scan tried; a server saved for this project under another "
                        "name is not counted",
    "not_read_moved": "not read: the configuration folder is moved", "not_read_home": "not read: no home folder found",
    # Security read 389, finding 3: the folder's own file is read, and the copy at the repository's top is not.
    "read_root_elsewhere": "read; " + SAVED,
    "absent_root_elsewhere": "not there; " + SAVED,
    "not_read_large": "not counted: larger than the scan reads", "not_read_deep": "not counted: nested deeper than the scan reads",
    "not_read_changing": "not counted: it changed while being read", "not_read_format": "not counted: not in the expected format",
    "not_read_link": "not counted: a link to another place", "not_read_kind": "not read: not a plain file",
    "not_read_error": "not read: it could not be opened",
}
CONFIRMED = "confirm"
# The limits that are true only of a run that read no configuration.
UNSCANNED = ("limits.no_configuration",)


def scanned(state):
    """The scan as recorded, where the person chose it; else None."""
    scan = state.scan
    return scan if scan is not None and scan["choice"] == "scan" else None


def leaving(view):
    """The limits statements not true of this run."""
    return UNSCANNED if scanned(view.state) else ()


def instead(view):
    """The limits statement about what the project loaded, as this run did or did not read it (the 0.1.0 re-test, finding D)."""
    return {"uncovered.project": "reach.project_scanned" if scanned(view.state) else "reach.project_unscanned"}


def confirmed(state):
    """[(index, item)] of the items the person confirmed, widest scope first, then in 12.10's order of kinds."""
    scan = scanned(state)
    if scan is None:
        return []
    kept = [(index, item) for index, item in enumerate(scan["items"], 1) if state.scan_answers.get(index) == CONFIRMED]
    return sorted(kept, key=lambda pair: (configscan.SCOPES.index(pair[1]["scope"]),
                                          configscan.KINDS.index(pair[1]["kind"]), pair[0]))


def _p(kind, body):
    return Block("reach", kind, "<p>%s</p>" % body)


def _files(view, scan):
    texts = view.texts
    lines = "; ".join("%s: %s" % (escape(FILES[line["file"]]), escape(RESULTS[line["result"]])) for line in scan["files"])
    return [_p("text", texts.fill_html("reach.files", date=scan["date"]) + " " + lines + "."),
            _p("text", texts.fill_html("reach.not_read"))]


def _account(view, chosen, group):
    """The connectors of the person's Claude account, as the session listed them (the first 40, then how many more); that
    the list it sent was empty; or that none was received, never read as empty (the 0.1.0 re-test, finding A). For a
    group, how many, never their names (review A, 2026-12-08, finding 2)."""
    texts, listed, more = view.texts, chosen.get("account"), chosen.get("account_more") or 0
    if listed is None:
        return [_p("text", texts.fill_html("reach.no_account"))]
    if not listed:
        return [_p("text", texts.fill_html("reach.account_empty"))]
    if group:
        return [_p("text", texts.fill_html("reach.account_group", n=str(len(listed) + more)))]
    said = [scanacts.guarded(name) for name in listed] + ([texts.fill("reach.account_more", n=str(more))] if more else [])
    return [_p("text", texts.fill_html("reach.account", names=", ".join(said)))]


def _named(view, index, item, group):
    """One line: its counts and scope, then, in the person's own report, the names of its entries as the reader showed
    them; a group report is shared, so it shows the counts alone (review A, 2026-12-08, finding 1)."""
    names = [] if group else [scanacts.guarded(name) for name in scanned(view.state)["names"][index - 1]]
    said = escape(scanacts.line(item))
    return "<p class=\"w\">%s%s.</p>" % (said, (": " + escape(", ".join(names))) if names else "")


def _kind(view, kind, lines, group):
    """A kind's lines, one sentence each, then what the kind allows and the one change, each once."""
    texts = view.texts
    head = texts.fill_html("reach.set_in_files") if kind == "mcp_servers" else ""
    note = "<p>%s%s.</p>" % (head[:1].upper(), head[1:]) if head else ""
    return Block("reach", "item", "<div class=\"g\">%s%s<p>%s</p><p>%s</p></div>" % (
        "".join(_named(view, index, item, group) for index, item in lines), note,
        texts.fill_html("reach.%s.allows" % kind), texts.fill_html("reach.%s.change" % kind)))


def _scopes(view, kept):
    shown = [scope for scope in configscan.SCOPES if any(item["scope"] == scope for _index, item in kept)]
    return [_p("text", " ".join(view.texts.fill_html("reach.scope.%s" % scope) for scope in shown))] if shown else []


def section(view, *, group):
    """The part's blocks; none for a skipped scan, which keeps nothing (review A, 2026-12-08, finding 2), or where it was
    not offered. `group` for a report about a group, which names nothing the scan found."""
    chosen = view.state.scan
    if chosen is None:
        return []
    heading = Block("reach", "heading", "<h2>%s</h2>" % escape(HEADING))
    scan = scanned(view.state)
    if scan is None:
        return []
    texts, kept = view.texts, confirmed(view.state)
    made = [heading, _p("text", texts.fill_html("reach.top"))]
    if group:
        made.append(_p("text", texts.fill_html("reach.group")))
    made += [_p("text", texts.fill_html("reach.always")), _p("text", texts.fill_html("reach.interpretation"))]
    made += _files(view, scan) + _account(view, chosen, group)
    made.append(_p("text", texts.fill_html("reach.order")))
    made.append(_p("text", texts.fill_html("reach.before_list")))
    for kind in configscan.KINDS:
        lines = [(index, item) for index, item in kept if item["kind"] == kind]
        if lines:
            made.append(_kind(view, kind, lines, group))
    made += _scopes(view, kept)
    hidden = len(scan["items"]) - len(kept)
    if hidden:
        made.append(_p("text", texts.fill_html("reach.hidden", n=str(hidden))))
    if not scan["items"]:
        made.append(_p("text", texts.fill_html("reach.none")))
    if kept:
        made.append(_p("text", texts.fill_html("reach.as_read", date=DOCS_READ) + "."))
    made.append(_p("text", texts.fill_html("reach.after_list")))
    return made
