"""Every record the store and the summary may hold (design 5.5, 7.5): the one table, its strict parsers, and the projection.

A store is a header line and then one event a line. `EVENTS` is the closed set of event types with their bodies: an event
of another type, with a key too many or too few, of the wrong type or over its length is refused by code. State is a fold
of these events, so a body carries what the later steps need and nothing is looked up elsewhere. A finding's kind, its
basis, phases, natures and tags are words here; the modules that own those tables compare them.
"""

import json
from collections import namedtuple

from readiness import configscan, fields
from readiness.refusal import Refusal

STORE_SCHEMA = "readiness-store"
STORE_VERSIONS = (1,)
SUMMARY_SCHEMA = "readiness-summary"
SUMMARY_VERSIONS = (1,)
MARK = "readiness-file/1 "
MAX_LINE_BYTES = 1000000
MAX_DIGITS = 16
LARGEST = 2 ** 53 - 1

PROJECTED = ("source", "answer", "question")
OTHER = "other"

# The kinds of field. `fields` holds the check behind each.
Text = namedtuple("Text", "limit many_lines", defaults=(False,))
Label = namedtuple("Label", "short", defaults=(False,))
Code = namedtuple("Code", "name pattern limit")
Id = namedtuple("Id", "kinds or_word", defaults=(False,))
Day = namedtuple("Day", "moment", defaults=(False,))
Number = namedtuple("Number", "low high", defaults=(0, LARGEST))
Flag = namedtuple("Flag", "")
Choice = namedtuple("Choice", "values")
Maybe = namedtuple("Maybe", "field")
Items = namedtuple("Items", "field most least", defaults=(0,))
Record = namedtuple("Record", "fields rules", defaults=((),))

# The rules a record may carry: exactly one of these is not null; these are there when that field has that value and null
# otherwise; one number is not over another.
OneOf = namedtuple("OneOf", "names")
When = namedtuple("When", "field value has one_of", defaults=((), ()))
AtMost = namedtuple("AtMost", "low high")

# Codes and IDs.
WORD = Code("word", "[a-z][a-z0-9_]{0,59}", 60)
KEY = Code("key", "[A-Za-z0-9][A-Za-z0-9_.-]{0,59}", 60)
TOOL_USE = Code("tool-use id", "[A-Za-z0-9_-]{1,100}", 100)
AGENT = Code("agent name", "[a-z0-9][a-z0-9-]{0,59}(?::[a-z0-9][a-z0-9-]{0,59})?", 120)
PLUGIN = Code("plugin id", "[a-z0-9][a-z0-9-]{0,59}", 60)
RELEASE = Code("version", "[0-9]{1,6}(?:\\.[0-9]{1,6}){1,3}(?:[-+.][0-9A-Za-z.-]{1,30})?", 60)
SHA256 = Code("sha256", "[0-9a-f]{64}", 64)
RUN = Code("run id", "run-[1-9][0-9]{0,5}", 10)
IDENTITY = Code("identity", "[0-9]{1,40}:[0-9]{1,40}", 81)
MARKER = Code("mark and plugin id", MARK + PLUGIN.pattern, 80)
SOURCE = Id(("source",))
CITABLE = Id(("source", "answer"))
QUESTION = Id(("question",))
OBJECTION = Id(("objection",))
ANSWER = Id(("answer",))
SUBJECT = Id(("subject",))
ABOUT = Id(("subject",), True)
POINT = Id(("point",))
TOKEN = Id(("token",))
DISPATCH = Id(("dispatch",))
FINDING = Id(("finding",))
CHALLENGE = Id(("challenge",))
CHALLENGED = Id(("challenge", "point"))
INSTRUCTION = Id(("instruction",))
IMPORT = Id(("import",))
DRAFT = Id(("draft",))
DAY = Day()
MOMENT = Day(True)
COUNT = Number()
FIRST = Number(1)
PART = Number(1, 99)
REVISION = Number(0, 9)
FLAG = Flag()
RESULT = Choice(("achieved", "partly_achieved", "described_not_shown", "not_achieved", "disputed", "not_checked",
                 "does_not_apply"))
YES_NO = Choice(("yes", "no", "not_known"))
AREA = Choice(("source", "import"))

# Texts. A file's name and a path are clean one-line text too.
NAME = Text(120)
PATH = Text(4096)
ROLE = Text(60)
PARTY = Text(100)
STATEMENT = Text(300)
REASON = Text(300)
QUOTE = Text(200)
WORDS = Text(200)
LABEL = Label()
SHORT_LABEL = Label(True)

# Objects used by more than one record.
COUNTED = Record(dict(what=WORD, count=COUNT))
CITATION = Record(dict(
    source=CITABLE, page=FIRST, quote=Maybe(QUOTE), start=COUNT, end=COUNT, span_sha256=SHA256, stance=WORD,
    part=Maybe(WORD)), (AtMost("start", "end"),))
PART_OF_FINDING = Record(dict(name=WORD, state=Choice(("answered", "nobody", "not_checked")), text=Maybe(QUOTE)))
CONSENTED_FILE = Record(dict(area=AREA, name=NAME, size=COUNT, sha256=SHA256))
CONSENT_TERMS = Record(dict(
    role=ROLE, date=DAY, folder=NAME, folder_case=Number(1, 3), synced=YES_NO, files=COUNT, loaded=Items(WORDS, 12),
    loaded_count=COUNT, loaded_sha256=SHA256))
ANSWER_ABOUT = Record(dict(per=WORD, item=Maybe(PART), subject=Maybe(ABOUT), labels=Items(LABEL, 2)))

# Who wrote an event. A person act's prompt is its tool-use ID here; a confirmation repeats it, so that several
# findings may one day share a prompt (D-5).
BY = Record(dict(
    caller=Choice(("main", "agent", "helper", "unsigned")), agent=Maybe(AGENT), agent_id=Maybe(TOOL_USE),
    token=Maybe(TOKEN), tool_use_id=Maybe(TOOL_USE)), (When("caller", "agent", ("agent", "agent_id")),))

# The scan of how the host is set up (claude-setup design r7, sections 3 and 5): the reader's enumerations and counts, and
# apart from them the names of each item's entries, as `configscan.shown_name` makes them, for the report alone; and the
# connectors of the person's Claude account, as the session listed them, the first `ACCOUNT_CONNECTORS` and how many more
# (review A, 2026-12-08, finding 6); none for a skip (finding 2).
SCAN_FILE = Record(dict(file=Code("scan file id", "F[0-9]{1,2}", 3), result=Choice(configscan.RESULTS)))
SCAN_ITEM = Record(dict(kind=Choice(configscan.KINDS), scope=Choice(configscan.SCOPES), transport=Choice(configscan.TRANSPORTS),
                        count=Number(1), also_in=Items(Record(dict(scope=Choice(configscan.SCOPES), count=Number(1))), 2)))
SCAN_INDEX = Number(1, 30)
SCAN_NAME = Text(configscan.NAME_LIMIT)
ACCOUNT_CONNECTORS = 40

EVENTS = {
    # Consent, route, scope and settings (4.1, 5.4).
    "consent": Record(dict(
        list_sha256=SHA256, part=PART, parts=PART, terms=Maybe(CONSENT_TERMS), files=Items(CONSENTED_FILE, 80)),
        (When("part", 1, ("terms",)), AtMost("part", "parts"))),
    "route": Record(dict(
        session=FIRST, account_holder=PARTY, service=PARTY, contract=PARTY, approved=YES_NO, approved_by=Maybe(ROLE),
        respondent=Maybe(Choice(("employee", "outside_advisor"))), model_setting=YES_NO, host=Maybe(RELEASE))),
    "route_confirmed": Record(dict(
        session=FIRST, route_seq=FIRST, run_date=DAY, confirmations=COUNT, made_in=Maybe(NAME), host=Maybe(RELEASE))),
    "scope": Record(dict(request=STATEMENT, sponsor=PARTY, accepted=FLAG, accepted_by=ROLE, date=DAY)),
    "scan_chosen": Record(dict(
        choice=Choice(("scan", "skip")), date=Maybe(DAY), digest=Maybe(SHA256), files=Maybe(Items(SCAN_FILE, 12)),
        items=Maybe(Items(SCAN_ITEM, 30)), names=Maybe(Items(Items(SCAN_NAME, 999), 30)),
        account=Maybe(Items(SCAN_NAME, ACCOUNT_CONNECTORS)), account_more=Maybe(Number(1))),
        (When("choice", "scan", ("date", "digest", "files", "items", "names")),)),
    "scan_item": Record(dict(index=SCAN_INDEX, digest=SHA256, answer=Choice(("confirm", "leave_out")))),
    "setting": Record(dict(
        name=Choice(("role_only", "deletion_date", "new_run", "just_you", "quick", "group", "continue_full")),
        on=Maybe(Choice((True,))), date=Maybe(DAY), run=Maybe(RUN)),
        (When("name", ("role_only", "just_you", "quick", "group", "continue_full"), ("on",)), When("name", "deletion_date", ("date",)),
         When("name", "new_run", ("run",)))),

    # Sources (4.2 to 4.4, 7.2, 7.5). An answer is a source under its own ID.
    "source": Record(dict(
        id=SOURCE, kind=Choice(("file", "imported")), name=NAME, sha256=SHA256, size=COUNT, format=WORD,
        pages=Number(1, 9999), characters=COUNT, text_sha256=SHA256, unread=Items(COUNTED, 30), replaced=COUNT,
        reader=Maybe(RELEASE), old_reader=FLAG, import_id=Maybe(IMPORT), record=Maybe(FIRST)),
        (When("kind", "imported", ("import_id", "record")),)),
    "source_refused": Record(dict(area=AREA, name=Maybe(NAME), code=WORD, rule=Maybe(KEY), line=Maybe(FIRST))),
    "source_described": Record(dict(
        source=SOURCE, nature=WORD, date=Maybe(DAY), unread=COUNT, list_sha256=SHA256, part=PART, parts=PART),
        (AtMost("part", "parts"),)),
    # The period a file covers, as the person said it in the same call (RDC-2, B7); one where a day was given.
    "source_period": Record(dict(source=SOURCE, period_from=Maybe(DAY), period_to=Maybe(DAY)),
                            (AtMost("period_from", "period_to"),)),
    "import": Record(dict(
        id=IMPORT, name=NAME, sha256=SHA256, size=COUNT, plugin=PLUGIN, plugin_version=RELEASE, schema=KEY,
        version=FIRST, date=DAY, unit=Maybe(LABEL), systems=Items(LABEL, 100), records=COUNT, dropped=COUNT,
        same_organization=YES_NO)),

    # Questions and answers (7.3, 9).
    "question": Record(dict(
        act=Choice(("add", "order", "pair")), id=Maybe(QUESTION), text=Maybe(STATEMENT), topic=Maybe(WORD),
        per=Maybe(WORD), answer_kind=Maybe(WORD), set_sha256=Maybe(SHA256), order=Maybe(Items(KEY, 40, 1)),
        question=Maybe(KEY), pair=Maybe(Items(LABEL, 2, 2))),
        (When("act", "add", ("id", "text", "topic", "per", "answer_kind", "set_sha256")),
         When("act", "order", ("order",)), When("act", "pair", ("question", "pair")))),
    "question_challenge": Record(dict(
        id=OBJECTION, question=QUESTION, act=Choice(("objected", "none")), reason=Maybe(REASON), source=Maybe(CITABLE),
        missing=Maybe(QUOTE)),
        (When("act", "objected", ("reason",), ("source", "missing")),)),
    "question_answer": Record(dict(
        objection=OBJECTION, question=QUESTION, act=Choice(("withdrawn", "reworded", "held")), reason=REASON,
        text=Maybe(STATEMENT), set_sha256=Maybe(SHA256)),
        (When("act", "reworded", ("text", "set_sha256")),)),
    "answer": Record(dict(
        id=ANSWER, question=Maybe(KEY), need=Maybe(CHALLENGE), about=ANSWER_ABOUT, follow_up=FLAG,
        state=Choice(("answered", "nobody", "not_known", "nothing", "not_done", "declined")), role=ROLE, date=DAY,
        text=Maybe(Text(4000, True)), last_item=FLAG, names=Items(LABEL, 10), referral=Maybe(ROLE)),
        (OneOf(("question", "need")), When("state", ("answered", "not_done"), ("text",)))),
    "answer_refused": Record(dict(
        question=Maybe(KEY), need=Maybe(CHALLENGE), code=WORD, rule=Maybe(KEY), line=Maybe(FIRST)),
        (OneOf(("question", "need")),)),
    "read_back": Record(dict(answers=Items(ANSWER, 30, 1), list_sha256=SHA256, part=PART, parts=PART), (AtMost("part", "parts"),)),
    "demonstration": Record(dict(
        answer=ANSWER, answer_sha256=SHA256, question=KEY, role=ROLE, nature=WORD, shown=WORDS, shown_on=DAY)),

    # The subject register (7.1).
    "subject": Record(dict(
        id=SUBJECT, act=Choice(("propose", "change", "withdraw")), kind=WORD, label=LABEL, label_id=KEY, order=PART,
        answers=Maybe(POINT), last=FLAG)),
    "crosscheck": Record(dict(points=Items(Record(dict(
        id=POINT, subject=Maybe(ABOUT), text=REASON, source=Maybe(CITABLE), missing=Maybe(QUOTE)),
        (OneOf(("source", "missing")),)), 30))),
    "subject_late": Record(dict(id=SUBJECT, kind=WORD, label=LABEL, label_id=KEY, order=PART)),
    "subjects_confirmed": Record(dict(
        list_sha256=SHA256, part=PART, parts=PART,
        labels=Items(Record(dict(id=SUBJECT, order=PART, label=LABEL)), 30, 1)),
        (AtMost("part", "parts"),)),

    # Dispatches and what they read (5.2, 7.3). A token is kept as its hash.
    "token": Record(dict(
        id=TOKEN, dispatch=DISPATCH, act=Choice(("issued", "bound")), sha256=Maybe(SHA256), agent=Maybe(AGENT),
        phase=Maybe(WORD), batch=Maybe(Items(KEY, 64)), model=Maybe(KEY), reissue_of=Maybe(DISPATCH),
        agent_id=Maybe(TOOL_USE)),
        (When("act", "issued", ("sha256", "agent", "phase", "batch", "model")),
         When("act", "bound", ("agent_id",)))),
    "dispatch_closed": Record(dict(
        dispatch=DISPATCH, token=TOKEN, agent=AGENT, phase=WORD,
        how=Choice(("met", "failed", "phase_closed", "given_up")), left=COUNT)),
    "gave_up": Record(dict(dispatch=DISPATCH, agent=AGENT, phase=WORD, subjects=Items(ABOUT, 30))),
    "given_up_role": Record(dict(
        agent=AGENT, phase=WORD, findings=Items(FINDING, 64), subjects=Items(ABOUT, 30))),
    "read": Record(dict(token=TOKEN, source=CITABLE, page=FIRST, pages=FIRST), (AtMost("page", "pages"),)),

    # Findings, their challenge, their check and the person's acts (7.2 to 7.5, 5.4).
    "finding": Record(dict(
        id=FINDING, kind=WORD, subject=ABOUT, key=KEY, statement=STATEMENT, result=Maybe(RESULT), basis=WORD,
        reason=Maybe(REASON), citations=Items(CITATION, 20), parts=Items(PART_OF_FINDING, 12), tags=Items(WORD, 10),
        last=FLAG, token=TOKEN, dispatch=DISPATCH)),
    "revision": Record(dict(
        finding=FINDING, revision=Number(1, 9), challenge=Maybe(CHALLENGE), statement=STATEMENT, result=Maybe(RESULT),
        basis=WORD, reason=Maybe(REASON), citations=Items(CITATION, 20), parts=Items(PART_OF_FINDING, 12),
        tags=Items(WORD, 10), token=TOKEN, dispatch=DISPATCH)),
    "challenge": Record(dict(
        id=CHALLENGE, finding=FINDING, revision=REVISION, act=Choice(("objected", "none")), text=Maybe(REASON),
        source=Maybe(CITABLE), missing=Maybe(QUOTE), would_change=Maybe(WORDS), would_change_to=Maybe(RESULT),
        needs_person=FLAG, first_look=FLAG),
        (When("act", "objected", ("text", "would_change", "would_change_to"), ("source", "missing")),)),
    "challenge_answer": Record(dict(
        challenge=CHALLENGED, finding=Maybe(FINDING), act=Choice(("accepted", "revised", "held")), reason=REASON,
        revision=Maybe(Number(1, 9))),
        (When("act", "revised", ("revision",)),)),
    "challenge_rejoin": Record(dict(
        challenge=CHALLENGE, finding=FINDING, revision=REVISION, act=Choice(("settled", "maintained")),
        reason=REASON)),
    "check": Record(dict(
        finding=FINDING, revision=REVISION, act=Choice(("supported", "refused")), reason=Maybe(REASON), recheck=FLAG),
        (When("act", "refused", ("reason",)),)),
    "confirmation": Record(dict(
        finding=FINDING, revision=REVISION, act=Choice(("confirm", "dispute")), words=Maybe(WORDS), result=Maybe(RESULT),
        basis=WORD, shown=Items(Record(dict(source=CITABLE, nature=WORD)), 3), others=COUNT, prompt=TOOL_USE)),
    "group_confirmed": Record(dict(group=Choice(("path", "baseline", "topic")), findings=Items(FINDING, 68, 1), prompt=TOOL_USE)),
    "group_rejected": Record(dict(list=KEY, finding=Maybe(FINDING))),
    "decision": Record(dict(
        finding=FINDING, revision=REVISION, position=Choice(("author", "challenger")), result=Maybe(RESULT), words=PARTY,
        decided_by=ROLE, date=DAY)),
    "owner_acceptance": Record(dict(
        owner=Maybe(ROLE), accepted_by=ROLE, relation=Choice(("owner", "lead")), date=DAY,
        subjects=Items(ABOUT, 30, 1), list_sha256=SHA256, part=PART, parts=PART),
        (AtMost("part", "parts"),)),
    "instruction": Record(dict(
        id=INSTRUCTION, source=Maybe(CITABLE), page=Maybe(FIRST), quote=Maybe(QUOTE), start=Maybe(COUNT),
        end=Maybe(COUNT), span_sha256=Maybe(SHA256), what=Maybe(QUOTE)),
        (AtMost("start", "end"),)),
    "person_done": Record(dict(
        confirmed=COUNT, disputed=COUNT, unconfirmed=COUNT, operator_answered=FLAG, operator_confirmed=FLAG)),

    # The report (8).
    "draft": Record(dict(
        id=DRAFT, slot=WORD, findings=Items(FINDING, 20, 1), text=Text(240), round=Number(1, 2))),
    "review": Record(dict(
        finding=FINDING, act=Choice(("changes", "changes_nothing")), would_change=Maybe(WORDS), reason=Maybe(WORDS)),
        (When("act", "changes", ("would_change",)), When("act", "changes_nothing", ("reason",)))),
    "moved": Record(dict(finding=FINDING, dropped=Items(DRAFT, 64))),
    "return": Record(dict(reason=REASON, findings=Items(FINDING, 64), drafts=Items(DRAFT, 64))),
    "render": Record(dict(
        number=FIRST, report_sha256=SHA256, evidence_sha256=SHA256, pages=COUNT, words=COUNT, deletion_date=DAY)),

    # What the helper notes about calls and the folder (3, 3.1, 5.2, 5.5).
    "refusal": Record(dict(
        tool=Maybe(WORD), code=WORD, attested=FLAG, phase=Maybe(WORD), finding=Maybe(FINDING),
        dispatch=Maybe(DISPATCH))),
    "refusal_count": Record(dict(tool=Maybe(WORD), code=WORD, attested=FLAG, count=FIRST, phase=Maybe(WORD))),
    "key_replaced": Record(dict(reason=WORD)),
    "folder": Record(dict(change=WORD, path=PATH, identity_before=Maybe(IDENTITY), identity_after=IDENTITY)),
    "project_items": Record(dict(
        at_call=WORD, changed=FLAG, count=COUNT, list_sha256=SHA256,
        items=Items(Record(dict(root=Choice(("project", "worktree")), name=WORDS)), 500))),
    "ignore_rewritten": Record(dict(reason=WORD)),
}

ENVELOPE = Record(dict(seq=FIRST, at=MOMENT, type=WORD, by=BY, prev=SHA256, body=Record({})))
HEADER = Record(dict(
    marker=MARKER, schema=Choice((STORE_SCHEMA,)), version=Choice(STORE_VERSIONS), plugin=PLUGIN,
    plugin_version=RELEASE, grants_sha256=SHA256, run=RUN, created=MOMENT, questions_version=FIRST,
    questions_sha256=SHA256, project=Record(dict(name=NAME, path=PATH, identity=IDENTITY))))
SUMMARY = Record(dict(
    marker=MARKER, schema=Choice((SUMMARY_SCHEMA,)), version=Choice(SUMMARY_VERSIONS), plugin=PLUGIN,
    plugin_version=RELEASE, date=DAY, unit=SHORT_LABEL, systems=Items(SHORT_LABEL, 100),
    outcomes=Items(Record(dict(
        code=Number(1, 10), result=RESULT, basis=WORD, owner=Choice(("accepted", "proposed", "none")))), 10),
    exposures=Items(Record({"class": WORD, "route_kind": WORD, "reason": WORD, "rank": Number(1, 100)}), 100),
    counts=Items(COUNTED, 30), is_map_of_weaknesses=Choice((True,))))


def dump_line(record):
    """A record as its line: UTF-8 bytes, the keys in the order they have, ended by one line feed."""
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"


def load_line(data):
    """The object one line holds, strictly: UTF-8, one object, no repeated key, no fraction, no long number."""
    if len(data) > MAX_LINE_BYTES:
        raise Refusal("line_too_long", limit=MAX_LINE_BYTES, length=len(data))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refusal("not_utf8")
    try:
        made = json.loads(text, object_pairs_hook=_no_repeats, parse_int=_short_int, parse_float=_no_fraction,
                          parse_constant=_no_fraction)
    except (ValueError, RecursionError):
        raise Refusal("not_json")
    if type(made) is not dict:
        raise Refusal("not_an_object")
    return made


def _no_repeats(pairs):
    made = dict(pairs)
    if len(made) != len(pairs):
        raise Refusal("repeated_key")
    return made


def _short_int(digits):
    if len(digits) > MAX_DIGITS + 1:
        raise Refusal("number_too_long", limit=MAX_DIGITS)
    return int(digits)


def _no_fraction(_digits):
    raise Refusal("not_a_whole_number")


def _of_version(record, schema, versions):
    """Refuse what is not this schema in a listed version, before any other key is looked at."""
    if type(record) is not dict:
        raise Refusal("wrong_type", where=schema)
    if next(iter(record), None) != "marker" or type(record["marker"]) is not str:
        raise Refusal("marker_not_first")
    if record.get("schema") != schema:
        raise Refusal("other_schema", expected=schema)
    version = record.get("version")
    if type(version) is not int:
        raise Refusal("wrong_type", where=schema + ".version")
    if version not in versions:
        raise Refusal("version_not_read", found=version, read=", ".join(str(known) for known in versions))


def _marked(record, where):
    if record["marker"] != MARK + record["plugin"]:
        raise Refusal("marker_names_another_plugin", where=where)
    return record


def parse_header(record, plugin=None):
    """A store's header line. With `plugin`, a store of any other plugin id is refused; without, the caller asks."""
    _of_version(record, STORE_SCHEMA, STORE_VERSIONS)
    made = _marked(fields.check(HEADER, record, "header"), "header")
    if plugin is not None and made["plugin"] != plugin:
        raise Refusal("other_plugin", found=made["plugin"], expected=plugin)
    return made


def parse_body(type_name, body):
    """A body checked against its type: a copy with the table's keys in the table's order."""
    if type(type_name) is not str or type_name not in EVENTS:
        raise Refusal("unknown_type")
    return fields.check(EVENTS[type_name], body, type_name)


def parse_event(record):
    """One event as a checked copy. Its place in the chain is the store's to check."""
    made = _envelope(record)
    made["body"] = parse_body(made["type"], record["body"])
    if made["body"].get("prompt", made["by"]["tool_use_id"]) != made["by"]["tool_use_id"]:
        raise Refusal("rule_broken", where=made["type"], rule="prompt is the tool-use ID of the call that wrote it")
    return made


def _envelope(record):
    """An event's outer keys, checked, with its body left out."""
    if type(record) is not dict or type(record.get("body")) is not dict:
        raise Refusal("wrong_type", where="event")
    return fields.check(ENVELOPE, dict(record, body={}), "event")


def make_event(seq, at, type_name, by, prev, body):
    """A checked event ready to write."""
    return parse_event({"seq": seq, "at": at, "type": type_name, "by": by, "prev": prev, "body": body})


def no_caller(caller="helper"):
    """The `by` of an event nobody signed: the helper's own, or a refused unsigned call's."""
    return {"caller": caller, "agent": None, "agent_id": None, "token": None, "tool_use_id": None}


def project(header, records, own_plugin):
    """Another plugin's store as this one may read it (5.5): (its source, answer and question events, counts dropped).

    The kept events are parsed as strictly as ours. Every other event needs only sound outer keys; it is counted under
    its own type when that is one of ours, else together, and dropped.
    """
    made = parse_header(header)
    if made["plugin"] == own_plugin:
        raise Refusal("not_another_plugin")
    kept, dropped = [], {}
    for record in records:
        type_name = _envelope(record)["type"]
        if type_name in PROJECTED:
            kept.append(parse_event(record))
        else:
            counted = type_name if type_name in EVENTS else OTHER
            dropped[counted] = dropped.get(counted, 0) + 1
    return kept, dropped


def parse_summary(record):
    """A summary file's object. Its codes are compared with the fixed tables by the module that reads it."""
    _of_version(record, SUMMARY_SCHEMA, SUMMARY_VERSIONS)
    return _marked(fields.check(SUMMARY, record, "summary"), "summary")
