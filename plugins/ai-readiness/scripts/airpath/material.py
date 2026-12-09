"""The texts a run's agents read and its rules look a quote up in: files, imported records and answers (design 4.2, 5.3, 7.2, 7.5).

A file is opened again and hashed at every page; what was parsed is kept in memory by digest. An imported record is read out
of its own file again, whose digest is the consented one, and has to be the text it was when it was taken in. An answer is a
source whose text the store holds; one that has no words of its own reads as its state. Nothing is written here, and a name
found in a source is never opened.
"""

from collections import namedtuple

from airpath import wording
from readiness import citations, detect, filescan, importing, runstate
from readiness.refusal import Refusal

STATE_WORDS = {
    "nobody": "Answered: nobody.", "not_known": "Answered: not known.", "nothing": "Answered: nothing.",
    "not_done": "Answered: not done.", "declined": "The question was declined.",
}
IMPORT_AREA = "import"

# What a text any caller writes goes through, as `rules.check_texts` asks for it.
Checks = namedtuple("Checks", "wording detector clean")


def detector(text):
    """The rule of the first thing the detector knows in a text, or None."""
    for hit in detect.scan(text) + detect.scan_table(text):
        return hit.rule
    return None


def exempt(state):
    """Every label and file name of a run: a system may be called anything."""
    return [made.label for made in state.subjects.values()] + [made["name"] for made in state.sources.values()]


def worded(state):
    """`wording(text)`: the term a finding's text breaks, or None. Labels and file names are not looked into."""
    names = exempt(state)

    def wrong(text):
        found = wording.find(text, wording.FINDING, names, names)
        return found[0] if found else None

    return wrong


def answer_text(body):
    """The words of an answer as a source."""
    return STATE_WORDS[body["state"]] if body["text"] is None else body["text"]


def kind_of(state, source):
    """What an ID is the ID of: a file, an imported record or an answer; or a refusal."""
    if source in state.answers:
        return citations.ANSWER
    if source not in state.sources:
        raise Refusal("unknown_source")
    return state.sources[source]["kind"]


class Material:
    """The sources of one folder, read by one process."""

    def __init__(self, layout):
        self.layout = layout
        self.cache = filescan.PageCache()
        self._imports = {}

    def page(self, state, source, number, budget):
        """(the text, how many pages): one fixed page of a source."""
        if kind_of(state, source) == citations.FILE:
            body = state.sources[source]
            found = filescan.page(self.layout, _entry(filescan.SOURCE_AREA, body), number, self.cache, budget,
                                  text_sha256=body["text_sha256"])
            return found.text, found.of
        pages = self.pages(state, source, budget)
        if not 1 <= number <= len(pages):
            raise Refusal("no_such_page", pages=len(pages))
        return pages[number - 1], len(pages)

    def pages(self, state, source, budget):
        """Every page of a source, in order."""
        kind = kind_of(state, source)
        if kind == citations.ANSWER:
            return citations.page_texts(answer_text(state.answers[source]))
        body = state.sources[source]
        if kind == citations.IMPORTED:
            return citations.page_texts(self._record(state, body, budget))
        self.page(state, source, 1, budget)
        return list(self.cache.get((body["sha256"], filescan.extension(body["name"]))).pages)

    def source(self, state, source, budget):
        """A source as a rule sees it."""
        said = runstate.nature(state, source) or {"nature": None, "date": None}
        return citations.Source(source, kind_of(state, source), said["nature"], said["date"],
                                tuple(self.pages(state, source, budget)))

    def sources(self, state, names, budget):
        """The sources of these IDs, by ID; one that is not there is left for the rule to refuse."""
        return {name: self.source(state, name, budget) for name in dict.fromkeys(names)
                if name in state.sources or name in state.answers}

    def span(self, state, cited, budget):
        """The words a stored citation points at, read again."""
        return citations.check_span(cited, self.pages(state, cited["source"], budget))

    def _record(self, state, body, budget):
        """The text of one imported record, out of its file as it was consented to."""
        taken = state.imports[body["import_id"]]
        data = filescan.copy_consented(self.layout, _entry(IMPORT_AREA, taken), budget)
        if taken["id"] not in self._imports:
            found = importing.read(data, self.layout.plugin_id, taken["date"], taken["same_organization"], detector)
            self._imports[taken["id"]] = {record.number: record.text for record in found.records}
        text = self._imports[taken["id"]].get(body["record"])
        if text is None or citations.digest(text) != body["text_sha256"]:
            raise Refusal("text_changed")
        return text


def _entry(area, body):
    return {"area": area, "name": body["name"], "size": body["size"], "sha256": body["sha256"]}
