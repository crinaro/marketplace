"""c_level: the titles a C-level title that names several functions stands for (jobsearch 0.97.0, dev 1142 part 3; docs/design-jobsearch-0.97.0.md 3.5, 3.9).

"Chief Technology & Information Officer" is a Chief Technology Officer role to an owner who targets that title, so the first look judges the title as the
titles it stands for. `components` splits on ` & `, ` and `, `/` and `,`, expands a bare abbreviation (`CTO / CIO`), and rebuilds each piece as
`chief <function> officer` (lower case). A title with no `chief` word and no C-level abbreviation is never split, and a title that names one function
yields nothing (the whole title is the only reading). The caller is `profile._matching_target`, the one function that decides the title clause for the
screen (`_title_rule`) and the feed poller (`title_matches`).

Takes a title; imports nothing but `re`. Python 3.9+, standard library only."""

import re

ABBREVIATIONS = {"cto": "chief technology officer", "cio": "chief information officer", "cdo": "chief data officer",
                 "ciso": "chief information security officer", "cpo": "chief product officer",
                 "cdao": "chief data and analytics officer"}
_SPLIT = re.compile(r"\s+&\s+|\s+and\s+|/|,|&", re.IGNORECASE)


def components(title):
    """The component titles of a C-level `title`, each rebuilt as `chief <function> officer` (lower case), or [] when it is not a C-level title or
    names one function only. A bare abbreviation is expanded first, and a piece that lacks `chief` or `officer` gets it."""
    text = str(title or "")
    words = re.findall(r"[a-z]+", text.casefold())
    if "chief" not in words and not any(w in ABBREVIATIONS for w in words):
        return []
    out = []
    for piece in _SPLIT.split(text):
        toks = re.findall(r"[a-z]+", piece.casefold())
        if len(toks) == 1 and toks[0] in ABBREVIATIONS:
            out.append(ABBREVIATIONS[toks[0]])
            continue
        function = [w for w in toks if w not in ("chief", "officer")]
        if function:
            out.append("chief %s officer" % " ".join(function))
    return out if len(out) > 1 else []
