#!/usr/bin/env python3
"""The run's own footprint, queried — never composed. Public #85.

WHY THIS EXISTS
----------------
A scheduled daily run posted a coordinator-queue summary asserting "no change across mail, the
professional network, and sourcing." In the same run it had recorded a genuine inbound reply and
repaired a pre-existing gap in the message store — real writes. Neither was committed; both sat
in the working tree until a later, unrelated session happened to run `git status`. The summary
was composed independently of what the run actually did, and the run ended with a dirty tree it
never flagged anywhere.

⭐ THE STANDING RULE (CLAUDE.md): a fact a run knows comes out of the queryable store, never out
of narrative. So the summary is not written; it is COMPUTED — a query over this run's own journal
events (`swept` / `probe` / `note` / `gap`) and its own `git status --porcelain` / `git diff
--stat` at the moment of the call. The model may `--annotate` free text UNDER the generated
headline; it can never alter the headline's CHANGED / NO CHANGE claim, and an annotation that
contradicts the machine-measured footprint is refused outright rather than posted.

⭐⭐ THE FOOTPRINT SHAPE IS DEFINED ONCE, HERE (`footprint()`) — `journal.py --end` imports this
function (lazily, so the foundational ledger module never depends on this higher-level one at
import time — see that file's own comment) and writes its result onto the `end` event; this
script's own `--post` calls the same function again, independently, at its own (earlier) moment
in the run. **The two calls are NOT required to agree in value** — they measure the tree at two
different points on purpose: `--post` runs BEFORE the commit (so a real diff shows up as the
run's substance), `--end` runs AFTER the commit/push attempt, as the run's genuinely last action
(so a clean tree there is the proof the writes actually persisted, and a dirty one is exactly
#85's failure — a run that wrote and never committed). `check_runs.py` reads both independently:
an `end` event with no `footprint` field at all (the computation failed, or the run predates this
feature) is its own loud finding, separate from a `--post` whose OWN headline disagreed with its
OWN stored footprint.

⭐ dev #703 / public #155 — THE POSTED TEXT IS CHECKED WHOLE, AT POST TIME. `--annotate` was
already refused when it contradicted the footprint (public #85), but the detail also carries the
run's own journal `note` rows (`journal.py --note`, append-only), and a note beginning "Quiet
run." was stored beside a footprint that showed writes — `check_runs.py` then went red on it at
the next session start, after the contradiction was already durable. `--post` now runs the SAME
`disagrees()` over the text `check_runs.py` will later read (headline + detail, annotation
included), and the two sources are treated DIFFERENTLY on purpose:

  * An `--annotate` text that disagrees is REFUSED (exit 2, nothing posted, the phrase and the
    text named): the caller can reword it and post again.
  * A JOURNAL NOTE that disagrees is WITHHELD, and the post goes ahead (exit 0). A note already
    in the journal cannot be un-written, so refusing the post would leave a run that wrote
    "Quiet run." unable to post its summary at all — and an unattended run would lose the summary
    entirely, where §14 of the daily-run skill requires one even on a quiet run. The headline is
    still generated from the footprint; the contradicting note is replaced in the detail by
    `note withheld: it claimed '<phrase>' but the footprint shows <N> changed file(s)`, and a line
    naming the phrase goes to stderr. The stored row therefore never carries the contradiction.

`disagrees()` knows that marker (it strips it before scanning), because the marker quotes the very
phrase it withheld: without that, `check_runs.py` would flag every row this script posts with a
withheld note. A row stored BEFORE this change, with the contradiction in its detail, is still
flagged by `check_runs.py` as it always was. One definition: there is no second phrase list here
and none in `check_runs.py`.

⭐ dev #703 — THE FOOTPRINT ALSO COUNTS WHAT THE RUN COMMITTED. `files` is `git diff --stat
HEAD`: only what is still uncommitted. A run that commits mid-way (to settle a tree before a
sync, say) would understate its own change to the point of calling itself quiet. `journal.py
--start` therefore records the HEAD it started on (`start_sha`, a new optional field on new
`start` events only) and the footprint adds `committed`: `git diff --name-only <start_sha> HEAD`.
`None` means NOT MEASURED, never "nothing committed": a run started before this field existed,
a start sha git cannot resolve (history rewritten), or no git at all. The detail line then says
`committed: not measured (no start sha)`, and the rest of the footprint is measured exactly as
before. Two stated limits: (1) the journal file itself (`data/runs.jsonl`) is not counted, since
`--start` writes it, so counting it would make every run that ever commits "changed" by
construction; (2) the range is a plain commit range, so a `git pull` mid-run that brings in
OTHER sessions' commits counts too. That over-states, which fails safe: a quiet claim is
refused when in doubt. Untracked files are not listed by git diff; they still count through
`tree_dirty`.

⭐ MESSAGES FROM PEOPLE COME FIRST (0.97.0, dev 1133 a): the printed summary opens with `your_move.messages_block_lines` above the headline; the posted row is
unchanged, because `check_runs.py` runs `disagrees()` over that stored text and a person's own words are not this run's claim about its footprint.

Usage:
    python3 run_summary.py --run <id>                       # print the generated summary
    python3 run_summary.py --run <id> --post                # ...and post it to the inbox
    python3 run_summary.py --run <id> --post --annotate "…" # + free text UNDER the headline
    python3 run_summary.py --run <id> --check "<posted text>"
        # does <posted text>'s change/no-change claim agree with this run's own footprint?
        # (the check_stale_claims.py shape: scans for 'no change'/'nothing new'/'quiet run'/
        # 'no replies' and is red only when the footprint shows the claim is false)

Python 3.9+. Standard library only.
"""

import argparse
import datetime
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root
from browser_fallback import run_lines as _fallback_lines
from searching import query_plan as _qplan, unpolled_boards as _unpolled, every_board as _every, local_titles as _lt   # 0.98.0 (dev 1145): an aggregator nobody polls; 0.99.0 (dev 1164)
from pursuits import research_record as _research, owed_followups as _owed     # 0.100.0 (dev 1172): the follow-ups owed, moved here from the applying view
import journal as _journal, _dates   # _dates.fromiso: an ISO time ending in Z (dev 1177)
import inbox as _inbox
from browser_fallback import hidden_passes as _hidden_passes   # dev #1026: hidden-pane LinkedIn passes block
import handback as _handback        # handback.py: the hand-back contract (dev #811 / #812); kept_where()
# dev #820 / public #175: `lifecycle.py` owns the text of process state (`process_report().headline`).
# Named here by file because a bare `import` is invisible to `publish_manifest.py`'s reachability closure.
import lifecycle as _lifecycle
import your_move as _your_move        # 0.97.0 (dev 1133 a): `messages_block_lines`, the messages-from-people block, printed before the headline
# Moved out of this file by split_module.py; every moved name stays importable from here until the tests move.
from browser_fallback.roles_parts import (
    _quarantine_clause,
    _query_reads_line,
    feeds_line,
    _plural,
    _partial_causes,
    _board_attended,
    _board_coverage_line,
    _pane_account,
)

# ⭐ public #85 (§B.3, the check_stale_claims.py shape) — a posted text is red only when it
# CONTAINS one of these AND the footprint it is describing shows real activity. Absence of a
# phrase is never itself a finding; this scans for the specific claim the incident made.
NO_CHANGE_PHRASES = ("no change", "nothing new", "quiet run", "no replies")

_DIFFSTAT_FILE_RE = re.compile(r"^\s*(.+?)\s+\|\s+\d+")
_DIFFSTAT_SUMMARY_RE = re.compile(
    r"(\d+)\s+files? changed(?:,\s*(\d+)\s+insertions?\(\+\))?(?:,\s*(\d+)\s+deletions?\(-\))?")


class RunSummaryError(ValueError):
    """A footprint that cannot be computed. Loud on purpose — a run id with no `start` event
    has no window to measure anything against, and guessing one would be worse than refusing."""


def _git(root, *args):
    """None means "could not ask" (no git, no repo, a timeout) — NEVER treated as "clean". A
    profile is guaranteed to be a git repository by the time anything here runs (sync.py's own
    precondition), so this is a defensive fallback, not the expected path."""
    try:
        r = subprocess.run(["git", "-C", root] + list(args),
                           capture_output=True, text=True, timeout=15, encoding="utf-8")
    except (FileNotFoundError, OSError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout


def _parse_diffstat(text):
    if not text:
        return [], 0, 0
    files, insertions, deletions = [], 0, 0
    for line in text.splitlines():
        m = _DIFFSTAT_FILE_RE.match(line)
        if m:
            files.append(m.group(1).strip())
            continue
        m = _DIFFSTAT_SUMMARY_RE.search(line)
        if m:
            insertions = int(m.group(2) or 0)
            deletions = int(m.group(3) or 0)
    return files, insertions, deletions


def _tree_dirty_count(porcelain):
    if porcelain is None:
        return None
    return len([l for l in porcelain.splitlines() if l.strip()])


def _run_window(recs, run_id, at=None):
    """(start_at, as_of) for this run — the ONLY place this window is computed, because
    `swept`/`probe` rows carry no `run_id` of their own (see journal.py's own shapes) and must
    be attributed by TIME instead. `at`, when given, is the call's own timestamp (tests pass a
    fixed one via `--at`, matching journal.py's own convention); otherwise "now"."""
    starts = [r for r in recs if r.get("event") == "start" and r.get("run_id") == run_id]
    if not starts:
        raise RunSummaryError(
            "no journal 'start' event for run %r — a footprint needs a window to measure "
            "swept/probe coverage against, and there is nothing here to build one from" % run_id)
    start_at = starts[0].get("at") or ""
    as_of = at or _journal.now_iso()
    return start_at, as_of, starts[0].get("kind")


_SHA_RE = re.compile(r"^[0-9a-f]{7,64}$")


def _start_sha(recs, run_id):
    """The HEAD `journal.py --start` recorded for this run, or None (an older `start` event, or
    git could not be asked at the time). A malformed value is None too: a start sha is data read
    back from a file, and it is handed to git, so it must look like a sha or it is not used."""
    for r in recs:
        if r.get("event") == "start" and r.get("run_id") == run_id:
            sha = r.get("start_sha")
            return sha if isinstance(sha, str) and _SHA_RE.match(sha) else None
    return None


def drop_journal(paths):
    """The ONE definition of "the journal is not a file the run left": `paths` deduplicated, sorted, minus the journal
    itself (a run writes it by running, so listing it would blame every run for the ledger). Used by `committed_paths`
    (dev #703) and by `dead_run_paths` for both of its parts (dev #836), never copied."""
    journal = _journal.JOURNAL.replace(os.sep, "/")
    return sorted({p for p in paths if p and p != journal})


def until_instant(last_at, utc_offset=None):
    """`(git instant, exact)` for a naive local `last_at` (dev #836, N3). `at` is local time with no zone, and `git log
    --before` takes an INSTANT, so the writer's recorded `utc_offset` (`+HH:MM`) turns it into `<epoch> +0000`. With no
    offset recorded the instant is read in THIS machine's zone and `exact` is False: the bound is approximate (the
    writer's zone is unknown). `(None, False)` when `last_at` is unreadable."""
    try:
        naive = _dates.fromiso(str(last_at))
    except (TypeError, ValueError):
        return None, False
    if utc_offset and re.match(r"^[+-]\d\d:\d\d$", str(utc_offset)):
        sign = -1 if utc_offset[0] == "-" else 1
        tz = datetime.timezone(sign * datetime.timedelta(hours=int(utc_offset[1:3]), minutes=int(utc_offset[4:6])))
        return "%d +0000" % int(naive.replace(tzinfo=tz).timestamp()), True
    return "%d +0000" % int(naive.astimezone().timestamp()), False


def committed_paths(root, start_sha, until=None, utc_offset=None):
    """dev #703 / public #155 — the paths this run committed: `git diff --name-only <start_sha>
    HEAD`, minus the journal file (see the module docstring for both limits). None means NOT
    MEASURED — no start sha, or git cannot resolve it — and is never an empty list: an
    unmeasured value must not read as "nothing was committed".

    dev #836 (0.88.0): with `until` (a dead run's own last journal record, naive local), the answer is bounded by that
    run's OWN last activity: `git log --name-only -z --format= --before=<instant> <start_sha>..HEAD`, so a later
    SessionStart migrate commit, a later interactive session and the next run's commits are not blamed on it. The
    paths are de-duplicated (`git log` repeats a file once per commit). The no-`until` path is unchanged."""
    if not start_sha:
        return None
    if until is None:
        out = _git(root, "diff", "--name-only", "-z", start_sha, "HEAD", "--")
    else:
        instant, _exact = until_instant(until, utc_offset)
        if instant is None:
            return None
        out = _git(root, "log", "--name-only", "-z", "--format=", "--before=%s" % instant,
                   "%s..HEAD" % start_sha, "--")
    if out is None:
        return None
    return drop_journal(out.split("\0"))


def dead_run_paths(root, dead, recs):
    """dev #836 (design 9.3): what a run that DIED left, from its `run_states` row `dead` and the journal `recs`.

        {"committed":   [paths] | None,  "committed_note":   str | None,
         "uncommitted": [paths] | None,  "uncommitted_note": str}

    COMMITTED: `committed_paths(root, start_sha, until=last_at)`, so only commits at or before the run's own last record.
    None is `not measured` (no start sha, no readable last record time, git could not answer), never an empty list. Its note
    says `bound approximate: writer's zone unknown` when the start recorded no UTC offset, and `as pushed by its machine`
    when another machine wrote the run (commits that machine never pushed are invisible here).
    UNCOMMITTED, only on the dead run's OWN machine: the `dirty_at_start` of the next start on that machine, else the live
    tracked status (`uncommitted on this machine now (no later run here)`). On another machine, or with no machine id
    recorded, it is `not measured` and says why: another machine's dirty files are never blamed on this run.
    STATED LIMITS: a commit the run made after its last journal record is not named; committer time is compared across
    machines, so clock skew moves the bound by the skew; a profile directory COPIED between machines shares one id."""
    res = {"committed": None, "committed_note": None, "uncommitted": None, "uncommitted_note": ""}
    sha, last_at = dead.get("start_sha"), dead.get("last_at")
    me, theirs = _journal.machine_id(root, create=False), dead.get("machine")
    if not sha:
        res["committed_note"] = "not measured (no start sha)"
    elif until_instant(last_at, dead.get("utc_offset"))[0] is None:
        res["committed_note"] = "not measured (no readable last record time)"
    else:
        paths = committed_paths(root, sha, until=last_at, utc_offset=dead.get("utc_offset"))
        if paths is None:
            res["committed_note"] = "not measured (git could not answer)"
        else:
            res["committed"] = paths
            notes = []
            if not until_instant(last_at, dead.get("utc_offset"))[1]:
                notes.append("bound approximate: writer's zone unknown")
            if theirs and me != theirs:
                notes.append("as pushed by its machine")
            res["committed_note"] = "; ".join(notes) or None
    if not theirs:
        res["uncommitted_note"] = "not measured (no machine id)"
    elif me != theirs:
        res["uncommitted_note"] = "on another machine: not measured here"
    else:
        later = sorted((r for r in recs if r.get("event") == "start" and r.get("machine") == theirs
                        and (r.get("at") or "") > (dead.get("at") or "")), key=lambda r: r.get("at") or "")
        if later:
            d0 = later[0].get("dirty_at_start")
            if isinstance(d0, list):
                res["uncommitted"] = drop_journal(d0)
                res["uncommitted_note"] = "left uncommitted before the next run on this machine began"
            else:
                res["uncommitted_note"] = "not measured (the next run here recorded no dirty list)"
        else:
            now_paths = _journal.dirty_paths(root)
            if now_paths is None:
                res["uncommitted_note"] = "not measured (git could not answer)"
            else:
                res["uncommitted"] = drop_journal(now_paths)
                res["uncommitted_note"] = "uncommitted on this machine now (no later run here)"
    return res


def footprint(root, run_id, recs=None, at=None):
    """⭐⭐ THE ONE SHAPE — see the module docstring. Returns a JSON-safe dict:

        files          [changed filename, ...]   — from `git diff --stat HEAD` (uncommitted)
        committed      [path, ...] or None        — dev #703: paths committed since the run's
                                                      recorded `start_sha`; None = NOT MEASURED
                                                      (no usable start sha), never "none"
        insertions     int
        deletions      int
        tree_dirty     int or None                — `git status --porcelain` line count;
                                                      None means "could not be verified"
        swept_ok       int                         — successful `swept` rows in this run's window
        swept_failed   [mailbox, ...]              — failed `swept` rows in this run's window
        probes         int                         — `probe` rows in this run's window
        gaps_open      [gap_id, ...]               — gaps THIS run opened that are still open
        notes          int                         — `note` rows this run wrote (run_id-tagged)

    `notes`, `gaps_open` are attributed by the journal's own `run_id` field (exact); `swept`,
    `probe` have none and are attributed by falling inside [start_at, as_of] instead — stated
    here rather than silently assumed, because it is the one approximation in an otherwise exact
    computation.
    """
    recs = _journal.read(root) if recs is None else recs
    start_at, as_of, _kind = _run_window(recs, run_id, at=at)

    def _in_window(r):
        when = r.get("at") or ""
        return start_at <= when <= as_of

    swept = [r for r in recs if r.get("event") == "swept" and _in_window(r)]
    probes = [r for r in recs if r.get("event") == "probe" and _in_window(r)]
    notes = [r for r in recs if r.get("event") == "note" and r.get("run_id") == run_id]
    gaps = [g for g in _journal.open_gaps(recs) if g.get("run_id") == run_id]
    # dev #834 (M5): the network actions THIS run took, by the journal's own `run_id` (exact, like `notes`).
    net_actions = network_actions(recs, run_id)

    porcelain = _git(root, "status", "--porcelain")
    diffstat = _git(root, "diff", "--stat", "HEAD")
    files, insertions, deletions = _parse_diffstat(diffstat)

    return {
        "files": files,
        "committed": committed_paths(root, _start_sha(recs, run_id)),
        "insertions": insertions,
        "deletions": deletions,
        "tree_dirty": _tree_dirty_count(porcelain),
        "swept_ok": sum(1 for r in swept if r.get("ok")),
        "swept_failed": [r.get("mailbox") for r in swept if not r.get("ok")],
        "probes": len(probes),
        "gaps_open": [g.get("gap_id") for g in gaps],
        "notes": len(notes),
        "network": net_actions,
    }


def network_actions(recs, run_id):
    """⭐ dev #834 (M5) — how many NETWORK actions this run took: the reach-outs its `network` event planned
    (until 0.97.0 the reach-out planner wrote that event, design 7; kept so an older journal still counts) plus the companies its `companies-raised` event raised for
    the owner to look into (a row no run has written since 0.97.0, kept for the same reason). Counted from the journal, attributed by `run_id`
    like `notes`, never from narrative. A run with no applications and a network action is not a quiet run:
    zero applications in flight is a normal state, and the network is the work."""
    planned = sum(int(r.get("planned") or 0) for r in recs
                  if r.get("event") == "network" and r.get("run_id") == run_id)
    raised = sum(len(r.get("raised") or []) for r in recs
                 if r.get("event") == "companies-raised" and r.get("run_id") == run_id)
    return planned + raised


def network_line(recs, run_id, root):
    """⭐ dev #834 (M5; design 10.4) — the run's network line, COUNTS ONLY:

        network: drafted 3 · replies 0 · chats to record 1

    It never says "no replies" or any other `NO_CHANGE_PHRASES` entry: `--post` refuses a headline that
    contains one over a run that changed files, and a run that only drafted changed `outreach/drafts.md`.
    `replies 0` is a count, not the phrase. `drafted` is what the run's `network` event planned,
    `chats to record` is the Network list's own rows (`funnel_report.py`'s `network_rows`, the derivation the dashboard also renders)
    and `replies` the wins whose `responded_on` is the run's day. (0.97.0, dev 1142: there is no company raise, so no `look into` count.) A figure that cannot be derived prints
    `not checked`, never a zero."""
    import funnel_report as _funnel                 # named by file: publish_manifest's closure reads it
    start_at, _as_of, _kind = _run_window(recs, run_id)
    day = start_at[:10]
    planned = sum(int(r.get("planned") or 0) for r in recs
                  if r.get("event") == "network" and r.get("run_id") == run_id)
    try:
        rows = _funnel.network_rows(root, day)["rows"]
        chats = str(sum(1 for r in rows if r["group"] in ("chat", "booking")))
    except Exception:                                           # noqa: BLE001 - said, never a zero
        chats = "not checked"
    try:
        replies = str(sum(1 for t in _funnel._net_rows(root, "touches.jsonl")
                          if t.get("responded_on") == day and _funnel.touch_is_win(t)))
    except Exception:                                           # noqa: BLE001
        replies = "not checked"
    return "network: drafted %d · replies %s · chats to record %s" % (planned, replies, chats)


UPGRADE_NOTICE_DAYS = 7


def upgrade_notice(recs, run_id):
    """⭐ dev #834 (M5; design 10.4) — the ONE line a migration that landed unattended gives the owner: for
    `UPGRADE_NOTICE_DAYS` days after the profile's 0.86.0 `profile-schema` pin, the RUN SUMMARY says the
    profile is on network-first. It is news, not a decision and not a pipeline alert, so it is NOT on the
    dashboard (`check_dashboard_coverage.py` holds the page's top to the owner's C7 request). Derived at the
    run, never stored: the age is the pin's own date (no acknowledgement state; a stored "seen" flag would
    be a second fact for one line). Returns None outside the window or with no pin.

    Only what this run can derive is stated: the date of the pin. (0.97.0, dev 1142: no company is raised and no role is held for a company's
    approval, so the notice no longer counts either.)"""
    def key(v):
        try:
            return tuple(int(x) for x in str(v).split("."))
        except ValueError:
            return (0,)
    pins = sorted(str(r.get("at") or "") for r in recs
                  if r.get("event") == "profile-schema" and key(r.get("min_engine")) >= (0, 86, 0))
    if not pins:
        return None
    start_at, _as_of, _kind = _run_window(recs, run_id)
    try:
        age = (datetime.date.fromisoformat(start_at[:10]) - datetime.date.fromisoformat(pins[0][:10])).days
    except ValueError:
        return None
    if not 0 <= age < UPGRADE_NOTICE_DAYS:
        return None
    text = "upgraded to network-first on %s" % pins[0][:10]
    return text + "; your roles-per-run setting is left in place for older engines and no longer read"


def changed(fp):
    """Is there anything to report? `swept_ok` (a sweep that ran and found nothing) never
    counts — only a FAILURE or something actually found does. Paths the run COMMITTED count
    (dev #703): a mid-run commit leaves a clean tree and must not read as quiet. `tree_dirty is None` (git could
    not be asked) counts as changed: an unverifiable tree must never be reported as clean."""
    if fp.get("tree_dirty") is None:
        return True
    return bool(fp.get("tree_dirty") or fp.get("notes") or fp.get("probes")
                or fp.get("swept_failed") or fp.get("gaps_open")
                or fp.get("network")                # dev #834: a network action is work, never "quiet"
                or fp.get("committed"))             # dev #703: None (unmeasured) and [] are falsy


# dev #703 / public #155 — the visible stand-in for a journal note that contradicted the footprint.
# It quotes the phrase it withheld, so `disagrees()` must not read the quote as a claim.
_WITHHELD_RE = re.compile(
    r"note withheld: it claimed '(?:%s)' but the footprint shows \d+ changed file\(s\)"
    % "|".join(re.escape(p) for p in NO_CHANGE_PHRASES))


def withheld_marker(phrase, fp):
    """The marker text that replaces a contradicting journal note (dev #703 / public #155)."""
    n = len(set(fp.get("files") or []) | set(fp.get("committed") or []))
    return "note withheld: it claimed '%s' but the footprint shows %d changed file(s)" % (phrase, n)


def disagrees(text, fp):
    """(bool, phrase) — does `text` claim "no change" (one of NO_CHANGE_PHRASES) while `fp`
    shows the claim is false? The check_stale_claims.py shape: absence of a phrase is never
    itself a finding, and a footprint that genuinely shows nothing makes the same phrase TRUE,
    never flagged (public #85 plant: "the same with an empty footprint ... is correct, green").
    A `withheld_marker()` quotes the phrase it replaced and is not itself a claim (dev #703)."""
    low = _WITHHELD_RE.sub("", (text or "").lower())
    if not changed(fp):
        return False, None
    for phrase in NO_CHANGE_PHRASES:
        if phrase in low:
            return True, phrase
    return False, None


def withheld_notes(recs, run_id, fp):
    """[(note_text, phrase)] — this run's journal notes whose text disagrees with `fp`, by the one
    `disagrees()`. Full note text is checked (not just the 80 characters the detail shows): a
    phrase past the cut-off would still be a claim in the journal."""
    out = []
    for n in recs:
        if n.get("event") == "note" and n.get("run_id") == run_id:
            text = str(n.get("text") or "")
            bad, phrase = disagrees(text, fp)
            if bad:
                out.append((text, phrase))
    return out


def _fmt_when(at):
    try:
        dt = _dates.fromiso(at)
        return dt.strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return at or "unknown time"


def render_headline(recs, run_id, fp, report=None, report_error=None, root=None):
    """The run's one-line headline. `report` is `lifecycle.process_report(...)` (dev #820 / public #175):
    when given, the headline ends with its own text, ` · PROCESS FAILURE: n (oldest Nd)`, ` · WAITING: n`,
    ` · DID NOT LOOK: ...`, and ` · PARTIAL:` also names the feeds, the mail and the drain that the report
    says were not complete (SUM1). A report that could not be computed is ` · PIPELINE NOT CHECKED (...)`
    (`report_error`), never silence. With neither, the headline is exactly what it was before 0.82.0."""
    start_at, _as_of, kind = _run_window(recs, run_id)
    label = "%s run" % kind.capitalize() if kind else "Run"
    when = _fmt_when(start_at)
    swept_total = fp["swept_ok"] + len(fp["swept_failed"])
    if changed(fp):
        if fp.get("tree_dirty") is None:
            head = "%s %s — GIT UNAVAILABLE: tree state could not be verified" % (label, when)
        else:
            head = ("%s %s — CHANGED: %d file(s) (+%d/-%d) · swept %d/%d mailbox(es) · "
                    "%d probe(s) · %d gap(s) open"
                    % (label, when, len(fp["files"]), fp["insertions"], fp["deletions"],
                       fp["swept_ok"], swept_total, fp["probes"], len(fp["gaps_open"])))
            if fp.get("committed"):
                head += " · %d path(s) committed this run" % len(fp["committed"])
    else:
        head = ("%s %s — NO CHANGE: tree clean · swept %d/%d · %d probe(s) · %d gap(s)"
                % (label, when, fp["swept_ok"], swept_total, fp["probes"], len(fp["gaps_open"])))
    if fp.get("network") and root is not None:
        # dev #834 (M5): a network run's first line COUNTS its network actions (counts only: see network_line).
        head += " · " + network_line(recs, run_id, root)
    if fp.get("swept_failed"):
        # ⭐ public #85 plant — the headline NAMES the incomplete account; a failure is never
        # folded into a bare count nobody can act on.
        head += " · INCOMPLETE: %s" % ", ".join(fp["swept_failed"])
    # dev #811 / public #170 + dev #812 / public #169 -- a sweep that could not read one channel or
    # one line is named in the headline, computed the way INCOMPLETE is, from the LATEST events only
    # (a corrected re-submission clears it).
    partial = partial_surfaces(recs, run_id)
    # SUM1: feeds with companies not covered (or a poll never journaled), a mailbox INCOMPLETE or with
    # UNMATCHED status mail, and a drain that left roles, are PARTIAL too. Those come from the report.
    if report is not None:
        partial = partial + [k for k in report.partial_kinds if k not in partial]
    if partial:
        head += " · PARTIAL: %s" % ", ".join(partial)
    head += _hidden_passes.headline_clause(recs)                  # dev #1026
    if report is not None:
        head += report.headline
    elif report_error:
        head += " · PIPELINE NOT CHECKED (%s)" % report_error
    return head


def _qplan_lines(root, recs, now):
    """dev 1055 (0.94.0, design-role-first.md 5.3) -- the LinkedIn search's 7-day coverage line, `[]` on a profile with no 0.94.0 pin (it has stored no
    pair, so every pair would read "not recorded") and when no title or place is configured. It replaces the retired "wide re-scan due" lines."""
    import json
    if _journal.pin_missing_line(root, "the search coverage line"):
        return []
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError):
        cfg = {}
    line = _qplan.coverage_line(_qplan.titles_of(cfg), _journal.jobsearch_geos(cfg), recs, now, local=_lt.entries(cfg))      # dev 1164: local titles count too
    return [x for x in (line, _lt.notice(cfg)) if x]      # dev 1164: a local-titles key that cannot be used is said where the run is read


def latest_roles_events(recs, run_id):
    """dev #811 / public #170 + dev #812 / public #169 (design §6, LATEST WINS) -- a run's `roles`
    events reduced to the latest one per surface and window (by `at`, ties by file order), in file
    order. `deferred.add_roles` writes a second event for a corrected re-submission (its new fields
    make it differ from the first), so reading every event would print the stale partial line beside
    the corrected one. The key is (surface, window) rather than surface alone so that a run holding
    both a daily and a wide LinkedIn event keeps both; a re-submission carries the same header, so
    the two keys agree wherever the design's single key does.

    dev #830 / public #180 (0.84.0): the BOARD key is not latest-wins any more. A board run handed out in batches holds
    one `roles` event per batch, and `journal.board_roles_run` is the ONE fold of them (counters summed, channel maps
    unioned, PARTIAL when any batch is, or ids were never handed out); a run with no `batch` key still reads exactly as
    before. The folded event takes the place of the run's last board event."""
    best = {}
    last_board = None
    for i, e in enumerate(_journal.roles_events(recs, run_id=run_id)):
        if e.get("surface") == "board":
            last_board = i
            continue
        key = (e.get("surface"), e.get("window"))
        rank = (str(e.get("at", "")), i)
        if key not in best or rank >= best[key][0]:
            best[key] = (rank, i, e)
    out = [(i, e) for _rank, i, e in best.values()]
    folded = _journal.board_roles_run(recs, run_id)
    if folded is not None:
        out.append((last_board, folded))
    return [e for _i, e in sorted(out, key=lambda t: t[0])]


def _sweep_line(recs, run_id):
    """The `linkedin sweep` line: how `linkedin_sweep.py record` judged this run's SWEEP hand-back,
    read from the run's LATEST `recorded` pass row. Returns `(line, is_partial)` or `(None, False)`
    for a run with no such row (a pre-0.82.0 run, or no sweep). An unreadable row is a LOUD line,
    never a crash: a summary that cannot print is a summary nobody posts."""
    row = _journal.latest_recorded_row(recs, run_id)
    if row is None:
        return None, False
    try:
        verdict = _journal.record_verdict(row)
    except _journal.JournalError as err:
        return "linkedin sweep: record UNREADABLE (%s)" % err, True
    faults, kept = row.get("faults", 0), row.get("kept") or ""
    where = _handback.kept_where(kept, run_id) if kept else ""
    counts = "%d concluded · %d not concluded" % (row.get("concluded", 0), row.get("not_concluded", 0))
    partial, pane_notes = _pane_account(row)             # dev #826 / public #177
    if verdict == "clean":
        if partial:
            return ("linkedin sweep: PARTIAL (%s) · %d concluded" % ("; ".join(pane_notes), row.get("concluded", 0)),
                    True)
        return ("linkedin sweep: complete · %d concluded%s"
                % (row.get("concluded", 0), "".join(" · " + n for n in pane_notes)), False)
    if verdict == "refused":
        counted = ""
        returned = [r for r in recs if r.get("event") == "pass" and r.get("kind") == "linkedin"
                    and r.get("phase") == "returned" and r.get("run_id") == run_id
                    and len(r.get("reached") or []) >= 1]
        if returned:
            day = str(returned[-1].get("at", ""))[:10]
            excused = any(x is returned[-1] for x in _journal.linkedin_excused_rows(recs, day))
            counted = (" (not counted against the quota)" if excused
                       else " (counted against the quota)")
        return ("linkedin sweep: REFUSED%s%s%s" % (counted, (" · raw kept at %s" % where) if where else "",
                                                   "".join(" · " + n for n in pane_notes)),
                True)
    if verdict in ("pass-failed", "pane-held"):
        what = "PASS FAILED" if verdict == "pass-failed" else "PANE HELD (the pass did not run)"
        extra = [("line faults: %d" % faults)] if faults else []
        if where:
            extra.append("raw kept at %s" % where)
        extra.extend(pane_notes)
        return "linkedin sweep: %s%s" % (what, (" (%s)" % "; ".join(extra)) if extra else ""), True
    inside = []
    if faults:
        inside.append("line faults: %d" % faults)
    else:
        inside.append("coverage incomplete")
    if where:
        inside.append("raw kept at %s" % where)
    inside.extend(pane_notes)
    return "linkedin sweep: PARTIAL (%s) · %s" % ("; ".join(inside), counts), True


def _board_loop_open(recs, run_id):
    """dev #830 / public #180 -- True when the run handed its board worklist out in batches and the loop has NOT ended
    cleanly: no `batch-end` row with ids never handed out, or a batch with no accepted hand-back. Read here, never
    only by `journal --end`, so a loop the model abandoned reads PARTIAL even when `--end` never ran."""
    b = _journal.board_batches(recs, run_id)
    if b is None or not b["batches"]:
        return False
    return (b["terminal"] is None and bool(b["unhanded"])) or bool(b["open_batches"])


def _board_batches_line(recs, run_id):
    """The `BOARD BATCHES` line (dev #830 / public #180), computed from `journal.board_batches`, or None for a run with
    no batch row:

      BOARD BATCHES 3 of 3 (done)
      BOARD BATCHES 1 of 3 (budget-spent, 6 remaining)
      BOARD BATCHES 2 of 14 (stopped: browser-unavailable, 41 remaining)
      BOARD BATCHES LEFT OPEN 1 of 14 (95 never handed)

    A batch that was handed out and has no accepted hand-back is named after it (`batch 2 has no hand-back`)."""
    b = _journal.board_batches(recs, run_id)
    if b is None or not b["batches"]:
        return None
    n, k, term = len(b["batches"]), b["of"], b["terminal"]
    left = len(b["unhanded"])
    if term is None or term.get("state") == "abandoned":
        if left:
            line = "BOARD BATCHES LEFT OPEN %d of %d (%d never handed)" % (n, k, left)
        else:
            line = "BOARD BATCHES %d of %d (done)" % (n, k)
    elif term.get("state") == "done":
        line = "BOARD BATCHES %d of %d (done)" % (n, k)
    elif term.get("state") == "stopped":
        line = "BOARD BATCHES %d of %d (stopped: %s, %d remaining)" % (n, k, term.get("code") or "?", left)
    else:
        line = "BOARD BATCHES %d of %d (%s, %d remaining)" % (n, k, term.get("state"), left)
    if b["open_batches"]:
        line += " · %s no hand-back" % ", ".join("batch %s" % x for x in b["open_batches"])
    return line


def _owned_by_lines(recs, run_id):
    """dev #830 / public #180 (owner ruling O2) -- one `OWNED BY <agent>` line per owning agent, from the run's latest
    board `dispatched` row's `owned_elsewhere`: the channels the worklist LEFT OUT because another agent owns them, each
    with the rule that matched (`link`, `channel-id`, `host-label`). `host-label` is the by-name exception to the rule
    that a thing is classified by what it does, so it is printed wherever it applies. None for a row that excluded
    nothing (and for one written before 0.84.0)."""
    got = _journal._latest_dispatched(recs, run_id)
    owned = got[1].get("owned_elsewhere") if got else None
    if not isinstance(owned, dict) or not owned:
        return []
    by_agent = {}
    for cid, v in sorted(owned.items()):
        if isinstance(v, dict):
            by_agent.setdefault(v.get("agent") or "?", []).append("%s [%s]" % (cid, v.get("rule") or "?"))
    return ["OWNED BY %s: %d not in the board sweep (%s)" % (agent, len(items), ", ".join(items))
            for agent, items in sorted(by_agent.items())]


def partial_surfaces(recs, run_id):
    """`["board", "linkedin"]`, only the ones that read PARTIAL (or failed) from the LATEST events:
    the board's latest `roles` event with `coverage == "partial"`; LinkedIn when its latest job
    search event is partial or the latest `recorded` sweep row is anything but `clean`."""
    out = []
    events = latest_roles_events(recs, run_id)
    if (any(e.get("surface") == "board" and e.get("coverage") == "partial" for e in events)
            or _board_loop_open(recs, run_id)):
        out.append("board")
    linkedin = any(e.get("surface") == "linkedin-jobsearch" and e.get("coverage") == "partial"
                   for e in events)
    if linkedin or _sweep_line(recs, run_id)[1]:
        out.append("linkedin")
    return out


def roles_lines(recs, run_id, root=None, kind=None, at=None):
    """dev #692 / public #140 + #489 / public #102 -- the sourcing lines, COMPUTED from this
    run's `roles` events and gaps, never composed. Returns a list of lines (no indent):

      sourcing (daily): 14 seen · 2 captured · 9 known · 2 carried · 1 role gap · 1 query truncated
      wide re-scan: 5 re-surfaced (62 seen · 57 already known · 0 role gaps · 0 query gaps)
      sourcing (board): 31 seen · 0 captured · 28 known · 3 carried · 0 role gaps
      ROLES NOT ACCOUNTED (linkedin-jobsearch)
      linkedin search: 18 of 28 title and place pairs searched in the last 7 days; oldest 2026-11-19

    "Re-surfaced" is `captured + carried` on a `window=wide` event. Per-role gaps and per-query
    gaps stay in separate fields. `ROLES NOT ACCOUNTED` is printed for every surface that holds
    an open `jobsearch:roles:<surface>` gap from this run (a pass returned and no ROLES block was
    accepted, or the block was refused), so silence never reads as zero. The wide-due line prints
    for a `daily` run whose pass produced no wide event while wide is due."""
    lines = []
    events = latest_roles_events(recs, run_id)
    for e in events:
        seen = e.get("distinct", 0)
        gaps_q = (e.get("query_gaps_window", 0), e.get("query_gaps_truncated", 0))
        quarantine = _quarantine_clause(e)
        causes = _partial_causes(e)
        # dev #811/#812: a LinkedIn job-search line says nothing extra when the pass was complete
        # (its 0.81.0 text is unchanged); a partial one is named, with what made it so.
        flag = ("PARTIAL (%s) · " % ", ".join(causes)) if (
            e.get("coverage") == "partial" and e.get("surface") != "board" and causes) else ""
        if e.get("surface") == "linkedin-jobsearch" and e.get("window") == "wide":
            lines.append("wide re-scan: %s%d re-surfaced (%d seen · %d already known · %d role gaps "
                         "· %d query gaps%s)"
                         % (flag, e.get("captured", 0) + e.get("carried", 0), seen, e.get("known", 0),
                            e.get("role_gaps", 0), gaps_q[0] + gaps_q[1], quarantine))
            reads = _query_reads_line(e)
            if reads:
                lines.append(reads)
            continue
        label = "board" if e.get("surface") == "board" else (e.get("window") or "daily")
        tail = ("%d seen · %d captured · %d known · %d carried · %d role gap%s"
                % (seen, e.get("captured", 0), e.get("known", 0), e.get("carried", 0),
                   e.get("role_gaps", 0), "" if e.get("role_gaps", 0) == 1 else "s"))
        tail += quarantine
        if gaps_q[1]:
            tail += " · %d query truncated" % gaps_q[1]
        if gaps_q[0]:
            tail += " · %d query gap%s (window)" % (gaps_q[0], "" if gaps_q[0] == 1 else "s")
        if e.get("surface") == "board" and e.get("coverage"):
            line = _board_coverage_line(e, label, tail, _board_attended(recs, run_id))
        else:
            line = "sourcing (%s): %s%s" % (label, flag, tail)
        lines.append(line)
        reads = _query_reads_line(e, label)
        if reads:
            lines.append(reads)
    sweep, _partial = _sweep_line(recs, run_id)
    if sweep:
        lines.append(sweep)
    batches_line = _board_batches_line(recs, run_id)
    if batches_line:
        lines.append(batches_line)
    lines.extend(_owned_by_lines(recs, run_id))
    for e in _journal.feeds_events(recs, run_id=run_id):
        lines.append(feeds_line(e))
    held = {g.get("scope") for g in _journal.open_gaps(recs, run_id=run_id)}
    for surface in _journal.ROLES_SURFACES:
        if _journal.ROLES_GAP_SCOPE % surface in held:
            lines.append("ROLES NOT ACCOUNTED (%s)" % surface)
    prefix = _journal.ROLES_GAP_SCOPE % "board:b"
    for scope in sorted(x for x in held if str(x).startswith(prefix)):
        lines.append("ROLES NOT ACCOUNTED (board batch %s)" % scope[len(prefix):])
    if kind in ("daily", "search") and root is not None:
        import linkedin_sweep as _ls
        if _ls.job_search_is_off(root):
            # dev #774: a search the user turned off is not a pass that failed to run
            lines.append("LinkedIn job search: OFF (record.py source on linkedin-jobs turns it back on)")
        else:
            now = at or _journal.now_iso()
            if not _journal.pin_missing_line(root, "the search lines"):
                # 0.94.0 (dev 1065, design 8.1, 19.5, 19.6): the search is its own dispatch, so a run says what its search did, or NOT RUN, why and the last date; never zero found
                try:
                    start_at = _run_window(recs, run_id)[0]
                except RunSummaryError:         # a run with no `start` row: only a search of its own run id counts
                    start_at = None
                lines.append(_journal.search_due.search_line(root, recs, now, run_id, start_at))
                due = _journal.search_due.due_line(root, recs, now)
                lines.extend([due] if due else [])
            lines.extend(_qplan_lines(root, recs, now))
    return lines


# dev #914 (design 5.3): an owed follow-up that expired is SAID ONCE, by the first run that
# COMPLETES after its expiry date, and only a run of a kind whose close writes this summary can say
# it. Those are the two kinds that call run_summary.py at their close (skills/daily-run, skills/
# search). THE STATED LIMIT: with no completed daily or search run, nothing says it here; the
# coordinator's startup line (coordinator.py) reads the same interval, so it is not lost.
SAYS_EXPIRY_KINDS = ("daily", "search")
EXPIRY_TITLES_SHOWN = 5


def expiry_since(recs, run_id):
    """The start `at` of the most recent EARLIER run of a summary-writing kind that has an `end`
    (None = unbounded). A run with no end - a dead run - is never anyone's `since`, so its
    interval stays open and the next completed run's interval covers it."""
    start_at = None
    for r in recs:
        if r.get("event") == "start" and r.get("run_id") == run_id:
            start_at = r.get("at")
            break
    if not start_at:
        return None
    ended = {r.get("run_id") for r in recs if r.get("event") == "end"}
    best = None
    for r in recs:
        if (r.get("event") == "start" and r.get("run_id") != run_id
                and r.get("kind") in SAYS_EXPIRY_KINDS and r.get("run_id") in ended
                and (r.get("at") or "") < start_at):
            if best is None or r["at"] > best:
                best = r["at"]
    return best


def last_completed_sayer_start(recs):
    """The start `at` of the newest run of a summary-writing kind that has an `end` (None when no
    such run exists). The coordinator's startup line reads the expiries past this point, the same
    interval `expiry_since` gives the next completed run (dev #914, N9)."""
    ended = {r.get("run_id") for r in recs if r.get("event") == "end"}
    ats = [r.get("at") for r in recs
           if r.get("event") == "start" and r.get("kind") in SAYS_EXPIRY_KINDS
           and r.get("run_id") in ended and r.get("at")]
    return max(ats) if ats else None


def expiry_line(recs, run_id, root, kind=None):
    """The one EXPIRED line for run `run_id` (dev #914), or None when this kind does not say it or
    nothing expired in its interval. A failed read is said, never silent: it returns a line that
    reads `EXPIRED: not checked (...)`."""
    if kind not in SAYS_EXPIRY_KINDS or root is None:
        return None
    start_at = _run_window(recs, run_id)[0]
    try:
        rows = _your_move._trig.expired_between(root, expiry_since(recs, run_id), start_at)      # one entry-point import serves both (segmentation G5.L2)
        days = _your_move._trig.owed_window_days(root)
    except Exception as e:                                      # noqa: BLE001 - said, never silent
        return "EXPIRED: not checked (%s: %s)" % (type(e).__name__, str(e)[:100])
    if not rows:
        return None
    names = [r.get("title") or r.get("opp_id") or "?" for r in rows]
    shown = ", ".join(names[:EXPIRY_TITLES_SHOWN])
    more = len(names) - EXPIRY_TITLES_SHOWN
    return ("EXPIRED (no human contact in %d days): %d application(s) -- %s%s"
            % (days, len(rows), shown, " (+%d more)" % more if more > 0 else ""))


def _plan_lines(root, start_at, as_of, day):
    """The summary's lines about the plans and the waiting drafts' wording (`play_drafts.py --summary`; 0.104.0, dev 1260: `voice_check.py --summary`), children: `journal.py` imports this module and the plan path imports half the engine, so an import would grow the segmentation cycle, G6."""
    asked = [(["play_drafts.py", "--summary", "--from", start_at, "--to", as_of, "--today", day], "Next messages from your plans could not be worked out this run (the check did not run); replies were drafted as usual."), (["voice_check.py", "--summary"], "The wording of the waiting drafts could not be checked this run.")]
    ran = [(subprocess.run([sys.executable, "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), a[0])] + a[1:], capture_output=True, text=True, env=dict(os.environ, CLAUDESEARCH_ROOT=str(root)), encoding="utf-8"), failed) for a, failed in asked] if root else []
    return [ln for r, failed in ran for ln in (r.stdout.splitlines() if r.returncode == 0 else [failed])]


def render_detail(recs, run_id, fp, root=None, at=None, report=None):
    start_at, as_of, _kind = _run_window(recs, run_id)

    def _in_window(r):
        when = r.get("at") or ""
        return start_at <= when <= as_of

    lines = ["  %s" % ln for ln in roles_lines(recs, run_id, root=root, kind=_kind, at=at) + _fallback_lines.browser_fallback_lines(root, run_id)]
    lines[:0] = ["  %s" % ln for ln in _hidden_passes.start_lines(recs) + _hidden_passes.note_lines(recs, run_id)]   # dev #1026: first, it blocks; a hidden pass that read every list is a note (0.94.0)
    lines[:0] = ["  %s" % n for n in [upgrade_notice(recs, run_id)] if n]   # dev #834 (M5): run summary only, never the page
    lines += ["  %s" % ln for ln in _research.summary_lines(root) + _unpolled.summary_lines(root) + _every.skipped_lines(root, recs, run_id, _kind, datetime.date.fromisoformat((at or start_at)[:10])) + _owed.lines_for(root, _your_move._trig.report)]   # 0.96.0 F1: a play waiting on a search nobody recorded; 0.98.0 (dev 1145): an aggregator nobody polls; 0.100.0 (dev 1172): follow-ups owed
    lines += ["  %s" % ln for ln in _plan_lines(root, start_at, as_of, (at or datetime.date.today().isoformat())[:10])]   # 0.97.0 B7c2: the next messages drafted, named or told (no ids, no commands)
    swept = [r for r in recs if r.get("event") == "swept" and _in_window(r)]
    if swept:
        parts = ["%s ok" % r.get("mailbox") if r.get("ok")
                else "%s FAILED (%s)" % (r.get("mailbox"), r.get("reason")) for r in swept]
        lines.append("  swept  : %s" % " · ".join(parts))
    probes = [r for r in recs if r.get("event") == "probe" and _in_window(r)]
    if probes:
        lines.append("  probes : %s"
                     % " · ".join("%s -> %s" % (r.get("subject"), r.get("result"))
                                  for r in probes))
    gaps = [g for g in _journal.open_gaps(recs) if g.get("run_id") == run_id]
    if gaps:
        lines.append("  gaps   : %s"
                     % " · ".join("%s %s (open%s)" % (g.get("scope"), g.get("reason"), _fallback_lines.gap_fallback(g)) for g in gaps))
    notes = [r for r in recs if r.get("event") == "note" and r.get("run_id") == run_id]
    if notes:
        def _note(n):
            text = str(n.get("text") or "")
            bad, phrase = disagrees(text, fp)       # dev #703: a contradicting note is withheld
            return withheld_marker(phrase, fp) if bad else text[:80]
        lines.append("  notes  : %s" % " · ".join(_note(n) for n in notes))
    if fp.get("files"):
        lines.append("  files  : %s" % ", ".join(fp["files"]))
    committed = fp.get("committed")
    if committed is None:
        lines.append("  committed: not measured (no start sha)")
    elif committed:
        lines.append("  committed: %s" % ", ".join(committed))
    expired = expiry_line(recs, run_id, root, kind=_kind)       # dev #914: said once, in --post too
    if expired:
        lines.append("  %s" % expired)
    return "\n".join(lines)


def first_disagreement(text, fp):
    """(bool, phrase, line) — `disagrees()` over the whole text, plus the first line it came from
    (found by calling `disagrees()` per line, so there is still one definition of a
    contradiction and no second phrase scan here)."""
    bad, phrase = disagrees(text, fp)
    if not bad:
        return False, None, None
    for ln in (text or "").splitlines():
        if disagrees(ln, fp)[0]:
            return True, phrase, ln.strip()
    return True, phrase, None


def _quote_claim(phrase, line):
    return "%r in: %s" % (phrase, line if line else "(text spans lines)")


def refusal_message(phrase, line, fp, annotated):
    where = ("the --annotate text" if annotated else "a line of the generated detail")
    return ("⛔ %s refused — %s says %s, but this run's own footprint shows real change "
            "(%s). Nothing was posted: a stored summary that contradicts its own footprint is "
            "what check_runs.py goes red on at the next session start. "
            "%s" % ("--annotate" if annotated else "--post", where, _quote_claim(phrase, line),
                    {k: v for k, v in fp.items() if v not in (0, [], None)} or fp,
                    "Reword the annotation without the claim." if annotated else
                    "The footprint above is the true summary; report the refusal in the run's "
                    "final message rather than retyping the claim."))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", metavar="ID", required=True)
    ap.add_argument("--post", action="store_true",
                    help="write the generated summary to the coordinator inbox")
    ap.add_argument("--annotate", metavar="TEXT",
                    help="free text appended UNDER the headline; refused if it contradicts "
                         "the machine-measured footprint")
    ap.add_argument("--check", metavar="TEXT",
                    help="does TEXT's change/no-change claim agree with this run's own "
                         "footprint? Prints the verdict and exits 1 if it disagrees.")
    ap.add_argument("--urgency", choices=("normal", "high"),
                    help="override the deduced urgency on --post (default: high iff a sweep "
                         "failed or a gap is open, else normal)")
    ap.add_argument("--at", help="ISO timestamp; for tests and for replaying a known time")
    args = ap.parse_args()

    root = profile_root()

    try:
        recs = _journal.read(root)
        fp = footprint(root, args.run, recs=recs, at=args.at)
    except RunSummaryError as e:
        print("⛔ %s" % e, file=sys.stderr)
        return 2

    if args.check is not None:
        bad, phrase = disagrees(args.check, fp)
        if bad:
            print("⛔ posted text says %r but the footprint shows real change: %s"
                  % (phrase, fp), file=sys.stderr)
            return 1
        print("OK — the posted text's change/no-change claim agrees with the footprint.")
        return 0

    # dev #820 (SUM1): the pipeline's own words, from the ONE report every surface prints. `now` is the
    # footprint's `--at` when a test or a replay names one, else the clock.
    report, report_error = None, None
    try:
        now = _dates.fromiso(args.at) if args.at else datetime.datetime.now()
        report = _lifecycle.process_report(_lifecycle.load_data(root), now)
    except Exception as e:                                      # noqa: BLE001 - said, never silent
        report_error = "%s: %s" % (type(e).__name__, str(e)[:160])
    headline = render_headline(recs, args.run, fp, report, report_error, root=root)
    body = render_detail(recs, args.run, fp, root=root, at=args.at, report=report)
    detail = body
    if args.annotate:
        detail = (detail + "\n" if detail else "") + "  note: %s" % args.annotate
    text = headline
    if detail:
        text += "\n" + detail
    warning = _journal.search_due.warning_line(recs)
    if warning:         # WN4 (dev 1065): the FIRST line of the summary, and of the inbox row's detail, until the owner turns the scheduled search back on
        text = warning + "\n" + text
        detail = "  " + warning + ("\n" + detail if detail else "")

    # ⭐ dev #703 / public #155 — the SAME `disagrees()` `check_runs.py` runs later, over the SAME
    # text it will read later (`summary + detail`). The two sources are handled differently:
    #   * a contradicting `--annotate` is REFUSED (exit 2, nothing posted) whether or not it is
    #     being posted (public #85) — the caller can reword it;
    #   * a contradicting JOURNAL NOTE cannot be un-written, so refusing would leave the run with
    #     no summary at all. `render_detail()` has already replaced it with a visible marker; we
    #     say so on stderr and the post goes ahead, so the stored row never carries it.
    bad, phrase, line = first_disagreement(text, fp)
    if bad:
        from_annotate = bool(args.annotate) and disagrees(args.annotate, fp)[0]
        if from_annotate:
            phrase, line = disagrees(args.annotate, fp)[1], args.annotate
        if args.post or from_annotate:
            print(refusal_message(phrase, line, fp, annotated=from_annotate),
                  file=sys.stderr)
            return 2
        print("⚠️ --post would be REFUSED: %s" % _quote_claim(phrase, line), file=sys.stderr)

    for _text, w_phrase in withheld_notes(recs, args.run, fp):
        print("⚠️ note withheld: a journal note of this run claimed %r but the footprint shows "
              "real change; the summary carries a marker in its place." % w_phrase,
              file=sys.stderr)

    print("\n".join(_your_move.messages_block_lines(root, (args.at or datetime.date.today().isoformat())[:10])) + "\n\n" + text)    # the people first (dev 1133 a), above the headline

    if args.post:
        # ⭐ deterministic id: a re-post for this run replaces the row (inbox folds by id; public #85). dev #1026 below.
        rec_id = "run-summary-%s" % args.run
        urgency = args.urgency or ("high" if (fp["swept_failed"] or fp["gaps_open"]
                                              or _hidden_passes.blocking(recs)) else "normal")
        now = datetime.datetime.now()
        rec = {"id": rec_id, "kind": "run-summary", "summary": headline, "detail": detail,
               "urgency": urgency, "status": "pending",
               "found_at": now.isoformat(timespec="seconds"),
               "run_id": args.run, "footprint": fp}
        _inbox.append([rec])          # importing inbox.py's append rather than shelling out
                                       # (B.1) — one writer path, same append-only contract.
        print("\nPosted %s for the coordinator." % rec_id)

    return 0


if __name__ == "__main__":
    sys.exit(main())
