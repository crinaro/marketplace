<h1><img src=".claude-plugin/icon.png" width="40" height="40" align="top" alt=""> architecture-studio</h1>

architecture-studio does the repetitive production work of an architecture project in the programs already open on your Windows PC: InDesign boards, Rhino views, Revit
sheets and laser files.

## What it does for you

You ask in plain words, and it leaves new files in your project.

| you type | what you get |
|---|---|
| `/architecture-studio:setup` | a check of what works on this PC, and your sheet size, laser bed and course rule saved for this project |
| `/architecture-studio:boards` | a folder of images turned into an InDesign board, a print PDF and a small PDF for email. It can update later when the images change, and keeps your own layout edits |
| `/architecture-studio:rhino` | named views and layouts exported at the scale you pick, and a check of a drawing for laser cutting with a cleaned copy |
| `/architecture-studio:revit` | sheets and views exported as PDFs or images, with a press of Run in Dynamo Player to list and one to export |
| `/architecture-studio:report` | a problem with this plugin reported, after you have read the exact text |

**It never changes your model.** It writes new files, shows you the plan first, and replaces only files it made and you haven't changed. The version before
is kept.

## What you need

- A **Windows PC**, with the programs open while a job runs. Each job needs only its own program:
  - Rhino 8.11 or later for the Rhino job
  - InDesign for boards (tested with 2026, and other versions are untried)
  - Revit 2026 for the Revit job
- **Python 3.9 or later** and **Git**.
- **[OpenCode](https://opencode.ai), or the Claude desktop app (Code tab)**, signed in to an AI provider. Claude Code in a terminal hasn't been tested.
- For filing a problem report from here, the GitHub tool `gh`, signed in. Without it you can paste the report on a web page.

You make no account with us. The jobs run between your AI app and the programs on your PC.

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

Close OpenCode and any terminal, open OpenCode again in that folder, and type `/architecture-studio:setup`. The first start downloads the plugin. If the command is missing, restart once more. It updates itself.

**Claude Code.** In a terminal, in the project's folder:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install architecture-studio@crinaro-marketplace --scope project
```

If your Windows account name has letters with accents or other special characters, the OpenCode version refuses to load from that folder and says so.

## Your course's rule

Courses differ on AI. Setup asks what yours allows, and the jobs do not run until there is an answer. If it is "not allowed", they stop. If it is "limited", your own words about it are saved and followed. The rule is yours to check with your instructor.

## What it reads, changes and sends

- **It reads** the images and drawings you point it at, through the program that owns them.
- **It changes** nothing of yours. It adds files to your project.
- **The AI provider** sees counts, results, captions, and the names of files, layers, sheets and views. The AI is told not to open your drawings unless you ask, but
  nothing on the PC stops it.
- **Crinaro** receives nothing, unless you file a problem report after reading it.

[Privacy and your data](PRIVACY.md).

## What it can't do

It doesn't design, and it doesn't check building rules.

**What was tested.** Version 0.1.0's jobs were run on one real Windows PC with sample files: views, a measured scale, the laser check on planted faults, a board made and
updated, and two Revit exports. That doesn't show how it does with other versions of the programs, on another PC or on a very large project. The plugin has since been
installed and used through OpenCode on a Windows PC. **Measure one known length on a scaled print before you rely on it.**

The laser check finds the faults it lists and says what it didn't check. It isn't a promise that a cut will work.

## Help

Type `/architecture-studio:report`. You read the exact text before anything is filed. You can also use the
[public tracker](https://github.com/crinaro/marketplace/issues).

## License

Apache License 2.0. See [LICENSE](../../LICENSE).
