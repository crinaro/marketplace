"""The text of a .xlsx file (design 4.3 item 3): visible sheets in workbook order, one line a row, one tab between cells.

A cell shows its stored value; a formula's text, and anything in a hidden sheet, row or column, is not read. It is counted
and kept for the detector. A date is the number the file stores.
"""

import re

from readiness.office import is_on, number
from readiness.refusal import Refusal

CELL = re.compile(r"^([A-Z]{1,3})[0-9]{1,7}$")
COLUMNS = 16384
WIDEST_GAP = 40
ROW_PATH = ["s:worksheet", "s:sheetData", "s:row"]
CELL_PATH = ROW_PATH + ["s:c"]
FORMULAS = ("s:f", "s:formula", "s:formula1", "s:formula2", "s:definedName")
NOTED = {"s:hyperlink": ("location", "tooltip", "display"),
         "s:dataValidation": ("promptTitle", "prompt", "errorTitle", "error")}


class Workbook:
    """The sheets of the workbook part: (name, relationship, is visible)."""

    def __init__(self, collected):
        self._collected = collected
        self._path = []
        self.sheets = []

    def start(self, name, attributes):
        self._path.append(name)
        if self._path == ["s:workbook", "s:sheets", "s:sheet"]:
            visible = attributes.get("state", "visible").strip() == "visible"
            self.sheets.append((attributes.get("name", ""), attributes.get("r:id", ""), visible))
        elif name == "s:definedName":
            self._collected.skip(attributes.get("name", "") + " ")

    def end(self, name):
        self._path.pop()

    def text(self, data):
        if data.strip():
            self._collected.count("formula_text" if self._path[-1] in FORMULAS else "other_text")
            self._collected.skip(data + "\n")


class SharedStrings:
    """The string table; reading aids beside a string are not part of it."""

    def __init__(self, collected):
        self._collected = collected
        self._path = []
        self._held = None
        self.strings = []
        self.used = set()

    def start(self, name, attributes):
        self._path.append(name)
        if name == "s:si":
            self._held = []

    def end(self, name):
        self._path.pop()
        if name == "s:si":
            self.strings.append("".join(self._held))
            self._held = None

    def text(self, data):
        if "s:rPh" in self._path:
            self._collected.count("phonetic_text")
            self._collected.skip(data + "\n")
        elif self._path[-1] == "s:t" and self._held is not None:
            self._held.append(data)
        elif data.strip():
            self._collected.count("other_text")
            self._collected.skip(data + "\n")

    def get(self, value):
        """The string a cell names."""
        place = number(value, len(self.strings) - 1)
        self.used.add(place)
        return self.strings[place]

    def rest(self):
        """Give the strings no cell named to the collector."""
        for place, string in enumerate(self.strings):
            if place not in self.used and string.strip():
                self._collected.count("unused_strings")
                self._collected.skip(string + "\n")


class Sheet:
    """One worksheet, read row by row."""

    def __init__(self, collected, strings, visible):
        self._collected = collected
        self._strings = strings
        self._visible = visible
        self._path = []
        self._hidden_columns = bytearray(COLUMNS + 1)
        self._skipped_columns = set()
        self._started = False
        self._rows_hidden = False
        self._row_hidden = False
        self._row = []
        self._column = 0
        self._kind = "n"
        self._value = []

    def start(self, name, attributes):
        self._path.append(name)
        if name in ("s:sheetFormatPr", "s:col") and self._started:
            raise Refusal("office_malformed")
        if self._path == ROW_PATH[:2]:
            self._started = True
        elif name == "s:sheetFormatPr":
            self._rows_hidden = "zeroHeight" in attributes and is_on(attributes["zeroHeight"])
            if _is_zero(attributes.get("defaultColWidth")):
                self._hidden_columns = bytearray(b"\x01") * (COLUMNS + 1)
        elif name == "s:col":
            self._columns(attributes)
        elif self._path == ROW_PATH:
            self._start_row(attributes)
        elif self._path == CELL_PATH:
            self._start_cell(attributes)
        elif name in NOTED:
            for key in NOTED[name]:
                if attributes.get(key):
                    self._collected.skip(attributes[key] + "\n")

    def _columns(self, attributes):
        first = number(attributes.get("min"), COLUMNS)
        last = number(attributes.get("max"), COLUMNS)
        hidden = "hidden" in attributes and is_on(attributes["hidden"]) or _is_zero(attributes.get("width"))
        if last >= first:
            self._hidden_columns[first:last + 1] = bytearray([hidden]) * (last - first + 1)

    def _start_row(self, attributes):
        self._row, self._column = [], 0
        shown = "hidden" in attributes and not is_on(attributes["hidden"])
        self._row_hidden = ("hidden" in attributes and is_on(attributes["hidden"]) or _is_zero(attributes.get("ht"))
                            or self._rows_hidden and not shown and "ht" not in attributes)

    def _start_cell(self, attributes):
        self._kind, self._value = attributes.get("t", "n"), []
        self._column += 1
        if "r" in attributes:
            found = CELL.match(attributes["r"])
            if not found:
                raise Refusal("office_malformed")
            self._column = 0
            for letter in found.group(1):
                self._column = self._column * 26 + ord(letter) - 64
        if self._column > COLUMNS:
            raise Refusal("office_malformed")

    def text(self, data):
        top, inside = self._path[-1], self._path[:4] == CELL_PATH
        if inside and (len(self._path) == 5 and top == "s:v" or self._is_inline()):
            self._value.append(data)
        elif data.strip():
            kind = "formula_text" if top in FORMULAS else "phonetic_text" if "s:rPh" in self._path else "other_text"
            self._collected.count(kind)
            self._collected.skip(data + "\n")

    def _is_inline(self):
        rest = self._path[4:]
        return rest in (["s:is", "s:t"], ["s:is", "s:r", "s:t"])

    def end(self, name):
        if self._path == CELL_PATH:
            self._end_cell()
        elif self._path == ROW_PATH:
            self._end_row()
        elif len(self._path) == 1 and self._visible:
            self._collected.count("hidden_columns", len(self._skipped_columns))
        self._path.pop()

    def _end_cell(self):
        text = "".join(self._value)
        if self._kind == "s" and text:
            text = self._strings.get(text)
        elif self._kind == "b":
            text = {"1": "TRUE", "0": "FALSE"}.get(text.strip(), text)
        text = " ".join(text.split("\n")).replace("\t", " ").replace("\r", " ")
        if text.strip():
            self._row.append((self._column, text))

    def _end_row(self):
        if not self._row:
            return
        hidden_row = self._row_hidden or not self._visible
        shown = [cell for cell in self._row if not hidden_row and not self._hidden_columns[cell[0]]]
        kept = [cell for cell in self._row if hidden_row or self._hidden_columns[cell[0]]]
        if shown:
            self._collected.take(_line(shown))
        if kept:
            self._collected.skip(_line(kept))
            if not hidden_row:
                self._skipped_columns.update(column for column, _ in kept)
            elif self._visible:
                self._collected.count("hidden_rows")


def _is_zero(value):
    try:
        return value is not None and float(value) == 0.0
    except ValueError:
        raise Refusal("office_malformed") from None


def _line(cells):
    made, at = [], 1
    for column, text in cells:
        made.append("\t" * min(max(column - at, 1 if made else 0), WIDEST_GAP))
        made.append(text)
        at = column
    return "".join(made) + "\n"


def read(package, main, collected):
    """Read the workbook's sheets into the collector."""
    book, strings = Workbook(collected), SharedStrings(collected)
    package.parse(main, book)
    parts = {}
    for name, kind, where, external in package.relationships(main):
        if external:
            continue
        part = package.target(main, where)
        if kind == "sharedStrings" and part is not None:
            package.parse(part, strings)
        elif kind == "worksheet":
            if part is None:
                raise Refusal("office_malformed")
            parts[name] = part
    for name, relationship, visible in book.sheets:
        (collected.take if visible else collected.skip)(name + "\n")
        if not visible:
            collected.count("hidden_sheets")
        if relationship in parts:
            package.parse(parts[relationship], Sheet(collected, strings, visible))
            (collected.take if visible else collected.skip)("\n")
    strings.rest()
