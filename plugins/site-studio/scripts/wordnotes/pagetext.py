"""What on a page is prose (dev 1269): everything else is blanked, so the text keeps its length and its line numbers.

    prose(text, path)      a Markdown or HTML source with these blanked: code, links and addresses, tokens, HTML tags, character entities,
                           quoted words, block quotes and `:::quote` blocks (someone else's words), and front matter other than the keys in `_KEY`.
                           In a heading or a page title only the dashes are blanked: there a dash is a separator, not a sentence.
"""
import re

BLANK = "\ue000"            # not a word character, not a space, not punctuation: a blanked span can neither match nor join two halves

_FRONT = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.S)
_KEY = re.compile(r"^(?:title|summary|description|tagline|subtitle|caption|intro):[ \t]*")
_DASHES = re.compile(r"[—–]|(?<=\s)--?(?=\s)")
_MARKDOWN = tuple(re.compile(p, f) for p, f in (
    (r"^(```|~~~).*?(?:^\1[ \t]*$|\Z)", re.M | re.S),
    (r"^:::quotes?\b.*?(?:^:::[ \t]*$|\Z)", re.M | re.S),
    (r"^[ \t]*>.*$", re.M),
    (r"(?<=\|)[ \t]*[-–—]+[ \t]*(?=\|)", 0),        # an empty table cell, or a table rule
    (r"`[^`\n]+`", 0),
    (r"!(?=\[)", 0),
    (r"(?<=\])\([^()\s]*(?:\([^()\s]*\)[^()\s]*)*", 0),
))
_HTML = tuple(re.compile(p, re.I | re.S) for p in (
    r"<(script|style|blockquote|q|code|pre|svg)\b.*?</\1\s*>", r"<!--.*?-->", r"<[!/a-z][^>]*>"))
_BOTH = tuple(re.compile(p, re.I) for p in (
    r"\{\{[^{}\n]*\}\}", r"&(?:#\d+|#x[0-9a-f]+|[a-z][a-z0-9]*);", r"<!--.*?-->",
    r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+", r"\b(?:https?://|www\.)[^\s<>)\"']+",
    r"\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|io|ai|co|edu|gov|dev)\b(?:/[^\s<>)\"']*)?"))
_QUOTED = tuple(re.compile(p) for p in (
    r"“[^“”]*”",
    r"(?:(?<=^)|(?<=[\s(\[/—–-]))\"(?=\S)[^\"\n]*(?<=\S)\"",
    r"(?:(?<=^)|(?<=[\s(\[/—–-]))‘(?=[^\W\d])[^‘]*?(?<=\S)’(?!\w)",
))
_HEADING_HTML = re.compile(r"<(title|h[1-6])\b.*?</\1\s*>", re.I | re.S)
_HEADING_MD = re.compile(r"^#{1,6}[ \t].*$", re.M)


def _blank(text):
    return re.sub(r"\S", BLANK, text)


def _front(block):
    """Front matter with every key and every value that is not a sentence blanked."""
    out = []
    for line in block.split("\n"):
        m = _KEY.match(line)
        out.append(_blank(line[:m.end()]) + _DASHES.sub(BLANK, line[m.end():].replace("\"", " ")) if m else _blank(line))
    return "\n".join(out)


def prose(text, path):
    html = path.lower().endswith((".html", ".htm"))
    head = ""
    if not html:
        m = _FRONT.match(text)
        if m:
            head, text = _front(m.group(0)), text[m.end():]
    text = (_HEADING_HTML if html else _HEADING_MD).sub(lambda m: _DASHES.sub(BLANK, m.group(0)), text)
    for pattern in (_HTML if html else _MARKDOWN) + _BOTH:
        text = pattern.sub(lambda m: _blank(m.group(0)), text)
    parts = re.split(r"(\n[ \t]*\n)", text)
    for pattern in _QUOTED:
        parts = [pattern.sub(lambda m: _blank(m.group(0)), p) for p in parts]
    return head + "".join(parts)
