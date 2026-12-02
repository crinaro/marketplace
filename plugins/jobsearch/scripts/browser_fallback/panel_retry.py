"""panel_retry: the logged-in search panel as the retry of a LinkedIn job view that failed (jobsearch 0.96.0, dev 1124 / public 314; OD-4; docs/design-jobsearch-0.96.0.md 2F).

THE PROBLEM. The job view `/jobs/view/<id>` fails (a tool error, a timeout, a page the check cannot read: `UNREAD`) or says removed (`REMOVED`). The same id is often live, or plainly closed, in
the logged-in search panel `https://www.linkedin.com/jobs/search-results/?currentJobId=<id>`. That address is OBSERVED by the reporter's attended drain of 105 roles; LinkedIn publishes no
such contract. So the page check of a failed job view prints `RETRY PANEL <address>` INSTEAD OF an outcome, and the reader opens that address in a fresh tab and judges it with
`page-warning --kind panel --url <address>` (`journaling/search_warning.run_page`, which owns every row and every line; this module owns only the pure facts below).

  `job_id(url)`       the LinkedIn job id of an address (a job view, or any address with `currentJobId=<digits>`); None when the address is not a LinkedIn posting. It is `pipeline_index.canonical_job_url`'s
                      LinkedIn branch written again, because a package module imports no entry point (segmentation G5.L2) and `pipeline_index` is one: the two are held equal by a test over a table of
                      addresses (`tests/test_linkedin_text.py`, `TestPanelIdentityIsTheCanonicalOne`), so there is still ONE definition of "the same posting by URL" in effect.
  `panel_url(url)`    the panel address of that id, or None. Nothing else about the address survives (no `keywords`, no filter): one read of one id.
  `search_job(search)`  the digits after `currentJobId=` in a page's `location.search`, or None. The judge's id match (`page_warning`, reason `wrong-job`): the panel is ordinary only when this equals
                      `job_id` of the `--url` it was given, so a panel that shows ANOTHER role is never read as this one's.
  `outcome(word, closed)`  what the reader records for a panel, from the judge's word: the one table of 2F step 3, kept here so the printed lines and the tests read the same words.

     word        closed   outcome        the call
     ordinary    True     closed         `read-failed --outcome closed --via render --url <panel>` (the page's status words carry "No longer accepting applications": `closed_wordings.closed_hit(.., status_text=True)`)
     ordinary    False    read           `read-jd --via render --url <panel> --body ...` (ADR-045 rule 7)
     removed     -        dead-link      `read-failed --outcome dead-link` (gone on the panel too)
     unread      -        surface-cannot-read   `read-failed --outcome surface-cannot-read` (the guest fetch stays closed: 0.95.4 D4, OD-4)

THE STOP RULE is `search_state`'s and is stated there: exactly ONE unit per failed role, on every surface. The job view's failure writes a `retry` row, which neither counts nor resets; the panel's
verdict is the role's one unit. A retry no panel row followed is counted and reported (`search_state.retry_shortfall`), never invisible.

Pure. Python 3.9+, standard library only."""

import re
import urllib.parse

PANEL_BASE = "https://www.linkedin.com/jobs/search-results/?currentJobId="
RETRY_PREFIX = "RETRY PANEL"
OUTCOMES = {"closed": "closed", "read": "read", "removed": "dead-link", "unread": "surface-cannot-read"}     # the judge's word (and `closed`) -> the outcome the reader records
_ID_RE = re.compile(r"^\d+$")
_VIEW_RE = re.compile(r"^/(?:comm/)?jobs/view/(?:[^/?#]*-)?(\d+)/?$")


def job_id(url):
    """The LinkedIn job id (digits) of `url`, or None: `/jobs/view/<id>`, `/jobs/view/<slug>-<id>`, `/comm/jobs/view/<id>`, or the first `currentJobId=<digits>`, on a `linkedin.com` host only."""
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
    except ValueError:
        return None
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() not in ("http", "https") or not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        return None
    m = _VIEW_RE.match(parts.path)
    if m:
        return m.group(1)
    return next((v for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if k == "currentJobId" and _ID_RE.match(v)), None)


def panel_url(url):
    """`https://www.linkedin.com/jobs/search-results/?currentJobId=<id>` for the posting `url` names, or None when it names no LinkedIn job id."""
    job = job_id(url)
    return PANEL_BASE + job if job else None


def search_job(search):
    """The digits of `currentJobId` in a `location.search` string (`?currentJobId=123&keywords=x`), or None when it is absent, empty, not digits or given twice with two values."""
    try:
        pairs = urllib.parse.parse_qsl(str(search or "").lstrip("?"), keep_blank_values=True)
    except ValueError:
        return None
    ids = {v for k, v in pairs if k == "currentJobId"}
    return next(iter(ids)) if len(ids) == 1 and _ID_RE.match(next(iter(ids))) else None


def outcome(word, closed=False):
    """What the reader records for a panel the judge called `word` (`ordinary`, `removed` or `unread`); `closed` says an ordinary panel's status words carry the closed phrase. `ValueError` on a
    word that has no outcome (a warning and a refusal record nothing for the role)."""
    if word == "ordinary":
        return OUTCOMES["closed" if closed else "read"]
    if word not in ("removed", "unread"):
        raise ValueError("a panel judged %r records no outcome for the role" % (word,))
    return OUTCOMES[word]
