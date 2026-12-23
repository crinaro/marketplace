---
name: doctor
description: "Check that this job search's install and configuration are healthy and current with the installed plugin: deterministic checks, and a `--fix` that only makes safe repairs. Not for whether the search is working well: that is /jobsearch:checkup."
disable-model-invocation: true
---

Run the health check for the user's job-search profile, then **explain the results in plain
language** — they should never have to read a script's output to understand what is wrong.

```bash
~/.claude/jobsearch/run doctor.py
```

If that path does not resolve in the shell, fall back to locating the engine from this command
file's own directory. **Run it from the user's search directory**, never from inside the plugin —
the scripts resolve the user's profile from the working directory, and running elsewhere makes them
read an empty profile and report it as fact.

## ⭐ Verify the REAL cron — the script cannot

`doctor.py` reads the cron your message cadence *declares* (`cadence.messages` in `config.json`) but has no way to see what the scheduler actually
fires, so it reports that as unverifiable rather than pretending. **You can close that gap:** call
`list_scheduled_tasks` and compare the live `cronExpression` for `search-daily` against the cadence's
declared cron (`cadence.py --cron`).

⚠️ **If `list_scheduled_tasks` is not available on this surface (anything other than the desktop
app), SKIP this check and say so in one plain line** — for example: *"Skipped the live-cron check:
it would have called `list_scheduled_tasks`, which needs the desktop app."* Do not fail the report,
and never state that the cron matches or differs when you did not look.

If they disagree, that is the finding that costs real money — say which one is winning, and offer
`/jobsearch:cadence` to show the cadence and `/jobsearch:setup-routines` to apply it.

## ⭐ The HOST section: the floors the guards stand on

`doctor.py` prints a **HOST** section. It reads the machine it runs on and never assumes it, and what it cannot look at it says is `NOT CHECKED`, with
the reason, never a quiet ok:

- **Claude Code's version** against two floors (on OpenCode, where the hooks do not run, the section says so and checks no floor). **2.1.139** is the first version that runs a hook written as a command plus its arguments with no
  shell (exec form); on 2.1.138 such a hook silently does not run and a guard that exits 2 does not block, so every guard would fail **open**. Below it
  is a FAIL. **2.1.295** is the first version that honours `onFailure: "block"` on a guard; between the two the guards run, but one that crashes lets
  the call through instead of blocking it. That is a warning. Say which floor was missed and tell the person to update Claude Code.
- **Node**, because the browser server needs it (Playwright MCP asks for Node.js 20 or newer).
- **On Windows only:** **Git Bash** (the skills call the launcher from the Bash tool, which is Git Bash; missing is NOT READY), **Python** 3.9 or newer
  with `python3` on `PATH`, and the **home check**: Git Bash's home must be the same folder as Windows' (the launcher lives in the second and the skills
  look in the first). A mismatch is a FAIL naming both folders. A Windows line about a missing program ends by naming the app to restart ("restart the Claude app",
  or OpenCode when you are running there), because an app that is already running does not see a `PATH` entry an installer just added: pass that on in the same words.

None of these is something `--fix` can repair. They are the person's to install or update; say which, plainly.

## Then report like a person, not a linter

Group what you found into three buckets and lead with the one that matters:

1. **Costing you money right now** — the message cadence declared in `config.json` disagreeing with the cron
   that actually fires. Say which one is winning and what it is costing.
2. **Broken** — a scheduled run pointing at stale paths, a missing store, data that will not
   validate. These stop the search working, silently.
3. **Yours to fix** — a missing keychain entry, no mailboxes configured. Say plainly that only they
   can do it and why it matters (no mailbox means no application receipts, no recruiter replies).

**Offer `--fix` only for the additive config gaps** it can safely repair, and say what it would add
before running it. Never present a credential problem or a choice of message cadence as something you can fix.

If everything is clean, say so in one line and stop. Do not pad a healthy report.
