---
name: setup-routines
description: "Create or repair the two scheduled runs for this job search (the daily run and the weekly review), with thin prompts and the cron your message cadence sets. Use after setup, after changing the message cadence, or when a routine has drifted. Not for changing how often the search runs; that is /jobsearch:cadence."
disable-model-invocation: true
---

Create the background routines, or repair them if they have drifted. **The user should never author
or edit these prompts by hand** — they are long because every rule in them has an incident behind
it, and that is an argument for generating them, not for reading them.

## 1. What exists now

```bash
~/.claude/jobsearch/run doctor.py
```

Read the SCHEDULED RUNS and COST sections. A task marked STALE points at paths from before the
plugin install and **fails at its first step** — that is not a warning, it is a broken routine.

## 2. Create or repair

Two routines, and only two:

| task | when | does |
|---|---|---|
| `search-daily` | `cadence.py --cron`: the message cadence's days and hours, one routine | messages from people first (email, LinkedIn), replies, the recruiter batch in its week, then the boards whose schedule says due (the LinkedIn job search among them), sourcing, state updates, dashboard |
| `search-strategy-weekly` | `cadence.py --cron weekly`: Sunday evening, at an hour no message check uses | channel yield, cadence, config proposals |

Use `create_scheduled_task` / `update_scheduled_task`. ⚠️ **If these are not available on this
surface (anything other than the desktop app), SKIP this step and say so in one plain line** — for
example: *"Skipped creating the routines: it would have called `create_scheduled_task`, which needs
the desktop app."* Do not fail, and never claim a routine was created or repaired when it was not.
**Each prompt must be thin** — it declares
where the engine is and tells the run to read its instructions from there:

    ENGINE=<the plugin directory>
    TRIGGER=scheduled
    Run instructions: the `jobsearch:daily-run` skill
    Scripts: ~/.claude/jobsearch/run cadence.py and the engine's other scripts, run from the user's search directory

The `TRIGGER=scheduled` line is how a run tells itself from one a person typed: it passes `--scheduled` to `cadence.py drift`, and without the line drift is silent, which is the
safe direction for a task made before 0.97.0 (re-run this command to add it).

`search-strategy-weekly` gets the same lines, naming its own skill:

    ENGINE=<the plugin directory>
    TRIGGER=scheduled
    Run instructions: the `jobsearch:weekly-review` skill
    Scripts: ~/.claude/jobsearch/run cadence.py and the engine's other scripts, run from the user's search directory

**Do not restate the run steps in the task prompt.** A duplicated instruction is a stale
instruction: a prompt that repeated the whole run drifted so far it was still telling runs to edit
files retired weeks earlier.

⚠️ **The plugin-root variable is EMPTY in a plain shell** — write the absolute engine path into the
task, not the variable.

⚠️ **The user's search directory is the working directory**, always. A run that `cd`s into the
plugin reads an empty profile and reports "nothing new" as fact.

## 3. Match the cron to their message cadence

Take it from `cadence.py --cron` (the `search-daily` task) and `cadence.py --cron weekly` (the weekly review). Read the live crons with `list_scheduled_tasks` (the scheduled-task tools are not available outside the desktop app: SKIP this step there) and compare. If the cadence and
a live cron disagree, the cadence is decorative: say which differ and offer `update_scheduled_task` with the person's approval, never without it. **Only this command applies a cron.**
A scheduled run never changes its own schedule (a task re-arming itself needs approval each time, so an unattended run would stall): it prints one `CADENCE DRIFT` line and goes on.

The weekly review's hour is one the message cadence does not use on its weekday, and at least two hours from the nearest message hour. If none exists, it moves to another weekday, and
`cadence.py --cron weekly` prints the choice; tell the person the weekly time may move, and why.

If a stored cron cannot be said in the cadence words (for example `30 8 * * 1,3,5`), the cadence keeps the derived value and the migration raised one ask naming the original cron and
what it became: show that ask beside the update offer.

⚠️ **If no scheduled-task tool exists on this surface (S3a: the Chrome extension or any session without the desktop app's Code tab), the tools are not available: SKIP this step, because nothing fires on a schedule.** Print the cadence followed by
`not scheduled on this surface: messages are read when you ask for a run`, and do not claim a routine exists.

## 4. Tell them what will now happen unattended, and when

One line per routine. Say that `search-daily` reads messages from people first, in every setting, and drafts the replies (staged, never sent), and that on the days a board's schedule names it
also polls the board (a board day the computer slept through is polled at the next run). Say that it also reads LinkedIn messages and searches LinkedIn jobs when due (reading only), and that any LinkedIn warning stops the LinkedIn work until they turn it back
on. If a scheduled run could not read the LinkedIn message list, its summary says `LINKEDIN MESSAGES NOT READ` with the reason, never "no new messages". If `cadence.messages.linkedin` is `off` (carried from a 0.96 setting), say that scheduled runs read email only and that `cadence.py messages --linkedin on` changes it.

## What is known, and what is not, about the scheduled run

Two probes bear on this command (`docs/deployment.md`, § "Messaging first", carries all six). Say neither as more certain than it is.

| id | question | evidence | what it means here |
|---|---|---|---|
| P1 | can a scheduled run read the LinkedIn message list's text? | UNDETERMINED | not yet observed for a scheduled session (a session nobody is viewing reads lists by text). A scheduled run that cannot read the list says `LINKEDIN MESSAGES NOT READ: <reason>`, so nothing is hidden either way |
| P2 | how does the cadence become the task's schedule? | DOCUMENTED | [desktop scheduled tasks](https://code.claude.com/docs/en/desktop-scheduled-tasks): a 5-field cron in local time, Sunday `0`; `cadence.py --cron` writes `0 <hours> * * 1-5` (every weekday) or `0 <hours> * * *` (every day), and the weekly review runs at minute 30. Concurrent tasks are skipped, which is why the boards ride the one daily routine; after sleep one catch-up run fires for the most recent missed time |

## After the routines exist

Point the user at **`/jobsearch:linkedin`** to sign in, and **`/jobsearch:mailboxes`** to confirm
every mail account is searchable. **Both are silent failures if skipped** — an unsigned LinkedIn
session and a mailbox with no stored credential each return exactly what "nothing arrived" returns.
