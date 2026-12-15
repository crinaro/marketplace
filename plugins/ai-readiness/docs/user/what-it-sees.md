# What it looks at, and what it cannot see

## Its inputs

It works from the files you copy into `ai-readiness/sources/` (`.docx`, `.xlsx`, `.txt`, `.md`, `.csv`, `.json`), a
summary of another assessment in `ai-readiness/imports/` (JSON or JSON Lines; used as data and never as a finding of
this plugin), and your answers in the conversation, each with the role of whoever gave it and the day.

What it opens, reads, counts, keeps and names, and when, is the README's "What it opens, and when".

## How this computer is set up

The configuration scan is offered after the first question about the computer the person works on, and runs if they
choose it. Its lines are kinds of setting (settings sources, MCP servers as a program on this computer or a remote
address, plugins, hooks, model routes, and permission modes and saved rules), by scope (user, project, local). They are
put to the person as one list, with a page of what is behind each line, `evidence/scan-names.html`, named in the
prompt, and only the lines they mark in go into the report, under "What Claude can reach from here", each with what
that kind of setting allows, its scope, the one change that narrows it and the date of the Claude Code documentation
it rests on. This scan is a list of settings for whoever holds the environment it ran in. Crinaro does not give legal
advice, and nothing in the list says a setting is or is not permitted where you work.

To see what is switched on: in the desktop app, Customize, then Connectors; in a terminal, `/mcp`.

## Limits on files

At most 40 files; 10 MB each and 60 MB together; about 300,000 characters of text in all, and 150,000 from one source.
A file over a limit is refused, never cut. PDFs, images and macro-enabled files are refused. A Word or Excel file that
fails the plugin's checks on size, nesting and tampering is refused with the reason. Text files must be UTF-8 (in a
spreadsheet, save as CSV UTF-8). **Not detected:** text hidden by color or size, and text inside images.

An old Python, such as the one on a stock Mac, carries an old XML reader. Word and Excel files still go through there,
behind the checks, and the report says how many used that reader. If you can, save as text or CSV
instead.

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

Each agent is given the plugin's own tools and no others, and each tool answers only the right agent at the right
stage. Agents are given no shell and no web tool.

Everything an agent reads that someone else wrote is marked as data. An agent that finds an instruction in a source reports
it and acts on nothing in it; the report gives their number. Whether that holds against a planted instruction has not been
measured yet.

## What none of this covers

The main conversation is not restricted the way the agents are, and a project's own hooks and settings were loaded
before the plugin started. See "What this does not cover" in the README.
