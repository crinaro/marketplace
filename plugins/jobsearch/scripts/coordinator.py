#!/usr/bin/env python3
"""
COORDINATOR — the one command to run when the candidate opens their working session.

WHY THIS EXISTS
---------------
The candidate, 2026-08-02: *"What is the overall process flow for the different jobs and what session
should I interact with? If we have the concept of a coordinator session, how does it get updates
from the dependent sessions so it runs its processes?"*

## The answer to "which session do I talk to"

**The COORDINATOR — the long-running session you open at the start of the week.** You never talk
to a scheduled run; they are unattended, and the engine does not rely on a message reaching them
(whether a run can `SendMessage` a live session is UNVERIFIED, probe P-4). This script is what that
session runs first.

## The flow

    ┌─ COORDINATOR ─────────────── you, one long-running session, all week ────────────┐
    │  Runs this at start. Does NOT hold the write lock. Drains the queue. Decides.     │
    │  Decides. It is the ONLY session you interact with.                               │
    └──────────────────────────────────────────────────────────────────────────────────┘
              ▲ wake-up per queued batch                    │ drains
              │ (the mod's jobsearch_watch)                 ▼
    ┌─ search-daily ── every 2h, 7am-4pm ──────────┐   ┌─ data/inbox.jsonl ────────────┐
    │  READ phase  -> UNLOCKED, runs alongside     │──▶│  append-only findings queue    │
    │                 your open session             │   │  keyed: never duplicated      │
    │  WRITE phase -> lock, edit, commit, release  │   └───────────────────────────────┘
    │                 SECONDS, not hours            │
    └──────────────────────────────────────────────┘
    (the strategy review is /jobsearch:strategy-review: a person types it, nothing schedules it)

## How the coordinator gets UPDATES — the honest mechanics

There are exactly two channels, and only one of them is a wake-up:

1. **WAKE-UP — the plugin's mod.** `hooks/register.ts` watches `data/inbox.jsonl` once a minute (zero
   model tokens) and, when a background run queues more pending items than the last look, starts ONE
   turn in the session that armed it: *"A background run queued N new item(s). Drain the queue."* The
   coordinator arms it once at startup by calling the `jobsearch_watch` tool (SKILL step 2). It replaces
   the old scheduled-task subscription claim (jobsearch 0.71.0).

   **⚠️ ONLY THE COORDINATOR ARMS IT, AND ONLY WHERE MODS ARE ON.** A scheduled run's own session must
   not (it would wake itself on its own inbox write); where mods are off (`disableAllHooks`, a
   managed-mods-only policy, an old Claude Code, `--safe-mode`) the tool does not exist and the
   coordinator says so in one line. After an interrupt a wake-up is held until the user's next message.

2. **PULL — `data/inbox.jsonl`.** Everything a background run found. This is the durable half:
   it survives a closed app, a dead session, and a missed wake-up, and findings are keyed so
   nothing is ever queued twice. **A wake-up can be lost; the queue cannot.**

**This engine does not depend on message-passing between sessions.** Whether a scheduled run can
`SendMessage` a live session is UNVERIFIED (probe P-4, `docs/deployment.md`). So state moves through FILES — the queue, `data/*.jsonl`, and `handoff.md`, the
session-handoff letter. That is a feature: a file is inspectable, replayable, and does not depend on any
session still being alive.

## The first line is the process-failure line when there is a failure (dev #820 / public #175, design section 7; dev #834)

`lifecycle.process_report().start_line` is the line that reports the pipeline: how many roles are ready for a
decision, how many only you can read, how many a run failed to finish (counted, aged, with a cause), how
many wait for intake, what no pass looked at, and any engine skew. It is the same string the dashboard,
Your Move, the run headline and the status panel print, because all of them print the report's own text.
A pipeline that cannot be read prints `PIPELINE NOT CHECKED (...)` on that line, never an empty one. The
coordinator is the BACKSTOP: when a run did not finish its roles, `skills/coordinator/SKILL.md` § Drain is
the attended way to finish them.

**Since 0.97.0 (dev 1133 a) the messages-from-people block, `your_move.messages_block_lines`'s `MESSAGES FROM PEOPLE (n)` (built by `reach.owed`), prints above all of it.** **That line is FIRST among the pipeline's when it reports a failure** (a role a run failed to finish, an unclassified role, a role-count mismatch, or a
pipeline that could not be read): a defect is the headline (dev #820 CO1). **Since jobsearch 0.86.0 (dev #834, design-network-first.md
10.4, 3.4 row 11) a healthy pipeline no longer leads with itself:** when the run summary has a network counts line to give
(`run_summary.network_line(recs, run_id, root)` for the journal's latest run: counts only, one line, never the guarded "no change" phrases), THAT is the first line and the
pipeline line is the second, so a run whose work was the network is not introduced as a pipeline with nothing in it. With no network line
(none exists yet, or the profile has not been upgraded) the pipeline line stays first, as before. `first_lines()` is the one rule. A pipeline with zero applications is never a failure here.

Usage:
    python3 scripts/coordinator.py          # stand up the session; does NOT take the lock
    python3 scripts/coordinator.py --take   # hold it all session (rarely correct)
    python3 scripts/coordinator.py --full   # also print every deferred item, not one count per kind

**⭐ IT DOES NOT TAKE THE LOCK — corrected 2026-08-03.** the candidate: *"Why can't it run concurrently
with the coordinator session? That was the main purpose."* Holding it from startup blocked every
background run for as long as the candidate had a session open; on 08-03 an idle session held it 28 minutes
and cost the 07:00 run outright. **Lock around each WRITE and release immediately:**
`runlock.py --take "coordinator write" --wait 60` ... edit ... `--release`.

Python 3.9+. Standard library only.
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root as _profile_root
import profile as _profile
from pipeline_index import is_excluded as _is_excluded
from browser_fallback import hidden_passes as _hidden_passes   # dev #1026: hidden-pane LinkedIn passes block
from scheduling import run_mode as _run_mode   # dev 1265: the on-demand start line
import journal as _journal   # 0.94.0 (dev 1065): the LinkedIn search lines of the start (`journal.search_due`)
# dev #820 / public #175: the role lifecycle (`lifecycle.py`) and its Your Move groups (`your_move.py`), named here by file: a bare `import` is invisible to `publish_manifest.py`'s reachability closure.
try:
    import lifecycle as _lifecycle, your_move as _your_move
    _LIFECYCLE_IMPORT_ERROR = None
except Exception as _e:                                         # noqa: BLE001 - the start-up screen must still print
    _lifecycle = _your_move = None
    _LIFECYCLE_IMPORT_ERROR = "%s: %s" % (type(_e).__name__, str(_e)[:160])
ENGINE_SCRIPTS = os.path.dirname(os.path.realpath(__file__))

ROOT = _profile_root()
DATA = os.path.join(ROOT, "data")


def load(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def first_lines(report, error, network_line=None):
    """The lines this script prints before everything else (dev #834, design-network-first.md 10.4, 3.4 row 11). Pure.

    * the pipeline could not be read: `PIPELINE NOT CHECKED (<why>)`, alone and first, never an empty line;
    * the pipeline reports a failure (`failure`, `unclassified` or a count `mismatch`): its start line, alone and first, because a
      defect is the headline (dev #820 CO1);
    * otherwise, with a network counts line to give: that line first, then the pipeline's start line;
    * otherwise the pipeline's start line, as before.

    Counting applications is not here and never will be: zero applications in flight is a normal state of a network-first search."""
    if report is None:
        return ["PIPELINE NOT CHECKED (%s)" % error]
    failing = bool(report.failure or report.unclassified or report.mismatch)
    if failing or not network_line:
        return [report.start_line]
    return [network_line, report.start_line]


def _network_line(root):
    """The run summary's network counts line for the latest run, or None when it has none to give. `run_summary.network_line` is
    the one producer (counts only, one line); until the installed `run_summary.py` has it, the answer is None and the pipeline line
    stays first. A line that cannot be computed is never allowed to hide the pipeline line, so any failure here is None.

    The signature is `run_summary.network_line(recs, run_id, root)` (dev #834 verify: this call used to pass `root` alone, the
    TypeError was swallowed here, and the line never printed first). "The latest run" is the last journal `start` event's run id;
    a journal with none has no run to count, and the answer is None."""
    try:
        import run_summary as _rs
        fn = getattr(_rs, "network_line", None)
        if not fn:
            return None
        recs = _journal.read(root)
        starts = [r for r in recs if r.get("event") == "start" and r.get("run_id")]
        line = fn(recs, starts[-1]["run_id"], root) if starts else None
    except Exception:                                           # noqa: BLE001 - the pipeline line must still print
        return None
    return line if isinstance(line, str) and line.strip() and "\n" not in line.strip() else None


# gates whose GAP no regeneration can clear: the page is wrong by construction, so report it (dev #915/#902, N12;
# dashboard-redesign §10.3). A lost RECORD, or `TWO SECTIONS MISSING` (a page from an older version), is the other kind: regenerate.
ENGINE_GAPS = ("NO CLI", "PURSUE COUNT", "SUBJECT TWICE", "THEIRS WRAPS ENGINE MARKUP", "THEIRS SITE UNKNOWN",
               "THIRD SECTION", "SECTION MISSING", "ROW OUTSIDE THE SECTIONS", "OFF-PAGE KIND RENDERED", "REFERENCE ROW",
               "JUMP BAR", "APPLIED LINE", "FOLD OVER CAP", "TICK BOX IS A ROW", "BUTTON WITHOUT A HEAD")


def coverage_line(rc, output):
    """The startup line for `check_dashboard_coverage.py` (design 7.2, N12), from its exit code and its stdout.

        rc 0, last line `NOT CHECKED ...`  `OK (no page yet: not checked)`: no page is a state, not a pass
        rc 0                                `OK`
        rc 1, an engine gap among the gaps `GAP ... report it - regeneration will not clear it`
        rc 1                                the lost-record advice: regenerate and re-check
        rc 2                                `NOT CHECKED - <the checker's last line>; a regeneration cannot fix this: report it`
        any other rc                        `NOT CHECKED - the checker exited <rc>`, never a quiet OK"""
    lines = [ln.strip() for ln in (output or "").splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    if rc == 0:
        return "OK (no page yet: not checked)" if last.startswith("NOT CHECKED") or "NOT CHECKED —" in last else "OK"
    if rc == 1:
        hit = [g for g in ENGINE_GAPS if any(g in ln for ln in lines)]
        if hit:
            return ("❌ GAP — %s: the page is wrong by construction; report it - regeneration will not clear it"
                    % ", ".join(hit))
        return ("❌ GAP — a record the page lost or rendered out of window; "
                "regenerate (check_dashboard_fresh.py --fix) and re-check")
    if rc == 2:
        return "⚠️ NOT CHECKED — %s; a regeneration cannot fix this: report it" % (last or "no reason given")
    return "⚠️ NOT CHECKED — the checker exited %s; a regeneration cannot fix this: report it" % rc


def expiry_line(root):
    """The coordinator's own startup line for owed follow-ups that expired since the last COMPLETED daily or search run
    (dev #914, N9): the expiry is said once by that run's summary, so a profile whose runs are not completing (or that
    never ran one) would otherwise never hear it. Same interval as `run_summary.expiry_line`: (the last completed
    summary-writing run's start, today]. Returns None when nothing expired; a failed read says so."""
    try:
        import run_summary as _rs
        import trigger as _trigger
        since = _rs.last_completed_sayer_start(_journal.read(root))
        rows = _trigger.expired_between(root, since, datetime.date.today().isoformat())
        days = _trigger.owed_window_days(root)
    except Exception as e:                                          # noqa: BLE001 - said, never silent
        return "EXPIRED: not checked (%s: %s)" % (type(e).__name__, str(e)[:100])
    if not rows:
        return None
    names = [r.get("title") or r.get("opp_id") or "?" for r in rows]
    return ("EXPIRED (no human contact in %d days) since the last completed run: %d application(s) -- %s%s"
            % (days, len(rows), ", ".join(names[:5]), " (+%d more)" % (len(names) - 5) if len(names) > 5 else ""))


def rule(t):
    print("\n" + "=" * 76)
    print(t)
    print("=" * 76)


def open_fit_questions(opps, stage_of):
    """(qs, excluded_q, undecided_q) — qs is [(act_by_or_9999, o, r)] for every OPEN fit question on a role
    that is NOT ruled out AND whose lifecycle stage is `decided`; excluded_q counts the open questions withheld
    because the role IS ruled out (passed); undecided_q counts those withheld because the role is not decided
    yet (dev #861: the fit is written at research time, before any decision, so an undecided role's unknowns
    are stored `open` but are not owner questions; they sit on the role's own card).

    `stage_of(o)` is the role's lifecycle stage NAME (or None when it cannot be known): REQUIRED, no default,
    so no caller silently keeps the old behaviour of asking about every researched role. A role whose stage is
    not `decided` is counted in `undecided_q`, never listed. The stage is the ONE function
    `lifecycle.stage()` (through `Ctx.stage_of_opp`), never re-derived here.

    public #66 — this used to list a question regardless of whether its role had already been
    decided, disagreeing with fit_report.py's own "OPEN GAPS" view, which excludes exactly this
    case via pipeline_index.is_excluded. Bound to that one definition rather than re-deriving
    "already ruled out" here (the house pattern — generate_dashboard.py's `_TERMINAL =
    _vd.TERMINAL_OPP_STATUSES`): a role the candidate has passed on, or that was recorded as
    passed, can carry no LIVE question — asking it again is exactly the already-ruled-out
    resurfacing pipeline_index.is_excluded exists to prevent.
    """
    qs, excluded_q, undecided_q = [], 0, 0
    for o in opps:
        for r in ((o.get("fit") or {}).get("requirements") or []):
            if r.get("question_status") == "open" and r.get("question_for_candidate"):
                if _is_excluded(o):
                    excluded_q += 1      # the role is decided; the question is moot
                    continue
                if stage_of(o) != "decided":
                    undecided_q += 1     # not yet a decision: the question is on the role's card, not the owner's list
                    continue
                qs.append((r.get("act_by") or "9999-99-99", o, r))
    return qs, excluded_q, undecided_q


def main():
    ap = argparse.ArgumentParser(description="Stand up the coordinator session.")
    # ⭐⭐ DOES NOT TAKE THE LOCK AT STARTUP — reverted 2026-08-03, the candidate: "Why can't it run
    # concurrently with the coordinator session? That was the main purpose."
    #
    # Taking it here was right about ONE thing (every writer must take the lock) and wrong about
    # WHEN. Held from session start, it blocked every background run for as long as the candidate had a
    # session open. Measured 08-03: their session went idle at 07:02 still holding; at 07:09 it had
    # been held 28 min and nothing could write until the staleness expiry ~09:11. The 07:00 run
    # was lost and 09:00 would have been too. That is the opposite of running every 2 hours.
    #
    # The invariant survives in a better form: **take it around each WRITE, not for the session.**
    # Startup only reports. --take is kept for the rare case of a long deliberate edit sequence.
    ap.add_argument("--take", action="store_true",
                    help="Hold the lock from startup. RARELY CORRECT — it blocks every background "
                         "run for as long as you hold it. Prefer taking it per-write.")
    ap.add_argument("--no-take", action="store_true",
                    help="Deprecated no-op; not taking the lock is now the default.")
    ap.add_argument("--full", action="store_true",
                    help="Print every deferred item. The default prints one count per kind.")
    args = ap.parse_args()

    # ---- 0. the start lines: the messages from people FIRST (0.97.0, dev 1133 a), then `first_lines` (dev #820 CO1, dev #834) and a hidden-pane LinkedIn streak (dev #1026) ------
    lc_now = datetime.datetime.now()
    print("\n".join(_your_move.messages_block_lines(ROOT, lc_now.date().isoformat()) if _your_move else ["MESSAGES FROM PEOPLE NOT CHECKED (%s)" % _LIFECYCLE_IMPORT_ERROR]) + "\n")
    lc_data, lc_report, lc_error = None, None, None
    try:
        if _lifecycle is None:
            raise RuntimeError("the role lifecycle could not be imported (%s)" % _LIFECYCLE_IMPORT_ERROR)
        lc_data = _lifecycle.load_data(ROOT)
        lc_report = _lifecycle.process_report(lc_data, lc_now)
    except Exception as e:                                      # noqa: BLE001 - said, never empty
        lc_error = "%s: %s" % (type(e).__name__, str(e)[:200])
    for first in _journal.search_due.start_lines(ROOT, (lc_data or {}).get("journal"), first_lines(lc_report, lc_error, _network_line(ROOT) if lc_report is not None else None)
                                                  + _hidden_passes.start_lines((lc_data or {}).get("journal"))) + _run_mode.start_lines(_profile.load(), _run_mode.install_class(), (lc_data or {}).get("journal") or ()):
        print(first)
    print()
    print("COORDINATOR — %s" % lc_now.strftime("%A %Y-%m-%d %H:%M"))
    print("=" * 76)
    print("You are in the session you interact with. Scheduled runs are unattended and")
    print("cannot be messaged — they hand work over through data/inbox.jsonl.")

    # adr-012: the resolved sync mode, in the one session the user actually reads — an
    # undeclared or mismatched state surfaces HERE, not at some run's push step hours later.
    try:
        import sync as _sync
        _v, _m, _st, _ = _sync.resolve(ROOT)
        if _v == "ok" and _m == "remote":
            print("Sync mode: remote — end-of-run runs commit, then push.")
        elif _v == "ok":
            print("Sync mode: local-only — commit only. SINGLE COPY on this machine: no")
            print("off-machine backup, and no cloud or second-machine worker can attach.")
        else:
            print("⚠️ SYNC %s — runs are COMMIT-ONLY until this is resolved. Run:" % _v.upper())
            print("      python3 scripts/sync.py --status")
    except Exception:
        print("⚠️ SYNC state unreadable — python3 scripts/sync.py --status")

    # ---- 0b. the pipeline blocks: process_report's own lines, verbatim ---------------------------
    rule("0. PIPELINE — where every role found is")
    if lc_report is None:
        print("  NOT CHECKED — the role lifecycle could not be read: %s" % lc_error)
        print("  Nothing here is an empty pipeline. Run: python3 scripts/lifecycle.py --report")
    else:
        for line in lc_report.block_lines:
            print("  " + line)
        for line in lc_report.run_lines:
            print("  " + line)
        if lc_report.skew:
            print("  ENGINE SKEW: starts within the last %d days came from %s. A profile is driven by"
                  % (_lifecycle.SKEW_DAYS, ", ".join(lc_report.skew)))
            print("  ONE engine version at a time: update the plugin on every machine that runs it.")
        if lc_report.failure:
            print("  PROCESS FAILURE: run the drain (skills/coordinator § Drain) before deciding anything")

    # ---- 1. is anyone else writing right now? ---------------------------------
    rule("1. WRITE LOCK — is a background run mid-flight?")
    out = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, "runlock.py"),
                          "--status"], capture_output=True, text=True, encoding="utf-8")
    print("  " + (out.stdout.strip().replace("\n", "\n  ") or "?"))
    if args.take:
        t = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, "runlock.py"),
                            "--take", "coordinator session"], capture_output=True, text=True, encoding="utf-8")
        print("  " + t.stdout.strip().replace("\n", "\n  "))
        print("  ⚠️ You are holding the lock for the WHOLE session. Every background run will")
        print("     degrade until you --release. Release as soon as the edit sequence is done.")
    else:
        print("\n  NOT taking the lock — background runs are free to work alongside you.")
        print("  ⭐ TAKE IT AROUND EACH WRITE INSTEAD, then release straight away:")
        print("       python3 scripts/runlock.py --take \"coordinator write\" --wait 60")
        print("       ...edit data/*.jsonl, handoff.md, log.md; commit...")
        print("       python3 scripts/runlock.py --release")
        print("  Holding it all session is what lost the 07:00 run on 2026-08-03.")

    # ---- 1b. did anything move under this session since it last looked? --------
    rule("1b. STALENESS — has a background run written since you last looked?")
    ch = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, "changed.py"),
                         "--as", "coordinator"], capture_output=True, text=True, encoding="utf-8")
    print("  " + ch.stdout.strip().replace("\n", "\n  ")[:900])
    subprocess.run([sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, "changed.py"), "--mark",
                    "--as", "coordinator"],
                   capture_output=True)

    # ---- 2. what did the background runs find? --------------------------------
    # ⭐ inbox.jsonl is a LOG, not a document: an `--ack` APPENDS an `_ack` record rather than
    # rewriting the finding, so the original row keeps `status: "pending"` forever. Reading the
    # raw rows therefore counts every finding ever queued as outstanding — this reported
    # "16 run-summary pending ⚠️ 9 URGENT" against a queue inbox.py showed as fully drained
    # (2026-08-05). Replay the acks, exactly as inbox.py does, so the two agree by construction.
    try:
        sys.path.insert(0, ENGINE_SCRIPTS)
        import inbox as _ib
        inbox = _ib.replay(_ib.load())
    except Exception:
        inbox = load("inbox.jsonl")
    pending = [r for r in inbox if r.get("status") == "pending"]
    rule("2. INBOX — what the background runs handed you")
    if not pending:
        print("  Nothing pending (%d handled historically)." % len(inbox))
    else:
        by_kind = {}
        for r in pending:
            by_kind.setdefault(r["kind"], []).append(r)
        # run-summary first: it is what a background run did while the candidate was away.
        for kind, rows in sorted(by_kind.items(), key=lambda kv: (kv[0] != "run-summary", kv[0])):
            urgent = sum(1 for r in rows if r.get("urgency") == "high")
            print("  %-10s %d pending%s" % (kind, len(rows),
                                            "  ⚠️ %d URGENT" % urgent if urgent else ""))
        print("\n  Full detail + what to do with each:  python3 scripts/inbox.py")

    # ---- 2b. work that was deferred because it needs THIS machine ---------------
    # Everything here is laptop-bound (Chrome, Keychain, the repo). A session that could not
    # reach the Mac queued it; this session is ON the Mac, so it can clear it. See
    # docs/architecture.md §3d. Sends never appear here — deferred.py refuses them.
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import deferred as _d
        waiting = [r for r in _d.replay(_d.load()) if r.get("status") == "pending"]
    except Exception:
        waiting = []
    if waiting:
        rule("2b. NEEDS THIS MACHINE — deferred laptop-bound work")
        # dev #820 (CO1): ONE line per kind with its count. Capture items alone can number in the
        # hundreds, and a list that long is not a start-up screen; `--full` prints today's list.
        by_kind = {}
        for r in waiting:
            by_kind.setdefault(str(r.get("kind") or "(no kind)"), []).append(r)
        for kind, rows in sorted(by_kind.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            print("  • %s: %d" % (kind, len(rows)))
            if args.full:
                for r in rows:
                    print("      - %s" % (r.get("what") or "")[:70])
                    if r.get("why"):
                        print("          %s" % r["why"][:66])
        if not args.full:
            print("\n  (one line per kind; `python3 scripts/coordinator.py --full` prints every item)")
        print("\n  You are on the laptop now, so this is the session that can clear it.")
        print("  Detail: python3 scripts/deferred.py")

    # ---- 3. what needs the candidate ----------------------------------------------------
    rule("3. NEEDS YOU — decisions nothing can proceed without")
    opps = load("opportunities.jsonl")
    mine = [o for o in opps if o.get("next_action_owner") == _profile.owner_token()
            and o.get("status") in ("active-pursuit", "needs-resolution", "in-motion")]
    companies = {c["id"]: c.get("name", c["id"]) for c in load("companies.jsonl")}
    # dev #820 (CO1): the roles a pursue/pass is owed on (`ready`) and the postings only you can read
    # (`your-read`, each with its link and its reason) are NEEDS YOU too. A failure is not listed here: it
    # is the process's, counted above, and the drain finishes it.
    ready_rows, read_rows = [], []
    if lc_data is not None:
        try:
            lc_ctx = _your_move.lifecycle_context(lc_data["opportunities"], lc_now, lc_data)
            for o, st, _why in _your_move.classify_opportunities(
                    lc_data["opportunities"], _profile.owner_token(), ctx=lc_ctx):
                if st == "decide":
                    ready_rows.append((o, lc_ctx.repeats.get(o.get("id"))))      # public 361: a possible repeat is listed after the new ones
                elif st == "your-read":
                    read_rows.append((o, lc_ctx.stage_of_opp(o)))
        except Exception as e:                                  # noqa: BLE001 - said, never empty
            print("  NOT CHECKED — the decide / your-read roles could not be listed (%s: %s)"
                  % (type(e).__name__, str(e)[:120]))
    if lc_report is not None and lc_report.failure:
        print("  PROCESS FAILURE: run the drain (skills/coordinator § Drain) before deciding anything")
    if not mine and not ready_rows and not read_rows:
        print("  No role decisions are blocked on you.")
    for o in sorted(mine, key=lambda x: x.get("next_action_date") or "9999"):
        by = o.get("next_action_date") or "no date"
        print("  • [%s] %s — %s" % (by, companies.get(o.get("company_id"), "?")[:28],
                                    (o.get("title") or "")[:40]))
    for o, again in sorted(ready_rows, key=lambda x: (x[1] is not None, x[0].get("next_action_date") or "9999")):
        what = ("[%s] DECIDE" % (o.get("next_action_date") or "no date"), "pursue or pass") if again is None else ("POSSIBLE REPEAT", again.why(o.get("id")))
        print("  • %s %s — %s: %s" % (what[0], companies.get(o.get("company_id"), "?")[:28], (o.get("title") or "")[:40], what[1]))
    for o, st in read_rows:
        url, owned = _your_move.role_link(o)
        print("  • YOUR READ %s — %s: %s" % (companies.get(o.get("company_id"), "?")[:28],
                                              (o.get("title") or "")[:40], _your_move.your_read_reason(st)))
        print("      link: %s" % ((url + ("" if owned else " (aggregator copy)")) if url else "none on record"))
        print("      then: %s" % (_your_move.YOUR_READ_REMEDY % o.get("id")))
    # dev #93 — the cross-cutting asks are a store, not a focus.md section.
    try:
        import your_move as _ym
        open_asks = _ym.open_asks(load("asks.jsonl"))
    except Exception:
        open_asks = []
    if open_asks:
        n_sys = sum(1 for a in open_asks if a.get("kind") == "system")
        print("\n  Your Move carries %d open ask(s) (%d system/tooling) — see the dashboard."
              % (len(open_asks), n_sys))
    # dev #774 (owner decision D1, SC17): tell a new user ONCE about a source that is on for them by an owner carve-out
    # (the Indeed browser sweep). `init_profile.py` wrote the notice as an ask `source-notice:<entry>`; it is printed here
    # and RESOLVED in the same step, so the next session does not print it again.
    _notices = [a for a in open_asks if str(a.get("id") or "").startswith("source-notice:")]
    for _a in _notices:
        print("\n  ⭐ NEW — %s" % (_a.get("title") or _a.get("id")))
        for _line in str(_a.get("ask") or "").splitlines():
            print("      %s" % _line)
        _done = True
        for _field, _value in (("resolved_on", datetime.date.today().isoformat()), ("resolution", "shown")):
            _r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "record.py"), "set", _a["id"], _field, _value,
                                 "--file", "asks"], capture_output=True, text=True, encoding="utf-8")
            _done = _done and _r.returncode == 0
        if not _done:
            print("      (could not mark this notice as shown, so it will print again next session)")

    # ---- 3b. open QUESTIONS from the JD fit analysis ---------------------------
    # ⭐⭐ ADDED 2026-08-03. The candidate: "does the coordinator know to suggest a draft a nudge to
    # <a recruiter> for today?" It did NOT — this file mentioned `fit` zero times, so 28 open questions
    # produced by the fit analysis were invisible to the one session the candidate works in. Same failure
    # as the dashboard that morning: analysis written but never surfaced is analysis nobody has.
    #
    # ACT-BY FIRST, and anything due today or overdue is called out, because a dated question is
    # the only kind that can be missed by waiting. <a recruiter>'s out-of-office said she returns
    # Monday August 3; that was sitting in the question text as prose, which nothing can sort.
    rule("3b. OPEN QUESTIONS — from the JD fit analysis")
    stage_names = None
    if lc_data is not None:
        try:
            _q_ctx = _your_move.lifecycle_context(lc_data["opportunities"], lc_now, lc_data)
            stage_names = {o.get("id"): _q_ctx.stage_of_opp(o).name for o in lc_data["opportunities"]}
        except Exception as e:                                  # noqa: BLE001 - said, never an empty list
            print("  NOT CHECKED — the open questions could not be staged (%s: %s)" % (type(e).__name__, str(e)[:120]))
    if stage_names is None:
        qs, excluded_q, undecided_q = [], 0, 0
        print("  OPEN QUESTIONS NOT CHECKED — no lifecycle snapshot, so none is listed (never an empty list).")
    else:
        qs, excluded_q, undecided_q = open_fit_questions(opps, lambda o: stage_names.get(o.get("id")))
    if undecided_q:
        print("  %d question(s) on roles you have not decided are on their cards (the dashboard), not listed here."
              % undecided_q)
    today = datetime.date.today().isoformat()
    due = [x for x in qs if x[0] <= today]
    dated = [x for x in qs if today < x[0] < "9999-99-99"]
    if not qs:
        print("  None open.")
        if excluded_q:
            print("  (%d question(s) on passed/closed roles withheld — pipeline_index.is_excluded"
                  % excluded_q)
            print("   is the predicate; the role is decided, so the question is moot.)")
    else:
        print("  %d open (%d dated, %d DUE TODAY OR OVERDUE)." % (len(qs), len(dated) + len(due), len(due)))
        if excluded_q:
            print("  (+%d on passed/closed roles withheld as moot — pipeline_index.is_excluded)"
                  % excluded_q)
        # key ONLY — tuples carrying dicts blow up when two act_by dates tie.
        for by, o, r in sorted(due + dated, key=lambda x: x[0])[:6]:
            cname = companies.get(o.get("company_id"), o.get("company_id") or "?")
            flag = "‼️ DUE" if by <= today else "  " + by
            print("\n  %s  %s" % (flag, cname[:40]))
            q = r["question_for_candidate"]
            print("      %s" % (q[:150] + ("..." if len(q) > 150 else "")))
        undated = len(qs) - len(due) - len(dated)
        if undated:
            print("\n  + %d undated question(s) — see the dashboard's JD fit section." % undated)
        print("\n  Full detail:  python3 scripts/fit_report.py --gaps")

    # ---- 4. is the machinery healthy? -----------------------------------------
    rule("4. GATES — is the machinery sound?")
    # resume_variants.py's own default (no args) always exits 0 — it takes --check to actually
    # enforce containment, same shape as validate_data.py's plain exit code (public #26).
    # gate-keeper dispatch — trigger.py --check was wired into application-session (the
    # human-attended session that reads and acts on it directly) but into nothing scheduled
    # or coordinator-visible, so a candidate who never opens application-session had no way
    # to learn a trigger or sequence link had gone unreadable. It belongs HERE and not in
    # daily-run/strategy-review's `&&`-chained step sequences: --check is deliberately NOT
    # advisory (it exits 1 on purpose — the loudness IS the point, see trigger.py's own
    # docstring), so chaining it into an unattended run would wedge that run on exactly the
    # kind of legacy-data finding a human needs to see, not a script to die on. This loop's
    # subprocess call is advisory BY THIS LOOP'S OWN CONSTRUCTION (main() always returns 0
    # regardless — see TestAdvisoryGatesExitZero's sibling contract), so it is safe here even
    # on a profile where it is red today.
    # gate-keeper dispatch (gate/tree-audit-wiring) — `_tree.py --audit` existed since public
    # #28 shipped but nothing ran it. Its own exit code already tells the two findings apart
    # (unmigrated is advisory even at the CLI level — self-healing, migrate.py's SessionStart
    # hook already had its chance this session; an UNKNOWN root entry, the `nonexistent/`
    # class, is the one thing that returns non-zero), so it slots in like every other check here.
    for name, extra_args, label in (
            ("validate_data.py", [], "data integrity"),
            ("check_rule_homes.py", [], "no rule lost / CLAUDE.md budget"),
            ("check_profile_leakage.py", [], "config is single-source"),
            ("resume_variants.py", ["--check"], "resume variants trace to the union"),
            ("trigger.py", ["--check"], "trigger/sequence links"),
            ("_tree.py", ["--audit"], "tree structure (six-phase layout, public #28)"),
            ("letter_out.py", ["--check"], "cover letters + letter guide")):
        # ⚠️ test_checks.py is NOT here. It is the maintainer regression suite and does not
        # ship, so on an installed plugin this checklist reported it FAILING every run with
        # no way to clear it (#1). A gate a user cannot satisfy is not a gate.
        rc = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, name)] + extra_args,
                            capture_output=True, text=True, encoding="utf-8").returncode
        print("  %-26s %s" % (label, "OK" if rc == 0 else "❌ FAILING — fix before writing"))
    # dev #133 / public #22 — the published dashboard is a deliverable with its own drift: a
    # publish that lost a version-conflict race used to be dropped SILENTLY, leaving the
    # candidate reading a stale published view as current. Checked here mechanically so every
    # coordinator startup sees it, whatever prompt loaded. The fix is a republish, not a
    # write-freeze, so the message says exactly that.
    rc = subprocess.run([sys.executable, "-X", "utf8",
                         os.path.join(ENGINE_SCRIPTS, "check_dashboard_fresh.py"),
                         "--publish-state"], capture_output=True, text=True, encoding="utf-8").returncode
    print("  %-26s %s" % ("published dashboard",
                          "OK" if rc == 0 else
                          "❌ BEHIND the repo — republish (check_dashboard_fresh.py --fix, "
                          "Artifact tool, then --stamp-published)"))
    # Class C (dev/audit 2026-09-02) — the page must ACCOUNT for every record: rendered,
    # counted in a remainder, or terminal, and nothing outside its window. A gap is a
    # renderer defect surfaced at startup; the remedy is a regeneration, never a hand-edit.
    cov = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ENGINE_SCRIPTS, "check_dashboard_coverage.py")],
                         capture_output=True, text=True, encoding="utf-8")
    print("  %-26s %s" % ("dashboard coverage", coverage_line(cov.returncode, cov.stdout)))
    expired = expiry_line(_profile_root())
    if expired:
        print("  %-26s %s" % ("owed follow-ups", expired))
    # gate-keeper dispatch — D5 says a generated view is declared AND gated; views/applying.md
    # was only ever declared. 'never generated' is informational (rc 0, see the script's own
    # docstring) so a profile that has not yet run application-session is not nagged forever —
    # only an EXISTING view that has since fallen behind its records is reported here.
    rc = subprocess.run([sys.executable, "-X", "utf8",
                         os.path.join(ENGINE_SCRIPTS, "check_applying_fresh.py")],
                        capture_output=True, text=True, encoding="utf-8").returncode
    print("  %-26s %s" % ("applying view",
                          "OK" if rc == 0 else
                          "❌ STALE — regenerate (check_applying_fresh.py --fix)"))

    rule("HOW UPDATES REACH YOU")
    print("  WAKE  the plugin's mod watches data/inbox.jsonl and starts one turn in the session")
    print("        that armed it. ⚠️ ARM IT NOW, from THIS session, once: call the tool")
    print("            mcp__jobsearch__jobsearch_watch")
    print("        If that tool is not in your tool list the mod is not loaded here (mods off,")
    print("        --safe-mode, a managed-mods-only policy, an old Claude Code): SKIP this step,")
    print("        say so in one plain line, and never claim a watcher that was not armed.")
    print("        ONLY THE COORDINATOR ARMS IT — a scheduled run's own session must not.")
    print("  PULL  data/inbox.jsonl — the durable half. Survives a closed app, a dead session,")
    print("        and a missed wake-up. A wake-up can be lost; the queue cannot.")
    print("  STALE python3 scripts/changed.py — 'did the data move under me?'. ⚠️ A SESSION IS")
    print("        TURN-DRIVEN: it cannot wake itself or poll. This answers when ASKED, so the")
    print("        convention is CHECK BEFORE YOU WRITE. A wake-up says a run queued work; it")
    print("        does not tell your session the ground it is reasoning from has moved.")
    print("\n  This engine does not depend on session-to-session messaging (whether a scheduled run can")
    print("  SendMessage a live session is UNVERIFIED, probe P-4). State moves through files, which is")
    print("  why it is replayable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
