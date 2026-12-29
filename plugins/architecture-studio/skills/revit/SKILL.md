---
name: revit
description: Export sheets and views from the open Revit project as PDFs or images, with two presses of Run in Dynamo Player
disable-model-invocation: true
argument-hint: '[the sheets or views to export]'
---

# Export sheets and views from Revit

Needs Revit 2026 with the project open, and the Revit part of `/architecture-studio:setup` done once. Nothing outside Revit can start a job in it, so the person presses Run in Dynamo Player twice: once to list, once to export. The first press after Dynamo Player is opened only wakes it up, so then they press it a second time; an extra press does no harm. The project is only read and never saved.

## 1. List the sheets

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/revit.py" list`

Show the steps it prints, then **end your turn and wait**. Do not check in a loop. When the person says it is done:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/revit.py" finish --job <the job id>`

It prints the project's name, sheets and views. Check the name with the person if they have more than one project.

## 2. Choose

Ask which sheets (by number) and views (by name), and whether they want PDF or images. Write `.architecture-studio/request.json`:

```json
{"sheets": ["A-101", "A-102"], "views": ["Level 1"], "format": "pdf", "folder": "exports"}
```

For images use `"format": "png"`, with `"pixels"` for the longer side (500 to 15000; 3000 when left out). The boards job can read the same folder.

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/revit.py" plan --from .architecture-studio/request.json`

Show the plan and ask.

## 3. Export

On a yes:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/revit.py" run --plan <the plan id>`

Show the steps, **end your turn and wait** again. When the person says it is done, run `finish` with the new job id, and name the files.

- If `finish` says Revit has not answered, the person has not pressed Run, that press only woke Dynamo Player up, or it is still working. Ask them to press Run once more; do not start again.
- To drop a job nobody pressed Run for: `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/revit.py" cancel --job <the job id>`
- The job must be run within half an hour, in the same project.

## Rules for every job

- **The course's rule comes first.** The scripts read the saved answer and stop on `forbidden`. If nothing is saved yet, ask; never assume yes. If it is `limited`, read the saved words and do only what they allow.
- **Report, then ask, then run.** Show the person what `plan` prints. Run it only after they say yes to that plan.
- **Production only.** Do not suggest or make design decisions unless the person asks for your opinion.
- **Do not open the drawings, images or PDFs** unless the person asks. The scripts give you names, counts and results, and that is enough.
- **Run only this plugin's scripts in the design programs.** Do not write your own script for Rhino, InDesign or Revit.
- **A job is done only when it prints `DONE` and the file.** `STOPPED` means it did not happen: tell the person what the line says and do that. Never report a file that no `DONE` line named.
- **A request file** is JSON. Write it with your file tool as `.architecture-studio/request.json` in the project folder. Do not build it in a shell command.
- If `python3` is not found, use `python` in the same command. If neither is found, the person needs Python 3.9 or later from python.org.
