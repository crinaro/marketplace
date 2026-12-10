"""connector_batches: how a connector board is handed out inside the board loop, and what the loop's browser stop does with it (jobsearch 0.96.0;
dev 784, docs/design-jobsearch-0.96.0.md 2G.5; owner decision OD-3; delta review X2). Pure: `channels_due.py` decides which worklist ids are
connector-routed with `route.route` (the module imports no entry point, G5) and passes that set in, with the journal's rows.

A connector board is swept inside the existing board step, on `board_days`, under the existing agent cap and time budget (N2): no new step, pass kind
or journal field. The route is derived from the catalog at hand-out time and never stored on a batch row.

    ALONE    a connector-routed id is handed out ALONE as `BOARD BATCH n of k route=connector` (one `connector-sweeper` dispatch per due board);
             browser ids are batched as before and never share a batch with it. The ranking (never attempted first, then the oldest attempt) and
             the cap are the ones every batch has: a connector board competes for an agent like any other.
    FALLBACK Indeed has a connector AND a browser access (OD-1, CF-3). When its connector batch comes back as anything but an accepted ROLES block that
             read it (nothing came back, a `not-attempted` or `unreachable` channel, an unaccounted channel, or a block whose every role is a ROLE GAP
             because the adapter maps nothing) the same id is handed out AGAIN, as an ordinary browser batch, in the same run, inside the cap and the
             time budget. Decided here from the journal rows, never in prose. It happens once per id.
    STOP     the loop's browser stop (`channels_due._browser_stop`) counts `browser-unavailable` ids only. A connector batch (the first hand-out of a
             connector-routed id) neither counts nor resets the trailing count, so one between two browser batches cannot hide or fake a gone
             browser, and two `connector-absent` ids never stop a pass. A fallback batch's `browser-unavailable` counts like any browser batch's.
    SWEPT    when Indeed's preflight is not covered, the board-sweeper sweeps that same connector-numbered batch as the browser fallback. A hand-back
             that lists the id `not-attempted` with a browser-only reason (`browser-unavailable`: no connector-sweeper ever reports it) shows the
             browser already swept it: the id is never handed out again, and that batch counts toward the browser stop (0.96.0 final review F4).

Python 3.9+, standard library only."""

from searching import connector_preflight
from searching import local_titles as _lt

DISPATCH_MECHANISMS = ("connector",)        # route mechanisms `channels_due._runnable` admits for the connector-sweeper dispatch
CONNECTOR_CODES = connector_preflight.CODES
ROUTE_LABEL = "route=connector"
BROWSER_ONLY_REASONS = ("browser-unavailable",)   # a reason only the browser sweep reports (F4): the batch was the browser fallback
QUERIES_PER_BOARD = 3                       # searches one connector-sweeper dispatch runs (about 9 turns of its 16: design 2G.4). OURS, UNDETERMINED


def geos_of(cfg):
    """The geographies a board is searched in, from config and never self-reported: `remote` always, `local` too when `geography.commute_anchors` is
    non-empty (`journaling.role_runs.jobsearch_geos`'s rule; a test holds the two equal, because importing it here would join `journaling` to the
    largest import cycle, G6)."""
    return ["remote", "local"] if ((cfg or {}).get("geography") or {}).get("commute_anchors") else ["remote"]


def plan_queries(titles, geos, n=QUERIES_PER_BOARD, local=()):
    """`[(ordinal, geo, title)]`: the first `n` (title, geography) pairs of the profile, title first, `remote` before `local`. The ordinal is the
    QUERY line's position in the board's ROLES block. Deterministic, so `plan` and every `roles` call of one run agree. Which pairs a board sees
    on later days does not rotate: UNDETERMINED until the sweeps are measured (the LinkedIn plan rotates by last read, `searching/query_plan.py`).
    `local` (dev 1164, `targets.local_titles`): crossed with `local` only, after the title pairs, so the cap `n` may cut them as it cuts titles."""
    pairs = [(g, t) for t in titles for g in geos] + [("local", t) for t in _lt.extra(titles, geos, local)]
    return [(i, g, t) for i, (g, t) in enumerate(pairs[:n], 1)]


def handed_ids(batches):
    """The set of ids any batch has handed out."""
    return {c for _n, chans in batches for c in chans}


def connector_now(remaining, connector_ids, handed):
    """The ids of `remaining` that are handed out as CONNECTOR batches now: connector-routed and never handed out before. An id handed out once
    already (Indeed after a failed connector batch) is a browser id from then on."""
    return {c for c in remaining if c in connector_ids and c not in handed}


def connector_failed(event, channel_id):
    """True when a connector batch's hand-back did not read `channel_id`: no accepted ROLES block (`event` None), the channel listed `not-attempted`
    or `unreachable` or unaccounted, or a block whose every role is a ROLE GAP (an adapter that maps nothing reads nothing). `event` is the batch's
    board `roles` event."""
    if event is None:
        return True
    if channel_id in (event.get("channels_not_attempted") or {}) or channel_id in (event.get("channels_unreachable") or {}):
        return True
    if channel_id in (event.get("channels_unaccounted") or []):
        return True
    return bool(event.get("distinct")) and event.get("role_gaps") == event.get("distinct")


def swept_by_browser(event, channel_id):
    """True when a connector-numbered batch's hand-back shows the browser fallback already swept `channel_id` (F4): it is listed `not-attempted`
    with a reason only the browser sweep reports."""
    return ((event or {}).get("channels_not_attempted") or {}).get(channel_id) in BROWSER_ONLY_REASONS


def fallback_ids(batches, events, connector_ids, browser_ids):
    """The ids to hand out again as browser batches: connector-routed ids with a browser mechanism (`browser_ids`), handed out exactly once, whose
    connector batch failed. `batches` is `[(n, ids)]` in hand-out order and `events` `{n: roles event}` for the batches that have one."""
    seen = {}
    for _n, chans in batches:
        for c in chans:
            seen[c] = seen.get(c, 0) + 1
    out = []
    for n, chans in batches:
        for c in chans:
            if (c in connector_ids and c in browser_ids and seen[c] == 1 and c not in out and connector_failed(events.get(n), c)
                    and not swept_by_browser(events.get(n), c)):
                out.append(c)
    return out


def pick(ranked, connector_ids, handed, size):
    """`(take, is_connector)` from `ranked` (the remaining ids, best first): the first id alone when it is a connector batch now, else up to `size`
    browser ids with every connector batch left out."""
    conn = connector_now(ranked, connector_ids, handed)
    if ranked and ranked[0] in conn:
        return [ranked[0]], True
    return [c for c in ranked if c not in conn][:size], False


def batches_needed(rest, connector_ids, handed, size):
    """How many more batches `rest` takes: one per connector id, and the browser ids `size` at a time."""
    conn = connector_now(rest, connector_ids, handed)
    return len(conn) + (len(rest) - len(conn) + size - 1) // size


def browser_stop_batches(batches, connector_ids, events=None):
    """`batches` with each connector-routed id's FIRST hand-out left out (a batch left empty is dropped), so the trailing walk of the browser stop
    skips a connector batch altogether, unless `events` (`{n: roles event}`) shows the browser fallback swept that hand-out (F4): it then counts."""
    seen, out = set(), []
    for n, chans in batches:
        kept = []
        for c in chans:
            first = c not in seen
            seen.add(c)
            if not (first and c in connector_ids) or swept_by_browser((events or {}).get(n), c):
                kept.append(c)
        if kept:
            out.append((n, kept))
    return out
