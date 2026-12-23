"""rungs: the browser fallback chain of one step, as pure functions (dev 858; docs/design-browser-fallback.md section 4; reduced in jobsearch 0.103.0).

Capability module of `route.py`, which declares the flags, re-exports these names and runs `--next` through `run_cli`.

One step does not stop when the browser cannot read a page: it moves down a chain of RUNGS. `fallback_chain(step, cfg)` is the ordered list and `next_rung(step, cfg, outcomes)` is the pure
function an agent calls (as `route.py --next`) at each rung change.

    rungs       browser (jobsearch-browser, the plugin's own browser: lanes, saved sign-in), fetch (`posting_fetch`, a LinkedIn posting read only), not-checked (terminal, loud)
    order       `browser` first when `config.sourcing.route_preference` has it; `plugin` and `connector` are dropped for these step kinds; a mechanism the user removed is not a rung

jobsearch 0.103.0 retired the Desktop pane rung and the Chrome extension rung with the pane (design-jobsearch-harness-neutral.md 4.6): there is no paint latch (a jobsearch-browser lane never hides and never
stalls its paint), no `--attended` field (it decided only whether the extension rung could be entered), no `CODE` tail (it named why the extension was passed over) and no browser picker. A stored
`route_preference` that still lists `chrome` is read and the word ignored (`RETIRED_MECHANISMS`); a stored value never fails a check.

`--next` prints one line: `NEXT <rung>`. `NEXT done` means a rung worked.

`NEXT held REASON linkedin-warning|linkedin-unread` (0.94.0, dev 1064, design 19.6 WN2; `linkedin-unread` 0.95.4, dev 1103) is printed INSTEAD of a rung for `--step posting-read-linkedin` when a `linkedin-warning` row on
the journal is at or after the start of `--run <id>` (`journaling.search_state.warning_for_run`): the run opens no further LinkedIn page, and the role is held for the next run (`browser_fallback/warning_hold.py`, a held-equal copy of that rule)."""

import json
import os

import _root
from browser_fallback import warning_hold

# jobsearch 0.96.0 (dev 784, design-jobsearch-0.96.0.md 2G.1): `connector` is a MECHANISM, an official claude.ai connector (Indeed, Dice, ZipRecruiter). `browser` is jobsearch-browser.
MECHANISMS = ("connector", "plugin", "browser")
# A word an older release wrote into `route_preference` that no mechanism answers to now: read, never refused, and never offered (a stored value must still read).
RETIRED_MECHANISMS = ("chrome",)

# The default order, used when the profile does not state one. The connector first for a board that has one (`order_for_channel`); then jobsearch-browser.
DEFAULT_PREFERENCE = ("connector", "plugin", "browser")
CONNECTOR = "connector"
BROWSER_ALWAYS_KEY = "browser_always"       # `config.sourcing.browser_always`: channel ids swept by the browser every board day (CF-3)

# step kind -> does it have a rung 3 (the scripted fetch)? Only a LinkedIn posting read: every other
# host already ran `read-batch --fetch`, and every LinkedIn surface is signed in (design 4.1 table).
STEP_KINDS = {
    "posting-read-linkedin": True,
    "posting-read": False,
    "linkedin-surface": False,
    "board-sweep": False,
    "research-render": False,
    "profile-read": False,
}
RUNG_BROWSER, RUNG_FETCH, RUNG_NOT_CHECKED = "browser", "fetch", "not-checked"
RUNG_DONE = "done"
OUTCOME_OK = "ok"          # an outcome word meaning the rung worked
# Words meaning the BROWSER failed, so the next rung is tried: jobsearch-browser answered NOT READY (Node, the runtime or a lane is missing) or the page load timed out.
MOVE_ON_WORDS = ("tools-absent", "navigate-timeout")
# Words meaning the PAGE failed, not the browser: no other rung is tried and the fetch is barred
# (a logged-out fetch must not get round a wall, a person's "no", or a page that painted and failed).
PAGE_FAILED_WORDS = ("not-ready", "challenge", "permission-denied", "not-signed-in")


class RouteError(ValueError):
    """An access value nobody can read. ⚠️ MUST BE LOUD: a channel whose route cannot be
    resolved is a channel that will be skipped, and a silent skip is indistinguishable from a
    channel that was searched and found nothing."""


def preference(cfg):
    """The candidate's ordered mechanisms, validated. An unknown mechanism is refused rather
    than skipped: a preference list with a typo would silently fall through to the default and
    look like it was honoured."""
    raw = ((cfg.get("sourcing") or {}).get("route_preference")) or list(DEFAULT_PREFERENCE)
    if not isinstance(raw, list) or not raw:
        raise RouteError("config.sourcing.route_preference must be a non-empty list")
    bad = [m for m in raw if m not in MECHANISMS + RETIRED_MECHANISMS]
    if bad:
        raise RouteError("unknown mechanism(s) %s in config.sourcing.route_preference; "
                         "valid: %s" % (bad, ", ".join(MECHANISMS)))
    raw = [m for m in raw if m in MECHANISMS] or list(DEFAULT_PREFERENCE)       # a stored `chrome` is read and dropped; a list of nothing else falls to the default
    browser_always(cfg)       # 0.96.0: a malformed `sourcing.browser_always` is refused HERE, with the route configuration, not mid-resolution
    return list(raw)


_CATALOG_CACHE = {}


def catalog_entries():
    """The shipped channel catalog's entries (`CLAUDESEARCH_CHANNEL_CATALOG` or `<engine>/channel_catalog/channel_catalog.json`, the path
    `channel_catalog.CATALOG_PATH` resolves), cached per (path, mtime, size). Unreadable is a `RouteError`: a connector route that cannot be
    resolved must never read as a route that has none."""
    path = os.environ.get("CLAUDESEARCH_CHANNEL_CATALOG") or os.path.join(_root.engine_root(), "channel_catalog", "channel_catalog.json")
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
        if key not in _CATALOG_CACHE:
            with open(path, encoding="utf-8") as fh:
                _CATALOG_CACHE[key] = [e for e in json.load(fh)["entries"] if isinstance(e, dict)]
        return _CATALOG_CACHE[key]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise RouteError("the channel catalog cannot be read (%s): which boards have a connector is unknown" % type(e).__name__)


def connector_entry(channel_id):
    """The `swept-board` catalog entry that has a `connector` block and whose `channel_id` is `channel_id`, else None. A hand row that
    shares a catalog channel id is the same board (`channels_due.owner_elsewhere` reads it the same way)."""
    return next((e for e in catalog_entries() if e.get("kind") == "swept-board" and isinstance(e.get("connector"), dict)
                 and e.get("channel_id") == channel_id and not e.get("retired")), None)


def browser_always(cfg):
    """`config.sourcing.browser_always` as a list of channel ids (CF-3: an install that turned Indeed's browser sweep on keeps it every board
    day). Absent is `[]`; anything but a list of non-empty strings is refused, never read as empty."""
    v = (cfg.get("sourcing") or {}).get(BROWSER_ALWAYS_KEY)
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
        raise RouteError("config.sourcing.%s must be a list of channel ids, got %r" % (BROWSER_ALWAYS_KEY, v))
    return list(v)


def order_for_channel(mechs, requirement, channel_id, cfg):
    """`route.route`'s mechanisms for one channel, with the connector placed (design 2G.3). Access `connector` is `[connector]` and never a browser
    (K9 holds the data side). A channel with no connector block never prints `connector`. One with a block (Indeed) prints it FIRST and the
    browser mechanisms after, in preference order (OD-1; CF-3: the browser sweep is the fallback only); a channel in `config.sourcing.browser_always`
    prints the browser first and `connector` last, so it is swept by the browser every board day as in 0.95.4. `connector` absent from a stored
    `route_preference` is honoured: the 0.96.0 migration adds it, so a profile that has not migrated routes as before."""
    if requirement == CONNECTOR:
        return [CONNECTOR]
    if CONNECTOR not in mechs:
        return mechs
    rest = [m for m in mechs if m != CONNECTOR]
    if connector_entry(channel_id) is None:
        return rest
    feeds = [m for m in rest if m.startswith("feed:")]
    others = [m for m in rest if not m.startswith("feed:")]
    return feeds + (others + [CONNECTOR] if channel_id in browser_always(cfg) else [CONNECTOR] + others)


def set_browser_always(cfg, channel_id, state):
    """`route.py --browser-always <channel> on|off` (CF-3, X9): list or unlist `channel_id` in `cfg`'s `sourcing.browser_always` and return the
    line to print. Only a channel whose catalog entry has BOTH a connector block and a browser access can be listed (Indeed today); any other id,
    and a state that is not `on` or `off`, is refused naming why. Validates before it writes; the caller saves."""
    if state not in ("on", "off"):
        raise RouteError("the state is `on` or `off`, got %r" % (state,))
    entry = connector_entry(channel_id)
    if entry is None:
        raise RouteError("%r has no connector in the channel catalog, so there is no connector route for a browser sweep to take over from "
                         "(only a board with a connector block and a browser access can be listed)" % (channel_id,))
    if entry.get("access") == CONNECTOR:
        raise RouteError("%r is reached only through its connector (access `connector`): it has no browser access to sweep by" % (channel_id,))
    ids = [i for i in browser_always(cfg) if i != channel_id] + ([channel_id] if state == "on" else [])
    cfg.setdefault("sourcing", {})[BROWSER_ALWAYS_KEY] = ids
    return "%s: browser sweep every board day %s" % (channel_id, state)


def fallback_chain(step, cfg):
    """The ordered rungs of one step's fallback chain (design section 4.1), terminal rung included.

    `browser` first when `config.sourcing.route_preference` has it (`plugin` and `connector` are dropped, because neither is a way to read a rendered page); a mechanism the user removed is not a rung.
    Then `fetch` for a LinkedIn posting read only, then `not-checked`. An unknown step kind or preference is refused, not guessed."""
    if step not in STEP_KINDS:
        raise RouteError("unknown step kind %r; valid: %s" % (step, ", ".join(sorted(STEP_KINDS))))
    chain = [m for m in preference(cfg) if m == RUNG_BROWSER][:1]
    if STEP_KINDS[step]:
        chain.append(RUNG_FETCH)
    chain.append(RUNG_NOT_CHECKED)
    return chain


def _outcomes_seen(outcomes):
    """`(tried, page_failed, worked)` read from the outcomes so far. An outcome word that is not in the vocabulary is refused: an unreadable word must be loud."""
    tried, page_failed, worked = set(), False, False
    for o in (outcomes or []):
        rung, word = o.get("rung"), o.get("word")
        if rung not in (RUNG_BROWSER, RUNG_FETCH):
            raise RouteError("unknown rung %r in outcomes; valid: browser, fetch" % (rung,))
        if rung != RUNG_FETCH and word not in ((OUTCOME_OK,) + MOVE_ON_WORDS + PAGE_FAILED_WORDS):
            raise RouteError("unknown outcome word %r for rung %s" % (word, rung))
        tried.add(rung)
        worked = worked or word == OUTCOME_OK
        page_failed = page_failed or (rung != RUNG_FETCH and word in PAGE_FAILED_WORDS)
    return tried, page_failed, worked


def next_rung(step, cfg, outcomes):
    """The next rung to try for one step. PURE: it reads nothing but its arguments.

    `cfg` is the profile config (`sourcing.route_preference`); `outcomes` is the list of `{rung, word}` so far. Returns `{rung}`: one of the chain's rungs, or `done` when a rung already worked."""
    chain = fallback_chain(step, cfg)
    tried, page_failed, worked = _outcomes_seen(outcomes)
    if worked:
        return {"rung": RUNG_DONE}
    if page_failed:
        return {"rung": RUNG_NOT_CHECKED}
    for rung in chain:
        if rung not in tried:
            return {"rung": rung}
    return {"rung": RUNG_NOT_CHECKED}       # unreachable: the chain ends in not-checked


def load_config(root):
    """`<root>/config.json` as a dict; a missing file is a `RouteError`, never an empty config."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise RouteError("no config.json at %s — cannot resolve any route" % root)


def run_cli(args, root_fn):
    """`route.py --next`: print the one answer line and return the exit code. `root_fn` gives the profile root."""
    try:
        if not args.step:
            raise RouteError("--next needs --step <%s>" % "|".join(sorted(STEP_KINDS)))
        outcomes = json.loads(args.outcomes)
        if not isinstance(outcomes, list) or not all(isinstance(o, dict) for o in outcomes):
            raise RouteError("--outcomes must be a JSON list of objects")
        root = root_fn()
        # WN2 (design 19.6, dev 1064): once LinkedIn has warned, a run that began before the warning opens no LinkedIn page. A posting is HELD for the next run: not a failed read, not an attempt. a journal that
        # cannot be read is NOT CHECKED (the `except` below), never "no warning". A run with no `--run` is treated as begun before every warning.
        held = warning_hold.held_reason(root, args.run) if args.step == "posting-read-linkedin" else None
        if held:                        # 0.95.4 (dev 1103): `linkedin-unread` when the run's LinkedIn work ended on unreadable pages
            print("NEXT held REASON %s" % held)
            return 0
        out = next_rung(args.step, load_config(root), outcomes)
    except (RouteError, ValueError) as e:
        print("!! NO NEXT RUNG: %s" % e)
        print("   Do NOT guess a rung; report the step as NOT CHECKED.")
        return 1
    print("NEXT %s" % out["rung"])
    return 0
