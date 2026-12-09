"""Stored text is clean (design 5.3), what a label may hold (8.2), and the IDs the store gives out (5.5).

One function, `clean`, decides for every free text any caller writes. It refuses and never repairs, so what a person
approves is what is stored. `label` is the one place that changes text: it makes curly quotes and dashes straight, as 8.2
asks, before the same check. The refused characters are a fixed table rather than the running Python's own data, so a
store written by one Python opens in another.
"""

import hashlib
import re
import unicodedata

from readiness.refusal import Refusal

LABEL_LIMIT = 60
SUMMARY_WORDS = 6
LABEL_MARKS = "-.,&'()/+:#_"

REFUSED = (
    ("control", ((0x00, 0x1F), (0x7F, 0x9F))),
    ("line_separator", ((0x2028, 0x2029),)),
    ("format", (
        (0xAD, 0xAD), (0x600, 0x605), (0x61C, 0x61C), (0x6DD, 0x6DD), (0x70F, 0x70F), (0x890, 0x891), (0x8E2, 0x8E2),
        (0x180E, 0x180E), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x2064), (0x2066, 0x206F), (0xFEFF, 0xFEFF),
        (0xFFF9, 0xFFFB), (0x110BD, 0x110BD), (0x110CD, 0x110CD), (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3),
        (0x1D173, 0x1D17A))),
    ("tag", ((0xE0000, 0xE007F),)),
    ("surrogate", ((0xD800, 0xDFFF),)),
    ("private_use", ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))),
)
BAD_CHARACTER = re.compile(
    "[\x00-\x1f\x7f-\x9f\u2028-\u2029\xad\u0600-\u0605\u061c\u06dd\u070f\u0890-\u0891\u08e2\u180e"
    "\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufeff\ufff9-\ufffb\U000110bd\U000110cd"
    "\U00013430-\U0001343f\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e007f"
    "\ud800-\udfff\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]")
UNSEEN_MARK = re.compile("[\u034f\u17b4\u17b5\u180b-\u180d\ufe00-\ufe0f\U000e0100-\U000e01ef]")
STRAIGHT = {
    0x2018: "'", 0x2019: "'", 0x201A: "'", 0x201B: "'", 0x2032: "'", 0x02BC: "'",
    0x201C: '"', 0x201D: '"', 0x201E: '"', 0x201F: '"', 0x2033: '"',
    0x2010: "-", 0x2011: "-", 0x2012: "-", 0x2013: "-", 0x2014: "-", 0x2015: "-", 0x2212: "-",
}
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*")

ID_PREFIXES = {
    "source": "S", "question": "AQ", "objection": "QC", "answer": "A", "subject": "P", "point": "X", "token": "T",
    "dispatch": "D", "finding": "F", "challenge": "C", "instruction": "N", "import": "I", "draft": "L",
}
ID_LIMIT = 999999


def refused_kind(character):
    """Which refused group a character is in, or None."""
    code = ord(character)
    for kind, ranges in REFUSED:
        if any(first <= code <= last for first, last in ranges):
            return kind
    return None


def clean(text, limit, many_lines=False):
    """`text` unchanged, or a refusal: not text, empty, over `limit` characters, a refused character, or not NFC.

    `many_lines` is for answers: U+000A alone is then allowed.
    """
    if type(text) is not str:
        raise Refusal("text_wrong_type")
    if not text.strip():
        raise Refusal("text_empty")
    if len(text) > limit:
        raise Refusal("text_too_long", limit=limit, length=len(text))
    for found in BAD_CHARACTER.finditer(text):
        if not (many_lines and found.group() == "\n"):
            raise Refusal("text_bad_character", at=found.start(), code_point="U+%04X" % ord(found.group()),
                          kind=refused_kind(found.group()))
    if unicodedata.normalize("NFC", text) != text:
        raise Refusal("text_not_nfc")
    return text


def label(text):
    """A label as it is stored: straight quotes and dashes, letters, digits, spaces and 8.2's marks, 60 characters."""
    if type(text) is not str:
        raise Refusal("text_wrong_type")
    text = clean(text.translate(STRAIGHT), LABEL_LIMIT)
    after_letter = False
    for at, character in enumerate(text):
        group = unicodedata.category(character)
        joins = group in ("Mn", "Mc") and after_letter and not UNSEEN_MARK.match(character)
        if not (group[0] == "L" or group == "Nd" or joins or character == " " or character in LABEL_MARKS):
            raise Refusal("label_bad_character", at=at, code_point="U+%04X" % ord(character))
        after_letter = group[0] == "L" or joins
    if "//" in text or "www." in text.casefold():
        raise Refusal("label_looks_like_a_link")
    return text


def words(text):
    """The words of a text: runs of letters and digits, an apostrophe inside one kept."""
    return WORD.findall(text.translate(STRAIGHT))


def short_label(text):
    """A label of the summary: a label, and at most six words however they are joined (7.5)."""
    text = label(text)
    if len(words(text)) > SUMMARY_WORDS:
        raise Refusal("label_too_many_words", limit=SUMMARY_WORDS, count=len(words(text)))
    return text


def label_id(text):
    """The stable ID of a label (RDC-18, store part): one ID for one label however it was cased or spaced."""
    plain = unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", label(text)).casefold())
    plain = re.sub(r"\s*([-/&+:,])\s*", r"\1", " ".join(plain.split())).rstrip(" .,:")
    if not plain:
        raise Refusal("label_has_no_name")
    return "n" + hashlib.sha256(plain.encode("utf-8")).hexdigest()[:16]


def make_id(kind, number):
    """The ID of the `number`th thing of a kind, such as S-04; the caller counts."""
    if type(number) is not int or not 1 <= number <= ID_LIMIT:
        raise Refusal("id_out_of_range")
    return "%s-%02d" % (ID_PREFIXES[kind], number)


def id_pattern(*kinds):
    """The pattern text of these kinds' IDs, unanchored."""
    return "(?:%s)-(?:0[1-9]|[1-9][0-9]{1,5})" % "|".join(ID_PREFIXES[kind] for kind in kinds)
