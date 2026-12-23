"""hidden_passes: what a stored record of the retired Browser pane may still do (jobsearch 0.103.0, dev 1237). The answer is nothing.

Capability module of `coordinator.py` (the start lines), `run_summary.py` (the headline, the detail and the post's urgency), `lifecycle.py` (`since_own_browser`) and `journaling/search_plan.py` (`pane_era`).

WHAT IT WAS. From 0.93.0 to 0.102.0 (dev #1026, dev 1065, dev 1147) a LinkedIn pass or search run while the Browser pane was hidden read job cards without links, so a streak of them was
escalated as BLOCKING, and only a pass with the pane SHOWN cleared it.

WHY IT ANSWERS NOTHING NOW. 0.103.0 reads every page with jobsearch's own browser, which has no pane to hide, and retired the pane. No agent writes a hidden-pane record any more, so
every one on disk is from an earlier release, and the person has no step that could clear it. The stored rows are kept as they are and still read; they count for nothing.
The four functions stay because the start lines and the run summary call them; each returns its empty answer whatever it is handed.

`pane_era` is the one test of "this run was an earlier release's", for the readers that hold or stop work on what a run recorded (`lifecycle`, `search_plan`).

Pure: nothing here reads a file or writes one.
"""

OWN_BROWSER_ENGINE = "0.103.0"   # the release that FIRST read pages with jobsearch's own browser; it never follows `plugin.json` afterwards (a test ties it to the plugin version)
# the close causes that were the retired pane's (or the Chrome extension's) word about a page, when an older run wrote them. A `challenge` is the site's, so it is not one.
PANE_ERA_CAUSES = ("pane-hidden", "render-failed", "surface-cannot-read", "site-not-allowed")


def pane_era(engine):
    """True when `engine` (the version on a run's `start` record) is a READABLE version older than `OWN_BROWSER_ENGINE`: the run read pages with the retired pane or the Chrome extension.
    A missing or unreadable engine is NOT older (as `lifecycle.fit_victim`): counting it would drop that run's outcomes on every evaluation."""
    try:
        return tuple(int(x) for x in str(engine).split(".")) < tuple(int(x) for x in OWN_BROWSER_ENGINE.split("."))
    except ValueError:
        return False


def since_own_browser(ctx, adm, ids):
    """The runs in `adm` (the admissions of the role identified by `ids`, oldest first, on the lifecycle context `ctx`) after the last one that is done, left the role with one of
    `PANE_ERA_CAUSES`, and was started by a pane-era engine. So the role is not held, retry-stopped or kept for an attended run on a page jobsearch's own browser has never tried."""
    last = 0
    for n, rid in enumerate(adm):
        run = ctx.runs[rid]
        if run["done"] and ctx.outcome(rid, ids) in PANE_ERA_CAUSES and pane_era((run["start"] or {}).get("engine")):
            last = n + 1
    return adm[last:]


def blocking(recs):
    """False: no hidden-pane record blocks the LinkedIn sweep or search."""
    return False


def start_lines(recs):
    """The coordinator's start lines: none."""
    return []


def headline_clause(recs):
    """The run summary's headline clause: empty."""
    return ""


def note_lines(recs, run_id):
    """The run summary's note about a hidden-pane pass: none."""
    return []
