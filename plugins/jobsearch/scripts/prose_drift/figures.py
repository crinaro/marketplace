"""figures: the money amounts on a line that CLAIM a value (dev #1030 / public #267, dev #1246 / public #354).

An amount stated as an OFFSET from a floor ("the floor plus $15K", "floor plus about $15K", "$20K above the floor",
"above the floor by roughly $20K") is not a floor claim and is not returned. A hedge alone is not an offset:
"the floor is about N" still claims one. Capability module of `check_prose_drift.py`.
Python 3.9+, standard library only."""

import re

# a currency sign then digits with a `k` suffix, a comma-grouped amount, or a bare `NNNk`. A bare number under 1000 with no `k` is not money.
MONEY = re.compile(r"[$£€]\s?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?([kK])?"
                   r"|(?<![\w$£€.,])(\d{2,3}(?:\.\d+)?)\s?[kK]\b")
# Words that may sit between the offset word and its amount without changing what it is.
_HEDGE = r"(?:(?:about|around|roughly|approximately|approx\.?|another|an extra|at least|some|up to|~|≈)\s*)*"
_BEFORE = re.compile(r"(?:\+|\bplus|\bminus|\bdelta(?:\s+of)?)\s*" + _HEDGE + r"$", re.I)
# "above the floor by about", "over that hybrid floor by"
_BEFORE_BY = re.compile(r"\b(?:above|over|below|under|beyond)\s+(?:(?:the|that|each|a)\s+)?(?:[\w-]+\s+){0,2}floors?"
                        r"\s+by\s+" + _HEDGE + r"$", re.I)
_AFTER = re.compile(r"\s*(?:or so\s+)?(?:above|over|below|under|more than|less than|beyond|on top of)\b", re.I)


def _is_offset(line, start, end):
    before = line[:start]
    return bool(_BEFORE.search(before) or _BEFORE_BY.search(before) or _AFTER.match(line, end))


def figures(line):
    """The money figures on a line, as whole-currency ints; an offset from a floor is not one."""
    out = []
    for m in MONEY.finditer(line):
        if _is_offset(line, m.start(), m.end()):
            continue
        if m.group(3):                                   # bare `210k`
            out.append(int(round(float(m.group(3)) * 1000)))
        elif m.group(2):                                 # a `k`-suffixed amount
            out.append(int(round(float(m.group(1).replace(",", "")) * 1000)))
        else:                                            # a comma-grouped or plain whole-dollar amount
            v = float(m.group(1).replace(",", ""))
            if v >= 1000:
                out.append(int(round(v)))
    return out
