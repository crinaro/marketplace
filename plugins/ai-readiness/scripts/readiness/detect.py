"""Secrets and customer records in a text (design 4.4). A hit says which rule, what kind and which line; it never holds a value.

What it covers. Secrets, in any country: private key blocks, the fixed-prefix tokens named in `SECRETS`, assignments of a
password or a key, JSON web tokens, connection strings with a password, and random-looking values beside a naming word.
Records: payment card numbers (Luhn, the larger networks' ranges), United States social security numbers beside a naming
word, IBANs of the countries in `IBAN_LENGTHS`, tables whose header names a personal identifier in English with five rows or
more, and 25 or more different e-mail addresses in one text. Not covered: other countries' identity numbers, names and
addresses in prose, headers in other languages, and a password written as plain words.

Every pattern begins at a fixed word or a boundary and repeats a bounded number of times.
"""

import collections
import functools
import csv
import math
import re

from readiness import pagetext
from readiness.refusal import Refusal

Hit = collections.namedtuple("Hit", "rule kind line")
Rule = collections.namedtuple("Rule", "id pattern validator kind")

NAME_LINE = 0
UNREAD_LINE = -1
MOST_HITS = 20
LEAST_ROWS = 5
LEAST_ADDRESSES = 25
LONGEST_LINE = 20000
MOST_GAPS = 2
NAMED_WITHIN = 60
PLACEHOLDERS = frozenset((
    "password", "passwd", "passphrase", "secret", "token", "none", "null", "true", "false", "required", "optional", "hidden",
    "redacted", "removed", "string", "value", "example", "placeholder", "changeme", "unknown", "empty", "blank", "todo",
    "undefined", "enabled", "disabled", "expired", "reset", "missing", "invalid", "protected", "encrypted", "pass", "user",
))
IBAN_LENGTHS = {
    "AD": 24, "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "EE": 20, "ES": 24, "FI": 18,
    "FR": 27, "GB": 22, "GI": 23, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21, "LT": 20, "LU": 20,
    "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24, "SE": 24, "SI": 19, "SK": 24, "SM": 27,
}
IDENTIFIERS = (
    "ssn", "social security", "social security number", "national id", "national insurance number", "passport",
    "passport number", "driver license", "drivers license", "driver license number", "tax id", "date of birth", "birth date",
    "dob", "email", "e-mail", "email address", "e-mail address", "customer email", "phone", "phone number", "mobile",
    "mobile number", "telephone", "home address", "street address", "iban", "account number", "card number",
    "credit card number", "bank account", "patient id", "medical record number", "mrn", "member id", "customer id",
    "customer number", "employee id", "first name", "last name", "surname", "full name", "customer name", "patient name",
    "client name", "employee name",
)


CODE_VALUE = re.compile(r"[A-Za-z_][A-Za-z_]{0,60}(?:[._][A-Za-z_]{1,60}){0,6}[(\[]|[A-Za-z_]{1,60}(?:\.[A-Za-z_]{1,60}){1,6}$")
STRONG = re.compile(r"[0-9!@#$%^&*+?~]")
LETTERS = re.compile(r"[A-Za-z_]{1,200}$")


def _any(_):
    return True


def _is_placeholder(value):
    bare = value.strip("\"'`.,;)(").lower()
    return (bare in PLACEHOLDERS or len(set(bare)) < 3 or bare.startswith(("$", "{", "<", "%", "[", "*", "\u2026"))
            or CODE_VALUE.match(value) is not None)


def _assigned(found):
    """A value given to a password or a key: quoted, or after `=`, or with a digit or a sign passwords use in it."""
    value = found.group("value")
    if _is_placeholder(value):
        return False
    if found.group("quote") or STRONG.search(value):
        return True
    if not found.group("sign").endswith("="):
        return False
    return LETTERS.match(value) is None or found.group("name").lower().startswith("pass")


def _connection(found):
    value = found.group("value")
    return not _is_placeholder(value)


def entropy(value):
    """Bits a character, over the value's own characters."""
    counts = collections.Counter(value)
    return -sum(count / len(value) * math.log(count / len(value), 2) for count in counts.values())


def _random_looking(found):
    value = found.group("value")
    if not re.search("[0-9]", value) or not re.search("[A-Za-z]", value):
        return False
    return entropy(value) >= 3.0


def _card(found):
    digits = re.sub("[^0-9]", "", found.group())
    two, three, four = int(digits[:2]), int(digits[:3]), int(digits[:4])
    size = len(digits)
    known = (digits[0] == "4" and size in (13, 16, 19) or 51 <= two <= 55 and size == 16 or 2221 <= four <= 2720 and size == 16
             or two in (34, 37) and size == 15 or (four == 6011 or two == 65 or 644 <= three <= 649) and size in (16, 19)
             or 3528 <= four <= 3589 and size == 16 or (two in (36, 38, 39) or 300 <= three <= 305) and size == 14)
    if not known or len(set(digits)) < 3:
        return False
    total = 0
    for place, digit in enumerate(reversed(digits)):
        number = int(digit) * (2 if place % 2 else 1)
        total += number - 9 if number > 9 else number
    return total % 10 == 0


def _social_security(found):
    digits = found.group().replace("-", "").replace(" ", "")
    if digits[0] == "9" or digits[:3] in ("000", "666") or digits[3:5] == "00" or digits[5:] == "0000":
        return False
    near = found.string[max(found.start() - NAMED_WITHIN, 0):found.end() + NAMED_WITHIN // 2].lower()
    return ("ssn" in near or "social security" in near or "social-security" in near or "taxpayer" in near
            or "tax id" in near)


def _iban(found):
    size = IBAN_LENGTHS.get(found.group(1))
    if size is None:
        return False
    compact = found.group().replace(" ", "")
    if len(compact) < size:
        return False
    value = compact[:size]
    turned = value[4:] + value[:4]
    return int("".join(str(int(char, 36)) for char in turned)) % 97 == 1


NAMED = (r"(?P<name>password|passwd|passphrase|pwd|client[_ -]?secret|secret[_ -]?key|api[_ -]?key|access[_ -]?key"
         r"|account[_-]?key|auth[_-]?token|access[_-]?token|shared[_-]?access[_-]?key)")
TOKENS = (
    ("aws_key_id", r"(?<![A-Za-z0-9])A[KS]IA[A-Z0-9]{16}(?![A-Za-z0-9])"),
    ("github_token", r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,255}"),
    ("github_fine_token", r"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,255}"),
    ("gitlab_token", r"(?<![A-Za-z0-9_])glpat-[A-Za-z0-9_-]{20,64}"),
    ("slack_token", r"(?<![A-Za-z0-9_])xox[abeoprs]-[A-Za-z0-9-]{10,250}"),
    ("slack_hook", r"hooks\.slack\.com/services/T[A-Za-z0-9]{6,14}/B[A-Za-z0-9]{6,14}/[A-Za-z0-9]{16,40}"),
    ("stripe_key", r"(?<![A-Za-z0-9_])[rs]k_(?:live|test)_[A-Za-z0-9]{16,128}"),
    ("google_key", r"(?<![A-Za-z0-9_])AIza[A-Za-z0-9_-]{35}"),
    ("google_client_secret", r"(?<![A-Za-z0-9_])GOCSPX-[A-Za-z0-9_-]{24,40}"),
    ("model_provider_key", r"(?<![A-Za-z0-9_])sk-(?:ant-|proj-|svcacct-)?[A-Za-z0-9_-]{32,220}"),
    ("npm_token", r"(?<![A-Za-z0-9_])npm_[A-Za-z0-9]{36}"),
    ("pypi_token", r"(?<![A-Za-z0-9_])pypi-[A-Za-z0-9_-]{60,255}"),
    ("sendgrid_key", r"(?<![A-Za-z0-9_])SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}"),
    ("hugging_face_token", r"(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{34}"),
    ("digital_ocean_token", r"(?<![A-Za-z0-9_])do[opr]_v1_[a-f0-9]{64}"),
    ("shopify_token", r"(?<![A-Za-z0-9_])shp(?:at|ca|pa|ss)_[A-Fa-f0-9]{32}"),
    ("atlassian_token", r"(?<![A-Za-z0-9_])ATATT3[A-Za-z0-9_=-]{60,240}"),
)
SECRETS = tuple(Rule(name, re.compile(pattern), _any, "secret") for name, pattern in TOKENS) + (
    Rule("private_key_block", re.compile(r"-----BEGIN (?:[A-Z]{2,12} ){0,3}PRIVATE KEY(?: BLOCK)?-----"), _any, "secret"),
    Rule("assignment", re.compile(
        NAMED + r"[\"']?[ \t]{0,4}(?P<sign>:=|=>|=|:|is(?=[ \t]))[ \t]{0,4}(?P<quote>[\"']?)(?P<value>[^\s\"',;<>]{4,200})",
        re.IGNORECASE), _assigned, "secret"),
    Rule("json_web_token", re.compile(
        r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,2000}\.eyJ[A-Za-z0-9_-]{8,4000}\.[A-Za-z0-9_-]{0,1000}"), _any, "secret"),
    Rule("connection_string", re.compile(r"://[^\s:/@\"']{1,100}:(?P<value>[^\s/@\"']{2,200})@"), _connection, "secret"),
    Rule("random_value", re.compile(
        r"(?:secret|token|credential|bearer|signature|api[ _-]?key|access[ _-]?key|private[ _-]?key|signing[ _-]?key"
        r"|encryption[ _-]?key|shared[ _-]?key)s?(?: is| value)?[\"' \t:=>]{1,8}(?P<value>[A-Za-z0-9+/_-]{20,200})",
        re.IGNORECASE), _random_looking, "secret"),
)
RECORDS = (
    Rule("payment_card", re.compile(r"(?<![0-9])(?<![0-9][ \u00a0.-])[2-6][0-9]{3}(?:[ \u00a0-]?[0-9]){9,15}(?![0-9])"),
         _card, "record"),
    Rule("us_social_security", re.compile(
        r"(?<![0-9-])(?:[0-9]{3}[- ][0-9]{2}[- ][0-9]{4}|[0-9]{9})(?![0-9-])"), _social_security, "record"),
    Rule("iban", re.compile(r"(?<![A-Za-z0-9])([A-Z]{2})[0-9]{2}(?: ?[A-Z0-9]){11,30}"), _iban, "record"),
)
RULES = SECRETS + RECORDS
ADDRESS = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}")
RULE_LINE = re.compile(r"[ |:-]{3,2000}$")


@functools.lru_cache(maxsize=2)
def _any_identifier(gap):
    """The naming words of `IDENTIFIERS` as one alternation, longest first, `gap` standing for a space."""
    return "|".join(sorted((re.escape(name).replace("\\ ", gap) for name in IDENTIFIERS), key=len, reverse=True))


@functools.lru_cache(maxsize=1)
def _header():
    return re.compile(r"(?:(?<=[\t,;|\n])|\A)[ \"\u00a0]{0,4}(?:" + _any_identifier("[ _-]")
                      + r")[ \"\u00a0]{0,4}(?=[\t,;|\n]|\Z)", re.IGNORECASE)


@functools.lru_cache(maxsize=1)
def _keys():
    return re.compile(r"\"(?=[a-z])(?:" + _any_identifier("[ _-]?") + r")\"[ \t\n]{0,8}:", re.IGNORECASE)


class _Lines:
    """The line a place in a text is on; places are asked for in order."""

    def __init__(self, text):
        self._text = text
        self._place = 0
        self._line = 1

    def at(self, place):
        self._line += self._text.count("\n", self._place, place)
        self._place = place
        return self._line


def scan(text, rules=RULES):
    """Every rule over one text: hits, at most `MOST_HITS` a rule."""
    clean = pagetext.without_invisible(text)
    hits = []
    for rule in rules:
        lines, found_so_far = _Lines(clean), 0
        for found in rule.pattern.finditer(clean):
            if rule.validator(found):
                hits.append(Hit(rule.id, rule.kind, lines.at(found.start())))
                found_so_far += 1
                if found_so_far >= MOST_HITS:
                    break
    return hits


def scan_table(text):
    """Hits of the two rules that count: a table under an identifier's header, and many e-mail addresses in one text."""
    clean = pagetext.without_invisible(text)
    return _identifier_tables(clean) + _repeated_keys(clean) + _many_addresses(clean)


def scan_source(name, text, unread=""):
    """Hits in a file's text, in its unread parts (line -1) and in its name (line 0)."""
    hits = scan(text) + scan_table(text)
    hits += [Hit(hit.rule, hit.kind, UNREAD_LINE) for hit in scan(unread) + scan_table(unread)]
    hits += [Hit(hit.rule, hit.kind, NAME_LINE) for hit in scan(name)]
    return hits


def refuse_hits(hits, name=""):
    """Refuse when there is a hit, with the first one's rule, kind and line. A name that is itself a hit is left out."""
    if hits:
        first = hits[0]
        detail = {"rule": first.rule, "line": first.line, "hits": len(hits)}
        if name and all(hit.line != NAME_LINE for hit in hits):
            detail["name"] = name
        raise Refusal("secret_found" if first.kind == "secret" else "record_found", **detail)


def _identifier_tables(text):
    hits, lines, after = [], _Lines(text), -1
    for found in _header().finditer(text):
        if found.start() < after:
            continue
        start = text.rfind("\n", 0, max(found.start(), 1)) + 1 if found.start() else 0
        stop = text.find("\n", found.end())
        after = len(text) if stop < 0 else stop
        if _rows_under(text, start, after, text[found.start():found.end()]) >= LEAST_ROWS:
            hits.append(Hit("identifier_table", "record", lines.at(start)))
            if len(hits) >= MOST_HITS:
                break
    return hits


def _rows_under(text, start, stop, header):
    line = text[start:min(stop, start + LONGEST_LINE)]
    mark = next((mark for mark in "\t|;," if mark in line), None)
    wanted = header.strip(' "\u00a0').lower()
    cells = [cell.strip(' "\u00a0').lower() for cell in _cells(line, mark)]
    if wanted not in cells:
        return 0
    place = cells.index(wanted)
    rows = gaps = 0
    while stop < len(text) and gaps < (MOST_GAPS if mark else 1):
        begin = stop + 1
        end = text.find("\n", begin)
        stop = len(text) if end < 0 else end
        row = text[begin:min(stop, begin + LONGEST_LINE)]
        if not row.strip():
            break
        if mark == "|" and RULE_LINE.match(row):
            continue
        if _is_row(_cells(row, mark), place, mark, len(cells)):
            rows += 1
            if rows >= LEAST_ROWS:
                break
        else:
            gaps += 1
    return rows


def _cells(line, mark):
    if mark is None:
        return [line]
    if mark in "\t|" or '"' not in line:
        return line.split(mark)
    try:
        return next(csv.reader([line], delimiter=mark), [])
    except csv.Error:
        return []


def _is_row(cells, place, mark, width):
    if place >= len(cells) or not cells[place].strip():
        return False
    if mark is None:
        return any(char.isdigit() or char == "@" for char in cells[place]) and len(cells[place].split()) <= 6
    return mark in "\t|" or len(cells) == width


def _repeated_keys(text):
    counts = collections.Counter()
    lines = _Lines(text)
    for found in _keys().finditer(text):
        key = found.group().lower().rstrip(": \t\n")
        counts[key] += 1
        if counts[key] >= LEAST_ROWS:
            return [Hit("identifier_table", "record", lines.at(found.start()))]
    return []


def _many_addresses(text):
    seen = set()
    for found in ADDRESS.finditer(text):
        seen.add(found.group().lower())
        if len(seen) >= LEAST_ADDRESSES:
            return [Hit("many_addresses", "record", text.count("\n", 0, found.start()) + 1)]
    return []
