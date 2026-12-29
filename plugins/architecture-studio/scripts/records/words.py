"""One way to stop: a Stop carries a closed code (what a problem report may name) and a sentence that says what to do next."""

CODES = ("not-windows", "course", "settings", "request", "plan", "busy", "missing", "not-open", "no-answer", "blocked", "refused",
         "failed", "place", "changed")


class Stop(Exception):
    """The job stops here. `code` is one of CODES; the message is shown to the person."""

    def __init__(self, code, message):
        if code not in CODES:
            raise ValueError("unknown stop code: %s" % code)
        super().__init__(message)
        self.code = code
