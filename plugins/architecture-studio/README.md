# architecture-studio

Saves architecture students time on production work, in the design programs already open on their own Windows PC. You ask in plain words; it does the repetitive part and leaves new files in your project.

| you type | what you get |
|---|---|
| `/architecture-studio:setup` | a check of what works on this PC, and your sheet size, laser bed and course rule saved for this project |
| `/architecture-studio:boards` | a folder of images turned into an InDesign board, a print PDF and a small PDF for email; updated later when the images change, with your own layout edits kept |
| `/architecture-studio:rhino` | named views and layouts exported at the scale you pick; a check of a drawing for laser cutting, and a cleaned copy |
| `/architecture-studio:revit` | sheets and views exported as PDFs or images, with a press of Run in Dynamo Player to list and one to export |
| `/architecture-studio:report` | a problem with this plugin reported, after you have read the exact text |

**It never changes your model.** It writes new files, shows you the plan first, and replaces only files it made and you have not changed. The version before is kept.

**It does not design, and it does not check building rules.** It is production help.

## What you need

- A **Windows PC**, with the programs open while a job runs. Each job needs only its own program:
  - Rhino 8.11 or later for the Rhino job
  - InDesign 2020 or later for boards
  - Revit 2026 for the Revit job
- **Python 3.9 or later** and **Git**.
- **OpenCode**, or Claude Code in the desktop app.
- For filing a problem report from here, the GitHub tool `gh`, signed in. Without it you can paste the report on a web page.

There is no account to make and no server. The jobs run between your AI app and the programs on your PC.

## Install

Install it **in the project folder**, so other projects do not load it.

**OpenCode.** Put this in a file named `opencode.json` in the project's folder, or add the `plugins` part to the one you have:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-architecture-studio::path:plugins/architecture-studio"
  ]
}
```

Close OpenCode and any terminal, open OpenCode again in that folder, and type `/architecture-studio:setup`. The first start downloads the plugin; if the command is missing, restart once more. It updates itself.

**Claude Code.** In a terminal, in the project's folder:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install architecture-studio@crinaro-marketplace --scope project
```

If your Windows account name has letters with accents or other special characters, the OpenCode version refuses to load from that folder and says so.

## Your course's rule

Courses differ on AI. Setup asks what yours allows, and the jobs do not run until there is an answer. If it is "not allowed", they stop. If it is "limited", your own words about it are saved and followed. The rule is yours to check with your instructor.

## What the AI sees

Counts, results, captions, and the names of files, layers, sheets and views. It is told not to open your drawings unless you ask, but nothing on the PC stops it. More in [PRIVACY.md](PRIVACY.md).

## What was tested

Each release is run on a real Windows PC with sample files before it goes out: views, a measured scale, the laser check on planted faults, a board made and updated, and two Revit exports. That shows it works there. It does not show how it does on other versions of the programs, on another PC, or on a very large project. Measure one known length on a scaled print before you rely on it.

The laser check finds the faults it lists. It says what it did not check. It is not a promise that a cut will work.
