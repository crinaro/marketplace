"""identity: is this page THE role, and is this sighting a role the pipeline already holds? (jobsearch 0.96.0, dev 1116, 1117;
docs/design-jobsearch-0.96.0.md 2C.2 and 2C.3).

  page_names_role(quote, row, company)   a quoted page names the company (a company-name token) AND shares a word with the
                                         role's title. The old rule was "one word of the title OR the company", so a page of
                                         ANOTHER company's same-title role passed (the reporter's swap); both are required now.
                                         `names_company(quote, company)` is its first half, and `employer_owned` rule (c) reads it.
  title_core(title)                      the title with ONE trailing location or setting suffix removed: " - Remote in Austin,
                                         Denver", " (Remote)", " - Austin, TX", " | Hybrid", ", Remote". A suffix is removed only
                                         when ALL of it is a place (`places.parse_place`) or a setting phrase; "Director - Strategy"
                                         and "Remote Operations Lead" are unchanged.
  known_active(...)                      the active row a sighting already is: the exact normalised title (as always), then the
                                         employer's requisition id (`req_id`), then `title_core` against APPLIED or ACTIVE rows only
                                         (status in-motion or active-pursuit, or a submitted application). Two genuinely different
                                         roles must not fold, so every other row keeps the exact rule.
  on_create(new_row, item, rows, canon)  the capture-time step of `create`: refuse a posting address (`address`), and copy the
                                         item's `req_id` onto the new row.

NEVER MERGES BY ITSELF. A match returns the existing row; the caller appends the sighting to it and creates nothing. This module
imports no entry point, no legacy module and nothing from `recording/`, so `pipeline_index`, `deferred`, `posting_check` and
`recording` can all import it without a cycle: the functions that need the title normaliser (`pipeline_index.normalize_title`)
or the canonical address (`canonical_job_url`) take it as an argument.

Pure."""

import collections
import re
import unicodedata

import _setting_words
import places
from capture_identity import address
# MIRRORED from `validation.vocab`, never imported: that module imports `config_keys`, which would put this package in the largest import
# cycle of the plugin (gate G6) and every importer of it with it. Pinned equal to `vocab.REQ_ID_MAX` and `vocab.SUBMITTED_APP_STATUS`
# by `tests/capture_identity/test_identity.py`, as `lifecycle.SUBMITTED_APP_STATUS` is.
REQ_ID_MAX = 80
SUBMITTED_APP_STATUS = frozenset({"submitted", "acknowledged", "rejected", "advanced", "closed"})

# the words of a name: a run of letters and digits, three or more characters (two, when one is a digit: "3M")
_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
# words of a company name that name no company: a legal form, or a word every firm shares. They count only when nothing else is left.
COMPANY_STOP = frozenset({"the", "and", "inc", "llc", "ltd", "corp", "corporation", "company", "group", "holdings", "partners"})
# the same words as `recording.common._words` (three or more LETTERS, case-folded): the title half of `page_names_role`
_WORD = re.compile(r"[^\W\d_]{3,}")
_SEPARATORS = (" - ", " – ", " — ", " | ", " / ")
_PAREN = re.compile(r"\s*\(([^()]*)\)\s*$")
# what may follow a leading setting word inside a suffix: nothing, or a connector ("Remote in Austin", "Remote - US", "Remote (US)")
_CONNECTED = re.compile(r"^\s*(?:$|[-–—,/|:(]|(?:in|within|across|from|or|and)\b)", re.IGNORECASE)
APPLIED_STATUSES = ("in-motion", "active-pursuit")      # a row the person is pursuing; a submitted application also counts


def words(text):
    """Words of three or more letters, case-folded, split on anything that is not a letter."""
    return set(_WORD.findall(str(text or "").casefold()))


def _tokens(text):
    return {t for t in _TOKEN.findall(unicodedata.normalize("NFKC", str(text or "")).casefold())
            if len(t) >= 3 or (len(t) >= 2 and any(c.isdigit() for c in t))}


def _fold(text):
    return unicodedata.normalize("NFKC", str(text or "")).casefold().strip()


def _whole_word(folded_quote, name):
    """True when `name` (folded, non-empty) stands in `folded_quote` as a whole word: no letter or digit touches either end, so
    "ab" is found in "AB Systems" and "ab-12" but never inside "table"."""
    return bool(re.search(r"(?<![^\W_])" + re.escape(name) + r"(?![^\W_])", folded_quote))


def too_short(company):
    """dev 1174 (public 348): True when the company has a name or id but neither yields a token under the three-character rule (a
    two-letter name such as "QX"), so `names_company` falls back to the whole name or id as a word."""
    company = company if isinstance(company, dict) else {}
    named = _fold(company.get("name")) or _fold(company.get("id"))
    return bool(named) and not (_tokens(company.get("name")) | _tokens(company.get("id")))


def short_name_clause(company):
    """The sentence a refusal adds when `too_short(company)` (dev 1174): the cause is the name's length, not the page. Else ""."""
    if not too_short(company):
        return ""
    return (" The company name %r is too short to match by word (fewer than three letters), so the quote must carry it, or the id "
            "%r, whole: not inside a longer word." % (company.get("name") or company.get("id"), company.get("id")))


def names_company(quote, company):
    """True when `quote` carries a token of the company's name or id. Legal forms and the words every firm shares (`COMPANY_STOP`)
    do not count, unless the name has nothing else. dev 1174 (public 348): a company whose name and id yield no token (two letters,
    "QX") is named when the quote carries its full name or id, case-folded, as a whole word ("QX Labs" names it, "quixotic" and
    "table" never do). A company with neither a name nor an id names nothing."""
    company = company if isinstance(company, dict) else {}
    have = _tokens(company.get("name")) | _tokens(company.get("id"))
    if have:
        return bool(_tokens(quote) & ((have - COMPANY_STOP) or have))
    folded = _fold(quote)
    return any(_whole_word(folded, n) for n in {_fold(company.get("name")), _fold(company.get("id"))} if n)


def page_names_role(quote, row, company):
    """N16 as tightened by dev 1116: a page names THIS role when it names the company AND shares a word with the title (module
    docstring). A page of another company's same-title role shares the title word and fails on the company; a page of another
    role at this company names the company and fails on the title. The row's own `company_id` names the company when no company row
    is given (it did before: a role whose company row is missing is still this company's)."""
    row = row if isinstance(row, dict) else {}
    named = dict(company) if isinstance(company, dict) else {}
    named.setdefault("id", row.get("company_id"))
    return names_company(quote, named) and bool(words(quote) & words(row.get("title")))


def _is_suffix(rest):
    """True when ALL of `rest` is a place or a setting phrase (a leading setting word, then nothing or a connector)."""
    rest = rest.strip()
    if not rest:
        return False
    word = _setting_words.leading(rest)
    if word and _CONNECTED.match(rest[len(word):]):
        return True
    return bool(places.parse_place(rest.rstrip(") ")))


def title_core(title):
    """`title` without ONE trailing place or setting suffix (module docstring), else unchanged. Never empties a title."""
    text = str(title or "").strip()
    m = _PAREN.search(text)
    if m and m.start() > 0 and _is_suffix(m.group(1)):
        return text[:m.start()].rstrip()
    cuts = [(i, len(sep), False) for sep in _SEPARATORS for i in _find_all(text, sep)]
    cuts += [(i, 2, True) for i in _find_all(text, ", ")]            # a comma cuts only a pure setting word: "Director, Remote"
    for i, n, comma in sorted(cuts, reverse=True):
        rest = text[i + n:]
        if i > 0 and (_is_suffix(rest) if not comma else bool(_setting_words.leading(rest)) and _is_suffix(rest)):
            return text[:i].rstrip()
    return text


def _find_all(text, sep):
    out, i = [], text.find(sep)
    while i >= 0:
        out.append(i)
        i = text.find(sep, i + 1)
    return out


def strip_trailing_place(title):
    """`title` without a trailing segment `places.parse_place` reads as a place ("Analyst - Austin, TX" -> "Analyst"; "Analyst (Austin,
    TX)" -> "Analyst"), else unchanged. Moved here from `pipeline_index` (which re-exports it); `title_core` is the wider rule."""
    text = str(title or "")
    for sep in (" - ", " – ", " — ", " | ", " ("):
        i = text.rfind(sep)
        if i > 0 and places.parse_place(text[i + len(sep):].rstrip(") ")):
            return text[:i]
    return text


# ---- the requisition id ------------------------------------------------------------------------------------------------

_REQ_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/#-]*$")


def req_fault(value):
    """The rule a ROLE line's `req=` slot breaks, or None (`?` and `none` say the posting stated no id; they are not a fault)."""
    if value is None or value in ("?", "none"):
        return None
    if len(value) > REQ_ID_MAX or not _REQ_OK.match(value):
        return ("req=%s is not a requisition id: letters, digits and . _ : / # - only, starting with a letter or digit, at most %d "
                "characters (omit the slot when the posting states none)" % (value[:40], REQ_ID_MAX))
    return None


def req_value(value):
    """The requisition id a ROLE line's `req=` slot states, or None (absent, `?` or `none`: the posting stated no id)."""
    return None if value in (None, "?", "none") else value


def req_field(role):
    """`{"req_id": id}` for a role dict that carries one, else `{}`: spread into the `role` object of a queue item, so an item for a
    role with no id is byte for byte what it was before 0.96.0."""
    return {"req_id": role["req_id"]} if role.get("req_id") else {}


def canonical_posting(role, canon):
    """The canonical address of a parsed ROLE (`canon` is `pipeline_index.canonical_job_url`), or None. A role whose address is a
    SEARCH or LISTING page has none: it is marked `gap: not-a-posting` and the roles gate reports a ROLE GAP, so the page a sweep
    looked at never becomes the role's posting address (dev 1116)."""
    c = canon(role["url"]) if role.get("url") else None
    if c and address.posting_url_class(role["url"]) in ("search", "listing"):      # an address `canon` already refuses (a LinkedIn
        role["gap"] = address.NOT_A_POSTING                                        # search with no job id) keeps its own words
        return None
    return c


def gap_words(role):
    """What a ROLE GAP line says about a role with no canonical address: no URL, a search or listing page, or no job id (LinkedIn)."""
    if not role.get("url"):
        return "no URL"
    return "a search or listing page, not one posting" if role.get("gap") == address.NOT_A_POSTING else "no job id in the URL"


def fold_req(value):
    """The comparison form of a requisition id: stripped and case-folded. Empty for none."""
    return str(value or "").strip().casefold()


def req_ids(applications, opps):
    """`{opp id: {folded req ids}}` from the applications' `req_id` and each opportunity's own `req_id`."""
    out = collections.defaultdict(set)
    for a in applications or ():
        if isinstance(a, dict) and a.get("opp_id") and fold_req(a.get("req_id")):
            out[a["opp_id"]].add(fold_req(a["req_id"]))
    for o in opps or ():
        if isinstance(o, dict) and o.get("id") and fold_req(o.get("req_id")):
            out[o["id"]].add(fold_req(o["req_id"]))
    return out


def _applied(o, submitted):
    return o.get("status") in APPLIED_STATUSES or o.get("id") in submitted


def known_active(active, company_id, title, req_id, applications, norm):
    """`(row, basis)` for the ACTIVE row a sighting already is, else None (module docstring). `active` are the live rows (neither
    excluded, expired nor folded), `norm` is `pipeline_index.normalize_title`. `basis` is `company + title` (the exact title, or
    its core on an applied or active row) or `req_id`. Both need a resolved `company_id`: a requisition id alone, across companies,
    is a coincidence."""
    if not company_id:
        return None
    mine = [o for o in active if o.get("company_id") == company_id]
    want = norm(title)
    if want:
        for o in mine:
            if norm(o.get("title")) == want:
                return o, "company + title"
    want_req = fold_req(req_id)
    if want_req:
        ids = req_ids(applications, mine)
        for o in mine:
            if want_req in ids.get(o.get("id"), ()):
                return o, "req_id"
    core = norm(title_core(title))
    if core:
        submitted = {a.get("opp_id") for a in applications or () if isinstance(a, dict) and a.get("status") in SUBMITTED_APP_STATUS}
        for o in mine:
            if _applied(o, submitted) and norm(title_core(o.get("title"))) == core:
                return o, "company + title"
    return None


def on_create(new_row, item, rows, canon):
    """The capture-time step of `create` (module docstring): a refusal text for the new row's posting address, else the item's
    `req_id` copied onto the row (a different one already there is a refusal: one value, stated once). None when all is well."""
    why = address.refuse_posting_address(new_row.get("jd_url"), rows, new_row.get("id"), canon) if new_row.get("jd_url") else None
    if why:
        return why
    req = ((item or {}).get("role") or {}).get("req_id")
    if req and new_row.setdefault("req_id", req) != req:
        return "the JSON carries req_id=%r but the sweep read req=%s for this item. One value, stated once." % (new_row["req_id"], req)
    return None
