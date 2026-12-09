"""search_warning: the per-page gate of the LinkedIn search and the recorder of a warning on any LinkedIn page (jobsearch 0.94.0, dev 1065; docs/design-role-first.md 19.5, 19.6;
criteria WN1, WN2, WN3; owner review 2026-11-25).

  linkedin_sweep.py search-warning --run <id> --n <plan n> (--result '<WARN_JS json>' | --tool-error)         a results page of a search
  linkedin_sweep.py page-warning   --run <id> --kind posting|reply|panel|people [--url <address>] (--result '<json>' | --tool-error)    a posting, reply or search-panel page of any run

The runner calls this ONCE for each LinkedIn page it loads, with what `WARN_JS` returned (`browser_fallback/page_warning.py`), BEFORE it takes anything from the page. The word comes from
`page_warning`'s judge, never from the agent. THE OWNER'S RULE, AS AMENDED IN 0.95.4 (dev 1103; ADR-045 row 9 amendment): AN ACCOUNT SIGNAL IS A WARNING, DOUBT IS AN UNREAD PAGE. A tool
error, a timeout, an empty answer, an unparsable answer, a judge that raises and every page the judge could not read are `UNREAD reason=<word>` (never `NO-PAGE`, and no longer a warning).

  ORDINARY   `PAGE ORDINARY cards=<n>` (a results page; `PAGE ORDINARY` for a posting or reply page), exit 0. A results page is also counted here (below); a posting or reply page writes nothing.
  WARNING    writes the `linkedin-warning` event (`kind`, `attended`, `n`, `at_utc`, and `reason` and `page` where there are some: never page text) and, for a search, the `returned` row
             (`jobsearch: unreachable`, `reason: linkedin-warning`); prints `STOP LINKEDIN WARNING kind=<kind>[ reason=<word>]. ...` and exits 3. The scheduled search is OFF from this instant
             until `journal.py --linkedin-search-on --attended --warning <date>`. When `reason` is `no-cards`, `cards-without-text` or `no-dismiss` the line says in words that this may be a LinkedIn
             layout change or a search with no results rather than a warning; it is still a warning (never a silent off).
  UNREAD     (jobsearch 0.95.4, dev 1103) this page could not be read: `reason` is the judge's word (`REASONS`) or this module's (`tool-error`, `empty-result`, `unparsable-verdict`,
             `judge-error`). Writes ONE `linkedin-search-page` row (`step: unread`, `page`, `reason`, `n`: the plan entry, 1 for a posting or reply page) and nothing a warning writes;
             prints `PAGE UNREAD reason=<word>. ...` and exits 3 (take nothing from the page). The run goes on and the scheduled search stays ON. A results page is judged once (`reopened`)
             and counts toward the pass's 20 pages. An ORDINARY posting or reply page now writes a `step: read` row, which resets the count.
  UNREAD x3  `UNREAD_STOP_AFTER` (3) unread pages in a row in one run, across every kind and every dispatch of the run (`search_state.unread_streak`, a fold over those rows):
             prints `STOP LINKEDIN UNREAD pages=3 reason=<word>. ...` and exits 3. That run opens no other LinkedIn page; every later page call of it prints the same STOP, and so do
             `search-plan`, the reply worklist and `route.py --next --step posting-read-linkedin` (held `linkedin-unread`). For a search it writes the `returned` row (`reached` when a
             results page of the run was ordinary, else `unreachable` with `linkedin-unread`, which the 19.5 brake `scheduled_stopped` does not count). NOTHING turns the scheduled search off: the next run tries again.
  NO-PAGE    only a page of the browser itself (no LinkedIn page was shown): writes only the `returned` row of a search (`unreachable`, `not-readable`), prints `STOP NO-PAGE ...` and exits 3
             (`PAGE NO-PAGE ...`, exit 0, for a posting or reply page: nothing was shown, nothing is recorded).
  EMPTY      (jobsearch 0.98.0, dev 1149, public 339; a RESULTS page only) LinkedIn says the search found nothing (`page_warning.EMPTY_PHRASES`, no card): the gate holds as for ORDINARY, the page
             is counted as a `step: page` row with `count: 0` (a read page: it resets the unread count, and the run's search closes `reached`), prints `PAGE EMPTY: ...` (`EMPTY_LINE`: the
             address check, then `QUERY ... shown=0 total=0`; no card, no ROLE line, no links call) and exits 0. A posting, reply or panel judge that says EMPTY is `unparsable-verdict`.
  REMOVED    (jobsearch 0.95.2, dev 1084; a POSTING page only) LinkedIn shows the posting as removed: prints `PAGE REMOVED: LinkedIn shows this posting as removed (nothing recorded)`, exit 0, writes
             nothing. It is not a warning and the scheduled search stays on; the reader records the role `read-failed --outcome dead-link` and goes on.
  REFUSED    (jobsearch 0.95.2, dev 1082) the result did not come from the shipped script (its `fp` differs or is absent: a copy, an edit, a hand-assembled answer): prints `PAGE REFUSED
             reason=not-the-script. Run the printed script exactly as printed ...` and exits 2, on a results page and on a posting or reply page alike. It says nothing about the page, so NOTHING is
             written (no warning, no `returned` row, no count) and the scheduled search stays on; the page is not read. One more run of the printed script is allowed; a second refusal
             ends the run's LinkedIn work (no other LinkedIn page this run), because a page can defeat the fingerprint too (one that replaces `Function.prototype.toString`).

THE PANEL RETRY (jobsearch 0.96.0, dev 1124; OD-4; design 2F). A job view that failed (`UNREAD`, or `--tool-error`) or is shown as removed (`REMOVED`) is retried in the logged-in search panel
(`browser_fallback/panel_retry.py`): with `--url <the job view address>` and a profile pinned at 0.96.0, `page-warning --kind posting` writes ONE `linkedin-search-page` row `step: retry` (`page: posting`,
`reason` the unread word or `removed`; it neither counts nor resets the unread count) and prints `RETRY PANEL <panel address>. ...` (exit 0) INSTEAD OF an outcome. The reader opens that address and
judges it with `page-warning --kind panel --url <panel address>`: an ordinary panel is a `read` row (`PAGE ORDINARY`, exit 0; the reader records `closed` or reads the JD), a REMOVED panel is a `read` row
too (LinkedIn answered with a readable page: `PAGE REMOVED ... dead-link`, exit 0), an unread one (`wrong-job` included: the panel names another job id than `--url`) is an `unread` row, the role's ONE
stop unit (`PAGE UNREAD ...`, exit 3, outcome `surface-cannot-read`: the guest fetch stays closed, 0.95.4 D4). EXACTLY ONE UNIT PER FAILED ROLE, ON EVERY SURFACE, S2 and hidden mode included. A run
already at its three-unread stop gets the STOP line and no retry. A profile pinned only at 0.94.0 keeps the 0.95.4 behaviour (no retry, no panel row). The pin is asked FIRST: an unpinned profile keeps the
"not pinned" line naming the version that row needs (0.96.0 for a panel or retry row, else 0.94.0); a pinned profile whose write the journal refuses prints `PAGE REFUSED (<the journal's error>)` and
exits 2, nothing counted.

A WARNING DECIDED BY A PHRASE writes `phrases` on its `linkedin-warning` row (dev 1090): the decisive list phrases and the in-region ones, `{kind, phrase, in_region}` each, words of the list only.

ANY WARNING, FROM ANY RUN, ENDS EVERY RUN IN FLIGHT AT ITS NEXT CALL (WN2). A run's own warning is not the only one: `search_state.warning_for_run` is the newest warning appended after the run's `start`
row, whoever recorded it. A call for a run that ended (a warning that applies, or a `returned` row of its search) prints the same STOP and exits 3 WHATEVER the page says, and never reopens it. A run whose
search was ended by ANOTHER run's warning gets its own `returned` row at that call, so it is not left as a crashed pass.

THE GATE (results pages, in code, `search-warning`): a page that judges ORDINARY is counted in a `linkedin-search-page` row BEFORE `PAGE ORDINARY` is printed, and is refused when

  later-pair   `n` is a pair the plan marks LATER (`do: false`): only the pairs the search-plan dispatched run                                      `PAGE REFUSED reason=later-pair`   exit 3
  reopened     `n` was already judged in this run (a resume, a retry, a reopening): a page is judged ONCE                                         `PAGE REFUSED reason=reopened`     exit 3
  pass-cap     the run already judged `MAX_SEARCHES` (20) pages, or as many as the plan has `do` pairs                                           `STOP PAGE REFUSED reason=pass-cap` exit 3

A `PAGE REFUSED` line ends only that page (take nothing from it, do not retry it); a line that begins `STOP` ends the pass. A warning or a tool error is recorded whatever the gate says: a page that
should not have been opened is still a LinkedIn page. The links caps (25 a search, 500 a pass) are `search_links`'s, counted in the same rows.

NOT ENFORCED BY ANY SCRIPT: that the runner calls this for every page it opens (it is the runner's call); the gate refuses what it is shown. Two calls racing in the same instant can both read the journal before
either appends (the journal is an append-only file with no lock here).

Python 3.9+, standard library only."""

import inspect
import json
import re

from browser_fallback import page_warning, panel_retry
from journaling import search_state as ss
from journaling.journal_file import now_iso, read
from journaling.pins import RECORDS_PIN, ROLE_FIRST_PIN, earliest_pin_at
from journaling.row_kinds import record_linkedin_warning, record_search_page
from journaling.search_pass import record_search_pass
from journaling.tables import JournalError

EXIT_OK, EXIT_USAGE, EXIT_STOP = 0, 2, 3
EXIT_REFUSED_SCRIPT = EXIT_USAGE    # a result that did not come from the shipped script is refused with exit 2 (nothing recorded, the search stays on)
MAX_SEARCHES = 20                   # results pages (one a search) in one pass (design 19.5; the owner's limit, held in code whatever the plan says)
PAGE_KINDS = ("posting", "reply", "panel", "people")       # `panel`: 0.96.0, dev 1124; `people`: a contact-path lookup page, 0.96.1, dev 1128
UNSUPPORTED_KIND = ("page-warning: --kind %r is not supported: the kinds are %s. Nothing was recorded, and this is NOT a LinkedIn warning. Judge a people search, a company page or "
                    "People tab, a profile, the feed or the posting page (its \"Meet the hiring team\" block) a contact-path lookup starts from with --kind people (the reply script); "
                    "a reply-pass page with --kind reply.")
WRONG_KIND = ("page-warning: this page (%s) is a %s page, not a %s page. Nothing was recorded or counted, and this is NOT a LinkedIn warning: judge it again with the same result "
              "and --kind %s.")
STOP_TAIL = ("The pass ends here: open no other LinkedIn page in this run, do not retry or reopen this page, do not wait on it, do not sign in, do not answer it. "
             "File the ROLES block for the pairs you had already read (the rest are NOT-ATTEMPTED), then return.")
STOP_TAIL_PAGE = ("This run opens no other LinkedIn page: do not retry or reopen this page, do not wait on it, do not sign in, do not answer it. "
                  "Hand back what you already hold from the pages you had read (every role you did not reach is held for the next run), then return.")
REFUSED_TAIL = "Take nothing from this page and do not retry it: it is not opened again in this run."
NOT_THE_SCRIPT_TAIL = ("Do not copy it, edit it, retype it or assemble its result: pass on exactly what it returned. Take nothing from this page. You may run the printed script once more on this "
                       "page; if that is refused too, take nothing from the page, open no other LinkedIn page in this run, hand back what you already hold and return. "
                       "Nothing was recorded and the scheduled search is not affected.")      # adversarial review F1: a page that defeats the fingerprint (say, one that patches toString) never opens more pages
REMOVED_LINE = "PAGE REMOVED: LinkedIn shows this posting as removed (nothing recorded)"
EMPTY_LINE = ("PAGE EMPTY: LinkedIn says this search found no results. The search ran: it is a read page with 0 cards (counted, and not an unreadable page). Do not read cards, write no ROLE "
              "line and make no `links` call. Run the fenced LINKS_JS once and `search_page.py address --sent '<the query string you sent>' --settled '<its \"search\" field>'`, then "
              "write this search's QUERY line with shown=0 total=0 and that line's dropped=, added= and unapplied slots (ADDRESS REFUSED: write no QUERY line, the pair is NOT-ATTEMPTED). "
              "Clear the size, close your tab and go on to the next search.")
_VERDICT_RE = re.compile(r"^(ORDINARY|WARNING|UNREAD|NO-PAGE|REMOVED|EMPTY|REFUSED)(?:\s+(.*))?$")
UNREAD_LINE = ("PAGE UNREAD reason=%s. This page could not be read (%d of %d unreadable pages in a row this run). It is NOT a LinkedIn warning: nothing about your account was seen and "
               "the scheduled search stays on. Take nothing from this page and do not retry or reopen it. %s")
UNREAD_NEXT = {"results": "Write no QUERY or ROLE line from it (the pair is NOT-ATTEMPTED, held for the next search), clear the size, close your tab and go on to the next search.",
               "posting": ("Record this role `record.py read-failed <opp_id> --run <run id> --url <the address> --via render --outcome surface-cannot-read --evidence \"PAGE UNREAD "
                           "reason=%s (the page check)\" --page-result chars=0`, close your tab and go on to the next role."),
               "reply": "Leave this surface for the next run, close your tab and go on to the next surface.",
               "panel": ("Record this role `record.py read-failed <opp_id> --run <run id> --url <the panel address> --via render --outcome surface-cannot-read --evidence \"PAGE UNREAD "
                         "reason=%s (the page check, panel)\" --page-result chars=0`, close your tab and go on to the next role. The job view was retried here already: open no other page for this role."),
               "people": "Report this lookup page as not read (it waits for the next lookup, never a \"no one found\"), close your tab and go on to the next page of the lookup."}
UNREAD_STOP_TAIL = {"results": STOP_TAIL,
                    "posting": ("This run opens no other LinkedIn page: record THIS role `record.py read-failed <opp_id> --run <run id> --url <the address> --via render --outcome "
                                "surface-cannot-read --evidence \"PAGE UNREAD reason=<the reason word above> (the page check)\" --page-result chars=0`, close your tab, then hand back what "
                                "you already hold (every LinkedIn role you did not reach is held for the next run) and return."),
                    "reply": STOP_TAIL_PAGE,
                    "panel": ("This run opens no other LinkedIn page: record THIS role `record.py read-failed <opp_id> --run <run id> --url <the panel address> --via render --outcome "
                              "surface-cannot-read --evidence \"PAGE UNREAD reason=<the reason word above> (the page check, panel)\" --page-result chars=0`, close your tab, then hand back what "
                              "you already hold (every LinkedIn role you did not reach is held for the next run) and return."),
                    "people": STOP_TAIL_PAGE}
RETRY_LINE = ("RETRY PANEL %s. The job view %s, so nothing is recorded for this role yet. Open that address in a fresh tab (the size and the wait of your other pages), run the panel script "
              "(`search_page.py print warning-panel`) once, and hand its whole result to `page-warning --run <run id> --kind panel --url %s --result '<that result>'`. Read the role from "
              "the panel only if it answers `PAGE ORDINARY`, and never retry it twice.")
PANEL_REMOVED_LINE = ("PAGE REMOVED: LinkedIn shows this posting as removed in the search panel as well. Record the role `record.py read-failed <opp_id> --run <run id> --url %s --via render "
                      "--outcome dead-link --evidence \"PAGE REMOVED (the page check, panel)\" --page-result chars=0`, close your tab and go on to the next role.")      # `panel_retry.outcome("removed")`
PANEL_REFUSED = "PAGE REFUSED (%s). Nothing was recorded or counted: take nothing from this page, record nothing for this role and open no other LinkedIn page in this run."
_WORD_RE = re.compile(r"^[a-z][a-z0-9-]{0,39}$")


def parse_verdict(line):
    """`(word, kind, cards, reason)` of a judge's verdict line: word `ordinary`, `warning`, `unread`, `no-page`, `removed` or `refused`. A line this cannot read is
    `("unread", None, None, "unparsable-verdict")` (0.95.4: doubt is an unread page). Reads `ORDINARY cards=<n>` | `ORDINARY` | `WARNING <kind>[ reason=<word>]` | `UNREAD reason=<word>` |
    `NO-PAGE` | `REMOVED` | `EMPTY` | `REFUSED reason=not-the-script`; tolerates any token it does not know. A `WARNING` line is a warning whatever follows it (an older judge's `WARNING unclear
    reason=<word>` included): what a judge calls a warning is never weakened here."""
    m = _VERDICT_RE.match(str(line or "").strip())
    if not m:
        return "unread", None, None, "unparsable-verdict"
    head, rest = m.group(1), (m.group(2) or "").split()
    reason = next((t[len("reason="):] for t in rest if t.startswith("reason=") and _WORD_RE.match(t[len("reason="):])), None)
    if head == "ORDINARY":
        cards = next((int(t[len("cards="):]) for t in rest if re.fullmatch(r"cards=\d+", t)), None)
        return "ordinary", None, cards, None
    if head == "NO-PAGE":
        return "no-page", None, None, None
    if head == "REMOVED":
        return "removed", None, None, None
    if head == "EMPTY":
        return "empty", None, 0, None
    if head == "REFUSED":
        return "refused", None, None, reason or page_warning.REFUSED_REASON
    if head == "UNREAD":
        return "unread", None, None, reason or "unparsable-verdict"
    kind = rest[0] if rest and rest[0] in ("sign-in", "challenge", "unusual-activity", "usage-limit", "restricted", "unclear") else None
    return ("warning", kind, None, reason) if kind else ("warning", "unclear", None, reason or "unparsable-verdict")


def judge_page(raw, tool_error=False, kind="results", job=None):
    """`(word, kind, cards, reason)` for what `WARN_JS` returned on a `kind` page (`results`, `posting`, `reply` or `panel`; `job` is the job id a panel must show, else `wrong-job`). A tool error, a blank answer and a judge that raises are unread pages
    (`tool-error`, `empty-result`, `judge-error`; 0.95.4, dev 1103: none says anything about the account). The judge is `page_warning.verdict(raw, kind=kind)`; an older one that takes no `kind`
    is called as `verdict(raw)`. `removed` is a posting's and a panel's word only: a results or reply judge that says it is a verdict nobody can read (`unparsable-verdict`), never a removed page."""
    if tool_error:
        return "unread", None, None, "tool-error"
    if raw is None or (isinstance(raw, (str, bytes, bytearray)) and not raw.strip()):
        return "unread", None, None, "empty-result"
    try:
        params = inspect.signature(page_warning.verdict).parameters
        args = dict(({"kind": kind} if "kind" in params else {}), **({"job": job} if kind == "panel" and "job" in params else {}))
        line = page_warning.verdict(raw, **args)
    except Exception:                   # noqa: BLE001 - a judge that cannot answer is an unread page, never a crash and never an ordinary one
        return "unread", None, None, "judge-error"
    parsed = parse_verdict(line)
    if parsed[0] == "removed" and kind not in ("posting", "panel"):
        return "unread", None, None, "unparsable-verdict"
    if parsed[0] == "empty" and kind != "results":       # dev 1149: only a results page can say its search found nothing
        return "unread", None, None, "unparsable-verdict"
    return parsed


def judge_page_detail(raw, tool_error=False, kind="results", job=None):
    """`judge_page`'s four parts and a fifth, `phrases` (dev 1090): for a warning decided by a phrase, `page_warning.phrases_for(raw, kind)` held to the verdict's own kind (the decisive phrases of that kind
    and the in-region ones), else `[]`. A judge with no `phrases_for`, or one that raises, gives `[]`: the row loses its naming, never its warning."""
    word, wkind, cards, reason = judge_page(raw, tool_error, kind, job)
    phrases = []
    if word == "warning" and not tool_error and getattr(page_warning, "phrases_for", None):
        try:
            found = page_warning.phrases_for(raw, kind)
        except Exception:               # noqa: BLE001 - the naming is a courtesy to the owner; the warning is already decided
            found = []
        if any(not p["in_region"] and p["kind"] == wkind for p in found):
            phrases = [p for p in found if p["in_region"] or p["kind"] == wkind]
    return word, wkind, cards, reason, phrases


def _not_the_script(out):
    """A result that did not come from the shipped script: refused, nothing written, exit 2."""
    out("PAGE REFUSED reason=%s. Run the printed script exactly as printed. %s" % (page_warning.REFUSED_REASON, NOT_THE_SCRIPT_TAIL))
    return EXIT_REFUSED_SCRIPT


def _ended(recs, run_id):
    """`(warning, returned, unread)`: the warning that applies to this run (any run's, appended after its start), this run's own `returned` search row, and the unread row that ended this
    run's LinkedIn work (0.95.4, `search_state.unread_end_for_run`), any or all."""
    warn = ss.warning_for_run(recs, run_id)
    ret = next((r for r in reversed(recs) if r.get("event") == "pass" and r.get("kind") == "linkedin" and r.get("phase") == "returned"
                and r.get("scope") == "search" and r.get("run_id") == run_id), None)
    return warn, ret, ss.unread_end_for_run(recs, run_id)


def _unread_headline(row):
    """`LINKEDIN UNREAD pages=3 reason=<word>. ...`: what ends a run's LinkedIn work on unreadable pages, and says the scheduled search is NOT affected."""
    return ("LINKEDIN UNREAD pages=%d reason=%s. %d LinkedIn pages in a row could not be read, so this run's LinkedIn work ends here. It is NOT a LinkedIn warning: nothing about your account "
            "was seen, the scheduled search stays ON and the next run tries again" % (ss.UNREAD_STOP_AFTER, row.get("reason"), ss.UNREAD_STOP_AFTER))


def _record_unread(root, recs, run_id, n, kind, reason, now):
    """Write the unread row of one page and return `(count in a row, ended row or None)` with it counted."""
    row = record_search_page(root, run_id, n, "unread", 0, at=now, page=kind, reason=reason)
    return ss.unread_streak(list(recs) + [row], run_id)


def _close_search(root, recs, run_id, now):
    """The `returned` row of a search whose run's LinkedIn work ended on unread pages: `reached` when a results page of this run was ordinary, else `unreachable` with reason
    `linkedin-unread`, which `search_state.scheduled_stopped` neither counts nor ends on (review F1: `not-readable` there made three such scheduled runs stop the scheduled search,
    the opposite of the owner's rule that unreadable pages never turn it off)."""
    if _page_rows(recs, run_id, "page"):
        record_search_pass(root, run_id, "linkedin", "returned", jobsearch="reached", at=now)
    else:
        record_search_pass(root, run_id, "linkedin", "returned", jobsearch="unreachable", reason="linkedin-unread", at=now)


def _stop(out, headline, tail=STOP_TAIL):
    out("STOP %s. %s" % (headline, tail))
    return EXIT_STOP


def _off_headline(kind, reason):
    """`LINKEDIN WARNING kind=<kind>[ reason=<word>]. [<what a reason means>] The scheduled LinkedIn search is OFF until the owner turns it on`."""
    row = {"kind": kind, "reason": reason}
    return "LINKEDIN WARNING kind=%s%s. %sThe scheduled LinkedIn search is OFF until the owner turns it on" % (
        kind, (" reason=%s" % reason) if reason else "", (ss.reason_note(row) + " ") if ss.reason_note(row) else "")


def _ended_headline(warn, ret, unread=None):
    """What an already ended run says: its warning, the unread pages that ended it, or how its search returned."""
    if warn:
        return _off_headline(warn.get("kind"), warn.get("reason"))
    if unread:
        return _unread_headline(unread)
    return "SEARCH RETURNED jobsearch=%s%s" % (ret.get("jobsearch"), (" reason=%s" % ret["reason"]) if ret.get("reason") else "")


def _refuse(out, reason, sentence, ends_pass=False):
    out("%sPAGE REFUSED reason=%s. %s %s" % ("STOP " if ends_pass else "", reason, sentence, STOP_TAIL if ends_pass else REFUSED_TAIL))
    return EXIT_STOP


def _page_rows(recs, run_id, step):
    return [r for r in recs if isinstance(r, dict) and r.get("event") == "linkedin-search-page" and r.get("run_id") == run_id and r.get("step") == step]


def gate_refusal(recs, disp, run_id, n):
    """`(reason, sentence, ends_pass)` for the first gate rule an ORDINARY results page of plan entry `n` breaks, else None (see the module docstring)."""
    entry = next(e for e in disp["plan"] if e["n"] == n)
    if not entry.get("do"):
        return "later-pair", "n=%d is a pair this search leaves for a later search, so its page is not opened in this pass." % n, False
    judged = {r["n"] for r in _page_rows(recs, run_id, "page") + [r for r in _page_rows(recs, run_id, "unread") if r.get("page", "results") == "results"]}
    if n in judged:
        return "reopened", "n=%d was already judged in this run: a results page is judged once, never reopened, retried or read again after a resume." % n, False
    limit = min(MAX_SEARCHES, sum(1 for e in disp["plan"] if e.get("do")))
    if len(judged) >= limit:
        return "pass-cap", "this pass has already judged %d results pages (at most %d, and no more than the plan's pairs)." % (len(judged), MAX_SEARCHES), True
    return None


def run(root, run_id, n, raw, tool_error=False, now=None, out=print):
    """Judge one results page and record what it ends. Returns 0 (ordinary, counted), 3 (stop or refused) or 2 (a call that names no search of this run, or a result that is not the shipped script's:
    nothing written, the search stays on)."""
    recs = read(root)
    disp = ss.dispatched_search(recs, run_id)
    if disp is None:
        out("search-warning: run %s has no search-plan dispatch: run `linkedin_sweep.py search-plan` first (nothing recorded)" % run_id)
        return EXIT_USAGE
    if n not in {e["n"] for e in disp["plan"]}:
        out("search-warning: --n %r is not a query of this run's plan (1..%d) (nothing recorded)" % (n, len(disp["plan"])))
        return EXIT_USAGE
    now = now or now_iso()
    warn, ret, unread = _ended(recs, run_id)
    if warn or ret or unread:
        if warn and not ret:        # ANOTHER run's warning ended this search: close it, so it is not left as a crashed pass
            record_search_pass(root, run_id, "linkedin", "returned", jobsearch="unreachable", reason="linkedin-warning", at=now)
        elif unread and not ret:    # this run's unread pages (a posting or reply dispatch's) ended its LinkedIn work before this search closed
            _close_search(root, recs, run_id, now)
        return _stop(out, _ended_headline(warn, ret, unread))
    word, kind, cards, reason, phrases = judge_page_detail(raw, tool_error, "results")
    if word == "refused":
        return _not_the_script(out)
    if word == "unread":
        refusal = gate_refusal(recs, disp, run_id, n)
        if refusal:
            return _refuse(out, *refusal)
        count, ended = _record_unread(root, recs, run_id, n, "results", reason, now)
        if ended:
            _close_search(root, read(root), run_id, now)
            return _stop(out, _unread_headline(ended), UNREAD_STOP_TAIL["results"])
        out(UNREAD_LINE % (reason, count, ss.UNREAD_STOP_AFTER, UNREAD_NEXT["results"]))
        return EXIT_STOP
    if word == "ordinary":
        refusal = gate_refusal(recs, disp, run_id, n)
        if refusal:
            return _refuse(out, *refusal)
        record_search_page(root, run_id, n, "page", cards or 0, at=now)
        out("PAGE ORDINARY cards=%d" % (cards or 0))
        return EXIT_OK
    if word == "empty":                 # dev 1149 (public 339): LinkedIn says the search found nothing. A read page with zero cards: counted, and it resets the unread count
        refusal = gate_refusal(recs, disp, run_id, n)
        if refusal:
            return _refuse(out, *refusal)
        record_search_page(root, run_id, n, "page", 0, at=now)
        out(EMPTY_LINE)
        return EXIT_OK
    if word == "warning":
        record_linkedin_warning(root, run_id, kind, bool(disp.get("attended")), n, at=now, reason=reason, phrases=phrases)
        record_search_pass(root, run_id, "linkedin", "returned", jobsearch="unreachable", reason="linkedin-warning", at=now)
        return _stop(out, _off_headline(kind, reason))
    record_search_pass(root, run_id, "linkedin", "returned", jobsearch="unreachable", reason="not-readable", at=now)
    return _stop(out, "NO-PAGE reason=not-readable (no LinkedIn page was shown)")


def _page_row(root, recs, run_id, step, kind, reason, now, out):
    """`(row, None)` after writing the `linkedin-search-page` row of one page, `(None, <version>)` when the profile is not pinned to the release that row needs (0.96.0 for a panel or a retry
    row, 0.94.0 otherwise: the pin is asked FIRST, so a refused write is never read as an unpinned profile), and `(None, True)` when a pinned profile's write was refused (the line is printed)."""
    need = RECORDS_PIN if kind == "panel" or step == "retry" else ROLE_FIRST_PIN
    if earliest_pin_at(recs, need) is None:
        return None, need
    try:
        return record_search_page(root, run_id, 1, step, 0, at=now, page=kind, reason=reason), None
    except JournalError as e:
        out(PANEL_REFUSED % e)
        return None, True


def _offer_retry(root, recs, run_id, url, reason, now, out):
    """A posting page that failed (`reason` the unread word) or is shown as removed (`reason` `removed`): write its `retry` row and print `RETRY PANEL <address>`, and return the exit code (0, or 2 when
    the journal refused the row). None when no retry can be offered (no `--url`, an address with no job id, or a profile not pinned to 0.96.0): the caller then does what 0.95.4 did."""
    panel = panel_retry.panel_url(url) if url else None
    if not panel or earliest_pin_at(recs, RECORDS_PIN) is None:
        return None
    row, bad = _page_row(root, recs, run_id, "retry", "posting", reason, now, out)
    if bad:
        return EXIT_USAGE
    out(RETRY_LINE % (panel, "is shown as removed" if reason == "removed" else "could not be read (reason=%s)" % reason, panel))
    return EXIT_OK


def _read_page(root, recs, run_id, kind, now, out, line):
    """An ordinary page (or a removed panel: LinkedIn answered with a readable page): the `read` row that resets the run's unread count, then `line`. An unpinned profile stores no count: the page is still ordinary."""
    row, bad = _page_row(root, recs, run_id, "read", kind, None, now, out)
    if bad is True:
        return EXIT_USAGE
    out("%s (not counted: this profile is not pinned to jobsearch %s yet)" % (line, bad) if bad else line)
    return EXIT_OK


def _unread_page(root, recs, run_id, kind, reason, now, out):
    """One page the check could not read: the `unread` row (a unit), then the page's line, or the STOP when it is the third in a row. Exit 3."""
    nxt = UNREAD_NEXT[kind] % reason if kind in ("posting", "panel") else UNREAD_NEXT[kind]
    row, bad = _page_row(root, recs, run_id, "unread", kind, reason, now, out)
    if bad is True:
        return EXIT_USAGE
    if bad:            # an unpinned profile cannot store the count: the page is still unread, and the line says the limit is not held
        out("%s (NOT COUNTED: this profile is not pinned to jobsearch %s yet, so the limit of %d in a row is not held)" % (
            UNREAD_LINE % (reason, 1, ss.UNREAD_STOP_AFTER, nxt), bad, ss.UNREAD_STOP_AFTER))
        return EXIT_STOP
    count, ended = ss.unread_streak(list(recs) + [row], run_id)
    if ended:
        return _stop(out, _unread_headline(ended), UNREAD_STOP_TAIL[kind])
    out(UNREAD_LINE % (reason, count, ss.UNREAD_STOP_AFTER, nxt))
    return EXIT_STOP


def _other_kind(raw, kind):
    """`(path, kind)` when the page's first read is at a path of another page kind than `kind` (and of none of `kind`'s own), else None. Read tolerantly: anything it cannot read is None."""
    try:
        value = json.loads(raw) if isinstance(raw, (str, bytes, bytearray)) else raw
        path = value["first"]["path"]
    except (TypeError, ValueError, KeyError):
        return None
    kinds = [k for k in page_warning.kinds_of_path(path) if k in PAGE_KINDS]
    return (path, kinds[0]) if kinds and kind not in kinds else None


def run_page(root, run_id, kind, raw, tool_error=False, now=None, out=print, url=None):
    """Judge one posting, reply or panel page (`kind`) of run `run_id` (the owner's condition covers any LinkedIn page, 19.6). A warning is recorded exactly as a search's is (the scheduled search goes off,
    every opener refuses in this run) and ends the run's LinkedIn work; a page after a warning is not let through. `url` is the address the page was opened from: a posting's is the job view's (a failed
    or removed one is retried in the panel, `_offer_retry`), a panel's names the job the page must show (`wrong-job`). Returns 0 (ordinary, removed, a retry offered, or no page was shown), 3 (stop),
    or 2 (a result that is not the shipped script's, a panel call with no job address, or a write the journal refused: nothing counted)."""
    if kind not in PAGE_KINDS:
        out(UNSUPPORTED_KIND % (kind, ", ".join(PAGE_KINDS)))
        return EXIT_USAGE
    job = panel_retry.job_id(url) if kind == "panel" else None
    if kind == "panel" and not job:
        out("page-warning: --kind panel needs --url <the panel address> naming the job (currentJobId=<digits>) (nothing recorded)")
        return EXIT_USAGE
    recs = read(root)
    now = now or now_iso()
    warn, unread = ss.warning_for_run(recs, run_id), ss.unread_end_for_run(recs, run_id)
    if warn or unread:
        return _stop(out, _ended_headline(warn, None, unread), STOP_TAIL_PAGE)
    word, wkind, _cards, reason, phrases = judge_page_detail(raw, tool_error, kind, job)
    if word == "refused":
        return _not_the_script(out)
    if word == "ordinary":
        return _read_page(root, recs, run_id, kind, now, out, "PAGE ORDINARY")
    if word == "unread" and reason == "wrong-path":
        other = _other_kind(raw, kind)
        if other:                       # the caller judged a page of another kind (no account signal: those are judged first): a usage error, never an unread page (dev 1128)
            out(WRONG_KIND % (other[0], other[1], kind, other[1]))
            return EXIT_USAGE
    if word == "unread":
        retried = _offer_retry(root, recs, run_id, url, reason, now, out) if kind == "posting" else None
        return retried if retried is not None else _unread_page(root, recs, run_id, kind, reason, now, out)
    if word == "removed":
        if kind == "panel":
            return _read_page(root, recs, run_id, kind, now, out, PANEL_REMOVED_LINE % url)
        retried = _offer_retry(root, recs, run_id, url, "removed", now, out) if kind == "posting" else None
        if retried is not None:
            return retried
        out(REMOVED_LINE)
        return EXIT_OK
    if word == "no-page":
        out("PAGE NO-PAGE: no LinkedIn page was shown (nothing recorded)")
        return EXIT_OK
    try:
        record_linkedin_warning(root, run_id, wkind, False, 1, at=now, reason=reason, page=kind, phrases=phrases)
    except JournalError:                # an unpinned profile cannot store the event: the page still ends this run's LinkedIn work, and the line says nothing was recorded
        return _stop(out, "%s (NOT RECORDED: this profile is not pinned to jobsearch 0.94.0 yet, so nothing could be written)" % _off_headline(wkind, reason), STOP_TAIL_PAGE)
    return _stop(out, _off_headline(wkind, reason), STOP_TAIL_PAGE)
