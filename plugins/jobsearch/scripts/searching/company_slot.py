"""company_slot: the `company=` slot of a ROLE line names the EMPLOYER (jobsearch 0.95.2, dev 1083 / public 302, decision D5 of
docs/groups/jobsearch-page-warning.md).

Capability module of `deferred.parse_roles`. A slot with no letter or digit (`?`, `-`, empty) or only a work-setting word (`Remote`,
`Hybrid`, `On-site` ...) names no employer: it is a LINE fault at the parse, a gap in the sweep's verdict (exit 4, the raw hand-back
kept), never a capture-batch refusal further down. The cost, stated: an employer whose name is exactly one of these words is recorded
by hand (`record.py board-sighting --company`). A name that only CONTAINS one (`Remote.com`, `Hybrid Labs`) is an employer. A placeholder (`N/A`, `Unknown`,
`Confidential`) is no employer either. NOT CAUGHT, stated: a setting word with a place (`Remote (US)`, `Hybrid, London`) reads as a name; only a whole-slot match is a fault.

Python 3.9+, standard library only."""

SETTING_WORDS = frozenset(("remote", "hybrid", "on site", "onsite", "in office", "flexible", "anywhere", "wfh", "work from home", "in person", "remote first"))
PLACEHOLDERS = frozenset(("n a", "na", "unknown", "confidential", "undisclosed", "not stated", "none", "tbd"))     # adversarial review F8: a placeholder is no employer
CLIP = 200      # deferred.ROLES_FIELD_CAP: what a rule quotes of the slot


def fold(company):
    """The slot lower-cased, every run of non-letter/digit characters folded to one space (`On-site.` -> `on site`)."""
    return " ".join("".join(ch if ch.isalnum() else " " for ch in str(company or "").lower()).split())


def fault(company, kind):
    """`None` for a slot that can name an employer, else the rule a ROLE `kind` (`url` or `nourl`) line broke."""
    folded = fold(company)
    if folded and folded not in SETTING_WORDS and folded not in PLACEHOLDERS:
        return None
    what = "has no letter or digit" if not folded else "is only a work-setting word" if folded in SETTING_WORDS else "is a placeholder, not a name"
    tail = ("a work-setting word goes in `setting=` or `location=`" if kind == "url"
            else "read the posting for it, or leave the role out of the block")
    return ("a ROLE %s line's company=%r %s: company is the employer the posting itself names (never the board's URL slug); %s"
            % (kind, " ".join(str(company or "").split())[:CLIP], what, tail))


def nourl_fault(reason, company, reasons):
    """The first rule a ROLE nourl line broke: its `reason=` is not one of `reasons` (journal.REASONS), or its company names no
    employer. `None` when neither."""
    if reason not in reasons:
        return "reason=%s is not a journal.REASONS code" % reason
    return fault(company, "nourl")
