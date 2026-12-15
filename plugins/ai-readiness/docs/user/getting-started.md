# Getting started

This page takes you from nothing to a first run. The README has the full list of what the plugin does not cover; read it
once before you give the plugin anything.

The first question is whether this is about just you or a group. **Just you** needs only steps 1, 2, 4, 5 and 8: you copy
no file, answer some sixteen questions about the AI you use, look yourself at what is switched on for Claude (in the
desktop app, Customize, then Connectors), and get a report that opens with what those connections may reach.
The rest of this page is about a group.

## 1. Check what you need

- **Claude Code in the Claude desktop app, in the Code tab.** It does not run in a chat.
- **`python3`, 3.9 or later.**
  - Mac: if the developer tools are missing, a dialog from Apple may appear the first time `python3` runs. Accept it, let it
    finish, then quit the app and open it again.
  - Windows: open a terminal and type `python3 --version`. If it does not answer 3.9 or later, install Python with the
    Python install manager, then quit the app and open it again.
- **Hooks switched on.** If they are off, the plugin stops at the call after `start` and says so.
- Tried on macOS; expected to work on Windows, where nobody has tried it yet.

## 2. Make a project folder for it

Make an empty folder, for example `readiness-<month>`, and open it in a Code tab session. A project made only for this is
recommended: in a working project, its instructions and hooks are already loaded, and any other tool or build can read
what the plugin writes. Any ordinary folder works, with or without git.

*Calls:* `start`.

<!-- begin step folder: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* Before you agree, it reads each file in sources and imports only to fingerprint it.
Before you agree, it opens the project's two settings files, following a link, for key names and, of values, only
whether a hook answers permission prompts; it counts the entries of five folders in the project's `.claude` folder; it
opens git's index (a split one's shared part) and pointers (`.git`, `commondir`) of the nearest repository at or above
the project, looking for a `.git` in each folder up to the root and opening each that is a file, following a link, and
opens the `commondir` of a linked worktree the project is in; it lists an earlier assessment's folder above the
project or in the main checkout, opening its ignore file and, if not ours, its `evidence/` files; it names the
project's instruction files and `.mcp.json`, unopened, and of the session's worktree names its instruction files and
counts its `rules`. What it opens before you agree it opens again whenever it starts or looks at your folders; with
each call it lists `sources` and opens git's pointers again; when it records the account or the request, registers
your files or takes an import, it lists `imports` again; when it registers your files and writes the report, it
fingerprints each file in `sources` again, and for the report reads git's index; and in every phase it reads and
writes its own files in the assessment folder: its ignore file, key, lock, record, names page and reports. Of any
other file in its evidence or report folder it reads at most the first bytes, to tell that it is not one of its own,
and opens none a system names from another file (`._` or `~$`); it names any other file in its evidence or report
folder only if the name is one this plugin gives, one like a name the app or git takes instructions from, or a fixed
one the system gives, such as `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key
and opens git's pointers (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is,
and in the folders above them, to tell whether the session's folder is a linked worktree of the project; only when the
session's folder is a linked worktree of the project does a call carry a path: that worktree's root, which the hook
signs and the helper holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names
and counts nothing of the session's worktree. Of what the project and the session's worktree load into the app, it
keeps only names from the fixed lists it ships: of files and folders, matched in any case and kept as the project
spells them; of settings keys and hook events, matched exactly; of environment names, matched in any case and kept in
capitals or as a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of
a `.claude` folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only
whether a hook answers permission prompts. The record also keeps the project folder's name, path and identity on disk;
with your consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the
project folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
between two writes, the output folder's path and the file's identity before and after; with each look at the project
and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry name in
the five `.claude` folders it counts, every hook event name it does not know, and names too long or of characters it
does not show; it writes that digest only in its record, where a guess at those names could be checked against it; it
keeps your answers in its record as you give them, and each approval of their read-back, which shows each answer's
first 100 characters. It is told the app's version as the app starts it, and keeps it with the account's confirmation.
Without the scan, how Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2
(g), from what it takes of the project before you agree, and from the app's version.
<!-- end step folder -->

If you can, leave the app's **Worktree** switch off for this session. If the folder you open is itself a worktree, the
report is lost when that worktree is removed.

## 3. Choose the files

Copy, do not move, the files you want read into `ai-readiness/sources/` (the plugin makes the folder when it starts).
At most 40 files. Word, Excel, text, Markdown, CSV and JSON only. Keep out files with passwords, keys or customers'
records; the plugin refuses the ones it recognizes and misses some.

*Calls:* `consent_record`.

<!-- begin step copy: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* Before you agree, Claude is told the files' number, formats and total size; it reads
each file in sources and imports only to fingerprint it; it names only a refused copy named like one the app or git
takes instructions from (in any case), this plugin's or the system's fixed one; it opens the project's two settings
files, following a link, for key names and, of values, only whether a hook answers permission prompts; it counts the
entries of five folders in the project's `.claude` folder; it opens git's index (a split one's shared part) and
pointers (`.git`, `commondir`) of the nearest repository at or above the project, looking for a `.git` in each folder
up to the root and opening each that is a file, following a link, and opens the `commondir` of a linked worktree the
project is in; it lists an earlier assessment's folder above the project or in the main checkout, opening its ignore
file and, if not ours, its `evidence/` files; it names the project's instruction files and `.mcp.json`, unopened, and
of the session's worktree names its instruction files and counts its `rules`. After you agree, it names the files of
sources and imports you agreed to and counts the others; before the account this session runs on is approved for this
material, and again when it registers the files, it also opens each import you agreed to, checks the whole file's
encoding, size, nesting and number lengths, and reads its first record (all of a summary): which plugin made it, when,
and for which unit. What it opens before you agree it opens again whenever it starts or looks at your folders; with
each call it lists `sources` and opens git's pointers again; when it records the account or the request, registers
your files or takes an import, it lists `imports` again; when it registers your files and writes the report, it
fingerprints each file in `sources` again, and for the report reads git's index; and in every phase it reads and
writes its own files in the assessment folder: its ignore file, key, lock, record, names page and reports. Of any
other file in its evidence or report folder it reads at most the first bytes, to tell that it is not one of its own,
and opens none a system names from another file (`._` or `~$`); it names any other file in its evidence or report
folder only if the name is one this plugin gives, one like a name the app or git takes instructions from, or a fixed
one the system gives, such as `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key
and opens git's pointers (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is,
and in the folders above them, to tell whether the session's folder is a linked worktree of the project; only when the
session's folder is a linked worktree of the project does a call carry a path: that worktree's root, which the hook
signs and the helper holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names
and counts nothing of the session's worktree. Of what the project and the session's worktree load into the app, it
keeps only names from the fixed lists it ships: of files and folders, matched in any case and kept as the project
spells them; of settings keys and hook events, matched exactly; of environment names, matched in any case and kept in
capitals or as a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of
a `.claude` folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only
whether a hook answers permission prompts. The record also keeps the project folder's name, path and identity on disk;
with your consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the
project folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
between two writes, the output folder's path and the file's identity before and after; with each look at the project
and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry name in
the five `.claude` folders it counts, every hook event name it does not know, and names too long or of characters it
does not show; it writes that digest only in its record, where a guess at those names could be checked against it; it
keeps your answers in its record as you give them, and each approval of their read-back, which shows each answer's
first 100 characters. It is told the app's version as the app starts it, and keeps it with the account's confirmation.
Without the scan, how Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2
(g), from what it takes of the project before you agree, and from the app's version.
<!-- end step copy -->

Choose what describes **one customer request** from arrival to answer: the process write-ups, the logs and test results
that show it working, the lists of systems and owners. A policy says what should happen; a log extract or a test result
shows what did.

## 4. Start

Ask Claude to start an assessment, or type `/ai-readiness:coordinator`. It will:

1. say where it runs and what a run asks of you (51 approvals and 44 exchanges in a measured run of a short path);
2. start the plugin's helper and show where the report will be, what the project had already loaded, what the plugin does
   not cover and which computers it was tried on;
3. ask you to agree to the list of files, say which account and service the session runs on, and, for a group, name the
   request and its sponsor;
4. interview you, one exchange at a time.

*Calls:* `start`, `consent_record`, `route_record`, `route_confirm`, `scope_record`.

<!-- begin step agree: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* Before you agree, Claude is told the files' number, formats and total size; it reads
each file in sources and imports only to fingerprint it; it names only a refused copy named like one the app or git
takes instructions from (in any case), this plugin's or the system's fixed one; it opens the project's two settings
files, following a link, for key names and, of values, only whether a hook answers permission prompts; it counts the
entries of five folders in the project's `.claude` folder; it opens git's index (a split one's shared part) and
pointers (`.git`, `commondir`) of the nearest repository at or above the project, looking for a `.git` in each folder
up to the root and opening each that is a file, following a link, and opens the `commondir` of a linked worktree the
project is in; it lists an earlier assessment's folder above the project or in the main checkout, opening its ignore
file and, if not ours, its `evidence/` files; it names the project's instruction files and `.mcp.json`, unopened, and
of the session's worktree names its instruction files and counts its `rules`. After you agree, it names the files of
sources and imports you agreed to and counts the others; before the account this session runs on is approved for this
material, and again when it registers the files, it also opens each import you agreed to, checks the whole file's
encoding, size, nesting and number lengths, and reads its first record (all of a summary): which plugin made it, when,
and for which unit. Once the account this session runs on is approved and confirmed, it reads the files you agreed to
for what they say. Of a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked
changes, hidden text, document properties, charts, text in drawings, a formula's text, of which it reads the value
last calculated, or any other part it counts as left out, and reads their text only to search it for secrets; embedded
objects, images and a chunk of another format that is itself an archive it only counts; it says how many parts it left
out in the result of registering the files, before any agent reads them. Of an import, it parses every line, checks
its keys and searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and
`question` events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters
at a time, and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in
its record the findings and, of each passage of your files they cite, its page, place and digest and, unless role-only
mode is on, its words; in role-only mode it keeps no owner's name either. What it opens before you agree it opens
again whenever it starts or looks at your folders; with each call it lists `sources` and opens git's pointers again;
when it records the account or the request, registers your files or takes an import, it lists `imports` again; when it
registers your files and writes the report, it fingerprints each file in `sources` again, and for the report reads
git's index; and in every phase it reads and writes its own files in the assessment folder: its ignore file, key,
lock, record, names page and reports. Of any other file in its evidence or report folder it reads at most the first
bytes, to tell that it is not one of its own, and opens none a system names from another file (`._` or `~$`); it names
any other file in its evidence or report folder only if the name is one this plugin gives, one like a name the app or
git takes instructions from, or a fixed one the system gives, such as `.DS_Store`, which it does not open. Before each
call it signs, its hook reads the key and opens git's pointers (`.git`, `commondir`) in the project, in the folder the
session works in, wherever that is, and in the folders above them, to tell whether the session's folder is a linked
worktree of the project; only when the session's folder is a linked worktree of the project does a call carry a path:
that worktree's root, which the hook signs and the helper holds in memory only. `start`, the one call the hook does
not sign, carries no path, so it names and counts nothing of the session's worktree. Of what the project and the
session's worktree load into the app, it keeps only names from the fixed lists it ships: of files and folders, matched
in any case and kept as the project spells them; of settings keys and hook events, matched exactly; of environment
names, matched in any case and kept in capitals or as a fixed beginning and a star; it keeps how many entries the
`rules`, `agents` and `commands` folders of a `.claude` folder hold, to four levels, and its `skills` and `hooks`
folders at their top, and, of values, only whether a hook answers permission prompts. The record also keeps the
project folder's name, path and identity on disk; with your consent, the names of the files you agreed to, the
folder's name again and its kind (a project folder, the project folder behind a temporary copy, or a linked worktree
that can be removed); and, if its record file is replaced between two writes, the output folder's path and the file's
identity before and after; with each look at the project and the session's worktree it keeps a digest of what it
found, names it does not keep included: every entry name in the five `.claude` folders it counts, every hook event
name it does not know, and names too long or of characters it does not show; it writes that digest only in its record,
where a guess at those names could be checked against it; it keeps your answers in its record as you give them, and
each approval of their read-back, which shows each answer's first 100 characters. It is told the app's version as the
app starts it, and keeps it with the account's confirmation. Without the scan, how Claude on this computer is set up
is known only from the answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree,
and from the app's version.
<!-- end step agree -->

## 5. Approve one call at a time

Each decision you make arrives as the app's own approval prompt, except two recorded with no prompt from your answer, on the card or in the conversation: the request with its sponsor, and the end of your part. Read each prompt. Approve **that one call**. **Take no lasting grant** if the app offers one; the README's "What this does not cover" says what one try of it showed. If you decline or leave a prompt, nothing is recorded.

*Calls:* `consent_record`, `route_record`, `route_confirm`, `sources_describe`, `answers_read_back`, `owner_accept`, `confirm`, `decide`, `scan_choice`, `scan_confirm`, `import_file`, `settings_set`, `dispatch_give_up`.

<!-- begin step approve: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* Before you agree, Claude is told the files' number, formats and total size; it reads
each file in sources and imports only to fingerprint it; it names only a refused copy named like one the app or git
takes instructions from (in any case), this plugin's or the system's fixed one; it opens the project's two settings
files, following a link, for key names and, of values, only whether a hook answers permission prompts; it counts the
entries of five folders in the project's `.claude` folder; it opens git's index (a split one's shared part) and
pointers (`.git`, `commondir`) of the nearest repository at or above the project, looking for a `.git` in each folder
up to the root and opening each that is a file, following a link, and opens the `commondir` of a linked worktree the
project is in; it lists an earlier assessment's folder above the project or in the main checkout, opening its ignore
file and, if not ours, its `evidence/` files; it names the project's instruction files and `.mcp.json`, unopened, and
of the session's worktree names its instruction files and counts its `rules`. After you agree, it names the files of
sources and imports you agreed to and counts the others; before the account this session runs on is approved for this
material, and again when it registers the files, it also opens each import you agreed to, checks the whole file's
encoding, size, nesting and number lengths, and reads its first record (all of a summary): which plugin made it, when,
and for which unit. Once the account this session runs on is approved and confirmed, it reads the files you agreed to
for what they say. Of a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked
changes, hidden text, document properties, charts, text in drawings, a formula's text, of which it reads the value
last calculated, or any other part it counts as left out, and reads their text only to search it for secrets; embedded
objects, images and a chunk of another format that is itself an archive it only counts; it says how many parts it left
out in the result of registering the files, before any agent reads them. Of an import, it parses every line, checks
its keys and searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and
`question` events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters
at a time, and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in
its record the findings and, of each passage of your files they cite, its page, place and digest and, unless role-only
mode is on, its words; in role-only mode it keeps no owner's name either; the report quotes nothing of your files and
gives roles, and an owner where a source gives one, none in role-only mode; its first page counts what was read,
refused, unconfirmed, disputed and not checked, and says that the session recorded your approvals; the evidence file
prints the cited words the record keeps. If you choose the configuration scan, it counts what up to five configuration
files set and returns the counts to this conversation and your model provider: of yours, it opens
`~/.claude/settings.json`, and `~/.claude.json` whole, in memory, using only its MCP server lists for you and this
project or its worktree; of the project, it opens `.mcp.json`, `.claude/settings.json` and
`.claude/settings.local.json`; it changes none of the files it scans; in the configuration files it scans it counts
only settings sources, MCP servers, plugins, hooks, model-route settings, a key helper among them, and permission
settings; of `CLAUDE_CONFIG_DIR` it notes only whether it is set, and if it is, it opens neither
`~/.claude/settings.json` nor `~/.claude.json`; it reads no server or hook a plugin adds, and not the desktop app's
own configuration file or its choice of provider, managed settings or managed MCP files, or settings given when Claude
Code is started. If you scan, it writes the names of the MCP servers, plugins and hooks it counts only in the
assessment's `evidence/` folder and prints them only in a report about just you; it keeps a hook by its event and
matcher and no hook's command; each name it keeps, the scan's and the account's alike, is in one form of its
characters, an ideographic full stop between two ASCII letters, digits or hyphens read as a dot, and cut to 60, with
each URL, email address (`x@localhost` too), IP address, path (`owner/repo.git` too, each up to its first space but
for a `)` or `]` closing it there), and host with a port, a path, a query, a `#` or `www.` shown as its kind, a host
or a file alone, two parts such as `owner/repo`, a word after `@` and four numbers led by a letter or a dot
(`v1.2.3.4`) kept as typed, and one the secret search finds not shown; before you mark each line it found in or out,
in one list, it names what is behind each line on the page `evidence/scan-names.html`, which it writes again each
time, and only the lines you mark in go into the report. If you choose the scan, it keeps up to 40 of the names of
your Claude account's connectors that the session sends it, shown as the scan's names are, a repeat dropped, and
counts the rest; it writes them only in the assessment's `evidence/` folder and prints them only in a report about
just you, and for a group prints only how many; it holds them in memory until you choose, and if you skip the scan it
keeps none. What it opens before you agree it opens again whenever it starts or looks at your folders; with each call
it lists `sources` and opens git's pointers again; when it records the account or the request, registers your files or
takes an import, it lists `imports` again; when it registers your files and writes the report, it fingerprints each
file in `sources` again, and for the report reads git's index; and in every phase it reads and writes its own files in
the assessment folder: its ignore file, key, lock, record, names page and reports. Of any other file in its evidence
or report folder it reads at most the first bytes, to tell that it is not one of its own, and opens none a system
names from another file (`._` or `~$`); it names any other file in its evidence or report folder only if the name is
one this plugin gives, one like a name the app or git takes instructions from, or a fixed one the system gives, such
as `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key and opens git's pointers
(`.git`, `commondir`) in the project, in the folder the session works in, wherever that is, and in the folders above
them, to tell whether the session's folder is a linked worktree of the project; only when the session's folder is a
linked worktree of the project does a call carry a path: that worktree's root, which the hook signs and the helper
holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names and counts nothing of
the session's worktree. Of what the project and the session's worktree load into the app, it keeps only names from the
fixed lists it ships: of files and folders, matched in any case and kept as the project spells them; of settings keys
and hook events, matched exactly; of environment names, matched in any case and kept in capitals or as a fixed
beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude` folder
hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only whether a hook answers
permission prompts. The record also keeps the project folder's name, path and identity on disk; with your consent, the
names of the files you agreed to, the folder's name again and its kind (a project folder, the project folder behind a
temporary copy, or a linked worktree that can be removed); and, if its record file is replaced between two writes, the
output folder's path and the file's identity before and after; with each look at the project and the session's
worktree it keeps a digest of what it found, names it does not keep included: every entry name in the five `.claude`
folders it counts, every hook event name it does not know, and names too long or of characters it does not show; it
writes that digest only in its record, where a guess at those names could be checked against it; it keeps your answers
in its record as you give them, and each approval of their read-back, which shows each answer's first 100 characters.
It is told the app's version as the app starts it, and keeps it with the account's confirmation. Without the scan, how
Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2 (g), from what it takes
of the project before you agree, and from the app's version.
<!-- end step approve -->

## 6. Answer in roles

Say "the head of support", not a name. "Nobody", "nothing" and "I don't know" are answers. Where
you say something is in place, the plugin asks what shows it, and who owns it. You may show a document by copying it
into `sources/` (you will be asked to agree again) or tell the plugin what you showed.

*Calls:* `answer_record`, `answers_read_back`, `answer_demonstration`, `subjects_confirm`, `subject_add_late`, `scan_choice`, `scan_confirm`.

<!-- begin step answer: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and counts
the others; before the account this session runs on is approved for this material, and again when it registers the
files, it also opens each import you agreed to, checks the whole file's encoding, size, nesting and number lengths,
and reads its first record (all of a summary): which plugin made it, when, and for which unit. Once the account this
session runs on is approved and confirmed, it reads the files you agreed to for what they say. Of a Word or Excel file
it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text, document properties,
charts, text in drawings, a formula's text, of which it reads the value last calculated, or any other part it counts
as left out, and reads their text only to search it for secrets; embedded objects, images and a chunk of another
format that is itself an archive it only counts; it says how many parts it left out in the result of registering the
files, before any agent reads them. Of an import, it parses every line, checks its keys and searches the whole file
for secrets; of another plugin's record it keeps only `source`, `answer` and `question` events and counts the rest. An
agent reads pages of your sources by name, at most about 20,000 characters at a time, and the report's writer and its
reader see only confirmed and disputed findings and no source. It keeps in its record the findings and, of each
passage of your files they cite, its page, place and digest and, unless role-only mode is on, its words; in role-only
mode it keeps no owner's name either; the report quotes nothing of your files and gives roles, and an owner where a
source gives one, none in role-only mode; its first page counts what was read, refused, unconfirmed, disputed and not
checked, and says that the session recorded your approvals; the evidence file prints the cited words the record keeps.
If you choose the configuration scan, it counts what up to five configuration files set and returns the counts to this
conversation and your model provider: of yours, it opens `~/.claude/settings.json`, and `~/.claude.json` whole, in
memory, using only its MCP server lists for you and this project or its worktree; of the project, it opens
`.mcp.json`, `.claude/settings.json` and `.claude/settings.local.json`; it changes none of the files it scans; in the
configuration files it scans it counts only settings sources, MCP servers, plugins, hooks, model-route settings, a key
helper among them, and permission settings; of `CLAUDE_CONFIG_DIR` it notes only whether it is set, and if it is, it
opens neither `~/.claude/settings.json` nor `~/.claude.json`; it reads no server or hook a plugin adds, and not the
desktop app's own configuration file or its choice of provider, managed settings or managed MCP files, or settings
given when Claude Code is started. If you scan, it writes the names of the MCP servers, plugins and hooks it counts
only in the assessment's `evidence/` folder and prints them only in a report about just you; it keeps a hook by its
event and matcher and no hook's command; each name it keeps, the scan's and the account's alike, is in one form of its
characters, an ideographic full stop between two ASCII letters, digits or hyphens read as a dot, and cut to 60, with
each URL, email address (`x@localhost` too), IP address, path (`owner/repo.git` too, each up to its first space but
for a `)` or `]` closing it there), and host with a port, a path, a query, a `#` or `www.` shown as its kind, a host
or a file alone, two parts such as `owner/repo`, a word after `@` and four numbers led by a letter or a dot
(`v1.2.3.4`) kept as typed, and one the secret search finds not shown; before you mark each line it found in or out,
in one list, it names what is behind each line on the page `evidence/scan-names.html`, which it writes again each
time, and only the lines you mark in go into the report. If you choose the scan, it keeps up to 40 of the names of
your Claude account's connectors that the session sends it, shown as the scan's names are, a repeat dropped, and
counts the rest; it writes them only in the assessment's `evidence/` folder and prints them only in a report about
just you, and for a group prints only how many; it holds them in memory until you choose, and if you skip the scan it
keeps none. What it opens before you agree it opens again whenever it starts or looks at your folders; with each call
it lists `sources` and opens git's pointers again; when it records the account or the request, registers your files or
takes an import, it lists `imports` again; when it registers your files and writes the report, it fingerprints each
file in `sources` again, and for the report reads git's index; and in every phase it reads and writes its own files in
the assessment folder: its ignore file, key, lock, record, names page and reports. Of any other file in its evidence
or report folder it reads at most the first bytes, to tell that it is not one of its own, and opens none a system
names from another file (`._` or `~$`); it names any other file in its evidence or report folder only if the name is
one this plugin gives, one like a name the app or git takes instructions from, or a fixed one the system gives, such
as `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key and opens git's pointers
(`.git`, `commondir`) in the project, in the folder the session works in, wherever that is, and in the folders above
them, to tell whether the session's folder is a linked worktree of the project; only when the session's folder is a
linked worktree of the project does a call carry a path: that worktree's root, which the hook signs and the helper
holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names and counts nothing of
the session's worktree. Of what the project and the session's worktree load into the app, it keeps only names from the
fixed lists it ships: of files and folders, matched in any case and kept as the project spells them; of settings keys
and hook events, matched exactly; of environment names, matched in any case and kept in capitals or as a fixed
beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude` folder
hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only whether a hook answers
permission prompts. The record also keeps the project folder's name, path and identity on disk; with your consent, the
names of the files you agreed to, the folder's name again and its kind (a project folder, the project folder behind a
temporary copy, or a linked worktree that can be removed); and, if its record file is replaced between two writes, the
output folder's path and the file's identity before and after; with each look at the project and the session's
worktree it keeps a digest of what it found, names it does not keep included: every entry name in the five `.claude`
folders it counts, every hook event name it does not know, and names too long or of characters it does not show; it
writes that digest only in its record, where a guess at those names could be checked against it; it keeps your answers
in its record as you give them, and each approval of their read-back, which shows each answer's first 100 characters.
It is told the app's version as the app starts it, and keeps it with the account's confirmation. Without the scan, how
Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2 (g), from what it takes
of the project before you agree, and from the app's version.
<!-- end step answer -->

## 7. Confirm each finding

The plugin shows you each finding, whole, one at a time or, for one topic, as a group. You confirm it or dispute it in your own words. A finding you did
not confirm is counted and left out of the findings of the report.

*Calls:* `confirm`, `decide`, `confirm_group`.

<!-- begin step confirm: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and counts
the others; before the account this session runs on is approved for this material, and again when it registers the
files, it also opens each import you agreed to, checks the whole file's encoding, size, nesting and number lengths,
and reads its first record (all of a summary): which plugin made it, when, and for which unit. Once the account this
session runs on is approved and confirmed, it reads the files you agreed to for what they say. Of a Word or Excel file
it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text, document properties,
charts, text in drawings, a formula's text, of which it reads the value last calculated, or any other part it counts
as left out, and reads their text only to search it for secrets; embedded objects, images and a chunk of another
format that is itself an archive it only counts; it says how many parts it left out in the result of registering the
files, before any agent reads them. Of an import, it parses every line, checks its keys and searches the whole file
for secrets; of another plugin's record it keeps only `source`, `answer` and `question` events and counts the rest. An
agent reads pages of your sources by name, at most about 20,000 characters at a time, and the report's writer and its
reader see only confirmed and disputed findings and no source. It keeps in its record the findings and, of each
passage of your files they cite, its page, place and digest and, unless role-only mode is on, its words; in role-only
mode it keeps no owner's name either. What it opens before you agree it opens again whenever it starts or looks at
your folders; with each call it lists `sources` and opens git's pointers again; when it records the account or the
request, registers your files or takes an import, it lists `imports` again; when it registers your files and writes
the report, it fingerprints each file in `sources` again, and for the report reads git's index; and in every phase it
reads and writes its own files in the assessment folder: its ignore file, key, lock, record, names page and reports.
Of any other file in its evidence or report folder it reads at most the first bytes, to tell that it is not one of its
own, and opens none a system names from another file (`._` or `~$`); it names any other file in its evidence or report
folder only if the name is one this plugin gives, one like a name the app or git takes instructions from, or a fixed
one the system gives, such as `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key
and opens git's pointers (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is,
and in the folders above them, to tell whether the session's folder is a linked worktree of the project; only when the
session's folder is a linked worktree of the project does a call carry a path: that worktree's root, which the hook
signs and the helper holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names
and counts nothing of the session's worktree. Of what the project and the session's worktree load into the app, it
keeps only names from the fixed lists it ships: of files and folders, matched in any case and kept as the project
spells them; of settings keys and hook events, matched exactly; of environment names, matched in any case and kept in
capitals or as a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of
a `.claude` folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only
whether a hook answers permission prompts. The record also keeps the project folder's name, path and identity on disk;
with your consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the
project folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
between two writes, the output folder's path and the file's identity before and after; with each look at the project
and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry name in
the five `.claude` folders it counts, every hook event name it does not know, and names too long or of characters it
does not show; it writes that digest only in its record, where a guess at those names could be checked against it; it
keeps your answers in its record as you give them, and each approval of their read-back, which shows each answer's
first 100 characters. It is told the app's version as the app starts it, and keeps it with the account's confirmation.
Without the scan, how Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2
(g), from what it takes of the project before you agree, and from the app's version.
<!-- end step confirm -->

## 8. Read the report

When it says the report is done, open the folder `ai-readiness/report/` in Finder, File Explorer or your file manager and
open `report-1.html`. Print to PDF to keep a copy. Then read [the assessment's files and deleting them](your-files.md) and
[sharing the report](sharing.md).

You can stop at any time and start a new session on the same folder to continue. A session on a different folder is a
different assessment.
