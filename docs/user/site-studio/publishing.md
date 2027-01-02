# Publishing, and where site-studio runs

[Back to site-studio](../../../plugins/site-studio/README.md)

## Publish

`/site-studio:publish` is a command only you can start. It runs a **dry run** first: it builds the
site, runs every check, and shows what would go public. A privacy review of exactly that build must
be recorded, and the reviewed commit must be on the dev repository's `origin/main`. Then it is
confirmed as below, and the plugin pushes to the public repository's `main`. It never force-pushes, and it
pushes only to the repository named by `publicRepo` in `site/site.json`.

- **Your published addresses are protected.** Every page, image or PDF your public site serves today
  is an address someone may hold. If a new build would end one, the dry run refuses and names it:
  keep it (a redirect for a page, a file at the same name for anything else) or release it on
  purpose. The confirmation question names every address a publish releases, so your yes covers them.
- **Your own checks run first, if the site names any** (0.20.0). The question shows each command, and they run after your yes. In OpenCode,
  the first time, you are asked about them on their own before the publish.
- **Cloud sessions never publish.** Open the repository on your own computer.
- **Claude Code asks you before every publish.** In OpenCode, typing `/site-studio:publish` is your yes, and it asks again only in the
  cases on the [OpenCode page](opencode.md). That the question reaches you in every permission mode on
  every surface is **not yet verified**. Do not publish from a mode meant to run without you.
- After a publish, a read-only **Pages check** lists what still needs resolving on GitHub's side
  (the domain's DNS records, domain verification, HTTPS) and who does it. You do those steps; the
  plugin only reads.
- Setup offers, and publish may offer again, a rule that stops anyone force-pushing to or deleting
  the public repository's `main`. It asks first and publishing works without it.

## Where it runs

- **Mac (desktop app or terminal):** everything. That publish's question reaches you is not yet
  verified (see Publish).
- **Linux terminal:** the same code, and the test suite runs on Linux; it has not yet been tried
  on a person's own Linux computer.
- **Cloud session:** usually the plugin is not installed there, so `/site-studio:` commands answer
  `Unknown command`; open the repository on your own computer. If it is installed, editing,
  checks and builds are expected to work (they need only Python and git), but that is not yet
  verified. Publishing and adopt are refused
  there either way; a look review lists what could be offered, and printing or sending a suggestion waits for
  your own computer.
- **Scheduled runs:** nothing publishes, and setup and adopt cannot be started by a schedule.
- **Phone, web or claude.ai:** there is no working copy of your repository, so site-studio does
  not run.
- **Windows (needs Git for Windows):** site-studio builds, previews and checks a site, imports work from files, and, from
  0.15.0, runs the steps that start Chrome (capturing a page, the resume PDF, visual checks, the pictures adopt makes).
  From 0.16.0 it also publishes. Claude asks you first, and the command you see starts with a one-time code,
  `SITE_STUDIO_ASK`: that is how the publish knows you were asked. If you say no, or no question appears, nothing is
  published, and Claude reads you one line saying what to do. You can also run a publish yourself in a PowerShell window
  and type `yes`. Windows was tested on GitHub's Windows machines, not on a personal Windows PC.
