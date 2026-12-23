r"""Reading Playwright MCP's snapshots: the ref map a click is judged against (design-jobsearch-harness-neutral.md section 4.5;
criterion B5b of group jobsearch-0.103.0).

THE FORMAT (MEASURED against the real package, `@playwright/mcp` 0.0.87, headless, synthetic 127.0.0.1 page, scratch install,
2026-12-20, `--snapshot-mode full --output-dir <lane folder>`; the literal replies are in `tests/browser_server/test_snapshot.py`):

  `browser_navigate`, `browser_click`, `browser_hover`, `browser_wait_for`, `browser_navigate_back`  answer with
        `### Page` / `- Page URL: <url>` / `### Snapshot rN` / `- [Snapshot](<path>)` (and, after an action, a diff of what changed).
        The snapshot itself is a FILE the child wrote into its output directory; the link is relative to the child's working
        directory (on Windows with backslashes). So the proxy cannot resolve a ref until it READS that file, and it reads only a
        file that resolves inside the lane folder (`read_linked`): a link out of it is never followed.
  `browser_snapshot` with no `filename` answers with the snapshot INLINE, in a fenced `yaml` block (the question the design left
        UNDETERMINED: settled yes, on 0.0.87).
  `browser_find` answers `### Result` / `Found N match(es)` and the matching tree, refs included.
  A line is `- <role> "<name>" [attrs] [ref=e12]`, then optionally `- /url: <href>` beneath a link (the href may be relative).

THE GRAMMAR (READ in that release's `playwright-core/lib/coreBundle.js`: `renderAriaSnapshotAsYaml`, `yamlEscapeKeyIfNeeded`,
`yamlEscapeValueIfNeeded`). The KEY is `role`, then the name as `JSON.stringify` writes it, then ` [attr]`s; when YAML needs it the
WHOLE key is wrapped in `'...'` with `'` doubled (`- 'button "Pay: high to low" [ref=e3]'`). After the key: nothing, `:` (a block
of props and children follows), or `: value`. A value (also of `- text:` and `- /url:`) is bare, or `"..."` with `\\ \" \b \f \n \r \t
\xNN` escapes. Lines end at `\n` ONLY: a name may hold U+0085 or U+2028 raw, and splitting there would let page text write lines.
A ref is read from the KEY'S ATTRIBUTES and nowhere else: `[ref=` in a name, a value or a text line is page text.

THE TREE. Indentation is kept (`Node.parent`, `Node.children`), because a click also reaches what the element sits in. A line this
cannot read becomes a node with no role: it takes its own children and `/url`, and the rule refuses a click beneath it. A
`page_find` answer shows each match under its ancestors but only a few lines around it, so a node there that opens a block is
`partial`: what is beneath it may not all be shown.

A REF SEEN TWICE keeps every sighting (`entry["seen"]`) and the rule refuses if ANY sighting refuses, so no later or forged line
loosens an earlier one.

WHAT A RESULT DOES TO THE MAP: a snapshot (a link, or an inline fenced block from `page_read`) REPLACES the lane's refs; a find
MERGES into them; anything else leaves them. A link that cannot be read CLEARS the map: a stale map would judge a click against a
page that is gone, and a cleared one refuses it (`unresolved`). `inline` swaps the link line for the file's text, so the agent
reads the page where it can use it (it holds no tool for a file in the lane folder).

`RefMap.missed` counts ref markers on lines this COULD NOT READ (or a `ref=` it does not know the form of), never a ref shown twice
and never `[ref=` in page text. It is not zero when the format is one the parser does not know, which fails closed into false
refusals; the proxy logs it beside `markers` (all markers) and `refs` (those read).

Python 3.9+, standard library only.
"""

import json
import os
import re

MAX_BYTES = 2 * 1024 * 1024
_REF_ATTR_RE = re.compile(r"ref=((?:f\d+)?e\d+)")
_LINE_RE = re.compile(r"^( *)- (.*)$")
_KEY_RE = re.compile(r"""([A-Za-z][\w-]*)(?: ("[^"\\]*(?:\\.[^"\\]*)*"))?((?: \[[^\[\]]*\])*)""")
_ATTR_RE = re.compile(r"\[([^\[\]]*)\]")
_TAIL_RE = re.compile(r"(?:(:)(?: (.*))?)?")
_QUOTED_RE = re.compile(r"'([^']*(?:''[^']*)*)'(.*)")
_ESCAPE_RE = re.compile(r"\\(x[0-9a-fA-F]{2}|.)")
_ESCAPES = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
_LINK_RE = re.compile(r"^[ \t]*-[ \t]+\[Snapshot\]\(([^)\n]+)\)[ \t]*$", re.MULTILINE)
_FENCE_RE = re.compile(r"```yaml\n(.*)\n```", re.DOTALL)   # to the LAST fence: page text inside must not end the snapshot early
_RESULT_RE = re.compile(r"^### Result\n(.*?)(?=\n### |\Z)", re.MULTILINE | re.DOTALL)
_PAGE_URL_RE = re.compile(r"^-\s*Page URL:\s*(\S+)\s*$", re.MULTILINE)
_DIFF_RE = re.compile(r"### Snapshot changes since .*?(?=\n### |\Z)", re.DOTALL)


class Node:
    """One line of a snapshot. `role` is None for a line that could not be read and "text" for a `- text:` line."""

    def __init__(self, role, name="", url=None, value="", pointer=False, parent=None, partial=False):
        self.role, self.name, self.url, self.value = role, name or "", url, value
        self.pointer, self.parent, self.partial, self.children = pointer, parent, partial, []
        if parent is not None:
            parent.children.append(self)


def _clean(text):
    """A lone surrogate half (JSON can write one) replaced, so a name can always be written out."""
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def _unescape(match):
    code = match.group(1)
    return chr(int(code[1:], 16)) if len(code) == 3 else _ESCAPES.get(code, code)


def _value(raw):
    if len(raw) > 1 and raw[0] == raw[-1] == '"':
        return _ESCAPE_RE.sub(_unescape, raw[1:-1])
    return raw


def _element(body):
    """`(role, name, attributes, opens a block, inline value)` of an element line after its `- `, or None for one that is not."""
    if body.startswith("'"):
        quoted = _QUOTED_RE.fullmatch(body)
        key = _KEY_RE.fullmatch(quoted.group(1).replace("''", "'")) if quoted else None
        tail = _TAIL_RE.fullmatch(quoted.group(2)) if quoted else None
    else:
        key = _KEY_RE.match(body)
        tail = _TAIL_RE.fullmatch(body, key.end()) if key else None
    if not key or not tail:
        return None
    try:
        name = _clean(json.loads(key.group(2))) if key.group(2) else ""
    except ValueError:
        return None
    opens = tail.group(1) is not None and tail.group(2) is None
    return key.group(1).lower(), name, _ATTR_RE.findall(key.group(3)), opens, _value(tail.group(2) or "")


def read(text, partial=False):
    """`(refs, markers read, markers missed)` from snapshot text. `refs` is `{ref: {"role", "name", "url", "seen": [Node]}}`.
    `partial` says the text is a `page_find` answer's matches."""
    refs, got, missed, stack = {}, 0, 0, []
    for line in (text or "").split("\n"):
        line = line.rstrip("\r")
        found = _LINE_RE.match(line)
        if found:
            indent, body = len(found.group(1)), found.group(2)
        else:
            if line.strip() == "...":
                continue
            if line.strip() in ("", "----"):
                del stack[:]
                continue
            indent, body = len(line) - len(line.lstrip()), None
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else None
        if body is not None and body.startswith("/"):
            if body.startswith("/url:") and parent is not None and parent.url is None:
                parent.url = _value(body[5:].strip()) or None
            continue
        if body is not None and (body == "text:" or body.startswith("text: ")):
            stack.append((indent, Node("text", value=_value(body[6:]), parent=parent)))
            continue
        element = None if body is None else _element(body)
        if element is None:
            missed += 1 if "[ref=" in line else 0
            stack.append((indent, Node(None, parent=parent)))
            continue
        role, name, attrs, opens, value = element
        node = Node(role, name, value=value, pointer="cursor=pointer" in attrs, parent=parent, partial=partial and opens)
        stack.append((indent, node))
        for attr in attrs:
            if not attr.startswith("ref="):
                continue
            ref = _REF_ATTR_RE.fullmatch(attr)
            if not ref:
                missed += 1
                continue
            got += 1
            refs.setdefault(ref.group(1), {"role": role, "name": name, "url": None, "seen": []})["seen"].append(node)
    for entry in refs.values():
        entry["url"] = next((n.url for n in entry["seen"] if n.url), None)
    return refs, got, missed


def parse(text):
    """The refs of snapshot text (`read`)."""
    return read(text)[0]


def texts(result):
    """The text parts of a tool result, in order."""
    return [p.get("text") for p in (result or {}).get("content") or [] if isinstance(p, dict) and p.get("type") == "text"
            and isinstance(p.get("text"), str)]


def page_url(text):
    """The `- Page URL:` a result names, or None."""
    m = _PAGE_URL_RE.search(text or "")
    return m.group(1) if m else None


def link_of(text):
    """The path inside a `- [Snapshot](<path>)` line, or None."""
    m = _LINK_RE.search(text or "")
    return m.group(1) if m else None


def inline_of(text):
    """The text of an inline fenced `yaml` snapshot (`page_read`), or None."""
    m = _FENCE_RE.search(text or "")
    return m.group(1) if m else None


def find_body(text):
    """The matched lines of a `page_find` answer: its `### Result` section without the `Found ... for <query>:` line. An answer with
    no such section is returned whole, so a format change is counted as missed markers, not read as an empty page."""
    m = _RESULT_RE.search(text or "")
    if not m:
        return text or ""
    lines = m.group(1).split("\n")
    return "\n".join(lines[1:] if lines[0].startswith(("Found ", "No matches found")) else lines)


def read_linked(link, folder):
    """The snapshot file a link names, read only when it resolves INSIDE `folder` (a symlink or `..` out of it is refused) and is
    a `.yml` of at most `MAX_BYTES`. None for anything else: the caller treats None as an unreadable page."""
    try:
        base = os.path.realpath(folder)
        path = os.path.realpath(os.path.join(base, link.replace("\\", os.sep).replace("/", os.sep)))
        if os.path.commonpath([base, path]) != base or not path.lower().endswith(".yml") or os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def inline(text, snapshot):
    """`text` with its snapshot link line replaced by the snapshot, fenced, and the diff section (which holds `[ref=` lines that are
    no longer true) dropped."""
    body = "```yaml\n%s\n```" % snapshot.rstrip("\n")
    return _DIFF_RE.sub("", _LINK_RE.sub(lambda _m: body, text, count=1)).rstrip("\n")


class RefMap:
    """One lane's refs and the counts a status warning is made from."""

    def __init__(self):
        self.refs, self.url = {}, None
        self.snapshots = self.missed = self.markers = 0

    def _take(self, found):
        refs, got, missed = found
        self.snapshots += 1
        self.markers += got + missed
        self.missed += missed
        return refs

    def replace(self, text):
        self.refs = self._take(read(text))

    def merge(self, text):
        """A `page_find` answer's matches, added: a ref already held keeps its sightings and gains these."""
        for ref, entry in self._take(read(text, partial=True)).items():
            held = self.refs.get(ref)
            self.refs[ref] = entry if held is None else dict(held, url=held["url"] or entry["url"], seen=held["seen"] + entry["seen"])

    def clear(self):
        self.refs = {}

    def absorb(self, tool, text, folder):
        """Apply one result text of `tool` to the map. Returns the text the agent should read: a snapshot link replaced by the
        file's content. A result that names a `Page URL` moves `url`."""
        url = page_url(text)
        if url:
            self.url = url
        link = link_of(text)
        if link is not None:
            snap = read_linked(link, folder)
            if snap is None:
                self.clear()
                return text
            self.replace(snap)
            return inline(text, snap)
        if tool == "page_read":
            snap = inline_of(text)
            if snap is not None:
                self.replace(snap)
        elif tool == "page_find" and "[ref=" in find_body(text):
            self.merge(find_body(text))
        return text
