"""Words that say nothing, where a person's own statement is what is recorded (design 5.4; RDC-4, RDC-5, RDC-11).

"I don't know" is an answer where the record has a place for it. It is no role that agreed, no approval and no confirmation.
`says_nothing` looks at a whole text: it is one only when there is nothing in it besides. `names_nothing` is for a text that
names a role, an account or a service, where such a phrase anywhere means that none was named. Both know English phrases alone,
so they are a floor: what they do not know, the person still reads in the prompt.
"""

import re
import unicodedata

# How a text says nothing: a whole one that is one of these, after the openings and before the endings people put round them.
OPENING = r"(?:(?:sorry|well|hm+|um+|uh|er|honestly|actually|really|to be honest|i think|i guess|i am|im|ive|weve|we|i)\s)*"
KNOWING = (r"(?:(?:do not|dont|did not|didnt|does not|doesnt|can not|cannot|cant|could not|couldnt)\s(?:(?:really|actually|even|"
           r"honestly)\s)?(?:know|recall|remember|say|tell)|dunno|idk|(?:(?:have|got|has) )?no (?:idea|clue)|"
           r"(?:have not|havent|hasnt) (?:got )?(?:a|any|the (?:faintest|slightest)) (?:clue|idea)|who knows|beats me|"
           r"not that (?:i|we) know of|not (?:sure|certain|known|clear)|unknown|unsure|uncertain|undecided)")
DECLINING = (r"(?:(?:(?:would|id|d)\s)?rather not(?: say)?|(?:would )?prefer not(?: to)?(?: say)?|no comment|no answer|"
             r"(?:will|ill|(?:(?:will|ill|would) )?have to|need to) (?:ask|find out|check))")
ENDING = (r"(?:\s(?:yet|sorry|either|really|right now|at the moment|for sure|at all|exactly|first|who|which|what|that|this|it))*")
WHOLE = re.compile("%s(?:%s|%s)%s" % (OPENING, KNOWING, DECLINING, ENDING))
BARE = frozenset(("", "nobody", "no one", "noone", "none", "nothing", "n a", "na", "nil", "null", "x", "xx", "xxx", "tbd", "tba",
                  "to be determined", "to be confirmed", "someone", "somebody", "anyone", "anybody", "whoever", "unspecified",
                  "not applicable", "not available", "skip", "pass", "blank", "empty", "other", "something else",
                  "tbc", "unk", "n k", "nk", "pending", "who knows", "beats me"))
# Anywhere in a text that has to name something.
INSIDE = re.compile(r"\b(?:%s|rather not say|prefer not to say|nobody|no one|to be (?:determined|confirmed)|tbd|tba|tbc)\b"
                    % KNOWING)
APOSTROPHES = re.compile("['`\u2018\u2019\u02bc\u00b4]")
WORD = re.compile(r"[^\W_]+")


def plain(text):
    """A text's words alone: folded, an apostrophe dropped, anything else that is no letter or digit a space."""
    return " ".join(WORD.findall(APOSTROPHES.sub("", unicodedata.normalize("NFKC", APOSTROPHES.sub("", text)).casefold())))


def says_nothing(text):
    """Whether a text holds nothing but that its speaker does not know, or will not say."""
    said = plain(text)
    return said in BARE or WHOLE.fullmatch(said) is not None


def names_nothing(text):
    """Whether a text that has to name somebody or something names none."""
    return says_nothing(text) or INSIDE.search(plain(text)) is not None
