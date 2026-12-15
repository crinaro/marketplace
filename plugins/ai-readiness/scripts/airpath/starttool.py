"""`start`: the one call nobody signs, and everything that is said before consent (design 3, 3.1 to 3.4, 4.1, 5.6; RDC-4,
RDC-6, RDC-17, RDC-21; A10, `OWN 2026-11-27 (marketplace-dev's list)`).

It takes nothing. It looks at the host's version and at the project, takes hold of the folder, opens the run or makes the
first, and returns what is said before consent, each in one line and nothing else: where everything is written, with the
full path and, for a linked worktree, its warning; 12.1; RDC-4's statements (the folder read, the provider, no network and
nothing sent to Crinaro, what is looked at outside the folder, the count, formats and size and checking each file); the
project's instruction files and settings by name; an old XML reader; a folder others can open; and RDC-21's start text (the
systems tried, and which protections are weaker on Windows) and RDC-25's instruction to take no lasting grant, which RDC-4
puts on this screen since AI-SDLC's read of 2026-11-30 (crinaro/ai-sdlc PR 201). Every other limit is the report's. A refusal is a result with its own sentence and code; a folder of ours is held all the same, so that it
can be listed and deleted, and nothing is made in any other.
"""

import os

from airpath import fixedtext, host, opening, saying, where
from readiness import folders, gitwhere, portable, projectitems, textread, wrap
from readiness import store as stores
from readiness.refusal import Refusal

# D-12 (the owner, 2026-11-25: "Yes, refuse it"): a project whose own settings could answer the app's prompts is refused, a
# settings file the app loads and the helper cannot read among them, until a test shows that such a hook cannot answer one.
REFUSE_APPROVAL_HOOK = True

NAMES_SHOWN = 60
DIGEST_SHOWN = 12
SYNCED = ("yes", "not_known")
READERS = {portable.LIMITED: "protection.limited", portable.NOT_LIMITED: "protection.not_limited",
           portable.NOT_KNOWN: "protection.not_known"}
# Before consent, after where it is: 12.1, then RDC-4's statements, each one line (A10).
OPENING = ("start.before", "consent.folder", "consent.listing", "limits.data", "consent.outside")
# RDC-21's start text (the systems sentence and the protections weaker on Windows), RDC-17's message in one line (AI-SDLC's
# words, 2026-12-03) and RDC-25's instruction to take no lasting grant: on RDC-4's screen as of a15c2ba0, each one line.
KEPT = ("systems.tried", "start.windows_weaker", "start.not_covered", "consent.prompts")
NEXT = "Next: state."
LOADED, READER_OLD = "start.loaded", "reader.old"


def start(session, call, _given):
    """Open the assessment of this project and say what a person should know of it first; or the refusal, as a result."""
    try:
        folder, is_new = _opened(session)
        saying.add(call.result, said(session, folder, is_new))
        call.result.say(NEXT).text()
    except Refusal as refusal:
        refusal = session.unnamed(refusal)
        session.run = session.material = None
        return refused(session, call, refusal)
    return call.result


# taking hold


def _opened(session):
    """The folder held and a run open, and whether no assessment was here before."""
    first = _before(session)
    if first is not None:
        _hold_ours(session)
        raise first
    is_new = not _there(session)
    return session.open(), is_new


def _before(session):
    """What refuses before anything is made: the host, a hook of the project's that can answer a prompt, and a settings file
    of the project's that could hold one and cannot be read."""
    try:
        host.check(session.host)
        listed = _listed(session) if REFUSE_APPROVAL_HOOK else None
        if listed is not None and listed.permission_request_hook:
            raise Refusal("approval_hook")
        if listed is not None and listed.unparsed():
            raise Refusal("settings_unreadable", name=listed.unparsed()[0])
    except Refusal as refusal:
        return refusal
    return None


def _listed(session):
    project = folders.project_folder(session.environ, session.disk)
    return projectitems.listing(project, None, gitwhere.Budget(session.monotonic))


def _layout(session):
    project = folders.project_folder(session.environ, session.disk)
    return folders.Layout(project, opening.FOLDER_NAME, session.parts.grants.plugin, session.mark, system=session.system,
                          disk=session.disk)


def _hold_ours(session):
    """Take hold of a folder that is ours, whatever else is wrong; where there is none, nothing is made."""
    session.close()
    try:
        if folders.look(_layout(session)).state == "ours":
            session.hold()
    except Refusal:
        session.close()


def _there(session):
    """Whether a run is in the folder already. One that cannot be looked into is not called new."""
    try:
        layout = _layout(session)
        return folders.look(layout).state == "ours" and bool(stores.runs(layout))
    except Refusal as refusal:
        return refusal.code != "missing"


# what is said


def said(session, folder, is_new):
    """Everything `start` returns, in order, as parts: the whole of it until a person has agreed, and afterwards, once a
    session, only what changed (screens page, item 2)."""
    texts, store = session.parts.texts, session.run.store
    origin = store.origin()
    place = where.locate(session.layout, store.number, None, gitwhere.Budget(session.monotonic), True,
                         origin.name if origin.elsewhere else "")
    place = place._replace(is_new=is_new and place.earlier is None)
    build = saying.fixed(texts, "start.build", ("version", "digest"), version=session.parts.version,
                         digest=session.parts.grants_sha256[:DIGEST_SHOWN])
    made = where_parts(where.start(texts, place))
    if session.state.consents:
        return made + _again(session, folder) + build
    made += _disclosure(session, OPENING) + loaded(texts, session.note_items("start")) + _reader(texts)
    if folder.prepared.readers != portable.LIMITED:
        made += saying.fixed(texts, READERS[folder.prepared.readers])
    return made + _disclosure(session, KEPT)


def before_consent(texts):
    """Every fixed text `start` can say before a person has agreed, in the order `said` says them: where's, `OPENING`, what
    the project loads, an old XML reader, that the folder is not limited to you, and `KEPT`. A refusal (`fixedtext.START`) is said
    instead of all of them. The README marks each of its texts from this (review 403); `test_start` holds it to what `start`
    prints."""
    weaker = tuple(text_id for readers, text_id in READERS.items() if readers != portable.LIMITED)
    return where.ids(texts, where.START) + OPENING + (LOADED, READER_OLD) + weaker + KEPT


def _again(session, folder):
    """A later session's start: when it began, and what changed since a person agreed; nothing is said twice."""
    texts, state = session.parts.texts, session.state
    made = saying.fixed(texts, "start.again", ("date",), date=session.run.store.header["created"][:10])
    listing = session.note_items("start")
    changed = listing.digest != state.consents[-1].terms["loaded_sha256"]
    if changed:
        made += saying.fixed(texts, "start.loaded_changed") + loaded(texts, listing)
    weaker = folder.prepared.readers != portable.LIMITED
    if weaker:
        made += _protections(texts, folder)
    recorded = _recorded(session)
    if not (changed or weaker or recorded):
        made += saying.fixed(texts, "start.nothing_changed")
    return made + _reader(texts) + recorded


def where_parts(told):
    """What `where` says, as parts: each sentence whole, then its values."""
    made = []
    for line in told.lines:
        held = {part.name: [saying.value(part.name, part.text)] for part in line.parts if part.kind == where.VALUE}
        text = "".join(saying.PLACE % part.name if part.kind == where.VALUE else part.text for part in line.parts)
        made += saying.sentence(text, held)
    return made


def _disclosure(session, wanted):
    texts = session.parts.texts
    values = {"consent.folder": {
        "name": fixedtext.shown_path(os.path.basename(session.layout.project)),
        "path": fixedtext.shown_path(os.path.join(session.layout.path, folders.SOURCES))}}
    return [part for text_id in wanted for part in saying.fixed(texts, text_id, **values.get(text_id, {}))]


def loaded(texts, listing):
    """What the project loads into the app, by name; past the first of them, how many more."""
    lines, more = listing.shown(NAMES_SHOWN)
    names = [line.text + (", %s" % line.root if line.root != projectitems.PROJECT else "")
             + (" (%s)" % line.state if line.state else "") for line in lines]
    made = saying.fixed(texts, LOADED, count=listing.count(), names=names)
    return made + ([saying.words("And %d more." % more)] if more else [])


def _protections(texts, folder):
    made = saying.fixed(texts, READERS[folder.prepared.readers])
    if not folder.project.owner_checked:
        made += saying.fixed(texts, "protection.owner_unchecked")
    if not folder.project.home_checked:
        made += saying.fixed(texts, "protection.home_unchecked")
    return made


def _reader(texts):
    version = tuple(textread.expat.version_info)
    if version >= textread.READER_FLOOR:
        return []
    return saying.fixed(texts, READER_OLD, ("version",), version=".".join(str(number) for number in version))


def deletion_date(state):
    """The day the assessment was to go by: the person's, or the last report's; None before either."""
    chosen = state.settings.get("deletion_date")
    return chosen or (state.renders[-1]["deletion_date"] if state.renders else None)


def _recorded(session):
    """What the run itself asks to be said again: a folder that is copied elsewhere, and a deletion date gone by."""
    texts, state = session.parts.texts, session.state
    made = []
    if state.consents and state.consents[-1].terms["synced"] in SYNCED:
        made += saying.fixed(texts, "consent.synced")
    date = deletion_date(state)
    if date is not None and date < session.today:
        made += saying.fixed(texts, "delete.date_passed", ("date",), date=date)
    return made


# refusing


def refused(session, call, refusal):
    """The refusal as a result: its own sentence, then its code."""
    code, detail = _named(session, refusal)
    texts = session.parts.texts
    result = wrap.Result(call.result.nonce, wrap.ERROR)
    try:
        saying.add(result, saying.refusal(texts, code, detail))
    except Refusal:
        result = wrap.Result(call.result.nonce, wrap.ERROR).say(texts.fill(fixedtext.OTHER, code=refusal.code))
    return result.say("refused: " + refusal.code)


def _named(session, refusal):
    """Which of `start`'s sentences a refusal has, and what that sentence needs."""
    if refusal.code == "conflict_copy":
        return "store_copy", refusal.detail
    if refusal.code == "version_not_read":
        return "store_newer", {"found": refusal.detail["found"], "known": refusal.detail["read"]}
    if "line" in refusal.detail and session.layout is not None:
        return "store_broken", {"line": refusal.detail["line"],
                                "name": stores.store_name(stores.runs(session.layout)[-1])}
    return refusal.code, refusal.detail
