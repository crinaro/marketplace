---
name: boards
description: Make a presentation board in InDesign out of one folder of images, with a print PDF and a small PDF, or update a board made this way when the images change
disable-model-invocation: true
argument-hint: '[make or update, and the folder or board]'
---

# Presentation boards in InDesign

InDesign must be open, in the year saved in setup. If setup was not done in this project, do `/architecture-studio:setup` first.

## Make a board

1. Ask for what is missing: the folder of images inside the project, the board's name, and the title. The sheet size comes from setup. Offer the three layouts: `grid` (equal boxes), `hero` (the first image large, the rest below) and `strips` (full-width bands). Ask about captions only if the person wants them.
2. Write `.architecture-studio/request.json`. Only `name` and `folder` are needed:

```json
{"name": "Review 1", "folder": "renders", "layout": "hero", "sheet": "24x36in", "title": "Corner House", "order": ["south.png"], "captions": {"south.png": "South elevation"}}
```

`order` puts images first; the rest follow by name. Captions and titles are the person's words. Do not write them unless asked.

3. `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/boards.py" plan --from .architecture-studio/request.json`
4. Show the plan, with any `LOW RESOLUTION` line. Ask if it should be made.
5. On a yes, with a time limit of at least 10 minutes (660000 ms, or the longest the tool allows):

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/boards.py" run --plan <the plan id>`

6. Name the three files it made. The document is theirs now: they can move and change anything in it.

## Update a board

For a board this plugin made, after its images changed. The person's own changes to the layout stay.

1. Ask the person to save and close the board in InDesign.
2. Write `{"name": "Review 1"}` to the request file.
3. `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/boards.py" plan-update --from .architecture-studio/request.json`
4. Show what changed, what is new and what is missing. New images are not placed: the person places those. Missing ones must be put back first.
5. On a yes, `run` as above. The board and PDFs from before are kept in `.architecture-studio/previous`.

If a command says the program has not answered yet, the job may still be working. Ask the person to look at the program and answer any question it shows. Then run the `finish` command that was printed. Do not start the job again.

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/boards.py" finish --job <the job id>`

## Rules for every job

- **The course's rule comes first.** The scripts read the saved answer and stop on `forbidden`. If nothing is saved yet, ask; never assume yes. If it is `limited`, read the saved words and do only what they allow.
- **Report, then ask, then run.** Show the person what `plan` prints. Run it only after they say yes to that plan.
- **Production only.** Do not suggest or make design decisions unless the person asks for your opinion.
- **Do not open the drawings, images or PDFs** unless the person asks. The scripts give you names, counts and results, and that is enough.
- **Run only this plugin's scripts in the design programs.** Do not write your own script for Rhino, InDesign or Revit.
- **A job is done only when it prints `DONE` and the file.** `STOPPED` means it did not happen: tell the person what the line says and do that. Never report a file that no `DONE` line named.
- **A request file** is JSON. Write it with your file tool as `.architecture-studio/request.json` in the project folder. Do not build it in a shell command.
- If `python3` is not found, use `python` in the same command. If neither is found, the person needs Python 3.9 or later from python.org.
