---
name: daily-run
description: 'Run one job-search sweep: mailbox, LinkedIn, sourcing, state updates, dashboard, and a summary to the coordinator queue. Invoked by the scheduled routine, or on demand. Not for sweeping career pages or job boards on demand without the rest of the run; that is /jobsearch:search.'
---

# Daily run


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

## ⭐⭐ THE VERY FIRST ACTION OF THE RUN — JOURNAL THE START

```bash
~/.claude/jobsearch/run journal.py --start daily
```

Keep the run id it prints. **This is the evidence that a session existed**, and it must be written
before any work, because its whole value is being there when nothing else is.

**⭐ Exit 3 means STOP (jobsearch 0.86.0).** `--start` exits 3, prints no run id and writes nothing when this
profile was upgraded by a NEWER jobsearch than this machine runs (the profile pin: another machine sharing the
profile has the newer plugin). Print the refusal it wrote to stderr as the run's whole summary and stop: no later
step runs, and nothing is written. Updating the plugin on this machine is the fix.

**Why (GitHub #7).** A scheduled run can advance `lastRunAt` while **never creating a session at
all** — no step executed, nothing written. From outside that is identical to a quiet run: the task
shows enabled, correctly scheduled, recently run, and every health check passes. It was caught only
because a human noticed the sweep's effects were absent and went looking for the session.

⚠️ **`lastRunAt` is not evidence that a run occurred.** The START record is. With it, four states
that were one become four — `fired` (public #65) is written by the `SessionStart` hook itself,
before any model turn, so it splits the old "no START" bucket into the two rows below it:

| | means |
|---|---|
| `lastRunAt` newer than any `fired` | **the run was never even invoked** — #65's hard case, now distinguishable from every row below |
| `fired` with no matching START | the hook ran; the model turn that should have called `--start` never completed (#65) |
| a START with no `end` | it began and died — `journal.py --unfinished` has what it recorded (#4) |
| START + `end`, footprint empty | it ran; a quiet day is normal |

**As the run learns things, journal them immediately** — `--note` for a finding, `--gap` with a
reason code for a sweep that could not finish. Batching them to the end is the bug those exist to
fix.

**And close it:** `~/.claude/jobsearch/run journal.py --run <id> --end` as the last action. An
unmatched start is read as a death, so forgetting the end reports a failure that did not happen.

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



Model **Sonnet** · schedule from `~/.claude/jobsearch/run cadence.py --cron` (never retyped here — this line said 07:00–16:00 while the generator emitted 07,09,11,13,15) · working folder = this repo.

**The `search-daily` task launches from the PROFILE ROOT, the directory the attended coordinator runs
from (owner direction, 2026-11-02; dev #776).** That is the supported setup: the scheduled session then
inherits the same project settings and allowlist as the attended one, because a scheduled run sees
exactly what its launch directory sees (`docs/surfaces.md`, S2). A `cd` in this prompt is too late to
change it. `check_runs.py` reports a daily run whose session was launched from anywhere else
(`launched outside the profile root`); the coordinator reads that line at its start.

Run the daily job-search check for the candidate. Read `CLAUDE.md` first — it governs everything.
All state lives in this repo. Be token-frugal.

## Three invariants

1. **STEP ORDER IS LOAD-BEARING.** Every mutation happens BEFORE the dashboard is generated, and
   the commit is genuinely LAST. The opposite arrangement once shipped: the dashboard and commit
   ran mid-run while later steps wrote `channels.jsonl` and `opportunities.jsonl`, so those writes
   were never committed and never published.
2. **REFERENCE STEPS BY NAME, NEVER BY NUMBER.** A numeric cross-reference goes stale the first
   time anything is renumbered, which already sent one "still do step N" pointing at the wrong step.
3. **USE A SINCE-LAST-RUN WINDOW** (check `log.md` for the last timestamp), never a flat 24h
   lookback — back-to-back runs (`cadence.py --cron` sets how many a day) would each re-scan the
   same ground. **A quiet run is the NORMAL outcome at this cadence.** Say so in one line and
   stop. **Do NOT pad it with make-work** — no re-researching settled roles, no padding
   `data/asks.jsonl` because the summary felt thin. **Drafts come from events only (§4a): a person
   wrote, it is the recruiter batch's week, or the candidate completed an application, and no other step drafts.** The value of frequency is catching a reply within one run interval, not multiplying
   the work. A late run (the app was closed) is a "catch-up run"; the window handles the gap.

---

## 0. CHECK THE LOCK — DO NOT TAKE IT

```bash
~/.claude/jobsearch/run runlock.py --status
```

**⭐ THE READ PHASE RUNS UNLOCKED, ALWAYS, even while the candidate has a session open.** Running
*alongside* them is the point. This step used to take the lock for the whole run, which serialised
every run against their session: an idle coordinator held it from 07:02 and nothing could write for
hours, costing that morning's run outright.

- **UNLOCKED or LOCKED — PROCEED either way.** Note who holds it.
- **Carry forward:** if it was held, expect state to have moved during your read phase. UPDATE
  STATE re-checks with `changed.py` before writing.
- **Degrade only if the mailbox is unreachable** (credentials `[MISSING]`): run
  `~/.claude/jobsearch/run watch.py --since 3` to queue what you can, and say so.

## 1. HYGIENE — before any new work

```bash
~/.claude/jobsearch/run push_init.sh                        # mint this session's push token (a no-op that says so under local-only — adr-012)
~/.claude/jobsearch/run migrate.py                  # finish any pending migration FIRST — the SessionStart hook does not fire on every surface, and a gate below run on unmigrated data reports findings the release already resolved (G11)
~/.claude/jobsearch/run check_stale_claims.py       # decayed claims
~/.claude/jobsearch/run check_followups.py          # silent threads
~/.claude/jobsearch/run check_sections.py           # ask/commitment invariants (dev #93)
~/.claude/jobsearch/run check_action_claims.py      # a hand-authored ask the data already answered (#43)
~/.claude/jobsearch/run check_sent_drafts.py        # a draft/letter already sent or submitted but still shown as pending on Your Move (advisory — retire the entry)
~/.claude/jobsearch/run letter_out.py --check --advisory   # staged cover letters and the declared letter guide (advisory, exits 0; dev 1071-1073)
~/.claude/jobsearch/run validate_data.py            # schema · enums · referential integrity
~/.claude/jobsearch/run channels_due.py             # which sources are due; quote each UNREACHABLE line in the summary (dev #1025)
~/.claude/jobsearch/run check_rule_homes.py         # archived lessons still have a home
~/.claude/jobsearch/run check_dashboard_fresh.py    # dashboard behind its sources, or PUBLISHED view behind the repo (dev #133)
~/.claude/jobsearch/run check_engine_purity.py --advisory --budget-s 60   # engine files carry no profile data (advisory: a scan cut short at 60 s says so and exits 0, dev #526)
~/.claude/jobsearch/run check_pointers.py           # every pointer resolves to real data
~/.claude/jobsearch/run knowledge.py                # pipeline/kb/prep joins resolve; promotion debt; kb files due
~/.claude/jobsearch/run archive_preps.py            # preps for calls already held move to archive/call-preps/ (a script, never a step to remember; takes the write lock itself for the seconds of the move — a refusal moves nothing and the next run retries)
~/.claude/jobsearch/run check_dashboard_coverage.py # every record rendered, counted in a remainder, or terminal — and nothing outside its window
~/.claude/jobsearch/run presence_set.py --check     # the presence working set round-trips against its sources: every pane carries its file, no retired tab, no resolved item (ADR-028)
~/.claude/jobsearch/run resume_variants.py --check  # printed variant bullets trace to the presence/claims.md union (public #26)
~/.claude/jobsearch/run brief.py --check            # every open draft's brief verdict (Query or Citation C1) — counts by state; exits 1 on any NEEDS_HUMAN (a queued/WAITS_ON_SURFACE row is not a red close)
```

**Dispose of what they report BEFORE starting.** Verify every **system-state** claim against the
machine — read the plist, tail the log, run the script — and correct the tracker line in the same
pass. **`validate_data.py`, `resume_variants.py --check`, and `check_dashboard_coverage.py` gate**
— each exits non-zero on a real finding (`check_dashboard_coverage.py` on any gap: ARTIFACT
WITHOUT A LEDGER, LEDGER PREDATES FILTERS, ROUTER ROW UNRECOGNIZED, COUNT DISAGREES, and the rest
of its assertions). The block above still runs to completion either way — it is a list, not an
`&&` chain — so a non-zero exit is a report to act on, not a run that stops itself. The remaining
scripts are advisory and exit 0 so they cannot wedge an unattended run. `resume_variants.py
--check` is a no-op (exit 0) on a profile that has declared no variants — `presence/claims.md`
doubles as the single printed resume and owes this check nothing.

## 2. DRAIN THE QUEUE

```bash
~/.claude/jobsearch/run inbox.py
```

Findings a previous run queued rather than wrote, plus run-summaries. Work each one — the tool
prints what to do per kind — then `--ack` it. **A reply or a meeting artifact is the urgent kind;
those are what cost opportunities when they sit.**

## 2b. ⭐ DRAIN THE *REQUEST* QUEUE — work asked of this laptop (added 2026-08-05)

```bash
~/.claude/jobsearch/run deferred.py --claimable --run <this run's id>
```

(`--run` is this run's own id, so an item THIS run queued is never offered back to it: dev #723. A
`read-jd` item an older engine queued is not worked here: the drain (§4b) reads every role it admits, and
`deferred.py --settle` closes such an item once its role carries any read attempt.)

**`inbox.py` above carries findings TO the owner. THIS carries requests FROM the owner to this laptop, and it was WRITE-ONLY until today.** The run
prompt called `deferred.py --add` and nothing ever called `--claim`/`--done`, so every request
queued for the laptop sat forever — three were pending when this was found, including a LinkedIn
sweep queued when the browser died. **A request channel nobody drains is worse than none: the
asker believes the work is scheduled.**

For each item THIS worker can run (`--claimable` filters by capability, so only take what you can
finish): **`--claim <id>` → do the work → `--done <id>`.** If you claim and cannot finish,
`--release <id>` — *a claimed task that fails looks handled, which is the worst state.* Leases
expire in 45 minutes so a dead worker cannot strand work.

**Items needing a capability this worker lacks stay unclaimed and are REPORTED in the summary**
("2 items need the browser; this worker has none") rather than silently skipped — that visibility is
the whole point of `whoami.py` declaring capability instead of everyone attempting everything.

**⭐ A stored `requires: chrome` item is a browser item (jobsearch 0.103.0).** The Chrome extension is retired: `deferred.py` reads a stored `chrome` requirement as `browser`, so an old row is claimable by a worker with jobsearch-browser. Nothing is withheld by a pane lock any more (the pane lock is retired); a row an earlier release withheld still prints its stored reason.

**⭐ A `posting-check` item (dev #776) is drained here only for what an earlier run left behind**; this
run's own are drained by §4c's Step B, which also says how to claim one (`--browser-in-session`, after
the tool-list check) and what to do when the browser refuses a site. An item the worker cannot render stays
pending and is reported, never claimed and left; one pending more than 7 days with no browser worker
expires at `deferred.py --settle` and is queued again by the next Step A.

**⭐ The owed LinkedIn pass is listed, never claimed (dev #481 / public #112).** A failed pass
queues ONE item (`linkedin_sweep.py` does it, no row while one is pending), and `--claimable`
prints it as `⇢ LINKEDIN PASS OWED` rather than offering it: §4's pass satisfies it every run, and
`linkedin_sweep.py record` closes it once a pass reaches a list. Claiming it would run the pass a
second time. **A free-text `chrome`/`browser` item whose work is a LinkedIn reply/inbox/search pass** (rows
queued before this release, by hand-written text) **is satisfied by §4's pass the same way: claim it
before §4, `--done` it after §4's `record` exits 0 or 3, `--release` it otherwise.**

**⭐ An item whose `what` starts with `brief.py --probe` (Query or Citation C1, §5.2) drains
differently: run the `what` VERBATIM, then apply the disposition it prints** — every account
`confirmed*` → exit 0 → `deferred.py --done <id>`; any account `unreachable`/`not-permitted`/
`not-configured` → exit 2 → `deferred.py --release <id>` (the item stays queued; a per-account
credential gap is common — this worker held a keychain entry for one account and not another).
Never call `brief.py --probe` a second time with different arguments to "help" — the printed
disposition is the authority, not a re-run.

## 2c. ⭐ PROBE HELD DRAFTS — Query or Citation C1 (new step)

```bash
~/.claude/jobsearch/run brief.py --probe --held --deadline-s 40
```

Every draft currently held `unverified-cold` (mailbox not yet checked on ANY surface) gets
probed directly here, on a surface that can reach a mailbox — this IS that surface for most
runs. On one that cannot (no keychain), it queues one deferred row per person instead
(`brief.py --probe contact:<id>`, deduplicated on `what` — §2b above is what drains those on a
worker that can). Report the split in the summary: "N probed directly, M queued for a
keychain-holding session, K not reached."

**⭐ The call is bounded, and a kill loses nothing already done (dev #712 / public #146).**
**Give this Bash call a timeout of 90 seconds (`timeout: 90000`).** `--deadline-s 40` is the
call's own deadline, deliberately below that timeout and below the shortest kill ever observed
on it (50 s): the call stops starting new probes at 40 s instead of being killed mid-batch. People
are probed in a stable (sorted) order; **each person's result is posted the moment that person is
probed**, so even a hard kill keeps everyone already done. If the deadline passes first, the
remaining people are not attempted and ONE journal gap (`email:held-probe`, reason `timeout`)
names how many were probed and how many remain; the next run's `--probe --held` reaches them and
closes the gap. A credential store that does not answer is bounded by the same deadline (dev #1017):
each `Not probed here: credential-timeout: ...` line names the credential; quote it in the summary. **The call's last line states `Probed N … queued M … K not reached`: put exactly
those three numbers in the summary, and treat K above zero as an open gap, never as "all clear".**

## 2d. ⭐ THE OUTBOX — was a staged draft sent? (jobsearch 0.91.0)

```bash
~/.claude/jobsearch/run outbox.py detect
```

For every draft staged in the mailbox (and every send an older engine's guard passed), it searches Sent for the message and records what it
finds. A match is recorded in one locked write: the touch (dated the day the message was actually sent, so the follow-up clock
starts there), the sent message, the drafts.md entry marked `sent`, and the outbox row. Put each line in the summary as printed:
`found in Sent` (recorded), `ambiguous` (two messages match one draft, or one message two drafts: nothing was recorded, so ask
the candidate which), `none found` (it adds `send unobserved` once the draft is old enough), and **`not checked: <reason>`, which
is never "none found"**: the mailbox could not be read (`credential-missing`, `timeout`, `no sent bundle` on a claude.ai
connector with no bundle reaching back far enough). This step writes no sweep coverage; the Gmail passes below still run.

**When drafts are staged is the candidate's setting, `actions.email.stage`** (read it with `~/.claude/jobsearch/run profile.py
--options`; owner O7). **`ask`, the default: staging is on request, in an attended run only** (the explicit attended form). When
the candidate asks to put drafts in their mailbox ("stage 1 and 3", or all of them), run
`~/.claude/jobsearch/run outbox.py stage <brief id>... --account <address>` (or `stage --all-ready`) and make each printed `CALL`
exactly as printed, one call per draft, nothing added. Under `ask` an unattended run stages nothing. **`auto`, an opt-in: the run
stages every ready draft itself, once, after the replies block (§4a)** (§7, "Staging under `auto`"), attended or not. It stages
only a sendable `email-cold` or `email-reply` draft with a `**Subject:**` line and one quoted body. A reply also needs its
`**In-reply-to:** <account>:<uid>` line, goes from that mailbox, and stages only under gmail-multi; a reply draft without the line
is not staged, never staged as a new message. Every refusal names its reason, so report it rather than work around it. A wording refusal is lifted by a rewrite, or by the candidate
reading it and saying to keep their words: only then, attended, run `~/.claude/jobsearch/run voice_check.py --use-as-written <brief id> --attended`. gmail-multi cannot delete a draft, so stage only text the candidate has called final. Staging sends
nothing: the candidate opens their drafts, edits if they like, and sends. No run, attended or not, ever calls a send tool from
this step. `outbox.py list` shows the open rows; `outbox.py discard <id>` drops one the candidate will not send. An
`actions.email.stage` that reads anything but `ask` or `auto` is neither: stage nothing unasked and say so in the summary
(`doctor.py`'s CONFIG CURRENCY prints that row FAIL with the reason), and a `REFUSED: actions.modes...` line from `stage` is a mode
the candidate must correct: put it in the summary as printed.

**Under `actions.modes.email-send: me` (owner ruling 2026-11-23, ADR-043: "Email should just put it in drafts for you to
send")** staging makes `queued` rows and prints no call. **The candidate always presses Send: no run ever calls a send tool.**
In an attended run, when the candidate wants to go through them: show the batch with `~/.claude/jobsearch/run outbox.py list
--ready` (recipient, account, subject, the full text, and for a reply the message answered), let the candidate say which, then
run `outbox.py approve <id>... --attended` and make each printed `CALL` (a draft tool) exactly as printed, right away, without
asking again: approving IS putting it in their drafts. Tell them the messages are in their drafts to send. An unattended run
never approves; it reports the queued count. **Every run, attended or not, then runs `~/.claude/jobsearch/run outbox.py draft`
and makes each printed `CALL` exactly as printed:** it drafts any message already approved whose draft was not made yet (a line
`stays approved, not in your drafts yet: <reason>` goes into the summary as printed). A row left `sending` by an older engine is
resolved by `outbox.py detect` or the candidate's `outbox.py cancel <id>`.

**A draft that attaches the resume (jobsearch 0.93.0).** An approval line reading `attaches <file> (in sync)` names the
Word file the draft carries; `attaches resume:<variant> once ready: ...; run record.py presence-docx <variant>` means the
row stays approved until that command settles the file (in an attended run, run it, then `outbox.py draft` again).
**After a draft call whose `CALL` carried `attachments`**, save the tool's whole result text to a file under the session's
scratch directory and run `~/.claude/jobsearch/run outbox.py attached o-<n> --result-file <that file>` right away; print its
line. `o-<n>: <file> attached, size and hash match` is the confirmation. `MISMATCH`, `NO DRAFT` and `UNCONFIRMED o-<n>`
lines go into the summary as printed: `UNCONFIRMED` means a draft's result was never recorded, and `outbox.py attached` with
the saved result settles it. **An `ATTACH BY HAND o-<n>: ...` line is printed as it is, for the candidate to read, and
never copied into `log.md` or `handoff.md`:** it names a file path on this computer, and it describes one draft, which the
candidate finishes by adding the file before pressing Send. The row already records that the file was not carried.

## 3. GMAIL — two passes, and the order matters

**⭐ ONE MAIL CONNECTOR, the selected one — and the run says which it used.** `config.json`'s
`communications.mail_connector` is `gmail-multi` (the default) or a claude.ai connector: `claude-gmail`,
`claude-m365` (work or school accounts only), `claude-fastmail` or `claude-superhuman`;
`~/.claude/jobsearch/run mailboxes.py --status` prints it. Call **only** the selected connector's tools,
here and in every `inbox-scan` dispatch. A hook denies the other connectors' mail tools and names the
selection: a denial is reported, never routed around. The RUN SUMMARY (§13) names the connector the run
used.

**⭐ UNDER A claude.ai CONNECTOR, THE FETCH COMES FIRST AND THE SWEEPS READ WHAT IT INGESTED (design-mail-any-connector §3, §6, §7.1).**
A script cannot call a connector; the model can. So, before the sweeps below, in this order:

1. **Preflight (a script, not your judgement).** List the mail tools this session holds whose name ends in
   one of the selected connector's read tools, by their **full `mcp__<server>__<tool>` names**, and run
   `~/.claude/jobsearch/run mail_ingest.py preflight --tools <those names>`. It prints exactly one verdict.
   The read tools, by selection:
   - `claude-gmail`: `search_threads`, `get_thread`, `get_message`, `list_labels`, `list_drafts`, `list_filters`.
   - `claude-m365`: `outlook_email_search`, `read_resource`.
   - `claude-fastmail`: `search_email`, `read_email`, `read_thread`, `list_folders`, `list_identities`.
   - `claude-superhuman`: `list_threads`, `get_thread`, `get_message`, `get_attachment`,
     `query_email_and_calendar`, `get_read_statuses`.
2. **Only `covered` fetches.** `covered` means no grant gap was found in the reported tool names and the
   settings the script read; it is not a promise that no prompt can appear. Any other verdict
   (`CONNECTOR ABSENT`, `CONTRACT MISMATCH`, `CONNECTOR AMBIGUOUS`, `SERVER NAME CHANGED`,
   `NOT COVERED: grant needed`, `NOT COVERED: managed settings unreadable`) **skips the fetch for this
   run and announces it**: print the verdict line verbatim, put it in the RUN SUMMARY, and do not dispatch
   `inbox-scan` to fetch. A `CONTRACT MISMATCH` or `SERVER NAME CHANGED` line prints a `report_issue.py`
   command: pass it to the candidate (the tool names carry no personal data), who files it, or emails it
   with `report_issue.py --email` if they have no GitHub account.
3. **Fetch, through the connector's own tools.** On `covered`, dispatch `inbox-scan` with the verdict line
   in its brief: it runs `mail_ingest.py plan`, fetches the window through the selected row's search and
   body tools (full `mcp__<server>__<tool>` names, nothing else of that server), writes the bundle and runs
   `mail_ingest.py ingest`. You do not fetch mail yourself, and you never write a bundle record the
   connector did not return.
4. **Then the sweeps** (`alert_sweep.py`, `meeting_check.py`, `reconcile.py --ats`, `check_followups.py`)
   run over the ingested bundle and each prints its own `Mail coverage (...)` line per account.
   **A `NOT COVERED` line is a gap in the run summary, never a clean zero**, and a window the bundle did not
   reach is not "nothing found".
5. **Human mail** (`people_mail.py`, dev 1135) classifies every message of the same window and stores the human
   ones it can join to a person and a role. It prints one line per mailbox: `swept ok` (an IMAP window it read),
   `swept ok (connector bundle, completeness as fetched)` (a connector, where the window is what was fetched) or
   `NOT SWEPT (<reason>)`. Quote the line as printed. `NOT SWEPT` is a gap in the summary, never a zero. An
   unreachable personal Outlook mailbox names both causes (the connector is not connected for it, or the plan is
   Team or Enterprise, where personal accounts cannot connect), and which one applies is the owner's to answer.

**Nothing here waits on a prompt.** This skill runs unattended on the scheduled cadence with nobody
present. If a connector call is denied, asks for permission or does not return, the fetch did not happen:
record it as NOT COVERED, carry on with the rest of the run, and never stop to ask. Under `gmail-multi`
none of this applies and the sweeps read the mailbox directly as before; a sweep that prints
`MAIL SWEEP SKIPPED` (a selection with no backend) is likewise a gap, not a zero.

**⭐ ATS status mail (rejections, receipts, interview invites) is NOT read here or by
`inbox-scan` — it is §7a′'s `reconcile.py --ats`, in the write phase**, because resolving it
to a specific application is a write (a status change), not a finding to report.

**a. ALERT SWEEP — run this DIRECTLY, do NOT delegate it.**
`~/.claude/jobsearch/run alert_sweep.py` (`--days 1`; widen if a run was skipped). It deterministically
finds board and aggregator digests across EVERY configured mailbox. Read them yourself and cross-check
against the pipeline — **the exclusion list is `verdict: pass` OR `status: passed`.** This is a
script because a model summary once reported these "silent" for three consecutive runs while the
digest sat in the mailbox: **a daily, predictable artifact is a query, not a summary.** A non-zero
exit means an account could not be searched — the result is PARTIAL, never a zero.

**3a. ⭐⭐ A GEOGRAPHY DISMISSAL IS A QUERY, NEVER A MEMORY (public #89, dev #355).** The daily run
once dismissed a WHOLE digest on the reasoning that its metro "was not a relocation destination" —
while that exact metro had been sitting in `config.json.geography.relocation.affirmative_destinations`
for days. The model answered from memory because nothing forced it to look. **For every digest row
you are about to screen out on geography, run the script and quote its verdict line — never write
your own geography reasoning from recall:**

```bash
~/.claude/jobsearch/run geo_screen.py "<the row's location, verbatim>"
~/.claude/jobsearch/run geo_screen.py "<the row's location, verbatim>" --type remote
```

Seven verdicts, each citing the config key it came from: `remote`, `commute`, `affirmative`,
`relocation-ok`, `outside-radius`, `out`, `unknown`. **`out` and `outside-radius` are the two
dismissals.** `outside-radius` (jobsearch 0.70.0, dev #729 / public #157) is a place the shipped
place table puts further from every commute anchor than any commute could reach, while relocation
is open and nothing named keeps it; a bare `City, ST` with no `--type` is screened as onsite, the
same way the minimal screen screens it. `unknown` (the profile's `geography` section is missing
entirely) is NEVER read as `out` — surface it in the run summary as a gap needing the owner's
config, and keep the row. Paste the script's own printed line (the `out: ...` or
`outside-radius: ...` sentence, citing `geography.relocation.open` or
`geography.relocation.keep_outside_radius`) into the digest-triage note as the reason — never a
paraphrase, never "not a relocation destination" typed from memory.

**b. ⭐ WRITE IT DOWN NOW — the JSON is the OPERATING STORE.** The daily run does not re-derive
state from the mailbox; it reads `data/*.jsonl` and writes changes **immediately**:

| finding | write |
|---|---|
| a **reply** | the touch's `outcome` + `responded_on` (`data/touches.jsonl`, ADR-031 B3), AND the message into `data/messages.jsonl` (`direction: inbound`, with `source`) |
| a **new person** | a `people.jsonl` entry with `id`, structured `email`/`linkedin`, and the touch's `person_id` pointing at it |
| a **meeting booked** | advance `stage`, add it to This Week |
| **the candidate reports sending** | the touch AND the draft body moved into `data/messages.jsonl` (`direction: outbound`) |

**Never leave a change for the missed-reply check to find.** A reply once sat unrecorded for 11 days
while the knowledge was already in the repo, written in one place and not the other.

**⭐ READ THE WHOLE THREAD, BOTH DIRECTIONS — the candidate may have ALREADY REPLIED (added 2026-08-05, per
the candidate: "enhance the daily process to also look at additional items in an email thread,
responses I may have already made").** An inbound reply is not automatically an open loop. Before
you treat one as needing a response, **fetch the full thread and look for a message the candidate
sent AFTER the inbound** — search the candidate's sent mail in that thread (`from:<candidate's address>` on the same
subject, or `in:sent`/`in:anywhere`). Two outcomes:
- **They already replied** → record BOTH directions into `data/messages.jsonl` (the inbound AND their
  reply, each with its `source` uid), set the touch to reflect the latest state, and **do
  NOT queue a needs-response or spawn a drafter** — the loop is closed. Note "candidate already
  replied" in the run summary so the candidate knows it was seen, not missed.
- **The last word is theirs** → proceed to §7b (queue + draft).
Without this check, a scan that sees only the inbound drafts a response to a thread the candidate already
closed.

**⭐ WHAT IS RECORDED IS WHAT HAPPENED: sent text with its source, a reply from the open thread, an ask that names its trigger (jobsearch 0.96.0, dev 1114, 1119, 1123).**
- **Record an outbound email WITH its source and its text.** When the thread shows the candidate's own reply, or the outbox found it in Sent, record it as
  `record.py answered <inbound message id> --on <date> --via email-reply --source <the SENT message's mail tag, e.g. gmail:<account>:<uid>> --body-file <file holding its text>`
  (and `record.py touched ... --medium email-cold|email-reply ... --source <tag> --body-file <file>` for a touch). `--body-file` needs `--source`: a body with no
  provenance cannot be re-checked against the mailbox. The id comes from the source, so a second reply the same day (another `--source`) is a second row and a
  later reply in an already-answered thread is recorded, never swallowed. Without the two flags the row is a placeholder (`record.py answered`, no body): say in
  the summary that the body was not captured, and never present a placeholder as the message.
- **A reply ask carries its trigger.** An ask a run raises by hand because someone replied is created with `trigger_kind reply` and `trigger_ref <the inbound
  message's id>` (`record.py create <id> '<json>' --file asks`, the two fields in the JSON). The `record.py answered` that records the outbound then resolves it in the
  same locked write, with a note naming the sent message's source. An ask with no trigger is never matched: it stays open until someone resolves it.
- **Open a LinkedIn thread BEFORE recording a reply from it.** The inbox shows a preview. Open the thread (in `linkedin-runner`'s lane, read-only) and record the
  message you read there with `record.py received ... --read-depth thread`; pass `--read-depth preview` only when you could not open it. A preview row still counts as
  an inbound reply, and the dashboard says "preview only". **A preview is completed, never silently replaced:** when `received --read-depth thread` finds stored preview
  rows with the same source, person and date it appends NOTHING and prints each candidate with two commands. Run `--upgrades <message id>` when it is the SAME
  message (the one in-place change a message row ever takes: its body and `read_depth`, refused unless the new text contains the preview's), or `--distinct` when it is
  another message in that thread. Never guess which.
- **A held message is not a finding.** `watch.py` queues no possible-reply finding for a message `messages.jsonl` already holds (any mail tag word for the same
  account and uid), and `inbox.py` prints `N reply finding(s) already in messages.jsonl (acked)`: say that count as printed, do not re-draft those.

**c. HUMAN/MEETING PASS — delegate to `inbox-scan`.** (Under a claude.ai connector this dispatch is the
fetch above, and it runs ahead of pass a.) New recruiter/human inbound, thread replies,
and — swept FIRST per the hard rule — meeting artifacts. **It is NOT trusted for the digests**
(pass a owns those); brief it so it neither re-reports nor skips them.

**d. ⭐ ONCE A WEEK, WAS A REPLY MISSED? (jobsearch 0.105.0; the retired weekly review did this.)** Ask the clock, then do what it says:

```bash
~/.claude/jobsearch/run reconcile.py --audit-due      # one line, from the journal: AUDIT DUE yes or no
~/.claude/jobsearch/run reconcile.py --all            # ONLY when it says yes: what is stored against what the mailboxes hold. A read
```

`data/*.jsonl` is the system of record and the mailbox is the system of truth: passes a to c are how state is kept, and this is only the
check on them. **Anything it finds is a PROCESS FAILURE, not a routine result:** record the reply now, treat it as §7b says, and name it in the
summary as missed, with the day it arrived. A mailbox it could not read stays due, and the next run tries again.

## 4. LINKEDIN — delegate to `linkedin-runner`

**⭐ ASK THE MESSAGE CADENCE BEFORE DISPATCHING (dev #292):**

```bash
~/.claude/jobsearch/run cadence.py --may linkedin-messages --run <id>
```

A LinkedIn pass is unattended browser work, and `cadence.messages.linkedin` says whether a SCHEDULED run does it at all (default on; `off` is kept from a 0.96 setting that
refused automated LinkedIn access) — **exit non-zero means scheduled runs do not read LinkedIn; skip the dispatch, print the line it printed (`LINKEDIN MESSAGES NOT READ:
off-by-setting ...`) in the summary, and do not improvise a lighter-weight substitute.** An attended run is always allowed. Nothing is journaled by this call; the line in the
summary is the record.

**⭐⭐ THE MESSAGE CHECK COMES FIRST, BY SCRIPT, IN THE SESSION (jobsearch 0.97.0, decision 1; design 3.10).** LinkedIn messages are read on every surface a run can reach, and the check is a verb, not an
agent's judgement. Once `cadence.py --may linkedin-messages` exits 0 (an attended run always may; `--attended` goes with the call):

1. **Pick the browser by the rungs** (`route.py --next --step linkedin-surface --run <id>`; `browser_fallback/rungs`): `NEXT browser` or `NEXT not-checked`. The browser is jobsearch-browser and only an agent holds it, so the message check below is the one a `linkedin-runner` dispatch makes, and this session runs the verb on the text that agent hands back. With no browser (`whoami.py --can browser` exits 1), pass `--no-browser` below: the row records `ext: tools-absent` and the notification-email fallback speaks.
2. Take the messaging page's text from the dispatch (`https://www.linkedin.com/messaging/`, read by text), write it to a scratch file
   and run:
   ```bash
   ~/.claude/jobsearch/run linkedin_sweep.py inbox --run <id> --page-file <scratch file>
   ```
   If the read tool itself failed, pass `--tool-error "<its error>"` instead of `--page-file`; with no browser at all, `--no-browser`. Never edit, summarise or retype the page text.
3. **The verb writes the one `pass linkedin scope: messages` row; you write nothing.** Exit 0: it printed one `THREAD <key> from="<name>" at=<date> new` line per thread with a new inbound line, then `MESSAGES
   threads_new=<n> read=yes`. Exit 2: it printed ONE `LINKEDIN MESSAGES NOT READ: <reason> ...` line (reasons: `no-text`, `linkedin-warning`, `signed-out`, `tool-error`, `no-browser`); say it as
   printed in the summary, with its mailbox tail ("N LinkedIn notification emails since then name: ...", "... none matched a known pattern" or "no LinkedIn notification email arrived ..."), which is evidence of
   who may have written and never proof that nobody did. A `linkedin-warning` ends this run's LinkedIn work (no other LinkedIn page). Exit 3: the call was unusable, nothing was written: fix the call.
4. **Dispatch `linkedin-runner` only when the verb named at least one thread, for at most 10 of them, and name them in its brief** (the runner reads those threads and no other, and stores them through the
   existing reply-pass write below). A check that named none dispatches nothing for messages.

**⭐⭐ THE ROW IS WRITTEN TWICE, AND ONLY THE SECOND COUNTS (design-script-first.md §2 item 2,
dev #483 / public #110 part 2).** A permitted pass is not journaled by the gate check above —
only a refusal is. So, once `cadence.py --may linkedin-messages` exits 0:

1. **Write `dispatched` in the same breath as the dispatch itself** — the call immediately
   before invoking `linkedin-runner`, never batched with anything else:
   ```bash
   ~/.claude/jobsearch/run journal.py --run <id> --pass linkedin --phase dispatched
   ```
2. **After `linkedin-runner` hands back**, translate its own per-surface REACHED / UNREACHABLE /
   NOT-ATTEMPTED report (the `SURFACE` lines of its SWEEP block, `linkedin-runner.md` §"What you
   hand back"; `connections` is a token like the rest) directly into the `returned`
   row — the SAME tokens, not a summary of them:
   ```bash
   ~/.claude/jobsearch/run journal.py --run <id> --pass linkedin --phase returned \
       --reached <tokens reported REACHED> --unreachable <tokens reported UNREACHABLE> \
       --not-attempted <tokens reported NOT-ATTEMPTED> \
       --jobsearch reached
   ```
   **`--jobsearch` is the runner's own report on its JOB SEARCH capability, and it is always
   passed (dev #692 / public #140, R4): `reached`, `unreachable` or `not-attempted`, exactly as
   the runner reported it.** It is a separate token from the five reply surfaces, so
   a pass that only searched jobs never spends the day's quota. `reached` means the pass owes a
   `ROLES v1` block (below); `unreachable` and `not-attempted` owe none. `journal.py --end` gaps a
   `reached` pass that has no accepted block, and the run summary prints `ROLES NOT ACCOUNTED`.
   **The quota only counts a `returned` row with at least one REACHED token** — a hand-back
   where every one of its tokens came back UNREACHABLE or NOT-ATTEMPTED still gets a
   `returned` row (it read *something*, even if nothing landed), it simply carries an empty
   `--reached` and does not consume the day's budget. A pass that never returns at all (the
   agent crashed mid-run, or ended before its own §"What you hand back" step) is a *crashed
   pass*, never papered over with a hand-written `returned` row — `journal.py
   --passes` names it on its own line (`cadence.py --may linkedin-messages` does not).

**⭐⭐ EVERY ROLE A PASS SEES IS ACCOUNTED FOR, BY SCRIPT (dev #692 / public #140, dev #489 /
public #102).** The JOB SEARCH result is a `ROLES v1` block in the runner's hand-back file, never a
prose count. Right after `linkedin_sweep.py record` below, and once per returned pass:

**Check it first, then accept it (dev #707 / public #151).** `--check` parses the hand-back with the
same code, prints every faulty line with its line number and the rule it broke, then a `verdict:`
line, and writes nothing:

```bash
~/.claude/jobsearch/run deferred.py --add-roles <the hand-back file's path> --run <id> --surface linkedin-jobsearch --check
~/.claude/jobsearch/run deferred.py --add-roles <the hand-back file's path> --run <id> --surface linkedin-jobsearch
```

Every `ROLE` line ends as **captured** (the runner already wrote the record; its opp id is printed
with a `SCREEN` line), **known** (already in the pipeline, active or passed), **carried** (one
`capture-role` queue item per role, `ref` the canonical URL), or a **per-role gap**. The exit code
says which of three things happened, on `--check` and on the real call alike: **0** clean; **4**
accepted with line faults (every valid role was recorded, and each faulty line, or a `SEEN` count
that disagrees with the lines, is a `partial-results` gap of its own: a line fault never discards
a valid role); **3** refused whole, only for a structural fault (no block, two blocks, a bad
header, a `run=` or `surface=` that is not this call's, no `END` line): nothing was written but one
`partial-results` gap. On 3 or 4 the raw hand-back is kept at
`<profile root>/.jobsearch/handbacks/roles-<run>-<surface>.md` and the output names it; the defect
in the hand-back is reported, never patched by hand. The drain (§4b) takes the carried roles: a sighting
of a known role is linked, the roles the plan admits are captured, read, screened and researched in this
run, and every role not admitted is counted `WAITING FOR INTAKE`, so the run cannot end on "N seen, top
few captured".

**One requisition listed once per city is ONE decision (dev #728 / public #158, jobsearch 0.70.0).**
Several `ROLE` lines with the same company and title under different URLs are one role: the first is
the item (or the row it already has), and each other is a **sibling listing**, printed
`SIBLING <url> (<place>) -> <item id>` (joined to the queued item) or `KNOWN <id> (company + title,
active|passed) +listing <place>` (a sighting carrying that place, added to the row, passed rows
included). Count them from the `ROLES RECORDED` line (`N sibling listing(s) linked`); never create a
row per city. `POSSIBLE SIBLING <url> ~ <id>` is a near miss (the titles match once a trailing place
is dropped): it is NEVER merged, only worth a look. `POSSIBLE REPEAT <url> ~ <id> (<why>)` is a role that looks like one
already passed on, applied to or being pursued, also under another name of the employer: it is queued as usual, listed apart
under "Possible repeats", and never counted as new. Only the candidate says which it is. **`NEARER LISTING of passed <id>: <place>
(<state>)`** means this listing is closer than anywhere the PASSED role was listed, so it is NOT
linked and its item stays claimable: read it as a fresh decision (`record.py create … --force`
records the pair as different). A role is screened at its most favourable listed place. A
pre-0.70.0 duplicate row screens `DUPLICATE of <id> …; fold with record.py link-sibling <dup> --into
<id>`: fold it by hand, and undo a false merge with `record.py unlink-sibling <id> --url <the
listing's URL> --to <the row it belongs to>` (nothing is deleted either way). For a possible repeat, "same role" is
`record.py link-sibling <new> --into <earlier>` and "not a repeat" is `record.py unlink-sibling <new> --to <earlier>`, with no `--url`.

**The window is the plan's, never yours (dev #489 / public #102, R5; jobsearch 0.94.0).** A search's window is `daily f_TPR=r86400` ("Past 24 hours") or `wide f_TPR=r604800` ("Past week"), one rule, from the stored query plan, and the
search's own plan prints it (§"THE LINKEDIN JOB SEARCH IS ITS OWN RUN" below). **No profile's worklist prints a `JOBSEARCH window=` line any more** (jobsearch 0.94.0, dev 1065): a
profile with no 0.94.0 pin prints `JOBSEARCH off source=linkedin-jobsearch reason=migration-pending` and its reply pass searches nothing until the migration has run. Paste the worklist with the rest, the `JOBSEARCH` line as printed.
LinkedIn's two UI buckets are the only windows; nothing is computed. The `wide re-scan due since <date>, not run (<reason>)` line is retired: a
scheduled run could never satisfy it, and `linkedin job search: NOT RUN (<reason>; last <date>)` says what happened instead. The summary
lines come from `run_summary.py`, not from you: `sourcing (daily)`, `wide re-scan: N re-surfaced`, `ROLES NOT ACCOUNTED`.

**⭐⭐ THE RESPONSE SWEEP IS DRIVEN BY THE OUTREACH STATE, NOT BY UI SURFACES (2026-08-04, per the
candidate: "if our process has me sending messages & connection requests, it should be checking
linkedin messages").** The old instruction said "reply check on open outreach + message inbox,"
and a hiring-line response from a 3rd-degree contact sat unseen because it did not live
in either place — a 3rd-degree recipient can REPLY TO AN INVITATION WITHOUT ACCEPTING IT, and
that response lands on the invitations/message-requests surfaces the sweep never opened.
**Mail is one partial source, never the backstop (LI4, dev 1065).** A mailbox may receive some LinkedIn mail (seen in one: invitations,
message notices, InMail replies, job alerts, application-viewed notices) and never all of it: it depends on each member's LinkedIn email
settings and on which address LinkedIn has. A notice is positive evidence to act on, and no notice proves nothing (one profile saw zero in 2
days despite two known acceptances, 2026-08-04), so the browser pass is what looks. Silence is concluded by `linkedin_sweep.py record` alone.

**⭐⭐ THE WORKLIST GOES IN AND THE VERDICT COMES OUT, BOTH BY SCRIPT (dev #484 / public #109, dev
#488 / public #105).** The check-list is built from the data by a script, not by the runner:

```bash
~/.claude/jobsearch/run linkedin_sweep.py worklist --run <id>
```

**Paste its block, verbatim, into the `linkedin-runner` dispatch prompt: the runner's reply sweep
works ONLY from that list and never explores.** It holds one `WATCH` line per open touch (every
`data/touches.jsonl` row with medium `linkedin-*` and `outcome` in `awaiting`/`accepted`), the four
list surfaces to read and how far back to read each, and a `THREAD` line only where a thread URL is
on record. **A routine pass never visits a profile:** the old profile → Message walk is retired,
because acceptance is read POSITIVELY from the recency-sorted Connections list, never inferred from
absence on a truncated list. The runner writes its result as a SWEEP block in its hand-back file
(`linkedin-runner.md` §"What you hand back"). **After it returns, the verdict is a script too:**

**Check it first (dev #812 / public #169).** `--check` runs the same judgement, writes nothing, and
ends with one `verdict:` line; then record it:

```bash
~/.claude/jobsearch/run linkedin_sweep.py record --run <id> --file <the hand-back file's path> --check
~/.claude/jobsearch/run linkedin_sweep.py record --run <id> --file <the hand-back file's path>
```

`record` takes no pane flag (jobsearch 0.103.0: the pane is retired).

Its printed lines are the verdict, and they are the ONLY source for what you write below:
`ACCEPTED` / `REPLIED` (act on them), `NO CHANGE` (silence, concluded only for a person every list
covered; it also journals the look as a probe, so a later brief cites it instead of dispatching
again), and **`!! INCOMPLETE COVERAGE` (a list showed part of what it holds; the person is NOT
concluded, a `partial-results` gap is filed, and "still pending" is never written by you).**

| exit | what happened | what you do |
|---|---|---|
| **0** | every person concluded | nothing |
| **3** | some person not concluded; the pass still counts and the owed row is closed | report the `!! INCOMPLETE COVERAGE` lines |
| **5** | **RECORDED WITH LINE FAULTS**: every readable line was journaled and the owed pass is CLOSED; each faulty line is a gap of its own and the raw hand-back is kept (the output's first line says where) | **do not re-dispatch the runner.** Report the faulty lines and the people left unconcluded (`NOT CONCLUDED`); never patch the hand-back by hand |
| **2** | a structural refusal (no block, two blocks, a header that does not parse, a `run=` that is not this call's, no END line) or an unreadable file; no sighting was journaled, the raw hand-back is kept (if it was readable) and the pass stays owed | report the refusal; the runner is re-dispatched only by the next scheduled pass |
| **4** | the pass failed (a reserved first line, or no list surface reached, with or without line faults) and the owed item is queued | report it; the raw hand-back is kept when a block was present |

**`record` closes the owed LinkedIn pass row only when at least one list surface was REACHED.** Job
search and notifications are not measured by it and do not gate closure; report them as before. A
refused record is not a reached pass. **Read `PARTIAL`:** `run_summary.py` prints the result as the `linkedin sweep:` line
(`complete`, `PARTIAL (line faults: …)` or `REFUSED`; an older pass's pane note still prints), and the headline names `PARTIAL: linkedin`;
quote that line rather than a count of your own. A line `record` drops is a defect in the hand-back
to report, never to patch by hand.

**The one-off degree check** (owner decision 2026-10-03): before drafting a message that is NOT a
first connection note to a person with no LinkedIn contact on record, dispatch the runner with
`linkedin_sweep.py worklist --run <id> --one-off contact:<id>` (it holds that person's profile URL
and nothing else), then `linkedin_sweep.py record --run <id> --one-off contact:<id> --file <path>`.
Its visit is journaled; a failed or garbled hand-back is reported to the owner and **never queues
the daily pass**. A first connection note needs no one-off.

**The sweep covers, in order:**
1. **INBOX FIRST**: the **Focused AND Other inbox tabs**, then **message requests**, then
   **Connections** (newest first), and **Sent invitations LAST — it truncates.** Measured at
   10 of 20 (08/02) and 10 of 25 (08/04): it caps near ten while the pending list grows, so the
   share it hides widens with every send. **Absence from Sent Invitations proves nothing.** A
   hiring-line reply was invisible there on 08/04 while sitting plainly in the inbox. An invitation REPLY without an accept is a first-class response — it is how a senior
   3rd-degree contact answers without connecting.
2. The notification bell (reported, not measured by `record`).
3. Anything `record` reports goes into the run's incremental write (`outcome`, `responded_on`,
   `messages.jsonl` with the verbatim text) — not just the summary.

**⭐ The sourcing step is conditional on the active search plan's `outcomes` (ADR-031 B4, design
§13).** Read `plans.jsonl` once at the top of the run: job search runs when the active `search`
plan's `outcomes` includes `role` or `contract`, and is **skipped — say so in the summary** —
when it names only `access` (a run working the network toward introductions, with no role search
live). Mailbox and LinkedIn reply sweeps above run regardless: a reply from a person is the
network working, whichever outcome the plan serves.

Job search since the last successful run (remote AND on-site/hybrid within the commute anchor —
the JOB SEARCH capability covers both), contact-path lookup for any new appealing role.
**Screen every candidate role's location with `~/.claude/jobsearch/run geo_screen.py
"<location>"` before deciding it is out of scope — §3a's rule applies here too: only its own
`out:` line dismisses a role, never a from-memory read of the metro.**

**If it reports BROWSER UNAVAILABLE or NOT SIGNED IN**, flag it at the top of the summary, tell the candidate to run **`/jobsearch:linkedin`** (a lapsed session is the commonest cause and they must sign in directly), **and QUEUE the work:**

<!-- pass-branch:begin -->
`linkedin_sweep.py record` queues the owed pass itself when the pass failed (no row while one is pending): queue nothing by hand.
<!-- pass-branch:end -->

The text is built by the script and a pass already owed adds **no second row** (dev #481 / public
#112): never write the queue text yourself, and expect the runner's own failure step to have queued
the same item already — adding it again is harmless by construction. `record` queues it too when it
reads a failed hand-back, and closes it once a pass reaches a list.

**Do not skip the queue step.** That flag used to be prose in a run summary and nothing else — no
later run recovered the work, and a skipped pass looked identical to one that found nothing.
Degrading gracefully was never the problem; forgetting was. **Expect this to fire rarely** — if it
fires repeatedly, read the reason the runner recorded before assuming a new fault: the journal gap carries it. `NOT READY` names it in words (not signed in, signed out of LinkedIn, Node missing, the runtime not installed): a lapsed sign-in is fixed by `/jobsearch:browser-signin`, and no step of the run signs in, wakes or relaunches anything on the person's behalf.

**⭐⭐ THE LINKEDIN JOB SEARCH IS ITS OWN RUN, STARTED AFTER THE REPLY PASS HAS RETURNED (jobsearch 0.94.0; dev 1055, 1064, 1065; design-role-first.md 8.1, 19.5, 19.6).**
On a profile with the 0.94.0 pin the reply pass above searches nothing: its worklist's `JOBSEARCH` line reads `JOBSEARCH off
source=linkedin-jobsearch reason=own-dispatch`, and the runner says `JOB SEARCH: not in this pass (its own dispatch)`. The search is dispatched
by you, once, **after `linkedin-runner` has handed back the reply pass** (never beside it), and only in a run whose
§4 gate exited 0 (`cadence.py --may linkedin`, the board's own schedule): a run that gate refused opens no LinkedIn page of any kind, the search included. A profile with no
0.94.0 pin has no LinkedIn job search at all until its migration has run (its worklist's line reads `JOBSEARCH off source=linkedin-jobsearch reason=migration-pending`, and the runner says
`JOB SEARCH: not run (waiting on the 0.94.0 migration)`), and the call below answers `no-pin`: say so and go on. Start it as a `search` run of its own, so a reply pass cannot mask it:

```bash
~/.claude/jobsearch/run journal.py --start search
~/.claude/jobsearch/run linkedin_sweep.py search-plan --scheduled --browser <yes|no> --run <the id journal.py --start search printed>
```

- `--browser` is your own declaration, as the drain's `--render-route` is: `yes` when `whoami.py --can browser` exits 0; `no` otherwise.
- **Exit 3 is a refusal, and a complete answer.** The first line reads `SEARCH-PLAN REFUSED reason=<word>: <sentence>` and nothing was written (a `no-browser`
  leaves the note the summary reads). The reasons: `no-pin`, `off`, `linkedin-warning` (a warning stands and the scheduled search is off until the owner turns it
  on, or LinkedIn warned during this very run), `skipped`, `not-due` (it runs on the `linkedin-jobsearch` entry of `cadence.boards`: due when one of its days has passed since the newest search that REACHED LinkedIn, compared as a calendar date in the profile's timezone; the line reads
  `SEARCH-PLAN REFUSED reason=not-due: linkedin: not due until <weekday date> (last searched <label>)`, and `off` or no entry reads the same way), `stopped` (three scheduled
  searches in a row came back unreachable), `no-browser`, `no-titles`. None is a failure: do not retry it, queue it or work around it, dispatch nothing, and end
  that run with `~/.claude/jobsearch/run journal.py --run <the search run's id> --end`. The summary says it in its own line, `linkedin job search: NOT RUN
  (<reason>; last <date>)`, which comes from `run_summary.py`, never from you.
- **Exit 0: dispatch `linkedin-runner` once,** in the foreground and waited for, with a brief that carries the SEARCH run's id, `pass: search`, `search:
  scheduled`, `attended: no`, the profile root and the plan block exactly as printed (`--- SEARCH PLAN v1` to `--- END SEARCH PLAN ---`). The call has already
  written the dispatch row; the runner closes it, and a dispatch that never returned is a crashed pass the journal names. **Never write its `returned` row by hand.**
- **After it hands back,** its first line says what happened. A line beginning `STOP LINKEDIN WARNING` (or a `STOP NO-PAGE` line) goes FIRST in the summary and the
  inbox post, as printed (the warning line that follows it in later sessions names its reason, `(<kind>, reason=<word>)`, and says in a sentence when the page may be a layout change: give it as printed), and **this run then opens no further LinkedIn page**: no second `linkedin-runner` dispatch, no `jd-reader` read of a LinkedIn role (`route.py`
  answers `NEXT held ... REASON linkedin-warning`: hold the role, record nothing for it), no one-off degree check. In every case, check and accept its ROLES block
  as the reply pass's is. **A line beginning `STOP LINKEDIN UNREAD pages=3` (jobsearch 0.95.4, dev 1103) is NOT a warning:** say it as printed in the summary;
  it ended the SEARCH run's LinkedIn work (dispatch no second `linkedin-runner`), the scheduled search stays on and nothing needs turning back on. The count
  is kept per journal run: this daily run's own LinkedIn reads (the reply pass, the drain's postings) keep their own count of three, and `route.py` answers
  `NEXT held ... REASON linkedin-unread` only for a run whose own count ended. Check and accept the block
  (`deferred.py --add-roles <hand-back file> --run <the search run's id> --surface linkedin-jobsearch --check`, then the same call without
  `--check`, the same exit codes), let the drain (§4b) take the roles it carries, and end the search run with `journal.py --run <the search run's id> --end`.
- **A failed or "removed" LinkedIn job view is recorded as the page check says (jobsearch 0.103.0).** The search-panel retry (`RETRY PANEL`, 0.96.0) is retired with the panel module: a job view that cannot be read is `PAGE UNREAD` and a removed one is `PAGE REMOVED`, and `jd-reader` records exactly the call the line prints. The guest fetch stays closed to such a role.
- The person's own command, `/jobsearch:search linkedin attended`, is the attended form: the summary's due line names it when scheduled searching cannot read
  or has stopped, and a warning's line says how to turn scheduled searching back on. Never run either from here.

**COMPANY FEEDS: EVERY DAY, IN EVERY SETTING, BEFORE THE BOARD PASS (dev #751; jobsearch 0.72.0).**
A tracked company whose own URLs name a Greenhouse, Lever, Ashby or Workday board carries `companies[].ats`, and
its public job list is read by a script, not a browser turn:

**Its deadline is `sourcing.feeds.deadline_s` in `config.json` (60..1800; absent means 240).** Read it, then:

- **240 or less:** run it in the foreground, with a Bash timeout of 300000 ms:
  ```bash
  ~/.claude/jobsearch/run feed_poll.py --run <id>
  ```
- **Above 240** (a foreground Bash call is killed at 300 s): write the dispatch first, then start the same
  call with `run_in_background` and wait for its exit before the board pass. A poll that never journals is
  then reported `not-polled`, never as the previous run's numbers:
  ```bash
  ~/.claude/jobsearch/run journal.py --run <id> --pass feeds --phase dispatched
  ~/.claude/jobsearch/run feed_poll.py --run <id>
  ```

It makes one read-only GET per slugged company (never a POST, 1 s apart per host, no credentials,
`If-None-Match`; a Workday company is read from the sitemap its robots.txt advertises, then ONLY its new job
pages, under ADR-037's five conditions, and never the `/wday/cxs/` endpoint), keeps the postings that match a configured `targets.titles`, and resolves each through
the SAME per-role code `--add-roles` uses: a posting already in the pipeline is known and writes nothing,
a new one becomes one `capture-role` item carrying its channel, which the drain (§4b) captures, reads and
screens exactly as it does a board role.
It costs no tokens and reads no mail. **It has an internal deadline** (`sourcing.feeds.deadline_s`, read above;
Workday job pages stop `feed_poll.WORKDAY_RESERVE_S` short of it, so the
bookkeeping after the network finishes inside it), and it asks the companies least recently ATTEMPTED first (a company that was reached but never covers no longer heads the order every run; 0.84.0), so a stalled network ends in a written `feeds` event, not a
killed process.
Run it in the read phase, unlocked: its own `record.py` calls take the lock they need.

- **Exit 0** every feed covered. **Exit 4** at least one NOT COVERED: the line `FEED NOT COVERED <company>
  <vendor>:<slug> <code>` names it and the summary's `feeds:` line counts it. A feed that did not return
  the documented list is **never read as "0 roles"**: nothing was captured from it, its page was not
  stamped reviewed, and `channels_due.py` lists that page for the browser (DUE NOW on a day its sweep is
  open, else WAITING FOR ITS SWEEP DAY with the date it opens) so the board sweep covers it on its day. A HOST-level failure (`egress-blocked`, `tls-untrusted`, `unreachable`, `budget-exhausted`:
  this machine cannot reach the vendor, or the poll ran out of time) does NOT make every page due daily:
  those companies keep their normal cadence, and ONE `jobsearch:feeds:host:<host>` gap says why.
- **Exit 3** `FEEDS NOT RUN: no readable title keys`: `targets.titles` is empty or its keys cannot be
  read. Say so; capturing every opening at every company is not a safe default.
- **A page the feed covered today is not in the board worklist** (`channels_due.py` prints it under COVERED
  BY FEED). A company with no slug stays browser-routed, and so does a Workday site that is not covered
  (`FEED NOT COVERED ... robots-unavailable | sitemap-capped | blocked | locale-mismatch ...`: the page is
  due for the browser on its sweep day). A covered Workday site reads "covered (sitemap window; completeness assumed)" in
  `--status`: the sitemap is a window, and that it lists every open job is not shown. `feed_poll.py --status`
  lists the slugs, each company's last outcome, any `ATS AMBIGUOUS` the candidate must settle with
  `record.py ats`, and every unlinked company-site channel.
- **Quote the `feeds:` line** from `run_summary.py` in the summary (§13).

**POSTING CHECK, STEP A: EVERY RUN, IN EVERY SETTING, RIGHT AFTER THE FEED POLL (dev #776, public #166).**
A role the candidate is deciding on or pursuing must still be open on the employer's own posting. This is
the zero-token half of the re-check, as its own Bash call with its own timeout (never sharing the feed
poll's):

```bash
~/.claude/jobsearch/run posting_check.py --run <id>      # run it with a Bash timeout of 300000 ms
```

It reads the watch list (a `pursue` role not passed or expired, and a `ready` role waiting for the
candidate's decision), takes the feed signal first (no network), then one robots-checked GET per
role still due, at most once a day per role. Each outcome goes through `record.py posting`, the one
writer of a role's `employer_posting` field. It never declares a role dead alone: a fetch can confirm a
posting live and can never establish that one is gone. Whatever it cannot settle stays due and is queued
as a `posting-check` item for Step B.

- **Its first line leads `examined N of W in watch list`.** Quote the line in the summary (§13). If
  `W` is 0 while the pipeline holds `pursue` roles, the script says so loudly: report that as a fault,
  never as "nothing to check".
- **`POSTING CHECK NOT RUN -- <why>` (exit 3):** say so and carry on. A role not checked is shown to the
  candidate as `NOT CHECKED since <date>`, never as live.
- Run it in the read phase, unlocked: each `record.py posting` call takes the lock itself.

**EMPLOYER-FEED PROPOSALS: EVERY RUN, IN EVERY SETTING (jobsearch 0.78.0, dev #770).** Companies you track that
have no job-board feed yet are looked for in a session the candidate is present for, never here. This run only
keeps the one ask honest: it opens the single "proposals wait for you" ask when proposals are waiting, and resolves
it when none are left. It reads files only (no network, no model turn), so run it in the read phase, unlocked:

```bash
~/.claude/jobsearch/run ats_finder.py --reconcile-ask
```

Never add `--attended` or `--supersede` here: those belong to `/jobsearch:sourcing employers attended`. Exit 0
always for this call; a line it cannot vouch for reads `NOT CHECKED` or `LEFT OPEN`, never "nothing waiting".
**Quote its `finder:` line** in the summary (§13), beside the `feeds:` line.

**Board sweep (on each board's own schedule, `cadence.boards`; jobsearch 0.97.0, dev #770-4, owner ruling O4):** one call. Employer career pages (`company-site`) run on
the `company-pages` entry, each job board or aggregator on its own; a board is due when one of its days has passed since its last poll that reached it. Ask the script, never the
calendar and never `log.md` (`cadence.py schedule --list` shows every board, and a `NOT SCHEDULED` line for one nobody polls):
`~/.claude/jobsearch/run channels_due.py --board-decision --run <id>` (add `--attended` only on the
explicit attended form). **The non-LinkedIn sourcing pass runs only when it exits 0, as a loop of bounded batches
(jobsearch 0.84.0, dev #830 / public #180, below), never as one dispatch of the whole worklist** — only the due kind's
channels (`BOARD DISPATCH yes company`, `yes board`, or `yes company,board` says which), each reached by its
configured route. With `split` on for `company-pages`, the call offers each career page only on its own split day, so the
worklist is already today's share. Never choose channels by weekday yourself.
Never add a channel of the kind that is not due. The call has
already written the dispatch as a script row, one per due kind (dev #692 / public #140, R3), so do not
write it again; the missing-ROLES check keys on that row, never on a folded `dispatch` row. On exit 1 print
its `BOARD DISPATCH no ...` line in the summary and dispatch nothing: no board's schedule is due today, or no due channel has a route
this machine can run (the day stays open for a run that can). On exit 3 print its line, say so in the
summary, and dispatch nothing: a `cadence` or journal it cannot read is never
read as permission. When the sweeper
hands back, run
`~/.claude/jobsearch/run deferred.py --add-roles <hand-back file> --run <id> --surface board --batch <n> --check`
and then the same call without `--check`, the same gate, the same outcomes and the same exit codes
as the LinkedIn pass above; the sweeper no longer cross-checks the pipeline itself.

**The batch loop (dev #830 / public #180).** After `--board-decision` exits 0, the script plans the sweep and you
drive it one bounded batch at a time. Repeat:

```
~/.claude/jobsearch/run channels_due.py --board-batch --run <id>
  exit 0 -> a header ending `route=connector` is a CONNECTOR board: do "A connector batch" below, not this line;
            any other header: dispatch board-sweeper with exactly the ids on its `  batch:` line (n is on its `BOARD BATCH n of k` line);
            on hand-back run deferred.py --add-roles <file> --run <id> --surface board --batch <n> --check,
            then without --check
  exit 1 -> quote its BOARD BATCH line in the summary and stop
  exit 3 -> quote its line, say so in the summary, and stop
  any other exit, or no `BOARD BATCH` line -> quote the output, dispatch nothing, say so in the summary, and stop
```

**Never dispatch a batch the script did not print, never re-dispatch an id, never stop while it exits 0.** The script
owns each batch's size, the stop and the end: its batch cap is `cadence.board_batches_per_run` (each batch is one
agent) and its time budget is stated in UTC, so the loop cannot run on. The loop takes no run lock
(the sweeper has never taken one); it runs sequentially in this session. `run_summary.py` prints the
`BOARD BATCHES ...` and `OWNED BY ...` lines: quote them, never compose them. A loop you leave open is closed by
`journal.py --end` and reads PARTIAL, never complete. The unattended path only: `/jobsearch:search` still hands the
sweeper the `  worklist:` line in one dispatch.

**A connector batch (jobsearch 0.96.0, dev 784; ADR-046): `BOARD BATCH n of k route=connector`.** Indeed, Dice and ZipRecruiter are searched
through their official claude.ai connectors, one board alone per batch, inside this same loop: the same cap, the same time budget, the same
board schedule, and no change to the run's order (the replies block (§4a) comes first and a board only tells the search a role exists, ADR-046).
A connector call can be made only by a model, so this session checks it first and the agent only searches. Run, with the id on the `  batch:` line
and every `mcp__...` tool name this session holds after `--tools`:

```
~/.claude/jobsearch/run connector_sweep.py preflight --entry <id> --run <id> --tools <every mcp__ tool name this session holds>
  exit 0, `CONNECTOR <id> covered server=<s>` -> dispatch connector-sweeper once, with the entry id, the run id, the batch number and the tool name
            `mcp__<s>__search_jobs`; it hands back one `HANDBACK <path>` line, and you run deferred.py --add-roles <path> --run <id> --surface board
            --batch <n> --check, then without --check, as for any board
  exit 1, `CONNECTOR <id> NOT CHECKED reason=<code>` and its remedy
            Dice, ZipRecruiter: the preflight printed a ROLES block after the remedy (`CHANNEL <id> not-attempted reason=<code>`): save it VERBATIM to a file
            and submit it as this batch's hand-back with the same two deferred.py --add-roles calls. The journal then holds a not-attempted channel and a
            partial run, and the summary says `<id>: NOT CHECKED (<words>) · <remedy>` (run_summary.py prints it): quote it, and never write "0 roles" for
            a board that was not searched
            Indeed: it printed `FALLBACK browser · connector NOT CHECKED reason=<code> (<words>) · <remedy>` instead of a block: dispatch board-sweeper
            for the same batch, as for any browser board, and quote that line in the run summary (the batch's one stored block is the browser's, so the
            summary does not print the connector's reason itself)
            `connector-ambiguous` also printed one `connector_sweep.py bind --entry <id> --server <s>` line per server: the candidate chooses, you never do
```

An Indeed connector batch that comes back with no accepted ROLES block, or a block whose channel is `not-attempted`, is handed out AGAIN by the next
`--board-batch` as a browser batch in the same run (within the cap and the budget): the script decides that, never you. A batch board-sweeper already
swept as the fallback (`FALLBACK browser`) is never handed out again, and its `browser-unavailable` counts toward the browser stop. An install that lists `indeed` in
`sourcing.browser_always` (`route.py --browser-always indeed on`) gets its browser batch first. A connector batch neither counts toward nor resets the
loop's browser stop. Dice's and ZipRecruiter's roles enter the pipeline as any board role does (ROLES v1, `surface=board`): networking leads (§4a), and
a role found on a board gets a networking route first (a recruiter, a current employee, a side-door ask), never "apply cold".

**`channels_due.py` and `--board-decision` give one answer:** a channel waiting for its sweep day is listed
under WAITING FOR ITS SWEEP DAY, never DUE NOW. Do not re-add a retired channel.

## 4a. ⭐ REPLIES, THE RECRUITER BATCH AND CHAT PREP — people before boards (jobsearch 0.97.0, dev 1133 b and c)

**Every run answers the people who wrote, before it drains the boards.** The owner's rulings (network-first, as amended in 0.97.0):
relationships and coffee chats drive the search, and the boards feed company targets. So this block runs on **every profile and every run**, with
**no condition on the active plan**: §4's sourcing gate decides whether boards are swept, and never whether the network is worked. It runs after §3 and §4
have handed back, so it sees this run's replies, and **ahead of §4b's drain**, so a reply or a chat to prepare is never starved by a long board day.

**Drafts come from events, and from nothing else** (design-jobsearch-0.97.0.md 3.3): a person wrote, it is the recruiter batch's week, or a pursued role's plan has its next message due because of a draft trigger: a reply or a decline from the person, an
application completed, a find that supplies the contact for an applied role, or the application's message unanswered for five weekdays, which goes ONCE to another contact or to the
same person on the other channel (owner rulings 2026-12-08; the brief's `channel` line names the channel). A LinkedIn `ACCEPTED` line is recorded by `linkedin_sweep.py record` itself
and counts as an answer. A contract role is never applied for (first contact with an agency or client is not applying), so it drafts only on an answer or the
candidate's "draft it", never on an application, a find or the alternative path (owner ruling 2026-12-08). Any other silence, a send, the decision to pursue and a plan change never draft: the
plan still moves its path, `/jobsearch:status` says the role waits, and the run summary says once that a silence closed. The candidate's "draft it" drafts any next message at once
(`play_drafts.py --only`). There are no timed follow-ups, no first message to someone nobody asked about, and no weekly budget of reach-outs (all retired in 0.97.0).
Do not draft one because the pipeline looks thin, and do not draft for a line you were not handed: `dispatch_packet.py --drafts` accepts exactly three source
kinds and refuses every other. The candidate never chooses, adopts or confirms a plan: the plan's message is drafted for them, with the line that says why.

**Drafting is `outreach-drafter`'s, in ONE dispatch for the whole block**, carrying every source the brief names (at most ten replies, plus the month's recruiter
batch), never one dispatch per person. Every draft is saved IN FULL to `outreach/drafts.md` (§6 has the entry rules) for the candidate to send, with the
`**Source:**` line the brief gave it. **No setting withholds drafting** (0.97.0 retired the postures that could).

**1. Replies and the batch: one brief, gated on its exit code.**

```bash
~/.claude/jobsearch/run dispatch_packet.py --drafts
```

It builds the drafter's one brief from what this run's stores hold: every owed reply (a message from a person, no draft staged, the newest ten) and the month's recruiter
batch when it is due. **If it exits 1 (it prints nothing), nothing is owed: spawn no agent**, write nothing, and go on. A quiet run is the normal outcome and costs
no dispatch. On exit 0, spawn ONE `outreach-drafter` with the brief pasted into its prompt as printed (name the profile root when this session is not inside it).
For an email reply the brief already carries the `in-reply-to <account>:<uid>` the drafter writes on the draft's `**In-reply-to:**` line; a reply with no stored uid is
drafted but not stageable, and the brief says so. A reply that closes the thread (a rejection, a "not my search" with no pointer) gets no draft.

- **Every `NOT DRAFTED` line goes into the summary as printed.** It names the person and the one command that drafts the reply later, `/jobsearch:reply contact:<person id>`.
  Replies over the ten, and a reply with no stored message to answer, print this way, and so does a dispatch that failed or a surface with no agents.
- **Whatever the script printed on stderr goes into the summary as printed** (a recruiter week that was missed, a store that could not be read). Exit 2 is a refused
  line and exit 3 is `NOT CHECKED`: say so, and never read either as "nothing owed".
- **A reply is recorded before it is drafted:** §7b's record step stands, and the drafter is handed the stored message, never a thread it can only see on a page.
- **A staged reply holds the plan's next message to the same person, and the line says so (dev #1143, second review item 3).** While a reply draft to a person is staged and unsent, the
  plan's step for that person is not drafted and not offered: the `NOT DRAFTED` line reads `... waits on your reply draft to <name>. Send that reply and tell me, so I record it, or discard
  the draft by setting its Status to moot ...`, and a `play:` line handed in for that person is refused with that same sentence. Do not hand it in; say the line as printed. The wait ends when
  the reply is sent and recorded, when its entry's `**Status:**` reads `sent`, or when the person discards it (`**Status:** MOOT`): the next run drafts the step, and never drafts a
  reply the person discarded or sent a second time. A discarded reply also ends the wait for the message it answers (its `**Source:** inbound:<id>`): the person is no longer in
  MESSAGES FROM PEOPLE until they write again (coordinator ruling 2026-12-08).
- **A plan source is `SOURCE play:...`.** Its block carries the step, the person, what to say, the route, the trigger and the why line; the drafter copies the `**Source:**` and `**Trigger:**`
  values onto the entry. If the plan path could not be read, stderr says `NOT CHECKED: next messages (...)` and the replies and the batch are drafted as usual: put the line in the summary.
- **Always, after the drafter has handed back (and in a run where `--drafts` exited 1, because a plan that ended is told once):**

  ```bash
  ~/.claude/jobsearch/run play_drafts.py --record
  ```

  It writes the `play-draft` event of each entry that is in `outreach/drafts.md`, and one told-mark for each plan that ended with nothing more to draft, so the person reads each once.
  A source the dispatch left unstaged gets no event and is due again at the next run. The run summary prints the plan lines itself (`NEXT MESSAGES`, `NOT DRAFTED`, what ended); print nothing more of your own.

**2. The recruiter batch, recorded once a month.** The brief carries the batch only in its week (days 8 to 14 by default), and only once: a month that already holds its event
prints nothing. After the drafter has handed back, record what it drafted, and only in a run that built the batch:

```bash
~/.claude/jobsearch/run cadence.py recruiter-batch          # the state: batch, done, missed or early, and who
~/.claude/jobsearch/run recruiter_batch.py --drafted <channel id>,<channel id>
```

`--drafted` names the recruiter channel ids the drafter actually drafted (the brief's `channel:<id>` lines), never a guess. In the batch week with **nobody past the gap**,
record the empty batch with `recruiter_batch.py` and no ids, so the month does not read as missed. `done` and `early` need nothing. **`missed` is loud and never caught up by a
run:** the line `RECRUITER BATCH for <YYYY-MM> did not run ...` goes into the summary as printed, and `dispatch_packet.py --drafts --now` (then `recruiter_batch.py --now`) runs the batch
when the candidate asks for it. `recruiter_batch.py` refuses, writing nothing, a second event for a month, a batch that is not due, an id outside the batch, and a profile without
the 0.97.0 pin: print its line in the summary and go on.

**3. Chat prep.**

```bash
~/.claude/jobsearch/run conversations.py
```

Every `⛔ PREP OWED` row runs `call-prep` (§8 explains the rows). A chat the candidate has not recorded as held is LISTED for
them in the summary and **never written by the run**: only the candidate says that a chat was held.

**4. Affiliations, asked once (jobsearch 0.91.0, owner O6).**

```bash
~/.claude/jobsearch/run record.py affiliations
```

It prints the derived state: `AFFILIATIONS listed`, `AFFILIATIONS none` (asked, none) or `AFFILIATIONS not-asked` (the key is
absent from `user.json`: a profile from before 0.91.0, or a question set aside). `listed` and `none` need nothing. **On
`not-asked`, an attended run (the explicit attended form only) asks the onboarding question once, in this block, and never
twice in one run:** *"Which schools, bootcamps, past employers and communities are you part of? List them in the order you
would lean on them."* Offer the past employers already in `presence/claims.md` for the candidate to confirm, trim or reorder,
and add nothing they did not confirm. Record their answer with `record.py affiliations '<json list>'` (or `--none` when
they say there are none); the onboarding skill's step 2b has the shape and the kinds. If they set it aside, write nothing: it
stays `not-asked`. **An unattended run never asks** (nobody is there to answer): it puts one summary line, `Affiliations: not
asked yet (the next attended run asks once)`, and writes nothing. `AFFILIATIONS unreadable` goes into the summary as printed
(`validate_data.py` names the fix); it is never read as "none". No step of this run looks anyone up from an affiliation.

**What stays the candidate's, always:** sending a message, sending a connection request, any LinkedIn people lookup, writing
chat notes and confirming that a chat was held. Also theirs, because each is a fact or a decision only they hold: the
introductions a chat offered (`record.py intro-offered`), a company's status and motivation (`record.py company-status`),
whether a suggestion becomes a row (`record.py confirm`), a proposal's content and status, and how they know a person
(`people.ties`). The one writer of a chat's `attendance` and `notes_ref` is `record.py attended`, which the candidate runs:
**no step of this run runs it**, and nothing infers that a chat was held from a calendar entry, which proves a booking and
not that anyone came. The block drafts and lists; it sends, requests and looks up nothing.

---

## 4b. THE DRAIN — capture, read, screen, research, close (jobsearch 0.82.0, dev #820 / public #175)

**⭐ A RUN FINISHES EVERY ROLE IT TAKES ON.** The owner's ruling, verbatim: *"a budget is the number of
roles it finds, not completing the process. it has to complete the process for roles it finds."* It stands for a role at a
company the candidate has targeted (`active-target`), where the budget is counted in COMPANIES: the plan admits up to ten
target companies, every waiting role of each admitted company together, and this run captures, reads, screens and researches
**every** role it admitted. A target company's role found and not admitted is counted `WAITING FOR INTAKE`, visibly, and a later
run takes it. **There is no company approval (jobsearch 0.97.0).** A role at any other company is judged on its card by the
candidate's own criteria: one that meets them waits for a read (`waiting`, read first, newest first); one that fails a clause
(title, pay or place), and every role at a company the candidate passed, is `passed-by-criteria`: recorded, never admitted, never
a failure, and named in the summary (`passed N (title T · pay P · place L · company C)`); one whose criteria could not be read
waits as `criteria not checked` for the candidate to decide, and a criterion the engine cannot read never passes a role.
**A role admitted and not finished is a PROCESS FAILURE: printed in the summary with its cause, never hidden, never "for next time".** Never stop a step
early to save time, never skip research for an admitted keep, and never admit more by hand.

**The order is the steps below, in this order, once the passes above have handed back.** It runs in the
read phase, unlocked: every script takes and releases the lock it needs itself.

**Declare the render route first (N13).** The plan needs to know whether the browsing agents can render a JD, and only the machine knows that:
- `--render-route yes` when `~/.claude/jobsearch/run whoami.py --can browser` exits 0 (Node 20+ is on the PATH, which jobsearch-browser needs; the browsing agents hold its tools, this session does not).
- `--render-route no` otherwise, and always for a remote-devices browser: that surface is not supported.
- With `no` the plan admits nothing (capacity 0), every find is counted `WAITING FOR INTAKE: N — no render
  route on this surface; run on the desktop`, and the capture, read, render, re-screen and research steps have nothing to do. Still
  link, plan and close.

**⭐ This session opens no page (jobsearch 0.103.0).** The browser belongs to the four browsing agents, each in its own lane; the main session renders nothing itself (the
readers and researchers do), and the posting check's Step B below dispatches it.

**If the scripts are older than these instructions (version skew).** When a drain verb below is refused as
unknown (an argparse usage error naming `capture-batch`, `read-batch`, `--drain-plan` or `--drain-close`),
the scripts are older than the instructions. File one gap and skip the drain:
`~/.claude/jobsearch/run journal.py --run <id> --gap jobsearch:drain --reason version-skew`, then
`~/.claude/jobsearch/run journal.py --run <id> --note "drain: version-skew, <the refused verb>"`, and say it in
the summary. **Never improvise the old per-role capture or read steps instead:** the roles stay counted, and
the update is the fix.

**1. Link the sightings of known roles (before intake).**

```bash
~/.claude/jobsearch/run record.py capture-batch --run <id> --link-only
```

Every open `capture-role` item that is a sighting of a role already in the pipeline is linked to it, and a
sibling listing folds. They are not new roles and never consume intake. **The same call RECORDS every sighting at a company
the candidate has not targeted** (a company that is not `active-target`, one a capture has just made included): it becomes an
ordinary role row, judged by the candidate's own criteria (above): it consumes no intake and needs no render route, so it is
recorded on every surface. No company is raised for a look and nothing waits on a company answer.

**2. Plan the intake.**

```bash
~/.claude/jobsearch/run lifecycle.py --drain-plan --run <id> --render-route yes
```

(`no` in place of `yes` per the declaration above.) It admits this run's roles in a fixed order (retries,
then roles the candidate read, a reserved share of new finds, then the legacy backlog) and journals the
plan. **Read three values from what it prints, and use them; never a number of your own:**
`fanout: N` (how many readers or researchers run at once), `fetch_calls: K` (the most `read-batch` calls
the fetch loop makes) and `solo: <ids>` (roles that each get a dispatch of their own). Quote the
`intake capped at K of N by measured time (...)` line and any `excluded N held by open run R` line in the
summary when it prints them. A second call for the same run prints `already planned` and writes nothing.

**3. Capture the admitted roles, in a loop.**

```bash
~/.claude/jobsearch/run record.py capture-batch --run <id> --admitted
```

Repeat the call until its last line reads `deadline-left 0` (at most three calls). Each admitted item becomes
a role (`CREATED <opp_id> from <item id>`), stamped with the card's facts as provisional and screened on
them; its siblings close. Exit 4 means an item was refused: it stays open with a gap, the drain's close names
it `capture-refused`, and the loop goes on. A deadline is not a fault; the next call continues.

**4. Read by script, in a loop.**

```bash
~/.claude/jobsearch/run record.py read-batch --run <id> --fetch
```

Repeat the call until its last line reads `deadline-left 0`, and at most `fetch_calls` times. It reads every
admitted posting a script can read (a remote posting that states its pay, from its JSON-LD), settles a
closed or dead posting to `gone` and a posting only the candidate can open to `your-read`, and re-screens
what it read. **Every `RESIDUE <opp_id> (render): <reason>` line, across all the calls, is the render
residue:** a page that needs a browser (`unparseable`, `insufficient`, `wrong-page`, `fetch-error`, `http-N`,
or `fetch-unreached` for one the calls did not reach). Nothing in the residue is dropped.

**5. Render the residue: `jd-reader`, every role's page in its own fresh tab.** Hand the `RESIDUE <opp_id> (render)` lines to
the render route, `jd-reader`, in chunks of at most 15 roles, and at most `fanout` dispatches at once. **Every `solo`
id gets a dispatch of its own.** Each dispatch is in the FOREGROUND and waited for, and each is written first, in the
call immediately before it, then closed when it hands back. **`--ids` takes the chunk's OPPORTUNITY ids, as the
`RESIDUE` lines print them**, never a capture item's `act-` id: the close reads these rows to tell a role the reader
was handed from one it never was (dev #837):

```bash
~/.claude/jobsearch/run journal.py --run <id> --pass reader --phase dispatched --ids <the chunk's opportunity ids, comma-separated>
~/.claude/jobsearch/run journal.py --run <id> --pass reader --phase returned --ids <the same ids>
```

The brief carries the run id, `attended: no`, the profile root and the chunk's opp ids, and nothing else: the
reader looks each role up, reads each role's page in its own fresh tab (opened for that page with `preview_start`, sized 1280 by 3200, closed
after the role; never one tab navigated role by role, jobsearch 0.94.0, N2 and N8), with a pane and tab check between roles, and records each with `record.py read-jd` or `read-failed`. A
posting only a person can open (a manual-candidate board, `manual-board`; no address, `no-url`; a sign-in
wall, `login-wall`) goes **to the candidate**: the reader records that outcome, and the role is listed under YOUR READ with its link and the
reason, for the candidate to read and record with `record.py read-jd <id> --via candidate`.

**6. Re-screen what lifecycle says needs it.** Run the fetch loop's call once more, until `deadline-left 0`:

```bash
~/.claude/jobsearch/run record.py read-batch --run <id> --fetch
```

The re-screen is lifecycle-driven: it re-screens every admitted role whose stage is `read` (read, with its
screen absent or stale under today's rules) and needs no fetch for them. A `RESIDUE` line now names a role
the readers did not finish: do not dispatch it again in this run; the close names its cause.

**7. Research only the roles screened `keep`.** For each role this run admitted (the plan's opp ids and the
`CREATED` ids of the capture loop), ask the research gate, which is
`deferred.research_screen_refusal` over the role's lifecycle stage:

```bash
~/.claude/jobsearch/run deferred.py --add-research <opp_id>
```

Exit 0 (`Queued …` or `= already pending …`) means the role is at `screened`: research it now. Exit 2
(`⛔ …`) is a refusal with its reason (not read, a provisional card screen, a `review:<rule>` that is the
owner's call, a `remove:<rule>`): it is not researched, and the reason goes in the summary. Dispatch
`opportunity-researcher` for the admitted keeps, at most `fanout` at once and every `solo` id alone, each
in the foreground and written the same way:

```bash
~/.claude/jobsearch/run journal.py --run <id> --pass research --phase dispatched --ids <the ids>
~/.claude/jobsearch/run journal.py --run <id> --pass research --phase returned --ids <the same ids>
```

Its brief carries the run id, `attended: no` and the profile root. Fold what it hands back as §5 says;
`deferred.py --settle` (§7) closes the queued item once the research is recorded.

**8. Close the drain, and print the result.**

```bash
~/.claude/jobsearch/run lifecycle.py --drain-close --run <id>
```

It compares every admitted role with the store and prints one line, `drain: A admitted · F finished (…) ·
L left (causes…) · W waiting (oldest D d)`, then one `LEFT <id>: <cause> — <meaning>` line per role left.
**Put the `drain:` line in the summary verbatim. Exit 3 means roles were left: that is a PROCESS FAILURE,
and every `LEFT` line goes in the summary as printed.** Never re-run a step to make the count come out
clean after the close, and never hand-write a cause: the next run admits a left role again as a retry, and a
role left by two runs in a row for a role-level cause (three for a run-level cause) is shown as `retry-stopped`; an environment cause such as `pane-hidden` never counts and goes to `held`.

**Retired by this release, and never run:** the old triage step (its script now prints only a version-skew
notice) with its bounded batch and its waiting bound, recording a failed read in `fit`, a JD read
typed into `record.py set`, a lean written after the read (the read verb writes the default lean), and typing
a sighting's channel for a board or feed role (the item carries it).

**9. Ask about roles that may be the same role (jobsearch 0.97.0, dev 1136).** After the drain closes, so a role captured today is in the store:

```bash
~/.claude/jobsearch/run pipeline_index.py --siblings --file-asks
```

No `--already-locked`: it files each question through `record.py`, which takes its own lock (the read phase). It files one plain question per pair of roles that may be one role you
already decided on (an abbreviated or trimmed title, an aggregator's copy, a re-post), never twice for the same pair, and **never folds or merges anything**: the person answers it on the
page. Put its `SIBLINGS` line in the summary as printed. Exit 1 means a question was refused: quote each `⛔` line and carry on, never re-run it edited.

## 4c. POSTING CHECK, STEP B — THE BROWSER HALF (dev #776)

Step A queued a `posting-check` item for every
role it could not settle without a render (about three tool calls per role, at most five per run). Drain
them here, after the drain, and on any later run from §2b for what this run left behind. **They
render on every run that has jobsearch-browser**, attended or not, as `opportunity-researcher` already
renders employer pages unattended. This session holds no browser (the lane belongs to the browsing agents), so the render is a dispatch. Check the machine first:
`whoami.py --can browser` exits 0, else leave the items pending and say so. Then:

```bash
~/.claude/jobsearch/run deferred.py --claimable --run <id> --browser-in-session   # only after the check above
~/.claude/jobsearch/run deferred.py --claim <id> --browser-in-session
```

`--browser-in-session` grants `browser` for that call only and never `linkedin`. For each claimed item:

1. Dispatch `opportunity-researcher` (isolation as for every dispatch) with the claimed roles' ids and stored URLs and the line "posting check: render each role's employer posting in your own lane, quote the visible status text exactly, write one `EMPLOYER-POSTING` line per role to the hand-back file, never record"; for a role not yet confirmed it locates the employer
   posting first (the ATS, then the careers page).
2. Quote the visible status text exactly (the Apply control, or the closed notice).
3. Write one `EMPLOYER-POSTING` line to the hand-back file `<profile root>/.jobsearch/handbacks/
   posting-check-<run id>.md`, in the grammar `opportunity-researcher` uses (a line is never put on a
   command line: quoted page text carries quotes and shell metacharacters). Then
   `~/.claude/jobsearch/run record.py posting --from-file <that file>` with no `--already-locked`, then
   `~/.claude/jobsearch/run deferred.py --done <id>`. A refused line is quoted in the summary with its remedy
   line and is never retried with an edited line; the item is still `--done`.

**When it cannot finish.** No browser after all (a `NOT READY` answer), or the render errors: `deferred.py --release
<id>` and record nothing. **The browser refuses the site, or the site asks for an approval that does not
open:** write `EMPLOYER-POSTING <opp_id> looked <url> site-not-allowed`, record it, `--done` the item, and
move on. **Never wait on an approval and never retry in the same run.** A refused site is never counted
toward a dead verdict; the role reads `NOT CHECKED` once it is due.

## 5. RESEARCH — the drain's research step, delegated to `opportunity-researcher`

**⭐ A SCHEDULE LIMITS HOW OFTEN THE SEARCH LOOKS, NEVER WHETHER A FOUND ROLE IS RESEARCHED (owner
ruling O6, jobsearch 0.78.0; supersedes O5).** The board schedule (`cadence.boards`) gates the sweeps and the message hours say how often a run starts.
**Nothing gates research, and `cadence.board_batches_per_run` does not cap it:** every role this run admitted whose JD read screened it
`keep` is researched in this run (§4b, the research step). **Scope (jobsearch 0.97.0):** only a role at an
`active-target` company, or one the candidate's own criteria released (§4b), is admitted, so only those are researched; a role the
criteria passed is never read.

**⭐ RESEARCH ONLY A ROLE WHOSE JD READ SCREENED IT `keep` (owner rulings O5, O6; RD1).** A card's facts
are provisional, so a screen on them is `provisional`, never `keep`, and research never runs before the read.
The gate is a script, the research gate of §4b's research step: it refuses an unread role, a provisional screen, a
`review:<rule>` (the owner's call, not researched unattended) and a `remove:<rule>`, each with its reason.
**Skip roles already excluded or already researched.**

**⭐ A RUN IS UNATTENDED BY DEFAULT (owner decision R2).** The rules above apply to every run
unless it was started with the explicit attended form, `/jobsearch:daily-run attended`. Only that
form passes `--attended` (`cadence.py --may linkedin-messages --attended`, `deferred.py
--claimable --attended`, `channels_due.py --board-decision --run <id> --attended`), which lifts the
board sweep's schedule on that sweep (research needs no lift: nothing gates it). An attended board dispatch spends no scheduled slot (its row carries `attended: true`). **Never infer attended** from a missing scheduler line, an `ENGINE=` marker or the time of
day: Claude Code documents no in-session marker that tells a scheduled session from a typed one,
and the safe reading of an unmarked run is that nobody is watching. `--attended` never lifts
`linkedin` (§4's gate is the browser and the message cadence, never an attended word). The drain's own agents are
briefed `attended: no` on every run of this skill, the scheduled search's runner included: an attended drain is the coordinator's § Drain, and an
attended search is the person's own command.

**⭐ A PLAY'S RESEARCH STEP RECORDS ITS CLASS (jobsearch 0.96.0).** When this delegation runs a play's research step (`plays.py`
printed `find insider` or `find recruiter` for the role), the dispatch says so, and the researcher's hand-back carries one
`FIND <class> found|none — <what was searched>` line. The agent never writes it: this run records the attempt with the command
`plays.py` printed (`"find":"<class>","result":"found|none"`), found or not, and records a person it found as usual.

The researcher finds the posting on the company's own site or ATS, reads the full JD for the fit analysis,
and researches the company. Fold its findings into the role's record — comp, scope, reporting line,
company snapshot, and any discrepancy versus the card.

**⭐ THE RESEARCHER'S `EMPLOYER-POSTING` LINES GO IN BY FILE (dev #776, public #166).** Its hand-back
names a file under `<profile root>/.jobsearch/handbacks/` that holds one `EMPLOYER-POSTING` line per role.
Pass that file, whole, to the one writer of the `employer_posting` field:

```bash
~/.claude/jobsearch/run record.py posting --from-file <the hand-back file>
```

No `--already-locked`: this is the read phase, so the call takes its own lock. **Never put a line on a
command line** (`--from-line` does not exist): the quoted page text carries `'`, `"`, `$` and backticks,
and a shell would change it. A refusal is quoted in the run summary with its remedy line and is never
retried with an edited line. A role with no line, or with `not-found`, stays unconfirmed, and the
pursue review flags it; that is the correct state, not a gap to fill by hand.

**⭐ EVERY RESEARCHED ROLE'S `fit` GOES IN BY FILE (dev #861, public #194).** A researched role is `ready` only once its
`fit` is on record, and the fit is written BEFORE the candidate decides, not after it becomes a pursuit. The researcher's
hand-back names a second file under `<profile root>/.jobsearch/handbacks/` (`fit-<run id>-<first opp_id>.jsonl`), one JSON
line per role. Pass it, whole, to the one strict writer, **after the `posting --from-file` call above and BEFORE
`lifecycle.py --drain-close`**:

```bash
~/.claude/jobsearch/run record.py fit --from-file <the fit file>
```

No `--already-locked`: it takes its own lock. Each applied line prints `<opp_id>: fit written (N requirements) → stage: ready`;
a refused line is quoted in the run summary (its line number and reason) and is never retried edited, and a role whose line
was refused stays `screened` and the close names it `agent-returned-nothing`, which is correct: nothing usable came back.
**Never put a line on a command line.** If the script answers `invalid choice: 'fit'`, it is an older engine: quote that exit in
the run summary and carry on to `--drain-close`; the role closes `agent-returned-nothing` and is re-admitted once the engine is
current (the lifecycle derives it).

The `fit` itself (`fit.requirements[]` — run
`~/.claude/jobsearch/run record.py fields --file opportunities` for the exact shape):
requirement → aligned/partial/not-aligned/unknown, each with cited evidence and a `pitch_line`.
**Every `unknown` carries a targeted question, and a dated one carries `act_by`.** Run
`~/.claude/jobsearch/run fit_report.py --gaps` and put the open questions on Your Move (it lists a question only for a role the
candidate has decided; an undecided role's open questions are on its own card) — the answers file
into `presence/projects.md`, `presence/claims.md`'s addenda, or `kb_<company>.md`, so the NEXT role's analysis starts
fuller. **The resume is deliberately incomplete; this is the loop that closes that gap while a live
role makes it concrete.**


## 6. NETWORK CADENCE

The network cadence is **§4a's block**, which runs on every run ahead of the drain (jobsearch 0.86.0; from 0.97.0 it drafts replies and the recruiter batch
only). This section keeps what the block's drafting relies on: how a draft is saved, and the read-only warm paths. `outreach/network.md` stays the candidate's own
notes: no script writes it.

**Any draft must be saved IN FULL to `outreach/drafts.md`** (its header carries the entry layout — **the
body MUST be `> `-blockquoted or it publishes EMPTY**; the meta lines the engine parses — `**Status:**`,
`**Medium:**`, `**Blocked until:**` — are specified in `outreach-drafter`, and **a medium change rewrites
the `**Medium:**` line, never `**Status:**` prose**). A one-line summary elsewhere is not enough;
**the candidate reads the full text off the published dashboard, not the transcript.** Cover letters go to
`applying/cover_letters.md` via **`cover-letter-writer`** — a different artifact with different length,
constraints and failure mode. Run `letter_out.py --preflight <opp_id> --record` first and dispatch as the coordinator skill's
§ 4b brief says; a `stop` is one line in the summary, never a dispatch.

**⭐ THE WARM PATH: READ-ONLY (dev #751; jobsearch 0.72.0; read-only since 0.97.0).** `warm_path.py` prints who could introduce the candidate to whom for a role
that passed screening: the best-placed KNOWN person (the people store: a person at the company, ranked by their involvement's path type), or, when nobody is known, an
explicit "no known person", never a blank. It has no draft verb and creates no obligation:

```bash
~/.claude/jobsearch/run warm_path.py                 # every warm path, one line each
~/.claude/jobsearch/run warm_path.py --opp <opp_id>  # the paths for one role
```

**Nothing it prints is a draft source.** A lookup is a link the CANDIDATE opens.
No LinkedIn step is automated: a person found that way is recorded by the candidate (a `people` row and `record.py involve`). Never fabricate a connection.

---

## 7. UPDATE STATE — ⭐ THE WRITE PHASE BEGINS HERE

```bash
~/.claude/jobsearch/run changed.py --as daily
~/.claude/jobsearch/run runlock.py --take "daily <the time, HH:MM> write" --wait 120
```

- **STATE CHANGED** → **re-read the files you are about to edit.** Your reads are as old as this
  run is long. Acting on a stale read is how a run re-drafts outreach for a reply that already landed.
- **`--wait 120`** blocks rather than discarding the run. Holders release in seconds now.
  **Do NOT downgrade here** — the research is already done, and throwing it away is the failure
  this design removed.
- **Still refused, or reported STALE** → a session died holding it. `--steal`, and say so.

**7a′. ⭐ ATS STATUS SWEEP (design-inbound-resolution.md, ADR-029/030) — run it DIRECTLY, never
delegate:**

```bash
~/.claude/jobsearch/run reconcile.py --ats --already-locked --run <id>
```

Deterministic — sender-domain identification, three-tier resolution (req-id/URL/company),
first hit wins, a tie asks rather than guesses. A tier-1/tier-2 hit (the ATS's own key
appeared in the mail) is applied; a tier-3 name match is proposed as an ask instead
(`ats.parsed_status`, default `receipt-grade`). **Read its plan lines into the run summary** —
what applied, what was proposed, what was withheld under the ask cap — and its accounting: one
`MAIL STATUS <account>: ats-status N · human N · digest N · noise N -- U unmatched` line per mailbox, each
`UNMATCHED STATUS MAIL …` and `UNREAD STATUS MAIL …` line, and any `NOT CHECKED` or `NOT RECORDED` line,
verbatim. **`--run <id>` is what records the count against this run; without it nothing is recorded.** Every write is
under THIS run's own lock hold (`--already-locked`); invoked with the lock unheld it degrades
to plan-only and exits 2 — never a hard failure, never a half-written store.

**On a run whose §3d audit was due, look once more, independently of the ledger** (a read; it writes nothing):

```bash
~/.claude/jobsearch/run reconcile.py --ats --verify   # after the sweep above, never before it: an ATS message the sweep should have resolved and did not
```

**7a″. UPKEEP — every run, inside this same window (jobsearch 0.105.0; the retired weekly review did this).**

```bash
~/.claude/jobsearch/run record.py presence-docx --all --already-locked   # each resume's Word file, kept in the candidate's own layout; print every line it prints
~/.claude/jobsearch/run precondition.py --prune --already-locked         # every finished drafts.md entry (sent, or moot because its role ended) leaves the file, with a row that says so
~/.claude/jobsearch/run compact.py --holding-lock                        # retention: handled queue rows and old log entries
```

Each takes the lock itself when run bare, and this window already holds it, so the bare form refuses and does nothing. **A Word file whose words the candidate
changed is held, never settled here:** the line says an ask was filed, and `/jobsearch:strategy-review` or `/jobsearch:review-resume` settles it with them.
`SKIPPED`, `ELSEWHERE`, `REFUSED`, `TRACKED` and `UNMERGED` lines go into the summary as printed.

**Staging under `auto`** (§2d; owner O7). Only when `profile.py --options` shows `actions.email.stage` as `auto`: the network
block's drafts are written by now (the block itself only reads and drafts), so run

```bash
~/.claude/jobsearch/run outbox.py stage --all-ready
```

and make each printed `CALL` exactly as printed, one call per draft, nothing added; put each `NOT STAGED` line and any
`REFUSED:` line in the summary as printed. Under `ask` (the default), or any other value, this step stages nothing: the
candidate asks for it. Under `actions.modes.email-send: me` the same command queues the drafts and prints no call; they wait
for the candidate's approval in an attended run (§2d), which puts them in the drafts.

**⭐ USE THE WRITE API — do not hand-edit the JSONL. A brand-new row is `create`, not an edit.**

**⭐ `--already-locked` on every call in this phase.** This run took the run lock two commands
ago, and record.py normally takes it again — waiting on your own hold never ends (public #17).
The flag says "write under the run's hold"; record.py verifies a hold actually exists and
neither takes nor releases anything.

**`plan_id` is required on every live opportunity (ADR-031 B4, design §17).** `create` derives it
for you when exactly one `search` plan is active (`plans.subject_kind: search`, sourcing
`role`/`contract`) — leave it off the payload. **With more than one active search plan, name
which one sourced this role:** `--plan <plan_id>` on the `create` call, or the write is refused
naming the ambiguity.

**⭐ public #83 rule 1 — a sighting from a URL-bearing channel (`job-board`/`aggregator`, board-
sweeper's and linkedin-runner's own channels) must carry `source_url`, captured NOW.** Put it
directly in the `sightings[]` entry on `create` (`{"channel_id":"...","seen_on":"...",
"source_url":"<the posting's own URL>"}`), or pass `--source-url <url>` on an `append ...
sightings` call so it never has to be hand-embedded in the JSON. `record.py` refuses a new
URL-bearing sighting that omits it, naming the channel and the rule — the link is free to grab
this moment and effectively unrecoverable once the posting comes down. (A recruiter-sourced
sighting, or one on a role an application already backs, is unaffected.)

```bash
~/.claude/jobsearch/run record.py create <opp_id> '{"company_id":"...","title":"...","status":"backlog","stage":"sourced","verdict":"undecided","jd_url":null,"location":{...},"sightings":[{"channel_id":"...","seen_on":"...","source_url":"..."}],"next_action_owner":"..."}' --already-locked [--plan <plan_id>]
~/.claude/jobsearch/run record.py set <opp_id> stage screening --already-locked
~/.claude/jobsearch/run record.py set-in <opp_id> outreach contact_id=<cid> outcome replied --already-locked
~/.claude/jobsearch/run record.py append <opp_id> sightings '{"channel_id":"...","seen_on":"..."}' --source-url "..." --already-locked
~/.claude/jobsearch/run record.py append <opp_id> research_log '{"date":"...","note":"..."}' --already-locked
~/.claude/jobsearch/run record.py append <opp_id> research_log '{"date":"...","note":"...","find":"insider","result":"none"}' --already-locked
```

**⭐ A play's research step records `find` and `result` (jobsearch 0.96.0).** The second form is the search a play's research step ran:
`find` is the class searched for (`insider`, `recruiter`, `decider`, `side-contact`) and `result` is `found` or `none`. The
reordered plays wait on these entries: an entry without `find` is not an attempt, so the role never leaves its research step. Use the
exact command `plays.py` prints for the step (plus `--already-locked`, as for every write in this phase), and record every attempt, found or not; the validator refuses any other `find` or
`result` value.

It re-reads inside the lock, writes **atomically** (`os.replace` — a partial write would
destroy every record in the file), and validates. **A full cycle is ~0.2s.** Ad-hoc
`read-all / write-all` is what forced the lock to be coarse in the first place. **`--dry-run`
describes the change without touching anything.** (Outside a lock-holding run — an interactive
one-off — drop the flag and record.py takes and releases the lock itself, in milliseconds.)

**⭐ A ROLE THIS PHASE CREATES BY HAND WAITS FOR THE NEXT DRAIN.** The drain (§4b) captured, read,
screened and researched every role it admitted. A role this write phase creates with `record.py create`
(a role a recruiter's mail named, say) is not admitted by this run: it is counted `WAITING FOR INTAKE`, and
the next run's drain reads and screens it. Screen it now on its card facts (zero-token, read-only), only to
catch a hard removal:

```bash
~/.claude/jobsearch/run profile.py --minimal-screen <opp_id> [<opp_id> ...]
```

Name every role created in this phase in ONE call: each role prints its block, and with several ids the last
line is a summary (`MINIMAL SCREEN SUMMARY n screened · …`) — quote that line in the run summary instead of
tallying by hand. A `PLACE TABLE MISSING (...)` line means the distance was NOT checked for those roles:
report it as a gap, never as a clean screen. **`VERDICT remove:<rule>`** → record the decision, which puts the
role on the exclusion list: `~/.claude/jobsearch/run record.py decide <opp_id> pass --why-kind other --why
"minimal screen: <rule>" --already-locked` (the `--why` pair is required when the engine's own suggestion
would have been `pursue`, so pass it every time), and name the rule in the run summary. Any other verdict
leaves the role to the drain: **no verdict here queues research**, and the research gate refuses a role that
has not been read.

**⭐ SETTLE THE QUEUE.** Run `~/.claude/jobsearch/run deferred.py --settle --already-locked` before the
dashboard: it closes every `capture-role` item whose URL now has a record (a tracking-parameter variant of the
URL still matches), every `research-role` item whose opportunity has a `research_log`, and every `read-jd`
item whose role now carries any read attempt (`superseded:jd_read`). Anything not captured stays a pending
row and is counted in the summary.

**A role found only by a degraded sweep is a role like any other, marked** (dev #722 / public #156, CP3).
`--add-roles` holds a role every query of which dropped or added a filter, was `unapplied` or was
truncated as a `capture-role` item with a `quarantine` field. The drain links or admits it like any item, and
the role keeps `capture.unverified`, shown as "unverified source (filter-dropped)". Say the held count and its
codes in the summary (`run_summary.py` prints them).

**⭐ `play_choice.py --apply` (jobsearch 0.97.0) — every pursued role is put on an approach, in this same write phase, BEFORE `plays.py --all`.**
The candidate never chooses, adopts or confirms an approach: the engine chooses it once, for each pursued role whose plan names none (a role decided `pursue` is chosen at the
decision; this is the sweep for a choice that failed and for roles pursued before 0.97.0). Run it under the lock you hold:

```bash
~/.claude/jobsearch/run play_choice.py --apply --already-locked
```

It prints one line per role it chose, `PLAN CHOSEN: <role>: <approach> (<why>)`; say each in the run summary as it prints, in those words. A line that starts `NOT CHECKED:` is said too, with
its reason: the role is chosen at the next run. Nothing is printed for a role already on an approach: a plan never changes by a new fact. The candidate changes an approach only by
saying so in chat, and the chat session does that, never this run.

**⭐ `plays.py --all` (ADR-031 B4, design §26.8) — the due play step across every pursued role on a chosen play,
in this same write phase.** It is a **pure selector, not a writer** — it prints which pursuits
are due a research or a draft step, **only for a role the candidate has already decided to pursue (jobsearch 0.96.0, dev 784: a role whose `verdict` is `undecided`
or whose `status` is `backlog`, a board sighting included, gets no research and no draft from `--all`: networking is shown first and drafted only when the candidate
chooses to pursue)** (skipping `apply` steps, the owner's
own act, always; a `touch` step is never a draft source in 0.97.0); the actual write is the ordinary `research`-step delegation (§5) or
`outreach-drafter` dispatch (§7b) recording via `record.py touched`/`answered` — so one step
stays one transaction by construction, never a batch this run holds the lock across:

```bash
~/.claude/jobsearch/run plays.py --all
```

Run it once, after the incremental per-role writes above, to catch any due play step this run's
own event-driven passes (reply arrived, meeting confirmed, …) did not already surface. **Under every research step it prints the
class searched for and the exact `record.py append <opp> research_log '{"date":…,"note":…,"find":"<class>","result":"found|none"}'`
command (jobsearch 0.96.0).** When the search has run, record it with that command (plus `--already-locked` in this write phase), `result` `found` or `none`, filling in only the
note: the play's search window opens on that entry and closes on its own clock, so a role whose search found nobody moves on to
`apply`. A `WAITING` line names a role whose window never opened; the run summary repeats it (`research:` lines) until it is recorded.

Then: remaining edits to `outreach/network.md`; record any new cross-cutting ask in `data/asks.jsonl`
(kind: role|system — an ask leaves by setting `resolved_on`+`resolution`, never by rewriting
its text). **⭐ A decision ask requesting a specific action on a linked role — "approve
applying?", "approve this outreach?" — carries `resolves_when` (`application`|`outreach`) plus
`opp_id`: then `record.py`'s write that records the action resolves the ask in the same locked
transaction, and no drift window exists (dev #133).** Then any newly confirmed meeting in
`data/commitments.jsonl` (date verified from the
.ics, never recall); rewrite `handoff.md` — the letter to the next session — with its state taken
from `~/.claude/jobsearch/run handoff_state.py`, embedded verbatim, and prose only for reasoning
and next steps, pointing at record ids (coordinator skill § 6, dev #492); append a `log.md`
entry. **All mutation belongs in this step and the four below — nothing after
DASHBOARD may change tracked state.** Keep the window to COMMIT tight; it should be minutes.

## 7b. ⭐ WHEN A REPLY ARRIVES — RECORD IT, THEN DRAFT THE RESPONSE (added 2026-08-04, per the candidate)

**The candidate: "that process or the coordinator should suggest a response." It lives HERE, because a
reply can land at 9am while no coordinator session is open — a suggestion that waits hours for a
session is a post-mortem, not a suggestion.**

For every INBOUND reply this run discovers (Gmail or LinkedIn), after the incremental state write:
0. **⭐ FIRST confirm the candidate hasn't already answered it** (the thread-completeness check in §3b):
   pull the full thread and look for a message the candidate sent AFTER the inbound. If so, record both
   directions, note "already replied" in the summary, and **STOP — do not queue or draft.** Only if
   the last word is theirs do steps 1–3 apply.
1. **Queue an URGENT `reply` finding** with the sender, the role, and a ONE-LINE proposed response
   angle — this reaches the candidate's device via the completion notification.
2. **If the reply plainly calls for an answer** (a question, an objection, proposed times, a
   referral pointer), **the response is drafted by §4a's first step (`dispatch_packet.py --drafts`, one dispatch, ahead of this
   step); confirm the draft is in `outreach/drafts.md` or that a `NOT DRAFTED` line names it, and if the block was skipped (a pending migration)
   build the brief with `dispatch_packet.py --drafts --contact <people-id>` and spawn `outreach-drafter` to draft the response now**, marked
   `**AUTO-DRAFT from a background run — review extra carefully before sending.**` A draft is
   inert by design; the send is always the candidate's. Skip drafting only when the reply closes the
   thread (a rejection, a "not my search" with no pointer) — then the queue line says so instead.
3. **Regenerate + verify the dashboard** (the DASHBOARD step covers it) so the draft is readable there.

⚠️ The drafter's first read is `brief.py --for contact:<people-id> [--opp <id> | --channel <id>]`
(Query or Citation C1) — a computed, stamped brief of what was actually said, never re-derived
from memory or a fresh introduction (the Part-B lesson, 2026-08-04). Cite the printed id on the
new entry's `**Brief:**` line, `**To:** contact:<people-id>` on the recipient.

## 8. MEETING CROSS-CHECK

`~/.claude/jobsearch/run meeting_check.py` — sweeps every configured mailbox for calendar artifacts and diffs them
against This Week on **date AND counterparty**. **Every meeting miss in this repo's history would
have been caught by this.** It reports artifacts TO GO READ; the authoritative time comes from
`gmail_get_attachment` + `parse_ics.py`, because a subject line can be weeks stale while the newest
message schedules something tomorrow. **An artifact carrying an `.ics` with no readable date is an
UNKNOWN, never a pass**, and two artifacts sharing an iCalendar UID are ONE meeting revised —
highest `SEQUENCE` wins. Anything it surfaces goes into `data/commitments.jsonl` (the store
behind the This Week tab) before the dashboard.

**For every artifact it reconciles, it prints one ready line (jobsearch 0.96.0, dev 1122):**
`RECORD record.py received --kind invite --commitment <cid> --source <mail tag> --on <ts> --from <addr> --subject <s> --body-file <path>`.
Save the invite's text to the file, fill `<path>`, and run it (when the line names `<cid>` because no commitment is recorded yet, record the commitment first, then
put its id there). The invite becomes a message row marked `kind: invite`: the commitment keeps the meeting, the message keeps the mail, the commitment's empty `source`
is stamped with the mail tag in the same write, and an invite never makes a thread read as "reply owed" (it is not a person waiting for an answer).

**⭐ THEN ASK WHAT EACH UPCOMING CALL STILL NEEDS — AND DRAIN EVERY `PREP OWED` ROW THIS
RUN.** After anything new is recorded into `data/commitments.jsonl`:

```bash
~/.claude/jobsearch/run conversations.py
```

It regenerates `views/conversations.md` and prints one row per commitment in the horizon
(default 7 days), resolved against the prep stores through `knowledge.prep_hits` — the single existence predicate, which takes the CALL'S OWN DATE
(jobsearch 0.96.0, dev 1120, owner decision OD-5: this REVERSES dev #153). **A prep note counts only for a call on the date it is dated for.** A company's
knowledge file, `pipeline/kb/<company_id>.md`, is reference and no longer marks a call prepped on its own (a new call is owed its own prep), an undated prep
note counts for no call and is shown as `undated`, and an id never matches a longer id it prefixes (`firm:ashgrove` is not `firm:ashgrove-search`).
Run `knowledge.py --prep-exists <id> --on <call date>` only with the date: without `--on` it exits 2 naming the flag. The old rule — *ask whether one already
exists before promising* — is still a property of the script, not something a run must remember.

**For every row it prints as `⛔ PREP OWED` (`owed` or `owed-partial`): invoke the
`call-prep` skill NOW, in this run's write phase** — the same way `trigger.py`'s
sendable-now rows are worked when they surface, the fact makes the firing inevitable. On a
`prepped` row, **link to the file(s) it names, never re-promise a note that exists.** A row whose counterparty sent an attachment in the last 30 days lists it
(`conversations.py` reads `messages[].attachments`): a saved file is read by `call-prep`, and an attachment the run saw and did not fetch makes the row
`owed-partial` with the reason named, so fetch it (`record.py received --upgrades <message id> --attachment <file> [--as <the name the message declared>]`, which takes the person, source and date from that message, or `--attachment-missing <name>:<type>:not-fetched|not-fetchable`
when the connector cannot) rather than leave it listed. A
`unlinked`/`unreadable`/unplaceable-date row is a data fix this run makes before anything
else. If the note cannot be finished here (research unavailable), `call-prep` writes the
records-only note marked `**Prep status:** incomplete — <reason>` and the row stays
`owed-partial` — **report it as still owed in the summary; never report a drained row that
was not drained.** A promise from a stateless background run to do future work is the
failure mode this whole design avoids — the artifact on disk is the source of truth, and a
row that keeps standing is the self-healing form of loudness.

**⭐ A PREP NOTE JOINS THE PIPELINE; ITS ARCHIVE RECORDS THE PROMOTION** (issue #12 — both
stores looked populated and answered nothing). Every prep note carries a `**Companies:**`
line of `company:<id>` token(s) (`channel:<id>` for a call with a recruiting firm; the literal
`none` if genuinely untracked) — the note is date-keyed on purpose, so this line is the ONLY
path from a pursuit to its conversation history. **The archive itself is a script, not a
step:** `archive_preps.py` (HYGIENE, §1) moves every prep dated before today to
`archive/call-preps/`, appending `**Promoted:** unresolved` to any note that carries no
promotion record — so a skipped promotion is a visible debt, never a held call still
rendering in full on the dashboard. Promote durable content to `pipeline/kb/<company_id>.md`
and record `**Promoted:** kb:<id> on <date>` (or `nothing-durable`) on the archived note.
`knowledge.py` in HYGIENE reports every unjoined file, unrecorded promotion, and
conversation-stage pursuit with no kb file — **dispose of those in this run: structuring a
join or creating a named kb file is run work, never a note for the candidate.**

## 9. STAMP THE CHANNELS YOU SWEPT

`~/.claude/jobsearch/run channels_due.py --stamp <channel_id>`. **Nothing else writes `last_reviewed`**, so
skipping it makes the sourcing queue report false overdues — and a queue that is wrong in a known
direction stops being an instrument and becomes something a run talks itself out of.

## 10. ADVANCE `stage`, AND RECORD HOW IT WAS SENT

Set `stage` (`sourced`→`contacted`→`screening`→`interviewing`→`offer`→`closed`) in the same edit
that changes it. **It is the only field that can answer "what actually converts," and nothing
infers it.** A move into `screening` creates `pipeline/kb/<company_id>.md` in the same pass if it is
missing — accumulation is the run's job, and `knowledge.py` names every gap.

**When the candidate reports sending something, WRITE THE TOUCH** (a `data/touches.jsonl` row,
ADR-031 B3) with its `date` — a log entry once claimed a row had been added and it never was, and
`validate_data.py` cannot catch that because a MISSING row is schema-valid.

**Every new touch carries** `medium` · `touch_type` · `recipient_role` · `delivery` (plus
`address_status` for email, `campaign_id` for a multi-touch push). **`outreach-drafter` emits these
with the draft — copy them verbatim**, because the drafter is the only actor that knows which
medium applies. Then **MOVE the `outreach/drafts.md` entry into `data/messages.jsonl`** and set
`message_ref`. The old rule deleted the text, which is why the historical rows can be analyzed for
channel but never for content.

## 11. PROCESS DEBT (advisory here)

`~/.claude/jobsearch/run check_process_debt.py`. Runs may append freely. Put its open count in
the summary with `/jobsearch:checkup`, which drains it with the candidate; never drain it here.

## 12. DASHBOARD — after the LAST mutation

```bash
~/.claude/jobsearch/run check_dashboard_fresh.py --fix --run <id>   # this run's id: the run building the page is not "overlong" against itself
~/.claude/jobsearch/run check_dashboard_coverage.py   # the page accounts for every record; a gap here is a renderer defect, never a hand-edit
~/.claude/jobsearch/run strategy_view.py              # rebuilds views/network_strategy.md from the rows (jobsearch 0.86.0, design 8.4); a derived view, advisory: it never gates the run and is never hand-edited
~/.claude/jobsearch/run presence_set.py --check       # the resume / public-profile review (a pane now, no published page) round-trips against its sources (ADR-028 rules 3-7)
```

Then **grep the OUTPUT** (`views/dashboard_artifact.html` — sendable message and letter bodies
render on the ONE page since the 2026-08-29 collapse) for a distinctive phrase from what you added.

**ONE page publishes each round (jobsearch 0.71.0):** the dashboard, cut to drafts to review,
opportunities to pursue and applications to finish. The presence working set is no longer a page — its
review is `/jobsearch:review-resume` and `/jobsearch:review-linkedin` — so never publish
`views/presence_set.html` (the migration removes it and queues a "retired" stub for its old URL, which
`pending_stubs.py` drains like any retired URL).

**⭐ Check `check_dashboard_fresh.py --publish-state` before publishing (public #107 §4.1): publish the
dashboard only when its verdict is not `unchanged — skip`; never read a page you are not publishing.**
One `--stamp-published` covers the published page and stays unconditional.
**Verifying the source file is not verifying the deliverable** — a body that fails to render is
indistinguishable from one never written. Publish with the Artifact tool: **ONE artifact, every
round** — `views/dashboard_artifact.html`, to the URL in `views/dashboard_artifact_url.txt` (the
router and phase pages are retired). Create the artifact and write that url file in the same step
if it is absent — a fresh install has neither, and that is the defined `never-published` state, not
an error. Skip gracefully (and note it) if the tool is unavailable. If
`~/.claude/jobsearch/run pending_stubs.py --check` reports retired-URL rows, drain them while you
hold the tool: **read the live page at the row's URL first** (the publishing tool refuses a
publish over an unread URL, and the stub's content is never identical to what it replaces, so
neither refusal fires once you have), then stub-publish, then `--published` only after it is
confirmed — that order is what keeps a retired URL stubbable at all. See coordinator/SKILL.md's
own "Drain pending stubs" section for the full sequence.

**⭐ If the publish reports a VERSION CONFLICT, another session published since you generated
(dev #133 / public #22). Never pass `force`, and never drop the publish silently:** re-run
`check_dashboard_fresh.py --fix` (the store is the merge — both racers generate from it) and
publish again. **After every successful publish, stamp it:**

```bash
~/.claude/jobsearch/run check_dashboard_fresh.py --stamp-published
```

The stamp is what lets the next run detect a dropped publish mechanically; a publish that could
not succeed is a finding the summary states loudly, and the next run's hygiene check will flag
it regardless — that convergence is the design, so never silence it.

## 13. SUMMARY

Top 3 focus areas · new items with comp/fit assessment · status changes · proposed drafts ·
**the mail connector this run used** (`gmail-multi`, `claude-gmail`, `claude-m365`, `claude-fastmail` or
`claude-superhuman`), its preflight verdict when it was a claude.ai connector, and every `NOT COVERED` line
(a gap, never a zero).
**The boards this run skipped:** `run_summary.py` prints one `Job boards not checked this run: …` line, with the command that
checks them all; repeat it as printed.
**The drain's lines, verbatim:** the `drain:` line from `lifecycle.py --drain-close`, every `LEFT` line under it
(each a PROCESS FAILURE, never left out), and the plan's `intake capped …` line when it printed one.
**NEVER send messages, emails or applications — drafts are for approval only.** If nothing is new,
one line, but still do UPDATE STATE and DASHBOARD.

**⭐ MONDAY DECISION BATCH.** On the first run on/after Monday, present a consolidated batch
pairing the standing ATS-portal stage check with EVERY open Your Move role ask, each carrying an
explicit lean (pursue/pass/apply) AND an act-by date. **The binding constraint is the candidate's
decision throughput, not sourcing** — make the queue clearable in one 15-minute pass. **Role-ask lapse
rule:** a *role-only* pursue/pass ask unanswered past its act-by date is closed as "lapsed" and
removed from Your Move — reversible, and logged. **NEVER applies to letters, sends, or anything
with an external deadline.**

## 14. POST A RUN-SUMMARY, THEN COMMIT + PUSH, THEN CLOSE THE JOURNAL

**public #85** — a scheduled run once posted "no change across mail, the professional network,
and sourcing" while that SAME run had recorded a genuine inbound reply and left real writes
uncommitted. The summary is no longer typed prose; it is a QUERY over this run's own journal and
its own git diff, computed at the moment it is posted — the model cannot assert a claim the
machine disagrees with, because the machine is what generates the claim:

```bash
~/.claude/jobsearch/run run_summary.py --run <id> --post \
    [--annotate "<what the candidate must decide, act-by date first>"]
```

This prints the run's own footprint — files changed, mailboxes swept, probes, gaps opened — as a
GENERATED headline (`CHANGED: …` or `NO CHANGE: …`) and posts it to the coordinator queue.
**`--annotate` adds context UNDER the headline; it can never change what the headline says.**
Both the annotation and this run's own journal notes (`journal.py --note`) are checked against the
footprint at post time (dev #703 / public #155), and they are treated differently on purpose. An
`--annotate` that contradicts the machine-measured footprint (e.g. "nothing new" over a real diff)
is REFUSED outright (exit 2, nothing posted, the phrase named), exactly the shape #85's bad summary
would have hit: reword it and post again. A journal note that contradicts the footprint (a note
reading "Quiet run." over a run that changed files) cannot be un-written, so it is WITHHELD instead:
the summary still posts, the note is replaced in the detail by `note withheld: it claimed '<phrase>'
but the footprint shows <N> changed file(s)`, and the script says so on stderr, so an unattended run
never loses its summary. **Do this even on a quiet run** — "nothing new" is information, and its absence is
indistinguishable from a run that never fired. **Writing state is not the same as telling the
candidate:** one run booked a call and sourced three roles while no wake-up was armed
and the run queued nothing, so none of it reached their view.

Then commit, genuinely last for the DATA, and let the sync resolver decide the push half:

```bash
# ⚠️ EXPLICIT PATHS, never `git add -A`. Subagents have written into this same tree during the
# run, and `-A` bundles whatever they left mid-edit into this commit -- the exact failure the
# rulebook records for 2026-07-25. Name what this run changed.
git add data/ handoff.md log.md outreach/drafts.md applying/cover_letters.md dashboard.html 2>/dev/null
# jobsearch 0.93.0, only when `git remote` in the profile prints a remote: the managed resume Word files travel too
# (never their dated backups or a saved other side). With no remote, skip this line: the Word files stay here.
git add -- 'presence/*.docx' ':(exclude)presence/*.before-*.docx' ':(exclude)presence/*.remote-*.docx' 2>/dev/null
git commit -m "Daily run $(date +%F): <one-line summary> [run:<id>]"
~/.claude/jobsearch/run sync.py --end-of-run
```

**`~/.claude/jobsearch/run sync.py --end-of-run` replaces the old unconditional push (ADR-012).**
It resolves the profile's DECLARED `config.sync.mode` and acts: under `remote` it delegates to
`push.sh` (which reads this session's `.git/push_token`, minted at run start — a push without it
still fails by design); under `local-only` it prints the one line the run summary must carry
verbatim: *committed locally; not pushed — this profile declares `sync.mode: local-only`*. Two
exits are LOUD, not optional reading: **NOT PERSISTED** means the push FAILED and the commit
exists only on this machine; **COMMIT-ONLY** means the mode is `undeclared`, `mismatch`, or
unreadable — never push by hand on a guess; say so and let `migrate.py` or `sync.py --set`
resolve it. **Either way, journal it immediately** rather than editing the already-posted
summary by hand — a fact the run knows goes into the store, never into prose someone has to
remember to update:

```bash
~/.claude/jobsearch/run journal.py --run <id> --note "<sync.py --end-of-run's own output line>"
```

**Close the journal now that the tree has settled — this is the run's own check that its writes
actually PERSISTED, not merely that it posted about them:**

```bash
~/.claude/jobsearch/run journal.py --run <id> --end
```

`--end` records this same footprint shape a SECOND time, measured NOW — after the commit/push
attempt, as the run's genuinely last action. A clean tree here is the proof the writes actually
landed; a dirty one means either the commit above never happened or something after it mutated
state, and `check_runs.py` reports exactly that run as one that wrote and never persisted. This
number is expected to differ from the one `--post` showed earlier (that one is the run's real
diff, taken BEFORE the commit) — the two are independent measurements of two different moments,
not one value copied twice.

**THEN, and only then:** `~/.claude/jobsearch/run runlock.py --release`. **Release even if the run failed
partway** — a held lock blocks every subsequent run until it goes stale, which is far worse than
the collision it was preventing.
