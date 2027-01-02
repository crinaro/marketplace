<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/user/images/crinaro-readme-dark.png">
  <img src="docs/user/images/crinaro-readme-light.png" width="260" alt="Crinaro.AI">
</picture>

# Crinaro plugin marketplace

Five free plugins for the **Claude desktop app**, **Claude Code in a terminal** and **OpenCode**. Each takes on one piece of work and leaves the decisions to you. Use Claude, or
[a model of your choice, even one on your own computer](#claude-or-a-model-of-your-choice).

## Start from your problem

| what you'd say | the plugin | type this first |
|---|---|---|
| "My work is good, and my website doesn't show it." | [**site-studio**](plugins/site-studio/README.md) | `/site-studio:setup` |
| "I can't keep up with my own job search." | [**jobsearch**](plugins/jobsearch/README.md) | `/jobsearch:coordinator` |
| "It's in one of my inboxes. I don't know which." | [**gmail-multi**](plugins/gmail-multi/README.md) | `/gmail-multi:accounts` |
| "The review is tomorrow and I'm still exporting." | [**architecture-studio**](plugins/architecture-studio/README.md) | `/architecture-studio:setup` |
| "What can AI on my Mac actually get to?" | [**ai-readiness**](plugins/ai-readiness/README.md) | `/ai-readiness:check` |

## Where each one runs

| | <img src="docs/user/images/runs-in-desktop-app.png" width="28" height="28" alt=""><br>Claude desktop app, Code tab | <img src="docs/user/images/runs-in-terminal.png" width="28" height="28" alt=""><br>Claude Code in a terminal | <img src="docs/user/images/runs-in-opencode.png" width="28" height="28" alt=""><br>OpenCode | computer |
|---|---|---|---|---|
| **site-studio** | Yes | Yes | Yes | Mac, Windows |
| **jobsearch** | Yes | Yes | Yes | Mac, Windows |
| **gmail-multi** | Yes | Yes | Yes | Mac, Windows, Linux |
| **architecture-studio** | Yes | Not tested | Yes | Windows |
| **ai-readiness** | Yes | Yes | No | Mac |

The commands are the same everywhere. A few things differ in OpenCode, and each plugin's page says what. They aren't made for the Home chat in the Claude app or for cloud sessions.

## Claude, or a model of your choice

The plugins began in Claude Code. Four of the five now run in [OpenCode](https://opencode.ai) too, so you can use a model from another company, or one that runs on your own computer with Ollama, LM
Studio or vLLM.

**Is your personal data a concern?** Your resume, your mail and your photos are personal, and whichever model you use reads them. If every model you pick in OpenCode runs on your own computer, what
it reads isn't sent to an AI company. [How to set up a local model](docs/user/site-studio/opencode.md#running-the-helper-agents-on-another-model).

**We've tested with** Claude models, the free models available in OpenCode, and Qwen4 running locally.

Know these limits before you choose a local model:

- A plugin still contacts the services it works with, such as Gmail, LinkedIn or GitHub.
- Models differ, and a small one may miss steps. Check what you get.
- Some of jobsearch's safety checks run only in Claude Code. [What differs](docs/user/jobsearch/what-it-runs.md#what-is-different-in-opencode).
- OpenCode has settings of its own for models and sharing. Check them too.

## What each one does

### site-studio

You give it a folder of your work and your resume. You get a portfolio, a resume page with a matching PDF, or one page of links, in your own GitHub account, and GitHub Pages serves it for
free. You see it before anyone else can. Six helpers bring ideas for your brand and check the words and the pages. How it looks is up to you, down to writing every page by hand.

![A portfolio built with site-studio for an invented architecture student, with three drawings on the home page](docs/user/images/site-studio-example-portfolio.png)

*An invented student's portfolio. [Two more examples](plugins/site-studio/README.md#what-it-does-for-you).*

### jobsearch

It reads your mail and LinkedIn for replies and interviews, checks new roles against your own pay floor and places, and drafts your letters from facts in your resume. You get one page of what
needs a decision. You press Send.

### gmail-multi

It searches every Gmail account you add in one go and marks each result with its mailbox. It can also send from any of them, and asks before every send.

### architecture-studio

It turns a folder of images into an InDesign board, exports scaled views from Rhino and sheets from Revit, and checks a drawing before the laser cutter sees it. Your model is never changed.

### ai-readiness

One private report shows what AI tools can do on your Mac without asking, which sign-in files they could open, and one change you can make for each. It can make some of those changes, and it
asks before each one.

## Install

You need Claude Code or OpenCode, signed in to an AI provider. Each plugin's page lists what else it needs.

**Install a plugin in the project you'll use it in.** It adds instructions to every session it reaches, and that costs tokens. Kept to one project, it costs nothing in your others.

**Claude Code.** In a terminal, in the project's folder. This example is site-studio, so put the plugin you want in its place:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install site-studio@crinaro-marketplace --scope project
```

Open a new session in that folder and type the plugin's first command. To keep the choice to yourself in a shared project, use `--scope local`.

**OpenCode.** Put this in a file named `opencode.json` in the project's folder, and keep only the plugins you want. If the file exists, add the `plugins` part to it:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-architecture-studio::path:plugins/architecture-studio",
    "github:crinaro/marketplace#opencode-gmail-multi::path:plugins/gmail-multi",
    "github:crinaro/marketplace#opencode-jobsearch::path:plugins/jobsearch",
    "github:crinaro/marketplace#opencode-site-studio::path:plugins/site-studio"
  ]
}
```

Restart OpenCode. The first start downloads the plugins. If one is missing, restart once more. jobsearch needs gmail-multi in the list too.

**On Windows,** install what the plugin's page asks for first (Git for Windows, Python, and what else it names), then
close and reopen the terminal and OpenCode before the next step. A window that was already open cannot see a new
program and says it is "not recognized". Only site-studio needs the GitHub command line, `gh`, and a sign-in to it
(`gh auth login`). architecture-studio uses it only to file a problem report. jobsearch and gmail-multi do not need it.

[For every project, or moving from every project to one](docs/user/installing.md).

## What the plugins read and send

The plugins hold code only. Your resume, photos and search history stay in folders or private repositories you own. What your AI app reads while it works goes to the AI provider you chose. Crinaro
receives nothing unless you send a problem report. Each plugin's page says what it reads, changes and sends, and what hasn't been tested.

## Help

[Report a problem](docs/user/reporting-issues.md) says what to include and what to leave out, because issues are public and permanent. In a session you can also type `/site-studio:report`,
`/architecture-studio:report` or `/ai-readiness:feedback`. Pull requests aren't accepted. A clear description of what you did and what happened is the most useful thing you can send.

[What changed in each release](docs/user/CHANGELOG.md).

## Where these come from

Crinaro works on how organizations change when agents do part of the work, and tests its ideas on its own work first. This marketplace is one of those tests, and the one you can see.
[What we're building, and how we test it](https://crinaro.ai/what-we-are-building/).

## License

Apache License 2.0. See [LICENSE](LICENSE). Copyright 2026 Crinaro.
