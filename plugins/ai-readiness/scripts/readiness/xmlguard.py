"""What must be true of an XML part before a parser exists, and the only parser there is (design 4.3 item 2; T8, T10).

`checked` refuses a part on its bytes and text. `parse` then feeds expat 64 KB at a time with the caps and the clock read
between pieces. expat does no namespace work; prefixes are resolved here, against the few namespaces the caller names. The
doctype and entity handlers also refuse, as a second control.
"""

import re
from xml.parsers import expat

from readiness.refusal import Refusal

PIECE = 64 * 1024
OTHER_MARKS = (b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff")
OTHER_STARTS = (b"<\x00", b"\x00<", b"\x00\x00\x00<")
DECLARATION = re.compile(r"<\?xml[ \t\r\n]([^?>]{0,400})\?>")
ENCODING = re.compile(r"""encoding[ \t\r\n]{0,40}=[ \t\r\n]{0,40}["']([^"']{0,60})["']""")
DOCTYPE = re.compile(r"<!DOCTYPE", re.IGNORECASE)
ENTITY = re.compile(r"<!ENTITY", re.IGNORECASE)
FORBIDDEN = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")
TAG = re.compile(rb"""<[^<>"']*(?:"[^<"]*"[^<>"']*|'[^<']*'[^<>"']*)*>""")
SPANS = ((b"<!--", b"-->"), (b"<?", b"?>"))


def checked(data, budget):
    """The part as UTF-8 bytes with no mark, or a refusal. No parser is made here."""
    budget.tick()
    if data.startswith(OTHER_MARKS) or data.startswith(OTHER_STARTS):
        raise Refusal("xml_other_encoding")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise Refusal("xml_not_utf8") from None
    if text.startswith("﻿"):
        text = text[1:]
    _check_declaration(text)
    if DOCTYPE.search(text):
        raise Refusal("xml_doctype")
    if ENTITY.search(text):
        raise Refusal("xml_entity")
    if FORBIDDEN.search(text):
        raise Refusal("xml_character")
    encoded = text.encode("utf-8")
    budget.tick()
    _check_tags(encoded, budget)
    return encoded


def _check_declaration(text):
    if not text.startswith("<?xml") or text[5:6] not in (" ", "\t", "\r", "\n"):
        return
    declared = DECLARATION.match(text)
    if not declared:
        raise Refusal("xml_malformed")
    named = ENCODING.search(declared.group(1))
    if named and named.group(1).lower() != "utf-8":
        raise Refusal("xml_other_encoding")


def _check_tags(data, budget):
    """Refuse a tag, comment or instruction above the cap: an old parser reads one again with every piece."""
    most = budget.limits["xml_tag_bytes"]
    for found in re.finditer(b"<[^<]{%d}" % most, data):
        at = found.start()
        if data.startswith((b"<!--", b"<?", b"<![CDATA["), at):
            continue
        if not TAG.match(data, at, at + most):
            budget.check("xml_tag_bytes", most + 1)
    for opening, closing in SPANS:
        at, seen = data.find(opening), 0
        while at >= 0:
            end = data.find(closing, at + len(opening), at + most)
            if end < 0:
                budget.check("xml_tag_bytes", most + 1)
            at = data.find(opening, end + len(closing))
            seen += 1
            if seen % 10000 == 0:
                budget.tick()


class Names:
    """Prefixes resolved against the namespaces the caller knows; anything else becomes `?:name`."""

    def __init__(self, namespaces):
        self._known = namespaces
        self._scope = {"xml": "xml"}
        self._cache = {}
        self._saved = []

    def enter(self, depth, attributes):
        """Take the declarations of one start tag, and give back its other attributes by resolved name."""
        declared = {name[6:]: self._known.get(value, "?") for name, value in attributes.items()
                    if name == "xmlns" or name.startswith("xmlns:")}
        if declared:
            self._saved.append((depth, self._scope, self._cache))
            self._scope = dict(self._scope, **declared)
            self._cache = {}
        return {self.attribute(name): value for name, value in attributes.items()
                if name != "xmlns" and not name.startswith("xmlns:")}

    def leave(self, depth):
        """Forget the declarations of the element that ends at this depth."""
        if self._saved and self._saved[-1][0] == depth:
            _, self._scope, self._cache = self._saved.pop()

    def element(self, name):
        """The resolved name of an element."""
        known = self._cache.get(name)
        if known is None:
            prefix, colon, local = name.partition(":")
            known = self._scope.get(prefix if colon else "", "?") + ":" + (local if colon else name)
            self._cache[name] = known
        return known

    def attribute(self, name):
        """The resolved name of an attribute; one with no prefix keeps its own name."""
        return self.element(name) if ":" in name else name


class _Driver:
    """The parser's handlers: depth, element and attribute caps, then the caller's handler."""

    def __init__(self, handler, budget, namespaces):
        self.handler = handler
        self.budget = budget
        self.names = Names(namespaces)
        self.depth = 0
        self.elements = 0

    def start(self, name, attributes):
        self.depth += 1
        self.elements += 1
        self.budget.check("xml_depth", self.depth)
        self.budget.check("xml_elements", self.elements)
        self.budget.check("xml_attributes", len(attributes))
        resolved = self.names.enter(self.depth, attributes)
        self.handler.start(self.names.element(name), resolved)

    def end(self, name):
        self.handler.end(self.names.element(name))
        self.names.leave(self.depth)
        self.depth -= 1

    def text(self, data):
        self.handler.text(data)


def _doctype(*_):
    raise Refusal("xml_doctype")


def _entity(*_):
    raise Refusal("xml_entity")


def new_parser(handler, budget, namespaces):
    """The one place a parser is made: no namespace separator, no external reference, both kinds of declaration refused."""
    driver = _Driver(handler, budget, namespaces)
    parser = expat.ParserCreate("utf-8")
    parser.buffer_text = True
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartElementHandler = driver.start
    parser.EndElementHandler = driver.end
    parser.CharacterDataHandler = driver.text
    parser.StartDoctypeDeclHandler = _doctype
    parser.EntityDeclHandler = _entity
    parser.UnparsedEntityDeclHandler = _entity
    parser.NotationDeclHandler = _entity
    parser.ExternalEntityRefHandler = _entity
    parser.SkippedEntityHandler = _entity
    return parser


def feed(parser, data, budget):
    """Feed checked bytes in pieces, the clock read before each."""
    try:
        for at in range(0, len(data), PIECE):
            budget.tick()
            parser.Parse(data[at:at + PIECE], False)
        budget.tick()
        parser.Parse(b"", True)
    except (expat.ExpatError, RecursionError, UnicodeError, ValueError, MemoryError):
        raise Refusal("xml_malformed") from None


def parse(data, handler, budget, namespaces):
    """Check a part, then read it: `handler.start(name, attributes)`, `handler.end(name)`, `handler.text(data)`."""
    clean = checked(data, budget)
    feed(new_parser(handler, budget, namespaces), clean, budget)
