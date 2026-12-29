---
name: setup-routines
description: "Create or repair the one scheduled run for this job search (the daily run), with a thin prompt and the cron your message cadence sets. Use when the user wants the search to run by itself, after changing the message cadence, or when a routine has drifted. Not for changing how often the search runs; that is /jobsearch:cadence."
disable-model-invocation: true
---

Create the background run, or repair it if it has drifted. **The user should never author
or edit its prompt by hand.**

**A schedule is a choice, not a requirement** (jobsearch 0.105.0). If `~/.claude/jobsearch/run cadence.py runs` says the search runs on demand, say so and ask whether they want a
schedule after all. On a yes run `~/.claude/jobsearch/run cadence.py runs scheduled` first; on a no, create nothing and stop.

## 1. What exists now

```bash
~/.claude/jobsearch/run doctor.py
```

Read the SCHEDULED RUNS and COST sections. A task marked STALE points at paths from before the
plugin install and **fails at its first step** — that is not a warning, it is a broken routine.

## 2. Create or repair

One routine, and only one:

| task | when | does |
|---|---|---|
| `search-daily` | `cadence.py --cron`: the message cadence's days and hours, one routine | messages from people first (email, LinkedIn), replies, the recruiter batch in its week, then the boards whose schedule says due (the LinkedIn job search among them), sourcing, state updates, dashboard |

Use `create_scheduled_task` / `update_scheduled_task`. ⚠️ **If these are not available on this
surface (anything other than the desktop app), SKIP this step and say so in one plain line** — for
example: *"Skipped creating the routines: it would have called `create_scheduled_task`, which needs
the desktop app."* Do not fail, and never claim a routine was created or repaired when it was not.
**The prompt must be thin** — it declares
where the engine is and tells the run to read its instructions from there:

    ENGINE=<the plugin directory>
    TRIGGER=scheduled
    Run instructions: the `jobsearch:daily-run` skill
    Scripts: ~/.claude/jobsearch/run cadence.py and the engine's other scripts, run from the user's search directory

The `TRIGGER=scheduled` line is how a run tells itself from one a person typed: it passes `--scheduled` to `cadence.py drift`, and without the line drift is silent, which is the
safe direction for a task made before 0.97.0 (re-run this command to add it).

**The weekly strategy review is not a routine any more.** It runs when the person types `/jobsearch:strategy-review`. If `list_scheduled_tasks` shows a `search-strategy-weekly`
task that is on, whatever its prompt says, ask: *"The weekly strategy review no longer runs by itself. Turn its schedule off?"* On a yes, `update_scheduled_task` with
`enabled: false`, and say that deleting it is theirs to do on the app's Scheduled page. Then record the answer with the command
`~/.claude/jobsearch/run cadence.py weekly-task` prints, so the coordinator does not ask again on this machine. Never create that task. Where those tools are not available
(anything other than the desktop app), SKIP this: there is no task to turn off.

**Do not restate the run steps in the task prompt.** A duplicated instruction is a stale
instruction: a prompt that repeated the whole run drifted so far it was still telling runs to edit
files retired weeks earlier.

⚠️ **The plugin-root variable is EMPTY in a plain shell** — write the absolute engine path into the
task, not the variable.

⚠️ **The user's search directory is the working directory**, always. A run that `cd`s into the
plugin reads an empty profile and reports "nothing new" as fact.

## 3. Match the cron to their message cadence

Take it from `cadence.py --cron`. Read the live cron with `list_scheduled_tasks` (the scheduled-task tools are not available outside the desktop app: SKIP this step there) and compare. If the cadence and
the live cron disagree, the cadence is decorative: say how they differ and offer `update_scheduled_task` with the person's approval, never without it. **Only this command applies a cron.**
A scheduled run never changes its own schedule (a task re-arming itself needs approval each time, so an unattended run would stall): it prints one `CADENCE DRIFT` line and goes on.

If a stored cron cannot be said in the cadence words (for example `30 8 * * 1,3,5`), the cadence keeps the derived value and the migration raised one ask naming the original cron and
what it became: show that ask beside the update offer.

⚠️ **If no scheduled-task tool exists on this surface (S3a: the Chrome extension or any session without the desktop app's Code tab), the tools are not available: SKIP this step, because nothing fires on a schedule.** Print the cadence followed by
`not scheduled on this surface: messages are read when you ask for a run`, and do not claim a routine exists.

## 4. Tell them what will now happen unattended, and when

Say that `search-daily` reads messages from people first, in every setting, and drafts the replies (staged, never sent), and that on the days a board's schedule names it
also polls the board (a board day the computer slept through is polled at the next run). Say that it also reads LinkedIn messages and searches LinkedIn jobs when due (reading only), and that any LinkedIn warning stops the LinkedIn work until they turn it back
on. If a scheduled run could not read the LinkedIn message list, its summary says `LINKEDIN MESSAGES NOT READ` with the reason, never "no new messages". If `cadence.messages.linkedin` is `off` (carried from a 0.96 setting), say that scheduled runs read email only and that `cadence.py messages --linkedin on` changes it.

## What is known, and what is not, about the scheduled run

Two probes bear on this command (`docs/deployment.md`, § "Messaging first", carries all six). Say neither as more certain than it is.

| id | question | evidence | what it means here |
|---|---|---|---|
| P1 | can a scheduled run read the LinkedIn message list's text? | UNDETERMINED | not yet observed for a scheduled session (a session nobody is viewing reads lists by text). A scheduled run that cannot read the list says `LINKEDIN MESSAGES NOT READ: <reason>`, so nothing is hidden either way |
| P2 | how does the cadence become the task's schedule? | DOCUMENTED | [desktop scheduled tasks](https://code.claude.com/docs/en/desktop-scheduled-tasks): a 5-field cron in local time, Sunday `0`; `cadence.py --cron` writes `0 <hours> * * 1-5` (every weekday) or `0 <hours> * * *` (every day). Concurrent tasks are skipped, which is why the boards ride the one daily routine; after sleep one catch-up run fires for the most recent missed time |

## After the routine exists

Point the user at **`/jobsearch:linkedin`** to sign in, and **`/jobsearch:mailboxes`** to confirm
every mail account is searchable. **Both are silent failures if skipped** — an unsigned LinkedIn
session and a mailbox with no stored credential each return exactly what "nothing arrived" returns.
