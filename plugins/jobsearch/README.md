# jobsearch

A job-search assistant that runs as a set of skills, agents, and scripts in Claude Code (and, from 0.103.0, in
[OpenCode](https://opencode.ai)). It sources
roles, screens them against *your* stated criteria, tracks every application and conversation, and
drafts outreach in your voice — while never sending anything without you.

**This repository is the ENGINE only.** Your resume, your contacts, your compensation floors and
your search history live in a separate private repository that you own. Nothing personal is here,
and a CI gate enforces that.

## What it actually does for you

- **Sweeps your mailbox and LinkedIn** for recruiter replies, interview invitations and application
  receipts, and tells you what needs a decision.
- **Screens roles against your comp floors and geography** before they reach you, so the pipeline
  holds things you would actually take.
- **Finishes what it starts.** Every role a run takes on has its job description read (a script fetches
  what it can; the `jd-reader` agent reads the rest in jobsearch's own browser; a posting only you can
  open comes to you as *your read*), is screened, and, if it passes, is researched. Anything a run took on
  and did not finish is shown as a process failure with its cause and age, never hidden.
- **Checks the wording** of every draft and letter: stock phrases, buzzwords, dashes and length. You can overrule it.
- **Drafts** outreach and cover letters that cite your own resume sentences rather than paraphrasing
  them, and refuses to invent facts to fill a gap.
- **Remembers** every touch, so you never send someone a cold introduction they already answered.

## Requirements, stated honestly up front

| | |
|---|---|
| **An app to run it in** | Claude Code 2.1.139 or later (2.1.295 or later is better: from there a safety check that crashes blocks the action instead of letting it through), with any subscription (see *When it runs, and what it costs* below). Or OpenCode, see *Using jobsearch in OpenCode* |
| **A computer** | macOS, or Windows. On Windows you also need [Git for Windows](https://git-scm.com/download/win), in Claude Code and in OpenCode |
| **Node.js 20 or later** | for jobsearch's own browser, which LinkedIn and Indeed are read with |
| **A screen you are at, once** | to sign in to LinkedIn and Indeed in the browser's window. LinkedIn has no API and needs a signed-in browser; it is roughly half the outreach funnel. The browser needs macOS, or Windows 11 (or Windows Server 2019 or later). On Windows 10 the rest of jobsearch runs without it |
| **An email account** | Gmail over IMAP with an app password stored in your own OS keychain (the default), or a mailbox you have connected in claude.ai: Gmail, Microsoft 365 (work or school only), Fastmail or Superhuman. See *Mail connectors* below |
| **Python 3.9+** | as `python3`, standard library only, no packages to install. On Windows, install it with the Python install manager |

After installing any of these, close and reopen the terminal, OpenCode or the Claude app before you go on: a program that
was already open cannot see a new one, and says it is "not recognized". jobsearch needs no GitHub sign-in.

Windows support was tested on GitHub's Windows machines, not on a personal Windows PC. Signing in to the real LinkedIn
and Indeed sites on Windows has not been tried.

**The engine never handles a credential.** You place them; it uses what your OS already holds.

## Where this runs

jobsearch runs **on your own machine**, on macOS or Windows: in the Claude Code Desktop app, in the `claude` command-line
interface in a terminal (Linux is fine through the command line), or in OpenCode. No WSL is needed or used on Windows.
A background run is a scheduled task in the Claude Desktop app. A phone can drive a session on your machine through
Remote Control, as a remote.

**Not supported:** `claude -p` and the Agent SDK, Claude Code on the web or any cloud session, and remote or CI
OpenCode hosts. Nothing stops you starting the plugin there, and nothing will warn you; it is simply not a place the
engine is built or tested for, and a cloud session does not install the plugins your repository declares in the
first place. The status pane, the review panes and the Run buttons need the Claude Desktop app or the Claude Code
terminal; the Run buttons are drawn only in the Desktop app. **Not yet verified:** whether the `/jobsearch:status`
command works when typed from a phone, and whether a scheduled run can message a live session (the engine
does not depend on either).

## Using jobsearch in OpenCode

From 0.103.0 jobsearch also runs in OpenCode, on macOS and on Windows. **Install gmail-multi too**: jobsearch reads
your mail through it, and in OpenCode it is a separate install that jobsearch cannot make for you.

**For your search folder only (recommended, so it costs nothing in your other projects):** put this in a file named
`opencode.json` in that folder, or add the `plugins` part to the one you have, then restart OpenCode:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-gmail-multi::path:plugins/gmail-multi",
    "github:crinaro/marketplace#opencode-jobsearch::path:plugins/jobsearch"
  ]
}
```

The first start downloads both; if one is missing, restart once more.

**For every project:** `opencode plugin add` always installs everywhere.

```bash
opencode plugin add "github:crinaro/marketplace#opencode-gmail-multi::path:plugins/gmail-multi"
opencode plugin add "github:crinaro/marketplace#opencode-jobsearch::path:plugins/jobsearch"
```

Both ways were tried against the published repository on a Mac. You need your own model provider set up in
OpenCode, plus Python, Node and (on Windows) Git for Windows as above; reopen OpenCode after installing them. Then work in your search folder and type the
same `/jobsearch:` commands.

What is different in OpenCode:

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

## The browser

jobsearch reads LinkedIn, Indeed and job pages in **a browser of its own**. It does not use your Chrome, its cookies,
the Claude desktop app's browser pane or the Claude in Chrome extension. Once, run `/jobsearch:browser-signin`: it
installs the browser (a minute or two, needs the network), opens a window for LinkedIn and one for Indeed, and **you
sign in yourself**. No password or code is ever given to Claude. Only the sign-in is saved, on your computer, in
`~/.config/jobsearch/browser/`. The browser refuses a click that would send, connect or apply.

Two pages can be open at once. To change that, see [INSTALL.md](INSTALL.md#how-many-pages-the-browser-opens-at-once).

## When it runs, and what it costs

**On a schedule, or only when you ask** (since 0.105.0). Setup asks which, and `/jobsearch:cadence` changes it. On a schedule, the daily run starts by itself in the Claude
desktop app at the hours you set. On demand, nothing starts until you type `/jobsearch:daily-run`, nothing warns you about a missing schedule, and a message waits until you
start a run. The strategy review runs only when you type `/jobsearch:strategy-review`, whichever you chose.

There are two cadences, and no tier. Cost is essentially `runs per day x agents per run`; deterministic work (mailbox sweeps, calendar checks, silence
detection, the dashboard) is free whatever you set and carries most of the daily value.

- **Messages.** How often a scheduled run reads your email and your LinkedIn messages (`cadence.messages`). Reading and drafting replies are on in every setting.
- **Job boards.** Which days each board is polled (`cadence.boards`): every weekday, weekly, Tuesday and Friday, or off. A board is polled when one of its own days has passed
  since it was last reached; a board with no schedule is not polled, and every run says so. `cadence.board_batches_per_run` says how many batches of boards a run works through.

Change either with `/jobsearch:cadence`, which saves the setting with a checked setter and offers to update the scheduled run. A profile upgraded to 0.97.0 keeps a copy of its
old `config.json` as `migrations/config.0.96.json`, and its old tier becomes the nearest cadences (see
[Your data](../../docs/user/jobsearch/your-data.md)). Details: [How it works](../../docs/user/jobsearch/how-it-works.md#when-it-runs-and-what-it-costs-since-0970).

**A role is shown because it meets your criteria, not because of its company.** A run reads the roles whose title, stated pay and stated place pass your own criteria first,
newest first, up to `search.matching_roles_per_run` (20) a run; a role that fails them, or sits at a company you passed on, is passed and counted with the reason. Pursuing a
role also targets its company. A scheduled run also searches LinkedIn jobs when that search is due on its schedule (the first page of each search, reading only), and stops at the
first LinkedIn warning until you turn it back on.

**Research is never limited by a setting.** Every role a run reads that passes your screen (`VERDICT keep`) is researched in that same run, in batches of up to 10, with any
overflow on the next run. A borderline role (`review`) waits for you. A run is unattended unless started in its explicit attended form (`/jobsearch:daily-run attended`), which polls
every board that is on, whatever its days, unless it was already checked today; it never lifts the LinkedIn limit.

**To search by hand,** use `/jobsearch:search attended` (both kinds), `/jobsearch:search companies attended` or `/jobsearch:search boards attended`. The form without `attended`
only previews. An on-demand search ignores the board days, researches the roles it keeps in the same session, and does not use up the scheduled poll.
`/jobsearch:sourcing employers attended` finds a tracked company's job feed. Every command is listed in [Commands](../../docs/user/jobsearch/commands.md).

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
- **On each prompt:** `drift_guard.py` notices when the plugin was updated mid-session.
- **Before tool calls** (Claude Code), four checks that either **refuse** a call or let it through unchanged; none
  approves anything:
  - `guard_engine_writes.py` refuses a write into the plugin's own files;
  - `guard_mail_send.py` refuses the mail send tools outright, those of gmail-multi and those of the claude.ai mail
    connectors (see *Mail connectors*);
  - `guard_mail_scope.py` refuses mail access to an account your profile does not declare;
  - `guard_board_hosts.py` refuses a `WebFetch` of a job-board host the plugin does not support.
- **The browser** refuses, inside itself, a click that would send, connect or apply, and any open of a job-board host
  the plugin does not support.
- **The mod** (`hooks/register.ts`, the status pane) does these things, and only inside a session
  whose folder is a job-search profile:
  - Runs three scripts, each named as a literal: `panel.py` (the numbers it shows), `presence_set.py`
    (the resume and LinkedIn review panes) and `record.py source on|off <id>` (the Sources buttons;
    the only way the mod changes a file).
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

- Your mail is read through **one** connector you choose (see *Mail connectors*): the gmail-multi
  connector over IMAP to `imap.gmail.com` (TLS), or a claude.ai connector for Gmail, Microsoft 365,
  Fastmail or Superhuman. Through a claude.ai connector, Claude calls the connector's tools in your
  session and the plugin's scripts contact no mail server.
- The one credential it reads is the Gmail app password **you** store in your OS credential store,
  and it is sent only to `imap.gmail.com`. A claude.ai connector uses the sign-in you made in claude.ai.
- It never posts, connects, applies or sends mail on your behalf; the checks above refuse those
  calls (which of them run in OpenCode is listed above). With `actions.modes.email-send: me` (since 0.93.0), an email you were shown and approved is
  put into your drafts, and you press Send. The exact scope of that claim is in *Mail connectors*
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
| `gmail-multi` | Gmail, over IMAP, every address you declare | messages matching each check's search | S1 desktop, S2 scheduled task, S3a terminal |
| `claude-gmail` | the claude.ai Gmail connector (Claude Code only) | headers of every message in the window (3 days at most), plus up to 25 bodies per account per run | S1, S2 (needs the allow rules the run prints), S3a under a claude.ai subscription login. Not under an API key, not on WSL |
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
  send there; install at project scope or disable jobsearch for the project to avoid that. **S6:**
  whether plugin hooks run there is UNVERIFIED; if they do, the deny applies to every S6 session on
  the account.
- **Claude Code only.** The four `claude-*` connectors do not exist in OpenCode; there, use `gmail-multi`.
- **gmail-multi is still installed** under a `claude-*` selection, and its tools are refused for
  that profile.

## Privacy

[Privacy and your data](https://github.com/crinaro/marketplace/blob/main/plugins/jobsearch/PRIVACY.md) ([PRIVACY.md](PRIVACY.md) in this folder) says what jobsearch reads, where it keeps it, what leaves your machine, and how long it stays. Questions: marketplace@crinaro.ai.

## Getting started

1. **Make a folder for your search and install the plugin in it.** In a terminal, in that folder:
   ```bash
   claude plugin marketplace add crinaro/marketplace
   claude plugin install jobsearch@crinaro-marketplace --scope project
   ```
   Kept to this folder, jobsearch costs nothing in your other projects. It installs gmail-multi in the same folder at
   the first session. To have it in every project instead, leave out `--scope project`; to move from every project to
   one, see [Install](https://github.com/crinaro/marketplace#install) on the marketplace page.
   See [INSTALL.md](INSTALL.md) for the details.
   For OpenCode, see *Using jobsearch in OpenCode* above, then skip to step 3.
2. **Set the folder up as YOUR own private search directory.** From inside it:
   ```bash
   ~/.claude/jobsearch/run init_profile.py --scaffold
   ```
   (If `~/.claude/jobsearch/run` does not exist yet, run
   `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/install_launcher.py"` once first.)
3. **The conversational half** — invoke the `onboarding` skill in Claude Code. It reads your
   resume, fills your config, and asks the handful of things a resume never says: comp floors,
   geography, and what you will NOT do.
4. **Credentials** — yours to place. See the generated `CREDENTIALS.md`.
5. **Sign in to the browser** once: `/jobsearch:browser-signin`.

## Understanding it

- **[Commands](../../docs/user/jobsearch/commands.md)** — every `/jobsearch:` command and skill, in
  plain words, grouped by what you want to do.
- **[How it works](../../docs/user/jobsearch/how-it-works.md)** — the engine/profile split, what runs when,
  and the rules it holds itself to: it never sends anything (you press Send), never handles a credential, and never invents
  a fact about you.
- **[Mailboxes](../../docs/user/jobsearch/mailboxes.md)** — which mail accounts the search reads and
  how to add or check one.
- **[Your data](../../docs/user/jobsearch/your-data.md)** — every file it keeps, what the fields mean, and
  how to edit them by hand safely.
- **[Reading what the search produces](../../docs/user/jobsearch/reading-your-files.md)** — which file
  opens in which tool. There is **one published page**, `views/dashboard_artifact.html`, and since
  0.71.0 it holds only what is waiting on a decision from you: drafts to review (a pending message in
  full), since 0.88.0 your network (who needs a next step) and a short list of companies to
  review, then opportunities to pursue, and applications to finish with their cover letters. Its
  actions are plain words you paste into Claude Code, never a command. Each record is
  shown in full in exactly one list and is a linked one-line reference elsewhere. A reviewer's comment
  on that page is applied to the draft through the session (before-and-after, your yes), never by
  editing the page. Where the rest went: **`/jobsearch:status`** shows where things stand (what needs
  you, the inbox, the lock, the last and next background run, what is in flight, the week, channels and
  open asks), and **`/jobsearch:review-resume`** and **`/jobsearch:review-linkedin`** review your resume
  and public-profile text (the second published page was retired in 0.71.0). With the plugin's mod on,
  `/jobsearch:status` is a pane and a one-line band under the prompt; with mods off, or anywhere a pane
  cannot be drawn, the same content prints as text. Plus kb files, call preps, drafts and letters, on
  the desktop or in an editor.

The one idea worth carrying into everything else: **datasets are JSON, documents are markdown.**
If it gets counted, sorted or joined it is data; if you read and edit it in full it is a
document. That is why a cover letter's text is markdown but the link between that letter and the
role is a field.

## Status

Extracted from a working single-user system that has been running daily since July 2026. It is
honest, not polished: the engine is well-tested (200+ regression tests, six CI gates) and the
onboarding path has been tested against a fresh install but **not yet against a second human**.
Expect rough edges in setup and tell me about them.

## License

Apache License 2.0 — see [`LICENSE`](../../LICENSE) at the repository root.
