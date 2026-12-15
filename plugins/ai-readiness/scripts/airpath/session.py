"""One running helper process and the order in which it looks at a call (design 5.1 to 5.3; RDC-4, RDC-5, RDC-8, TM-1, TM-2).

`Session.call` is the whole gate: a known tool; its caller (signed, for this call, not used before, holding the tool); the route,
the stage and the condition; for an agent, its token; the arguments; what the folder has to be; and only then the tool. Here a
refusal becomes a recorded event and a wrapped text, and anything unexpected one fixed code, in one place.

A tool is a line of a table the tool modules hold as plain values: (schema, function, description, side). The function takes the
session, the `Call` and the checked arguments, and returns the call's `wrap.Result`. Everything a tool reads or records goes
through the session: the clock, the random source and the disk are given to it.
"""

import hashlib
import json
import os
import re
from collections import namedtuple

from airpath import arguments, fixedtext, material, naming, opening, questions, recording, runplan, scantable, subjects
from readiness import (callers, caps, cleantext, filescan, folders, gitwhere, names, phases, portable, projectitems, rpc, rules,
                       runstate, schema, wrap)
from readiness import store as stores
from readiness.refusal import Refusal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
GRANTS = os.path.join(ROOT, "reference", "grants.json")
MANIFEST = os.path.join(ROOT, ".claude-plugin", "plugin.json")

SETTING_TOOL, SETTING = "settings_set", "setting"
CONSENT_TOOL = "consent_record"
TOKEN = "token"
INTERNAL = "internal_error"
WITHOUT_A_RUN = ("state", "files_list", "delete_all")
PERSON_ACT = "person_act"
ROLE_ONLY = "role_only"
# What a refusal may name is `naming`'s; `test_unnamed_before_consent` checks each code kept is raised with a name.
NAMED_ALWAYS, NOT_NAMED = naming.NAMED_ALWAYS, naming.NOT_NAMED
CHECKS = {
    "folder_list": ("tracked",), CONSENT_TOOL: ("names", "tracked", "items"), "sources_register": ("names",),
    "token_issue": ("names",), "render": ("tracked",), "state": ("items",),
}
SENTENCES = {
    "not_started": "refused.start_first", "route_not_confirmed": "refused.route", "route_not_approved": "refused.route",
    "narrow_the_request": "refused.narrow", "too_much_text": "refused.fewer_files",
    "too_much_text_together": "refused.fewer_files", "not_utf8": "refused.not_utf8",
    "secret_answer": "refused.secret_answer", "role_only_late": "refused.role_only_late",
    "nothing_said": "refused.nothing_said", "route_not_named": "refused.route_not_named",
    "state_instead": "refused.state_instead",
}
# A refusal with no sentence of its own still says, in words, what it means for the person, its code after (screens page,
# item 5). An agent's refusal is for the agent and keeps the code alone.
ACT_CODES = ("act_differs", "act_missing", "act_not_due", "part_recorded", "count_differs", "wrong_type", "act_too_long")
ACT_REFUSAL, CALL_REFUSAL = "refused.act", "refused.call"
LIMITS = {"agent": wrap.AGENT, "coordinator": wrap.COORDINATOR, PERSON_ACT: wrap.COORDINATOR}
RECORDABLE = re.compile(r"[A-Za-z0-9_-]{1,100}\Z")

# A tool's line of the table.
Tool = namedtuple("Tool", "schema function description side")
# What ships and a session reads once: the table of tools as the gate and as the order of work read it, its digest, the
# questions, the fixed sentences, and the plugin's version.
Shipped = namedtuple("Shipped", "grants table grants_sha256 questions texts version")


def shipped(grants=GRANTS, manifest=MANIFEST):
    """The shipped files of this package."""
    with open(grants, "rb") as handle:
        data = handle.read(callers.GRANTS_BYTES + 1)
    with open(manifest, "rb") as handle:
        version = json.loads(handle.read().decode("utf-8"))["version"]
    return Shipped(callers.read_grants(data), callers.strict_json(data, callers.GRANTS_BYTES),
                   hashlib.sha256(data).hexdigest(), questions.shipped(), fixedtext.shipped(), version)


class Call:
    """One call as a tool sees it. `by` is who the events it makes are by; `token` and `dispatch` are an agent's."""

    def __init__(self, tool, side, nonce):
        self.tool = tool
        self.side = side
        self.signed = True
        self.caller = None
        self.by = schema.no_caller("unsigned")
        self.token = None
        self.dispatch = None
        self.budget = None
        self.result = wrap.Result(nonce, LIMITS[side])


class Session:
    """The helper's one session. `tools` are the tables of the tool modules; `lines` says what the writer owes."""

    def __init__(self, environ, parts, tools, now, monotonic, token_bytes, system=None, disk=None, lines=runplan.no_lines):
        self.environ = environ
        self.parts = parts
        self.tools = {name: Tool(*row) for table in tools for name, row in table.items()}
        self.now, self.monotonic, self.token_bytes = now, monotonic, token_bytes
        self.system, self.disk = system, disk
        self.mark = schema.MARK + parts.grants.plugin
        self.rules = runplan.Rules(parts.questions, lines, named=lambda name: parts.texts.fill("interview.named", name=name))
        self.plan = self.rules.plan()
        self.models = runplan.models(parts.grants.agents)
        self.layout = self.lock = self.run = self.checker = self.material = self.opened = None
        self.number, self._numbered, self._calls = 0, None, callers.Calls()
        self.worktree, self.items, self.scans = None, None, None
        self.listed, self.last_calls = {}, {}
        # The account connectors this session sent with `state` (scan_choice), as `scanacts.account` keeps them: None
        # until a list is received, in this process; a restart loses it, and the prompt says so (the 0.1.0 re-test, A).
        self.account = None
        self.host = None
        self.elsewhere = None

    # the folder and the run

    def hold(self):
        """Take hold of the folder and of no run: with its lock and its key, what is there can be listed and deleted."""
        self.close()
        folder = opening.hold(self.environ, self.parts.grants.plugin, self.mark, self.token_bytes, self.system, self.disk,
                              self.monotonic)
        self.layout, self.lock, self.opened = folder.layout, folder.lock, folder
        self.checker = self._checker(())
        self.elsewhere = scantable.elsewhere(self.layout.project, folders.home_folder(self.environ, self.system),
                                             (self.system or portable.here()).name, gitwhere.Budget(self.monotonic))
        return folder

    def open(self):
        """Take hold of the folder, then open its newest run or make the first. A refusal may leave the lock and the key held,
        so that what is there can still be listed and deleted."""
        folder = self.hold()
        if folder.problem is not None:
            raise folder.problem
        self._take(stores.open_latest(self.layout, self.lock, self.now) or self._created())
        if folder.key_state == "replaced":
            self.run.record("key_replaced", {"reason": "not_usable"}, schema.no_caller())
        if folder.prepared.ignore_rewritten:
            self.run.record("ignore_rewritten", {"reason": "missing"}, schema.no_caller())
        return folder

    def close(self):
        """Give the lock back. A session that was never opened has none."""
        if self.lock is not None:
            self.lock.release()
        self.layout = self.lock = self.run = self.checker = self.material = self.opened = None

    def new_run(self, by):
        """The person's act that closes this run and begins the next, with its own key."""
        number = stores.run_id(stores.next_run(self.layout))
        self.run.record("setting", {"name": "new_run", "on": None, "date": None, "run": number}, by)
        made = self._created()
        opening.new_key(self.layout, self.lock, self.token_bytes)
        self._take(made)
        return number

    def _created(self):
        return stores.create(self.layout, self.lock, self.now, self.token_bytes, stores.Facts(
            self.parts.version, self.parts.grants_sha256, self.parts.questions.version, self.parts.questions.hash))

    def _take(self, store):
        self.run = recording.Run(store, self.parts.table, self.plan, self.models, self.now, self.token_bytes)
        self.material = material.Material(self.layout)
        self.checker = self._checker(store.events)
        if self._numbered != store.header["run"]:
            self._numbered, self.number = store.header["run"], max(self.state.sessions, default=0) + 1
            self.listed, self.last_calls, self.account = {}, {}, None

    def _checker(self, events):
        """The check of a caller by this run's key; a call used once in this process or in these events is used."""
        made = callers.Checker(folders.read_key(self.layout), self.parts.grants)
        made.calls = self._calls
        for name in {event["by"]["tool_use_id"] for event in events} - {None}:
            if name not in self._calls:
                self._calls.claim(name)
        return made

    # what a tool asks of it

    @property
    def state(self):
        return self.run.state

    @property
    def flow(self):
        return self.run.flow

    @property
    def role_only(self):
        return bool(self.state.settings.get("role_only"))

    @property
    def route_open(self):
        return runstate.route_open(self.state, self.number)

    @property
    def today(self):
        """The day it is, as text."""
        return self.now().date().isoformat()

    @property
    def case(self):
        """The folder's case of 3.2, by the project folder and the path the hook signed."""
        return gitwhere.case(self.layout.project, self.worktree, gitwhere.Budget(self.monotonic))

    def record(self, kind, body, call):
        """Record one event of a call."""
        return self.run.record(kind, body, call.by)

    def next_id(self, kind):
        """The next ID of a kind, in this run."""
        prefix = cleantext.ID_PREFIXES[kind] + "-"
        taken = [int(name[len(prefix):]) for name in self.state.ids if name.startswith(prefix)]
        return cleantext.make_id(kind, max(taken, default=0) + 1)

    def budget(self):
        """A call's clocks and caps, the text already given to agents counted."""
        text = sum(body["characters"] for body in self.state.sources.values()) if self.run else 0
        text += sum(len(body["text"] or "") for body in self.state.answers.values()) if self.run else 0
        return caps.Budget(self.monotonic, totals={"all_chars": min(text, caps.CAPS["all_chars"][0])})

    def checks_of_text(self):
        """What a free text goes through: clean, worded as it may be, and nothing the detector knows."""
        return material.Checks(material.worded(self.state), material.detector, cleantext.clean)

    def check_texts(self, texts):
        """Refuse any of these (field, text, limit, ours) that may not be stored; a text not given is passed over."""
        rules.check_texts([item for item in texts if item[1] is not None], self.checks_of_text())

    def context(self, cited=(), budget=None):
        """What the script check of a finding is given, with the sources of these IDs."""
        checks = self.checks_of_text()
        return rules.Context(
            kinds=self.rules.kinds(self.state), subjects=subjects.context_subjects(runplan.register(self.state)),
            sources=self.material.sources(self.state, cited, budget or self.budget()), today=self.today,
            wording=checks.wording, detector=checks.detector, filed=runplan.filed(self.state),
            role_only=self.role_only)

    def scan(self):
        """Both input folders as they are now: names, sizes and digests; each file is read only to fingerprint it."""
        budget = self.budget()
        self.scans = [filescan.listing(self.layout, area, budget) for area in filescan.AREAS]
        return self.scans

    def list_sha256(self):
        """The digest of the whole list of files as it is now."""
        return filescan.list_hash([item for scan in self.scan() for item in scan.items])

    def note_items(self, at_call):
        """Look at what the project loads; the first look is an event, and so is every change after it (3)."""
        found = projectitems.listing(self.layout.project, self.worktree, gitwhere.Budget(self.monotonic))
        before = self.run.store.events_by_type("project_items")
        if not before or before[-1]["body"]["list_sha256"] != found.digest:
            self.run.record("project_items", {
                "at_call": at_call, "changed": bool(before), "count": found.count(), "list_sha256": found.digest,
                "items": _items(found)}, schema.no_caller())
        self.items = found
        return found

    def checks(self, tool):
        """What has to hold before a tool acts: the lock at every call, and what 3, 3.1 and 5.2 name for this one."""
        self.lock.check()
        wanted = CHECKS.get(tool, ())
        if "names" in wanted:
            folders.refuse_instruction_names(self.layout)
        if "tracked" in wanted:
            opening.tracked(self.layout.project, gitwhere.Budget(self.monotonic))
        if "items" in wanted and self.run is not None:
            self.note_items(tool)

    def specs(self):
        """The tools as the server lists them."""
        return [rpc.ToolSpec(name, tool.description, tool.schema, self.parts.table["tools"][name]["prompt"])
                for name, tool in self.tools.items()]

    # the gate

    def call(self, name, given, meta=None):
        """The text one call is answered with, whatever becomes of it."""
        nonce = wrap.new_nonce(self.token_bytes)
        tool = self.tools.get(name)
        call = Call(name, tool.side if tool else "coordinator", nonce)
        try:
            return self._answered(tool, call, given, meta)
        except Refusal as refusal:
            return self._refused(call, refusal, nonce)
        except Exception:
            return self._refused(call, Refusal(INTERNAL), nonce)

    def _answered(self, tool, call, given, meta):
        if tool is None:
            raise Refusal("unknown_tool")
        row = self.parts.grants.tool(call.tool)
        call.signed = row.signed
        rest = self._known_caller(call, given, meta) if row.signed else given
        if row.signed and self.run is None and call.tool not in WITHOUT_A_RUN:
            raise Refusal("not_started")
        if self.run is not None and row.signed:
            self._allowed(call, rest)
            if row.token:
                self._with_token(call, rest)
        checked = rest if tool.side == PERSON_ACT else arguments.check(tool.schema, rest)
        if row.signed:
            self.checks(call.tool)
        call.budget = self.budget()
        return tool.function(self, call, checked).text()

    def _known_caller(self, call, given, meta):
        """Who signed this call, once; the arguments without the caller field."""
        if self.checker is None:
            raise Refusal("not_started")
        try:
            caller, rest = self.checker.check(call.tool, given, meta)
        except Refusal as refusal:
            if refusal.code == "not_granted":
                call.by = _by(callers.verify(self.checker.key, call.tool, given, self.parts.grants.agents, meta))
            raise
        call.by = _by(caller)
        call.caller = caller
        if self.run is not None:
            self.run.counters.use(caller.tool_use_id)
        self.worktree = caller.worktree or self.worktree
        return rest

    def _allowed(self, call, rest):
        """The route, the stage and the condition of a tool (5.1, 4.1)."""
        self.run.catch_up()
        listing = None
        if call.tool == CONSENT_TOOL and self.state.consents:
            listing = self.list_sha256()
        setting = rest.get(SETTING) if call.tool == SETTING_TOOL else None
        setting = setting.replace(" ", "_") if isinstance(setting, str) else setting
        try:
            phases.tool_allowed(call.tool, self.flow, self.number, listing, setting)
        except Refusal as refusal:
            if setting == ROLE_ONLY and refusal.code == "stage_over":
                raise Refusal("role_only_late") from None
            raise

    def agreed(self):
        """Whether a person has agreed in this run."""
        return self.run is not None and bool(self.state.consents)

    def agreed_names(self):
        """The shown names of the files the open assessment's latest consent lists."""
        return naming.agreed_names(self.state if self.agreed() else None)

    def may_name(self, name, code=None):
        """Whether a shown name may be said, or stored (`naming.may_name`, on the open assessment's consent)."""
        return naming.may_name(self.state if self.agreed() else None, name, code)

    def unnamed(self, refusal):
        """The refusal as it may be said now: with no name of a file of the person's they have not agreed to."""
        return refusal.withheld(NAMED_ALWAYS, NOT_NAMED, self.may_name)

    def _with_token(self, call, rest):
        """The token of an agent's call: its own, of this phase, of a dispatch that is open."""
        call.token = self.run.check_token(call.caller, rest.get(TOKEN))
        call.dispatch = self.state.dispatches[call.token.dispatch]
        call.by = stores.by_caller(call.caller, call.token.id)
        self.last_calls[call.dispatch.id] = self.run.moment()

    def _refused(self, call, refusal, nonce):
        """A refused call: recorded while there is a run, and said with its code."""
        if self.run is not None and call.signed:
            try:
                self.run.refused(refusal, call.by, call.tool, call.dispatch.id if call.dispatch else None)
            except Refusal as broken:
                refusal = broken
            except Exception:
                refusal = Refusal(INTERNAL)
        refusal = self.unnamed(refusal)
        sentence = SENTENCES.get(refusal.code) or (ACT_REFUSAL if refusal.code in ACT_CODES else None)
        if sentence is None and call.side != "agent" and refusal.code not in (INTERNAL, "forbidden_event"):
            sentence = CALL_REFUSAL
        return wrap.refusal_text(refusal, nonce, self.parts.texts.fill(sentence) if sentence else "")


def _by(caller):
    """Who an event is by. An ID the store could not hold is refused as a caller field of another form."""
    for value in (caller.tool_use_id, caller.agent_id):
        if value is not None and not RECORDABLE.match(value):
            raise Refusal("caller_form")
    return stores.by_caller(caller)


def _items(found):
    """The names of a listing as an event holds them; one that cannot be stored is left out and stays counted."""
    made = []
    for line in found.lines():
        text = names.nfc(line.text + (" (%s)" % line.state if line.state else ""))
        try:
            made.append({"root": line.root, "name": cleantext.clean(text, schema.WORDS.limit)})
        except Refusal:
            continue
    return made[:schema.EVENTS["project_items"].fields["items"].most]
