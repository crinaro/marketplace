"""The words and phrases a wording suggestion names (dev 1269). Every one is a suggestion: `BRAND.md` and the person decide.

A word is a tuple of its forms, the first being its name; every tense is written out, because a stem would also match words nobody meant.
`PLAIN` words rarely earn their place. `WEIGH` words have an ordinary use ("landscape architecture"), so the suggestion says so.
"""

PLAIN = (
    ("spearhead", "spearheads", "spearheaded", "spearheading"),
    ("revolutionize", "revolutionizes", "revolutionized", "revolutionizing"),
    ("synergy", "synergies", "synergistic", "synergize", "synergizes", "synergized", "synergizing"),
    ("utilize", "utilizes", "utilized", "utilizing"),
    ("delve", "delves", "delved", "delving"),
    ("passionate", "passionately"),
    ("results-driven", "result-driven", "results-oriented", "result-oriented"),
    ("detail-oriented", "details-oriented", "detail-driven", "details-driven"),
    ("proven track record", "proven track records"),
    ("thought leader", "thought leaders", "thought leadership"),
    ("fast-paced environment", "fast-paced environments"),
    ("visionary", "visionaries"),
    ("tapestry", "tapestries"),
    ("strong communicator", "strong communicators"),
    ("thrive in ambiguity", "thrives in ambiguity", "thrived in ambiguity", "thriving in ambiguity"),
    ("welcome to my portfolio", "welcome to my website", "welcome to my site"),
)
WEIGH = (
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

# rule name -> (what a reader is told, what to do)
RULES = {
    "em-dash": ("em-dash", "use a period or a comma"),
    "en-dash": ("en-dash used as a dash", "use a period or a comma"),
    "dash": ("hyphen used as a dash", "use a period or a comma"),
    "semicolon": ("semicolon", "make it two sentences"),
    "exclamation": ("exclamation point", "use a period"),
    "word": ("worn-out wording", "say it plainly"),
    "weigh": ("word to weigh", "say it plainly unless this is its ordinary use"),
    "not-just": ("\"not just X but Y\"", "say what it is"),
    "threes": ("groups of three", "more than one on this page; keep one at most"),
    "ing-ending": ("an \"-ing\" ending", "give the result its own sentence, or its number"),
    "no-number": ("bullet with no number", "add the number, if there is one"),
    "pronoun": ("\"I\" or \"my\" in a bullet", "start on the verb"),
    "adjectives": ("stacked adjectives", "keep the one that matters"),
}
