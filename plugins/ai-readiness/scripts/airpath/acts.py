"""The twenty-one things only a person does, as calls their prompt can show in full (design 5.4, 4.1, 7.3, 7.5).

`acttable` is what each call holds. `cases` composes, from the store and from what the helper itself looked up, the calls that
may be sent now; `due` puts those in the order to send them; `event_for` checks a call against them and gives the events it
appends, in order. What the person types is marked so in the table and is all the session supplies; every other argument has
to come back as it was composed. `View` is everything looked at, given by the caller, so nothing here opens a file.
"""

import re

from airpath import acttexts, kinds, owners, runplan, scanacts, subjects, topicgroups
from airpath.acttable import DISPUTE, NATURES, NONE, ROUTE_FACTS, ROUTE_NAMED, SETTINGS, table, typed_names
from readiness import (actparts, approve, callers, citations, cleantext, dispatches, filescan, folders, importing, names,
                       phases, projectitems, rules, runstate, schema, unknowns)
from readiness.approve import Case
from readiness.refusal import Refusal

OUTPUT_FOLDER = "ai-readiness"
LOADED_SHOWN = 12
SHOWN_SOURCES = 3
NO_FORMAT = "no extension"
NAME_SHOWN, NAME_END = 60, 25
ANSWER_SHOWN, QUESTION_SHOWN, POSITION_SHOWN = 300, 200, 150
OFFERED_ANSWERS = 3
SHOWING_RESULTS = ("achieved", "partly_achieved")

CONSEQUENCES = acttexts.CONSEQUENCES

ROUTE_ACTS = ("route_record", "route_confirm")
ORDER = ("consent_record", "route_record", "route_confirm", "scope_record", "sources_describe", "import_file", "scan_choice",
         "scan_confirm", "answers_read_back", "subjects_confirm", "subject_add_late", "dispatch_give_up", "decide", "confirm_group", "confirm", "person_done", "owner_accept",
         "answer_demonstration", "settings_set")
OFFERED = ("import_file", "dispatch_give_up", "owner_accept", "answer_demonstration", "settings_set", "subject_add_late")


VIEW = {
    "flow": None, "session": 1, "today": "", "now": "", "project": "", "case": 1, "case_words": "", "made_in": None,
    "host": None, "run_date": "", "next_run": None, "items": None, "loaded": None, "files": None, "import_headers": {},
    "held_back": frozenset(), "scan": None, "scan_moved": False, "texts": None, "continuing": None, "account": None,
    "read_import": None, "question_text": str, "check_decision": None, "listed": {}, "last_calls": {},
}


class View:
    """What an act is composed from, besides the store: every value is the helper's own, none is the model's.

    `flow` is the run, None only for deletion. `today` is a day and `now` an event time. `project`, `case`, `case_words` and
    `made_in` are the folder's name, its case of 3.2 in number and words, and where the store says it was made when that
    differs. `items` is the folder's current list (both areas) and `loaded` the project's listing, None until each was looked
    at. `import_headers` maps a consented import's name to (size, header); `read_import(name, same_organization)` returns
    (id, imported). `question_text(key)` is a question's words. `check_decision(finding, result)` is the script check.
    `listed`, `last_calls`: memory. `files`: what deletion takes. `scan()`: the setup's reader, or None."""

    def __init__(self, guard, **given):
        unknown = sorted(set(given) - set(VIEW))
        if unknown:
            raise TypeError("a view has no " + unknown[0])
        self.guard = guard
        for name, value in VIEW.items():
            setattr(self, name, given.get(name, dict(value) if isinstance(value, dict) else value))

    @property
    def state(self):
        return self.flow.state

    @property
    def role_only(self):
        return bool(self.state.settings.get("role_only"))


# composing: consent, sources, import, deletion


def _told(tool, stored):
    """The stored arguments with the sentence that says what the call does, where they hold no other and have room for one."""
    return stored if tool == "confirm" else dict({"act": acttexts.TELLS[tool]}, **stored)


def _case(tool, stored, typed=None, recorded=False, about=None, refusal=None):
    act = table()[tool]
    asked = typed_names(tool) if typed is None else typed
    return approve.fitting(act, Case(_told(tool, stored), asked, recorded, refusal, about))


def _fits(tool, stored, typed=None):
    asked = typed_names(tool) if typed is None else typed
    return approve.fits(table()[tool], Case(_told(tool, stored), asked))


def _loaded_names(loaded):
    """What the app had loaded, as it is stored and shown: the listing's first names, those left out that cannot be."""
    made = []
    for line in loaded.shown(LOADED_SHOWN)[0]:
        text = names.nfc(line.text + (", %s" % line.root if line.root != projectitems.PROJECT else "")
                         + (" (%s)" % line.state if line.state else ""))
        try:
            made.append(cleantext.clean(text, schema.WORDS.limit))
        except Refusal:
            continue
    return made


def formats(items):
    """How many files of each format, by extension, in the order of the alphabet: what consent shows instead of names."""
    found = {}
    for item in items:
        word = filescan.extension(item.name) or NO_FORMAT
        found[word] = found.get(word, 0) + 1
    return ", ".join("%s %d" % pair for pair in sorted(found.items())) or NONE


def _consent(view):
    """One call: the folder, how many files, their formats and their size, what the app had loaded, and the list's code. No
    file name goes to the model before consent, because a name can say something (RDC-4)."""
    if view.items is None or view.loaded is None:
        return []
    sha256 = filescan.list_hash(view.items)
    stored = {"list_sha256": sha256[:actparts.SHORT_HASH], "folder": approve.shown(view.project), "case": view.case_words,
              "files": len(view.items), "formats": formats(view.items), "size": sum(item.size for item in view.items),
              "loaded": [], "loaded_count": view.loaded.count()}
    stored["act"] = acttexts.TELLS_ALONE if runstate.just_you(view.state) else acttexts.TELLS["consent_record"]  # RDC-4
    kept = []
    for text in _loaded_names(view.loaded):
        with_it = dict(stored, loaded=stored["loaded"] + [approve.shown(text)])
        if not _fits("consent_record", with_it):
            break
        stored, kept = with_it, kept + [text]
    files = filescan.consent_files(view.items)
    recorded = bool(view.state.consents) and view.state.consents[-1].list_sha256 == sha256
    return [_case("consent_record", stored, None, recorded, (files, kept, sha256))]


def _consent_events(view, case, typed, _caller):
    if runstate.chosen(view.state) is None:  # AIR-14, RDC-25: 11.0's answer is the person's own act, recorded first
        raise Refusal("who_first")
    files, loaded, sha256 = case.about
    terms = {"role": typed["role"], "date": typed["date"], "folder": view.project, "folder_case": view.case,
             "synced": typed["synced"], "files": case.stored["files"], "loaded": loaded,
             "loaded_count": case.stored["loaded_count"], "loaded_sha256": view.loaded.digest}
    return [("consent", {"list_sha256": sha256, "part": 1, "parts": 1, "terms": terms, "files": files})]


def _unread(source):
    return sum(item["count"] for item in source["unread"])


def _describe(view):
    """The files a person has still to say something of, once every consented one is registered."""
    state = view.state
    if any(not runstate.settled_file(state, name, sha256) for name, sha256 in runstate.consented_files(state, "source")):
        return []
    unsaid = [made for made in state.sources.values() if made["kind"] == "file" and made["id"] not in state.described]
    sha256 = actparts.list_hash([[made["id"], made["name"], made["sha256"], _unread(made)] for made in unsaid])

    def stored(group, part=actparts.LONGEST_PART):
        return {"part": part, "list": sha256[:actparts.SHORT_HASH],
                "files": ["%s %s" % (made["id"], approve.shown(made["name"])) for made in group],
                "unread": [_unread(made) for made in group]}

    groups = actparts.pack(unsaid, lambda group: _fits("sources_describe", stored(group)))
    done = actparts.recorded(state.described_parts, sha256, len(groups))
    return [_case("sources_describe", stored(group, actparts.part_text(part, len(groups))), None, part in done,
                  (part, len(groups), group, sha256)) for part, group in enumerate(groups, 1)]


def _describe_events(_view, case, typed, _caller):
    """One event a file: what it is, when it was last changed, and the period it covers, from its first day to its last."""
    part, parts, group, sha256 = case.about
    natures = dict(NATURES)
    made = []
    for source, nature, date, first, last in zip(group, typed["natures"], typed["dates"], typed["covers_from"],
                                                 typed["covers_to"]):
        if first is not None and last is not None and first > last:
            raise Refusal("period_backwards", file=source["id"])
        made.append(("source_described", {
            "source": source["id"], "nature": natures[nature], "date": date, "unread": _unread(source),
            "list_sha256": sha256, "part": part, "parts": parts}))
    return made + [("source_period", {"source": source["id"], "period_from": first, "period_to": last})
                   for source, first, last in zip(group, typed["covers_from"], typed["covers_to"])
                   if first is not None or last is not None]


def _imports(view):
    """The consented imports whose header was read and which are not taken in yet; late ones only when they came late."""
    state, taken = view.state, {(made["name"], made["sha256"]) for made in view.state.imports.values()}
    late = view.flow.later_files() if view.flow.past(phases.PHASE_OF_SEAL) else None
    made = []
    for name, sha256 in runstate.consented_files(state, "import"):
        if (name, sha256) in taken or name not in view.import_headers:
            continue
        if late is not None and ("import", name, sha256) not in late:
            continue
        size, header = view.import_headers[name]
        stored = {"file": approve.shown(name), "size": size, "plugin": header.plugin, "date": header.date}
        if header.unit is not None:
            stored["unit"] = approve.shown(header.unit)
        made.append(_case("import_file", stored, about=(name, sha256, size, header)))
    return made


def _import_events(view, case, typed, _caller):
    name, sha256, size, header = case.about
    import_id, imported = view.read_import(name, typed["same_organization"])
    if imported.header != header:
        raise Refusal("changed_since_consent", name=names.shown(name))
    return [("import", importing.import_body(import_id, name, sha256, size, imported, typed["same_organization"]))]


def _delete(view):
    if view.files is None:
        return []
    return [_case("delete_all", {"folder": "%s/%s" % (approve.shown(view.project), OUTPUT_FOLDER),
                                 "files": view.files})]


def _no_events(_view, _case, _typed, _caller):
    """Deletion takes the store itself, so no event is written; the caller runs it."""
    return []


# composing: the answers of a topic, read back


READ_BACK_SHOWN = 100


def _answer_text(state, answer):
    """One answer as the read-back shows it: its ID, who gave it, and its words as they begin, or what it stands for."""
    held = state.answers[answer]
    said = approve.cut(held["text"], READ_BACK_SHOWN) if held["text"] else held["state"].replace("_", " ")
    return "%s, %s: %s" % (answer, approve.shown(held["role"]), said)


def _read_back(view):
    """The answers nobody was shown back, those of the topic still being asked apart: a topic is read back once it is over,
    in as many calls as fit; an answer a correction replaced is not shown."""
    state = view.state
    waiting = [name for name in state.answers if name not in state.read_back and name not in view.held_back]
    if not waiting:
        return []
    sha256 = actparts.list_hash(waiting)

    def stored(group, part=actparts.LONGEST_PART):
        return {"part": part, "list": sha256[:actparts.SHORT_HASH], "answers": [_answer_text(state, one) for one in group]}

    groups = actparts.pack(waiting, lambda group: _fits("answers_read_back", stored(group)))
    done = actparts.recorded(state.read_back_parts, sha256, len(groups))
    return [_case("answers_read_back", stored(group, actparts.part_text(part, len(groups))), None, part in done,
                  {"answers": group, "list_sha256": sha256, "part": part, "parts": len(groups)})
            for part, group in enumerate(groups, 1)]


def _read_back_events(_view, case, _typed, _caller):
    return [("read_back", case.about)]


# composing: route, scope, settings, giving up


def _route_record(_view):
    return [_case("route_record", {})]


def _confirm_stored(view, route, made_in):
    stored = {"run_date": view.run_date, "confirmations": sum(
        made.confirmation is not None for made in view.state.findings.values())}
    for _, name in ROUTE_FACTS:
        if route[name] is not None:
            stored[name] = approve.shown(route[name])
    if made_in:
        stored["made_in"] = approve.shown(made_in)
    return stored


def _route_events(view, _case, typed, _caller):
    """The seven facts. A yes is for an account, a service and an agreement that are named: where one is not known, neither is
    the approval. A route too long for `route_confirm` to repeat in one prompt is refused here."""
    alone = runstate.just_you(view.state)  # AIR-14: one person is asked neither (d2) nor (e)
    wanted = typed["approved"] == "yes" and not alone
    if wanted != (typed["approved_by"] is not None):
        raise Refusal("approved_by_missing" if wanted else "approved_by_not_expected")
    if alone != (typed["respondent"] is None):
        raise Refusal("respondent_not_expected" if alone else "respondent_missing")
    unnamed = [name for name in ROUTE_NAMED if unknowns.names_nothing(typed[name])]
    if typed["approved"] == "yes" and unnamed:
        raise Refusal("route_not_named", field=unnamed[0])
    body = dict({name: typed[name] for _, name in ROUTE_FACTS}, session=view.session, host=view.host)
    again = Case(_told("route_confirm", _confirm_stored(view, body, "x" * schema.NAME.limit)), ())
    refusal = approve.fitting(table()["route_confirm"], again).refusal
    if refusal:
        raise refusal
    return [("route", body)]


def _route_confirm(view):
    route = runstate.route_of(view.state)
    if route is None or route["approved"] != "yes" or runstate.route_open(view.state, view.session):
        return []
    return [_case("route_confirm", _confirm_stored(view, route, view.made_in))]


def _route_confirm_events(view, case, _typed, _caller):
    return [("route_confirmed", {
        "session": view.session, "route_seq": view.state.route_seq, "run_date": view.run_date,
        "confirmations": case.stored["confirmations"], "made_in": view.made_in, "host": view.host})]


def _scope(_view):
    return [_case("scope_record", {})]


def _scope_events(_view, _case, typed, _caller):
    return [("scope", {name: typed[name] for name in ("request", "sponsor", "accepted", "accepted_by", "date")})]


def _settings(view):
    made = []
    for name in SETTINGS:
        if not _allowed(view, "settings_set", name) or (name == "role_only" and view.role_only) or (
                name in runstate.WHO and runstate.chosen(view.state)) or (name == runstate.CONTINUE and not (
                    runstate.quick(view.state) and view.state.renders)):  # AIR-14: a quick report, continued once
            continue
        stored = {"setting": name, "consequence": CONSEQUENCES[name]}
        if name == "new_run":
            if view.next_run is None:
                continue
            stored["run"] = view.next_run
        refused = view.continuing if name == runstate.CONTINUE else None
        made.append(_case("settings_set", stored, ("date",) if name == "deletion_date" else (), refusal=refused))
    return made


def _settings_events(_view, case, typed, _caller):
    name = case.stored["setting"]
    return [("setting", {"name": name, "on": True if name in ("role_only", runstate.CONTINUE) + runstate.WHO else None, "date": typed.get("date"),
                         "run": case.stored.get("run")})]


def _subject_text(state, subject, limit=cleantext.LABEL_LIMIT):
    """A subject's ID, and its label up to a limit; a word that stands for no single subject is itself."""
    if subject not in state.subjects:
        return subject
    return (subject + " " + approve.cut(state.subjects[subject].label, limit)) if limit else subject


def _shrunk(tool, make, limits):
    """The case with the longest texts that still fit, or the shortest with its refusal."""
    for limit in limits:
        if _fits(tool, make(limit)):
            break
    return make(limit)


def _give_up(view):
    """Each dispatch that ended short a second time, with the IDs of every subject and as much of the labels as fits."""
    made = []
    for dispatch in runstate.open_dispatches(view.state):
        if not dispatch.failures or dispatch.agent in view.state.gave_up:
            continue
        stored = {"dispatch": dispatch.id, "agent": dispatch.agent, "phase": dispatch.phase, "subjects": []}
        try:
            body = dispatches.give_up(view.flow, dispatch.id, view.now, view.last_calls.get(dispatch.id))
        except Refusal as refusal:
            made.append(Case(_told("dispatch_give_up", stored), (), False, refusal))
            continue
        made.append(_case("dispatch_give_up", _shrunk("dispatch_give_up", lambda limit: dict(
            stored, subjects=[_subject_text(view.state, about, limit) for about in body["subjects"]]),
            range(cleantext.LABEL_LIMIT, -1, -1)), about=body))
    return made


def _give_up_events(_view, case, _typed, _caller):
    return [("gave_up", case.about)]


# composing: answers, subjects, owners, findings


def _demonstrations(view):
    """Every answer that says something, the latest first."""
    made = []
    for answer in reversed(list(view.state.answers.values())):
        if answer["state"] != "answered" or answer["question"] is None:
            continue
        stored = {"answer": answer["id"], "role": approve.shown(answer["role"]),
                  "question": approve.cut(view.question_text(answer["question"]), QUESTION_SHOWN)}
        made.append(_case("answer_demonstration", _shrunk("answer_demonstration", lambda limit: dict(
            stored, text=approve.cut(answer["text"], limit)), range(ANSWER_SHOWN, -1, -10)), about=answer))
    return made


def _demonstration_events(_view, case, typed, _caller):
    answer = case.about
    return [("demonstration", {
        "answer": answer["id"], "answer_sha256": citations.digest(answer["text"]), "question": answer["question"],
        "role": answer["role"], "nature": dict(NATURES)[typed["nature"]], "shown": typed["shown"],
        "shown_on": typed["shown_on"]})]


def _subjects(view):
    labels = [{"id": made.id, "order": made.order, "label": made.label} for made in runstate.live_subjects(view.state)]
    sha256 = subjects.labels_digest(labels)

    def stored(group, part=actparts.LONGEST_PART):
        return {"part": part, "list": sha256[:actparts.SHORT_HASH],
                "labels": [_subject_text(view.state, item["id"]) for item in group]}

    groups = actparts.pack(labels, lambda group: _fits("subjects_confirm", stored(group)))
    done = actparts.recorded(view.state.subject_parts, sha256, len(groups))
    return [_case("subjects_confirm", stored(group, actparts.part_text(part, len(groups))), None, part in done,
                  {"list_sha256": sha256, "part": part, "parts": len(groups), "labels": group})
            for part, group in enumerate(groups, 1)]


def _subjects_events(_view, case, _typed, _caller):
    return [("subjects_confirmed", case.about)]


def _late(_view):
    """What was found after the list was confirmed (TM-2); the grants offer it only in the phases after the freeze."""
    return [_case("subject_add_late", {"consequence": CONSEQUENCES["late_subject"]})]


def _late_events(view, _case, typed, _caller):
    """The subject, at the end of the list and marked late; a group that is full, or a label it has, refuses."""
    live = runstate.live_subjects(view.state)
    kind = typed["kind"]
    if sum(made.kind == kind for made in live) >= subjects.MOST[kind]:
        raise Refusal("subject_limit_reached", kind=kind, most=subjects.MOST[kind])
    label = cleantext.label(typed["label"])
    label_id = cleantext.label_id(label)
    if any((made.kind, made.label_id) == (kind, label_id) for made in live):
        raise Refusal("label_already_in_register", kind=kind)
    number = max((subjects.number(name) for name in view.state.subjects), default=0) + 1
    order = min(max((made.order for made in live), default=subjects.ORDER_LOW), subjects.ORDER_HIGH)
    return [("subject_late", {"id": cleantext.make_id("subject", number), "kind": kind, "label": label,
                              "label_id": label_id, "order": order})]


def _register(view):
    return [{"id": made.id, "kind": made.kind} for made in runstate.live_subjects(view.state)]


def _bodies(view):
    return [dict(made.content, id=made.id, kind=made.kind, subject=made.subject)
            for made in view.state.findings.values() if made.status not in runstate.CLOSED]


def _proposed_owners(view):
    """[(owner, [subject])]: the subjects whose owner nobody accepted yet, together where one owner is named for several. A
    role-only run holds no owner to compare, so each subject is alone."""
    held = owners.states(_register(view), _bodies(view), view.state.owner_acceptances, view.role_only)
    grouped = {}
    for item in held:
        if item["state"] == owners.PROPOSED:
            grouped.setdefault(item["subject"] if view.role_only else item["owner"], []).append(item["subject"])
    return [(None if view.role_only else owner, listed) for owner, listed in grouped.items()]


def _owner_parts(view, owner, listed):
    sha256 = actparts.list_hash([owner or "", listed])

    def stored(group, part=actparts.LONGEST_PART):
        made = {"part": part, "list": sha256[:actparts.SHORT_HASH],
                "subjects": [_subject_text(view.state, subject) for subject in group]}
        return made if owner is None else dict(made, owner=approve.shown(owner))

    groups = actparts.pack(listed, lambda group: _fits("owner_accept", stored(group)))
    pending, parts = view.state.owner_parts, len(groups)
    return [_case("owner_accept", stored(group, actparts.part_text(part, parts)), None,
                  pending is not None and pending.parts == parts and pending.got.get(part) == group,
                  (part, parts, group, owner, listed, sha256)) for part, group in enumerate(groups, 1)]


def _owners(view):
    return [case for owner, listed in _proposed_owners(view) for case in _owner_parts(view, owner, listed)]


def _owner_events(view, case, typed, _caller):
    """The list's hash is over what the person typed too, so parts that say something else never complete each other."""
    part, parts, group, owner, listed, sha256 = case.about
    said = [typed[name] for name in ("accepted_by", "relation", "date")]
    body = owners.check_accept(_register(view), _bodies(view), view.state.owner_acceptances, {
        "owner": owner, "accepted_by": said[0], "relation": said[1], "date": said[2], "subjects": listed}, view.today,
        view.role_only)
    return [("owner_acceptance", dict(body, subjects=group, list_sha256=actparts.list_hash([sha256] + said), part=part,
                                      parts=parts))]


def _short_name(name):
    text = approve.shown(name)
    return text if len(text) <= NAME_SHOWN else text[:NAME_END] + approve.MORE + text[-NAME_END:]


def _supporting(state, made):
    """What shows an achieved or partly achieved result working: its cited sources with the nature a person gave them."""
    if made.result not in SHOWING_RESULTS:
        return []
    found = {}
    for cited in made.content["citations"]:
        said = runstate.nature(state, cited["source"])
        if (cited["stance"] == citations.SUPPORTS and said and said["date"]
                and said["nature"] in rules.DEMONSTRATION_NATURES):
            found[cited["source"]] = said["nature"]
    return list(found.items())


def _source_text(state, source, nature, role_only=False):
    """A supporting source as a prompt names it: its ID, its name, and what it is. A run of roles only shows no name (RDC-11)."""
    word = {long: short for short, long in NATURES}[nature]
    if role_only:
        return "%s, %s" % (source, word)
    name = state.sources[source]["name"] if source in state.sources else "answer, " + state.answers[source]["role"]
    return "%s %s, %s" % (source, _short_name(name), word)


def _confirm_one(view, made):
    supporting = _supporting(view.state, made)
    cited = {item["source"] for item in made.content["citations"]}

    def stored(count):
        return {"finding": made.id, "statement": approve.shown(made.content["statement"]), "result": made.result or NONE,
                "basis": made.content["basis"], "others": len(cited) - count,
                "sources": [_source_text(view.state, *pair, view.role_only) for pair in supporting[:count]]}

    most = min(SHOWN_SOURCES, len(supporting))
    chosen = _shrunk("confirm", stored, range(most, -1, -1))
    return _case("confirm", chosen, about=(made, supporting[:len(chosen["sources"])]))


def _confirm(view):
    return [_confirm_one(view, made) for made in view.state.findings.values() if made.status == "supported"]


def _confirm_events(_view, case, typed, caller):
    made, supporting = case.about
    if typed["act"] == DISPUTE and typed["words"] is None:
        raise Refusal("act_missing", field="words")
    return [("confirmation", {
        "finding": made.id, "revision": made.revision, "act": typed["act"], "words": typed["words"], "result": made.result,
        "basis": made.content["basis"], "shown": [{"source": source, "nature": nature} for source, nature in supporting],
        "others": case.stored["others"], "prompt": caller.tool_use_id})]


GROUP_KINDS = {"path": "step", "baseline": "baseline"}
GROUP_ABOUT = {"path": "the path's steps", "baseline": "the baseline's figures"}
TOPIC_PATH = "the whole path"


def _groupable(state, made):
    """Whether a finding may be confirmed in a group: supported, not disputed and drawn from no import (RDC-12)."""
    if made.status != "supported" or made.result == "disputed":
        return False
    cited = [item["source"] for item in made.content["citations"]]
    return not any(state.sources.get(source, {}).get("kind") == "imported" for source in cited)


NUMBER = re.compile(r"^[0-9]+(?:[.,][0-9]+)?$")
UNIT = re.compile(r"^[a-z]+(?: [a-z]+)?$")


def _part(made, name):
    return next((part for part in made.content["parts"] if part["name"] == name), None)


def _fixed_part(state, made, name):
    """A step's team or system as a path group shows it: a subject's label the person confirmed, or only its state."""
    part = _part(made, name)
    if part is None:
        return None
    labels = {subject.label_id: subject.label for subject in runstate.live_subjects(state)}
    if part["state"] == "answered" and cleantext.label_id(part["text"] or "") in labels:
        return "%s %s" % (name, labels[cleantext.label_id(part["text"])])
    return "%s %s" % (name, part["state"].replace("_", " "))


def _member_text(state, made):
    """One member of a path or baseline group, from fixed fields only, so that no free-text clause rides along (RDC-12): a
    step's place and confirmed label and its parts' states; a figure's number, a short unit and its mark."""
    objected = sum(record.objected for record in runstate.challenges_of(state, made))
    if made.kind == "step":
        subject = state.subjects.get(made.subject)
        said = [one for one in (_fixed_part(state, made, "team"), _fixed_part(state, made, "system")) if one]
        about = "%s %s" % (made.subject, approve.cut(subject.label, 40) if subject else "")
    else:
        value, unit, mark = (_part(made, name) for name in (kinds.VALUE, kinds.UNIT, kinds.MARK))
        number = value["text"] if value and value["state"] == "answered" and NUMBER.match(value["text"] or "") else None
        said = ["no figure"] if number is None else [" ".join(one for one in (number, (unit or {}).get("text") or "")
                                                             if one and (one == number or UNIT.match(one)))]
        if mark and mark["state"] == "answered" and mark["text"] in kinds.MARKS:
            said.append(mark["text"])
        about = made.key.replace("_", " ")
    return "%s %s: %s (objections %d)" % (made.id, about, ", ".join(said) or (made.result or "none").replace("_", " "),
                                          objected)


def _confirm_groups(view):
    """The path's steps and the baseline's figures, each as one group in as few parts as fit; a group of one is no group.
    A finding a person took out of a group is confirmed alone and the group is made again without it; a group rejected as it
    stood is not offered again until its members change (as a topic group, `topicgroups.groups`)."""
    state, made = view.state, []
    rejected, out = {body["list"] for body in state.group_rejections}, topicgroups.taken_out(state)
    for group, kind in GROUP_KINDS.items():
        members = [one for one in state.findings.values() if one.kind == kind and _groupable(state, one) and one.id not in out]
        if len(members) < 2:
            continue
        sha256 = actparts.list_hash([[one.id, one.revision] for one in members])
        if sha256[:actparts.SHORT_HASH] in rejected:
            continue

        def stored(chosen, part=actparts.LONGEST_PART):
            return {"group": group, "about": GROUP_ABOUT[group], "part": part, "list": sha256[:actparts.SHORT_HASH],
                    "findings": [_member_text(state, one) for one in chosen]}

        groups = actparts.pack(members, lambda chosen: _fits("confirm_group", stored(chosen)))
        made += [_case("confirm_group", stored(chosen, actparts.part_text(part, len(groups))), about=(group, chosen))
                 for part, chosen in enumerate(groups, 1)]
    return made + _topic_groups(state)


def _topic_about(state, subject):
    """What a topic group is about, as its call names it: a subject's ID and label, or the path as a whole."""
    return TOPIC_PATH if subject == subjects.PATH else _subject_text(state, subject)


def _topic_stored(state, subject, chosen):
    return {"group": "topic", "about": _topic_about(state, subject), "part": actparts.part_text(1, 1),
            "list": topicgroups.list_of(chosen), "findings": [topicgroups.member_text(state, one) for one in chosen]}


def _topic_fits(state, subject, chosen):
    """A topic group's call: what the helper composed within `topicgroups.CALL` characters, the person's words apart, and
    the whole call within the act's own cap."""
    stored = _topic_stored(state, subject, chosen)
    composed = callers.act_characters(approve.wire(table()["confirm_group"], _told("confirm_group", stored)))
    return composed <= topicgroups.CALL and _fits("confirm_group", stored)


def _topic_groups(state):
    """Findings of one topic: the path as a whole, then each subject of the confirmed list in its order (RDC-12, v5)."""
    if not state.frozen:
        return []
    return [_case("confirm_group", _topic_stored(state, subject, chosen), about=("topic", chosen))
            for subject in topicgroups.topics(state)
            for chosen in topicgroups.groups(state, subject, lambda chosen, held=subject: _topic_fits(state, held, chosen))]


def _confirm_group_events(_view, case, typed, caller):
    group, chosen = case.about
    made = [("confirmation", {
        "finding": one.id, "revision": one.revision, "act": "confirm", "words": typed["words"], "result": one.result,
        "basis": one.content["basis"], "shown": [], "others": len({item["source"] for item in one.content["citations"]}),
        "prompt": caller.tool_use_id}) for one in chosen]
    return made + [("group_confirmed", {"group": group, "findings": [one.id for one in chosen], "prompt": caller.tool_use_id})]


def _held_against(state, made):
    """The challenges whose position stands against a finding in dispute, as `runstate.positions` counts them."""
    return [record for record in runstate.challenges_of(state, made) if record.objected and (
        record.first_look or (record.rejoin is not None and record.rejoin["act"] == "maintained"))]


def _position(result, text, limit):
    return "%s: %s" % ((result or NONE).replace("_", " "), approve.cut(text, limit))


def _decide(view):
    made = []
    for finding in view.state.findings.values():
        if finding.status != "open_dispute":
            continue
        against = _held_against(view.state, finding)

        def stored(limit):
            return {"finding": finding.id,
                    "author": _position(finding.author_result, finding.content["statement"], limit),
                    "challengers": [_position(record.would_change_to, record.body["text"], limit) for record in against]}

        made.append(_case("decide", _shrunk("decide", stored, range(POSITION_SHOWN, -1, -10)), about=finding))
    return made


def _decide_events(view, case, typed, _caller):
    finding = case.about
    result = None if typed["result"] == NONE else typed["result"]
    if result not in runstate.positions(view.state, finding)[typed["position"]]:
        raise Refusal("not_a_position", finding=finding.id)
    if view.check_decision is not None:
        view.check_decision(finding, result)
    return [("decision", {"finding": finding.id, "revision": finding.revision, "position": typed["position"],
                          "result": result, "words": typed["words"], "decided_by": typed["who"], "date": typed["date"]})]


def _person_done(view):
    stored = dict(runstate.person_counts(view.state))
    try:
        phases.check_person_done(view.flow, view.listed)
    except Refusal as refusal:
        return [Case(_told("person_done", stored), typed_names("person_done"), False, refusal)]
    return [_case("person_done", stored)]


def _person_done_events(_view, case, typed, _caller):
    return [("person_done", dict({name: case.stored[name] for name in ("confirmed", "disputed", "unconfirmed")}, **typed))]


COMPOSED = {
    "consent_record": (_consent, _consent_events), "route_record": (_route_record, _route_events),
    "route_confirm": (_route_confirm, _route_confirm_events), "scope_record": (_scope, _scope_events),
    "sources_describe": (_describe, _describe_events), "import_file": (_imports, _import_events),
    "answers_read_back": (_read_back, _read_back_events),
    "subjects_confirm": (_subjects, _subjects_events), "subject_add_late": (_late, _late_events),
    "dispatch_give_up": (_give_up, _give_up_events),
    "decide": (_decide, _decide_events), "confirm": (_confirm, _confirm_events),
    "confirm_group": (_confirm_groups, _confirm_group_events),
    "person_done": (_person_done, _person_done_events), "owner_accept": (_owners, _owner_events),
    "answer_demonstration": (_demonstrations, _demonstration_events), "settings_set": (_settings, _settings_events),
    "delete_all": (_delete, _no_events), **scanacts.COMPOSED,
}


# what may be sent, and what a call appends


def _allowed(view, tool, setting=None):
    listing = filescan.list_hash(view.items) if tool == "consent_record" and view.items is not None else None
    try:
        phases.tool_allowed(tool, view.flow, view.session, listing, setting)
    except Refusal:
        return False
    return True


def cases(view, tool):
    """The calls of one act that may be sent now, those already recorded among them. A tool out of its stage has none.

    Where a list cannot be composed there is one case with the refusal and nothing to send.
    """
    if tool not in COMPOSED:
        raise Refusal("unknown_tool")
    if tool not in ("delete_all", "settings_set") and not _allowed(view, tool):
        return []
    try:
        return COMPOSED[tool][0](view)
    except Refusal as refusal:
        return [Case({}, (), False, refusal)]


def _is_offered(view, tool):
    if tool == "consent_record":
        return bool(view.state.consents)
    if tool == "route_record":
        route = runstate.route_of(view.state)
        return route is not None and route["approved"] == "yes"
    return tool in OFFERED


def open_acts(view, tool):
    """Every act of one tool not recorded yet, as `approve.Due`."""
    offered = _is_offered(view, tool) if tool != "delete_all" else True
    return [approve.due(table()[tool], case, offered) for case in cases(view, tool) if not case.recorded]


def due(view):
    """Every act that is due, in the order to send them, and then every one that is only offered.

    Until this session's route is confirmed, the route acts alone. Deletion is in no list but its own tool's. Of the answers
    that may be shown to work, the latest few are listed and the rest are in `open_acts`.
    """
    confirmed = not view.flow.past("route") or runstate.route_open(view.state, view.session)
    made = []
    for tool in ORDER if confirmed else ROUTE_ACTS:
        if tool == "route_record" and confirmed and (view.flow.past("route") or not view.state.consents):
            continue
        found = open_acts(view, tool)
        if tool == "answer_demonstration":
            found = [item for item in found if item.arguments["answer"] not in view.state.demonstrations][:OFFERED_ANSWERS]
        if tool == "answers_read_back":
            found = found[:1]
        made += found
    return sorted(made, key=lambda item: item.offered)


def event_for(tool, arguments, view, caller):
    """[(type, body)] of the events this call appends, in order, or a refusal and nothing.

    `caller` is the signed `callers.Caller`: its tool-use ID is the prompt of each confirmation (D-5). `sources_describe`
    appends one event for each file it names, and `delete_all` none.
    """
    if tool not in COMPOSED:
        raise Refusal("unknown_tool")
    case, typed = approve.check(table()[tool], arguments, cases(view, tool), view.guard, view.today)
    made = COMPOSED[tool][1](view, case, typed, caller)
    return [(kind, schema.parse_body(kind, body)) for kind, body in made]
