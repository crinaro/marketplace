"""The one way any part refuses: a code, and at most a fixed sentence for the person.

It has no field for content, so nothing found on disk can travel in one, and its text is its code.
"""

import re

CODE = re.compile(r"^[a-z][a-z0-9_]{1,59}\Z")


class Refusal(Exception):
    """`Refusal(code, said)`: `said` is one of our own sentences, never made from anything read."""

    def __init__(self, code, said="", why="", name=""):
        if not CODE.match(code):
            raise ValueError("a refusal code is a lowercase identifier")
        super().__init__(code)
        self.code = code
        self.said = said
        self.why = why or name
