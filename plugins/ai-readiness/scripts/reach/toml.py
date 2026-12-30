"""A small TOML reader, because a Mac's own Python has none before 3.11 (design 2.5).

It reads what settings files use: tables, arrays of tables, plain, quoted and dotted keys, the four kinds of string,
numbers, dates (kept as text), true and false, arrays and inline tables. At the first thing it cannot read it raises
`NotToml` and gives nothing: carrying on after a bad line would read text inside a long string as settings.
"""

import re

DEPTH = 32
BARE = re.compile(r"[A-Za-z0-9_-]+")
SPACE = re.compile(r"[ \t]*")
BLANK = re.compile(r"(?:[ \t\r\n]|#[^\n]*)*")
END = re.compile(r"[ \t]*(?:#[^\n]*)?(?:\r?\n|\Z)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?:[Tt ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})?)?|\d{2}:\d{2}:\d{2}(?:\.\d+)?")
BASED = re.compile(r"0x[0-9A-Fa-f]+(?:_[0-9A-Fa-f]+)*|0o[0-7]+(?:_[0-7]+)*|0b[01]+(?:_[01]+)*")
NUMBER = re.compile(r"[+-]?(?:inf|nan|(?:0|[1-9]\d*(?:_\d+)*)(\.\d+(?:_\d+)*)?([eE][+-]?\d+(?:_\d+)*)?)")
AFTER = re.compile(r"(?=[ \t\r\n,\]}#]|\Z)")
ESCAPES = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\"}
CONTROL = re.compile("[\x00-\x08\x0a-\x1f\x7f]")
CONTROL_LONG = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)")
FOLDED = re.compile(r"[ \t]*\r?\n[ \t\r\n]*")


class NotToml(Exception):
    """The text is not TOML this reader knows."""


class Table(dict):
    """A table; `closed` once it was written inline, `named` once a header named it, `dotted` when a dotted key made it."""

    closed = named = dotted = False


class Tables(list):
    """An array of tables, which only `[[name]]` adds to."""


class Reader:
    """One text and the place reached in it."""

    def __init__(self, text):
        self.text, self.at = text, 0

    def take(self, pattern):
        """What a pattern matches here, passed over; None when it does not match."""
        found = pattern.match(self.text, self.at)
        if found is None:
            return None
        self.at = found.end()
        return found.group()

    def need(self, mark):
        if not self.text.startswith(mark, self.at):
            raise NotToml(mark)
        self.at += len(mark)

    def key(self):
        """A key's parts, dotted or not."""
        parts = []
        while True:
            self.take(SPACE)
            mark = self.text[self.at:self.at + 1]
            part = self.short(mark) if mark and mark in "\"'" else self.take(BARE)
            if part is None:
                raise NotToml("key")
            parts.append(part)
            self.take(SPACE)
            if self.text[self.at:self.at + 1] != ".":
                return parts
            self.at += 1

    def short(self, mark):
        """A one-line string."""
        self.at += 1
        made = []
        while True:
            char = self.text[self.at:self.at + 1]
            if not char or CONTROL.match(char):
                raise NotToml("string")
            self.at += 1
            if char == mark:
                return "".join(made)
            made.append(self.escape() if char == "\\" and mark == '"' else char)

    def escape(self):
        """What an escape stands for, its backslash already passed."""
        char = self.text[self.at:self.at + 1]
        self.at += 1
        if char in ESCAPES and char:
            return ESCAPES[char]
        size = {"u": 4, "U": 8}.get(char)
        digits = self.text[self.at:self.at + size] if size else ""
        if not size or not re.match(r"[0-9A-Fa-f]{%d}\Z" % size, digits):
            raise NotToml("escape")
        self.at += size
        code = int(digits, 16)
        if code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
            raise NotToml("escape")
        return chr(code)

    def long(self, mark):
        """A string over several lines, between three marks."""
        self.at += 3
        self.take(re.compile(r"\r?\n"))
        made = []
        while True:
            if self.text.startswith(mark * 3, self.at):
                extra = 0
                while extra < 2 and self.text.startswith(mark, self.at + 3 + extra):
                    extra += 1
                self.at += 3 + extra
                return "".join(made) + mark * extra
            char = self.text[self.at:self.at + 1]
            if not char or CONTROL_LONG.match(self.text, self.at):
                raise NotToml("string")
            self.at += 1
            if char == "\\" and mark == '"':
                if self.take(FOLDED) is None:
                    made.append(self.escape())
            elif char != "\r":
                made.append(char)

    def value(self, depth):
        """Any value."""
        if depth > DEPTH:
            raise NotToml("depth")
        char = self.text[self.at:self.at + 1]
        if char and char in "\"'":
            return self.long(char) if self.text.startswith(char * 3, self.at) else self.short(char)
        if char == "[":
            return self.array(depth)
        if char == "{":
            return self.inline(depth)
        for word, meant in (("true", True), ("false", False)):
            if self.text.startswith(word, self.at):
                self.at += len(word)
                return self.ended(meant)
        date = self.take(DATE)
        if date is not None:
            return self.ended(date)
        based = self.take(BASED)
        if based is not None:
            return self.ended(int(based.replace("_", ""), 0))
        found = NUMBER.match(self.text, self.at)
        if found is None or len(found.group()) > 100:
            raise NotToml("value")
        self.at = found.end()
        plain = found.group().replace("_", "")
        whole = found.group(1) is None and found.group(2) is None and plain.lstrip("+-").isdigit()
        return self.ended(int(plain) if whole else float(plain))

    def ended(self, value):
        if AFTER.match(self.text, self.at) is None:
            raise NotToml("value")
        return value

    def array(self, depth):
        self.at += 1
        made = []
        while True:
            self.take(BLANK)
            if self.text.startswith("]", self.at):
                self.at += 1
                return made
            made.append(self.value(depth + 1))
            self.take(BLANK)
            if self.text.startswith(",", self.at):
                self.at += 1
            elif not self.text.startswith("]", self.at):
                raise NotToml("array")

    def inline(self, depth):
        self.at += 1
        made = Table()
        self.take(SPACE)
        if self.text.startswith("}", self.at):
            self.at += 1
        else:
            while True:
                self.pair(made, depth + 1)
                self.take(SPACE)
                if self.text.startswith("}", self.at):
                    self.at += 1
                    break
                self.need(",")
        _close(made)
        return made

    def pair(self, table, depth):
        """`key = value`, put into a table."""
        parts = self.key()
        self.need("=")
        self.take(SPACE)
        value = self.value(depth)
        for part in parts[:-1]:
            fresh = part not in table
            following = table.setdefault(part, Table())
            if fresh:
                following.dotted = True
            if not isinstance(following, Table) or following.closed or not following.dotted:
                raise NotToml("key")
            table = following
        if parts[-1] in table:
            raise NotToml("twice")
        table[parts[-1]] = value


def _close(table):
    """No key may be added to an inline table, nor to one inside it."""
    table.closed = True
    for value in table.values():
        if isinstance(value, Table):
            _close(value)


def _header(top, parts, many):
    """The table a header names, made as needed."""
    table = top
    for part in parts[:-1]:
        table = table.setdefault(part, Table())
        if isinstance(table, Tables):
            table = table[-1]
        if not isinstance(table, Table) or table.closed:
            raise NotToml("header")
    last = parts[-1]
    if many:
        found = table.setdefault(last, Tables())
        if not isinstance(found, Tables):
            raise NotToml("header")
        found.append(Table())
        return found[-1]
    found = table.setdefault(last, Table())
    if not isinstance(found, Table) or found.closed or found.named or found.dotted:
        raise NotToml("header")
    found.named = True
    return found


def parse(data):
    """The settings in a file's bytes, or `NotToml`."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise NotToml("text") from None
    reader, top = Reader(text), Table()
    table = top
    while True:
        reader.take(BLANK)
        if reader.at >= len(text):
            return top
        if text.startswith("[", reader.at):
            many = text.startswith("[[", reader.at)
            reader.at += 2 if many else 1
            parts = reader.key()
            reader.need("]]" if many else "]")
            if len(parts) > DEPTH:
                raise NotToml("depth")
            table = _header(top, parts, many)
        else:
            reader.pair(table, 1)
        if reader.take(END) is None:
            raise NotToml("line")
