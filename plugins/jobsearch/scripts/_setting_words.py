"""_setting_words: the words a work-setting text carries, in ONE place (jobsearch 0.96.0, dev 1118, 1117; docs/design-jobsearch-0.96.0.md 2D).

A posting's setting text ("Remote or hybrid", "On-site", "Hybrid, 3 days in office") names zero, one or several of three
settings. Three readers ask which: `recording.reads.type_from_setting` (what `location.type` a JD read states),
`admission.setting_candidates` (which settings a CONTESTED posting could be, each screened as if it were the stated one), and
`capture_identity.identity.title_core` (a trailing " - Remote in ..." is a setting, not part of the role). They share these words,
so a word added here reaches all three and the screen can never read a different vocabulary from the reader.

Core file: standard library only. Matching is by substring on the case-folded text, exactly as `type_from_setting` always did."""

REMOTE = ("remote", "telecommut", "work from home", "work-from-home", "wfh", "work from anywhere")
HYBRID = ("hybrid",)
ONSITE = ("on-site", "onsite", "on site", "in-office", "in office", "in-person", "in person")
SETTINGS = ("remote", "hybrid", "onsite")
_WORDS = {"remote": REMOTE, "hybrid": HYBRID, "onsite": ONSITE}


def carries(text):
    """`(remote, hybrid, onsite)`: which of the three settings `text` has a word for."""
    low = str(text or "").casefold()
    return tuple(any(w in low for w in _WORDS[s]) for s in SETTINGS)


def candidates(text):
    """The settings `text` carries, in `SETTINGS` order: `("remote", "hybrid")` for "Remote or hybrid", `()` for a text with no
    setting word at all."""
    return tuple(s for s, has in zip(SETTINGS, carries(text)) if has)


def leading(text):
    """The setting word `text` STARTS with (after leading space), or None: how a title suffix ("Remote in Austin") is told from a
    word that merely begins with one ("Remotely Sensed Imagery")."""
    low = str(text or "").casefold().lstrip()
    return next((w for s in SETTINGS for w in _WORDS[s] if low.startswith(w)), None)
