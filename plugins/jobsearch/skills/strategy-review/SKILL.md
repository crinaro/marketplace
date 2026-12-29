---
name: strategy-review
description: 'Strategy review of the search, only when the person types it: the network (who to reach, what moved), which channels work, resume and profile gaps, and proposals they accept or decline. Never scheduled, never suggested as late. Not for something broken; that is /jobsearch:checkup.'
disable-model-invocation: true
---

# Strategy review

**A person typed this command, and is here.** That is the only way it starts (jobsearch 0.105.0): nothing schedules it, nothing
reminds them of it, and no run dispatches it. So it is always attended: it passes `--attended` where a script takes it, it asks
its questions, and **it changes nothing they did not accept**. Never start it because a review looks old: a review is never late.

## Binding — say which profile this session is acting on (dev #150)

```bash
~/.claude/jobsearch/run binding.py
```

One line, before the journal start: it names the profile and the evidence (`cwd`, `env`, or
`pointer`). Invoking this skill by name is itself evidence of intent, so `pointer` does not
refuse here — but it is announced, never silent. **`NO PROFILE` (exit 3) means stop and say
so.** When you later dispatch a jobsearch agent from a `pointer`-bound session, name the
profile root in the dispatch prompt — agents refuse pointer-only binding, and the prefix
`CLAUDESEARCH_ROOT=<root>` on their commands is how a legitimate dispatch binds them.

## The first action — journal the start

```bash
~/.claude/jobsearch/run journal.py --start strategy-review
```

Keep the run id it prints. As the review learns things, journal them immediately: `--note` for a finding, `--gap` with a
reason code for a read that could not finish.

## ⚠️ HOW SCRIPTS ARE RUN HERE

**Every engine script is called through the launcher, by bare name:**

    ~/.claude/jobsearch/run validate_data.py

The plugin-root variable is NOT set inside a Bash tool call, and each Bash call is a FRESH SHELL, so
a variable exported once does not carry. Resolving the engine per command worked but produced a
COMPOUND command with a QUOTED path — **which a permission allowlist cannot match, so every call
stopped for approval. An unattended run that stops for a prompt is a run that does not happen.**
The launcher makes each call a single unquoted command with a stable prefix; one allowlist entry
covers all of them, and the engine can move without editing any skill.

If the launcher is missing, reinstall it with
`python3 -X utf8 <plugin>/scripts/install_launcher.py`.

Read `CLAUDE.md` first.

## 0. START

```bash
~/.claude/jobsearch/run push_init.sh                          # mint this session's push token (a no-op that says so under local-only — adr-012)
~/.claude/jobsearch/run migrate.py                    # finish any pending migration FIRST: a gate below run on unmigrated data reports findings the release already resolved (G11)
~/.claude/jobsearch/run inbox.py                      # drain what background runs queued
~/.claude/jobsearch/run check_stale_claims.py         # decayed claims — verify against the machine
~/.claude/jobsearch/run check_followups.py            # silent threads
~/.claude/jobsearch/run check_action_claims.py        # a hand-authored ask the data already answered (#43)
~/.claude/jobsearch/run check_sections.py             # ask/commitment invariants (dev #93)
~/.claude/jobsearch/run check_prose_drift.py          # REPORT ONLY: a floor, an open question or a search-scope premise in prose that disagrees with config.json (dev #495, #493; public #56, #78). It scans `strategy.md`, `handoff.md`, `drafts.md`, the installed rulebook (the profile's `CLAUDE.md`; dev #706 / public #152) and every open ask — read its `scope:` and `checked N documents, M figures` lines so a clean result is never an unrun one
~/.claude/jobsearch/run validate_data.py              # schema · enums · referential integrity
~/.claude/jobsearch/run resume_variants.py --check    # printed variant bullets trace to the presence/claims.md union (public #26)
~/.claude/jobsearch/run channels_due.py               # which sources are due
~/.claude/jobsearch/run check_rule_homes.py           # no archived lesson lost its rule
~/.claude/jobsearch/run check_dashboard_coverage.py   # every record rendered, counted, or terminal; nothing outside its window
~/.claude/jobsearch/run funnel_report.py              # what is actually working
~/.claude/jobsearch/run runlock.py --take "strategy review" --wait 120   # public #68: taken HERE, immediately before this window's one write — the checks above are reads and ran unlocked
~/.claude/jobsearch/run archive_preps.py --holding-lock   # preps for calls already held move to archive/call-preps/ — under THIS window's lock, which stays the review's to release
~/.claude/jobsearch/run runlock.py --release          # public #68: close the window HERE, before the strategist dispatch — a decision loop is not a write and must never sit under an exclusive hold
```

**The upkeep this review used to carry is not here** (0.105.0). The daily run compacts the stores, retires finished drafts, settles
the Word files and checks once a week whether a reply was missed; `/jobsearch:checkup` holds the process debt and the engine checks.

- **`check_prose_drift.py` reports; it never edits (dev #495/#493).** Each line it prints is a
  question for the candidate at this review: the prose is stale (fix the prose), or the config key
  is (the candidate decides; never change `config.json` yourself). A prose section that looks like
  a duplicate can be the only surviving copy of a decision, so nothing is pruned on its say-so.
  `NOT CHECKED:` means the check could not run; say so rather than reporting it clean.
- **⭐ TWO NARROW WINDOWS, NOT ONE RUN-LONG HOLD (public #68).** One here, bracketing `archive_preps.py`, and one in §3
  FINISH, bracketing the commit. Nothing between them, neither the strategist's analysis nor the candidate's decisions, runs
  under an exclusive hold.
- **Lock refused here → report `archive_preps.py` SKIPPED** and go on: the reads above already ran and the next daily run moves
  the preps. Reported STALE → `--steal` and say so.
- **`archive_preps.py` REQUIRES `--holding-lock` here.** It takes the lock itself; this window already holds it, so the bare
  form refuses and does nothing. Guarded by `TestArchivePrepsRunsUnderTheLock`.
- **`funnel_report.py` output is EVIDENCE — hand it to the strategist.** Never ask the agent to
  re-derive channel yield by hand; the script refuses to print a rate below n=5 and states plainly
  what the data cannot answer.

## 0b. ⭐ THE NETWORK SECTION — people before boards (jobsearch 0.86.0, dev #834)

**The review's evidence leads with the network.** The owner's rulings (network-first): relationships and coffee chats drive the
search and the boards feed company targets, so the strategist is handed the network's evidence FIRST, ahead of channel yield, on
every profile and whatever the plan's outcomes say. This is where the network's SUMMARY numbers live: the dashboard is the page of
decisions and does not carry them. Everything here is a READ, run unlocked (window 1 closed above), and it runs **before the
strategist dispatch below**, because the strategist never re-derives what a script computes:

```bash
~/.claude/jobsearch/run access.py --since last-review
~/.claude/jobsearch/run reachouts.py --waiting
~/.claude/jobsearch/run build_reach.py --measures
```

- **`access.py --since`** is the access table, one row per company the candidate targets (alumni, known, contacted, warm, chats held,
  open introductions, the live postings), with what MOVED since the last review. `last-review` is the last completed review, at most 90 days back, and 90 days back on a first review: the script reads it from the journal. "No targets declared" printed loudly is a finding
  for the candidate (name the targets), never an empty table. Since 0.91.0 every count is
  CURRENT employees only, read at that row's date: the `unconf` column counts people whose employment is unknown (not counted
  elsewhere), and the EMPLOYMENT UNCONFIRMED and RE-CONFIRM lines above the table name them. Quote those lines; a re-confirmation
  is never a move.
- **The NETWORK section of `funnel_report.py`**, which is the first section of the output the START block already printed (do not run
  it a second time: two runs give two numbers for one question). It carries the reach-outs sent, the bookings and chats held, the
  unrecorded chats, the introductions and the proposals sent, each rate withheld below n=5 and each count
  marked `≥` or `UNRECORDED` where the data cannot say. **An unrecorded chat is reported as unrecorded, never as zero.**
- **`reachouts.py --waiting`** (read-only) lists each person whose latest ask of the candidate's is still unanswered, and how long ago it was sent. Nothing is drafted from it: there is no reach-out budget and no follow-up timetable (0.97.0).
- **`build_reach.py --measures`** (jobsearch 0.91.0) is this ISO week's counts, replayed from the rows and never stored: conversations
  held against `network.conversations_per_week`, asks sent by kind (advice asks, side-door asks, introduction asks, plain reach-outs,
  each its own count), people added with a stated tie, targets with a new way in, side-door asks awaiting,
  events attended, and employment confirmed this week. **The week is counts only: quote no rate for a week.** A target that moved off
  `path none` only because an employment was confirmed is on the "employment confirmed" line, not counted as a way in, and a
  side-door ask is never a way in. The reply rate per ask kind is printed over the trailing 12 weeks of RESOLVED asks only, at 5 or
  more (pending asks and bounces are not in it); a line reading `not checked: mailbox not swept <dates>` is a sweep gap to report,
  never a rate and never zero. An exit 1 (`NOT CHECKED`) is reported as such, never as a quiet week.
- **The open suggestions**: the `kind: suggestion` rows of `data/asks.jsonl` with no `resolved_on`, each an earlier proposal of the
  strategist's that the candidate has not answered yet (an ask older than 28 days is stale: say so).
- **A script that exits 3** prints why: the profile's 0.86.0 migration has not run, or the profile is pinned above this engine. Put
  that line in the review, file one gap
  `~/.claude/jobsearch/run journal.py --run <id> --gap jobsearch:network --reason migration-pending`, and go on with the rest of the
  review. **If a script is refused as unknown** (the install is older than these instructions), file the same gap with
  `--reason version-skew`, say so, and go on. Neither is a reason to skip the review, and neither is ever read as "nothing to report".

Hand all of it to the strategist as EVIDENCE, with the network section first. **Delegate the review to the `search-strategist` agent:**
the network (who to reach, who went quiet, where the access table is thin), channel yield, cadence adherence, waste, and prioritized
proposals. The strategist hands back PROPOSALS and may write SUGGESTIONS (a company to target, a plan, a person's cadence) with
`record.py suggest`; a suggestion is an ask, and **nothing writes the row until the candidate runs `record.py confirm <ask_id>`**.
The strategist never confirms, never declines, and never suggests a person (finding people is the candidate's own LinkedIn work).

## 0c. ⭐ PRESENCE GAPS — the script decides the dispatch; the skill relays it (presence-report)

After the strategist turn, one more READ, run unlocked:

```bash
~/.claude/jobsearch/run resume_report.py --gaps --attended
```

1. Print its `scanned:` and `GAP` lines. **Relay its last line, the `DISPATCH:` line, and act on nothing else.** A
   `NOT CHECKED` on the `scanned:` line is an input the report could not read; say so, never call it clean.
2. **`DISPATCH: no (...)` or `DISPATCH: held (...)`** → print it and stop this section. **Nothing is queued**: a gap
   is derived on every run, so a queue row would store what is never stored.
3. **`DISPATCH: yes <keys>`, and only then** → run `~/.claude/jobsearch/run resume_report.py --packet --attended`, dispatch `profile-optimizer` **once** with that packet and the brief's
   `attended: yes`, then run `~/.claude/jobsearch/run record.py presence-propose --from-file <the path it hands
   back> --dispatched <keys>` and print its result lines, refusals included.
4. **An `ASK:` line is asked** (record the LinkedIn answer with `record.py presence-state
   linkedin status none|skip|active`, or the headline and skills it names). **A `LISTED:` line is printed as it is.**
5. **Settle the Word files first** (jobsearch 0.93.0). Run `~/.claude/jobsearch/run record.py presence-docx --all --attended`
   before applying anything, so an edit the candidate made in Word is settled before the team's edits land; print every
   line it prints. It covers each active variant on the `print` surface and each variant an approved email attaches. A
   layout change (spacing, text size, margins) is kept and never asked about. `SKIPPED` (resume output is set to Drive),
   `ELSEWHERE`, `REFUSED`, `TRACKED` and `UNMERGED` lines are printed as they are; nothing in them is fixed here. **A Word
   file whose words changed is asked, never settled by guess:** an `ASK <variant>:` line carries the question ("You changed
   the Word file for <variant>. Update the resume we keep on file from it? If not, your change will be overwritten at the
   next update."). Ask it in those words. Yes: `~/.claude/jobsearch/run record.py presence-docx <variant> --keep word --attended`.
   No: `... --keep md --attended` (the file is backed up first). Either answer also resolves the ask a daily run filed.
   No answer: run neither, and the variant stays held.

   Then apply the proposals (step 6), then run `record.py presence-docx --all --attended` again, so the applied words reach
   each Word file inside the candidate's own layout.
6. **Open proposals.** Run `~/.claude/jobsearch/run record.py presence` and show the candidate each one. **A resume variant
   proposal is applied only when they keep it**, with `~/.claude/jobsearch/run record.py presence-apply <id>`: it checks the
   variant, puts the file back if the check fails, and records the edit, so they can undo it. While a variant's Word-file
   question is open, its proposals are refused with the variant named: print the refusal, and the proposal waits for the
   answer. **A LinkedIn proposal is never applied by the engine:** show its text for the candidate to paste, then record what
   they did with `record.py presence-decide <id> applied|declined`.

## 1. VERIFY, DON'T QUOTE

Any claim that something is broken, unapplied, or never ran **must be verified against the machine
in this review — cite the command.** Prefer *"verified X on `<date>` by `<command>`"* over *"the
tracker says X."* The failure this prevents is **an assertion written once and read forever**: a
review once quoted a hardcoded sentence in a script as a finding, and it was false.

**Present the strategist's proposals one at a time, with your pick.** What they accept, do now and verify by running the thing; what
they decline is closed with one line saying why. The strategist itself never rewrites a task prompt, an agent definition or a script.

## 2. ⭐ ONE NAMED TOUCH ON THE TOP PROACTIVE CHANNEL

The proactive channel is the one that goes quiet without a standing commitment, whichever
channel that is for THIS profile. **Every review proposes ONE named action on the
profile's highest-priority proactive channel** (the channel-priority rule in `CLAUDE.md`, read
against `data/channels.jsonl`). For a search where retained/executive-search firms lead, that
is a retained-firm touch — a new firm to register with, or a warm reconnect with a dormant
`type: recruiter` contact. For a search whose configured channels lead elsewhere (direct
applications, a professional community, a staffing agency), it is the equivalent named touch on
that channel. Either way: an `outreach-drafter` draft in `outreach/drafts.md` ready to go, and **name
the specific firm or contact; "do more networking" is not an action.**

## 3. FINISH

**Open the second window here (public #68) — this is the write phase everything above was not:**

```bash
~/.claude/jobsearch/run runlock.py --take "strategy review" --wait 120
```

Reported STALE → `--steal` and say so. **A refusal here means report the WHOLE REVIEW SKIPPED**
(unlike window 1's narrower gap above) — every write below, including the commit, depends on
this window; nothing this run found is durable until it lands. Never let a review that could not
get here read as done. **`--release` after the commit below, even if the run failed partway** —
a held lock from a dead session must never wedge the next run.

Append the review summary to `log.md` → regenerate the dashboard
(`~/.claude/jobsearch/run check_dashboard_fresh.py --fix`; then
`~/.claude/jobsearch/run strategy_view.py`, which rebuilds `views/network_strategy.md` (the network's summary view, jobsearch 0.86.0;
derived, never hand-edited); then
`~/.claude/jobsearch/run presence_set.py --check`, the round trip of the resume and public-profile
reviews, which are panes now and not a published page) → **grep the OUTPUT for what you added** →
publish the dashboard via the Artifact tool — `views/dashboard_artifact.html` to the URL in
`views/dashboard_artifact_url.txt` (create-and-write-the-url-file on first publish, recover
never mint on `url-missing`) — **on a version conflict, regenerate and publish again, never
`force`; after a successful publish, `~/.claude/jobsearch/run check_dashboard_fresh.py
--stamp-published` so a dropped publish cannot stay silent (dev #133)** → commit (explicit paths) →
**`~/.claude/jobsearch/run sync.py --end-of-run`** → `--release` the lock.

**The commit names its paths, and the profile's git remote decides the Word files** (jobsearch 0.93.0). Run
`git remote` in the profile, every review; it is never a setting. Stage with the one line that fits, then commit:

```bash
# No git remote (`git remote` prints nothing): every Word file stays on this machine.
git add -- data/ handoff.md log.md presence/ ':(exclude)presence/*.docx'
# A git remote: the managed Word file travels with the profile; its dated backups and a saved other side do not.
git add -- data/ handoff.md log.md presence/ ':(exclude)presence/*.before-*.docx' ':(exclude)presence/*.remote-*.docx'
git commit -m "Strategy review $(date +%F): <one-line summary> [run:<id>]"
```

The variant md files and `presence/claims.md` travel either way. With no remote, a `TRACKED` line printed by
`record.py presence-docx` names a Word file already committed: relay it; never untrack it yourself, the line says
how. **An `UNCONFIRMED o-<n>` line** from any `outbox.py` call this review made is repeated in the summary.

**`~/.claude/jobsearch/run sync.py --end-of-run` replaces the old unconditional push (ADR-012).**
Under a declared `remote` mode it delegates to `push.sh`, which reads this session's
`.git/push_token`, minted at run start — a push without it still fails by design: the `pre-push`
hook requires the per-session token, and no fixed bypass constant exists any more. Under
`local-only` it prints the line the review summary must carry verbatim: *committed locally; not
pushed — this profile declares `sync.mode: local-only`*. **Copy its output into the summary
either way**, and treat **NOT PERSISTED** (a failed push) or **COMMIT-ONLY** (`undeclared` /
`mismatch` / unreadable) as findings the summary states loudly — never push by hand on a guess.

**Close the journal as the last action:** `~/.claude/jobsearch/run journal.py --run <id> --end`. A review with no end does not
count as the last review, and an unmatched start is read as a death.
