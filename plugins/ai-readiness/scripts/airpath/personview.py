"""What a person's act is composed from, in one running session (design 5.4; RDC-12, RDC-25).

`view` gathers it for `acts`: the run, the folder, the list of files as it is at this moment, what the app had loaded, the
consented imports by their headers, how many files deletion would take. `Imports` reads a consented import once for one call,
so that the records recorded are those of the file the prompt was about.
"""

from airpath import acts, quickrun, runplan, scantable, where
from readiness import configscan, filescan, folders, gitwhere, importing, portable, purge, rules, runstate
from readiness import store as stores
from readiness.refusal import Refusal

IMPORT_AREA = "import"


def consented_imports(state):
    """The consented imports that are neither taken in nor refused since: [{area, name, size, sha256}]."""
    taken = {(made["name"], made["sha256"]) for made in state.imports.values()}
    wanted = [item for item in state.consents[-1].files if item["area"] == IMPORT_AREA] if state.consents else []
    return [item for item in wanted if (item["name"], item["sha256"]) not in taken and not _refused_since(state, item)]


def _refused_since(state, item):
    since = runstate.consented(state, IMPORT_AREA, item["name"], item["sha256"]) or 0
    return any(seq > since and body["area"] == IMPORT_AREA and body["name"] == item["name"]
               for seq, body in state.sources_refused)


class Imports:
    """The imports of one folder, each read once."""

    def __init__(self, session, budget):
        self.session = session
        self.budget = budget
        self.read = {}

    def header(self, item):
        """(size, header): what a consented import claims of itself."""
        data = filescan.copy_consented(self.session.layout, item, self.budget)
        return item["size"], importing.read_header(data, self.session.parts.grants.plugin, self.session.today)

    def headers(self):
        """{name: (size, header)} of those that can be read now."""
        made = {}
        for item in consented_imports(self.session.state):
            try:
                made[item["name"]] = self.header(item)
            except Refusal:
                continue
        return made

    def take(self, name, same_organization):
        """(ID, imported): the whole of one, for the person's act."""
        item = [held for held in consented_imports(self.session.state) if held["name"] == name][0]
        data = filescan.copy_consented(self.session.layout, item, self.budget)
        found = importing.read(data, self.session.parts.grants.plugin, self.session.today, same_organization,
                               self.session.checks_of_text().detector)
        self.read[name] = found
        return self.session.next_id("import"), found


def files_to_delete(session):
    """How many files of ours deletion would take."""
    return len(purge.files_list(session.layout).ours)


def current_items(session):
    """The files of both input folders as they are now, or the refusal to list them."""
    return [item for scan in session.scan() for item in scan.items]


def scan_of(session):
    """The reader of how Claude Code is set up, as this session may run it (claude-setup design §3): the home folder the
    environment named before it was emptied, this project's folder, the keys this project may have in the account file (the
    host's project variable, the resolved folder, and the worktree the hook signed), and whether the configuration folder was
    moved, by the variable's presence only. Where the local settings file is kept was found at start (`session.elsewhere`), so
    the act opens nothing but the five files."""
    project = session.layout.project
    keys = tuple(dict.fromkeys(key for key in (session.environ.get(folders.PROJECT_VARIABLE), project, session.worktree)
                               if key))
    home = folders.home_folder(session.environ, session.system)
    moved = bool(session.environ.get(scantable.MOVED))
    return lambda: configscan.scan(scantable.table(), home, project, keys, moved, disk=session.disk, system=session.system,
                                   elsewhere=(scantable.LOCAL_SETTINGS,) if session.elsewhere is None else session.elsewhere)


def view(session, call, imports=None, items=None):
    """An `acts.View` of this moment. Without a run there is only deletion."""
    project, files = stores.project_record(session.layout)["name"], files_to_delete(session)
    if session.run is None:
        return acts.View(None, project=project, files=files, today=session.today)
    store, case, origin = session.run.store, session.case, session.run.store.origin()

    def question_text(key):
        found = session.rules.question(session.state, key)
        return key if found is None else found.asked

    def check_decision(finding, result):
        if result is None and finding.author_result is None:
            return
        cited = [held["source"] for held in finding.content["citations"]]
        rules.check_decided(runplan.body_of(finding), result, session.context(cited, call.budget))

    return acts.View(
        session.checks_of_text(), flow=session.flow, held_back=held_back(session), session=session.number, today=session.today, now=session.run.moment(),
        project=project, case=case, case_words=where.label(session.parts.texts, case),
        made_in=origin.name if origin.elsewhere else None, host=session.host, run_date=store.header["created"][:10],
        next_run=stores.run_id(stores.next_run(session.layout)), items=items, loaded=session.items, files=files,
        import_headers=imports.headers() if imports else {}, read_import=imports.take if imports else None,
        question_text=question_text, check_decision=check_decision, listed=session.listed, last_calls=session.last_calls,
        scan=scan_of(session), scan_moved=bool(session.environ.get(scantable.MOVED)), texts=session.parts.texts,
        continuing=quickrun.refusal(session), account=session.account)


def held_back(session):
    """The answers not read back now (RDC-7): those of the topic still being asked, and those a correction replaced."""
    if session.run is None:
        return frozenset()
    state = session.state
    found = (session.rules.exchange(state, session.flow.phase)
             if session.flow.phase in ("interview_1", "interview_2") else None)
    if found is not None and runstate.quick(state):  # AIR-14: one read-back topic, once the path is over
        return frozenset(state.answers)
    now = None if found is None else found.kind
    asked = {name for name, held in state.answers.items() if now is not None and session.rules.topic(state, held) == now}
    return frozenset(asked | runplan.superseded(state))