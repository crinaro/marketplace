# Sharing the report

The report and the evidence file are a map of where your organization is weak. Treat them like a list of unlocked doors.

## What the report holds

Counts; the findings you confirmed or disputed, and the ways to close each gap. Next to last come the plugin's statements about its own
limits, and last a short list of where to look next. It holds no score and recommends no product.

The report is a target of two printed pages on US Letter, and longer where there is more of value. Nothing is cut for
length.

## Before you pass it on

1. Read it. A model reads the draft as the executive it is meant for; the report says whether a person in that role has
   read it, and no person has unless it says so.
2. Decide who needs it, and give them the report only. The evidence file is for whoever must check a finding, and needs
   the same care as the report.
3. Put a deletion date on it, and tell the people who get it.

*Calls:* `render`.

<!-- begin step check: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and counts
the others. An agent reads pages of your sources by name, at most about 20,000 characters at a time, and the report's
writer and its reader see only confirmed and disputed findings and no source. It keeps in its record the findings and,
of each passage of your files they cite, its page, place and digest and, unless role-only mode is on, its words; in
role-only mode it keeps no owner's name either; the report quotes nothing of your files and gives roles, and an owner
where a source gives one, none in role-only mode; its first page counts what was read, refused, unconfirmed, disputed
and not checked, and says that the session recorded your approvals; the evidence file prints the cited words the
record keeps. If you scan, it writes the names of the MCP servers, plugins and hooks it counts only in the
assessment's `evidence/` folder and prints them only in a report about just you; it keeps a hook by its event and
matcher and no hook's command; each name it keeps, the scan's and the account's alike, is in one form of its
characters, an ideographic full stop between two ASCII letters, digits or hyphens read as a dot, and cut to 60, with
each URL, email address (`x@localhost` too), IP address, path (`owner/repo.git` too, each up to its first space but
for a `)` or `]` closing it there), and host with a port, a path, a query, a `#` or `www.` shown as its kind, a host
or a file alone, two parts such as `owner/repo`, a word after `@` and four numbers led by a letter or a dot
(`v1.2.3.4`) kept as typed, and one the secret search finds not shown. If you choose the scan, it keeps up to 40 of
the names of your Claude account's connectors that the session sends it, shown as the scan's names are, a repeat
dropped, and counts the rest; it writes them only in the assessment's `evidence/` folder and prints them only in a
report about just you, and for a group prints only how many; it holds them in memory until you choose, and if you skip
the scan it keeps none. What it opens before you agree it opens again whenever it starts or looks at your folders;
with each call it lists `sources` and opens git's pointers again; when it records the account or the request,
registers your files or takes an import, it lists `imports` again; when it registers your files and writes the report,
it fingerprints each file in `sources` again, and for the report reads git's index; and in every phase it reads and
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
<!-- end step check -->

## How to pass it on

Print it to PDF from your browser, or copy `report-1.html`. Do not paste it into a public tracker or an open channel.
A report about just you is not for a group. If a just-you report is in the same `report/` folder, share the group report on its own, never the folder.
The plugin refuses a report in which it finds a secret or a customer's record; it misses some, so read it too.

Open it in a browser rather than through Claude; the README's list of limits says why.

*Calls:* `render`.

<!-- begin step pass: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
*From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and counts
the others. An agent reads pages of your sources by name, at most about 20,000 characters at a time, and the report's
writer and its reader see only confirmed and disputed findings and no source. It keeps in its record the findings and,
of each passage of your files they cite, its page, place and digest and, unless role-only mode is on, its words; in
role-only mode it keeps no owner's name either; the report quotes nothing of your files and gives roles, and an owner
where a source gives one, none in role-only mode; its first page counts what was read, refused, unconfirmed, disputed
and not checked, and says that the session recorded your approvals; the evidence file prints the cited words the
record keeps. If you scan, it writes the names of the MCP servers, plugins and hooks it counts only in the
assessment's `evidence/` folder and prints them only in a report about just you; it keeps a hook by its event and
matcher and no hook's command; each name it keeps, the scan's and the account's alike, is in one form of its
characters, an ideographic full stop between two ASCII letters, digits or hyphens read as a dot, and cut to 60, with
each URL, email address (`x@localhost` too), IP address, path (`owner/repo.git` too, each up to its first space but
for a `)` or `]` closing it there), and host with a port, a path, a query, a `#` or `www.` shown as its kind, a host
or a file alone, two parts such as `owner/repo`, a word after `@` and four numbers led by a letter or a dot
(`v1.2.3.4`) kept as typed, and one the secret search finds not shown. If you choose the scan, it keeps up to 40 of
the names of your Claude account's connectors that the session sends it, shown as the scan's names are, a repeat
dropped, and counts the rest; it writes them only in the assessment's `evidence/` folder and prints them only in a
report about just you, and for a group prints only how many; it holds them in memory until you choose, and if you skip
the scan it keeps none. What it opens before you agree it opens again whenever it starts or looks at your folders;
with each call it lists `sources` and opens git's pointers again; when it records the account or the request,
registers your files or takes an import, it lists `imports` again; when it registers your files and writes the report,
it fingerprints each file in `sources` again, and for the report reads git's index; and in every phase it reads and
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
<!-- end step pass -->

## If you are an advisor

What you may keep is a matter of your agreement with the client. The plugin cannot enforce it. The report carries a
statement to that effect. Under the plugin's own rules the evidence file is not yours to keep, and you may keep the
report only while a written agreement with the client names how long.

## Summaries from other assessments

A summary of another assessment (JSON, in the published format in [schemas.md](schemas.md)) may be copied into
`ai-readiness/imports/`. It stands as something a role stated, and is refused when older than 90 days, dated in the
future, from another organization, or not in the format.
