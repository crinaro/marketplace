# crinaro-marketplace

A Claude Code plugin marketplace from Crinaro — general-purpose productivity capabilities, not
pinned to any one vertical.

## Plugins

| plugin | what it does | status |
|---|---|---|
| **jobsearch** | Sweeps your mailbox and LinkedIn for replies and interview invitations, screens roles against your own compensation floors and geography, tracks every application and conversation, and drafts outreach in your voice. It sends nothing without your approval of that message, and never from a scheduled or unattended run: by default you send everything yourself. | available |
| **gmail-multi** | Searches, reads, drafts, sends, replies, and forwards across several Gmail accounts at once, tagging every result with its mailbox. The managed Gmail connector binds to one account; this covers them all in a single query. | available |
| **site-studio** | Builds, checks, previews and publishes your own portfolio, resume, links-hub or hand-made custom site on GitHub Pages from a private repo, and reviews copy, looks and privacy before anything goes public. Fields can carry display labels, a page can show a link only when another page is built, and `/site-studio:adopt` converts an existing site repo, turning old forwarding pages into redirects. Publishing is a command you type, and it asks you to confirm first. | hub and custom kinds, labels, page sections and redirect conversion new in 0.2.0; macOS and Linux, not Windows |
| **ai-readiness** | Follows one customer request through an organization, for an executive: who owns each step, what is done twice, where information is exposed, and what to fund first. You choose the files and answer the questions, agents write findings and challenge each other, and you confirm each finding before the report. It gives no score or verdict. Runs in the Code tab of the desktop app. | new in 0.1.0; tried on macOS, expected to work on Windows, where nobody has tried it yet |

More are planned. Each plugin lives under `plugins/<name>/` and installs independently — you take
the ones you want.

## Install

1. Add this repository as a marketplace in Claude Code, then install a plugin from it with
   `/plugin`.
2. Follow that plugin's own `INSTALL.md` — for jobsearch, see
   [plugins/jobsearch/INSTALL.md](plugins/jobsearch/INSTALL.md).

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
