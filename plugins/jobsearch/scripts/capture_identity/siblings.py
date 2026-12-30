"""siblings: the pairs of opportunity rows that MAY be one role, found as a question and never merged (jobsearch 0.97.0, dev 1136;
docs/design-jobsearch-0.97.0.md 3.9; criterion SB1).

The automatic matchers (`pipeline_index.find_excluded_match`, `siblings`, `known_active`) merge only on an identical URL or requisition id, or the same
company and the same title. A role that comes back abbreviated, reworded, trimmed, copied by an aggregator or re-posted therefore arrives as a new
undecided row, and the person is asked to decide a role they already decided. This module finds those pairs:

    pairs(opps, companies, asks, ...)   `[{a, b, shape, ratio}]`: `a` the row to ask about (the undecided one, or the later of two undecided), `b`
                                        the row it may repeat (excluded, applied or active; or an earlier row a repost replaces)
    resolve_company(row, companies, hiring_org, identifier)
                                        an aggregator copy's employer, from the posting's own `hiringOrganization.name` and `identifier`

A pair needs: the same company after aggregator resolution (or an unresolved aggregator against any one), a title near by `abbrev.compare`, a decided or
earlier `b`, no `distinct_from` between the rows, neither folded, and NO ask for the same SORTED pair in `asks`, open or resolved: an answered pair is never
asked again. THE SHAPES: `abbreviation`, `subset`, `overlap` (`abbrev`), `aggregator` (a copy whose company is an aggregator no page resolved) and
`repost` (the same core at the same company with a new URL or requisition id, the earlier row gone: stored `status: expired`, or `gone` or `removed` as an optional
`stage_of` says; `lifecycle` is an entry point and is not imported here).

Pure: it reads what it is handed. Python 3.9+, standard library only."""

import collections

from capture_identity import abbrev
from capture_identity.identity import APPLIED_STATUSES, COMPANY_STOP, _tokens, fold_req
from pursuits.ruled_out import is_excluded

LIVE = ("active-pursuit", "needs-resolution", "in-motion")        # lifecycle.LIVE_OPP_STATUSES: a role the person has decided to pursue
GONE_STAGES = ("gone", "removed")
AGGREGATOR = "aggregator"
KIND = "sibling"


def pair_key(a_id, b_id):
    """The one key of an unordered pair of row ids: the answer to a question about it holds in either order."""
    return tuple(sorted((str(a_id), str(b_id))))


def with_kinds(companies_rows, channels=()):
    """`{id: company row}` with `kind` filled the way `your_move.company_kind` reads its first two rules: the stated word, else `aggregator` when a channel
    of type `aggregator` carries the company's name or label. (That module is an entry point and a capability module imports none, so the rule is read
    again here; `tests/test_sibling_shapes.py` runs both over one profile and holds them equal.) An unlabelled company no channel names stays as it was."""
    names = {str(ch.get(k) or "").strip().casefold() for ch in channels or () if isinstance(ch, dict) and ch.get("type") == AGGREGATOR for k in ("name", "label")} - {""}
    out = {}
    for c in companies_rows or ():
        if isinstance(c, dict) and c.get("id"):
            kind = c.get("kind") or (AGGREGATOR if str(c.get("name") or "").strip().casefold() in names else None)
            out[c["id"]] = dict(c, kind=kind) if kind else dict(c)
    return out


def _name_key(name):
    return " ".join(sorted(_tokens(name) - COMPANY_STOP))


def resolve_company(row, companies, hiring_org=None, identifier=None):
    """`(company_id, req_id, unresolved)` for `row`. A row whose company is not an aggregator is its own (`unresolved` False). An aggregator copy
    resolves to the ONE non-aggregator company whose name equals the posting's `hiringOrganization.name`, and `identifier` becomes its requisition id;
    with no name, or none or several matching, it stays on the aggregator and `unresolved` is True. A name that does not match is evidence of nothing."""
    cid = row.get("company_id")
    if (companies.get(cid) or {}).get("kind") != AGGREGATOR:
        return cid, None, False
    want = _name_key(hiring_org)
    hits = [c["id"] for c in companies.values() if want and c.get("id") != cid and c.get("kind") != AGGREGATOR and _name_key(c.get("name")) == want]
    if len(hits) == 1:
        return hits[0], (str(identifier).strip() or None) if identifier else None, False
    return cid, None, True


def _applied_ids(applications):
    return {a.get("opp_id") for a in applications or () if isinstance(a, dict) and a.get("opp_id")}


def decided(o, applied):
    """The person passed on the row, applied to it (its id is in `applied`) or is pursuing it. `repeats` reads this too: one rule for "already decided"."""
    return bool(is_excluded(o) or o.get("id") in applied or o.get("status") in LIVE or o.get("status") in APPLIED_STATUSES)


def undecided(o, applied):
    """A live row that still waits on a pursue or pass."""
    return (not decided(o, applied) and o.get("status") != "expired" and not o.get("duplicate_of")
            and o.get("verdict") in (None, "undecided"))


def _first_seen(o):
    dates = [str(s.get("seen_on"))[:10] for s in (o.get("sightings") or []) if isinstance(s, dict) and s.get("seen_on")]
    return (min(dates) if dates else "9999-99-99", str(o.get("id")))


def asked_pairs(asks):
    """The sorted pairs any `sibling` ask (open or resolved) already holds."""
    return {pair_key(a.get("a"), a.get("b")) for a in asks or () if isinstance(a, dict) and a.get("kind") == KIND and a.get("a") and a.get("b")}


def _orient(x, y, applied, stage_of):
    """`(a, b, may_repost)` for two rows, or None when neither is a question: `a` is what is asked about. `may_repost` is True when `b` was never decided
    and its posting is gone: its stored `status` is `expired` (the posting vanished before any decision), or `stage_of` names it `gone` or `removed`."""
    def gone(b):
        return not decided(b, applied) and (b.get("status") == "expired" or (stage_of is not None and stage_of(b) in GONE_STAGES))

    ux, uy = undecided(x, applied), undecided(y, applied)
    if ux and uy:
        a, b = (x, y) if _first_seen(x) > _first_seen(y) else (y, x)
        return a, b, gone(b)
    for a, b, ua in ((x, y, ux), (y, x, uy)):
        if ua:
            if decided(b, applied):
                return a, b, False
            if gone(b):
                return a, b, True
    return None


def _new_address(a, b, reqs):
    """True when the two rows are listed at different URLs or carry different requisition ids (a re-post is a NEW listing of the role)."""
    ra, rb = reqs.get(a.get("id"), set()), reqs.get(b.get("id"), set())
    return (a.get("jd_url") or "") != (b.get("jd_url") or "") or bool((ra | rb) and ra != rb)


def pairs(opps, companies, asks=(), applications=(), stage_of=None, hiring_orgs=None):
    """The possible-sibling pairs over `opps` (a list of rows), sorted by pair key. `companies` is `{id: company row}`, `asks` the asks store,
    `applications` its rows, `stage_of(row)` the lifecycle stage name (None when not available), `hiring_orgs` `{opp id: (name, identifier)}` read from pages
    that carried them. `{"a", "b", "shape", "ratio"}` each; `ratio` is the cores' SequenceMatcher ratio, rounded to two places."""
    applied, asked = _applied_ids(applications), asked_pairs(asks)
    live = [o for o in opps if isinstance(o, dict) and o.get("id") and not o.get("duplicate_of")]
    resolved = {o["id"]: resolve_company(o, companies, *((hiring_orgs or {}).get(o["id"]) or (None, None))) for o in live}
    reqs = collections.defaultdict(set)
    for o in live:
        if fold_req(o.get("req_id")):
            reqs[o["id"]].add(fold_req(o["req_id"]))
        if resolved[o["id"]][1]:
            reqs[o["id"]].add(fold_req(resolved[o["id"]][1]))
    found = {}
    for i, x in enumerate(live):
        for y in live[i + 1:]:
            key = pair_key(x["id"], y["id"])
            if key in asked or key in found or y["id"] in (x.get("distinct_from") or []) or x["id"] in (y.get("distinct_from") or []):
                continue
            (cx, _rx, ux), (cy, _ry, uy) = resolved[x["id"]], resolved[y["id"]]
            if (ux and uy) or (cx != cy and not (ux or uy)):
                continue
            oriented = _orient(x, y, applied, stage_of)
            if oriented is None:
                continue
            a, b, may_repost = oriented
            near, ratio = abbrev.compare(a.get("title"), b.get("title"))
            if may_repost:
                shape = "repost" if near in ("equal", "abbreviation", "subset") and set(abbrev.core(a.get("title"))) == set(abbrev.core(b.get("title"))) \
                    and _new_address(a, b, reqs) else None
            elif cx != cy:
                shape = AGGREGATOR if near else None        # an unresolved aggregator copy: a title equal or near asks
            else:
                shape = None if near in (None, "equal") else near
            if shape:
                found[key] = {"a": a["id"], "b": b["id"], "shape": shape, "ratio": round(ratio, 2)}
    return [found[k] for k in sorted(found)]
