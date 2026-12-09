"""The text of a .docx file (design 4.3 item 3): main document, headers, footers, footnotes and endnotes, in that order.

Text that is tracked, hidden, in a drawing, or anywhere this reader does not know is not read; it is counted and kept for the
detector. When a run and its styles disagree about hiding, the run's own mark decides; otherwise any style that hides it does.
"""

from readiness.office import is_on
from readiness.refusal import Refusal

STORIES = ("header", "footer", "footnotes", "endnotes")
CONTAINERS = {
    "w:ins": "tracked_insertions",
    "w:moveTo": "tracked_insertions",
    "w:del": "tracked_deletions",
    "w:moveFrom": "tracked_deletions",
    "w:drawing": "drawing_text",
    "w:pict": "drawing_text",
    "w:object": "drawing_text",
    "mc:AlternateContent": "alternate_content",
}
TEXTS = ("w:t", "m:t")
CODES = {"w:instrText": "field_codes", "w:delInstrText": "field_codes", "w:delText": "tracked_deletions"}
BREAKS = {"w:tab": "\t", "w:ptab": "\t", "w:br": "\n", "w:cr": "\n", "w:noBreakHyphen": "-"}
HIDES = ("w:vanish", "w:specVanish")
ROW_MARKS = {"w:ins": "tracked_insertions", "w:del": "tracked_deletions", "w:hidden": "hidden_text"}
CELL_MARKS = {"w:cellIns": "tracked_insertions", "w:cellDel": "tracked_deletions"}
PROPERTIES = ("w:rPr", "w:pPr", "w:tcPr", "w:trPr", "w:tblPr")
CONTENT = ("w:r", "m:r", "w:t", "m:t", "w:p", "w:tc", "w:tr", "w:tbl", "w:sdt", "w:hyperlink", "w:ins", "w:del", "w:moveTo",
           "w:moveFrom")


class Styles:
    """Which styles hide text: their own mark, what they are based on, the defaults."""

    def __init__(self):
        self._hides = {}
        self._based = {}
        self._default = {}
        self._everywhere = False
        self._path = []
        self._style = None

    def start(self, name, attributes):
        self._path.append(name)
        if name == "w:style":
            self._style = attributes.get("w:styleId", "")
            kind = attributes.get("w:type", "")
            if "w:default" in attributes and is_on(attributes["w:default"]):
                self._default[kind] = self._style
        elif name == "w:basedOn" and self._style is not None:
            self._based[self._style] = attributes.get("w:val", "")
        elif name in HIDES and not any(step.endswith("Change") for step in self._path):
            value = is_on(attributes.get("w:val"))
            if self._style is not None:
                self._hides[self._style] = value or self._hides.get(self._style, False)
            elif "w:docDefaults" in self._path and value:
                self._everywhere = True

    def end(self, name):
        self._path.pop()
        if name == "w:style":
            self._style = None

    def text(self, data):
        pass

    def hidden(self, kind, style):
        """Whether a style, the default of its kind when it is None, hides text by itself or by what it is based on."""
        step = self._default.get(kind) if style is None else style
        seen = set()
        while step and step not in seen:
            seen.add(step)
            if step in self._hides:
                return self._hides[step]
            step = self._based.get(step)
        return False

    def everywhere(self):
        """Whether the document's defaults hide text."""
        return self._everywhere


class Story:
    """One text part read in order. `take` and `skip` go to the collector; a skip is counted where it has text."""

    def __init__(self, collected, styles):
        self._collected = collected
        self._styles = styles
        self._path = []
        self._content = [False]
        self._skips = []
        self._runs = []
        self._paragraphs = []
        self._tables = []

    def start(self, name, attributes):
        parent = self._path[-1] if self._path else ""
        above = self._path[-2] if len(self._path) > 1 else ""
        self._path.append(name)
        self._in_order(name)
        if self._skips:
            self._skip_inside(name, attributes)
            return
        if parent == "w:trPr" and name in ROW_MARKS and is_on(attributes.get("w:val")):
            self._skip_from("w:tr", ROW_MARKS[name])
        elif parent == "w:tcPr" and name in CELL_MARKS:
            self._skip_from("w:tc", CELL_MARKS[name])
        elif parent == "w:rPr" and above in ("w:r", "m:r"):
            self._run_property(name, attributes)
        elif parent in ("w:rPr", "w:pPr") or name.endswith("Change"):
            if name == "w:pStyle" and parent == "w:pPr" and above == "w:p":
                self._paragraphs[-1] = attributes.get("w:val", "")
        elif name in CONTAINERS:
            self._skips.append([len(self._path), CONTAINERS[name], False])
        elif name.startswith("?:"):
            self._skips.append([len(self._path), "other_text", False])
        elif name == "w:p":
            self._paragraphs.append(None)
        elif name in ("w:r", "m:r"):
            self._runs.append({"hides": None, "style": None, "label": None, "held": []})
        elif name == "w:tbl":
            self._tables.append(None)
        elif name == "w:tblStyle" and parent == "w:tblPr" and self._tables:
            self._tables[-1] = attributes.get("w:val", "")
        elif name in BREAKS and parent == "w:r" and self._runs:
            self._runs[-1]["held"].append((None, BREAKS[name]))

    def _in_order(self, name):
        """Properties come before what they apply to; a file that has them after would be read before it is known hidden."""
        if name in PROPERTIES and self._content[-1]:
            raise Refusal("office_malformed")
        self._content[-1] = self._content[-1] or name in CONTENT
        self._content.append(False)

    def _skip_inside(self, name, attributes):
        if name in CONTAINERS and "mc:Fallback" not in self._path:
            self._skips.append([len(self._path), CONTAINERS[name], False])
        for key in ("descr", "title"):
            if attributes.get(key):
                self._skipped(attributes[key] + "\n")

    def _skip_from(self, ancestor, label):
        for place in range(len(self._path) - 1, -1, -1):
            if self._path[place] == ancestor:
                self._skips.append([place + 1, label, False])
                return
        raise Refusal("office_malformed")

    def _run_property(self, name, attributes):
        if not self._runs:
            raise Refusal("office_malformed")
        run = self._runs[-1]
        if name in HIDES:
            run["hides"] = is_on(attributes.get("w:val")) or bool(run["hides"])
        elif name == "w:rStyle":
            run["style"] = attributes.get("w:val", "")
        elif name in ROW_MARKS and name != "w:hidden":
            run["label"] = ROW_MARKS[name]

    def text(self, data):
        if self._skips:
            self._skipped(data)
            return
        top = self._path[-1]
        if self._runs and top in TEXTS:
            self._runs[-1]["held"].append((None, data))
        elif top in CODES:
            self._note(CODES[top], data)
        elif data.strip():
            self._note("other_text", data)

    def _skipped(self, data):
        self._collected.skip(data)
        if data.strip() and not self._skips[-1][2]:
            self._skips[-1][2] = True
            self._collected.count(self._skips[-1][1])

    def _note(self, label, data):
        self._collected.skip(data)
        if data.strip():
            self._collected.count(label)

    def end(self, name):
        depth = len(self._path)
        self._path.pop()
        self._content.pop()
        if self._skips:
            if name in ("w:p", "w:tr", "a:p"):
                self._collected.skip("\n")
            self._skips = [skip for skip in self._skips if skip[0] != depth]
            if self._skips or name in CONTAINERS or name.startswith("?:"):
                return
        if name in ("w:r", "m:r") and self._runs:
            self._end_run(self._runs.pop())
        elif name == "w:p" and self._paragraphs:
            self._paragraphs.pop()
            self._collected.take(" " if "w:tc" in self._path else "\n")
            self._collected.skip("\n")
        elif name == "w:tc":
            self._collected.take("\t")
        elif name == "w:tr":
            self._collected.take("\n")
        elif name == "w:tbl" and self._tables:
            self._tables.pop()

    def _end_run(self, run):
        label = run["label"] or ("hidden_text" if self._is_hidden(run) else None)
        text = "".join(piece for _, piece in run["held"])
        if label is None:
            self._collected.take(text)
        else:
            self._note(label, text)

    def _is_hidden(self, run):
        if run["hides"] is not None:
            return run["hides"]
        paragraph = self._paragraphs[-1] if self._paragraphs else None
        return (self._styles.everywhere() or self._styles.hidden("character", run["style"])
                or self._styles.hidden("paragraph", paragraph)
                or bool(self._tables) and self._styles.hidden("table", self._tables[-1]))


def read(package, main, collected):
    """Read the document and its stories into the collector."""
    styles = Styles()
    stories = []
    for _, kind, where, external in package.relationships(main):
        if external or kind not in STORIES + ("styles",):
            continue
        part = package.target(main, where)
        if part is None:
            raise Refusal("office_malformed")
        if kind == "styles":
            package.parse(part, styles)
        else:
            stories.append((STORIES.index(kind), part))
    package.parse(main, Story(collected, styles))
    for _, part in sorted(set(stories)):
        collected.take("\n")
        package.parse(part, Story(collected, styles))
