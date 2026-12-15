"""The one source of every fixed sentence this plugin shows (design 9.2; RDC-3, RDC-16, RDC-24, RDC-26, TM-9).

The sentences live in `reference/fixedtext.json`, each once, with where it is shown and whether it was given to us as written
or is our draft. `load` reads them strictly. A `<name>` in a text is filled here, all of them and nothing else, with values
that are numbers or clean one-line text; `fill_html` escapes the text and every value. A link whose address is not known is
left out, never shown empty.

What the helper opens, reads, counts, keeps or names is said once, in clauses (AI-SDLC review 419): a text shown only as a
`clause`, its id under `reads.`, is one clause of the statement, and any text says it by `{{its id}}`, which `load` puts in
its place, with a capital where a sentence begins. Every clause is in the statement (`reads.*`, `consent.outside`); a clause
holds no other clause and no `<name>`.
"""

import html
import json
import os
import re
import unicodedata
from typing import Dict, NamedTuple, Optional, Tuple

from readiness import names
from readiness.refusal import Refusal

SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "reference", "fixedtext.json")
SCHEMA = 1
AS_GIVEN, OURS = "as_given", "ours_draft"
PLACES = ("skill", "start", "folder_list", "consent", "state", "interview", "findings", "render", "refusal", "delete", "readme",
          "report.title",
          "report.page_one", "report.alone", "report.quick", "report.reach", "report.path", "report.gap", "report.funding", "report.limits", "report.method", "report.closing",
          "evidence", "clause")
TEXT_FIELDS = ("id", "source", "given", "shown", "text")
LINK_FIELDS = ("id", "url", "given", "label", "beside", "needs_map")
ID = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+$")
LINK_ID = re.compile(r"^[a-z][a-z_]*$")
ADDRESS = re.compile(r"^(?:https://[a-z0-9.-]+/[A-Za-z0-9/._-]*|mailto:[a-z0-9.+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+)$")
PLACEHOLDER = re.compile(r"<([a-z_]+)>")
CLAUSE = "clause"
REFERENCE = re.compile(r"\{\{([a-z0-9_.]+)\}\}")
STATEMENT = ("reads.", "consent.outside")
VALUE_LENGTH = 4000

START = "refused.start."
OTHER = "refused.start.other"
DISCLOSURE = ("consent.folder", "consent.listing", "limits.data", "consent.outside", "systems.tried", "start.windows_weaker",
              "start.not_covered", "consent.prompts")


class Text(NamedTuple):
    id: str
    source: str
    given: Optional[str]
    shown: Tuple[str, ...]
    text: str

    @property
    def placeholders(self):
        return tuple(dict.fromkeys(PLACEHOLDER.findall(self.text)))


class Link(NamedTuple):
    id: str
    url: str
    label: str
    beside: Optional[str]


def _invalid(why, text_id=""):
    return Refusal("fixedtext_invalid", why=why, text=text_id)


def _once(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _invalid("a key twice")
    return found


def load(data):
    """The fixed texts of these bytes, or a refusal."""
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_once)
    except (UnicodeDecodeError, ValueError):
        raise _invalid("not JSON") from None
    if not isinstance(raw, dict) or sorted(raw) != ["links", "schema", "texts"] or raw["schema"] != SCHEMA:
        raise _invalid("keys of the file")
    if not isinstance(raw["texts"], list) or not isinstance(raw["links"], list):
        raise _invalid("keys of the file")
    texts = [_text(item) for item in raw["texts"]]
    for values in ([t.id for t in texts], [t.given for t in texts if t.given], [_bare(t.text) for t in texts]):
        if len(set(values)) != len(values):
            raise _invalid("an id, a given sentence or a text twice")
    found = _composed({text.id: text for text in texts})
    if START + "other" not in found:
        raise _invalid("no text for another refusal")
    for item in raw["links"]:
        _check_link(item, found)
    if len({item["id"] for item in raw["links"]}) != len(raw["links"]):
        raise _invalid("a link twice")
    return FixedTexts(found, tuple(raw["links"]))


def _composed(found):
    """Every text with its clauses in place; a clause outside the statement, unused by it, or holding a clause refuses."""
    clauses = {i: t.text for i, t in found.items() if t.shown == (CLAUSE,)}
    for text_id, text in found.items():
        if CLAUSE in text.shown and (text.shown != (CLAUSE,) or not text_id.startswith("reads.")):
            raise _invalid("a clause shown elsewhere, or not of the statement", text_id)
        if text_id in clauses and (REFERENCE.search(text.text) or text.placeholders):
            raise _invalid("a clause holding a clause or a value", text_id)
        if any(name not in clauses for name in REFERENCE.findall(text.text)):
            raise _invalid("a clause that is not there", text_id)
    used = {name for text_id, text in found.items() if text_id.startswith(STATEMENT) and text_id not in clauses
            for name in REFERENCE.findall(text.text)}
    if set(clauses) - used:
        raise _invalid("a clause the statement does not hold", sorted(set(clauses) - used)[0])
    return {text_id: text._replace(text=_expanded(text.text, clauses)) for text_id, text in found.items()}


def _expanded(text, clauses):
    def put(match):
        clause = clauses[match.group(1)]
        before = text[:match.start()].rstrip()
        starts = not before or before.endswith((".", "!", "?"))
        return clause[:1].upper() + clause[1:] if starts else clause
    return REFERENCE.sub(put, text)


def shipped(path=SHIPPED):
    """The fixed texts in the package."""
    with open(path, "rb") as handle:
        return load(handle.read())


def _text(item):
    if not isinstance(item, dict) or sorted(item) != sorted(TEXT_FIELDS):
        raise _invalid("fields of a text")
    if not all(isinstance(item[name], str) for name in ("id", "source", "text")) or not isinstance(item["shown"], list):
        raise _invalid("a field's type")
    text_id, text = item["id"], item["text"]
    if not ID.match(text_id) or item["source"] not in (AS_GIVEN, OURS):
        raise _invalid("an id or a source")
    if (item["given"] is None) != (item["source"] == OURS) or not isinstance(item["given"], (str, type(None))):
        raise _invalid("given", text_id)
    if not item["shown"] or any(place not in PLACES for place in item["shown"]):
        raise _invalid("where shown", text_id)
    if not text or text != text.strip() or not _is_clean(text) or PLACEHOLDER.sub("", text).count("<"):
        raise _invalid("the text", text_id)
    return Text(text_id, item["source"], item["given"], tuple(item["shown"]), text)


def _check_link(item, texts):
    if not isinstance(item, dict) or sorted(item) != sorted(LINK_FIELDS) or type(item["needs_map"]) is not bool:
        raise _invalid("fields of a link")
    if not isinstance(item["id"], str) or not LINK_ID.match(item["id"]):
        raise _invalid("a link's id")
    if item["url"] is not None and not (isinstance(item["url"], str) and ADDRESS.match(item["url"])):
        raise _invalid("a link's address", item["id"])
    if item["label"] not in texts or (item["beside"] is not None and item["beside"] not in texts):
        raise _invalid("a link's words", item["id"])


def _bare(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def _is_clean(text):
    return (text == unicodedata.normalize("NFC", text)
            and not any(unicodedata.category(char) in names.REFUSED_CATEGORIES for char in text))


def shown_path(path):
    """A folder's path as a value: NFC, every character that could not be shown a question mark."""
    text = unicodedata.normalize("NFC", path)
    return "".join("?" if unicodedata.category(char) in names.REFUSED_CATEGORIES else char for char in text)


class FixedTexts:
    """The texts by id, and the links."""

    def __init__(self, texts: Dict[str, Text], links):
        self._texts = texts
        self._links = links

    def entry(self, text_id):
        """The whole entry, or a refusal."""
        if text_id not in self._texts:
            raise Refusal("fixedtext_unknown")
        return self._texts[text_id]

    def ids(self, place=None):
        """The ids, or those shown in one place, in the file's order."""
        return tuple(i for i, text in self._texts.items() if place is None or place in text.shown)

    def drafts(self):
        """The ids of what we drafted and somebody must approve."""
        return tuple(i for i, text in self._texts.items() if text.source == OURS)

    def given(self):
        """{the document's id for it: our id} of every sentence given as written."""
        return {text.given: text.id for text in self._texts.values() if text.given}

    def fill(self, text_id, **values):
        """The text, with every placeholder filled. A missing, unknown or unclean value refuses."""
        return self._filled(text_id, values, lambda part: part)

    def fill_html(self, text_id, **values):
        """The same, escaped for HTML: the text and each value."""
        return self._filled(text_id, values, lambda part: html.escape(part, quote=True))

    def _filled(self, text_id, values, escape):
        entry = self.entry(text_id)
        if set(values) != set(entry.placeholders):
            raise Refusal("fixedtext_placeholders", text=text_id)
        parts = PLACEHOLDER.split(entry.text)
        return "".join(escape(_value(dated(part, values[part]), text_id) if at % 2 else part) for at, part in enumerate(parts))

    def refusal(self, code, detail=None):
        """`start`'s sentence for a refusal code. Without a sentence, or a detail that one needs, the code itself is said."""
        text_id = START + code
        if text_id not in self._texts or text_id == OTHER:
            return self.fill(OTHER, code=code)
        given = detail or {}
        wanted = self._texts[text_id].placeholders
        if any(given.get(name, "") == "" for name in wanted):
            return self.fill(OTHER, code=code)
        return self.fill(text_id, **{name: given[name] for name in wanted})

    def disclosure(self, path, name):
        """What a person is shown before agreeing to anything, in order: design 4.1's list. The folder's case, what the project
        had loaded and `limits` are the caller's to add. `path` is the folder of sources, `name` the project folder's."""
        values = {"consent.folder": {"path": shown_path(path), "name": shown_path(name)}}
        return [self.fill(text_id, **values.get(text_id, {})) for text_id in DISCLOSURE]

    def results(self):
        """The seven result words, in order."""
        return self._series("result.")

    def approaches(self):
        """The five ways to close a gap, in their fixed order."""
        return self._series("approach.")

    def limits(self):
        """What the limits of the tools do not cover, in order (design 5.6)."""
        return self._series("uncovered.")

    def not_reached(self):
        """What deleting does not reach, in order."""
        return self._series("delete.not_reached.")

    def _series(self, prefix):
        return tuple(text.text for text in self._texts.values() if text.id.startswith(prefix))

    def links(self, shared_map=None):
        """The closing links that may be shown, in order: those with an address, and with a map where one is needed.

        `shared_map` is the pair of texts (what it covers, what it leaves out) supplied for this release, or None.
        """
        shown = []
        for item in self._links:
            if item["url"] is None or (item["needs_map"] and shared_map is None):
                continue
            values = dict(zip(("covers", "leaves_out"), shared_map)) if item["needs_map"] else {}
            beside = self.fill(item["beside"], **values) if item["beside"] else None
            shown.append(Link(item["id"], item["url"], self.fill(item["label"]), beside))
        return shown

    def link_given(self):
        """{the document's id for it: address} of every link given as written."""
        return {item["given"]: item["url"] for item in self._links if item["given"]}


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ISO_DAY = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def dated(name, value):
    """A day as a person reads it, 24 Nov 2026, where a sentence's place for it is named `date`; the store keeps its own."""
    found = ISO_DAY.match(value) if name == "date" and isinstance(value, str) else None
    if found is None or not 1 <= int(found.group(2)) <= 12:
        return value
    return "%d %s %s" % (int(found.group(3)), MONTHS[int(found.group(2)) - 1], found.group(1))


def _value(value, text_id):
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if not isinstance(value, str) or not value or len(value) > VALUE_LENGTH or not _is_clean(value):
        raise Refusal("fixedtext_value", text=text_id)
    return value
