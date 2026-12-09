# Getting started

This page takes you from nothing to a first run. The README has the full list of what the plugin does not cover; read it
once before you give the plugin anything.

The first question is whether this is about just you or a group. **Just you** needs only steps 1, 2, 4, 5 and 8: you copy
no file, answer some sixteen questions about the AI you use, look yourself at what Claude has switched on (in the
desktop app, Customize, then Connectors), and get a report that opens with what those connections may reach.
The rest of this page is about a group.

## 1. Check what you need

- **Claude Code in the Claude desktop app, in the Code tab.** It does not run in a chat.
- **`python3`, 3.9 or later.**
  - Mac: if the developer tools are missing, a dialog from Apple may appear the first time `python3` runs. Accept it, let it
    finish, then quit the app and open it again.
  - Windows: open a terminal and type `python3 --version`. If it does not answer 3.9 or later, install Python with the
    Python install manager, then quit the app and open it again.
- **Hooks switched on.** If they are off, the plugin stops at the first call and says so.
- Tried on macOS; expected to work on Windows, where nobody has tried it yet.

## 2. Make a project folder for it

Make an empty folder, for example `readiness-<month>`, and open it in a Code tab session. A project made only for this is
recommended: in a working project, its instructions and hooks are already loaded, and any other tool or build can read
what the plugin writes. Any ordinary folder works, with or without git.

If you can, leave the app's **Worktree** switch off for this session. If the folder you open is itself a worktree, the
report is lost when that worktree is removed.

## 3. Choose the files

Copy, do not move, the files you want read into `ai-readiness/sources/` (the plugin makes the folder when it starts).
At most 40 files. Word, Excel, text, Markdown, CSV and JSON only. Keep out files with passwords, keys or customers'
records; the plugin refuses the ones it recognizes and misses some.

Choose what describes **one customer request** from arrival to answer: the process write-ups, the logs and test results
that show it working, the lists of systems and owners. A policy says what should happen; a log extract or a test result
shows what did.

## 4. Start

Ask Claude to start an assessment, or type `/ai-readiness:coordinator`. It will:

1. say where it runs and what a run asks of you (51 approvals and 44 exchanges in a measured run of a short path);
2. start the plugin's helper and show where the report will be, what the project had already loaded, what the plugin does
   not cover and which computers it was tried on;
3. ask you to agree to the list of files, say which account and service the session runs on, and name the request and its
   sponsor;
4. interview you, one exchange at a time.

## 5. Approve one call at a time

Each decision you make arrives as the app's own approval prompt. Read it. Approve **that one call**. **Take no lasting
grant** if the app offers one: nobody has tried what it would skip. If you decline or leave a prompt, nothing is recorded.

## 6. Answer in roles

Say "the head of support", not a name. "Nobody", "nothing" and "I don't know" are answers and are kept as given. Where
you say something is in place, the plugin asks what shows it, and who owns it. You may show a document by copying it
into `sources/` (you will be asked to agree again) or tell the plugin what you showed.

## 7. Confirm each finding

The plugin shows you each finding, whole, one at a time. You confirm it or dispute it in your own words. A finding you did
not confirm is counted and left out of the findings of the report.

## 8. Read the report

When it says the report is done, open the folder `ai-readiness/report/` in Finder, File Explorer or your file manager and
open `report-1.html`. Print to PDF to keep a copy. Then read [the files it keeps and deleting them](your-files.md) and
[sharing the report](sharing.md).

You can stop at any time and start a new session on the same folder to continue. A session on a different folder is a
different assessment.
