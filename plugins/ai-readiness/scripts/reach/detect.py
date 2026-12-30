"""Secrets and personal numbers in a short text. The answer is which rule was met; it never holds a value.

Covered, in any country: private key blocks, the fixed-prefix tokens named in `TOKENS`, assignments of a password or a
key, JSON web tokens, connection strings with a password, random-looking values beside a naming word, payment card
numbers, United States social security numbers beside a naming word, and IBANs of the countries in `IBAN_LENGTHS`. Not
covered: names and addresses in prose, and a password written as plain words.

Every pattern begins at a fixed word or a boundary and repeats a bounded number of times.

`scan` answers for one name. `every` is for whole files (part 2 design 3.1): every hit with its line, in text that may still
hold JSON's own escapes, with the forms sign-in files use, and without the words that only stand for a secret.
"""

import base64
import binascii
import collections
import math
import re


Rule = collections.namedtuple("Rule", "id pattern validator kind")

NAMED_WITHIN = 60
INVISIBLE = re.compile(
    "["
    r"\U00000000-\U00000008\U0000000B-\U0000001F\U0000007F-\U0000009F\U000000AD-\U000000AD\U0000034F-\U0000034F"
    r"\U00000600-\U00000605\U0000061C-\U0000061C\U000006DD-\U000006DD\U0000070F-\U0000070F\U00000890-\U00000891"
    r"\U000008E2-\U000008E2\U0000115F-\U00001160\U000017B4-\U000017B5\U0000180B-\U0000180F\U0000200B-\U0000200F"
    r"\U00002028-\U0000202E\U00002060-\U0000206F\U00002800-\U00002800\U00003164-\U00003164\U0000E000-\U0000F8FF"
    r"\U0000FDD0-\U0000FDEF\U0000FE00-\U0000FE0F\U0000FEFF-\U0000FEFF\U0000FFA0-\U0000FFA0\U0000FFF0-\U0000FFFB"
    r"\U0000FFFE-\U0000FFFF\U000110BD-\U000110BD\U000110CD-\U000110CD\U00013430-\U0001343F\U0001BCA0-\U0001BCA3"
    r"\U0001D173-\U0001D17A\U0001FFFE-\U0001FFFF\U000E0000-\U000E0FFF\U000F0000-\U0010FFFF"
    "]")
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


def scan(text, rules=RULES):
    """The id of the first rule that hits a text, or None. Invisible characters are read through."""
    clean = INVISIBLE.sub("", text)
    for rule in rules:
        for found in rule.pattern.finditer(clean):
            if rule.validator(found):
                return rule.id
    return None


# whole files

KNOWN, POSSIBLE = "known", "possible"
Hit = collections.namedtuple("Hit", "id group value line left")  # left: how far before the text's end it starts
LONGEST_KEY = 8000
STANDS_IN = re.compile(r"example|your|placeholder|changeme|change[_-]me|xxxx|dummy|redacted|[*]{3}|[<>]|[$%{]\{|\.\.\.|\u2026", re.IGNORECASE)
CODE = re.compile(r"[A-Za-z_][\w.]{0,80}[(\[]|[A-Za-z_]\w{0,60}(?:\.[A-Za-z_]\w{0,60}){1,6}[.;]?\Z|[(\[{&|$]|[~.]{0,2}/")
ESCAPED = re.compile(r"\\{1,8}[nrt\"]")
CONTROL = {code: None for code in (0, 1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 127)}
KEY_BODY = re.compile(r"(?:\\n|\s|[A-Za-z-]{1,20}: [^\n]{0,80}\n){0,12}[A-Za-z0-9+/=]{40}")
KEY_END = re.compile(r"-----END [A-Z ]{0,40}PRIVATE KEY")


def _docker(found):
    if found.group("name") != "auth":
        return True
    try:
        return b":" in base64.b64decode(found.group("value") + "==")
    except (binascii.Error, ValueError):
        return False


def _variable(found):
    """A variable whose name says it holds a secret: a key's value is long and mixed, a password's is any word."""
    name, value = found.group("name"), found.group("value")
    if "PUBLIC" in name or _is_placeholder(value):
        return False
    if name.endswith(("KEY", "TOKEN")):
        kinds = [re.search(kind, value) is not None for kind in ("[0-9]", "[a-z]", "[A-Z]")]
        return len(value) >= 12 and kinds[0] and any(kinds[1:]) or len(value) >= 20 and all(kinds[1:])
    return True


FILE_FORMS = (
    Rule("docker_auth", re.compile(
        r"\"(?P<name>auth|identitytoken|registrytoken)\"\s{0,4}:\s{0,4}\"(?P<value>[A-Za-z0-9+/=_.-]{8,4000})\""), _docker, "secret"),
    Rule("cluster_key", re.compile(r"client-key-data[\"']?\s{0,4}:\s{0,4}[\"']?(?P<value>[A-Za-z0-9+/=]{40,8000})"), _any, "secret"),
    Rule("npm_auth", re.compile(
        r"(?<![A-Za-z0-9])_(?:authToken|auth|password)[ \t]{0,4}=[ \t]{0,4}[\"']?(?P<value>[^\s\"']{8,400})"), _any, "secret"),
    Rule("named_variable", re.compile(
        r"(?<![A-Za-z0-9_$-])(?P<name>[A-Z0-9_]{0,60}(?:PASS|PASSWORD|PASSWD|PWD|SECRET|KEY|TOKEN|CREDENTIALS?))[ \t]{0,2}=[ \t]{0,2}"
        r"(?P<quote>[\"']?)(?P<value>[^\s\"'`;]{6,400})"), _variable, "secret"),
)
NETRC = Rule("netrc", re.compile(r"(?<!\S)password\s{1,8}(?P<value>\S{2,200})"), _any, "secret")
ALL_FORMS = SECRETS + FILE_FORMS
UNSURE = ("named_variable", "assignment", "random_value")
# A rule runs only where one of its words is in the text, in small letters, and an unsure one only near a place where a
# simpler pattern hits. An earlier rule keeps a place that a later one also meets.
WORDS = (
    ("aws_key_id", ("akia", "asia")), ("github_token", ("ghp_", "gho_", "ghu_", "ghs_", "ghr_")), ("github_fine_token", ("github_pat_",)),
    ("gitlab_token", ("glpat-",)), ("slack_token", ("xox",)), ("slack_hook", ("hooks.slack.com",)), ("stripe_key", ("k_live_", "k_test_")),
    ("google_key", ("aiza",)), ("google_client_secret", ("gocspx-",)), ("model_provider_key", ("sk-",)), ("npm_token", ("npm_",)),
    ("pypi_token", ("pypi-",)), ("sendgrid_key", ("sg.",)), ("hugging_face_token", ("hf_",)), ("digital_ocean_token", ("_v1_",)),
    ("shopify_token", ("shp",)), ("atlassian_token", ("atatt3",)), ("private_key_block", ("private key",)),
    ("docker_auth", ("\"auth\"", "identitytoken", "registrytoken")), ("cluster_key", ("client-key-data",)), ("json_web_token", ("eyj",)),
    ("connection_string", ("://",)), ("npm_auth", ("_auth", "_password")), ("named_variable", ("pass", "pwd", "secret", "key", "token", "credential")),
    ("assignment", ("pass", "pwd", "secret", "key", "token")), ("random_value", ("secret", "token", "credential", "bearer", "signature", "key")),
)
ASSIGNED = re.compile(r"(?:pass|password|passwd|passphrase|pwd|secret|key|token|credentials?)[\"']?[ \t]{0,4}(?:[:=]|is[ \t])")
BESIDE = re.compile(r"(?:secret|token|credential|bearer|signature|key)s?(?: is| value)?[\"' \t:=>]{1,8}[a-z0-9+/_-]{20}")
VARIABLE = re.compile(r"(?:PASS|PASSWORD|PASSWD|PWD|SECRET|KEY|TOKEN|CREDENTIALS?)[ \t]{0,2}=")
BEFORE, AFTER = 80, 460


def _near(rule, clean, small):
    """The matches of an unsure rule near the places its simpler pattern hits, each once."""
    if rule.id == "named_variable" or len(small) != len(clean):
        yield from rule.pattern.finditer(clean) if rule.id != "named_variable" or VARIABLE.search(clean) else ()
        return
    seen, reached = set(), 0
    for place in (BESIDE if rule.id == "random_value" else ASSIGNED).finditer(small):
        if place.end() <= reached:
            continue
        reached = min(place.end() + AFTER, len(clean))
        for found in rule.pattern.finditer(clean, max(place.start() - BEFORE, 0), min(reached + AFTER, len(clean))):
            if found.span() not in seen:
                seen.add(found.span())
                yield found


def _span(rule, found, clean):
    """Where the secret itself is, or None when there is none: a header with no key after it, or a word that stands for one."""
    if rule.id == "private_key_block":
        if not KEY_BODY.match(clean, found.end()):
            return None
        end = KEY_END.search(clean, found.end(), found.end() + LONGEST_KEY)
        return found.end(), end.start() if end else min(found.end() + LONGEST_KEY, len(clean))
    start, end = found.span("value" if "value" in rule.pattern.groupindex else 0)
    value = clean[start:end]
    if STANDS_IN.search(value) or rule.id in UNSURE and CODE.match(value):
        return None
    return start, end


def cleaned(text):
    """A text without characters that show nothing, and with JSON's escapes for a quote or an end of line as they read."""
    clean = text.translate(CONTROL) if text.isascii() else INVISIBLE.sub("", text)
    return ESCAPED.sub(lambda found: "\"" if found.group()[-1] == "\"" else " ", clean) if "\\" in clean else clean


def every(text, netrc=False):
    """Every secret-shaped thing in a text, as `Hit`s; `netrc` adds the form only that file uses."""
    clean = cleaned(text)
    small, taken, hits = clean.lower(), [], []
    rules = [next(one for one in ALL_FORMS if one.id == name) for name, words in WORDS if any(word in small for word in words)]
    for rule in ([NETRC] if netrc else []) + rules:
        for found in _near(rule, clean, small) if rule.id in UNSURE else rule.pattern.finditer(clean):
            if not rule.validator(found):
                continue
            span = _span(rule, found, clean)
            if span is None or any(span[0] < end and start < span[1] for start, end in taken):
                continue
            taken.append(span)
            value = clean[span[0]:span[1]]
            if rule.id == "private_key_block":
                value = "".join(value.replace("\\n", "").split())
            hits.append(Hit(rule.id, POSSIBLE if rule.id in UNSURE else KNOWN, value, clean.count("\n", 0, found.start()), len(clean) - found.start()))
    return hits
