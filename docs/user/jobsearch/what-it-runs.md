# What jobsearch runs, reads and sends

The detail behind [the jobsearch page](../../../plugins/jobsearch/README.md): which roles a run reads, every program the plugin runs, every
place it contacts, and the mail connectors it can read through.

## When it runs, and what it costs

**On a schedule, or only when you ask**. Setup asks which, and `/jobsearch:cadence` changes it. On a schedule, the daily run starts by itself in the Claude
desktop app at the hours you set. On demand, nothing starts until you type `/jobsearch:daily-run`, nothing warns you about a missing schedule, and a message waits until you
start a run. The strategy review runs only when you type `/jobsearch:strategy-review`, whichever you chose.

There are two cadences. Cost is essentially `runs per day x agents per run`; deterministic work (mailbox sweeps, calendar checks, silence
detection, the dashboard) is free whatever you set and carries most of the daily value.

- **Messages.** How often a scheduled run reads your email and your LinkedIn messages (`cadence.messages`). Reading and drafting replies are on in every setting.
- **Job boards.** Which days each board is polled (`cadence.boards`): every weekday, weekly, Tuesday and Friday, or off. A board is polled when one of its own days has passed
  since it was last reached; a board with no schedule is not polled, and every run says so. `cadence.board_batches_per_run` says how many batches of boards a run works through.

Change either with `/jobsearch:cadence`. [Which roles a run reads, and how many](#which-roles-a-run-reads).

**To search by hand,** use `/jobsearch:search attended` (both kinds), `/jobsearch:search companies attended` or `/jobsearch:search boards attended`. The form without `attended`
only previews. An on-demand search ignores the board days, researches the roles it keeps in the same session, and does not use up the scheduled poll.
`/jobsearch:sourcing employers attended` finds a tracked company's job feed. Every command is listed in [Commands](commands.md).

## Which roles a run reads

Change either with `/jobsearch:cadence`, which saves the setting with a checked setter and offers to update the scheduled run. A profile upgraded to 0.97.0 keeps a copy of its
old `config.json` as `migrations/config.0.96.json`, and its old tier becomes the nearest cadences (see
[Your data](your-data.md)). Details: [How it works](how-it-works.md#when-it-runs-and-what-it-costs-since-0970).

**A role is shown because it meets your criteria, not because of its company.** A run reads the roles whose title, stated pay and stated place pass your own criteria first,
newest first, up to `search.matching_roles_per_run` (20) a run; a role that fails them, or sits at a company you passed on, is passed and counted with the reason. Pursuing a
role also targets its company. A scheduled run also searches LinkedIn jobs when that search is due on its schedule (the first page of each search, reading only), and stops at the
first LinkedIn warning until you turn it back on.

**Research is never limited by a setting.** Every role a run reads that passes your screen (`VERDICT keep`) is researched in that same run, in batches of up to 10, with any
overflow on the next run. A borderline role (`review`) waits for you. A run is unattended unless started in its explicit attended form (`/jobsearch:daily-run attended`), which polls
every board that is on, whatever its days, unless it was already checked today; it never lifts the LinkedIn limit.

## What it runs, sends and fetches

Everything below is the complete list. Nothing is installed at install time: the plugin is Python standard library and
its own files. The one thing it downloads and runs is the browser software, a pinned and checked copy of Playwright,
and only when you run `/jobsearch:browser-signin`.

**Programs it runs.** `python3`, on the plugin's own scripts under `scripts/`. Two of them stay running as the
plugin's own local servers: **jobsearch-core** (does the start-up work and runs the engine's scripts) and
**jobsearch-browser** (the browser). The browser server runs `node` with a pinned, checked copy of Playwright, which
`/jobsearch:browser-signin` downloads once. One script, `ensure_connectors.py`, also runs
`claude plugin install gmail-multi` from this same marketplace when that companion plugin is missing (Claude Code
only): for this project when jobsearch is installed for this project, for every project when jobsearch is. On Windows the skills call the scripts through Git Bash.

- **At session start** (Claude Code):
  - upgrade Claude Code's own record of the plugin if a version moved, and self-test the safety checks;
  - print what the start-up of jobsearch-core found, or `NOT READY` if it never ran.
- **What jobsearch-core does when it starts:** records that the session started, applies pending data migrations (and,
  in your own folder, scans your profile for engine terms and brings turned-on channels up to the shipped catalog),
  checks whether the rulebook copy is current, installs the companion connector if it is missing, and checks Node,
  gmail-multi and, on Windows, Python and Git Bash.
- **On each prompt:** `drift_guard.py` notices when the plugin was updated mid-session, and `inbox_watch_hook.py` reports queued
  items. The second also runs after a compaction and when the watcher is armed.
- **Before tool calls** (Claude Code), four checks that either **refuse** a call or let it through unchanged; none
  approves anything:
  - `guard_engine_writes.py` refuses a write into the plugin's own files;
  - `guard_mail_send.py` refuses the mail send tools outright, those of gmail-multi and those of the claude.ai mail
    connectors (see [Mail connectors](#mail-connectors));
  - `guard_mail_scope.py` refuses mail access to an account your profile does not declare;
  - `guard_board_hosts.py` refuses a `WebFetch` of a job-board host the plugin does not support.
- **The browser** refuses, inside itself, a click that would send, connect or apply, and any open of a job-board host
  the plugin does not support.
- **The mod** (`hooks/register.ts`, the status pane) does these things, and only inside a session
  whose folder is a job-search profile:
  - Runs four scripts, each named as a literal: `panel.py` (the numbers it shows), `presence_set.py` and
    `resume_report.py` (the resume and LinkedIn review panes) and `record.py source on|off <id>` (the
    Sources buttons, the only way the mod changes a file).
  - Calls one tool itself: the Desktop app's `scheduled-tasks` → `run_scheduled_task`, when you press
    **Run daily now**. It starts your own `search-daily` task and sends nothing else.
  - Runs one slash command itself: `/jobsearch:resume <variant>`, when you press **Render**.
  - Submits three prompts, all fixed text:
    - "Start the scheduled task … and report only whether it started", when a Run button cannot call
      the tool directly;
    - "Revise the … variant … with profile-optimizer", when you press **Revise**;
    - "A background run queued N new item(s). Drain the queue.", from the watcher.

    They carry a task name, a variant name or a count, never your data.
  - Registers `jobsearch_watch` and answers it itself: calling it arms the watcher, which checks
    `data/inbox.jsonl` once a minute.
  - Hooks `command.run` only to open its three panes (`/jobsearch:status`, `review-resume`,
    `review-linkedin`).

**What it fetches.**

- Public job-posting APIs, with no account: Greenhouse (`boards-api.greenhouse.io`), Lever
  (`api.lever.co`, `api.eu.lever.co`), Ashby (`api.ashbyhq.com`), and a Workday tenant's `robots.txt`
  and sitemap (`feed_poll.py`).
- A tracked employer's own careers page, one page plus one same-site link, only in an attended run
  (`ats_finder.py`).
- Through jobsearch's own browser, with the sign-in you saved: LinkedIn and the job boards you list. The browser
  runtime itself is downloaded once, when you first run `/jobsearch:browser-signin`.

**What it sends, and where.**

- Your mail is read through **one** connector you choose (see [Mail connectors](#mail-connectors)): the gmail-multi
  connector over IMAP to `imap.gmail.com` (TLS), or a claude.ai connector for Gmail, Microsoft 365,
  Fastmail or Superhuman. Through a claude.ai connector, Claude calls the connector's tools in your
  session and the plugin's scripts contact no mail server.
- The one credential it reads is the Gmail app password **you** store in your OS credential store,
  and it is sent only to `imap.gmail.com`. A claude.ai connector uses the sign-in you made in claude.ai.
- It never posts, connects, applies or sends mail on your behalf; the checks above refuse those
  calls ([What is different in OpenCode](#what-is-different-in-opencode) says which of them run there). With `actions.modes.email-send: me` (since 0.93.0), an email you were shown and approved is
  put into your drafts, and you press Send. The exact scope of that claim is in [Mail connectors](#mail-connectors)
  below.
- Your profile data stays in your own folder; nothing is sent to the plugin's authors.
- **A report you start yourself is the one exception.** `report_issue.py --file` files a public GitHub
  issue. `report_issue.py --email` prints a message for you to paste into your own mail client, and
  sends nothing. **An emailed report reaches the maintainers together with your own address**, and
  may be re-filed publicly with personal data removed. Both forms refuse a report carrying an email
  address, a phone number, a pay figure or a person's name.

## Mail connectors

You choose how the search reads mail with `communications.mail_connector` in `config.json`;
`/jobsearch:mailboxes` shows the current value and how to switch. **Default `gmail-multi`.** An unknown
value is refused, never read as the default.

| value | reads | what it reads | where it runs |
|---|---|---|---|
| `gmail-multi` | Gmail, over IMAP, every address you declare | messages matching each check's search | the desktop app, a scheduled task, a terminal |
| `claude-gmail` | the claude.ai Gmail connector (Claude Code only) | headers of every message in the window (3 days at most), plus up to 25 bodies per account per run | the desktop app, a scheduled task (needs the allow rules the run prints), and a terminal under a claude.ai subscription login. Not under an API key, not on WSL |
| `claude-m365` | the claude.ai Microsoft 365 connector | as `claude-gmail` | as `claude-gmail` |
| `claude-fastmail` | the claude.ai Fastmail connector | as `claude-gmail` | as `claude-gmail` |
| `claude-superhuman` | the claude.ai Superhuman connector | as `claude-gmail` | as `claude-gmail` |

- **Written to the published contract, UNVERIFIED live.** The four `claude-*` connectors are built
  against the tools each vendor publishes. Live behaviour against any of them is **UNVERIFIED until
  users report it**. A connector that does not behave as published shows up as `CONTRACT MISMATCH` or
  `MAIL BUNDLE REFUSED`; please report it with `report_issue.py`.
- **Microsoft 365: work, school or personal.** A work or school account works only where your
  organisation's Entra administrator has consented to the Claude connector; an employee or student
  usually cannot grant this. A personal outlook.com, hotmail.com, live.com or msn.com account connects
  through the same connector on the Free, Pro, Max and Ultra plans; Team and Enterprise plans have no
  way to connect a personal account. If the tenant is an employer's, tracking a job search through it
  puts that search in your employer's mailbox.
- **How a claude.ai connector is read.** Claude fetches through the connector's tools, writes what
  it fetched to `.jobsearch/mail_bundle/` in your profile (pruned at 3 days, never under your home
  folder), and a script checks the file before any sweep uses it. A run prints `covered` when no
  permission gap was found in the tool names the session reported and the settings files the plugin
  can read. That is not "will not prompt". Where it cannot confirm that, the run skips the fetch,
  says so and never waits on a prompt. A window longer than 3 days is reported as not covered.
- **The send deny.** A second guard refuses the claude.ai mail connectors' send tools (send, reply,
  forward, unsubscribe, mail rules, and the event writes of Superhuman and Fastmail) and stays on
  while jobsearch is loaded. **Script and matcher TESTED, platform routing UNVERIFIED.** It is also
  not claimed for a mail write tool with no mail word in its name that a vendor has not published,
  for Microsoft 365 calendar event writes, or for a guard that fails to start (a syntax error, a
  missing `python3`, a hook timeout), and it does not cover mail changes that are not sends. On a
  user-scope install it applies to every session on the machine, so no claude.ai mail connector can
  send there. Install at project scope, or disable jobsearch for the project, to avoid that. Whether plugin
  hooks run in a Claude Code cloud session has not been tested.
- **Claude Code only.** The four `claude-*` connectors do not exist in OpenCode; there, use `gmail-multi`.
- **gmail-multi is still installed** under a `claude-*` selection, and its tools are refused for
  that profile.

## The browser

jobsearch reads LinkedIn, Indeed and job pages in **a browser of its own**. It does not use your Chrome, its cookies,
the Claude desktop app's browser pane or the Claude in Chrome extension. Once, run `/jobsearch:browser-signin`: it
installs the browser (a minute or two, needs the network), opens a window for LinkedIn and one for Indeed, and **you
sign in yourself**. No password or code is ever given to Claude. Only the sign-in is saved, on your computer, in
`~/.config/jobsearch/browser/`. The browser refuses a click that would send, connect or apply.

Two pages can be open at once. To change that, see [INSTALL.md](../../../plugins/jobsearch/INSTALL.md#how-many-pages-the-browser-opens-at-once).

## What is different in OpenCode

- **Fewer safety checks run.** jobsearch's before-each-action checks do not run there. Its helper agents are not allowed
  to send, reply or forward mail. Your own main session keeps only gmail-multi's approval question, and where nobody can
  answer it, the send is refused. Nothing there stops a mail connector of your own that can send, keeps a mail read to
  the search's own mailboxes, stops a fetch of a job board you open yourself in your main session, or stops an agent
  writing into the plugin's own folder.
- **No start-up lines.** Messages that Claude Code shows when a session starts do not appear. Ask for the status, or run
  `/jobsearch:doctor`.
- **No status pane, review panes or Run buttons**, and nothing runs on a schedule: you start each run. The same content
  prints as text.
- On Windows the plugin uses Git Bash when it is installed, and needs it.
- Moving one search folder between Claude Code and OpenCode is fine, one at a time.

## Where this runs

jobsearch runs **on your own machine**, on macOS or Windows: in the Claude Code Desktop app, in the `claude` command-line
interface in a terminal (on Linux through the command line, where its browser is untried), or in OpenCode. No WSL is needed or used on Windows.
A background run is a scheduled task in the Claude Desktop app. A phone can drive a session on your machine through
Remote Control, as a remote.

**Not supported:** `claude -p` and the Agent SDK, Claude Code on the web or any cloud session, and remote or CI
OpenCode hosts. Nothing stops you starting the plugin there, and nothing will warn you; it is simply not a place the
engine is built or tested for, and a cloud session does not install the plugins your repository declares in the
first place. The status pane, the review panes and the Run buttons need the Claude Desktop app or the Claude Code
terminal; the Run buttons are drawn only in the Desktop app. **Not yet verified:** whether the `/jobsearch:status`
command works when typed from a phone, and whether a scheduled run can message a live session (the engine
does not depend on either).
