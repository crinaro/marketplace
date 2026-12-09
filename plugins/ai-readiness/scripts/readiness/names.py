"""What a file may be called (design 4.2, and section 3's instruction names).

A name is checked as its NFC form; the raw entry is what gets opened. Names that Windows treats specially are refused
everywhere, so one folder reads the same way on both systems. Leftovers a system writes by itself are told apart by exact
pattern and are never opened.
"""

import unicodedata

from readiness.refusal import Refusal

NAME_LIMIT = 120
REFUSED_CATEGORIES = ("Cc", "Cf", "Cs", "Co", "Zl", "Zp")
PATH_SEPARATORS = ("/", "\\")
DEVICE_NAMES = frozenset(
    ["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"]
    + [port + digit for port in ("COM", "LPT") for digit in "0123456789¹²³"]
)
LEFTOVER_NAMES = (".DS_Store", "Icon\r", ".localized")
LEFTOVER_PREFIXES = ("._", "~$")
OTHER_LEFTOVERS = ("Thumbs.db", "desktop.ini")
IGNORE_NAME = ".gitignore"
HOST_NAMES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".mcp.json", ".claude", IGNORE_NAME, ".git")


def nfc(name):
    """The form a name is stored and shown in."""
    return unicodedata.normalize("NFC", name)


def fold(name):
    """The form two names are compared in: NFC, then casefold."""
    return nfc(nfc(name).casefold())


def is_one_of(name, wanted):
    """Whether a name equals one of `wanted` after NFC and casefold."""
    return fold(name) in {fold(other) for other in wanted}


def is_leftover(name, also=()):
    """Whether a system wrote this name by itself; `also` adds exact names."""
    return name in LEFTOVER_NAMES or name.startswith(LEFTOVER_PREFIXES) or name in also


def refused_character(char):
    """Whether a character is a control, format, private, lone-half, line or paragraph one, or separates path parts."""
    return unicodedata.category(char) in REFUSED_CATEGORIES or char in PATH_SEPARATORS


def shown(name):
    """A name safe to print whatever it holds: NFC, each refused character a question mark, at most the limit long."""
    text = "".join("?" if refused_character(char) else char for char in nfc(name))
    return text if len(text) <= NAME_LIMIT else text[:NAME_LIMIT - 1] + "…"


def problem(name, refused_names=()):
    """The code a name is refused by, or None. `refused_names` are compared after NFC and casefold."""
    text = nfc(name)
    if text in ("", ".", ".."):
        return "name_empty"
    if any(refused_character(char) for char in text):
        return "name_characters"
    if len(text) > NAME_LIMIT:
        return "name_too_long"
    if ":" in text:
        return "name_colon"
    if text[-1] in ". ":
        return "name_trailing"
    if text.split(".")[0].rstrip(" ").upper() in DEVICE_NAMES:
        return "name_device"
    if is_one_of(text, refused_names):
        return "instruction_name"
    return None


def check(name, refused_names=()):
    """The name in the form it is stored in, or its refusal."""
    code = problem(name, refused_names)
    if code:
        raise Refusal(code, name=shown(name))
    return nfc(name)


def collisions(raw_names):
    """The raw names that equal another of them after NFC and casefold."""
    groups = {}
    for name in raw_names:
        groups.setdefault(fold(name), []).append(name)
    return {name for group in groups.values() if len(group) > 1 for name in group}
