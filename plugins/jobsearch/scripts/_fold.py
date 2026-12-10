"""_fold: a name's letters in their base form, for the ids made from it (jobsearch 0.99.0, dev 1160 / public 341).

An id is made of `a-z`, `0-9` and `-`. Before 0.99.0 every id-maker dropped any other character, so a company named with a leading accented or macron letter lost that letter
(`Ōkami Ltd` -> `kami-ltd`): an id that does not resemble the name. `ascii_fold` decomposes the text (Unicode NFKD, UAX #15) and drops the combining marks, so the letter is kept in
its base form (`Ōkami Ltd` -> `okami ltd`). A letter with no Latin base form (Cyrillic, Greek, CJK) is left as it is, and the id-maker drops it as before: transliteration is not
attempted, and a name with no Latin letter or digit is still refused by the caller.

Only ids are folded. A search for the name (the status-mail query, dev 1161) keeps the name exactly as written, because the mailbox matches it as written. Python 3.9+, standard library only."""

import re
import unicodedata

_NOT_ID = re.compile(r"[^a-z0-9]+")


def ascii_fold(text):
    """`text` with every character decomposed (NFKD) and its combining marks removed, case-folded. `None` is `""`."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def id_slug(text, limit=None):
    """An id fragment from `text`: folded (`ascii_fold`), runs of anything but `a-z`/`0-9` made one `-`, trimmed, cut to `limit` characters when one is given."""
    slug = _NOT_ID.sub("-", ascii_fold(text)).strip("-")
    return slug[:limit].strip("-") if limit else slug
