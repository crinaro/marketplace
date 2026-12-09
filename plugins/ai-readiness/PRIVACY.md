# Privacy and your data: ai-readiness

ai-readiness reads the files you choose and the answers you give, and writes findings and a report about one customer
request. This page says what it reads, where that goes, what it writes and how to delete it. The limits of all this are
in the README under "What this does not cover"; read them as part of this page.

## What it reads

- The files you copy into `ai-readiness/sources/` in your project folder, and a summary of another assessment if you copy
  one into `ai-readiness/imports/`. It lists their names, sizes and fingerprints before you agree, and reads their
  contents only after you do.
- Your answers in the conversation, with the role of whoever gave them.
- Git's own list of files, to learn whether git already tracks the `ai-readiness` folder. Of git's own files it reads only a
  `.git` that is a plain file, and the `commondir` file such a pointer names, in the project folder and the folders above it,
  and whether `HEAD`, `objects` and `refs` exist where they point. No git command is run.
- The **names** of the settings, hooks and instruction files your project has, so it can tell you what the app had already
  loaded. No value of a setting is kept or shown.

- **Only if you choose it**, after the first question about the computer you work on, in a run about just you or a group:
  five configuration files that say how Claude Code is set up, `~/.claude/settings.json`; from `~/.claude.json`, only the MCP server lists for you and for this project; and in this project `.mcp.json`, `.claude/settings.json` and `.claude/settings.local.json`. It counts what they set (settings sources, MCP servers,
  plugins, hooks, model routes, permission modes and saved rules) by kind and scope, and returns **counts** to the conversation;
  the names of the servers, plugins and hooks go only into the assessment's folder on this computer, and are shown only in
  the report of a run about just you (a report about a group names none of them); never
  a path, a command, an address or a value. `~/.claude.json` is opened whole and parsed in memory; its account details
  and every project's history are never examined, copied or returned. The prompt names every file before you choose; you mark each line
  it found in or out, in one list, and only the lines you mark in go into the report. Before that list is put to you, the
  plugin writes the names behind each line to `evidence/scan-names.html` in the assessment's folder (never to `report/`), numbered as the list
  is, and the prompt names that page so you can open it; the page is written again each time, and nothing on it is
  passed to the conversation. The counts are processed by your
  model provider and are in this conversation's transcript; a copy of the counts and names is kept in the assessment's
  folder. Connectors added through your Claude account are in none of these files: if the session can list the ones it can
  use, it sends their names to the plugin's helper as the `account` argument of its `state` tool when the scan is
  offered, so they are in the transcript. The helper holds them in memory until you choose and writes none to disk
  before then. If you scan, they are kept in the run's record and on the names page, and printed in the report of a run
  about just you; a report about a group says only how many, and no tool of the plugin returns them. If you skip the
  scan, the plugin keeps none of them; the list the session sent is in this conversation's transcript. It changes
  nothing on your computer. What it shows is an interpretation of what those files allow, and may be wrong.

Except for that scan, and the look for git's files in the folders above the project described above, it reads nothing
outside the project folder that you did not point it to, and no tool of the plugin takes a path.

## What it sends, and where

**The plugin's own program opens no network connection and starts no other program**, and the plugin sends nothing to
Crinaro. There is no server of ours, no telemetry and no analytics. The plugin's authors never receive your data.

**What the model reads is processed by the application and the model provider behind your session**, under the terms
and settings of the account the session runs under. That may not be your organization's account. Before it reads
anything, the plugin asks which account and service the session uses and whether that route is approved for this
material; if it is not, or nobody knows, nothing is read.

## What it keeps, and where

Everything is in the folder `ai-readiness` inside your project folder, on the computer the session runs on:

- your copies in `sources/` and `imports/`, which you put there;
- `evidence/run-<n>.jsonl`, the record of the run: your answers, roles, dates, the findings, the quotes they cite (unless
  you chose the role-only mode, which keeps no quote and no owner's name), and each decision you confirmed with the words
  you gave;
- a signing key and a lock file in `evidence/`;
- `evidence/scan-names.html`, if you chose the configuration scan: the names behind its lines, written again each time
  the lines are put to you;
- `report/report-<n>.html` and `report/evidence-<n>.html`; a quick group's are `report-<n>-quick.html` and `evidence-<n>-quick.html`, kept when the run is continued into a full one.

The folder is marked ignored for git. That does not stop a forced add, a git clean-up, a build, a backup or a sync program
from copying or deleting it; the README lists them. Where the system allows, the folder is set so that only you, and
whoever administers the computer, can open it. Any other session, tool or program that you run on the project can read
it.

**The files hold a map of where your organization is weak.** Handle them as such.

The app keeps its own transcript of the conversation and of the agents, and may keep large results in its own folders.
That is the app's, not the plugin's.

## How long it keeps it

Until you delete it. The report proposes a deletion date, 90 days after it is made, and the plugin reminds you at the
end and when you next start after that date. It never deletes anything unasked.

Type `/ai-readiness:delete-assessment` to delete what the plugin wrote: the evidence, the reports and the key. Your own
copies in `sources/` and `imports/` are not touched. Deleting does not reach what a sync program has copied, backups,
the app's transcripts, what the model provider keeps, or any copy that a build, a deploy or git took. Uninstalling the
plugin leaves the folder in place.

## Advisors

An advisor who runs this for a client keeps copies only as their agreement with the client allows. The plugin cannot
enforce that agreement.

## Who it is for

ai-readiness is not intended for anyone under 18.

## Contact

marketplace@crinaro.ai
