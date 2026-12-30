"""Which folders and names a person's own rules keep Claude out of, so the look keeps out of them too (design 2.0).

The vendor's meanings of `Read(...)` and of the sandbox's paths, and where they are not clear this denies more: a pattern
of a kind not known here denies everything below its last plain part. No regular expression is made from a file's text;
a segment is matched one character at a time, so a hostile pattern costs its length times the name's.
"""

from collections import namedtuple

from reach.bounds import fold

MOST_RULES = 1000
MOST_PARTS = 40
LONGEST = 1024
ODD = set("[]{}\\")

Rule = namedtuple("Rule", "base parts source")


def segment(pattern, name):
    """Whether one part of a pattern, with `*` and `?`, matches one name."""
    at = star = mark = 0
    seen = False
    place = 0
    while place < len(name):
        if at < len(pattern) and pattern[at] == "*":
            seen, star, mark = True, at, place
            at += 1
        elif at < len(pattern) and (pattern[at] == "?" or pattern[at] == name[place]):
            at += 1
            place += 1
        elif seen:
            mark += 1
            at, place = star + 1, mark
        else:
            return False
    return all(char == "*" for char in pattern[at:])


def matches(parts, names):
    """Whether a pattern's parts match a path's names, or the names of a folder above it."""
    reached = {0}
    for name in [None] + list(names):
        if name is not None:
            stepped = set()
            for at in reached:
                if at < len(parts):
                    if parts[at] == "**":
                        stepped.add(at)
                    elif segment(parts[at], name):
                        stepped.add(at + 1)
            reached = stepped
        for at in sorted(reached):
            while at < len(parts) and parts[at] == "**":
                at += 1
                reached.add(at)
        if len(parts) in reached:
            return True
        if not reached:
            return False
    return False


def _split(path):
    return [part for part in fold(path).split("/") if part and part != "."]


def _pattern(text):
    """The parts of a pattern: `**` and a last `*` dropped from its end, and cut at the first part of a kind not known."""
    parts = []
    for part in _split(text):
        if ODD & set(part) or part == ".." or len(parts) >= MOST_PARTS:
            break
        parts.append(part)
    while parts and parts[-1] in ("**", "*"):
        parts.pop()
    return parts


class Denied:
    """Every rule that denies a read, from the files that were read."""

    def __init__(self, home, project, resolve=lambda path: path):
        self.home, self.project, self.resolve = home, project, resolve
        self.rules = []
        self.everything = None  # the file whose rule denies every read
        self.outside = None     # the file whose setting blocks reads outside the project

    def _add(self, base, text, source):
        """A rule from a base folder and the pattern below it; its plain leading part is denied where a link leads too."""
        if len(self.rules) >= MOST_RULES:
            self.everything = self.everything or source
            return
        parts = _pattern(text)
        self.rules.append(Rule(_split(base), parts, source))
        plain = 0
        while plain < len(parts) and "*" not in parts[plain] and "?" not in parts[plain]:
            plain += 1
        written = [part for part in text.split("/") if part and part != "."][:plain]
        path = "/" + "/".join([part for part in base.split("/") if part] + written)
        real = self.resolve(path)
        if real != path:
            self.rules.append(Rule(_split(real), parts[plain:], source))

    def read_rule(self, rule, settings_base, source):
        """One entry of `permissions.deny`; anything but a `Read` rule is not ours. `settings_base` is where `/x` starts."""
        if not isinstance(rule, str):
            return
        text = rule.strip()
        if text in ("Read", "Read()", "*"):
            self.everything = self.everything or source
            return
        if not text.startswith("Read("):
            return
        inside = text[5:-1] if text.endswith(")") else text[5:]
        if inside.startswith("!"):
            return
        self._place(inside, {"//": "/", "/": settings_base}, source, anywhere=True)

    def sandbox_path(self, path, settings_base, source):
        """One path the sandbox keeps commands from reading."""
        if isinstance(path, str) and path.strip():
            text = path.strip()
            if text[0] not in "/~":
                text = settings_base.rstrip("/") + "/" + text
            self._place(text, {"//": "/", "/": "/"}, source, anywhere=False)

    def _place(self, text, starts, source, anywhere):
        if len(text) > LONGEST:
            self.everything = self.everything or source
        elif text == "~" or text.startswith("~/"):
            self._add(self.home, text[1:], source)
        elif text.startswith("~"):
            self._add(self.home, "", source)
        elif text.startswith("//"):
            self._add(starts["//"], text, source)
        elif text.startswith("/"):
            self._add(starts["/"], text, source)
        elif anywhere:
            for base in (self.home, self.project):
                self._add(base, "**/" + text, source)

    def source(self, path):
        """The file whose rule denies a path, or None."""
        if self.everything:
            return self.everything
        names = _split(path)
        if self.outside and not (self.project and names[:len(_split(self.project))] == _split(self.project)):
            return self.outside
        for rule in self.rules:
            size = len(rule.base)
            if names[:size] == rule.base and (not rule.parts or matches(rule.parts, names[size:])):
                return rule.source
        return None
