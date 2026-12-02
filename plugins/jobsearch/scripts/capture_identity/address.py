"""address: is this address ONE job's page, a page of SEARCH RESULTS, or a LISTING of many jobs? (jobsearch 0.96.0, dev 1116;
docs/design-jobsearch-0.96.0.md 2C.2).

A search address stored as a role's `jd_url` is not a posting: it is the page a sweep looked at, and it shows a different set
of roles on every visit. Google's JobPosting guidance draws the same line ("Don't add structured data to pages intended to
present a list of jobs (for example, search result pages)": DOCUMENTED, developers.google.com/search/docs/appearance/
structured-data/job-posting). No published standard classifies a URL as search versus posting, so the rules below are OURS.

  posting_url_class(url) -> "posting" | "search" | "listing" | "unknown"
    search   a query key in SEARCH_KEYS, or a path segment in SEARCH_SEGMENTS
    listing  a path whose LAST segment is one of LISTING_ENDS, with no job-id query key
    unknown  not an http(s) address with a host (a hostless string, another scheme, a non-string)
    posting  anything else with a host, and every LinkedIn address that names ONE job id (`/jobs/view/<id>`, or a
             `currentJobId=<digits>` query on `/jobs/search-results/`, the search panel of design 2F, which
             `pipeline_index.canonical_job_url` already canonicalises to `/jobs/view/<id>/`)

  refuse_posting_address(url, rows, own_id, canon) -> a refusal text, or None
    refuses a `search` or `listing` address, and a canonical address already held as ANOTHER row's `jd_url` (no posting
    address sits on two rows). `canon` is `pipeline_index.canonical_job_url`, given by the caller: this module imports no
    entry point and no legacy module (a cycle otherwise).

WHERE IT RUNS. At every WRITE of a posting address: `deferred.parse_roles`, `recording/capture.py` (create) and
`recording/generic.py` (`create` and `set` of `jd_url`). It is NOT a validator rule: a validator rule would turn every
profile that holds an old search address red, and the 0.96.0 migration lists those and nulls nothing (owner decision OD-6).

Pure. The 0.96.0 migration carries its own FROZEN copy of `posting_url_class`; each copy is held by its own golden table
(`tests/capture_identity/test_address.py` for this one), never by an equality test: an equality test would push someone to edit
a released migration the first time this classifier legitimately changes."""

import re
import urllib.parse

SEARCH_KEYS = frozenset({"q", "query", "keyword", "keywords", "search", "k"})
SEARCH_SEGMENTS = frozenset({"search", "search-offers", "search-results", "jobs-search", "find-jobs"})
LISTING_ENDS = frozenset({"jobs", "careers", "openings", "positions"})
# a query key that names ONE job: a listing page that carries one is a posting
JOB_ID_KEYS = frozenset({"currentjobid", "gh_jid", "jid", "jobid", "job_id", "jobids", "id", "reqid", "req_id", "requisitionid"})
_LINKEDIN_VIEW = re.compile(r"^/(?:comm/)?jobs/view/(?:[^/?#]*-)?\d+/?$")
_DIGITS = re.compile(r"^\d+$")
CLASSES = ("posting", "search", "listing", "unknown")
# the word a ROLE GAP prints for a ROLE line whose address is a search or listing page. It is NOT a `journal.REASONS` code: the gap
# is journaled as `partial-results`, as every other role gap is, and this word is only what the line says (dev 1116).
NOT_A_POSTING = "not-a-posting"


def posting_url_class(url):
    """`posting`, `search`, `listing` or `unknown` for an address (module docstring). Never raises."""
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
        host = (parts.hostname or "").lower()
        scheme = (parts.scheme or "").lower()
    except ValueError:
        return "unknown"
    if scheme not in ("http", "https") or not host:
        return "unknown"
    pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    keys = {k.lower() for k, _v in pairs}
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        # one job id names one posting, whatever else the address carries (the search panel keeps its own query text)
        if _LINKEDIN_VIEW.match(parts.path) or any(k.lower() == "currentjobid" and _DIGITS.match(v) for k, v in pairs):
            return "posting"
    segs = [s.lower() for s in parts.path.split("/") if s]
    if keys & SEARCH_KEYS or set(segs) & SEARCH_SEGMENTS:
        return "search"
    if segs and segs[-1] in LISTING_ENDS and not keys & JOB_ID_KEYS:
        return "listing"
    return "posting"


class AddressRefused(ValueError):
    """A write of a posting address that `refuse_posting_address` refuses; the text is the refusal."""


def exact(url):
    """The stripped string, or None: the comparison of a caller that has no canonicaliser (see `guarded`)."""
    return url.strip() if isinstance(url, str) and url.strip() else None


def write_refusal_code(file, jd_url, rows, own_id, pidx):
    """`generic create`: print `REFUSED` and return 1 when `jd_url` may not be the posting address of a new opportunity, else None.
    `pidx` is `pipeline_index` (an entry point, so the caller imports it and passes it in); other stores are not asked."""
    why = refuse_posting_address(jd_url, rows, own_id, pidx.canonical_job_url) if file == "opportunities" and jd_url else None
    if why:
        print("⛔ REFUSED — %s" % why)
        return 1
    return None


def guarded(value, file, field, rec, load_rows):
    """`generic set <id> jd_url <value>`: `value` back, or `AddressRefused`. A value the row already holds is a no-op and never refused
    (an old search address is kept, never turned red: owner decision OD-6). PARTIAL, said: `set` has no canonicaliser (a package
    module may not import `pipeline_index`, and `record.py` does not pass it for `set`), so a duplicate is judged on the EXACT
    stripped string here, where `create`, the capture batch and the roles gate judge the canonical form."""
    if file != "opportunities" or field != "jd_url" or not value or value == rec.get("jd_url"):
        return value
    why = refuse_posting_address(value, load_rows("opportunities"), rec.get("id"), exact)
    if why:
        raise AddressRefused(why)
    return value


def refuse_posting_address(url, rows, own_id, canon):
    """A refusal text for `url` as a role's posting address, or None. `rows` are the opportunity rows, `own_id` the id of the row
    being written (its own `jd_url` never counts as another row's), `canon` the canonicaliser (module docstring)."""
    cls = posting_url_class(url)
    if cls in ("search", "listing"):
        return ("%s is a %s page (it lists roles; it is not one posting). Give the address of the ONE posting, which opens a "
                "single job; a role whose own address cannot be found keeps a sighting on the board, not a posting address."
                % (url, cls))
    here = canon(url)
    if here:
        for r in rows or ():
            if isinstance(r, dict) and r.get("id") != own_id and canon(r.get("jd_url")) == here:
                return ("%s is already the posting address of %s: one posting is one role. Add the listing to that role "
                        "(`record.py append %s sightings '<json>'`) instead of giving a second row the same address."
                        % (url, r.get("id"), r.get("id")))
    return None
