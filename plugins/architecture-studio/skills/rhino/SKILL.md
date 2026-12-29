---
name: rhino
description: In the open Rhino model, export named views or layouts at a scale, or check a drawing for laser cutting and make a cleaned copy
disable-model-invocation: true
argument-hint: '[views or laser check]'
---

# Views and laser check in Rhino

The model must be open in Rhino 8.11 or later, with `StartScriptServer` typed in its command line since Rhino started. The person's model is only read.

Give every command here a time limit of at least 8 minutes (480000 ms). The first run after an update of Rhino is slow.

First see what the model holds:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/rhino.py" names`

If several Rhino windows are open, it lists them. Ask which one, then add `--window <id>` here and `"window": "<id>"` in the request.

## Export views

1. Ask which named views or layouts, the scale for flat views (like `1:50`), and the paper size if it is not the saved sheet. A perspective view has no scale.
2. Write `.architecture-studio/request.json`:

```json
{"views": ["South", "Street"], "layouts": ["Sheet 1"], "scale": "1:50", "paper": "11x17in", "format": "pdf", "folder": "exports"}
```

`format` is `pdf` or `png`; `dpi` is 72 to 600 (300 when left out). The boards job can read the same folder.

3. `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/rhino.py" plan-views --from .architecture-studio/request.json`
4. Show the plan. On a yes:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/rhino.py" run --plan <the plan id>`

5. Before anything is printed to be measured from, ask the person to measure one known length on the page.

## Laser check

1. Ask which layers are cut. Show the layer names if they are not sure. The bed size comes from setup.
2. Write `{"cut_layers": ["cut"]}` to the request file.
3. `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/rhino.py" laser --from .architecture-studio/request.json`
4. Show the whole report, including every `NOT CHECKED` line. It finds the faults it lists and no others: it is not a promise that the cut will work. The person fixes what it says is theirs to fix.
5. If it printed a plan, offer the cleaned copy: a new file without the doubled and too-short lines, and otherwise the same. On a yes, `run` as above. The model itself does not change.

If a command says the program has not answered yet, the job may still be working. Ask the person to look at the program and answer any question it shows. Then run the `finish` command that was printed. Do not start the job again.

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/rhino.py" finish --job <the job id>`

## Rules for every job

- **The course's rule comes first.** The scripts read the saved answer and stop on `forbidden`. If nothing is saved yet, ask; never assume yes. If it is `limited`, read the saved words and do only what they allow.
- **Report, then ask, then run.** Show the person what `plan` prints. Run it only after they say yes to that plan.
- **Production only.** Do not suggest or make design decisions unless the person asks for your opinion.
- **Do not open the drawings, images or PDFs** unless the person asks. The scripts give you names, counts and results, and that is enough.
- **Run only this plugin's scripts in the design programs.** Do not write your own script for Rhino, InDesign or Revit.
- **A job is done only when it prints `DONE` and the file.** `STOPPED` means it did not happen: tell the person what the line says and do that. Never report a file that no `DONE` line named.
- **A request file** is JSON. Write it with your file tool as `.architecture-studio/request.json` in the project folder. Do not build it in a shell command.
- If `python3` is not found, use `python` in the same command. If neither is found, the person needs Python 3.9 or later from python.org.
