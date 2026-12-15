"""The scan's two acts, composed (claude-setup design r7 §2, §5; AIR-13 and RDC-25 at crinaro/ai-sdlc 61a1c20f).

`scan_choice` is offered once, after 11.1 1a is answered, in a just-you run and a group run alike. Its prompt names every file
read, that only kinds, scopes and counts come back to the conversation, and that the names of servers, plugins and hooks go
only into the report on this computer. It also carries the connectors of the person's Claude account, as the session lists
them, which no file read holds. A yes runs the reader then, and records what it returned (`scan_chosen`), its names apart; a
skip records the skip. The lines found are then put to the person in one act (`scan_confirm`, in as few parts as the host's
limit allows), one answer for each line, against the scan's digest; a line confirmed goes into the report, one left out does
not. The reader is `View.scan`, a callable the helper gives, so nothing here opens a file.
"""

from airpath import acttexts, fixedtext, questions, scantable, shown
from airpath.acttable import table, typed_names
from readiness import actparts, approve, cleantext, configscan, schema
from readiness.approve import Case
from readiness.refusal import Refusal

# 11.1 1a, in a group run and in 11.0's just-you words.
AFTER = ("path-01a", "alone-03")
# Ours, 2026-12-08, after AI-SDLC's compliance read 388 finding 4 (whose words it keeps where they still hold): the names
# go only to the page `NAMES_PAGE`, on this computer, shown before the lines are approved, and in a report about just you, and
# account connectors are in no file read (the 0.1.0 test session, items 3 and 4; the coordinator's ruling (b)).
# What the choice says is read (review 421, P1): the statement's own clauses, in this order; of yours, the two files, or what
# `CLAUDE_CONFIG_DIR` changes when the session has it set, as `personview.scan_of` resolves it.
READS_HOME = ("reads.approved.scan_home",)
READS_MOVED = ("reads.approved.scan_moved",)
READS_PROJECT = ("reads.approved.scan_project", "reads.approved.scan_changes")
READS_KEPT = ("reads.approved.scan_kept_where",)
KIND_WORDS = {"settings_sources": ("settings file", "settings files"), "mcp_servers": ("MCP server", "MCP servers"),
              "plugins": ("plugin turned on", "plugins turned on"), "hooks": ("hook", "hooks"),
              "model_routes": ("model route setting", "model route settings"),
              "permissions": ("permission setting", "permission settings")}
# The person's answer for a line, short so that a typical list fits one prompt, as the store records it.
ANSWERS = {"in": "confirm", "out": "leave_out"}
TRANSPORT_WORDS = {"program": " (run on this computer)", "remote": " (remote)", "none": ""}
# A line's cap in the confirm act, its number included (`acttable`'s `scan_confirm` declares it).
LINE = 120
# The account connectors (the 0.1.0 re-test, finding A; the coordinator's ruling, 2026-12-08): the session sends its list
# to the helper with `state` (act `scan_choice`), which shows no prompt, at most `ACCOUNT_SENT` names of at most
# `ACCOUNT_NAME` characters each; the helper keeps the first `schema.ACCOUNT_CONNECTORS` as `configscan.shown_name` makes
# them and counts the rest. The list is held in the helper's process only until the person chooses: nothing of it is on
# disk before a yes, a skip keeps none of it, and after the choice `state` refuses another list (AI-SDLC reads 396 and
# 397, the owner's three conditions). On a yes the record keeps it and the names page is written from the record. The
# prompt carries the count and the page, never the names, because 40 names do not fit the host's 900 characters beside
# what the act already shows. A list not received is never read as an empty one: the prompt says so, and the record keeps
# None (not received) apart from [] (received, empty).
ACCOUNT_SENT, ACCOUNT_NAME = 200, 300
ACCOUNT_NAMED = "%d received; if you scan, they are named on the page %s"
ACCOUNT_MORE = "; %d more sent and not named"
ACCOUNT_EMPTY = "None: the list this session sent was empty."
ACCOUNT_NOT_RECEIVED = ("Not received. Claude: send the list with state, act scan_choice, account (an empty list if none), "
                        "then this act again.")
# The page of names the helper writes in the assessment's evidence folder before the list is asked (`scannames`), and the
# output folder's name (`acts.OUTPUT_FOLDER`, which a test holds equal).
NAMES_PAGE, OUTPUT_FOLDER = "scan-names.html", "ai-readiness"


def names_page(project):
    """The names page's path as the prompt shows it: the project, the output folder, its evidence folder, the page."""
    return "%s/%s/evidence/%s" % (approve.shown(project), OUTPUT_FOLDER, NAMES_PAGE)


def _told(tool, stored):
    return dict({"act": acttexts.TELLS[tool]}, **stored)


def _case(tool, stored, recorded=False, about=None):
    return approve.fitting(table()[tool], Case(_told(tool, stored), typed_names(tool), recorded, None, about))


def _fits(tool, stored):
    return approve.fits(table()[tool], Case(_told(tool, stored), typed_names(tool)))


def line(item):
    """One item in counts: how many of which kind, in which scope, and where else it is set; at most `LINE` characters
    with its number for the longest any scan can give (review B, 2026-12-08, finding 5)."""
    also = "".join("; %d also in %s scope" % (other["count"], other["scope"]) for other in item["also_in"])
    return "%d %s%s, %s scope%s" % (item["count"], KIND_WORDS[item["kind"]][item["count"] != 1],
                                    TRANSPORT_WORDS[item["transport"]],
                                    item["scope"], also)


def _answered_first(state):
    return any(questions.parent_of(answer.get("question")) in AFTER for answer in state.answers.values())


def _choice(view):
    if view.scan is None or view.state.scan is not None or not _answered_first(view.state):
        return []
    return [_case("scan_choice", {"reads": reads(view.texts or fixedtext.shipped(), view.scan_moved),
                                  "account": account_said(view)})]


def reads(texts, moved):
    """What the choice says is read, made of the statement's clauses: what the scan does, of yours, of the project, and
    where the names behind its counts go."""
    def said(ids):
        return ", ".join(texts.entry(text_id).text for text_id in ids)
    first = said(("reads.approved.scan",))
    return "%s: %s; %s. %s." % (_capital(first), said(READS_MOVED if moved else READS_HOME),
                                "; ".join(texts.entry(i).text for i in READS_PROJECT), _capital(said(READS_KEPT)))


def _capital(text):
    return text[0].upper() + text[1:]


def guarded(name):
    """A name as it is stored and shown: `shown.guarded`, so one that could begin a spreadsheet formula carries the mark
    before it, cut back to `configscan.NAME_LIMIT` (security read L4, 0.1.1) with `configscan.MIXED` kept whole after it
    (review 402 LOW-2). A name already guarded comes back unchanged, so it is applied again where a name is printed."""
    mixed = name.endswith(configscan.MIXED)
    base = name[:-len(configscan.MIXED)] if mixed else name
    room = configscan.NAME_LIMIT - (len(configscan.MIXED) if mixed else 0)
    text = shown.guarded(base)
    return (text if len(text) <= room else text[:room - 1].rstrip() + configscan.CUT) + (configscan.MIXED if mixed else "")


def account(sent):
    """`(names, more)`: the account connectors the session sent, as the report may show them, in order, each once, the
    first `schema.ACCOUNT_CONNECTORS` of them, and how many more (None for none); `[]` for a list received empty and
    `(None, None)` for none received."""
    if sent is None:
        return None, None
    named = []
    for one in sent:
        if one and one.strip():  # an entry sent empty arrives as None (arguments.check)
            name = guarded(configscan.shown_name(one.strip()))
            if name not in named:
                named.append(name)
    more = len(named) - schema.ACCOUNT_CONNECTORS
    return named[:schema.ACCOUNT_CONNECTORS], more if more > 0 else None


def account_said(view):
    """What the prompt says of the account connectors: how many, and the page that names them; that the list received was
    empty; or that none was received."""
    listed, more = view.account or (None, None)
    if listed is None:
        return ACCOUNT_NOT_RECEIVED
    if not listed:
        return ACCOUNT_EMPTY
    return ACCOUNT_NAMED % (len(listed), names_page(view.project)) + (ACCOUNT_MORE % more if more else "")


def _named(found, counted):
    """Whether a result's names are one list for each item, each name as `configscan.shown_name` leaves it."""
    names = found.get("names")
    return (isinstance(names, list) and len(names) == len(counted["items"])
            and all(isinstance(held, list) and all(isinstance(name, str) and configscan.shown_name(name) == name
                                                   and not cleantext.BAD_CHARACTER.search(name) for name in held)
                    for held in names))


def _choice_events(view, _case, typed, _caller):
    """A skip, which keeps nothing, the account connectors included (review A, 2026-12-08, finding 2); or the scan run
    now and recorded as the reader returned it, its names apart, with the account connectors the session listed."""
    if typed["choice"] != "scan":
        return [("scan_chosen", dict(choice="skip", date=None, digest=None, files=None, items=None, names=None,
                                     account=None, account_more=None))]
    listed, more = view.account or (None, None)
    found = view.scan()
    counted = configscan.counted(found) if isinstance(found, dict) and "items" in found else found
    if configscan.enumerated(counted, scantable.FILE_IDS) or not _named(found, counted):
        raise Refusal("scan_not_enumerated")
    return [("scan_chosen", dict(choice="scan", date=view.today, digest=configscan.digest(counted), files=found["files"],
                                 items=found["items"], names=[[guarded(name) for name in held] for held in found["names"]],
                                 account=listed,
                                 account_more=more))]


def _confirm(view):
    """The lines found, numbered, in counts, in as few parts as the host's limit allows: one answer for each line. Each
    part names the page where the names behind the lines are, which the helper writes before the act is shown."""
    scan = view.state.scan
    if scan is None or scan["choice"] != "scan" or not scan["items"]:
        return []
    short, page = scan["digest"][:actparts.SHORT_HASH], names_page(view.project)
    numbered = list(enumerate(scan["items"], 1))

    def stored(group, part=actparts.LONGEST_PART):
        return {"lines": ["%d. %s" % (index, line(item)) for index, item in group], "page": page, "part": part,
                "list": short}

    groups = actparts.pack(numbered, lambda group: _fits("scan_confirm", stored(group)))
    return [_case("scan_confirm", stored(group, actparts.part_text(part, len(groups))),
                  all(index in view.state.scan_answers for index, _ in group), group)
            for part, group in enumerate(groups, 1)]


def _confirm_events(view, case, typed, _caller):
    """One event for each line of the part: confirmed or left out."""
    return [("scan_item", dict(index=index, digest=view.state.scan["digest"], answer=ANSWERS[answer]))
            for (index, _item), answer in zip(case.about, typed["answers"])]


COMPOSED = {"scan_choice": (_choice, _choice_events), "scan_confirm": (_confirm, _confirm_events)}
