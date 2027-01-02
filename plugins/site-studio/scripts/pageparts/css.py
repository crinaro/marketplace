"""css: what a value may be in a quoted `style`, and where in it the value may stand (design-site-studio-full-site section 4.6, dev 1293; schema 14).

Nothing is escaped here: no escaping makes a wrong CSS value safe. A value is one of the few kinds listed below, or it is refused.

STABLE SIGNATURES:

  value_fault(plain)           -> what is wrong with the plain text `plain` as a CSS value, or None. It is one or more of these, with one space between them: a `#`
                                  colour of 3, 4, 6 or 8 digits; a number with an optional unit or `%`; a word of letters and hyphens; `var(--name)`; and
                                  `rgb()`, `rgba()`, `hsl()`, `hsla()`, `oklch()`, `oklab()` holding numbers, `%`, `deg`, commas, spaces and `/`.
  place_fault(chars)           -> (owner, what is wrong) for the first value that stands where none may, or None. `chars` is the whole `style` with its
                                  character references read, as [(character, owner)]: `owner` is None for what the page wrote, and for a value any
                                  object that tells it from the next. A value stands after `name:` in a declaration, and what the page wrote in that
                                  declaration, before and after it, holds no quote, bracket, backslash or comment: `url` in front of `(` makes an address.
  ALLOWED                      the kinds, in words, for a refusal's fix.

A declaration ends at a `;` outside every quote, bracket and comment. Where a browser would end one of those sooner (a line end in a quote, a bracket of
another kind), this reader goes on, so the value is found in the longer declaration, which holds the quote or the bracket, and is refused."""

import re

_NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
_ONE = re.compile(r"#(?:[0-9A-Fa-f]{8}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3,4})|" + _NUMBER + r"(?:%|[A-Za-z]+)?|var\(--[A-Za-z0-9_-]+\)"
                  r"|(?:rgba?|hsla?|oklch|oklab)\((?=[^)]*[0-9])(?:[0-9.,%/ +-]|deg)+\)|-?[A-Za-z][A-Za-z-]*")
_NAMED = re.compile(r"[ \t\n\f\r]*-{0,2}[A-Za-z][A-Za-z0-9_-]*[ \t\n\f\r]*:")
_CLOSES = {"(": ")", "[": "]", "{": "}"}
ALLOWED = "a colour such as #1a2b3c, a number with its unit, plain words, var(--name), or rgb(), hsl(), oklch() and their like with numbers in them"


def value_fault(plain):
    """See the module docstring."""
    if not plain:
        return "it is empty"
    at = 0
    while True:
        m = _ONE.match(plain, at)
        if m and m.end() == len(plain):
            return None
        if not m or plain[m.end()] != " ":
            return "%r is none of the values a style takes" % plain[at:]
        at = m.end() + 1


def _declarations(chars):
    """`chars` cut at each `;` outside quotes, brackets and comments."""
    out, closers, quote, i = [[]], [], "", 0
    while i < len(chars):
        c = chars[i][0]
        after = chars[i + 1][0] if i + 1 < len(chars) else ""
        taken = 1
        if c == "\\":
            taken = 2
        elif quote == "*":
            if c == "*" and after == "/":
                quote, taken = "", 2
        elif quote:
            if c == quote:
                quote = ""
            elif c in "\n\f\r":             # a browser ends the quote here, and its own end opens another: nothing after it is sure
                return out[:-1] + [out[-1] + chars[i:]]
        elif c == "/" and after == "*":
            quote, taken = "*", 2
        elif c in "\"'":
            quote = c
        elif c in _CLOSES:
            closers.append(_CLOSES[c])
        elif closers and c == closers[-1]:
            closers.pop()
        elif c == ";" and not closers:
            out.append([])
            i += 1
            continue
        out[-1].extend(chars[i:i + taken])
        i += taken
    return out


def place_fault(chars):
    """See the module docstring."""
    for declaration in _declarations(chars):
        first = next((n for n, (_c, owner) in enumerate(declaration) if owner is not None), None)
        if first is None:
            continue
        owner = declaration[first][1]
        before, after = ("".join(c for c, who in part if who is None) for part in (declaration[:first], declaration[first:]))
        if re.search(r"[\"'()\[\]{}\\]", before + after) or "/*" in before or "/*" in after or "*/" in before or "*/" in after:
            return owner, "the page wrote a quote, a bracket, a backslash or a comment in the same declaration"
        if not _NAMED.match(before):
            return owner, "it stands before the \"name:\" of a declaration"
    return None
