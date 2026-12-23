"""Which sites need the saved sign-in, whether the saved state still holds one, and when a result shows a site signing the person
out (design-jobsearch-harness-neutral.md section 4.3 and 4.4; criterion B5b of group jobsearch-0.103.0). The prototype is
`scripts/probes/harness_neutral/p4_state.py` (`SIGNIN_PATTERNS`, `signed_out`), read and not imported.

  SITES            the signed-in list: (domain, name for the person). LinkedIn and Indeed today.
  signed_in        the saved state holds at least one cookie for the site's domain that has not expired (Playwright writes
                   `expires: -1` for a session cookie). "Older than the site's sign-in" is read from the cookies' own expiry, never
                   from a file date.
  signed_out       the site whose sign-in page the RESULT is showing, from the pattern table below.

THE PATTERNS ARE MATCHED AGAINST THE PAGE THE BROWSER IS ON, not against everything a result says. Playwright MCP names that page on
a `- Page URL:` line (and on the `(current)` row of a tab list). The prototype matched a fragment anywhere in the text, and a job
board's "Sign in with LinkedIn" link (`linkedin.com/login`, in the snapshot's `/url:` line) would then sign the lane out of LinkedIn
on a page that is not LinkedIn's. The table is DOCUMENTED nowhere: the patterns are the prototype's and P4 (owner-run) counts the ones
it misses (design 4.4, "a declared gap"): a sign-out this table does not recognise reads as an ordinary page.

Nothing here prints or logs a cookie value. Python 3.9+, standard library only.
"""

import re
import time

from browser_server import snapshot

SITES = (("linkedin.com", "LinkedIn"), ("indeed.com", "Indeed"))
SIGNIN_PATTERNS = (
    ("linkedin.com", re.compile(r"linkedin\.com/(?:login|uas/login|checkpoint/|authwall)", re.IGNORECASE)),
    ("indeed.com", re.compile(r"secure\.indeed\.com/auth", re.IGNORECASE)),
)
_TAB_RE = re.compile(r"^-\s*\d+:\s*\(current\)\s*\[[^\]]*\]\((\S+?)\)\s*$", re.MULTILINE)


def name_of(site):
    return dict(SITES).get(site, site)


def _host(url):
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*://([^/?#:]+)", url or "")
    return (m.group(1) if m else "").lower()


def site_of(url):
    """The site of SITES a URL belongs to (its host is the domain or a sub-domain), or None."""
    host = _host(url)
    for site, _name in SITES:
        if host == site or host.endswith("." + site):
            return site
    return None


def not_signed_in_line(site):
    return "NOT READY: not signed in to %s in jobsearch's browser; run /jobsearch:browser-signin" % name_of(site)


def signed_out_line(site):
    return "NOT READY: signed out of %s; run /jobsearch:browser-signin" % name_of(site)


def signed_in(state, site, now=time.time):
    """True when `state` (a storage-state document, or None) holds an unexpired cookie for `site`."""
    moment = now()
    for c in (state or {}).get("cookies") or []:
        domain = str(c.get("domain") or "").lstrip(".").lower()
        if domain == site or domain.endswith("." + site):
            expires = c.get("expires")
            if expires in (None, -1, 0) or expires > moment:
                return True
    return False


def pages_shown(text):
    """The URLs of the page a result says the browser is on (the `Page URL` line, the `(current)` tab)."""
    urls = [u for u in [snapshot.page_url(text)] if u]
    return urls + _TAB_RE.findall(text or "")


def signed_out(text):
    """The site whose sign-in page the result shows, or None."""
    for url in pages_shown(text):
        for site, pattern in SIGNIN_PATTERNS:
            if pattern.search(url):
                return site
    return None
