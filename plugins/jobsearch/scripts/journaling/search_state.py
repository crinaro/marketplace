"""What the journal says about the LinkedIn job search, folded from its rows (jobsearch 0.94.0, dev 1065; docs/design-role-first.md 8.1,
19.5, 19.6). Pure: every function takes the rows `journal.read` returned and touches no file.

  `newest_warning`          the newest `linkedin-warning` row, or None.
  `scheduled_search_off`    `(off, warning)`: the scheduled search is OFF while a `linkedin-warning` stands after the last VALID `linkedin-search-on` in FILE
                            ORDER (WN3). A turn-on is valid when it is attended, names the date of the newest warning before it, and is not stamped (UTC)
                            before that warning. Nothing else clears it: not a later good search, not time, not an update.
  `search_on_problems`      the `linkedin-search-on` rows that name no matching newest warning. The writer refuses such a row; a hand edit or
                            a merged journal can still carry one, and the reader REPORTS it here instead of raising (a journal that cannot be
                            read protects nothing). `scheduled_search_off` ignores such a row, so it never clears the stop.
  `last_clear_position`     the file position of the last VALID `linkedin-search-on` row (the owner's clear), or -1 (jobsearch 0.97.0, dev 1138).
  `warning_for_run`         the warning that applies to a run: the newest one APPENDED after the owner's last clear and after the run's `start` row, by ANY
                            run (WN2: a run that began before a warning opens no LinkedIn page after it, whoever recorded it). A run whose start is not on
                            record (an ad-hoc lookup) is judged on warning rows carrying its OWN `run_id` only (dev 1138): it never inherits another run's.
  `last_searched`           the newest `roles` event of the `linkedin-jobsearch` surface with a reached query (design 8.1 "last searched");
                            an event from before 0.94.0 counts.
  `newest_search_pass`      the newest `pass linkedin returned` row with `scope: search`, whose `jobsearch` token says how the search went.
  `dispatched_search`       the newest `pass linkedin dispatched` row with `scope: search` of one run: its `attended` and its stored `plan`.
  `scheduled_stopped`       `(stopped, n)`: scheduled searching is STOPPED after `STOP_AFTER` scheduled searches in a row came back `unreachable` (19.5; a warning is
                            the separate, immediate stop of WN3), until a search that REACHED LinkedIn, attended or scheduled, ends the streak. An attended search
                            that was itself unreachable neither counts nor ends it.
  `skip_until`              the last day of the newest `linkedin-search-skip` still in force on a day, or None.
  `last_dispatched_search`  the newest `pass linkedin dispatched` row with `scope: search` of ANY run: the search's own slot, written before its first page.
  `next_due_utc`            the later of `last_dispatched_search` and `last_searched`, plus `every_days` x 24 hours (the cadence is ELAPSED hours, never a calendar day), or None.
  `reason_note`, `reason_short`   the sentence and the few words a warning's `reason` earns (a layout-ish `unclear` page, a page that could not be judged; rows written before 0.95.4).
  `unread_streak`           `(n, ended)` for one run (jobsearch 0.95.4, dev 1103): `n` the LinkedIn pages in a row, in file order, the check could not read (`linkedin-search-page`
                            `step: unread`; an ordinary page, `step: page` or `read`, resets it), and `ended` the unread row that made it `UNREAD_STOP_AFTER` (3), which ends that
                            run's LinkedIn work and nothing else: the scheduled search stays on (nothing here is read by `scheduled_search_off`). Once ended it stays ended for the run.
  `unread_end_for_run`      that `ended` row, or None: what every page call and opener of the run refuses on, beside `warning_for_run`.
  `retry_shortfall`         (jobsearch 0.96.0, dev 1124) the run's `retry` rows (a job view retried in the search panel) minus its panel rows (`page: panel`, read or unread), floored at 0: panels offered and never opened.
  `unread_line`             the run summary's words for runs with unread pages or panel retries, or None.
  `linkedin_end_for_run`    `(reason, sentence)` when a warning (`linkedin-warning`) or unreadable pages (`linkedin-unread`) ended a run's LinkedIn work, else None: the reply worklist's refusal.

ORDER IS APPEND POSITION, NEVER THE CLOCK (dev 1065, review 2026-11-25). "Newest" is the LAST row in file order: a clock set back, another time zone or a copied profile
stamps a later-appended row EARLIER, and ordering by `at` then ignored a new warning and turned search back on. `at_utc` (an offset-aware stamp, `stamp_utc`) is stored on the
new rows and is used only to refuse a turn-on stamped before its warning and to count the cadence in elapsed hours; it never orders rows.

Capability module of `journal.py`. Python 3.9+, standard library only."""

import datetime

WARNING = "linkedin-warning"
SEARCH_ON = "linkedin-search-on"
LEGACY_UNCLEAR = "unclear"          # a warning kind only a judge older than 0.95.4 wrote: doubt, not an account signal; ends no run (0.96.1, dev 1128)
SKIP = "linkedin-search-skip"
LAYOUT_REASONS = ("no-cards", "cards-without-text", "no-dismiss", "no-about", "no-main", "shape", "language")          # the judge's words for an `unclear` page that may be LinkedIn's layout, not a warning
UNJUDGED_REASONS = ("tool-error", "empty-result", "unparsable-verdict", "judge-error")      # the page could not be judged at all
LAYOUT_NOTE = "This may be a LinkedIn layout change or a search with no results rather than a warning; it is treated as a warning."
UNJUDGED_NOTE = "The page could not be judged (a tool error or an answer nobody could read), which counts as a warning."
STOP_AFTER = 3                     # scheduled searches in a row that returned `unreachable` (design 19.5)
UNREAD_STOP_AFTER = 3              # LinkedIn pages in a row of one run the check could not read: the run's LinkedIn work ends (jobsearch 0.95.4, dev 1103; the owner, 2026-11-30)
PAGE_ROW = "linkedin-search-page"
UNREAD_STEP, READ_STEPS, RETRY_STEP = "unread", ("page", "read"), "retry"      # `retry` (0.96.0, dev 1124) is in neither of the first two: it neither counts nor resets the streak


def stamp_utc(at=None):
    """The offset-aware UTC stamp (`2026-11-26T08:00:00+00:00`) stored as `at_utc`: now when `at` is None, else the naive local `at` converted (a replayed or test time)."""
    d = datetime.datetime.now(datetime.timezone.utc) if at is None else datetime.datetime.fromisoformat(str(at)).astimezone(datetime.timezone.utc)
    return d.replace(microsecond=0).isoformat()


def utc_of(row):
    """The aware UTC `datetime` of a row: its `at_utc` when it has a valid one, else its naive `at` read as machine-local time; None when neither reads."""
    for field in ("at_utc", "at"):
        try:
            d = datetime.datetime.fromisoformat(str(row.get(field)))
        except (TypeError, ValueError):
            continue
        if field == "at_utc" and d.tzinfo is None:
            continue
        return d.astimezone(datetime.timezone.utc)
    return None


def _last(recs, wanted):
    """The LAST row (file order) `wanted` accepts, or None. Position, never the clock."""
    best = None
    for r in recs or ():
        if isinstance(r, dict) and wanted(r):
            best = r
    return best


def _newest(recs, wanted):
    return _last(recs, wanted)


def newest_warning(recs):
    """The newest `linkedin-warning` row in `recs`, or None."""
    return _newest(recs, lambda r: r.get("event") == WARNING)


def reason_note(warn):
    """The sentence a warning's `reason` earns, or "": a layout-ish `unclear` page says it may be a layout change; a page that could not be judged says so. Never silent: the search is off either way."""
    reason = (warn or {}).get("reason")
    return LAYOUT_NOTE if reason in LAYOUT_REASONS else UNJUDGED_NOTE if reason in UNJUDGED_REASONS else ""


def _day(row):
    return str(row.get("at") or "")[:10]


def _stamped_before(on, warn):
    """True when the turn-on `on` is stamped (UTC) before the warning `warn` it names: a clock set back, or a profile copied from another zone. Unreadable stamps are not 'before'."""
    a, b = utc_of(on), utc_of(warn)
    return a is not None and b is not None and a < b


def _valid_on(on, warn):
    return on.get("attended") is True and on.get("warning") == _day(warn) and not _stamped_before(on, warn)


def scheduled_search_off(recs):
    """`(off, warning)`: `off` True and the warning row that stands, else `(False, None)`. Walks the rows in FILE ORDER: a warning turns it off, a VALID `linkedin-search-on`
    (`_valid_on`: attended, naming the date of the newest warning before it, not stamped before it) turns it on, anything else changes nothing. So any warning appended after
    the last valid turn-on means off, whatever either row's clock says."""
    warn, off = None, False
    for r in recs or ():
        if not isinstance(r, dict):
            continue
        if r.get("event") == WARNING:
            warn, off = r, True
        elif r.get("event") == SEARCH_ON and warn is not None and _valid_on(r, warn):
            off = False
    return (True, warn) if off else (False, None)


def search_on_problems(recs):
    """One sentence per `linkedin-search-on` row that names no matching newest warning, in file order: a row with no warning before it, one whose date is not the newest warning's
    at that point, or one stamped (UTC) before that warning."""
    problems, seen = [], []
    for r in recs or ():
        if not isinstance(r, dict):
            continue
        if r.get("event") == WARNING:
            seen.append(r)
        elif r.get("event") == SEARCH_ON:
            newest = newest_warning(seen)
            if newest is None:
                problems.append("linkedin-search-on at %s names the warning of %s, and no linkedin-warning precedes it"
                                % (r.get("at"), r.get("warning")))
            elif r.get("warning") != _day(newest):
                problems.append("linkedin-search-on at %s names the warning of %s, but the newest warning then was of %s"
                                % (r.get("at"), r.get("warning"), _day(newest)))
            elif _stamped_before(r, newest):
                problems.append("linkedin-search-on at %s is stamped before the warning it names (%s): it clears nothing" % (r.get("at"), newest.get("at")))
    return problems


def last_clear_position(recs):
    """The file position of the last VALID `linkedin-search-on` row (`_valid_on`, the rule `scheduled_search_off` applies: attended, naming the date of the newest warning before it, not
    stamped before it), or -1 when there is none. Position, never the clock. An invalid row (a hand edit or a merged journal; `search_on_problems` reports it) is not a clear."""
    warn, at = None, -1
    for i, r in enumerate(recs or ()):
        if not isinstance(r, dict):
            continue
        if r.get("event") == WARNING:
            warn = r
        elif r.get("event") == SEARCH_ON and warn is not None and _valid_on(r, warn):
            at = i
    return at


def warning_for_run(recs, run_id):
    """The warning row that applies to run `run_id`, or None: the newest `linkedin-warning` appended AFTER the owner's last clear (`last_clear_position`: a warning at or before a valid
    `linkedin-search-on` is cleared, whichever run wrote it; jobsearch 0.97.0, dev 1138) and, for a run with a `start` row on record, appended AFTER that run's earliest `start` row, by ANY run
    (WN2: a run that began before a warning opens no LinkedIn page after it, whoever recorded it). A run that began after the newest warning is not affected (the scheduled SEARCH is what stays
    off, `scheduled_search_off`). A run with NO `start` row on record (an ad-hoc lookup) is judged on warning rows carrying ITS OWN `run_id` only: it never inherits another run's warning, which
    before 0.97.0 ended every ad-hoc lookup after one old warning (dev 1138); a call with no run id at all (None) names no run, and the newest uncleared warning applies. Position in the file decides, never a stamp. Only an ACCOUNT warning ends a run (jobsearch 0.96.1, dev 1128): a row
    of kind `unclear` (written by a judge older than 0.95.4, which then took doubt for a warning) is skipped here. It still holds the scheduled search off until the owner turns it on
    (`scheduled_search_off`, unchanged). `browser_fallback/warning_hold.warning_applies` is the held-equal copy of this rule."""
    cleared = last_clear_position(recs)
    first_start = None
    for i, r in enumerate(recs or ()):
        if isinstance(r, dict) and r.get("event") == "start" and r.get("run_id") == run_id:
            first_start = i
            break
    last_warning = None
    for i, r in enumerate(recs or ()):
        if i <= cleared or not isinstance(r, dict) or r.get("event") != WARNING or r.get("kind") == LEGACY_UNCLEAR:
            continue
        if first_start is None and run_id and r.get("run_id") != run_id:      # no id at all (None, "") names no run to judge: the newest uncleared warning applies, the safe direction
            continue
        last_warning = (i, r)
    if last_warning is None:
        return None
    return last_warning[1] if first_start is None or last_warning[0] > first_start else None


def last_searched(recs):
    """The newest `roles` event of surface `linkedin-jobsearch` with a reached query (`q_reached` above zero), or None."""
    return _newest(recs, lambda r: r.get("event") == "roles" and r.get("surface") == "linkedin-jobsearch"
                   and isinstance(r.get("q_reached"), int) and r["q_reached"] > 0)


def newest_search_pass(recs):
    """The newest `pass linkedin returned` row carrying `scope: search`, or None."""
    return _newest(recs, lambda r: r.get("event") == "pass" and r.get("kind") == "linkedin" and r.get("phase") == "returned"
                   and r.get("scope") == "search")


def dispatched_search(recs, run_id):
    """The newest `pass linkedin dispatched` row with `scope: search` of run `run_id`, or None."""
    return _newest(recs, lambda r: r.get("event") == "pass" and r.get("kind") == "linkedin" and r.get("phase") == "dispatched"
                   and r.get("scope") == "search" and r.get("run_id") == run_id)


def scheduled_stopped(recs, after=STOP_AFTER):
    """`(stopped, n)`: `n` is the trailing run of scheduled searches that returned `unreachable`, and `stopped` is `n >= after`. A search that returned `reached` (either kind) ends the
    run; an attended search that was not reached, a `not-attempted` one and (0.95.4) one closed `unreachable` with `linkedin-unread` change nothing. A returned row whose run has no dispatched row is read as scheduled (the safe direction)."""
    rows = [r for r in recs or () if isinstance(r, dict) and r.get("event") == "pass" and r.get("kind") == "linkedin"
            and r.get("phase") == "returned" and r.get("scope") == "search"]
    n = 0
    for r in rows:
        if r.get("jobsearch") == "reached":
            n = 0
        elif r.get("jobsearch") == "unreachable" and r.get("reason") == "linkedin-unread":
            continue                    # 0.95.4 (dev 1103, review F1): unreadable pages never stop the scheduled search, not even three runs of them
        elif r.get("jobsearch") == "unreachable":
            dispatched = dispatched_search(recs, r.get("run_id"))
            if not (dispatched and dispatched.get("attended") is True):
                n += 1
    return n >= after, n


def skip_until(recs, today):
    """The `until` (YYYY-MM-DD) of the newest `linkedin-search-skip` row when it is still in force on `today` (YYYY-MM-DD), else None."""
    row = _newest(recs, lambda r: r.get("event") == SKIP)
    until = str(row.get("until") or "") if row else ""
    return until if until and until >= str(today)[:10] else None


def last_dispatched_search(recs):
    """The newest `pass linkedin dispatched` row with `scope: search`, of ANY run, or None: the search's own slot. `search-plan` writes it before the first page, so a search that
    crashed on its first page still used its slot."""
    return _newest(recs, lambda r: r.get("event") == "pass" and r.get("kind") == "linkedin" and r.get("phase") == "dispatched" and r.get("scope") == "search")


def next_due_utc(recs, every_days):
    """The aware UTC `datetime` a scheduled search is next due: `every_days` x 24 ELAPSED hours after the later of the newest DISPATCHED search (its own slot: a search that crashed on its first
    page still used it) and the newest search that REACHED (`last_searched`, which is all a profile that searched before 0.94.0 has); None when neither is on record. Instants are compared here
    only to measure elapsed time, never to order rows."""
    stamps = [utc_of(r) for r in (last_dispatched_search(recs), last_searched(recs)) if r]
    stamps = [t for t in stamps if t is not None]
    return max(stamps) + datetime.timedelta(hours=24 * every_days) if stamps else None


def kind_label(warn):
    """`<kind>` or `<kind>, reason=<word>`: how a warning is named in the WN4 line, the run summary and the STOP line."""
    reason = (warn or {}).get("reason")
    return "%s, reason=%s" % (warn.get("kind"), reason) if reason else str(warn.get("kind"))


def reason_short(warn):
    """A few words for the one-line summary: the reason word and what it means, or "" when there is no reason."""
    reason = (warn or {}).get("reason")
    if not reason:
        return ""
    meaning = "may be a LinkedIn layout change" if reason in LAYOUT_REASONS else "the page could not be judged" if reason in UNJUDGED_REASONS else ""
    return "reason=%s%s" % (reason, ("; " + meaning) if meaning else "")


def _run_page_rows(recs, run_id):
    return [r for r in recs or () if isinstance(r, dict) and r.get("event") == PAGE_ROW and r.get("run_id") == run_id
            and (r.get("step") == UNREAD_STEP or r.get("step") in READ_STEPS)]


def unread_streak(recs, run_id, after=UNREAD_STOP_AFTER):
    """`(n, ended)` for run `run_id`, in FILE ORDER: each `step: unread` row adds one, each `step: page` (an ordinary results page) or `step: read` (an ordinary posting or reply page)
    sets it back to zero; `ended` is the unread row at which `n` first reached `after`, and stays the answer for the rest of the run (an end is never undone inside the run). A `links`
    row, a `retry` row (0.96.0: a job view retried in the search panel; the panel's own row is the role's one unit) and a page that was removed, refused or no page, are not rows here and change
    nothing. A REMOVED page is not a row, EXCEPT a removed PANEL, which the check records as a `read` row (LinkedIn answered with a readable page)."""
    n, ended = 0, None
    for r in _run_page_rows(recs, run_id):
        if r.get("step") == UNREAD_STEP:
            n += 1
            if ended is None and n >= after:
                ended = r
        else:
            n = 0
    return n, ended


def unread_end_for_run(recs, run_id):
    """The unread row that ended run `run_id`'s LinkedIn work (`unread_streak`'s `ended`), or None."""
    return unread_streak(recs, run_id)[1]


def unread_rows(recs, run_ids):
    """Every `step: unread` row of the runs in `run_ids`, in file order."""
    ids = set(run_ids)
    return [r for r in recs or () if isinstance(r, dict) and r.get("event") == PAGE_ROW and r.get("step") == UNREAD_STEP and r.get("run_id") in ids]


def empty_rows(recs, run_ids):
    """Every EMPTY results page of the runs in `run_ids` (jobsearch 0.98.0, dev 1149): a `step: page` row on a results page with `count` 0. An ordinary results page always has a card, so a
    zero count is only ever the `EMPTY` verdict's row."""
    ids = set(run_ids)
    return [r for r in recs or () if isinstance(r, dict) and r.get("event") == PAGE_ROW and r.get("step") == "page" and r.get("page", "results") == "results"
            and r.get("count") == 0 and r.get("run_id") in ids]


def _retry_counts(recs, run_id):
    """`(retries offered, panels opened)` of run `run_id`: its `retry` rows, and how many of them a panel row (`page: panel`, `step` read or unread) answers, one for one."""
    rows = [r for r in recs or () if isinstance(r, dict) and r.get("event") == PAGE_ROW and r.get("run_id") == run_id]
    offered = sum(1 for r in rows if r.get("step") == RETRY_STEP)
    panels = sum(1 for r in rows if r.get("page") == "panel" and (r.get("step") == UNREAD_STEP or r.get("step") in READ_STEPS))
    return offered, min(offered, panels)


def retry_shortfall(recs, run_id):
    """How many panel retries of run `run_id` were offered (`retry` rows) and never answered by a panel row: `offered - panels`, floored at 0 (0.96.0, dev 1124). A skipped retry is counted, never invisible."""
    offered, opened = _retry_counts(recs, run_id)
    return offered - opened


def unread_line(recs, run_ids):
    """`linkedin pages unread: <k> (<reason> x<n>, ...); the scheduled search stays on` for the runs in `run_ids`, with `; LinkedIn work ENDED after <N> unreadable pages in a row`
    when one of them ended on them, and (0.96.0, dev 1124) `; panel retries: <k> offered, <m> opened, <k-m> NOT OPENED` whenever a run offered one; None when none of them has an unread page or
    a retry. A run with retries and no unread page reads `linkedin pages unread: 0; ...`. Words of the judge only, never page text. Since jobsearch 0.98.0 (dev 1149, review of 2026-12-08) the
    EMPTY results pages are their own number, `; empty searches (LinkedIn said no results): <e>`, and a run with only those still has the line, so a sudden run of them is seen."""
    rows = unread_rows(recs, run_ids)
    offered = opened = 0
    for rid in set(run_ids):
        k, m = _retry_counts(recs, rid)
        offered, opened = offered + k, opened + m
    empties = len(empty_rows(recs, run_ids))
    if not rows and not offered and not empties:
        return None
    counts = {}
    for r in rows:
        counts[r.get("reason")] = counts.get(r.get("reason"), 0) + 1
    words = ", ".join("%s x%d" % (k, v) for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0]))))
    ended = any(unread_end_for_run(recs, rid) for rid in set(run_ids))
    line = "linkedin pages unread: %d%s%s; the scheduled search stays on" % (
        len(rows), (" (%s)" % words) if words else "", ("; LinkedIn work ENDED after %d unreadable pages in a row" % UNREAD_STOP_AFTER) if ended else "")
    line += "; panel retries: %d offered, %d opened, %d NOT OPENED" % (offered, opened, offered - opened) if offered else ""
    return line + ("; empty searches (LinkedIn said no results): %d" % empties if empties else "")


def linkedin_end_for_run(recs, run_id):
    """`(reason, sentence)` when run `run_id` opens no further LinkedIn page: `linkedin-warning` (`warning_for_run`, WN2) or, jobsearch 0.95.4 (dev 1103), `linkedin-unread`
    (`unread_end_for_run`: not a warning, the scheduled search is not affected); None otherwise."""
    warned = warning_for_run(recs, run_id)
    if warned:
        return "linkedin-warning", ("LinkedIn warned at %s (%s) after this run began, so this run opens no further LinkedIn page" % (str(warned.get("at"))[:16], warned.get("kind")))
    if unread_end_for_run(recs, run_id):
        return "linkedin-unread", ("%d LinkedIn pages in a row could not be read in this run, so it opens no further LinkedIn page (not a warning: the scheduled search stays on)"
                                   % UNREAD_STOP_AFTER)
    return None
