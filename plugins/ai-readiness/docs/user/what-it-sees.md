# What it looks at, and what it cannot see

## What it reads

| source | how |
|---|---|
| files you copied into `ai-readiness/sources/` | `.docx`, `.xlsx`, `.txt`, `.md`, `.csv`, `.json`. Names, sizes and fingerprints are listed first; contents are read only after you agree |
| your answers in the conversation | each kept with the role of who gave it and the day; counted like a source |
| a summary of another assessment, in `ai-readiness/imports/` | JSON or JSON Lines only; read as data and never as a finding of this plugin |
| git's own list of files | only to learn whether git already tracks the folder |
| the names of the project's settings, hooks and instruction files | names only, never a value |

## How this computer is set up

Only if the person running the assessment chooses the configuration scan, offered after the first question about the
computer they work on: five files, `~/.claude/settings.json`; from `~/.claude.json`, only the MCP server lists for you and for this project; and in this project `.mcp.json`, `.claude/settings.json` and `.claude/settings.local.json`. It counts settings sources, MCP servers (as a program on this computer or a remote
address), plugins, hooks, model routes, and permission modes and saved rules, by scope (user, project, local), and returns
counts by kind and scope, and reads the names of the servers, plugins and hooks behind them; never a path, command,
address or value. The names are written only in the assessment's folder on this computer (the run's record,
`evidence/scan-names.html`, and the report of a run about just you), and no tool of the plugin returns them; a report about
a group, which others read, names none of them.
Connectors added through the Claude account are in none of these files: the session running the assessment sends the
names of those it can use to the plugin's helper, as the `account` argument of its `state` tool, and the helper holds
them in memory until the person chooses. On a yes they are kept with the scan, on its names page and in a report about
just you, as this session listed them (a report about a group says only how many), or the report says where to see
them; no tool of the plugin returns them. A skipped scan keeps none of them in the assessment's folder; the list the
session sent is in this conversation's transcript. The lines it found are put to the
person as one list, in counts; the names behind them are on a page the plugin writes first, `evidence/scan-names.html` in
the assessment's folder (never `report/`), numbered as the list is, and the prompt names it, and only the lines they mark in go into the report, under "What Claude can reach from here", each with what that kind of setting allows, its
scope, the one change that narrows it and the date the sentences were read. The report names each file and whether it was
read. This scan is a list of settings for whoever holds the environment it ran in. Crinaro does not give legal advice, and nothing in the list says a setting is or is not permitted where you work.

Left unread: what a plugin brings with it (its own servers and hooks); everything when `CLAUDE_CONFIG_DIR` points the
configuration somewhere else; connectors held by the claude.ai account; the desktop app's own configuration file and its
choice of provider; managed settings or managed MCP files; settings given when Claude Code is started; and variables set
in the shell. To see what is switched on: in the desktop app,
Customize, then Connectors; in a terminal, `/mcp`.

Without the scan, what the report says about the computer and the programs on it comes from the answers to the questions
(1a and 1b, and the one about an IT gateway when the account is recorded).

## Limits on files

At most 40 files; 10 MB each and 60 MB together; about 300,000 characters of text in all, and 150,000 from one source.
A file over a limit is refused, never cut. PDFs, images and macro-enabled files are refused. A Word or Excel file is opened
by the plugin's own reader behind checks on size, nesting and tampering; a file that fails them is refused with the
reason. Text files must be UTF-8 (in a spreadsheet, save as CSV UTF-8).

An old Python, such as the one on a stock Mac, carries an old XML reader. The plugin still reads Word and Excel files
there, behind the checks, says that the reader is old and counts the files read with it. If you can, save as text or CSV
instead.

## What is not read from Word and Excel files

Counted in the result of registering the files, and shown to you before any agent reads:

- hidden and very hidden sheets, rows and columns;
- comments;
- tracked changes, both insertions and deletions;
- text marked hidden;
- document properties;
- embedded objects, charts and text in drawings;
- the text of formulas (the last value a formula calculated is read).

**Not detected:** text hidden by color or size, and text inside images.

## What it will refuse

A file or an answer in which it finds a secret or a customer's record is refused whole. It says which file, which line
and which rule, and never repeats the value. Covered: private key blocks; tokens with a known prefix from 17 kinds of
service; web tokens; connection strings with a password; a password or key written as an assignment; random-looking
values beside a word such as secret, token or key; payment card numbers; United States social security numbers beside a
naming word; IBAN bank account numbers of 36 countries (Andorra, Austria, Belgium, Bulgaria, Croatia, Cyprus, Czechia,
Denmark, Estonia, Finland, France, Germany, Gibraltar, Greece, Hungary, Iceland, Ireland, Italy, Latvia, Liechtenstein,
Lithuania, Luxembourg, Malta, Monaco, the Netherlands, Norway, Poland, Portugal, Romania, San Marino, Slovakia, Slovenia,
Spain, Sweden, Switzerland, the United Kingdom); a table with a header that names a personal identifier in English and
five rows or more; 25 or more different email addresses in one file.

**Not covered:** identity numbers of other countries; names and addresses in running text; headers in other languages;
a password written as plain words.

On our own invented items: **missed 8 on our 69 invented items; refused wrongly 5 on our 41 invented items.** That is the
only measurement. It is not a rate on real material.

An answer you type is in the app's transcript before the plugin can refuse it. Do not type secrets or customers' records.

## What the agents can and cannot see

Each agent has only the plugin's own tools, and each tool answers only the right agent at the right stage. An agent
reads pages of your sources by name, at most about 20,000 characters at a time. Agents are given no shell and no web
tool. The report writer and the report's reader see only confirmed and disputed findings, and no sources.

Everything an agent reads that someone else wrote is marked as data. An agent that finds an instruction in a source reports
it and acts on nothing in it; the report counts them. Whether that holds against a planted instruction has not been
measured yet.

## What none of this covers

The main conversation is not restricted the way the agents are, and a project's own hooks and settings were loaded
before the plugin started. See "What this does not cover" in the README.
