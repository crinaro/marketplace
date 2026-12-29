---
name: cadence
description: "Show or change whether the search runs on a schedule or only when asked, how often messages are checked, which job boards are polled on which days (every weekday, weekly, Tuesday and Friday, or off), and the recruiter batch week. Use when the user wants the search to check more or less often, or to stop or start running by itself. Not for turning a source on or off; that is /jobsearch:sourcing. Not for creating the scheduled run; that is /jobsearch:setup-routines."
argument-hint: "[runs|messages|schedule|recruiters]"
disable-model-invocation: true
---

Show, and change, whether the search runs by itself, and the two cadences: **how often messages from people are read** (email and LinkedIn), and **which days each job board is polled**. The command only relays
`cadence.py` and runs its setters. Nothing here is decided in prose.

**Reading messages and drafting replies is on in every setting.** No cadence turns either off. The message hours say how often a scheduled run looks, and the board
schedule says which boards that run polls. A reply waits for the next run, never for a setting. Deterministic work (mail digests, the dashboard) is free whatever you set.

## 1. Show where they are

```bash
~/.claude/jobsearch/run cadence.py
~/.claude/jobsearch/run cadence.py schedule --list
```

The first prints whether the search runs on a schedule or on demand, the message cadence (the days, the hours, and whether LinkedIn messages are read on scheduled runs), the cron it implies, and the recruiter batch week.
The second prints every board with its schedule, its last reached poll and its next slot, then a `NOT SCHEDULED` line for every board nobody polls.

## 2. If they named a change, make it with the setters

```bash
~/.claude/jobsearch/run cadence.py runs <scheduled|on-demand> [--dry-run]
~/.claude/jobsearch/run cadence.py messages --days every-weekday --hours 8,15 [--linkedin on|off] [--dry-run]
~/.claude/jobsearch/run cadence.py schedule <board> <every-weekday|weekly|tue-fri|off> [--on mon..fri] [--split on|off] [--dry-run]
```

Never a hand edit of `config.json`: the setters validate first and write atomically, and say what they wrote. `<board>` is a board's channel id,
`linkedin-jobsearch` (the LinkedIn job search), or `company-pages` (every employer career page together, which `--split on` spreads over its own days). `--on` goes with
`weekly` only. An unknown board is refused, with the list of boards.

A board is **due** when one of its own days has passed since its last poll that reached it. So a Tuesday-and-Friday board the machine slept through on Tuesday is polled
on Wednesday, and one already polled on Tuesday is not polled again until Friday. A board with no schedule is not polled, and every run says so with a `NOT SCHEDULED` line:
a board never falls back to a default.

The days hold for every ordinary run, one the person starts included, so asking for a run twice a day does not poll a weekly board twice. The run's summary names the boards it
skipped. To check every board that is on, whatever its day, they start `/jobsearch:daily-run attended`; it leaves out only a board already checked today, and LinkedIn keeps its own
days. `/jobsearch:search <board> attended` looks at one.

## 2b. ⭐ On a schedule, or only when they ask (jobsearch 0.105.0)

`cadence.py runs on-demand` stores the choice: nothing then reports a missing schedule or a next run time, and the start of a session says when the last run was and how to start
one. The hours and board days stay stored, so `cadence.py runs scheduled` brings them back. **It changes when things run, never what a run may do.** Tell them what on demand
costs in one line: a message from a recruiter waits until they start a run.

**The setting does not stop a desktop task that is already on.** After changing it, where the desktop app's scheduled-task tools exist, call `list_scheduled_tasks` and find `search-daily`:
- **to on demand**, and the task is on: ask *"Your daily run is still scheduled. Turn it off?"* On a yes, `update_scheduled_task` with `enabled: false`. It is a pause, so it can be turned back on.
- **to scheduled**, and the task is off: ask to turn it on, and on a yes `update_scheduled_task` with `enabled: true`. No task at all: `/jobsearch:setup-routines` creates it.

⚠️ **If those tools are not available on this surface (anything other than the desktop app's Code tab), SKIP this and say in one plain line** that the setting is saved, and that a schedule
already on keeps running until they switch it off on the Scheduled page of the Claude desktop app. On OpenCode nothing can be scheduled, so every run is on demand there whatever is stored.

## 3. ⭐ A message cadence change takes effect only when it is applied to the schedule

The message cadence is one cron, and the scheduler holds the one that actually fires. **Changing `config.json` alone changes nothing about when a run starts.** Say so, then
point to `/jobsearch:setup-routines`, which compares `cadence.py --cron` with the live `search-daily` task and offers to update it (`update_scheduled_task`) with the person's approval. Only that
command, in the Code tab, applies a cron. A scheduled run never changes its own schedule: it prints one `CADENCE DRIFT` line when it started on a day the cadence does not
name, and goes on. A start at the wrong hour on a message day cannot be told apart from a catch-up or a Run now, so the hour is checked
only by `/jobsearch:setup-routines`, against the live task.

⚠️ **If no scheduled-task tool exists on this surface** (anything other than the desktop app's Code tab, where the tool is not available), SKIP the update offer, print the cadence and say, in one plain line:
*"not scheduled on this surface: messages are read when you ask for a run."* Never say a schedule was changed when it was not.

## 4. The recruiter batch

The recruiter check-ins are one batch a month, not a schedule per person. `recruiters.batch_week` (1 to 4, default 2) names the week of the month, and `recruiters.gap_weeks`
(1 to 8, default 3) the quiet gap: in that week, every recruiter you have not been in touch with inside the gap is in the batch. `cadence.py recruiter-batch` shows who.
Change the two numbers in `config.json` only when they ask; they are theirs to tune.

## 5. Confirm the trade honestly

Tell them what they just bought or gave up, in latency rather than tokens. Fewer message hours means a reply may sit longer; fewer board days means a new role may be seen later.
That is usually fine for a job search, but they should hear it now, not discover it when a message sits overnight.
