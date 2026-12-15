"""`folder_list` and `sources_register`: what is in the input folders, and reading what was consented to (design 4.1 to 4.4).

`folder_list` reads each file only to fingerprint it: of what a consent covers, names and sizes; of anything else, only how many files, their formats
and their size together, since a name can say something and none goes to the model before consent (RDC-4); what is refused
and why, by its code; and what the app may have loaded from the project. `sources_register` reads the consented files in order until the call's time is gone and says how many remain; a file
refused is an event with its code and never its content. Of an import only the header is read.
"""

from airpath import acts, personview, saying, starttool, where
from airpath.saying import Section, value, words
from readiness import caps, filescan, gitwhere, runstate
from readiness.refusal import Refusal

AREA_WORDS = {"source": "folder.area_sources", "import": "folder.area_imports"}
# What a person is told of a file that is not read, by its code (screens page, item 5); any other code has `file.other`.
FILE_SENTENCES = dict(
    [(code, "file.format") for code in ("unknown_format", "format_mismatch", "macro_enabled", "no_text")]
    + [(code, "file.secret") for code in ("secret_found", "record_found")]
    + [(code, "file.changed") for code in ("changed_since_consent", "text_changed")]
    + [(code, "file.damaged") for code in ("office_malformed", "archive_malformed", "archive_size_differs", "archive_encrypted",
                                          "archive_damaged", "archive_overlap", "archive_name", "archive_method",
                                          "archive_duplicate_name", "xml_other_encoding", "xml_malformed", "xml_entity",
                                          "xml_doctype", "xml_character", "not_json", "json_not_a_number", "json_duplicate_key")]
    + [(code, "file.too_much") for code in ("file_too_large", "expanded_file_too_large", "expanded_ratio_too_high",
                                           "expanded_too_large_together", "files_too_large_together", "too_much_text",
                                           "too_much_text_together", "too_much_text_to_scan", "page_too_long",
                                           "page_too_many_bytes", "part_too_large", "archive_too_many_entries", "too_many_files",
                                           "xml_tag_too_large", "xml_too_deep", "xml_too_many_attributes",
                                           "xml_too_many_elements", "json_number_too_long", "json_too_deep")]
    + [("not_utf8", "refused.not_utf8")])
OUT_OF_TIME = caps.CAPS["call_seconds"][1]
NOTHING = "none"


# the folders as they are


def folder_list(session, call, given):
    """Both input folders, by name, size and digest; where the report is; what the app may have loaded."""
    texts = session.parts.texts
    place = where.locate(session.layout, session.run.store.number, session.worktree, gitwhere.Budget(session.monotonic))
    sections = [Section(tuple(starttool.where_parts(where.folder_list(texts, place))))]
    covered = _covered(session)
    for scan in session.scan():
        sections += _listed(session, texts, scan, covered)
    sections += [Section(tuple(saying.fixed(texts, "protection.cloud_files"))),
                 Section(tuple(starttool.loaded(texts, session.note_items("folder_list"))))]
    saying.put(call, sections, given["page"])
    return call.result


def _covered(session):
    """The (area, name, digest) of every file the latest complete consent names."""
    state = session.state
    return {(item["area"], item["name"], item["sha256"]) for item in state.consents[-1].files} if state.consents else set()


def _listed(session, texts, scan, covered):
    named = [item for item in scan.items if (item.area, item.name, item.sha256) in covered]
    others = [item for item in scan.items if (item.area, item.name, item.sha256) not in covered]
    area = texts.entry(AREA_WORDS[scan.area]).text
    said = [words(texts.fill("folder.count", area=area, n=len(scan.items)))]
    if scan.leftovers:
        said.append(words(texts.fill("folder.leftovers", n=scan.leftovers)))
    made = [Section(tuple(said))]
    made += [Section((part,)) for part in saying.chunks("files", ["%s | %d bytes" % (item.name, item.size) for item in named])]
    if others:
        made.append(Section((words(texts.fill("folder.not_named", n=len(others), formats=plain_formats(others),
                                              size=sum(item.size for item in others))),)))
    return made + [Section(tuple(_refused(texts, kept(session, body)))) for body in map(filescan.refused_body, scan.refused)]


FORMAT_WORDS = {"xlsx": "Excel", "xls": "Excel", "docx": "Word", "doc": "Word", "csv": "CSV", "txt": "text", "md": "text",
                "pdf": "PDF", "json": "JSON", "pptx": "PowerPoint"}


def plain_formats(items):
    """How many files of each kind, in plain words: one each of Excel and Word, or 2 CSV and 1 text."""
    found = {}
    for item in items:
        word = FORMAT_WORDS.get(filescan.extension(item.name) or "", "other")
        found[word] = found.get(word, 0) + 1
    if all(count == 1 for count in found.values()):
        named = sorted(found)
        return "one" + (" each of " if len(named) > 1 else " ") + (" and ".join(named) if len(named) < 3
                                                                    else ", ".join(named[:-1]) + " and " + named[-1])
    return ", ".join("%d %s" % (count, word) for word, count in sorted(found.items()))


def _refused(texts, body):
    """One file that is not read: what it means in words, its name if it has one (see `kept`), and its code last."""
    code = "refused: %s" % body["code"]
    code += ", rule %s" % body["rule"] if body["rule"] else ""
    code += ", line %d" % body["line"] if body["line"] else ""
    said = [words(texts.fill(FILE_SENTENCES.get(body["code"], "file.other")))]
    return said + ([value("file", body["name"])] if body["name"] else []) + [words("(%s)" % code)]


def kept(session, body):
    """A refused file's body as it may be said and stored: its name only if `session.may_name` passes it, so a file the
    person did not agree to is never named, in a result or in the store (AI-SDLC review 408, M1)."""
    if body["name"] and not session.may_name(body["name"], body["code"]):
        return dict(body, name=None)
    return body


# reading


class Register:
    """One call's reading."""

    def __init__(self, session, call):
        self.session, self.call = session, call
        self.sections, self.old = [], None

    def refuse(self, body):
        """A file that is not read: an event, and a line of the result."""
        body = kept(self.session, body)
        self.session.record("source_refused", body, self.call)
        self.sections.append(Section(tuple(_refused(self.session.parts.texts, body))))

    def unlisted(self):
        """The files the listing itself refuses, each once for each code."""
        # A row 0.1.0 stored with a name is the same file as one now kept with none (AI-SDLC review 410, F2).
        held = [(body["area"], kept(self.session, body)["name"], body["code"]) for _, body in self.session.state.sources_refused]
        for scan in self.session.scan():
            for body in (kept(self.session, made) for made in map(filescan.refused_body, scan.refused)):
                key = (body["area"], body["name"], body["code"])
                if key in held:
                    held.remove(key)
                else:
                    self.refuse(body)

    def files(self):
        """The consented files in order, until the time of the call is gone."""
        for entry in waiting(self.session.state):
            try:
                read = filescan.read_consented(self.session.layout, entry, self.call.budget, self.session.material.cache)
            except Refusal as refusal:
                if refusal.code == OUT_OF_TIME:
                    return
                self.refuse(filescan.refused_body(filescan.refused_entry("source", entry["name"], refusal)))
                continue
            self.take(read)

    def take(self, read):
        """One file read: an event, and what of it was not read."""
        body = filescan.source_body(read, self.session.next_id("source"))
        self.session.record("source", body, self.call)
        if body["old_reader"]:
            self.old = body["reader"]
        texts = self.session.parts.texts
        unread = ", ".join("%s %d" % (item["what"].replace("_", " "), item["count"]) for item in body["unread"])
        said = [words(texts.fill("register.read", id=body["id"], format=body["format"], pages=body["pages"],
                                 unread=unread or NOTHING)), value("file", body["name"])]
        if body["replaced"]:
            said.append(words(texts.fill("register.invisible", n=body["replaced"])))
        self.sections.append(Section(tuple(said)))

    def imports(self):
        """The header of each consented import that is not taken in yet."""
        read = personview.Imports(self.session, self.call.budget)
        for item in personview.consented_imports(self.session.state):
            try:
                size, header = read.header(item)
            except Refusal as refusal:
                if refusal.code == OUT_OF_TIME:
                    return
                self.refuse(filescan.refused_body(filescan.refused_entry("import", item["name"], refusal)))
                continue
            parts = [words("Import, %d bytes, %s, dated %s by its file:" % (size, header.schema, header.date)),
                     value("file", item["name"]), value("plugin", header.plugin)]
            self.sections.append(Section(tuple(parts + ([value("unit", header.unit)] if header.unit else []))))


def waiting(state):
    """The consented source files that are neither read nor refused, in order."""
    wanted = [item for item in state.consents[-1].files if item["area"] == "source"] if state.consents else []
    return [item for item in wanted if not runstate.settled_file(state, item["name"], item["sha256"])]


def sources_register(session, call, _given):
    """Read what was consented to, as far as the call's time goes."""
    work = Register(session, call)
    work.unlisted()
    work.files()
    work.imports()
    left = len(waiting(session.state))
    texts = session.parts.texts
    head = [words(texts.fill("register.remaining", n=left) if left else texts.fill("register.done"))]
    if left:
        head.append(words("Call sources_register again."))
    if work.old is not None:
        head += saying.fixed(session.parts.texts, "reader.old", ("version",), version=work.old)
    sections = [Section(tuple(head))] + work.sections
    if len(saying.put(call, sections, None)) < len(sections):
        call.result.say("Not all fit here: folder_list lists every file the agreement covers, and the report's limits "
                        "each file refused while it was read.")
    return call.result
