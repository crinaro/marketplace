"""connector_results: one connector search result as ROLES v1 lines, through an adapter table (jobsearch 0.96.0; dev 784,
docs/design-jobsearch-0.96.0.md 2G.4, 2G.6; N3). Pure: it reads no file and writes none.

`connector_sweep.py roles` hands this module the JSON a connector's `search_jobs` returned (the file the harness saved for a large result, or the
text the agent piped on stdin) and gets back the QUERY and ROLE lines of one query. The adapter row says where each fact lives in that connector's
result; it is the only thing that differs between Indeed, Dice and ZipRecruiter.

    DICE          DOCUMENTED (dice.com/about/mcp, 2026-12-01): `id`, `title`, `summary`, `companyName`, `jobLocation.displayName`, `detailsPageUrl`,
                  `salary`, `workplaceTypes`, `postedDate`, with `currentPage`, `pageCount` and `totalResults` beside the list.
    INDEED        UNDETERMINED: docs.indeed.com/mcp names the fields in prose only. The row is marked `verified: False`.
    ZIPRECRUITER  UNDETERMINED: the operator's documentation returned 403 to our fetch. `verified: False`.

An UNVERIFIED adapter maps nothing: each result it can count becomes one `ROLE nourl` line that names the adapter, so the run reads `adapter-unverified`
loudly and the count stays honest, never a silent zero. The row is filled in from the first result an owner-run session saves (probe P-G2).

WHAT A RESULT BECOMES (a verified adapter)
    a posting address that is not https               ROLE nourl (the item has no usable address: `no-url`)
    a company the item does not name                  ROLE nourl (`company=?` is a line fault, and a role with no employer is not capturable)
    any other field it does not carry or cannot read  `?` (location, posted, pay, setting), which the script stores as NOT captured
    the QUERY line's filters                          `dropped=?` `added=?`: a connector applies its own parameters server-side, so a dropped or
                                                      added filter cannot be seen from here, and `none` would be a claim nobody checked

A `ROLE nourl` line needs a `journal.REASONS` code: the loud word (`no-url`, `no-company`, `adapter-unverified`) rides in the title, and the code is `other`.
Nothing here fetches a second page: `total=<m>` records that more existed, and the run shows the query truncated (a gap, never a zero).

Python 3.9+, standard library only. It imports nothing of the plugin."""

import json
import re

REASON = "other"                          # a `ROLE nourl` line's journal.REASONS code; the word that says why is in the title
# the `journal.REASONS` codes a query may be recorded unreachable under (`connector_sweep.py roles --unreachable`); a test holds them inside REASONS
UNREACHABLE_CODES = ("upstream-error", "rate-limited", "run-budget", "timeout", "credential-missing", "surface-unreachable", "other")
CAP = 200                                 # `deferred.ROLES_FIELD_CAP`: what a scraped field may carry into a line
WORDS = {"no-url": "no posting address", "no-company": "no employer named", "adapter-unverified": "adapter-unverified"}

ADAPTERS = {
    "dice": {"verified": True, "envelope": ("currentPage", "pageCount", "totalResults"), "total": "totalResults", "id": "id",
             "url": "detailsPageUrl", "title": "title", "company": "companyName", "location": "jobLocation.displayName",
             "posted": "postedDate", "pay": "salary", "setting": "workplaceTypes"},
    "indeed": {"verified": False, "envelope": (), "why": "docs.indeed.com/mcp publishes no field names; the first saved result fills this row (P-G2)"},
    "ziprecruiter": {"verified": False, "envelope": (), "why": "the operator's documentation was not readable; the first saved result fills this row (P-G2)"},
}


# the request parameters a connector documents, by adapter: the query's keyword, the place of a local search, the work-type filter of a remote one
# and the page size. Only Dice documents them (dice.com/about/mcp, 2026-12-01); for the others `request_params` names none and the sweeper uses the
# connector's own search parameters for the title and the place (P-G2).
REQUEST = {"dice": {"keyword": "keyword", "location": "location", "remote": ("workplace_types", "Remote"), "size": "jobs_per_page"}}


class ResultsRefused(ValueError):
    """The input is not a result this adapter can read. Nothing is mapped, and the sweep says so."""


def request_params(adapter_id, geo, title, location, page_size):
    """The text of the parameters of one query's `search_jobs` call, or the plain instruction when the connector's parameters are not published."""
    req = REQUEST.get(adapter_id)
    if req is None:
        return 'the connector\'s own search parameters for title="%s"%s%s' % (
            clip(title), (' and place "%s"' % clip(location)) if geo == "local" and location else "",
            (", at most %d results if it takes a size" % page_size) if page_size else "")
    parts = ['%s="%s"' % (req["keyword"], clip(title))]
    parts.append('%s=%s' % (req["remote"][0], req["remote"][1]) if geo == "remote" else '%s="%s"' % (req["location"], clip(location) or "<your commute anchor>"))
    return " ".join(parts + (["%s=%d" % (req["size"], page_size)] if page_size else []))


def clip(text):
    """A scraped field is DATA: one line, no double quote (it would end a slot), capped."""
    return " ".join(str(text if text is not None else "").replace('"', "'").split())[:CAP]


def _dotted(obj, path):
    for part in path.split("."):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(part)
    return obj


def parse_document(text):
    """The ONE JSON document in `text`, with an MCP text-content wrapper (`[{"type": "text", "text": "<json>"}]` or `{"content": [...]}`) opened.
    More than one document, text that is not JSON, or a wrapper holding none is refused: a consistency check, not a fidelity check (a model
    that altered a value inside valid JSON passes; NOT CLAIMED, as the mail bundle's)."""
    try:
        doc = json.loads(text)
    except (TypeError, ValueError):
        raise ResultsRefused("the input is not one JSON document")
    blocks = doc.get("content") if isinstance(doc, dict) and isinstance(doc.get("content"), list) and len(doc) == 1 else doc
    if isinstance(blocks, list) and blocks and all(isinstance(b, dict) and b.get("type") == "text" and "text" in b for b in blocks):
        if len(blocks) != 1:
            raise ResultsRefused("the input holds %d text blocks: pass the one search result" % len(blocks))
        try:
            doc = json.loads(blocks[0]["text"])
        except (TypeError, ValueError):
            raise ResultsRefused("the wrapper's text is not one JSON document")
    return doc


def items_of(doc):
    """`(key, items)`: the one top-level list of objects in `doc` (a result list), or `(None, [])`. Which key holds it is not published for every
    connector, so it is found by shape: exactly one list whose every element is an object."""
    if isinstance(doc, list) and doc and all(isinstance(x, dict) for x in doc):
        return "", doc
    found = [(k, v) for k, v in (doc.items() if isinstance(doc, dict) else ()) if isinstance(v, list) and all(isinstance(x, dict) for x in v)]
    return found[0] if len(found) == 1 else (None, [])


def _envelope(adapter, doc):
    """The adapter's envelope facts of `doc`, or `ResultsRefused` naming what is missing."""
    if not isinstance(doc, dict):
        raise ResultsRefused("the result is not an object carrying %s" % ", ".join(adapter["envelope"]))
    missing = [k for k in adapter["envelope"] if k not in doc]
    key, items = items_of(doc)
    if missing or key is None:
        raise ResultsRefused("the result lacks the envelope this connector documents: %s" % (
            ("missing " + ", ".join(missing)) if missing else "no single result list of objects"))
    if any(adapter["id"] not in x for x in items):
        raise ResultsRefused("a result carries no `%s`: that is not one search result of this connector" % adapter["id"])
    return items


def _pay(text):
    """`stated:<min>-<max>/<unit>/<CUR>` from a plain `<cur><n> - <cur><n> per <unit>` salary text, else `?`. Narrow on purpose: a figure is never
    converted and a unit nobody wrote is never guessed, so anything else is `?` (stored as NOT captured)."""
    m = re.match(r"^\s*(USD|CAD|EUR|GBP|\$|£|€)?\s*(\d[\d,]*(?:\.\d+)?)\s*([kK])?\s*(?:-|–|—|to)\s*(?:USD|CAD|EUR|GBP|\$|£|€)?\s*"
                 r"(\d[\d,]*(?:\.\d+)?)\s*([kK])?\s*(?:/|per\s+|a\s+)?\s*(year|yr|annum|annual|hour|hr|month|mo|day)\b", str(text or ""))
    if not m:
        return "?"
    cur = {"$": "USD", "£": "GBP", "€": "EUR"}.get(m.group(1), m.group(1))
    if cur is None:
        return "?"
    lo, hi = (float(m.group(i).replace(",", "")) * (1000 if m.group(i + 1) else 1) for i in (2, 4))
    unit = {"year": "yr", "yr": "yr", "annum": "yr", "annual": "yr", "hour": "hr", "hr": "hr", "month": "mo", "mo": "mo", "day": "day"}[m.group(6)]
    return "stated:%d-%d/%s/%s" % (lo, hi, unit, cur) if 0 < lo <= hi else "?"


def _posted(value):
    """`YYYY-MM-DD` from an ISO date or date-time, else `?`."""
    return str(value)[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", str(value or "")) else "?"


def _setting(value):
    words = [clip(w) for w in (value if isinstance(value, list) else [value]) if isinstance(w, str) and w.strip()]
    return ", ".join(words) or "?"


def _gap(operator, kind, n, i, of, title=None, company=None):
    """A ROLE GAP: the `ROLE nourl` line of result `i` of `of` on query `n`, its reason word in the title."""
    base = clip(title) if kind != "adapter-unverified" and clip(title) else "%s result %d of %d" % (operator, i, of)
    return {"url": None, "title": "%s (%s)" % (base, WORDS[kind]), "company": clip(company) or "%s connector result, employer not read" % operator,
            "kind": kind, "q": n}


def map_results(adapter_id, operator, doc, n):
    """`(shown, total, roles)` for the result `doc` of query `n`. `roles` are dicts: a ROLE url one has `url`, `title`, `company`, `location`,
    `posted`, `pay`, `setting`; a gap has `url` None and a `kind` in WORDS. `total` is an int, or None when the connector did not state one."""
    adapter = ADAPTERS[adapter_id]
    if not adapter["verified"]:
        _key, items = items_of(doc)
        count = len(items) or 1
        return len(items), None, [_gap(operator, "adapter-unverified", n, i, count) for i in range(1, count + 1)]
    items = _envelope(adapter, doc)
    total = doc.get(adapter["total"])
    total = total if isinstance(total, int) and not isinstance(total, bool) and total >= len(items) else None
    roles = []
    for i, item in enumerate(items, 1):
        url = _dotted(item, adapter["url"])
        title, company = clip(_dotted(item, adapter["title"])), clip(_dotted(item, adapter["company"]))
        if not (isinstance(url, str) and re.match(r"^https://[^\s\"]+$", url.strip())):
            roles.append(_gap(operator, "no-url", n, i, len(items), title, company))
        elif not company:
            roles.append(_gap(operator, "no-company", n, i, len(items), title, None))
        else:
            roles.append({"url": url.strip(), "title": title or "?", "company": company, "q": n,
                          "location": clip(_dotted(item, adapter["location"])) or "?", "posted": _posted(_dotted(item, adapter["posted"])),
                          "pay": _pay(_dotted(item, adapter["pay"])), "setting": _setting(_dotted(item, adapter["setting"]))})
    return len(items), total, roles


def query_line(n, geo, title, channel, shown=None, total=None, reason=None):
    """The QUERY line of query `n`: reached (`shown`, `total`) or, with `reason`, unreachable. `dropped=? added=?`: see the module docstring."""
    head = 'QUERY geo=%s title="%s"' % (geo, clip(title))
    if reason:
        return "%s unreachable reason=%s channel=%s" % (head, reason, channel)
    return "%s window=none shown=%d total=%s dropped=? added=? channel=%s" % (head, shown, "?" if total is None else total, channel)


def _role_line(r):
    if r["url"] is None:
        return 'ROLE nourl title="%s" company="%s" reason=%s' % (r["title"], r["company"], REASON)
    return ('ROLE url=%s q=%s title="%s" company="%s" location="%s" posted=%s pay=%s setting="%s"'
            % (r["url"], ",".join(str(k) for k in r["q"]), r["title"], r["company"], r["location"], r["posted"], r["pay"], r["setting"]))


def merge_roles(queries):
    """The ROLE entries of every query in order, a posting listed ONCE with `q` the sorted ordinals of every query that showed it. A gap is its
    own entry (it has no address to match), listed once per result."""
    out, seen = [], {}
    for q in queries:
        for r in q.get("roles") or []:
            key = r["url"].split("#")[0] if r["url"] else None
            if key is not None and key in seen:
                seen[key]["q"] = sorted(set(seen[key]["q"]) | {r["q"]})
                continue
            entry = dict(r, q=[r["q"]] if key is not None else r["q"])
            out.append(entry)
            if key is not None:
                seen[key] = entry
    return out


def render_block(run_id, queries, extra_lines=()):
    """The one ROLES v1 block of a connector board's hand-back: `queries` is a list of `{n, line, roles}` in ordinal order (`line` its QUERY
    line). `surface=board window=none`; `SEEN distinct` equals the ROLE lines (a posting several queries showed is one). `extra_lines` (CHANNEL
    lines) go after the QUERY lines."""
    roles = merge_roles(sorted(queries, key=lambda q: q["n"]))
    lines = ["--- ROLES v1 run=%s surface=board window=none ---" % run_id]
    lines += [q["line"] for q in sorted(queries, key=lambda q: q["n"])] + list(extra_lines)
    lines += [_role_line(r) for r in roles]
    lines += ["SEEN distinct=%d" % len(roles), "--- END ROLES ---"]
    return "\n".join(lines) + "\n"
