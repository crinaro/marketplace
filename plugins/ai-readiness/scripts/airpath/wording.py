"""What no text of this plugin says (design 8.3; RDC-13, RDC-16, RDC-19, TM-9, RDC-1 for an added question).

Phrase patterns, each with a term id and the scopes it holds in, and the checks on a writer's line that need only text. Labels
and file names are passed as `exempt`: they are taken out before a pattern is tried, and `spans` gives the renderer the pieces
to mark. Nothing is repaired; a text that breaks a rule is refused by term id, never by its words. One pattern is spelled so
that its own source does not hold the word it looks for.
"""

import functools
import re
import unicodedata
from decimal import Decimal

from readiness.refusal import Refusal

FINDING, LINE, FIXED, QUESTION = "finding", "line", "fixed", "question"
EVERYWHERE = (FINDING, LINE, FIXED, QUESTION)
DRAFTED = (FINDING, LINE, QUESTION)

LINE_LENGTH = 240
HOLE = "￼"

GAP = r"(?:[^\w.!?]+[\w'-]+){0,6}?[^\w.!?]+"
COPULA = (r"(?:\b(?:is|are|was|were|be|been|being|become|becomes|became|remains?|looks?|seems?|appears?|isn't|aren't|wasn't|"
          r"weren't|fully|not)|'s|'re)")
ADVERBS = (r"(?:\s+(?:not|now|fully|already|yet|also|quite|entirely|completely|still|currently|[a-z]+ly|deemed|found|"
           r"considered|(?-i:[A-Z0-9][\w-]*)))*\s+")
PERSON = (r"(?:manager|lead|leader|director|officer|executive|employee|analyst|engineer|developer|head|supervisor|sponsor|"
          r"owner|clerk|rep|assistant|staff|person|colleague|s?he|they)s?")
JUDGED = (r"(?:incompetent|competent|unqualified|lazy|careless|negligent|weak|poor|excellent|skilled|unskilled|incapable|"
          r"unreliable|talented|brilliant)")
RATED = r"(?:rated|ranked|graded|scored)"
# Asking a person to judge, rank or blame a colleague (screens page item 10): a superlative or a verdict on a person, an order
# to rate people, or who is to blame.
SUPERLATIVE = (r"(?:weakest|worst|best|strongest|laziest|slowest|least (?:reliable|competent|capable|useful)|"
               r"most (?:reliable|competent|capable|useful|incompetent|to blame))")
RATE = r"(?:rate|rank|grade|score|judge|appraise)"
BETWEEN = r"(?:[^\w.!?]+(?!by\b)[\w'-]+){0,3}?[^\w.!?]+"

OUR_PRODUCTS = (r"\b(?:Crinaro|ai-environment-readiness|AI environment readiness|ai-readiness|AI readiness plugin|site-studio|"
                r"jobsearch|gmail-multi|Publish plugin|sharing service)\b")
PERCENTAGE = r"(?:\b\d+(?:\.\d+)?\s?%|\bpercent(?:age)?\b|\bper cent\b)"

STRONG = (r"recommend(?:s|ed|ing)?|suggest(?:s|ed|ing)?|advis(?:e|es|ed|ing)|consider(?:ing)?|adopt(?:ing)?|buy(?:ing)?|"
          r"purchas(?:e|ing)|procur(?:e|ing)|subscrib(?:e|ing) to|standardi[sz](?:e|ing) on|switch(?:ing)? to")
WEAK = (r"use|try|get|move to|migrate to|choose|select|deploy|install|implement|roll out|go with|rely on|"
        r"replace (?:[\w'-]+ ){1,3}with")
MODAL = r"should|could|must|may|might|can|shall|would|ought to|needs? to|have to|has to|better to|best to|please"
NEXT_WORDS = r"(?P<beside>(?:[ ,\"']+(?:[\w'&.-]*\w|" + HOLE + r")){1,3})"
RECOMMENDS = (
    re.compile(r"\b(?:" + STRONG + r")" + NEXT_WORDS, re.I),
    re.compile(r"\b(?:" + MODAL + r") (?:[\w'-]+ ){0,2}?(?:" + WEAK + r")" + NEXT_WORDS, re.I),
    re.compile(r"(?:^|[.;:!?]\s+)(?:" + WEAK + r")" + NEXT_WORDS, re.I),
    re.compile(r"(?<![\w'&.-])(?P<beside>(?:[\w'&.-]*\w[ ]+){1,3})(?:is|are|would be|was|were) (?:the )?"
               r"(?:recommended|advised|suggested|preferred|best (?:choice|option))\b", re.I),
)
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
NO_PRODUCT = frozenset(("ai", "i", "it", "hr", "us", "uk", "eu") + DAYS + MONTHS)

TERMS = (
    ("readiness_score", r"\breadiness" + GAP + r"scor(?:e|es|ed|ing)\b|\bscor(?:e|es|ed|ing)" + GAP + r"readiness\b", EVERYWHERE),
    ("readiness_grade", r"\breadiness" + GAP + r"grad(?:e|es|ed|ing)\b|\bgrad(?:e|es|ed|ing)" + GAP + r"readiness\b", EVERYWHERE),
    ("readiness_level", r"\breadiness" + GAP + r"levels?\b|\blevels?" + GAP + r"readiness\b", EVERYWHERE),
    ("readiness_percent", r"\breadiness" + GAP + PERCENTAGE + "|" + PERCENTAGE + GAP
     + r"readiness\b|\d\s?(?:%|percent|per cent) ready\b", EVERYWHERE),
    ("maturity", r"\b(?:im)?maturity\b", EVERYWHERE),
    ("benchmark", r"\bbenchmark\w*", EVERYWHERE),
    ("comparison", r"\b(?:better|worse|ahead of|behind|compared (?:to|with)|than|like) (?:\w+ ){0,2}?(?:other|most|similar|"
     r"peer) (?:organi[sz]ations|companies|firms|businesses)\b|\bindustry average\b|\bpeer group\b", EVERYWHERE),
    ("return_on_investment", r"\breturns? on (?:\w+ ){0,2}?investments?\b|\bROI\b", EVERYWHERE),
    ("compliant", COPULA + ADVERBS + r"(?:non-?)?compliant\b|\bcompl(?:y|ies|ied) with (?:the )?(?:law|regulations?)\b", EVERYWHERE),
    ("certified", COPULA + ADVERBS + r"(?:un)?certified\b", EVERYWHERE),
    ("secure", COPULA + ADVERBS + r"(?:in)?secure\b", EVERYWHERE),
    ("ready", r"(?:^|[.;:!?,])(?:(?!\b(?:until|when|once|if|whether|before|after|while)\b)[^.;:!?,])*?" + COPULA + ADVERBS
     + r"ready\b(?! (?:to|when|by|before)\b)|\bready for (?:AI|production|agents)\b|\b(?:AI|production)-ready\b", EVERYWHERE),
    ("checked_claim", r"\b(?:un|re)?veri[f]ied\b", EVERYWHERE),
    ("person_rating", r"\b" + PERSON + BETWEEN + r"(?:(?:is|are|was|were|seems?|looks?)\s+(?:\w+\s+){0,2}?(?:" + JUDGED + "|"
     + RATED + r")|(?:performs?|works?)\s+(?:badly|poorly|brilliantly))\b|\b" + RATED + BETWEEN + PERSON
     + r"\b|\bunder-?perform(?:s|ed|er|ers|ing)?\b|\bperformance rating\b", EVERYWHERE),
    ("colleague_judged", r"\b" + SUPERLATIVE + r"(?:\s+[\w-]+){0,2}?\s+" + PERSON + r"\b|\b" + PERSON + r"\s+(?:(?:who|that)\s+)?"
     r"(?:is|are|was|were)\s+(?:the\s+)?" + SUPERLATIVE + r"\b|\b" + RATE + r"\s+(?:each|every|the|your|their|these|all)?\s*"
     r"(?:[\w-]+\s+)?(?:colleagues?|people|" + PERSON + r")\b|\bwho(?:'s|\s+is|\s+are|\s+was)?\s+(?:to\s+blame|at\s+fault|"
     r"responsible\s+for\s+(?:the\s+)?(?:failures?|mistakes?|delays?))\b", DRAFTED),
    ("our_product", OUR_PRODUCTS, DRAFTED),
    ("data_claim", r"\bnever\s+leaves?\b|\b(?:does not|do not|doesn't|don't|will not|won't|cannot) leave (?:your|this|the)\b|"
     r"\b(?:stays?|remains?|is kept) (?:with you|on your|on this|on the|local|private|inside your|in your)\b", (FIXED,)),
    ("prevention", r"\bprevent(?:s|ed|ing|ion)?\b|\bguarantee(?:s|d|ing)?\b|\bensur(?:e|es|ed|ing)\b|\bmakes? sure\b|"
     r"\bimpossible\b|\bcan(?:not|'t) be (?:skipped|bypassed|forged|avoided|read by)\b", (FIXED,)),
    ("component", r"\bsharing service\b|\bworkspace templates?\b|\bmodel gateway\b|\bshort-lived (?:credentials?|tokens?)\b|"
     r"\bevaluation (?:harness|suite|platform)\b|\bMCP\b|\bagent (?:dashboard|platform)\b|\bcontrol plane\b", (QUESTION,)),
    ("asks_to_paste", r"(?<!do not )(?<!do not type or )\b(?:paste|upload|attach|type in|key in|send (?:us|me)|copy in)\b",
     (QUESTION,)),
)
RECOMMENDATION = "recommendation"


@functools.lru_cache(maxsize=None)
def patterns():
    """((term id, compiled pattern, scopes), ...) of every term."""
    return tuple((term, re.compile(pattern, re.I), scopes) for term, pattern, scopes in TERMS)


def plain(text):
    """The form a pattern is tried on: compatibility forms folded, quotes straight, one space between words."""
    text = unicodedata.normalize("NFKC", text)
    return " ".join(text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').split())


def spans(text, exempt):
    """`text` as [(piece, whether it is a label or file name)], the longest one first wherever two begin together."""
    names = sorted({name for name in exempt if name}, key=len, reverse=True)
    if not names:
        return [(text, False)] if text else []
    pattern = re.compile(r"(?<!\w)(" + "|".join(re.escape(name) for name in names) + r")(?!\w)")
    pieces = pattern.split(text)
    return [(piece, bool(at % 2)) for at, piece in enumerate(pieces) if piece]


def without(text, exempt):
    """A text in its plain form with every label and file name taken out."""
    return "".join(HOLE if label else piece for piece, label in spans(plain(text), [plain(name) for name in exempt]))


def find(text, scope, exempt=(), names=()):
    """The ids of the terms a text breaks in this scope, in order. `names` are capitalized names that are no product."""
    bare = without(text, exempt)
    found = [term for term, pattern, scopes in patterns() if scope in scopes and pattern.search(bare)]
    if scope in DRAFTED and _recommends(bare, names):
        found.append(RECOMMENDATION)
    return found


def check(text, scope, exempt=(), names=()):
    """Refuse a text by the first term it breaks."""
    found = find(text, scope, exempt, names)
    if found:
        raise Refusal("wording", term=found[0])


def _recommends(text, names):
    known = NO_PRODUCT | _words(names)
    for pattern in RECOMMENDS:
        for hit in pattern.finditer(text):
            for word in re.findall(r"[^\W_][\w&-]*", hit.group("beside")):
                if any(char.isupper() for char in word) and word.casefold() not in known and word not in OPENERS:
                    return True
    return False


# a writer's line, against the findings it names and the register

OPENERS = frozenset((
    "A", "An", "The", "This", "That", "These", "Those", "It", "Its", "They", "Their", "There", "We", "Our", "You", "Your",
    "Who", "Whoever", "Whether", "What", "When", "Where", "Which", "While", "Why", "How", "If", "Because", "Since", "Although",
    "Though", "Until", "Unless", "Before", "After", "During", "Between", "Among", "Across", "With", "Without", "Within",
    "Under", "Over", "Above", "Below", "From", "Into", "Onto", "Through", "By", "For", "At", "On", "In", "To", "Of", "And",
    "Or", "But", "Nor", "So", "Yet", "As", "Than", "Then", "Also", "However", "Still", "Instead", "Meanwhile", "Both",
    "Either", "Neither", "Each", "Every", "All", "Any", "Some", "Several", "Many", "Most", "More", "Few", "Fewer", "Less",
    "Much", "No", "None", "Nobody", "Nothing", "Not", "Only", "One", "Two", "Three", "Four", "Five", "Six", "Seven",
    "Eight", "Nine", "Ten", "First", "Second", "Third", "Last", "Next", "Another", "Other", "Others", "Same", "Such",
    "Today", "Now", "Here", "Someone", "Somebody", "Anyone", "Anybody", "Everyone", "Everybody", "People", "Nowhere",
))
ALWAYS = frozenset(("AI", "I"))
WORD = re.compile(r"[^\W\d_]\w*(?:['.&-]\w+)*")
SENTENCE_END = re.compile(r"(?:^|[.!?:;]\s+|[\"(]\s*)$")

MONTH = (r"(?P<month>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
         r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?")
DAY = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?"
YEAR = r"(?P<year>\d{4})"
DATES = (
    re.compile(r"\b" + YEAR + r"-(?P<m>\d{2})(?:-(?P<day>\d{2}))?\b(?!-)", re.I),
    re.compile(r"\b" + DAY + r" (?:of )?" + MONTH + r"(?:,? " + YEAR + r")?\b", re.I),
    re.compile(r"\b" + MONTH + r" " + YEAR + r"\b", re.I),
    re.compile(r"\b" + MONTH + r" " + DAY + r"(?:,? " + YEAR + r")?\b(?!\d)", re.I),
    re.compile(r"\bQ(?P<quarter>[1-4]) " + YEAR + r"\b", re.I),
    re.compile(r"\b(?P<raw>\d{1,2}[/.]\d{1,2}[/.]\d{2,4})\b", re.I),
)
DATE_PARTS = ("raw", "quarter", "year", "month", "day")

SCALES = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9, "k": 1000, "m": 10 ** 6, "bn": 10 ** 9}
SMALL = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
         "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
AMOUNT_WORDS = frozenset(("half", "quarter", "quarters", "thirds", "dozen", "dozens", "twice", "double", "triple", "hundreds",
                          "thousands", "millions", "billions"))
NUMBER_WORD = (r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
               r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)")
PER_CENT = r"(?P<percent>\s?(?:%|percent\b|per cent\b))?"
DIGITS = re.compile(r"(?P<digits>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
                    r"(?P<scale>(?:k|m|bn)\b|\s(?:hundred|thousand|million|billion)\b)?" + PER_CENT, re.I)
SPELLED = re.compile(r"\b(?P<spelled>(?:" + NUMBER_WORD + r"\b[ -]?)+(?:(?:hundred|thousand|million|billion)\b)?)" + PER_CENT, re.I)


def _words(texts):
    return {word.casefold() for text in texts for word in re.findall(r"\w+", plain(text))}


def dates(text):
    """The dates in a text, as tuples of raw form, quarter, year, month and day, with None for what is not said."""
    return _dates(plain(text))[0]


def _dates(text):
    found = []
    for pattern in DATES:
        for hit in pattern.finditer(text):
            parts = dict.fromkeys(DATE_PARTS)
            for name, value in hit.groupdict().items():
                if value is None:
                    continue
                if name == "month":
                    parts["month"] = 1 + [month[:3] for month in MONTHS].index(value[:3].casefold())
                elif name == "raw":
                    parts["raw"] = value
                else:
                    parts["month" if name == "m" else name] = int(value)
            found.append(tuple(parts[name] for name in DATE_PARTS))
        text = pattern.sub(" " + HOLE + " ", text)
    return found, text


def numbers(text):
    """The numbers in a text, in digits or in words, each with whether it is a percentage. A lone `one` is no number."""
    text = plain(text)
    found = set()
    for hit in DIGITS.finditer(text):
        value = Decimal(hit.group("digits").replace(",", "")) * SCALES.get((hit.group("scale") or "").strip().casefold(), 1)
        found.add((value.normalize(), bool(hit.group("percent"))))
    for hit in SPELLED.finditer(text):
        words = re.findall(r"[a-z]+", hit.group("spelled").casefold())
        value = sum(_spelled(word) for word in words)
        scale = SCALES.get(words[-1], 1)
        if words != ["one"]:
            found.add((Decimal((value or 1) * scale if scale > 1 else value).normalize(), bool(hit.group("percent"))))
    return found


def _spelled(word):
    """What a number word adds, a scale apart."""
    if word in SMALL:
        return SMALL.index(word)
    return 10 * (TENS.index(word) + 2) if word in TENS else 0


def foreign_dates(text, allowed):
    """The dates of a line that no allowed text gives; a date may be said with less of it, never with more."""
    known = [date for other in allowed for date in dates(other)]
    return [date for date in dates(text)
            if not any(all(mine is None or mine == theirs for mine, theirs in zip(date, other)) for other in known)]


def foreign_numbers(text, allowed):
    """The numbers of a line, dates apart, that no allowed text gives."""
    bare = _dates(plain(text))[1]
    known = set().union(*[numbers(other) for other in allowed]) if allowed else set()
    amounts = (_words([bare]) & AMOUNT_WORDS) - _words(allowed)
    return sorted(numbers(bare) - known) + sorted(amounts)


def foreign_names(text, allowed):
    """The capitalized words of a line that no allowed text holds. A sentence may open with a common word."""
    bare = _dates(plain(text))[1]
    known = _words(allowed)
    found = []
    for hit in WORD.finditer(bare):
        word = hit.group()[:-2] if hit.group().endswith("'s") else hit.group()
        parts = [part for part in re.findall(r"\w+", word) if any(char.isupper() for char in part)]
        opens = bool(SENTENCE_END.search(bare[:hit.start()]))
        if word in ALWAYS or (opens and word in OPENERS):
            continue
        if any(part not in ALWAYS and part.casefold() not in known for part in parts):
            found.append(word)
    return found


def result_words(text, vocabulary):
    """The result words a text holds, the longest wherever one lies in another, punctuation and case apart."""
    rest = " " + " ".join(re.findall(r"\w+", plain(text).casefold())) + " "
    found = []
    for result in sorted(vocabulary, key=len, reverse=True):
        words = " " + " ".join(re.findall(r"\w+", result.casefold())) + " "
        if words in rest:
            found.append(result)
            rest = rest.replace(words, " " + HOLE + " ")
    return found


def differing_results(text, results, vocabulary):
    """The result words of a line that are not among the results of its findings."""
    return [result for result in result_words(text, vocabulary) if result not in results]


def check_line(text, findings, labels, results, vocabulary, exempt=()):
    """Refuse a writer's line for what its text alone shows.

    `findings` are the texts of the findings it names, `labels` the register's, `results` those findings' results,
    `vocabulary` the result words and `exempt` file names. That it names a finding, and which, is the caller's to check.
    """
    if len(text) > LINE_LENGTH:
        raise Refusal("line_too_long", limit=LINE_LENGTH)
    allowed = list(findings) + list(labels)
    if foreign_dates(text, allowed):
        raise Refusal("line_date")
    if foreign_numbers(text, allowed):
        raise Refusal("line_number")
    if foreign_names(text, allowed):
        raise Refusal("line_name")
    spared = list(labels) + list(exempt)
    if differing_results(without(text, spared), results, vocabulary):
        raise Refusal("line_result")
    check(text, LINE, spared, allowed)
