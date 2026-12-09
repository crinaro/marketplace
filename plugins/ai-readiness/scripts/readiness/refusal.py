"""The one way any part refuses (design 4.2, 4.4).

A refusal carries a code and safe details: whole numbers, booleans, and short text that is already clean, such as a file's
shown name or a rule id. It has no field for content, so a refused secret cannot travel in one, and its text is its code.
"""

import re

CODE = re.compile(r"^[a-z][a-z0-9_]{1,59}$")
DETAIL_TEXT_LIMIT = 200


class Refusal(Exception):
    """`Refusal(code, **detail)`."""

    def __init__(self, code, **detail):
        if not CODE.match(code):
            raise ValueError("a refusal code is a lowercase identifier")
        for name, value in detail.items():
            if isinstance(value, (bool, int)):
                continue
            if not isinstance(value, str) or len(value) > DETAIL_TEXT_LIMIT:
                raise ValueError("a refusal detail is a number, a flag or short text: " + name)
        super().__init__(code)
        self.code = code
        self.detail = dict(detail)

    def as_dict(self):
        """The refusal as a result: its code, and its details in name order."""
        return {"code": self.code, "detail": {name: self.detail[name] for name in sorted(self.detail)}}
