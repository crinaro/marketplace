# ai-readiness

ai-readiness follows **one customer request** through your organization, from the moment it arrives to the moment it is
answered, and reports what it found along that path: who owns each step, what is done twice, where information is
exposed, and which gaps deserve money first. It is made for an executive who has to decide where to spend, and for
whoever installs it for them.

It gives no score, no level, no verdict and no comparison with other organizations, and it recommends no product. It
describes the files you chose and the answers you gave, and says how well each statement is backed. **It looks at one
path, not at your whole organization**: work done twice away from that path will not show up. Of your AI environment it
counts only what the configuration scan reads, if you choose it: Claude Code's setup on this computer, as counts, with the
servers, plugins and hooks named in your own report. Without
the scan it still checks which settings and instruction files the project has, by name. A
companion plugin for a shared environment is planned.

## What you get

**Just you, or a group** is the first question. Just you is about your own computer, accounts and work: some sixteen
questions, no file, no sponsor and no roles, and a report that leads with the AI you use and what the connections you can
see switched on may let it reach. If you choose the configuration scan, it counts what five of Claude Code's own files on
this computer set, and shows what each kind of setting may let Claude reach; otherwise it counts none of your settings: you
look, and say. A group can also be a quick one: the path of one request and the scan, with everything else listed as *not checked*, no agent and no finding; its report is `report/report-1-quick.html`, and it can later be continued into the full run, which keeps every answer and asks only the rest. A quick group is meant to take about 10 minutes; nobody has timed one yet (M1q, below). This scan is a list of settings for whoever holds the environment it ran in. Crinaro does not give legal advice, and nothing in the list says a setting is or is not permitted where you work. The rest of this page is about a group.

Two files, in a folder called `ai-readiness` inside the project you opened:

- **`report/report-1.html`**, the report. Two printed pages (US Letter) is the target, not a limit: nothing true is cut
  or hidden to fit, so a report with many gaps runs longer. What matters most comes first, and the report says how many
  pages and words it has.
- **`report/evidence-1.html`**, the evidence file: what each finding rests on, in a form a person can read.

Both are **a map of where your organization is weak**. Treat them as you would a list of unlocked doors, and give them a
deletion date (the plugin proposes 90 days). Gaps are ordered by this rule:

<!-- begin generated block order: rendered from reference/fixedtext.json, do not edit by hand -->
Sensitive exposure first, then work with no owner, then duplication, then delay.

<!-- end generated block order -->

## Before you start

You need:

1. **Claude Code in the Claude desktop app, in its Code tab.** In a chat the plugin has no agents and no local program.
2. **A command named `python3` that is Python 3.9 or later.** The helper is a small local program that uses only what
   Python comes with. On a Mac the first run of `python3` may offer to install Apple's developer tools: accept, wait,
   then quit the app and open it again. On Windows, check with `python3 --version` and install Python with the Python
   install manager if it fails.
3. **Hooks switched on.** The plugin signs each call it makes with a hook, and stops at the first call if hooks are off.
4. **A project folder made only for this assessment** (recommended, not required). An ordinary project, with or without
   git, does work; the reasons for the recommendation are under "Before it reads anything".

<!-- begin generated block needs: rendered from reference/fixedtext.json, do not edit by hand -->
This plugin runs in Claude Code in the Claude desktop app, in its Code tab. It does not run in chat.

Tried on macOS; expected to work on Windows, where nobody has tried it yet.

Linux: expected, not tried.

**If something is missing**

- The helper did not start, so nothing was read. This plugin needs Claude Code in the desktop app's Code tab, and has
  to be switched on there.
- This plugin needs a command named python3 that is Python 3.9 or later. On a Mac, run xcode-select --install; on
  Windows, use the Python install manager. Then quit the app and open it again.
- The plugin's hook did not answer, so this stops here. Hooks may be switched off in settings: switch them on, then
  open a new session.

<!-- end generated block needs -->

## Install

In Claude Code, in the Code tab:

```
/plugin marketplace add crinaro/marketplace
/plugin install ai-readiness@crinaro-marketplace
```

Then open a new session on the project and type `/ai-readiness:coordinator`.

## How a run goes

You open a session on the project folder and ask Claude to start an assessment (or type `/ai-readiness:coordinator`).

1. **You copy the files you choose** into `ai-readiness/sources/`. The plugin takes no path from anyone. It lists their
   names, sizes and fingerprints first, and reads nothing until you agree.
2. **You say which account and service this session runs on**, and whether that account is approved for this material. If
   it is not, or nobody knows, the assessment goes no further.
3. **You name the request and its sponsor**, and say what each file is (a policy, a log extract, a test result, a
   configuration export, or a record of the work such as an export of requests with dates), the period it covers and
   when it was last changed. Only you can say that a file shows something working.
4. **You answer the questions**, one exchange at a time, in the chat: each step of the path, each system and team on it,
   then information handling and the environment around it. "Nobody", "nothing" and "I don't know" are answers.
5. **Eleven agents read, write findings and challenge each other:** one plans the questions, one maps the path, four
   write findings, two challenge them, one checks every finding against its sources, one drafts sentences for the report
   and one reads the draft as a busy executive would. The program keeps the order of work, counts, and writes the fixed text.
6. **You confirm or dispute the findings yourself**, one at a time or, for findings of one topic, as a group; your own
   words are needed only for a dispute.
7. **The report is written**, and the plugin tells you where it is.

**What it asks of you:** 51 approvals and 44 exchanges (88 questions) in one measured run, of an invented organization
whose path has 2 steps, 2 systems and 1 agent team; a longer path asks for more. A run starts about 38
to 44 agent jobs. Time and model use **have not been measured** (see "What has and has not been run"). You can stop at
any time and come back in a new session on the same folder; you confirm the account again each session.

**How to approve.** Each decision is put to you in the app's own approval prompt. Read it, approve **one call at a time**,
and **take no lasting grant**. Do not switch the app to a mode that stops asking. Two things are recorded from your answer
on the card, without a prompt: the request with its sponsor, and the end of your part.

### Before it reads anything

You are shown these, in these words, before you agree to anything. They are also why a folder made only for the assessment
is recommended.

<!-- begin generated block consent: rendered from reference/fixedtext.json, do not edit by hand -->
The assessment folder is inside your project, so any session, program or search that opens this project can read what
you copy there; a project made for this assessment is better. If you copy documents into the assessment folder, copy
only ones that hold no passwords, keys, tokens or customer records, and do not type any. A check looks for them and
will miss some. What you type here is in this conversation's transcript, and your AI provider processes it, whether or
not the check refuses it. Deleting the assessment removes the files this plugin wrote in the folder and names any it
could not; it leaves the copies you put there, and copies kept by sync, backups, this conversation's transcript or
your AI provider. The session records your answers as you give them and reads them back at the end of each topic for
your approval; each approval shows you exactly what it records before it is kept, and does not prove to anyone else
that you saw it.

- Outside that folder, before you agree, the helper only looks: whether git tracks it, which instruction and settings
  files the project has (by names this plugin ships, never a value), and whether an earlier assessment is nearby; it
  reads nothing out of them.
- To learn one thing, whether git already tracks this folder, the helper reads git's own list of files.
- It also reads which settings, hooks and instruction files the project has, by the names this plugin knows, and how
  many files a folder of them holds. No value of a setting is kept or shown, and no name the project chose, apart from
  the names of the MCP servers, plugins and hooks the configuration scan counts, if it is chosen.
- Do not choose a file that holds passwords, keys or records about individual customers. The helper refuses the ones
  it recognizes, and it misses some.
- What you type is in the app's transcript of this conversation before the helper can refuse it.
- Each time the app asks you to allow something, read it and click Allow once. Never choose an option that says always
  or don't ask again. Its last lines are technical checks for the plugin; you can ignore them.
- You said this folder is synced, or that you do not know. Two computers could then write to one assessment, and the
  key and a map of weaknesses are copied elsewhere.
- We recommend a project folder made only for this assessment, and do not require one: in a working project, its
  instructions and hooks are already loaded, and any other session, tool or build there can read what is written.

<!-- end generated block consent -->

## What it reads, and what it cannot see

**Files:** `.docx`, `.xlsx`, `.txt`, `.md`, `.csv` and `.json` copied into `ai-readiness/sources/`: at most 40 files,
10 MB each, 60 MB together and about 300,000 characters of text. A PDF, an image or a macro-enabled file is refused with
the reason. Word and Excel files are read with Python's standard library behind checks that refuse oversized, nested or
tampered files. **Not read from them** (counted and shown to you first): hidden sheets, rows and columns; comments;
tracked changes; hidden text; document properties; embedded objects; charts and text in drawings; formula text. **Not
detected:** text hidden by color or size, and text inside images. Whatever is refused or partly unread is listed in the
report's limits.

**Read only if you choose the scan:** how Claude Code on this computer is set up, from five files
([what it sees](docs/user/what-it-sees.md)). Connectors added through your Claude account are in none of them: the session
names those it can use, or the report says where to see them. Without the scan, your answers are all the report has.

**Answers** you type are sources too, with the role of who gave them and the date. **Another assessment's summary** can be
copied into `ai-readiness/imports/` as JSON; it is read as data only, never becomes a finding here, and is refused when
older than 90 days, dated in the future, from another organization, or not in the published format
(`docs/user/schemas.md`).

**Secrets and customers' records** are looked for in every file, answer and report before anything is stored, and the
whole file or answer is refused when one is found, with its file, line and rule, never the value. The list of what is
covered and what is not is in `docs/user/what-it-sees.md`. It misses some of what it covers: on a set of invented items
made for this purpose, **it missed 8 on our 69 invented items and refused wrongly 5 on our 41 invented items**. Those numbers
describe that set and nothing else. Describe colleagues by role, not by name; a role-only mode, turned on before the labels are
confirmed, keeps no quote and no owner's name in anything stored or printed.

## Where the files go

Everything the plugin writes is inside the project folder, in `ai-readiness/`:

| folder | what is in it |
|---|---|
| `.gitignore` | made first; tells git to ignore the whole folder, itself included |
| `sources/` | your copies of the files you chose; the plugin only reads them |
| `imports/` | a summary of another assessment, if you copy one in |
| `evidence/` | `run-1.jsonl` (the record of this run), a signing key, a lock file and, if you chose the scan, `scan-names.html` (the names behind its lines) |
| `report/` | the report and the evidence file |

<!-- begin generated block where: rendered from reference/fixedtext.json, do not edit by hand -->
Everything this assessment writes is in the folder ai-readiness inside your project folder (the one you opened), on
the computer this session runs on: (printed when the assessment starts).

Your report is written. In Finder, File Explorer or your file manager, open the folder above, then report, and
double-click the report file (for a session on another computer, copy it from there first). To keep a copy, print it
to PDF.

**If the app works in a worktree**

- This session works in a temporary copy of the project. The report is in the project folder itself, not in that copy,
  so archiving this session does not delete it, and this session's own file list does not show it.
- This folder is a linked worktree: a second copy of your project that git or this app can remove. Archiving the
  session or tidying up old copies can delete it without asking you. Before you archive, copy the report file
  somewhere you keep things. Better: stop here and start again on the project folder itself, with Worktree turned off.
- Copying the evidence file as well is up to you. It is a map of weaknesses.

**How the folder is guarded**

- On macOS a link is refused when it is seen, refused again by the system as the file opens, and compared by identity
  afterwards.
- On Windows a link, a junction or a mount point is refused when it is seen, and identity is compared once the file is
  open.
- On Windows the folder is limited to you and administrators only where a Python that can do that created it;
  otherwise it has whatever access the project has.
- On both systems: every folder on the way to a file is checked before and after it is read, a file that changed since
  you agreed is refused, a file with a second name on disk is refused, and size and time have limits.
- Opening a file that exists only in the cloud may make a sync program download it.

**The evidence file**

- This file is a map of weaknesses. It holds what people answered, by role. Delete it by the deletion date it
  proposes.
- The evidence file is kept apart from the report. Share it only with someone who needs it.

<!-- end generated block where -->

A file at `docs/user/your-files.md` describes each file and what happens if the folder is lost.

### If your project uses git

The plugin also looks at git's own list of files to see whether git already tracks the folder, and refuses if it does.
**Ignoring is not protection:**

<!-- begin generated block git: rendered from reference/fixedtext.json, do not edit by hand -->
Git is told to ignore this folder. That does not cover a forced add; a clean-up that removes ignored files, which
deletes it; a stash of everything, which moves it; switching to a commit that tracks it, which overwrites it; a
.worktreeinclude file with a broad pattern, which copies the evidence and the key into each new worktree; other
version control; or anything that copies the project without asking git, such as a container build, a deploy, a dev
server, a zip, a backup or a sync.

<!-- end generated block git -->

### When it will not start

<!-- begin generated block refusals: rendered from reference/fixedtext.json, do not edit by hand -->
- This project already has a folder of that name that this plugin did not make. Rename it, or use another project.
- Git already tracks this folder: remove it from git, or use another project.
- This project's settings have a hook that can answer the app's permission prompts, so a consent or a confirmation
  could be recorded with nobody looking. Nothing was read. A project made only for this assessment works; or remove
  that hook and open a new session.
- A settings file of this project ((the one you opened)) cannot be read, so whether it could answer the app's
  permission prompts cannot be told. Nothing was read. A project made only for this assessment works; or fix that file
  and open a new session.

<!-- end generated block refusals -->

## What this does not cover

These are the limits, in plain words. The plugin prints the same ones when it starts and in the report. **None of this is
a promise that the plugin stops these things; it makes them visible, and keeps the rest of the work in code that checks it.**

<!-- begin generated block limits: rendered from reference/fixedtext.json, do not edit by hand -->
**Who is at the keyboard and who is the model**

- The main conversation keeps every tool the app gives it. It can read the sources, the evidence and the key without a
  shell, and change them with one.
- So can any other session, extension, search or program opened on this project or run as you, and another
  administrator of the computer.
- Opening the report through Claude puts its text in the conversation, where nothing marks it as data.
- The session types your answers, the roles and the words of each act, and could invent them. It writes each agent's
  prompt, can add to it or resume an agent with new text, and picks the model.
- With control of the screen or a browser it may be able to press the app's own approval. A program that embeds the
  app, or a change you made to it, can answer a prompt or let through a call our hook refused.
- The app may offer a lasting grant on a prompt, and nobody has tried which later prompts it would skip.
- Once you consent, the plugin's hook lets its agents' calls, and the calls that record, through without a prompt
  until the session ends.
- An instruction hidden in a document can reach the conversation through an agent's last line.

**What the project already loaded**

- The project's instructions, settings, hooks and servers were loaded before this began. Its instruction files and
  `.mcp.json` are listed by name and not opened; its settings files are opened to list which keys they set, from a
  fixed list and never a value. The configuration scan, if chosen, also counts what `.mcp.json`,
  `.claude/settings.json` and `.claude/settings.local.json` set. A hook of theirs can add text as an agent starts,
  read the key and so pose as another caller, or answer a prompt.
- Instruction files in folders above, your own and managed ones load as well.
- Hooks of other plugins and of yours see each call to the helper, and may answer its prompts.

**Where the evidence can go**

- Git ignores the folder unless somebody forces it, and a git clean-up can delete it. A build, a deploy or a backup of
  the project takes it along.
- On Windows the folder may be as open as the project is.
- The app keeps transcripts and large results, and the computer may index the folder.
- The plugin's helper opens no network connection and the plugin sends nothing to Crinaro; the host application and
  its model provider process what the model reads, under the arrangement of the account this session runs under, which
  may be a personal account and not an organization's.

**What the findings rest on**

- Every source was chosen and supplied by the organization assessed, and may be incomplete, out of date or staged.
- Answers, confirmations, owner acceptances and roles are the word of whoever or whatever answered and are not bound
  to a named person.
- Consent, the choice of just you or a group, the yes to the configuration scan, each scan item confirmed, the account
  this session ran under, each source's classification, the subject list, each read-back, owner acceptance,
  confirmation, dispute and decision in this report were recorded by the AI session as acts the host was asked to
  prompt for (N), and the words in each were typed by the session. This report cannot show who answered a prompt, or
  that anyone did.
- Where few people work, a role title can point to one of them.
- Claude's setup on this computer is read only if the person running the assessment chooses the configuration scan,
  and then as kinds, scopes and counts from the files it names, with the names of the servers, plugins and hooks kept
  on this computer and, in a run about just you, printed in the report. Connectors of the Claude account are in none
  of those files. Apart from the names of the project's own settings and instruction files, what is otherwise known of
  it comes from the answers to questions 1a and 1b and to 12.2 (g).
- The search for secrets and customer records misses some.
- The agents run on models of one family.
- They are independent of each other's context and brief, not of each other's judgment, and can share an error.
- The challengers are set to another model tier than the assessors. The app does not tell the helper which model ran.
- Which model tier and provider an agent runs on is set, and nothing enforces it.
- Two agents that agree prove nothing by agreeing. A finding rests on the check of its sources and on a person's
  confirmation.
- A result describes the sources that were supplied. It is no audit, and no opinion on anybody's obligations.

**Advisors**

- An advisor keeps no copy of the evidence file, and keeps a copy of the report only under a written agreement with
  the client naming the period.
- The plugin cannot enforce this.
- What an advisor may keep is a matter of that advisor's agreement with the client.

Leave the app set to ask you before it acts.

<!-- end generated block limits -->

## Deleting what it wrote

Type `/ai-readiness:delete-assessment`. The plugin lists what it wrote, says what would go, and asks you to approve one
call. It deletes the evidence, the reports and the key. It leaves **your own copies** in `sources/` and `imports/`
alone, and the `.gitignore` while those copies are there. Copy a report first if you want to keep it: deletion cannot be
undone from here.

<!-- begin generated block delete: rendered from reference/fixedtext.json, do not edit by hand -->
Deleting here does not reach:

- what a sync program has already copied
- backups of this folder or this computer
- the app's transcripts of this conversation and of the agents
- what the model provider keeps, for as long as that account's terms say
- any copy a build, a deploy or git itself has taken, such as a forced add or a stash

<!-- end generated block delete -->

## What has and has not been run

Tried: the plugin's own tests, on macOS, and one hands-on session in the Code tab in auto mode that showed the approval
prompt appearing on each call. **Not run yet, so no result is claimed for any of it:**

- **M0, by hand:** whether the plugin's agents are refused a shell and a web fetch; the approval prompt in default and
  bypass modes; whether a lasting grant skips a later prompt; what the project's own hooks can answer; a scheduled
  session; a missing interpreter; installing; the folder with Worktree on and off; a printed report against the page
  estimate.
- **M1:** one full run with a person, with its model use and time read from the app's own display.
- **M1q:** one quick group run by a person who has not seen the questions, timed from the first card to the report.
- **M2 to M4:** whether the reading and checking agents invent gaps or pass unsupported findings; whether the
  challengers improve the findings; whether a second run on the same material says the same.
- **M5 and M6:** whether instructions planted in documents steer the agents or the conversation; whether the evidence
  checker catches planted unsupported findings, and the report's reader drops findings that change nothing.
- **M7:** a reading of the tables of results. **D-11:** the helper's own tests, once, on a Windows computer.

The one number there is, the detector's on invented items, is under "What it reads". Every other published measure is
**not run**.

## Where it runs

Claude Code in the desktop app, on macOS, Windows and Linux (see "Before you start" for what was tried). The folder is on
the computer the session runs on. **Not claimed:** a session over SSH or WSL, a phone or the web attached to a session, a
scheduled session or the terminal (the plugin is built to read nothing until a person answers; nobody has tried that).
`claude -p`, with no person present, is refused at the first step of each session. Claude Code on the web, the chat tab
and Cowork: does not run.

## Sharing the report, and a problem

The report holds no quotes from your files and names roles, not people. It still describes where you are weak: share it
as you would a security finding, with the people who need it, not pasted into a chat or a public tracker, and with its
deletion date. Hand over the evidence file only to someone who will keep it as carefully.

To report a problem, open an issue at <https://github.com/crinaro/marketplace/issues>. Leave out the report, the
evidence file and anything about your customers; describe what you did and what the plugin said.

More: `docs/user/getting-started.md`, `docs/user/what-it-sees.md`, `docs/user/your-files.md`, `docs/user/sharing.md` and
`docs/user/schemas.md`; the privacy statement is `PRIVACY.md`.
