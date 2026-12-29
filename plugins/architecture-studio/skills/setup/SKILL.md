---
name: setup
description: Get architecture-studio ready on this computer and in this project by checking Rhino, InDesign and Revit and saving the sheet size, the laser bed and what the course allows
disable-model-invocation: true
---

# Set up architecture-studio

Do this once on a computer, and again in each new project folder. It opens nothing and changes no drawing.

## 1. Look

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" look`

It prints which programs are installed and open, and what this project already has saved. Ask only for what is missing and only for the programs the person uses.

## 2. Say what is sent, once

Tell the person in two sentences: to do the jobs, the AI is sent counts, results, captions, and the names of files, layers, sheets and views, and not the drawings. What the AI provider keeps, or uses to improve its models, is set by that provider's own terms.

## 3. Ask and save

Ask these, a few at a time:

- **Does this course allow AI help with production work?** `allowed`, `limited` (then ask what is allowed, and save their words) or `forbidden`. If they do not know, leave it out, and suggest they ask the instructor. The jobs wait for the answer.
- **Inches or millimeters?** `in` or `mm`.
- **The usual sheet size,** like `24x36in`.
- **The laser cutter's bed size,** like `32x18in`, if they use one.
- **Which InDesign year do they and their team use?** Several can be installed. An older one cannot open a board saved in a newer one.

Write the answers to `.architecture-studio/request.json`, for example:

```json
{"course": "allowed", "units": "in", "sheet": "24x36in", "bed": "32x18in", "indesign": 2026}
```

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" save --from .architecture-studio/request.json`

A value of `null` takes a saved answer out.

## 4. Try each program they use

**Rhino.** Ask the person to open any model and type `StartScriptServer` in Rhino's command line. It is needed each time Rhino starts, so offer to have them add it for good: in Rhino, Tools, Options, General, "Run these commands every time Rhino starts". Then run this with a time limit of at least 8 minutes (480000 ms), and say that the first time can take several minutes because Rhino sets up Python:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" try-rhino`

**InDesign.** Ask the person to open the InDesign year they chose. Then, with a time limit of at least 3 minutes (180000 ms):

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" try-indesign`

**Revit.** Nothing outside Revit can start a job in it, so the person presses Run in Dynamo Player. This puts the one graph they will use in place and prints the steps to add it:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py" revit`

Show the steps as printed. Wait until they say it is in the list and they have pressed Run once.

## 5. Say what is ready

Name the jobs that work now: `/architecture-studio:boards`, `/architecture-studio:rhino`, `/architecture-studio:revit`. Name what did not work and the one thing to do about it. If a school computer blocks a step, its IT department has to allow it. `/architecture-studio:report` reports a problem with the plugin itself.

## Rules for every job

- **The course's rule comes first.** The scripts read the saved answer and stop on `forbidden`. If nothing is saved yet, ask; never assume yes. If it is `limited`, read the saved words and do only what they allow.
- **Report, then ask, then run.** Show the person what `plan` prints. Run it only after they say yes to that plan.
- **Production only.** Do not suggest or make design decisions unless the person asks for your opinion.
- **Do not open the drawings, images or PDFs** unless the person asks. The scripts give you names, counts and results, and that is enough.
- **Run only this plugin's scripts in the design programs.** Do not write your own script for Rhino, InDesign or Revit.
- **A job is done only when it prints `DONE` and the file.** `STOPPED` means it did not happen: tell the person what the line says and do that. Never report a file that no `DONE` line named.
- **A request file** is JSON. Write it with your file tool as `.architecture-studio/request.json` in the project folder. Do not build it in a shell command.
- If `python3` is not found, use `python` in the same command. If neither is found, the person needs Python 3.9 or later from python.org.
