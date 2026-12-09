"""Every cap on what is opened, expanded, parsed, scanned and returned (design 4.2, the caps table), and the clocks.

`CAPS` maps a cap's name to its value and to the refusal code that only this cap raises. A `Budget` holds the counts and the
two clocks. Nothing is ever cut to fit a cap: a value above it is a refusal. Values that belong to one kind of finding are
the caller's, not this module's.
"""

from readiness.refusal import Refusal

KB = 1024
MB = 1024 * KB

CAPS = {
    "files": (40, "too_many_files"),
    "raw_file": (10 * MB, "file_too_large"),
    "raw_all": (60 * MB, "files_too_large_together"),
    "archive_entries": (2000, "archive_too_many_entries"),
    "expanded_part": (20 * MB, "part_too_large"),
    "expanded_file": (40 * MB, "expanded_file_too_large"),
    "expanded_all": (150 * MB, "expanded_too_large_together"),
    "expanded_ratio": (100, "expanded_ratio_too_high"),
    "xml_depth": (128, "xml_too_deep"),
    "xml_elements": (500000, "xml_too_many_elements"),
    "xml_attributes": (64, "xml_too_many_attributes"),
    "xml_tag_bytes": (16 * KB, "xml_tag_too_large"),
    "json_depth": (100, "json_too_deep"),
    "json_digits": (1000, "json_number_too_long"),
    "scanned_chars": (2000000, "too_much_text_to_scan"),
    "source_chars": (150000, "too_much_text"),
    "all_chars": (300000, "too_much_text_together"),
    "page_chars": (20000, "page_too_long"),
    "page_bytes": (24000, "page_too_many_bytes"),
    "result_chars": (30000, "result_too_long"),
    "result_bytes": (36000, "result_too_many_bytes"),
    "error_chars": (8000, "error_too_long"),
    "file_seconds": (10, "file_took_too_long"),
    "call_seconds": (30, "call_took_too_long"),
    "challenges": (1, "already_challenged"),
    "instruction_reports": (20, "too_many_instruction_reports"),
}
RATIO_FLOOR = MB
RESULT_SIZE_DECLARED = 40000
TOTALS = ("files", "raw_all", "expanded_all", "all_chars")


class Budget:
    """`Budget(monotonic)`: what has been used so far, refused by its own code the moment a cap is passed.

    `limits` replaces values in a test; `totals` continues the counts of an earlier process.
    """

    def __init__(self, monotonic, limits=None, totals=None):
        self._monotonic = monotonic
        self.limits = {name: cap[0] for name, cap in CAPS.items()}
        for name, value in (limits or {}).items():
            if name not in CAPS:
                raise ValueError("no such cap: " + name)
            self.limits[name] = value
        self._totals = {name: 0 for name in TOTALS}
        for name, value in (totals or {}).items():
            if name not in self._totals:
                raise ValueError("no such total: " + name)
            self._totals[name] = value
        self._call_started = monotonic()
        self._file_started = self._call_started
        self._expanded = 0
        self._scanned = 0

    def totals(self):
        """The counts that outlive a file and a call."""
        return dict(self._totals)

    def begin_call(self):
        """Start the per-call clock, and a file's clock with it."""
        self._call_started = self._monotonic()
        self.begin_file()

    def begin_file(self):
        """Start the per-file clock and the per-file counts."""
        self._file_started = self._monotonic()
        self._expanded = 0
        self._scanned = 0

    def tick(self):
        """Refuse when the file, or the call, has run past its time."""
        now = self._monotonic()
        self.check("file_seconds", now - self._file_started)
        self.check("call_seconds", now - self._call_started)

    def check(self, name, value):
        """Refuse a value above the named cap."""
        if value > self.limits[name]:
            raise Refusal(CAPS[name][1], limit=self.limits[name])

    def add_file(self, size):
        """Count one chosen file of `size` raw bytes."""
        self.check("raw_file", size)
        self.check("files", self._totals["files"] + 1)
        self.check("raw_all", self._totals["raw_all"] + size)
        self._totals["files"] += 1
        self._totals["raw_all"] += size

    def add_expanded(self, size):
        """Count bytes as they come out of an archive; a refused file's bytes stay counted."""
        self._expanded += size
        self._totals["expanded_all"] += size
        self.check("expanded_file", self._expanded)
        self.check("expanded_all", self._totals["expanded_all"])

    def check_ratio(self, expanded, consumed):
        """Refuse a part past 1 MB that came from too few compressed bytes."""
        if expanded > RATIO_FLOOR:
            self.check("expanded_ratio", expanded / max(consumed, 1))

    def add_scanned(self, chars):
        """Count decoded characters the detector will run over, unread parts included."""
        self._scanned += chars
        self.check("scanned_chars", self._scanned)

    def add_text(self, chars):
        """Count a source's characters, or an answer's, once it is accepted for agents."""
        self.check("source_chars", chars)
        self.check("all_chars", self._totals["all_chars"] + chars)
        self._totals["all_chars"] += chars

    def check_result(self, text):
        """Refuse a tool result above either of its caps."""
        self.check("result_chars", len(text))
        self.check("result_bytes", len(text.encode("utf-8")))

    def check_error(self, text):
        """Refuse an error or refusal text above its cap."""
        self.check("error_chars", len(text))
