# ai-readiness

ai-readiness follows **one customer request** through your organization, from the moment it arrives to the moment it is
answered, and reports what it found along that path: who owns each step, what is done twice, where information is
exposed, and which gaps deserve money first. It is made for an executive who has to decide where to spend, and for
whoever installs it for them.

It gives no score, no level, no verdict and no comparison with other organizations, and it recommends no product. It
describes the files you chose and the answers you gave, and says how well each statement is backed. **It looks at one
path, not at your whole organization**: work done twice away from that path will not show up. What it can tell of your
AI environment, and what it opens, and when, is under "What it opens, and when". A companion plugin for a shared environment is planned.

## What you get

**Just you, or a group** is the first question. Just you is about your own computer, accounts and work: some sixteen
questions, no file, no sponsor and no roles, and a report that leads with the AI you use and what the connections you can
see switched on may let it reach. If you choose the configuration scan, the report shows how Claude Code is set up on
this computer and what each kind of setting may let Claude reach; otherwise the report has what you say about
them: you look, and say. A group can also be a quick one: the path of one request and the scan, with everything else listed as *not checked*, no agent and no finding; its report is `report/report-1-quick.html`, and it can later be continued into the full run, which keeps every answer and asks only the rest. A quick group is meant to take about 10 minutes; nobody has timed one yet (M1q, below). This scan is a list of settings for whoever holds the environment it ran in. Crinaro does not give legal advice, and nothing in the list says a setting is or is not permitted where you work. The rest of this page is about a group.

Two files, in a folder called `ai-readiness` inside the project you opened:

- **`report/report-1.html`**, the report. Two printed pages (US Letter) is the target, not a limit: nothing true is cut
  or hidden to fit, so a report with many gaps runs longer. What matters most comes first, and the report gives its own
  length in pages and words.
- **`report/evidence-1.html`**, the evidence file: what each finding rests on, in a form a person can read.

Both are **a map of where your organization is weak**. Treat them as you would a list of unlocked doors, and give them a
deletion date (the plugin proposes 90 days). Gaps are ordered by this rule:

<!-- begin generated block order: rendered from reference/fixedtext.json, do not edit by hand -->
Sensitive exposure first, then work with no owner, then duplication, then delay. *(In the report.)*

<!-- end generated block order -->

## Before you start

You need:

1. **Claude Code in the Claude desktop app, in its Code tab.** In a chat the plugin has no agents and no local program.
2. **A command named `python3` that is Python 3.9 or later.** The helper is a small local program that uses only what
   Python comes with. On a Mac the first run of `python3` may offer to install Apple's developer tools: accept, wait,
   then quit the app and open it again. On Windows, check with `python3 --version` and install Python with the Python
   install manager if it fails.
3. **Hooks switched on.** Each call the plugin makes after `start` goes through its hook; if hooks are off, the plugin
   stops at the call after `start` and says so.
4. **Make a project folder only for this assessment** (recommended, not required). An ordinary project, with or without
   git, does work; the reasons for the recommendation are under "What it says before you agree".

   *Calls:* `start`.

   <!-- begin step folder: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* Before you agree, it reads each file in sources and imports only to fingerprint
   it. Before you agree, it opens the project's two settings files, following a link, for key names and, of values,
   only whether a hook answers permission prompts; it counts the entries of five folders in the project's `.claude`
   folder; it opens git's index (a split one's shared part) and pointers (`.git`, `commondir`) of the nearest
   repository at or above the project, looking for a `.git` in each folder up to the root and opening each that is a
   file, following a link, and opens the `commondir` of a linked worktree the project is in; it lists an earlier
   assessment's folder above the project or in the main checkout, opening its ignore file and, if not ours, its
   `evidence/` files; it names the project's instruction files and `.mcp.json`, unopened, and of the session's
   worktree names its instruction files and counts its `rules`. What it opens before you agree it opens again whenever
   it starts or looks at your folders; with each call it lists `sources` and opens git's pointers again; when it
   records the account or the request, registers your files or takes an import, it lists `imports` again; when it
   registers your files and writes the report, it fingerprints each file in `sources` again, and for the report reads
   git's index; and in every phase it reads and writes its own files in the assessment folder: its ignore file, key,
   lock, record, names page and reports. Of any other file in its evidence or report folder it reads at most the first
   bytes, to tell that it is not one of its own, and opens none a system names from another file (`._` or `~$`); it
   names any other file in its evidence or report folder only if the name is one this plugin gives, one like a name
   the app or git takes instructions from, or a fixed one the system gives, such as `.DS_Store`, which it does not
   open. Before each call it signs, its hook reads the key and opens git's pointers (`.git`, `commondir`) in the
   project, in the folder the session works in, wherever that is, and in the folders above them, to tell whether the
   session's folder is a linked worktree of the project; only when the session's folder is a linked worktree of the
   project does a call carry a path: that worktree's root, which the hook signs and the helper holds in memory only.
   `start`, the one call the hook does not sign, carries no path, so it names and counts nothing of the session's
   worktree. Of what the project and the session's worktree load into the app, it keeps only names from the fixed
   lists it ships: of files and folders, matched in any case and kept as the project spells them; of settings keys and
   hook events, matched exactly; of environment names, matched in any case and kept in capitals or as a fixed
   beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude` folder
   hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only whether a hook
   answers permission prompts. The record also keeps the project folder's name, path and identity on disk; with your
   consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the project
   folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
   between two writes, the output folder's path and the file's identity before and after; with each look at the
   project and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry
   name in the five `.claude` folders it counts, every hook event name it does not know, and names too long or of
   characters it does not show; it writes that digest only in its record, where a guess at those names could be
   checked against it; it keeps your answers in its record as you give them, and each approval of their read-back,
   which shows each answer's first 100 characters. It is told the app's version as the app starts it, and keeps it
   with the account's confirmation. Without the scan, how Claude on this computer is set up is known only from the
   answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the app's
   version.
   <!-- end step folder -->


<!-- begin generated block needs: rendered from reference/fixedtext.json, do not edit by hand -->
This plugin runs in Claude Code in the desktop app's Code tab, not in chat. *(Shown before you agree.)*

Tried on macOS; expected to work on Windows, where nobody has tried it yet. *(Shown before you agree; in the report.)*

Linux: expected, not tried. *(In the report.)*

**If something is missing**

- The plugin's helper did not start, so nothing was read. It needs Claude Code in the desktop app's Code tab and a
  command named `python3` that is Python 3.9 or later. On a Mac, `xcode-select --install` supplies one; on Windows,
  the Python install manager does. If `python3 --version` in a terminal already answers 3.9 or later, check that the
  plugin is enabled. Then quit and reopen the app, and open a new session on the same folder. *(Shown before you
  agree.)*
- Python is not available to this plugin: `python3` is missing here, or older than 3.9, so the helper could not run
  and nothing was read. On a Mac, run `xcode-select --install` and accept Apple's installer; on Windows, install with
  the Python install manager, not the Store's placeholder. Type `python3 --version` to see 3.9 or later, then quit and
  reopen the app. *(Shown before you agree.)*
- The helper is running, but the plugin's hook did not answer, so no call can be signed and nothing more is read.
  `start` read only what it says it reads before you agree, and made the assessment folder. Hooks may be switched off
  in the person's, the project's or the organization's settings: turn them on, or have whoever manages them do it,
  then open a new session on this folder. *(Shown before you agree.)*

<!-- end generated block needs -->

## Install

In Claude Code, in the Code tab:

```
/plugin marketplace add crinaro/marketplace
/plugin install ai-readiness@crinaro-marketplace
```

Then open a new session on the project and type `/ai-readiness:coordinator`.

## How a run goes

1. **You start an assessment:** open a session on the project folder and ask Claude to start one (or type
   `/ai-readiness:coordinator`).

   *Calls:* `start`.

   <!-- begin step begin: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* Before you agree, it reads each file in sources and imports only to fingerprint
   it. Before you agree, it opens the project's two settings files, following a link, for key names and, of values,
   only whether a hook answers permission prompts; it counts the entries of five folders in the project's `.claude`
   folder; it opens git's index (a split one's shared part) and pointers (`.git`, `commondir`) of the nearest
   repository at or above the project, looking for a `.git` in each folder up to the root and opening each that is a
   file, following a link, and opens the `commondir` of a linked worktree the project is in; it lists an earlier
   assessment's folder above the project or in the main checkout, opening its ignore file and, if not ours, its
   `evidence/` files; it names the project's instruction files and `.mcp.json`, unopened, and of the session's
   worktree names its instruction files and counts its `rules`. What it opens before you agree it opens again whenever
   it starts or looks at your folders; with each call it lists `sources` and opens git's pointers again; when it
   records the account or the request, registers your files or takes an import, it lists `imports` again; when it
   registers your files and writes the report, it fingerprints each file in `sources` again, and for the report reads
   git's index; and in every phase it reads and writes its own files in the assessment folder: its ignore file, key,
   lock, record, names page and reports. Of any other file in its evidence or report folder it reads at most the first
   bytes, to tell that it is not one of its own, and opens none a system names from another file (`._` or `~$`); it
   names any other file in its evidence or report folder only if the name is one this plugin gives, one like a name
   the app or git takes instructions from, or a fixed one the system gives, such as `.DS_Store`, which it does not
   open. Before each call it signs, its hook reads the key and opens git's pointers (`.git`, `commondir`) in the
   project, in the folder the session works in, wherever that is, and in the folders above them, to tell whether the
   session's folder is a linked worktree of the project; only when the session's folder is a linked worktree of the
   project does a call carry a path: that worktree's root, which the hook signs and the helper holds in memory only.
   `start`, the one call the hook does not sign, carries no path, so it names and counts nothing of the session's
   worktree. Of what the project and the session's worktree load into the app, it keeps only names from the fixed
   lists it ships: of files and folders, matched in any case and kept as the project spells them; of settings keys and
   hook events, matched exactly; of environment names, matched in any case and kept in capitals or as a fixed
   beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude` folder
   hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only whether a hook
   answers permission prompts. The record also keeps the project folder's name, path and identity on disk; with your
   consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the project
   folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
   between two writes, the output folder's path and the file's identity before and after; with each look at the
   project and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry
   name in the five `.claude` folders it counts, every hook event name it does not know, and names too long or of
   characters it does not show; it writes that digest only in its record, where a guess at those names could be
   checked against it; it keeps your answers in its record as you give them, and each approval of their read-back,
   which shows each answer's first 100 characters. It is told the app's version as the app starts it, and keeps it
   with the account's confirmation. Without the scan, how Claude on this computer is set up is known only from the
   answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the app's
   version.
   <!-- end step begin -->

2. **You copy the files you choose** into `ai-readiness/sources/`.

   *Calls:* `consent_record`.

   <!-- begin step copy: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* Before you agree, Claude is told the files' number, formats and total size; it
   reads each file in sources and imports only to fingerprint it; it names only a refused copy named like one the app
   or git takes instructions from (in any case), this plugin's or the system's fixed one; it opens the project's two
   settings files, following a link, for key names and, of values, only whether a hook answers permission prompts; it
   counts the entries of five folders in the project's `.claude` folder; it opens git's index (a split one's shared
   part) and pointers (`.git`, `commondir`) of the nearest repository at or above the project, looking for a `.git` in
   each folder up to the root and opening each that is a file, following a link, and opens the `commondir` of a linked
   worktree the project is in; it lists an earlier assessment's folder above the project or in the main checkout,
   opening its ignore file and, if not ours, its `evidence/` files; it names the project's instruction files and
   `.mcp.json`, unopened, and of the session's worktree names its instruction files and counts its `rules`. After you
   agree, it names the files of sources and imports you agreed to and counts the others; before the account this
   session runs on is approved for this material, and again when it registers the files, it also opens each import you
   agreed to, checks the whole file's encoding, size, nesting and number lengths, and reads its first record (all of a
   summary): which plugin made it, when, and for which unit. What it opens before you agree it opens again whenever it
   starts or looks at your folders; with each call it lists `sources` and opens git's pointers again; when it records
   the account or the request, registers your files or takes an import, it lists `imports` again; when it registers
   your files and writes the report, it fingerprints each file in `sources` again, and for the report reads git's
   index; and in every phase it reads and writes its own files in the assessment folder: its ignore file, key, lock,
   record, names page and reports. Of any other file in its evidence or report folder it reads at most the first
   bytes, to tell that it is not one of its own, and opens none a system names from another file (`._` or `~$`); it
   names any other file in its evidence or report folder only if the name is one this plugin gives, one like a name
   the app or git takes instructions from, or a fixed one the system gives, such as `.DS_Store`, which it does not
   open. Before each call it signs, its hook reads the key and opens git's pointers (`.git`, `commondir`) in the
   project, in the folder the session works in, wherever that is, and in the folders above them, to tell whether the
   session's folder is a linked worktree of the project; only when the session's folder is a linked worktree of the
   project does a call carry a path: that worktree's root, which the hook signs and the helper holds in memory only.
   `start`, the one call the hook does not sign, carries no path, so it names and counts nothing of the session's
   worktree. Of what the project and the session's worktree load into the app, it keeps only names from the fixed
   lists it ships: of files and folders, matched in any case and kept as the project spells them; of settings keys and
   hook events, matched exactly; of environment names, matched in any case and kept in capitals or as a fixed
   beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude` folder
   hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only whether a hook
   answers permission prompts. The record also keeps the project folder's name, path and identity on disk; with your
   consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the project
   folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
   between two writes, the output folder's path and the file's identity before and after; with each look at the
   project and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry
   name in the five `.claude` folders it counts, every hook event name it does not know, and names too long or of
   characters it does not show; it writes that digest only in its record, where a guess at those names could be
   checked against it; it keeps your answers in its record as you give them, and each approval of their read-back,
   which shows each answer's first 100 characters. It is told the app's version as the app starts it, and keeps it
   with the account's confirmation. Without the scan, how Claude on this computer is set up is known only from the
   answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the app's
   version.
   <!-- end step copy -->

3. **You say which account and service this session runs on**, and whether that account is approved for this material. If
   it is not, or nobody knows, the assessment goes no further.

   *Calls:* `route_record`, `route_confirm`.

   <!-- begin step account: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and
   counts the others; before the account this session runs on is approved for this material, and again when it
   registers the files, it also opens each import you agreed to, checks the whole file's encoding, size, nesting and
   number lengths, and reads its first record (all of a summary): which plugin made it, when, and for which unit. Once
   the account this session runs on is approved and confirmed, it reads the files you agreed to for what they say. Of
   a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text,
   document properties, charts, text in drawings, a formula's text, of which it reads the value last calculated, or
   any other part it counts as left out, and reads their text only to search it for secrets; embedded objects, images
   and a chunk of another format that is itself an archive it only counts; it says how many parts it left out in the
   result of registering the files, before any agent reads them. Of an import, it parses every line, checks its keys
   and searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and `question`
   events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters at a
   time, and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in
   its record the findings and, of each passage of your files they cite, its page, place and digest and, unless
   role-only mode is on, its words; in role-only mode it keeps no owner's name either. What it opens before you agree
   it opens again whenever it starts or looks at your folders; with each call it lists `sources` and opens git's
   pointers again; when it records the account or the request, registers your files or takes an import, it lists
   `imports` again; when it registers your files and writes the report, it fingerprints each file in `sources` again,
   and for the report reads git's index; and in every phase it reads and writes its own files in the assessment
   folder: its ignore file, key, lock, record, names page and reports. Of any other file in its evidence or report
   folder it reads at most the first bytes, to tell that it is not one of its own, and opens none a system names from
   another file (`._` or `~$`); it names any other file in its evidence or report folder only if the name is one this
   plugin gives, one like a name the app or git takes instructions from, or a fixed one the system gives, such as
   `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key and opens git's pointers
   (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is, and in the folders
   above them, to tell whether the session's folder is a linked worktree of the project; only when the session's
   folder is a linked worktree of the project does a call carry a path: that worktree's root, which the hook signs and
   the helper holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names and
   counts nothing of the session's worktree. Of what the project and the session's worktree load into the app, it
   keeps only names from the fixed lists it ships: of files and folders, matched in any case and kept as the project
   spells them; of settings keys and hook events, matched exactly; of environment names, matched in any case and kept
   in capitals or as a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands`
   folders of a `.claude` folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of
   values, only whether a hook answers permission prompts. The record also keeps the project folder's name, path and
   identity on disk; with your consent, the names of the files you agreed to, the folder's name again and its kind (a
   project folder, the project folder behind a temporary copy, or a linked worktree that can be removed); and, if its
   record file is replaced between two writes, the output folder's path and the file's identity before and after; with
   each look at the project and the session's worktree it keeps a digest of what it found, names it does not keep
   included: every entry name in the five `.claude` folders it counts, every hook event name it does not know, and
   names too long or of characters it does not show; it writes that digest only in its record, where a guess at those
   names could be checked against it; it keeps your answers in its record as you give them, and each approval of their
   read-back, which shows each answer's first 100 characters. It is told the app's version as the app starts it, and
   keeps it with the account's confirmation. Without the scan, how Claude on this computer is set up is known only
   from the answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the
   app's version.
   <!-- end step account -->

4. **You name the request and its sponsor**, and say what each file is (a policy, a log extract, a test result, a
   configuration export, or a record of the work such as an export of requests with dates), the period it covers and
   when it was last changed. Only you can say that a file shows something working.

   *Calls:* `scope_record`, `sources_describe`.

   <!-- begin step request: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and
   counts the others; before the account this session runs on is approved for this material, and again when it
   registers the files, it also opens each import you agreed to, checks the whole file's encoding, size, nesting and
   number lengths, and reads its first record (all of a summary): which plugin made it, when, and for which unit. Once
   the account this session runs on is approved and confirmed, it reads the files you agreed to for what they say. Of
   a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text,
   document properties, charts, text in drawings, a formula's text, of which it reads the value last calculated, or
   any other part it counts as left out, and reads their text only to search it for secrets; embedded objects, images
   and a chunk of another format that is itself an archive it only counts; it says how many parts it left out in the
   result of registering the files, before any agent reads them. Of an import, it parses every line, checks its keys
   and searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and `question`
   events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters at a
   time, and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in
   its record the findings and, of each passage of your files they cite, its page, place and digest and, unless
   role-only mode is on, its words; in role-only mode it keeps no owner's name either. What it opens before you agree
   it opens again whenever it starts or looks at your folders; with each call it lists `sources` and opens git's
   pointers again; when it records the account or the request, registers your files or takes an import, it lists
   `imports` again; when it registers your files and writes the report, it fingerprints each file in `sources` again,
   and for the report reads git's index; and in every phase it reads and writes its own files in the assessment
   folder: its ignore file, key, lock, record, names page and reports. Of any other file in its evidence or report
   folder it reads at most the first bytes, to tell that it is not one of its own, and opens none a system names from
   another file (`._` or `~$`); it names any other file in its evidence or report folder only if the name is one this
   plugin gives, one like a name the app or git takes instructions from, or a fixed one the system gives, such as
   `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key and opens git's pointers
   (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is, and in the folders
   above them, to tell whether the session's folder is a linked worktree of the project; only when the session's
   folder is a linked worktree of the project does a call carry a path: that worktree's root, which the hook signs and
   the helper holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names and
   counts nothing of the session's worktree. Of what the project and the session's worktree load into the app, it
   keeps only names from the fixed lists it ships: of files and folders, matched in any case and kept as the project
   spells them; of settings keys and hook events, matched exactly; of environment names, matched in any case and kept
   in capitals or as a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands`
   folders of a `.claude` folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of
   values, only whether a hook answers permission prompts. The record also keeps the project folder's name, path and
   identity on disk; with your consent, the names of the files you agreed to, the folder's name again and its kind (a
   project folder, the project folder behind a temporary copy, or a linked worktree that can be removed); and, if its
   record file is replaced between two writes, the output folder's path and the file's identity before and after; with
   each look at the project and the session's worktree it keeps a digest of what it found, names it does not keep
   included: every entry name in the five `.claude` folders it counts, every hook event name it does not know, and
   names too long or of characters it does not show; it writes that digest only in its record, where a guess at those
   names could be checked against it; it keeps your answers in its record as you give them, and each approval of their
   read-back, which shows each answer's first 100 characters. It is told the app's version as the app starts it, and
   keeps it with the account's confirmation. Without the scan, how Claude on this computer is set up is known only
   from the answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the
   app's version.
   <!-- end step request -->

5. **You answer the questions**, one exchange at a time, in the chat: each step of the path, each system and team on it,
   then information handling and the environment around it. "Nobody", "nothing" and "I don't know" are answers.

   *Calls:* `answer_record`, `answers_read_back`, `answer_demonstration`, `subjects_confirm`, `subject_add_late`, `scan_choice`, `scan_confirm`.

   <!-- begin step answer: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and
   counts the others; before the account this session runs on is approved for this material, and again when it
   registers the files, it also opens each import you agreed to, checks the whole file's encoding, size, nesting and
   number lengths, and reads its first record (all of a summary): which plugin made it, when, and for which unit. Once
   the account this session runs on is approved and confirmed, it reads the files you agreed to for what they say. Of
   a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text,
   document properties, charts, text in drawings, a formula's text, of which it reads the value last calculated, or
   any other part it counts as left out, and reads their text only to search it for secrets; embedded objects, images
   and a chunk of another format that is itself an archive it only counts; it says how many parts it left out in the
   result of registering the files, before any agent reads them. Of an import, it parses every line, checks its keys
   and searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and `question`
   events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters at a
   time, and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in
   its record the findings and, of each passage of your files they cite, its page, place and digest and, unless
   role-only mode is on, its words; in role-only mode it keeps no owner's name either; the report quotes nothing of
   your files and gives roles, and an owner where a source gives one, none in role-only mode; its first page counts
   what was read, refused, unconfirmed, disputed and not checked, and says that the session recorded your approvals;
   the evidence file prints the cited words the record keeps. If you choose the configuration scan, it counts what up
   to five configuration files set and returns the counts to this conversation and your model provider: of yours, it
   opens `~/.claude/settings.json`, and `~/.claude.json` whole, in memory, using only its MCP server lists for you and
   this project or its worktree; of the project, it opens `.mcp.json`, `.claude/settings.json` and
   `.claude/settings.local.json`; it changes none of the files it scans; in the configuration files it scans it counts
   only settings sources, MCP servers, plugins, hooks, model-route settings, a key helper among them, and permission
   settings; of `CLAUDE_CONFIG_DIR` it notes only whether it is set, and if it is, it opens neither
   `~/.claude/settings.json` nor `~/.claude.json`; it reads no server or hook a plugin adds, and not the desktop app's
   own configuration file or its choice of provider, managed settings or managed MCP files, or settings given when
   Claude Code is started. If you scan, it writes the names of the MCP servers, plugins and hooks it counts only in
   the assessment's `evidence/` folder and prints them only in a report about just you; it keeps a hook by its event
   and matcher and no hook's command; each name it keeps, the scan's and the account's alike, is in one form of its
   characters, an ideographic full stop between two ASCII letters, digits or hyphens read as a dot, and cut to 60,
   with each URL, email address (`x@localhost` too), IP address, path (`owner/repo.git` too, each up to its first
   space but for a `)` or `]` closing it there), and host with a port, a path, a query, a `#` or `www.` shown as its
   kind, a host or a file alone, two parts such as `owner/repo`, a word after `@` and four numbers led by a letter or
   a dot (`v1.2.3.4`) kept as typed, and one the secret search finds not shown; before you mark each line it found in
   or out, in one list, it names what is behind each line on the page `evidence/scan-names.html`, which it writes
   again each time, and only the lines you mark in go into the report. If you choose the scan, it keeps up to 40 of
   the names of your Claude account's connectors that the session sends it, shown as the scan's names are, a repeat
   dropped, and counts the rest; it writes them only in the assessment's `evidence/` folder and prints them only in a
   report about just you, and for a group prints only how many; it holds them in memory until you choose, and if you
   skip the scan it keeps none. What it opens before you agree it opens again whenever it starts or looks at your
   folders; with each call it lists `sources` and opens git's pointers again; when it records the account or the
   request, registers your files or takes an import, it lists `imports` again; when it registers your files and writes
   the report, it fingerprints each file in `sources` again, and for the report reads git's index; and in every phase
   it reads and writes its own files in the assessment folder: its ignore file, key, lock, record, names page and
   reports. Of any other file in its evidence or report folder it reads at most the first bytes, to tell that it is
   not one of its own, and opens none a system names from another file (`._` or `~$`); it names any other file in its
   evidence or report folder only if the name is one this plugin gives, one like a name the app or git takes
   instructions from, or a fixed one the system gives, such as `.DS_Store`, which it does not open. Before each call
   it signs, its hook reads the key and opens git's pointers (`.git`, `commondir`) in the project, in the folder the
   session works in, wherever that is, and in the folders above them, to tell whether the session's folder is a linked
   worktree of the project; only when the session's folder is a linked worktree of the project does a call carry a
   path: that worktree's root, which the hook signs and the helper holds in memory only. `start`, the one call the
   hook does not sign, carries no path, so it names and counts nothing of the session's worktree. Of what the project
   and the session's worktree load into the app, it keeps only names from the fixed lists it ships: of files and
   folders, matched in any case and kept as the project spells them; of settings keys and hook events, matched
   exactly; of environment names, matched in any case and kept in capitals or as a fixed beginning and a star; it
   keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude` folder hold, to four levels, and
   its `skills` and `hooks` folders at their top, and, of values, only whether a hook answers permission prompts. The
   record also keeps the project folder's name, path and identity on disk; with your consent, the names of the files
   you agreed to, the folder's name again and its kind (a project folder, the project folder behind a temporary copy,
   or a linked worktree that can be removed); and, if its record file is replaced between two writes, the output
   folder's path and the file's identity before and after; with each look at the project and the session's worktree it
   keeps a digest of what it found, names it does not keep included: every entry name in the five `.claude` folders it
   counts, every hook event name it does not know, and names too long or of characters it does not show; it writes
   that digest only in its record, where a guess at those names could be checked against it; it keeps your answers in
   its record as you give them, and each approval of their read-back, which shows each answer's first 100 characters.
   It is told the app's version as the app starts it, and keeps it with the account's confirmation. Without the scan,
   how Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2 (g), from what it
   takes of the project before you agree, and from the app's version.
   <!-- end step answer -->

6. **Eleven agents read, write findings and challenge each other:** one plans the questions, one maps the path, four
   write findings, two challenge them, one checks every finding against its sources, one drafts sentences for the report
   and one reads the draft as a busy executive would. The program keeps the order of work, counts, and writes the fixed text.
7. **You confirm or dispute the findings yourself**, one at a time or, for findings of one topic, as a group; your own
   words are needed only for a dispute.

   *Calls:* `confirm`, `decide`, `confirm_group`.

   <!-- begin step confirm: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
   *From "What it opens, and when":* After you agree, it names the files of sources and imports you agreed to and
   counts the others; before the account this session runs on is approved for this material, and again when it
   registers the files, it also opens each import you agreed to, checks the whole file's encoding, size, nesting and
   number lengths, and reads its first record (all of a summary): which plugin made it, when, and for which unit. Once
   the account this session runs on is approved and confirmed, it reads the files you agreed to for what they say. Of
   a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text,
   document properties, charts, text in drawings, a formula's text, of which it reads the value last calculated, or
   any other part it counts as left out, and reads their text only to search it for secrets; embedded objects, images
   and a chunk of another format that is itself an archive it only counts; it says how many parts it left out in the
   result of registering the files, before any agent reads them. Of an import, it parses every line, checks its keys
   and searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and `question`
   events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters at a
   time, and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in
   its record the findings and, of each passage of your files they cite, its page, place and digest and, unless
   role-only mode is on, its words; in role-only mode it keeps no owner's name either. What it opens before you agree
   it opens again whenever it starts or looks at your folders; with each call it lists `sources` and opens git's
   pointers again; when it records the account or the request, registers your files or takes an import, it lists
   `imports` again; when it registers your files and writes the report, it fingerprints each file in `sources` again,
   and for the report reads git's index; and in every phase it reads and writes its own files in the assessment
   folder: its ignore file, key, lock, record, names page and reports. Of any other file in its evidence or report
   folder it reads at most the first bytes, to tell that it is not one of its own, and opens none a system names from
   another file (`._` or `~$`); it names any other file in its evidence or report folder only if the name is one this
   plugin gives, one like a name the app or git takes instructions from, or a fixed one the system gives, such as
   `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key and opens git's pointers
   (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is, and in the folders
   above them, to tell whether the session's folder is a linked worktree of the project; only when the session's
   folder is a linked worktree of the project does a call carry a path: that worktree's root, which the hook signs and
   the helper holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names and
   counts nothing of the session's worktree. Of what the project and the session's worktree load into the app, it
   keeps only names from the fixed lists it ships: of files and folders, matched in any case and kept as the project
   spells them; of settings keys and hook events, matched exactly; of environment names, matched in any case and kept
   in capitals or as a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands`
   folders of a `.claude` folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of
   values, only whether a hook answers permission prompts. The record also keeps the project folder's name, path and
   identity on disk; with your consent, the names of the files you agreed to, the folder's name again and its kind (a
   project folder, the project folder behind a temporary copy, or a linked worktree that can be removed); and, if its
   record file is replaced between two writes, the output folder's path and the file's identity before and after; with
   each look at the project and the session's worktree it keeps a digest of what it found, names it does not keep
   included: every entry name in the five `.claude` folders it counts, every hook event name it does not know, and
   names too long or of characters it does not show; it writes that digest only in its record, where a guess at those
   names could be checked against it; it keeps your answers in its record as you give them, and each approval of their
   read-back, which shows each answer's first 100 characters. It is told the app's version as the app starts it, and
   keeps it with the account's confirmation. Without the scan, how Claude on this computer is set up is known only
   from the answers to questions 1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the
   app's version.
   <!-- end step confirm -->

8. **The report is written**, and the plugin tells you where it is.

**What it asks of you:** 51 approvals and 44 exchanges (88 questions) in one measured run, of an invented organization
whose path has 2 steps, 2 systems and 1 agent team; a longer path asks for more. A run starts about 38
to 44 agent jobs. Time and model use **have not been measured** (see "What has and has not been run"). You can stop at
any time and come back in a new session on the same folder; you confirm the account again each session.

**How to approve.** Each decision you make arrives as the app's own approval prompt, except two recorded with no prompt
from your answer, on the card or in the conversation: the request with its sponsor, and the end of your part. Read each prompt, approve **one call
at a time**, and **take no lasting grant**. Do not switch the app to a mode that stops asking.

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

### What it says before you agree

These are its statements about what it reads and keeps, in the words it uses. They are also why a folder made only for the
assessment is recommended.

<!-- begin generated block consent: rendered from reference/fixedtext.json, do not edit by hand -->
Each statement is marked with where you see it. Before you agree, the plugin also says, with this run's own values,
whether an earlier assessment was found, and where, the name of the project a copied folder came from, the names of
the instruction files and settings the project loads, a warning when the XML reader is old and how far the folder can
be kept to you.

The assessment folder is inside your project, so any session, program or search that opens this project can read what
you copy there; a project made for this assessment is better. If you copy documents into the assessment folder, copy
only ones that hold no passwords, keys, tokens or customer records, and do not type any. A check looks for them and
will miss some. What you type here is in this conversation's transcript, and your AI provider processes it, whether or
not the check refuses it. Deleting the assessment removes the files this plugin wrote in the folder, but keeps its
ignore file while your copies are there, and lists any it could not, naming those it made; it leaves the copies you
put there, and copies kept by sync, backups, this conversation's transcript or your AI provider. The session records
your answers as you give them and, at the end of each topic, shows you the start of each for your approval; an
approval does not prove to anyone else that you saw it. *(Shown before you agree.)*

- The project folder is (the one you opened). Copies of the files you choose go in one place in it: (printed when the
  assessment starts). A summary of another assessment goes in the folder imports beside it. *(Shown before you
  agree.)*
- Check each file in sources and imports before you agree. *(Shown before you agree.)*
- Do not choose a file that holds passwords, keys or records about individual customers. The helper refuses the ones
  it recognizes, and it misses some. *(This page only.)*
- What you type is in the app's transcript of this conversation before the helper can refuse it. *(Shown when it
  applies.)*
- Each time the app asks you to allow something, read it and click Allow once. Never choose an option that says always
  or don't ask again. Its last lines are the plugin's technical checks; ignore them. *(Shown before you agree.)*
- You said this folder is synced, or that you do not know. Two computers could then write to one assessment, and the
  key and a map of weaknesses are copied elsewhere. *(Shown when it applies.)*
- We recommend a project folder made only for this assessment, and do not require one: in a working project, its
  instructions and hooks are already loaded, and any other session, tool or build there can read what is written.
  *(This page only.)*

<!-- end generated block consent -->

### What it opens, and when

This is the one statement of what the helper opens, phase by phase. Tests hold it to every file and folder the helper and
its hook touch, in four whole runs (a group with the scan and the deletion, a group without the scan, a
quick group, and just you) on a project with each thing listed here but a split index, a refused copy named like an instruction file and an
earlier assessment whose ignore file is not ours, in a linked worktree; outside
the scratch folder the runs are given, only Python's own files and the plugin's code and reference files are opened. They see each look at a name, but not a
session working in a linked worktree, another path no run takes, or the twelve acts and writes no run takes:
`answer_demonstration`, `challenge_rejoin`, `confirm_group`, `decide`, `dispatch_close`, `dispatch_give_up`,
`finding_revise`, `group_take_out`, `instruction_report`, `owner_accept`, `report_return`, `subject_add_late`.

<!-- begin generated block reads: rendered from reference/fixedtext.json, do not edit by hand -->
- Before you agree, Claude is told the files' number, formats and total size; it reads each file in sources and
  imports only to fingerprint it; it names only a refused copy named like one the app or git takes instructions from
  (in any case), this plugin's or the system's fixed one; it opens the project's two settings files, following a link,
  for key names and, of values, only whether a hook answers permission prompts; it counts the entries of five folders
  in the project's `.claude` folder; it opens git's index (a split one's shared part) and pointers (`.git`,
  `commondir`) of the nearest repository at or above the project, looking for a `.git` in each folder up to the root
  and opening each that is a file, following a link, and opens the `commondir` of a linked worktree the project is in;
  it lists an earlier assessment's folder above the project or in the main checkout, opening its ignore file and, if
  not ours, its `evidence/` files; it names the project's instruction files and `.mcp.json`, unopened, and of the
  session's worktree names its instruction files and counts its `rules`. *(Shown before you agree.)*
- After you agree, it names the files of sources and imports you agreed to and counts the others; before the account
  this session runs on is approved for this material, and again when it registers the files, it also opens each import
  you agreed to, checks the whole file's encoding, size, nesting and number lengths, and reads its first record (all
  of a summary): which plugin made it, when, and for which unit. *(This page only.)*
- Once the account this session runs on is approved and confirmed, it reads the files you agreed to for what they say.
  Of a Word or Excel file it gives no agent hidden sheets, rows and columns, comments, tracked changes, hidden text,
  document properties, charts, text in drawings, a formula's text, of which it reads the value last calculated, or any
  other part it counts as left out, and reads their text only to search it for secrets; embedded objects, images and a
  chunk of another format that is itself an archive it only counts; it says how many parts it left out in the result
  of registering the files, before any agent reads them. Of an import, it parses every line, checks its keys and
  searches the whole file for secrets; of another plugin's record it keeps only `source`, `answer` and `question`
  events and counts the rest. An agent reads pages of your sources by name, at most about 20,000 characters at a time,
  and the report's writer and its reader see only confirmed and disputed findings and no source. It keeps in its
  record the findings and, of each passage of your files they cite, its page, place and digest and, unless role-only
  mode is on, its words; in role-only mode it keeps no owner's name either; the report quotes nothing of your files
  and gives roles, and an owner where a source gives one, none in role-only mode; its first page counts what was read,
  refused, unconfirmed, disputed and not checked, and says that the session recorded your approvals; the evidence file
  prints the cited words the record keeps. If you choose the configuration scan, it counts what up to five
  configuration files set and returns the counts to this conversation and your model provider: of yours, it opens
  `~/.claude/settings.json`, and `~/.claude.json` whole, in memory, using only its MCP server lists for you and this
  project or its worktree; of the project, it opens `.mcp.json`, `.claude/settings.json` and
  `.claude/settings.local.json`; it changes none of the files it scans; in the configuration files it scans it counts
  only settings sources, MCP servers, plugins, hooks, model-route settings, a key helper among them, and permission
  settings; of `CLAUDE_CONFIG_DIR` it notes only whether it is set, and if it is, it opens neither
  `~/.claude/settings.json` nor `~/.claude.json`; it reads no server or hook a plugin adds, and not the desktop app's
  own configuration file or its choice of provider, managed settings or managed MCP files, or settings given when
  Claude Code is started. If you scan, it writes the names of the MCP servers, plugins and hooks it counts only in the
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
  just you, and for a group prints only how many; it holds them in memory until you choose, and if you skip the scan
  it keeps none. *(This page only.)*
- What it opens before you agree it opens again whenever it starts or looks at your folders; with each call it lists
  `sources` and opens git's pointers again; when it records the account or the request, registers your files or takes
  an import, it lists `imports` again; when it registers your files and writes the report, it fingerprints each file
  in `sources` again, and for the report reads git's index; and in every phase it reads and writes its own files in
  the assessment folder: its ignore file, key, lock, record, names page and reports. Of any other file in its evidence
  or report folder it reads at most the first bytes, to tell that it is not one of its own, and opens none a system
  names from another file (`._` or `~$`); it names any other file in its evidence or report folder only if the name is
  one this plugin gives, one like a name the app or git takes instructions from, or a fixed one the system gives, such
  as `.DS_Store`, which it does not open. Before each call it signs, its hook reads the key and opens git's pointers
  (`.git`, `commondir`) in the project, in the folder the session works in, wherever that is, and in the folders above
  them, to tell whether the session's folder is a linked worktree of the project; only when the session's folder is a
  linked worktree of the project does a call carry a path: that worktree's root, which the hook signs and the helper
  holds in memory only. `start`, the one call the hook does not sign, carries no path, so it names and counts nothing
  of the session's worktree. Of what the project and the session's worktree load into the app, it keeps only names
  from the fixed lists it ships: of files and folders, matched in any case and kept as the project spells them; of
  settings keys and hook events, matched exactly; of environment names, matched in any case and kept in capitals or as
  a fixed beginning and a star; it keeps how many entries the `rules`, `agents` and `commands` folders of a `.claude`
  folder hold, to four levels, and its `skills` and `hooks` folders at their top, and, of values, only whether a hook
  answers permission prompts. The record also keeps the project folder's name, path and identity on disk; with your
  consent, the names of the files you agreed to, the folder's name again and its kind (a project folder, the project
  folder behind a temporary copy, or a linked worktree that can be removed); and, if its record file is replaced
  between two writes, the output folder's path and the file's identity before and after; with each look at the project
  and the session's worktree it keeps a digest of what it found, names it does not keep included: every entry name in
  the five `.claude` folders it counts, every hook event name it does not know, and names too long or of characters it
  does not show; it writes that digest only in its record, where a guess at those names could be checked against it;
  it keeps your answers in its record as you give them, and each approval of their read-back, which shows each
  answer's first 100 characters. It is told the app's version as the app starts it, and keeps it with the account's
  confirmation. Without the scan, how Claude on this computer is set up is known only from the answers to questions
  1a, 1b and 12.2 (g), from what it takes of the project before you agree, and from the app's version. *(This page
  only.)*

<!-- end generated block reads -->

## What it reads, and what it cannot see

**Files:** `.docx`, `.xlsx`, `.txt`, `.md`, `.csv` and `.json` copied into `ai-readiness/sources/`: at most 40 files,
10 MB each, 60 MB together and about 300,000 characters of text. A PDF, an image or a macro-enabled file is refused with
the reason. Word and Excel files go through Python's standard library behind checks that refuse oversized, nested or tampered
files; what of them is left aside is under "What it opens, and when". **Not detected:** text hidden by color or size,
and text inside images. The report's limits list every refusal, and every part left aside.

**If you choose the scan:** how Claude Code on this computer is set up
([what it sees](docs/user/what-it-sees.md)). Which files are opened, what is kept of them and of the connectors of your
Claude account, and when, is under "What it opens, and when".

**Answers** you type are sources too, with the role of who gave them and the date. **Another assessment's summary** can be
copied into `ai-readiness/imports/` as JSON or JSON Lines; it stands as data only, never becomes a finding here, and is refused when
older than 90 days, dated in the future, from another organization, or not in the published format
(`docs/user/schemas.md`).

**Secrets and customers' records** are looked for in every file, answer and report before anything is stored, and the
whole file or answer is refused when one is found, with its file, line and rule, never the value. The list of what is
covered and what is not is in `docs/user/what-it-sees.md`. It misses some of what it covers: on a set of invented items
made for this purpose, **it missed 8 on our 69 invented items and refused wrongly 5 on our 41 invented items**. Those numbers
describe that set and nothing else. Describe colleagues by role, not by name; a role-only mode can be turned on before the labels are
confirmed, and what it leaves out is under "What it opens, and when".

## Where the files go

Everything the plugin writes is inside the project folder, in `ai-readiness/`:

| folder | what is in it |
|---|---|
| `.gitignore` | made first; tells git to ignore the whole folder, itself included |
| `sources/` | your copies of the files you chose; the plugin never changes them |
| `imports/` | a summary of another assessment, if you copy one in |
| `evidence/` | `run-1.jsonl` (the record of this run), a signing key, a lock file and, if you chose the scan, `scan-names.html` (the names behind its lines) |
| `report/` | the report and the evidence file |

<!-- begin generated block where: rendered from reference/fixedtext.json, do not edit by hand -->
Everything this assessment writes is in the folder ai-readiness inside your project folder (the one you opened), on
the computer this session runs on: (printed when the assessment starts). *(Shown before you agree.)*

Your report is written. In Finder, File Explorer or your file manager, open the folder above, then report, and
double-click the report file (for a session on another computer, copy it from there first). To keep a copy, print it
to PDF. *(Shown when it applies.)*

**If the app works in a worktree**

- This session works in a temporary copy of the project. The report is in the project folder itself, not in that copy,
  so archiving this session does not delete it, and this session's own file list does not show it. *(Shown when it
  applies.)*
- This folder is a linked worktree: a second copy of your project that git or this app can remove. Archiving the
  session or tidying up old copies can delete it without asking you. Before you archive, copy the report file
  somewhere you keep things. Better: stop here and start again on the project folder itself, with Worktree turned off.
  *(Shown before you agree.)*
- Copying the evidence file as well is up to you. It is a map of weaknesses. *(Shown when it applies.)*

**How the folder is guarded**

- On macOS a link is refused when it is seen, refused again by the system as the file opens, and compared by identity
  afterward. *(This page only.)*
- On Windows a link, a junction or a mount point is refused when it is seen, and identity is compared once the file is
  open. *(This page only.)*
- On Windows the folder is limited to you and administrators only where a Python that can do that created it;
  otherwise it has whatever access the project has. *(This page only.)*
- On both systems: every folder on the way to a file is checked before and after it is read, a file that changed since
  you agreed is refused, a file with a second name on disk is refused, and size and time have limits. *(This page
  only.)*
- Opening a file that exists only in the cloud may make a sync program download it. *(Shown when it applies.)*

**The evidence file**

- This file is a map of weaknesses. It holds what people answered, by role. Delete it by the deletion date it
  proposes. *(Shown when it applies.)*
- The evidence file is kept apart from the report. Share it only with someone who needs it. *(Shown when it applies.)*

<!-- end generated block where -->

A file at `docs/user/your-files.md` describes each file and what happens if the folder is lost.

### If your project uses git

If git already tracks the folder, the plugin refuses; what it opens of git's, and when, is under "What it opens, and
when".
**Ignoring is not protection:**

<!-- begin generated block git: rendered from reference/fixedtext.json, do not edit by hand -->
Git is told to ignore this folder. That does not cover a forced add; a clean-up that removes ignored files, which
deletes it; a stash of everything, which moves it; switching to a commit that tracks it, which overwrites it; a
.worktreeinclude file with a broad pattern, which copies the evidence and the key into each new worktree; other
version control; or anything that copies the project without asking git, such as a container build, a deploy, a dev
server, a zip, a backup or a sync. *(In the report.)*

<!-- end generated block git -->

### When it will not start

<!-- begin generated block refusals: rendered from reference/fixedtext.json, do not edit by hand -->
- This project already has a folder of that name that this plugin did not make. Rename it, or use another project.
  *(Shown before you agree.)*
- Git already tracks this folder: remove it from git, or use another project. *(Shown before you agree.)*
- This project's settings have a hook that can answer the app's permission prompts, so a consent or a confirmation
  could be recorded with nobody looking. A project made only for this assessment works; or remove that hook and open a
  new session. *(Shown before you agree.)*
- A settings file of this project (named when it happens) could not be opened or read, is larger than the helper
  reads, or is not a JSON object it can read, so whether it could answer the app's permission prompts cannot be told.
  A project made only for this assessment works; or fix that file and open a new session. *(Shown before you agree.)*

<!-- end generated block refusals -->

## What this does not cover

These are the limits, in plain words. **None of this is a promise that the plugin stops these things; it makes them visible, and keeps the rest of the work in code that checks it.**

<!-- begin generated block limits: rendered from reference/fixedtext.json, do not edit by hand -->
Each limit is marked with where you see it. Before you agree, the plugin shows the data statement below, the sentence
on Windows protections and a one-line list of what is not covered.

**Who is at the keyboard and who is the model**

- The main conversation keeps every tool the app gives it. It can read the sources, the evidence and the key without a
  shell, and change them with one. *(In the report.)*
- So can any other session, extension, search or program opened on this project or run as you, and another
  administrator of the computer. *(In the report.)*
- Opening the report through Claude puts its text in the conversation, where nothing marks it as data. *(In the
  report.)*
- The session types your answers, the roles and the words of each act, and could invent them. It writes each agent's
  prompt, can add to it or resume an agent with new text, and picks the model. *(In the report.)*
- With control of the screen or a browser it may be able to press the app's own approval. A program that embeds the
  app, or a change you made to it, can answer a prompt or let through a call our hook refused. *(In the report.)*
- The app may offer a lasting grant on a prompt. Taken once in a test, the next prompt still asked; that is one try,
  so take none. *(In the report.)*
- The plugin's hook lets every call of Claude's and of its agents through without a prompt, in this session and every
  later one; the helper refuses each, but `start` and three calls that only read, until you have agreed and the work
  has reached its stage. Every act of yours asks, except the request with its sponsor and the end of your part, which
  are recorded from your answer on a card. *(In the report.)*
- An instruction hidden in a document can reach the conversation through an agent's last line. *(In the report.)*

**What the project already loaded**

- The project's instructions, settings, hooks and servers were loaded before this began. Before you agree, it names
  the project's instruction files and `.mcp.json`, unopened, and of the session's worktree names its instruction files
  and counts its `rules`; it opens the project's two settings files, following a link, for key names and, of values,
  only whether a hook answers permission prompts. If you choose the configuration scan, it counts what up to five
  configuration files set and returns the counts to this conversation and your model provider: of the project, it
  opens `.mcp.json`, `.claude/settings.json` and `.claude/settings.local.json`. A hook of theirs can add text as an
  agent starts, read the key and so pose as another caller, or answer a prompt. *(In the report, in words for what the
  run found.)*
- Instruction files in folders above, your own and managed ones load as well. *(In the report.)*
- Hooks of other plugins and of yours see each call to the helper, and may answer its prompts. *(In the report.)*

**Where the evidence can go**

- Git ignores the folder unless somebody forces it, and a git clean-up can delete it. A build, a deploy or a backup of
  the project takes it along. *(In the report.)*
- The assessment's files are not signed. A copy of its folder in another project can be continued there without asking
  you to agree again. *(In the report.)*
- The plugin's helper opens no network socket and the plugin sends nothing to Crinaro; the host application and its
  model provider process what the model reads, under the arrangement of the account this session runs under, which may
  be a personal account and not an organization's. *(Shown before you agree; in the report.)*
- The system fetches each file the helper reads. Where the project is on a network drive or share, or its `.git` file
  or link, or git's `commondir` file, points to a folder elsewhere, reading it can reach the network. *(In the
  report.)*
- On Windows the folder may be as open as the project is. *(In the report.)*
- The app keeps transcripts and large results, and the computer may index the folder. *(In the report.)*

**What the findings rest on**

- Every source was chosen and supplied by the organization assessed, and may be incomplete, out of date or staged.
  *(In the report.)*
- Answers, confirmations, owner acceptances and roles are the word of whoever or whatever answered and are not bound
  to a named person. *(In the report.)*
- Consent, the choice of just you or a group, the yes to the configuration scan, each scan item confirmed, the account
  this session ran under, each source's classification, the subject list, each read-back, owner acceptance,
  confirmation, dispute and decision in this report were recorded by the AI session as acts the host was asked to
  prompt for (N), and the words in each were typed by the session. This report cannot show who answered a prompt, or
  that anyone did. *(In the report.)*
- Where few people work, a role title can point to one of them. *(In the report.)*
- If the person running the assessment chooses the configuration scan, it counts what up to five configuration files
  set and returns the counts to this conversation and your model provider; which files, and what it keeps, is under
  "What it opens, and when". Connectors of the Claude account are in none of those files. *(This page only.)*
- Without the scan, how Claude on this computer is set up is known only from the answers to questions 1a, 1b and 12.2
  (g), from what it takes of the project before you agree, and from the app's version. *(This page only.)*
- The search for secrets and customer records misses some. *(In the report.)*
- The agents run on models of one family. *(In the report.)*
- They are independent of each other's context and brief, not of each other's judgment, and can share an error. *(In
  the report.)*
- The challengers are set to another model tier than the assessors. The app does not tell the helper which model ran.
  *(In the report.)*
- Which model tier and provider an agent runs on is set, and nothing enforces it. *(In the report.)*
- Two agents that agree prove nothing by agreeing. A finding rests on the check of its sources and on a person's
  confirmation. *(In the report.)*
- A result describes the sources that were supplied. It is no audit, and no opinion on anybody's obligations. *(In the
  report.)*

**Advisors**

- An advisor keeps no copy of the evidence file, and keeps a copy of the report only under a written agreement with
  the client naming the period. *(In the report.)*
- The plugin cannot enforce this. *(In the report.)*
- What an advisor may keep is a matter of that advisor's agreement with the client. *(In the report.)*

Leave the app set to ask you before it acts. *(In the report.)*

<!-- end generated block limits -->

## Deleting what it wrote

Type `/ai-readiness:delete-assessment`. The plugin lists what it wrote, says what would go, and asks you to approve one
call. It deletes the evidence, the reports, the key and the lock. It leaves **your own copies** in `sources/` and
`imports/` alone, and the `.gitignore` while those copies are there. Copy a report first if you want to keep it: deletion
cannot be undone from here.

*Calls:* `delete_all`.

<!-- begin step delete: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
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
<!-- end step delete -->

<!-- begin generated block delete: rendered from reference/fixedtext.json, do not edit by hand -->
Deleting here does not reach: *(Shown when it applies.)*

- what a sync program has already copied *(Shown when it applies.)*
- backups of this folder or this computer *(Shown when it applies.)*
- the app's transcripts of this conversation and of the agents *(Shown when it applies.)*
- what the model provider keeps, for as long as that account's terms say *(Shown when it applies.)*
- any copy a build, a deploy or git itself has taken, such as a forced add or a stash *(Shown when it applies.)*

<!-- end generated block delete -->

## What has and has not been run

Tried: the plugin's own tests, on macOS; one hands-on session in the Code tab in auto mode that showed the approval
prompt appearing on each call that asks you; and three checks by hand in the Code tab on 2026-12-09, on the 0.1.0 release build, all
passed: in default mode the consent act asked; the app offered a lasting grant, and after it was taken the next act
still asked; in bypass-permissions mode the act still asked. That is one try of each, on macOS.
**Not run yet, so no result is claimed for any of it:**

- **M0, by hand:** whether the plugin's agents are refused a shell and a web fetch; what the project's own hooks can
  answer; a scheduled session; a missing interpreter; installing; the folder with Worktree on and off; a printed report
  against the page estimate.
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
scheduled session or the terminal (the plugin is built for a person to answer each of its prompts; nobody has tried that).
`claude -p`, with no person present, is refused at the first step of each session. Claude Code on the web, the chat tab
and Cowork: does not run.

## Sharing the report, and a problem

*Calls:* `render`.

<!-- begin step share: the statement's clauses, rendered from reference/fixedtext.json, do not edit by hand -->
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
<!-- end step share -->

The report describes where you are weak: share it as you would a security finding, with the people who need it, not pasted into a chat or a public tracker, and with its
deletion date. Hand over the evidence file only to someone who will keep it as carefully.

To report a problem, open an issue at <https://github.com/crinaro/marketplace/issues>. Leave out the report, the
evidence file and anything about your customers; describe what you did and what the plugin said.

More: `docs/user/getting-started.md`, `docs/user/what-it-sees.md`, `docs/user/your-files.md`, `docs/user/sharing.md` and
`docs/user/schemas.md`; the privacy statement is `PRIVACY.md`.
