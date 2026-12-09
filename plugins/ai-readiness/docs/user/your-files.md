# The files it keeps, and deleting them

## What is where

All in the folder `ai-readiness/`, directly inside the project folder you opened, on the computer the session runs on.

| path | what | made by |
|---|---|---|
| `.gitignore` | tells git to ignore the folder, itself included; made before anything else | the plugin |
| `sources/` | your copies of the files you chose | you |
| `imports/` | a summary of another assessment, if any | you |
| `evidence/run-<n>.jsonl` | the record of the run: one event a line, never changed. Format in [schemas.md](schemas.md) | the plugin |
| `evidence/caller.key` | the signing key for this run | the plugin |
| `evidence/lock` | one session at a time | the plugin |
| `evidence/scan-names.html` | if you chose the configuration scan: the names of the servers, plugins and hooks behind its lines | the plugin |
| `report/report-<n>.html` | the report; a report about just you names the servers, plugins and hooks the scan found, and a report about a group does not | the plugin |
| `report/evidence-<n>.html` | the readable evidence file; a map of weaknesses, with its deletion date | the plugin |

A new run is `run-2` with a new key; the earlier ones stay until you delete them.

Anyone, and any program, that can open your project can open these files. The key lets a program that runs as you pose
as the plugin's agents. A copy of the folder carries the key and the map of weaknesses with it.

## If the folder is lost

A git clean-up (`git clean -x`, `git stash -a`), removing a worktree, a project clean-up script or a backup restore can
remove or replace the folder. A running session notices at its next write. Between sessions it looks as if no assessment
was made, and the plugin says "no assessment found here".

## Deleting

Type `/ai-readiness:delete-assessment`. It lists what it would delete, what is there that it did not write and will leave,
and what it cannot delete. It then asks you to approve one call. It deletes the evidence, the reports, the key and the
lock, and system leftovers such as `.DS_Store` beside them. It does **not** touch `sources/` and `imports/`; they are
yours. While they hold a file the `.gitignore` stays, so git does not offer to take them; the result says so. A file
the plugin did not write, such as a PDF you printed into `report/`, is listed as not its own and stays.

Copy a report first if you want to keep it. Deleting cannot be undone from here.

It works on a damaged or newer record, and after most refusals of `start`, so a folder the plugin will no longer open can
still be deleted.

**What deleting does not reach** is listed in the README, under "Deleting what it wrote". Those are copies made outside
this plugin by programs and services you run, and your own files in `sources/` and `imports/`. Nothing the plugin
prints says that everything is gone.

If the helper will not start, remove the `ai-readiness` folder by hand in Finder, File Explorer or your file manager.

## The deletion date

The report proposes deleting 90 days after it was made, or the date you choose. The plugin reminds you at the end of a
run, and when you start again after that date. It deletes nothing by itself.
