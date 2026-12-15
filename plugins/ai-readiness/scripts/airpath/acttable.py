"""What each of the twenty-three person's acts holds, as the host is told of it (design 5.4; RDC-12, RDC-25).

Twenty-one go through the host's prompt. The two in `CARD`, the request with its sponsor and the end of the person's part, are
recorded from the person's answer on a card, with no prompt (A3, `OWN 2026-11-27 (marketplace-dev's list)`): the helper still
composes them and compares the call with what it composed, and the hook lets them through as it does `answer_record`.
A typed argument is the person's own and names the question put for it, where one is; every other is composed by `acts` and
copied back. The lists are flat and in the order a prompt shows them: what the call does, what the person says, what it is
about, and last what only the plugin needs. `acttexts` holds the sentences and the names a prompt shows.
"""

import functools

from airpath import acttexts, owners, subjects
from readiness import approve, cleantext, schema
from readiness.approve import AHEAD, NAMED, PAST, STATED, Act, Arg

NONE = "none"
CARD = ("scope_record", "person_done")
CONFIRM, DISPUTE = "confirm", "dispute"
SETTINGS = ("just_you", "quick", "group", "role_only", "deletion_date", "new_run", "continue_full")
GROUPS = ("path", "baseline", "topic")

# What a person says a file or an answer is, in one short word each, so that a call holds five of the longest file names. A
# record of the work (an export of requests with dates; B7, RDC-2) counts as a log extract does.
NATURES = (("document", "document"), ("log", "log_extract"), ("test", "test_result"), ("config", "configuration_export"),
           ("record", "work_record"), ("demo", "demonstration"))
FILE_NATURES = 5

# What an approval of a route is for: with a yes, each of these has to be named.
ROUTE_NAMED = ("account_holder", "service", "contract")

# The seven facts of a route: the question's topic, and the argument that holds its answer (section 9, 4.1).
ROUTE_FACTS = (("account_holder", "account_holder"), ("service", "service"), ("contract", "contract"),
               ("approved_for_this_material", "approved"), ("approved_by", "approved_by"), ("operator", "respondent"),
               ("other_destination", "model_setting"))


def _stored(name, kind, about=""):
    return Arg(name, kind, about)


# What the scan's prompt says of the account connectors: a count and the names page's path (the 0.1.0 re-test, finding A).
ACCOUNT_TEXT = 400


def _typed(name, kind, about="", **more):
    return Arg(name, kind, about, typed=True, **more)


def _first():
    return Arg("act", schema.WORDS, "What the call does.")


def _part():
    return (Arg("part", schema.KEY, "Which part of how many this call is."),)


def _texts(limit, most=99):
    return schema.Items(schema.Text(limit), most)


def _day(name, about, day=PAST, **more):
    return _typed(name, schema.DAY, about + " Year-month-day.", day=day, **more)


def _about_folder():
    short = schema.Choice(tuple(word for word, _ in NATURES[:FILE_NATURES]))
    return (
        Act("consent_record", "A person agrees that the copied files may be read. It shows the folder, who agreed, how many "
            "files, their formats, their total size and what the app loaded from the project; no name of a copied file.", (
                _first(), _typed("role", schema.ROLE, "The role that agreed.", question="consent-01", known=NAMED),
                _day("date", "When they agreed.", question="consent-02"),
                _typed("synced", schema.YES_NO, "Whether anything copies this folder elsewhere.", question="consent-03"),
                _stored("folder", schema.NAME), _stored("case", schema.WORDS),
                _stored("files", schema.COUNT, "How many files."), _stored("formats", schema.WORDS, "How many of each format."),
                _stored("size", schema.COUNT, "Their size together, in bytes."),
                _stored("loaded", _texts(200), "What the app had loaded from the project, the first names."),
                _stored("loaded_count", schema.COUNT, "How many such names in all."),
                _stored("list_sha256", schema.KEY, "The list it agrees to."))),
        Act("sources_describe", "A person says what each file is (document or policy; log extract; test result; "
            "configuration export; record of the work), the period it covers and when it was last changed.", (
                _first(), _stored("files", _texts(160)),
                _typed("natures", schema.Items(short, 99), "One for each file.", along="files"),
                _typed("dates", schema.Items(schema.DAY, 99), "When each file was last changed, year-month-day; empty where "
                       "not known.", day=PAST, along="files", optional=True),
                _typed("covers_from", schema.Items(schema.DAY, 99), "The first day each file covers, year-month-day; empty "
                       "where it covers no period.", day=PAST, along="files", optional=True),
                _typed("covers_to", schema.Items(schema.DAY, 99), "The last day each file covers, year-month-day; empty "
                       "where it covers no period.", day=PAST, along="files", optional=True),
                _stored("unread", schema.Items(schema.COUNT, 99), "How many parts of each file no agent is given."),
                *_part(), _stored("list", schema.KEY, "The list this is a part of.")), ("part",)),
        Act("import_file", "A person says whether a summary or store from another readiness plugin is of the same "
            "organization, and takes it in.", (
                _first(), _stored("file", schema.NAME), _stored("size", schema.COUNT, "Bytes."),
                _stored("plugin", schema.PLUGIN), _stored("date", schema.DAY, "The date the file claims."),
                Arg("unit", schema.LABEL, "The unit the file claims.", always=False),
                _typed("same_organization", schema.YES_NO)), ("file",)),
        Act("delete_all", "A person deletes everything this plugin wrote in this project.", (
            _first(), _stored("folder", schema.PATH), _stored("files", schema.COUNT, "How many files."))),
    )


def _about_run():
    asked = {topic: "route-%02d" % number for number, (topic, _) in enumerate(ROUTE_FACTS, 1)}
    forms = (("account_holder", schema.PARTY), ("service", schema.PARTY), ("contract", schema.PARTY),
             ("approved", schema.YES_NO), ("approved_by", schema.ROLE),
             ("respondent", schema.Choice(("employee", "outside_advisor"))), ("model_setting", schema.YES_NO))
    by_argument = {argument: asked[topic] for topic, argument in ROUTE_FACTS}
    return (
        Act("route_record", "A person says which account and service this session runs on and whether it is approved for "
            "this material.", (_first(),) + tuple(
                _typed(name, kind, question=by_argument[name], optional=name in ("approved_by", "respondent"),
                       known=NAMED if name == "approved_by" else None) for name, kind in forms)),
        Act("route_confirm", "A person confirms that this session runs on the recorded route.",
            (_first(),) + tuple(
                Arg(name, kind, always=name not in ("approved_by", "respondent")) for name, kind in forms) + (
                    _stored("run_date", schema.DAY, "When the run began."),
                    _stored("confirmations", schema.COUNT, "How many findings a person has acted on."),
                    Arg("made_in", schema.NAME, "The folder the store was made in.", always=False))),
        Act("scope_record", "A person names the one customer request and its sponsor, and says whether the sponsor agreed.", (
            _first(), _typed("request", schema.STATEMENT, question="path-01", known=STATED),
            _typed("sponsor", schema.PARTY, question="path-02", known=NAMED),
            _typed("accepted", schema.FLAG, "Whether they agreed to it.", question="path-02"),
            _typed("accepted_by", schema.ROLE, "The role that said so.", known=NAMED), _day("date", "When."))),
        Act("settings_set", "A person changes one setting and sees what follows from it.", (
            _first(), _stored("setting", schema.Choice(SETTINGS)), _stored("consequence", schema.WORDS),
            Arg("run", schema.RUN, "The next run.", always=False),
            _day("date", "For the deletion date.", day=AHEAD, always=False)), ("setting",)),
        Act("dispatch_give_up", "A person gives up what an agent that ended short twice still owed.", (
            _first(), _stored("agent", schema.AGENT), _stored("phase", schema.WORD), _stored("subjects", _texts(70)),
            _stored("dispatch", schema.DISPATCH)), ("dispatch",)),
    )


def _about_findings():
    showing = schema.Choice(tuple(word for word, _ in NATURES[1:] if word != "record"))
    relation = schema.Choice(owners.RELATIONS)
    result = schema.Choice(schema.RESULT.values + (NONE,))
    return (
        Act("answer_demonstration", "A person says what showed an answer to be so, and when it was shown.", (
            _first(), _typed("shown", schema.WORDS, "What was shown.", known=STATED), _day("shown_on", "When it was shown."),
            _typed("nature", showing), _stored("question", schema.WORDS), _stored("role", schema.ROLE, "Who answered."),
            _stored("text", schema.STATEMENT, "How the answer begins."), _stored("answer", schema.ANSWER)), ("answer",)),
        Act("answers_read_back", "A person is shown the answers of one topic as they were recorded, and approves them (RDC-7).", (
            _first(), _stored("answers", _texts(160), "Each answer: its ID, who gave it, and how it begins."), *_part(),
            _stored("list", schema.KEY, "The list this is a part of.")), ("part",)),
        Act("subjects_confirm", "A person confirms the ordered labels of the path.", (
            _first(), _stored("labels", _texts(70)), *_part(),
            _stored("list", schema.KEY, "The list this is a part of.")), ("part",)),
        Act("subject_add_late", "A person adds a step, system or agent team found after the list was confirmed; the "
            "report marks it \"added late\" (TM-2).", (
                _first(), _typed("kind", schema.Choice(subjects.GROUPS)), _typed("label", schema.Text(cleantext.LABEL_LIMIT), known=NAMED),
                _stored("consequence", schema.WORDS, "What follows from adding it."))),
        Act("owner_accept", "The owner named, or their lead, accepts these subjects.", (
            _first(), Arg("owner", schema.ROLE, "The owner as a role gave it.", always=False),
            _stored("subjects", _texts(70)), _typed("accepted_by", schema.ROLE, "Who accepts.", known=NAMED),
            _typed("relation", relation), _day("date", "When they accepted."), *_part(),
            _stored("list", schema.KEY, "The list this is a part of.")), ("owner", "list", "part")),
        Act("confirm", "A person confirms one finding, or disputes it in their own words.", (
            _typed("act", schema.Choice((CONFIRM, DISPUTE))),
            _typed("words", schema.WORDS, "Required for a dispute; optional for a confirmation.", known=STATED, optional=True),
            _stored("finding", schema.FINDING), _stored("statement", schema.STATEMENT), _stored("result", result),
            _stored("basis", schema.WORD), _stored("sources", _texts(90), "What shows it working: ID, name, what it is."),
            _stored("others", schema.COUNT, "How many other sources it cites.")), ("finding",)),
        Act("confirm_group", "A person confirms, as a group, the steps of the path, the baseline figures, or findings of one "
            "topic; nothing disputed, contradicted or taken from an import is in a group (RDC-12).", (
                _first(), _typed("words", schema.WORDS, "Optional.", known=STATED, optional=True),
                _stored("group", schema.Choice(GROUPS)),
                _stored("about", schema.WORDS, "The path, the baseline, or the one subject of a topic group."),
                _stored("findings", _texts(400), "Each finding: its ID, what it says, and its counts of objections."),
                *_part(), _stored("list", schema.KEY, "The list this is a part of.")), ("group", "list", "part")),
        Act("decide", "A person with authority decides an open dispute for one of its two recorded positions.", (
            _first(), _typed("words", schema.PARTY, "Why.", known=STATED), _stored("finding", schema.FINDING),
            _stored("author", schema.WORDS, "The author's result and text."),
            _stored("challengers", _texts(200), "The results and texts held against it."),
            _typed("position", schema.Choice(("author", "challenger"))),
            _typed("result", result, "The result of that position."), _typed("who", schema.ROLE, "Who decides.", known=NAMED),
            _day("date", "When.")), ("finding",)),
        Act("person_done", "A person ends their part, with the counts as they stand.", (
            _first(), _stored("confirmed", schema.COUNT), _stored("disputed", schema.COUNT),
            _stored("unconfirmed", schema.COUNT),
            _typed("operator_answered", schema.FLAG, "Whether the person at the keyboard answered questions."),
            _typed("operator_confirmed", schema.FLAG, "Whether they confirmed findings."))),
    )


def _about_scan():
    """The scan of how Claude Code is set up on this computer (claude-setup design r4 §2, §5; AIR-13, RDC-25)."""
    return (
        Act("scan_choice", "A person says whether the listed files that say how Claude Code is set up are read, and sees "
            "what is read and where the results go.", (
                _first(), _typed("choice", schema.Choice(("scan", "skip")), "Scan, or skip."),
                _stored("reads", schema.Text(600), "What is read, and where the results go."),
                _stored("account", schema.Text(ACCOUNT_TEXT), "How many connectors of the person's Claude account the "
                        "session sent with state, and the page on this computer that names them; or that none was sent."))),
        Act("scan_confirm", "A person says, for each line the scan found, whether it goes into the report.", (
            _first(), _stored("lines", _texts(120, 30), "The lines, in counts."),  # `scanacts.LINE`
            _stored("page", schema.PATH, "Where the names behind the lines are, on this computer only."),
            _typed("answers", schema.Items(schema.Choice(("in", "out")), 30), "One for each line: in the report, or "
                   "left out.", along="lines"),
            *_part(), _stored("list", schema.KEY, "The scan these lines are from.")), ("part",)),
    )


@functools.lru_cache(maxsize=None)
def table():
    """{tool: its act}, all twenty-three."""
    made = _about_folder() + _about_run() + _about_scan() + _about_findings()
    return {act.tool: act._replace(args=tuple(arg._replace(says=acttexts.name(act.tool, arg.name)) for arg in act.args),
                                   title=acttexts.TITLES[act.tool]) for act in made}


def typed_names(tool):
    """The arguments of a tool that the person supplies."""
    return tuple(arg.name for arg in table()[tool].args if arg.typed)


def prompted(tool):
    """Whether the host is asked to prompt the person for this act."""
    return tool not in CARD


def tools():
    """The twenty-three as the host is told of them; the two of `CARD` without the mark that makes it ask."""
    return [approve.declare(act, prompted(act.tool)) for act in table().values()]
