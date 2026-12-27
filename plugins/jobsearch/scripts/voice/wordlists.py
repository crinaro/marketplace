"""The writing-voice lists and limits, and the settings a profile puts over them (jobsearch 0.104.0; dev 1260; design sections 3 and 4).

ONE HOME. The lists are written here and nowhere else: the writer agents read them from `profile.py --writing` (`block_rows`), the check compiles them
(`voice/wording.py`), and the tests are driven from them. Moving a word from noted to refused is moving its line from `NOTE_WORDS` to `FAIL_WORDS`.

THE NOTATION. A phrase is a template: `(a|b)` is one of them, `[a|b]` is one of them or nothing. `expand(template)` lists every plain phrase it stands
for. A word is a tuple of its forms, the first being its name; every tense is written out, because a stem would also match words nobody banned.

    voice_rules(config)     the settings in force: a dict (keys below). Never raises on a malformed value: it fills `problems`, which the callers print
        `off`               rule names the person turned off (`writing.voice.off`)
        `allowed`           `writing.allowed_words`: words, phrases or names every rule skips
        `banned`            `writing.banned_characters`. A list that is there ALONE decides the em-dash, so an emptied one leaves it off; with no such key
                            the default (`—`) applies
        `target_words`      the letter's target (`writing.cover_letter_target_body_words`), or None
        `reachout`          `network.reachout_max_words`: a first LinkedIn message (75 when absent)
        `caps`              `communications.constraints_by_medium`
        `problems`          each value that is there and cannot be read, an unknown rule name included: loud, never ignored
    block_rows(rules)       the rows `profile.py --writing` prints
    say(finding)            one finding as one line

Standard library only; imports nothing of the plugin. Python 3.9+."""

import itertools
import re

OPENERS = (
    "I hope this [message|email|note] finds you",
    "I hope (you're|you are) [doing] well",
    "I hope your week is",
    "(I am|I'm) writing to (express|apply)",
    "I was (thrilled|excited|delighted) to",
    "As a (seasoned|results-driven|passionate)",
)
CLOSERS = (
    "Thank you for your (time|consideration)",
    "[I] look forward to hearing",
    "looking forward to hearing",
    "I look forward to the opportunity",
    "how my skills align",
)
FLATTERY = (
    "(incredible|inspiring|impressive|amazing) journey",
    "truly (inspiring|inspired)",
    "(I'm|I am) a huge fan of",
)
FAIL_WORDS = (
    ("spearhead", "spearheads", "spearheaded", "spearheading"),
    ("revolutionize", "revolutionizes", "revolutionized", "revolutionizing"),
    ("synergize", "synergizes", "synergized", "synergizing"),
    ("synergy", "synergies", "synergistic"),
    ("utilize", "utilizes", "utilized", "utilizing"),
    ("delve", "delves", "delved", "delving"),
    ("passionate", "passionately"),
    ("results-driven", "result-driven"),
    ("results-oriented", "result-oriented"),
    ("detail-driven", "details-driven"),
    ("detail-oriented", "details-oriented"),
    ("proven track record", "proven track records"),
    ("thought leader", "thought leaders"),
    ("thought leadership",),
    ("fast-paced environment", "fast-paced environments"),
    ("visionary", "visionaries"),
    ("tapestry", "tapestries"),
    ("strong communicator", "strong communicators"),
    ("thrive in ambiguity", "thrives in ambiguity", "thrived in ambiguity", "thriving in ambiguity"),
)
NOTE_WORDS = (
    ("orchestrate", "orchestrates", "orchestrated", "orchestrating"),
    ("champion", "champions", "championed", "championing"),
    ("leverage", "leverages", "leveraged", "leveraging"),
    ("foster", "fosters", "fostered", "fostering"),
    ("cultivate", "cultivates", "cultivated", "cultivating"),
    ("navigate", "navigates", "navigated", "navigating"),
    ("dynamic", "dynamics"),
    ("meticulous", "meticulously"),
    ("landscape", "landscapes"),
    ("testament", "testaments"),
    ("pivotal",),
    ("crucial", "crucially"),
    ("robust", "robustly"),
    ("seamless", "seamlessly"),
    ("realm", "realms"),
    ("showcase", "showcases", "showcased", "showcasing"),
    ("elevate", "elevates", "elevated", "elevating"),
    ("underscore", "underscores", "underscored", "underscoring"),
    ("boast", "boasts", "boasted", "boasting"),
    ("track record", "track records"),
)

# rule name -> what a reader is told. The names are what `writing.voice.off` takes.
RULES = {
    "em-dash": "em-dash",
    "en-dash": "en-dash used as a dash",
    "dash": "hyphen used as a dash",
    "semicolon": "semicolon",
    "exclamation": "exclamation point",
    "stock-opener": "stock opener",
    "stock-closer": "stock closer",
    "flattery": "flattery",
    "word": "word to drop",
    "bold": "bold text",
    "length": "length",
    "paragraphs": "paragraphs",
    "note-word": "word to weigh",
    "not-just": "\"not just X but Y\"",
    "tricolon": "groups of three",
    "ing-ending": "an \"-ing\" ending",
    "contraction": "contractions",
    "sentences": "sentences",
    "short-letter": "short letter",
    "no-number": "no number",
    "pronoun": "pronoun",
    "stacked-adjectives": "stacked adjectives",
}
BANNED = "banned-character"             # any other character in `writing.banned_characters`; the list itself turns it on and off
LANGUAGE = "language"
LABELS = dict(RULES, **{BANNED: "banned character", LANGUAGE: "language"})

EM_DASH = "—"
FIRST_LINKEDIN = ("linkedin-message", "linkedin-inmail")
REACHOUT_DEFAULT, REACHOUT_BOUNDS = 75, (25, 200)       # `config_keys.NETWORK_REACHOUT_MAX_WORDS`'s, held equal by tests/voice/test_wordlists.py
OVER_FACTOR, UNDER_FACTOR = 1.25, 0.8
MAX_PARAGRAPHS = 3
MAX_SENTENCES = 4
CONTRACTION_OVER_WORDS = 40

_CHOICE = re.compile(r"\(([^()]*)\)|\[([^\[\]]*)\]")


def expand(template):
    """Every plain phrase `template` stands for, in order."""
    parts, at = [], 0
    for m in _CHOICE.finditer(template):
        parts.append([template[at:m.start()]])
        parts.append(m.group(1).split("|") if m.group(1) is not None else [""] + m.group(2).split("|"))
        at = m.end()
    parts.append([template[at:]])
    return [" ".join("".join(p).split()) for p in itertools.product(*parts)]


def _list_of_text(value, name, bad):
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        bad("%s is not a list of non-empty text" % name)
    return [x for x in value if isinstance(x, str) and x.strip()] if isinstance(value, list) else []


def _off(writing, bad):
    voice = writing.get("voice")
    if voice is None:
        return []
    if not isinstance(voice, dict):
        bad("writing.voice is not an object (want {\"off\": [rule names]})")
        return []
    for key in voice:
        if key != "off" and not str(key).startswith("_"):
            bad("writing.voice.%s is not a setting (the one setting is \"off\")" % key)
    out = []
    for name in _list_of_text(voice.get("off"), "writing.voice.off", bad):
        if name not in RULES:
            bad("writing.voice.off names \"%s\", which is not a rule (the rules: %s)" % (name, ", ".join(RULES)))
        elif name == "em-dash" and "banned_characters" in writing:
            bad("writing.voice.off names \"em-dash\", but writing.banned_characters decides it; add or remove the character there")
        else:
            out.append(name)
    return out


def _block(config, key):
    value = config.get(key) if isinstance(config, dict) else None
    return value if isinstance(value, dict) else {}


def voice_rules(config):
    """The settings in force; see the module docstring."""
    problems = []
    writing = _block(config, "writing")
    reachout = _block(config, "network").get("reachout_max_words", REACHOUT_DEFAULT)
    if not isinstance(reachout, int) or isinstance(reachout, bool) or not REACHOUT_BOUNDS[0] <= reachout <= REACHOUT_BOUNDS[1]:
        problems.append("network.reachout_max_words is not a whole number from %d to %d" % REACHOUT_BOUNDS)
        reachout = REACHOUT_DEFAULT
    target = writing.get("cover_letter_target_body_words")
    chars = writing.get("banned_characters")
    caps = _block(_block(config, "communications"), "constraints_by_medium")
    return {
        "off": _off(writing, problems.append),
        "allowed": _list_of_text(writing.get("allowed_words"), "writing.allowed_words", problems.append),
        # a list of another shape is `letters.rules`' own problem line; what is readable in it still counts
        "banned": [EM_DASH] if chars is None else [c for c in chars if isinstance(c, str) and c] if isinstance(chars, list) else [],
        "target_words": target if isinstance(target, int) and not isinstance(target, bool) else None,
        "reachout": reachout,
        "caps": {m: c for m, c in caps.items() if isinstance(c, dict)},
        "problems": problems,
    }


def cap(rules, medium, key):
    """`max_words` or `max_chars` of a medium as the profile sets it, or None."""
    value = rules["caps"].get(medium, {}).get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def word_limit(rules, medium, first):
    """The word limit of a message, or None. A FIRST LinkedIn message takes the smaller of the reach-out cap and the medium's own; a reply, and a message
    nobody can place (`first` None), keep the medium's."""
    own = cap(rules, medium, "max_words")
    if medium in FIRST_LINKEDIN and first:
        return min(x for x in (rules["reachout"], own) if x is not None)
    return own


def say(finding):
    """One finding as one line, without its level."""
    _level, rule, quoted, todo = finding
    if rule in (BANNED, "em-dash"):
        return "%s \"%s\" %s" % (LABELS[BANNED], quoted, todo)
    if rule in ("length", "paragraphs", "short-letter", "sentences", LANGUAGE):
        return todo
    return "%s \"%s\"; %s" % (LABELS[rule], quoted, todo) if quoted else "%s; %s" % (LABELS[rule], todo)


def block_rows(rules):
    """[(label, [lines])] for `profile.py --writing`: the lists and limits a writer reads instead of keeping a copy."""
    limits = ["first LinkedIn message or InMail: %d words" % word_limit(rules, "linkedin-message", True)]
    limits += ["%s: %s" % (m + " (a reply)" * (m in FIRST_LINKEDIN), ", ".join("%d %s" % (c[k], unit) for k, unit in (("max_words", "words"), ("max_chars", "characters")) if k in c))
               for m, c in rules["caps"].items() if "max_words" in c or "max_chars" in c]
    limits.append("cover letter: at most %d paragraphs, greeting and closing not counted" % MAX_PARAGRAPHS)
    return [
        ("refused marks", ["em-dash" + (" (off)" if EM_DASH not in rules["banned"] else "") + ", a hyphen or en-dash used as a dash, semicolon, "
                                 "exclamation point, bold"]),
        ("refused openers", ["; ".join(OPENERS)]),
        ("refused closers", ["; ".join(CLOSERS)]),
        ("refused flattery", ["; ".join(FLATTERY)]),
        ("refused words", [", ".join(w[0] for w in FAIL_WORDS)]),
        ("words to avoid", [", ".join(w[0] for w in NOTE_WORDS)]),
        ("message limits", limits),
        ("allowed words", [", ".join(rules["allowed"]) or "none"]),
        ("rules turned off", [", ".join(rules["off"]) or "none"]),
    ]
