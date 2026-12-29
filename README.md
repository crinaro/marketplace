# crinaro-marketplace

A plugin marketplace from Crinaro for Claude Code, and for OpenCode where a plugin supports it —
general-purpose productivity capabilities, not pinned to any one vertical.

## Plugins

| plugin | what it does | status |
|---|---|---|
| **jobsearch** | Sweeps your mailbox and LinkedIn for replies and interview invitations, screens roles against your own compensation floors and geography, tracks every application and conversation, and drafts outreach in your voice. It sends nothing without your approval of that message, and never from a scheduled or unattended run: by default you send everything yourself. | available |
| **gmail-multi** | Searches, reads, drafts, sends, replies, and forwards across several Gmail accounts at once, tagging every result with its mailbox. The managed Gmail connector binds to one account; this covers them all in a single query. | available |
| **site-studio** | Builds, checks, previews and publishes your own portfolio, resume, links-hub or hand-made custom site on GitHub Pages from a private repo, and reviews copy, looks and privacy before anything goes public. Fields can carry display labels, a page can show a link only when another page is built, and `/site-studio:adopt` converts an existing site repo, turning old forwarding pages into redirects. Publishing is a command you type, and it asks you to confirm first. | available; on Windows everything but publishing works |
| **ai-readiness** | Follows one customer request through an organization, for an executive: who owns each step, what is done twice, where information is exposed, and what to fund first. You choose the files and answer the questions, agents write findings and challenge each other, and you confirm each finding before the report. It gives no score or verdict. Runs in the Code tab of the desktop app. | new in 0.1.0; tried on macOS, expected to work on Windows, where nobody has tried it yet |
| **architecture-studio** | Saves architecture students production time in the design programs open on their own Windows PC: presentation boards in InDesign from a folder of images, scaled view exports and a laser-cutting check in Rhino, and sheet exports in Revit. It makes new files and never changes the model. | new in 0.1.0; Windows only |

More are planned. Each plugin lives under `plugins/<name>/` and installs independently — you take
the ones you want.

## Install

**Install a plugin in the project you will use it in.** An installed plugin adds its skills, agents and tools to
every session it reaches, and that costs tokens. Kept to one project, it costs nothing in your others.

### Claude Code: one project (recommended)

In a terminal, in the project's folder (this example is site-studio; put the plugin you want in its place):

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install site-studio@crinaro-marketplace --scope project
```

Then open a new session in that folder. This writes the choice to the project's `.claude/settings.json`, so anyone who
shares the project gets it too; use `--scope local` instead to keep it to yourself. In a session, `/plugin` offers the
same choice when you install from its list.

jobsearch also needs gmail-multi, and installs it for you, in the same project.

### Claude Code: every project

The same command without `--scope project`. `/plugin install <name>@crinaro-marketplace` does this as well.

### Claude Code: from every project to one

In the project's folder, install it there first, then remove the copy that reaches every project:

```bash
claude plugin install site-studio@crinaro-marketplace --scope project
claude plugin uninstall site-studio@crinaro-marketplace --scope user --keep-data
```

For jobsearch, do the same for gmail-multi, unless you use gmail-multi in other projects.

### OpenCode: one project (recommended)

architecture-studio, jobsearch, gmail-multi and site-studio run in OpenCode. Put this in a file named `opencode.json` in the project's
folder, keeping only the plugins you want; if the file exists, add the `plugins` part to it:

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

jobsearch needs gmail-multi in the list too: in OpenCode it cannot add it for you. Restart OpenCode after saving. The
first start downloads the plugins; if one is missing, restart once more.

**On Windows,** install what the plugin's page asks for first (Git for Windows, Python, and what else it names), then
close and reopen the terminal and OpenCode before the next step. A window that was already open cannot see a new
program and says it is "not recognized". Only site-studio needs the GitHub command line, `gh`, and a sign-in to it
(`gh auth login`); architecture-studio uses it only to file a problem report, and jobsearch and gmail-multi do not need it.

### OpenCode: every project

`opencode plugin add` always installs for every project:

```bash
opencode plugin add "github:crinaro/marketplace#opencode-site-studio::path:plugins/site-studio"
```

`opencode plugin remove` with the same address takes it out again.

### After installing

Follow the plugin's own page: [jobsearch](plugins/jobsearch/README.md#getting-started),
[gmail-multi](plugins/gmail-multi/README.md#setup), [site-studio](plugins/site-studio/README.md#install),
[ai-readiness](plugins/ai-readiness/README.md#install),
[architecture-studio](plugins/architecture-studio/README.md#install).

Adding the marketplace from a **local path** registers it as a `directory` source. That works on
the machine you did it on and nowhere else — a clone or a cloud session will report
`Unknown command` for a correctly-spelled skill, with no error anywhere to explain it. Add it
from this repository's URL instead.

## Documentation

| | |
|---|---|
| [How it works](docs/user/jobsearch/how-it-works.md) | the engine/profile split, what runs when, the rules it holds itself to, and what it costs |
| [Your data](docs/user/jobsearch/your-data.md) | every file the plugin keeps, what the fields mean, and how to edit them by hand safely |
| [Reporting a problem](docs/user/reporting-issues.md) | how to tell a configuration problem from a defect, and what never to paste into a public tracker |

## Your data stays yours

Nothing personal lives in this repository, and nothing personal is sent anywhere.

A plugin here is **code only**. Your resume, contacts, compensation floors and search history live
in a directory **you** create and own, outside the plugin, and the two are never the same folder.
That separation is what makes it safe for this repository to be public and updated while your
search stays private.

Automated checks enforce it on every change. A shape-based leak audit (comp figures, phone
numbers, bare email addresses, across every tracked file) runs in CI and before every release,
with no profile needed. The term-level check (does an engine file carry *your* data) runs on
your own machine, once per install, at session start — never from this repository, and never
against anyone else's profile.

## Reporting a problem

Issues are open — please file one. **Read
[docs/user/reporting-issues.md](docs/user/reporting-issues.md) first**: it explains how to tell a
misconfiguration from a real defect, and what to strip before pasting output, since issues are
public and permanent.

Pull requests are not accepted. Changes are made by the maintaining team so that every release is
verified end to end; a report with a clear reproduction is far more useful here than a patch.

## License

Apache License 2.0 — see [LICENSE](LICENSE). Copyright 2026 Crinaro.
