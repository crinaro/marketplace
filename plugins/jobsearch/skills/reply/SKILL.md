---
name: reply
description: "Draft the reply to one person who wrote to the candidate (email or LinkedIn), now, staged in outreach/drafts.md and never sent. Use when the messages block says a reply was NOT DRAFTED, when the user asks for a reply to a particular person, or when the dashboard lists a new contact to reply to or ignore. Not for the monthly recruiter check-ins; the daily run drafts those in the batch week. Not for the cover letter that goes with an application; that is cover-letter-writer."
argument-hint: "contact:<person id> | message:<message id> [--ignore]"
disable-model-invocation: true
---

Draft the reply one person is owed, in the candidate's voice, in this session. The command composes two scripts and one agent and decides nothing in prose: `dispatch_packet.py
--drafts` decides whether anything is owed, `outreach-drafter` writes it, and sending stays the candidate's own act.

The argument (the words after the command) is `contact:<person id>`, as the `NOT DRAFTED` line printed it, or `message:<message id>` (optionally with `--ignore`), as a new-contact line of the dashboard or of the mail sweep printed it. With no
argument, ask which person: the messages block (`~/.claude/jobsearch/run coordinator.py`, its first lines) lists everyone who wrote and is still waiting.

## 0. A new contact (`message:<message id>`)

A stranger wrote about a job, and the mail sweep kept the message and asked about the sender (jobsearch 0.97.0). No draft is made until you choose, so this step runs first, and only for a `message:` argument.

```bash
~/.claude/jobsearch/run people_mail.py --settle <message id>             # reply: add the sender as a contact
~/.claude/jobsearch/run people_mail.py --settle <message id> --ignore    # ignore: the sender's message text and subject are removed, the rows stay
```

- **Reply (no `--ignore`).** The script adds the person from the sender's own name and address (an address already on file is reused, never duplicated), makes every cold message from that address theirs, and
  answers the question `added`. Its last line is `contact:<person id>`: use that id as `<person id>` in step 1 and go on through steps 1 to 3 as for any reply. A question already answered `added` prints the same
  last line, so running it again is safe. **A question already answered `ignored` still takes a reply** (the person changed their mind, or the sender was ignored by mistake): the person is added and the question
  becomes `added`, but the text of the messages removed when it was ignored stays removed, so say so and draft from what the person tells you.
- **`--ignore`.** The script answers the question `ignored`, removes the text and the subject of that sender's stored messages (every row stays, with a note where the text was and an empty subject) and the question no longer quotes the subject and prints one line. Say so in one line and **stop**:
  nothing is drafted. A later message from that address is counted as not linked and raises no new question.
- **Exit 1** is a refusal (no such question, the message is not a cold one, or an `added` question was asked to be ignored: a person already added is never un-added). Relay the line as printed and stop. **Exit 3** is `NOT SETTLED`: the profile is not
  at 0.97.0, or another run holds the run lock; say which and stop.

## 1. Build the brief

```bash
~/.claude/jobsearch/run dispatch_packet.py --drafts --contact <person id>
```

- **Exit 0** prints the brief: one `SOURCE inbound:<message id>` line for that person's newest message, with what they asked and the `in-reply-to` to thread with. Go to step 2.
- **Exit 1** prints nothing: nothing is owed to that person (no message from them, or a draft is already staged). Say so in one line, and name `outreach/drafts.md` when a draft is staged.
- **Exit 2** is a refusal (the person is not on record). Relay the line on stderr as printed, and stop.
- **Exit 3** is `NOT CHECKED`. Say what could not be read and stop; never read it as nothing owed.

`--contact` drafts one person's reply and computes no plan message, and it refuses a `play:` line (exit 2).

**When the person says "draft it" about a plan's next message** (a line of the run summary or the status that reads "... was not drafted"), do not ask them for a command. Look the role up with
`~/.claude/jobsearch/run play_drafts.py --status --json`, run the `command` it names for that role (`dispatch_packet.py --drafts --source play:<opp id>:<step id>`; it refuses a step that is not the
role's next message, and its packet carries the trigger `asked`), dispatch the drafter as in step 2, and then run `~/.claude/jobsearch/run play_drafts.py --record`. Tell the person only that the message is drafted and why.

**While a reply to that same person is staged and unsent, the plan's next message waits on it.** The line then reads "... waits on your reply draft to <name>" and offers nothing to
draft, and a `play:` line handed in for that person is refused with that same sentence (exit 2): do not hand one in. Tell the person the next message waits on their reply, and the two
ways it ends: they send the reply and tell you, so it is recorded; or they discard it by setting the entry's `**Status:**` in `outreach/drafts.md` to `MOOT <date>`. A discarded reply
means they chose not to answer that message: they are no longer listed as waiting for a reply until the person writes again, and the next run drafts the plan's next message. Either way,
the reply is never drafted a second time.

## 2. Dispatch the drafter, once

Spawn `outreach-drafter` with the brief pasted into its prompt and nothing else asked of it, and name the profile root (`CLAUDESEARCH_ROOT=<root>`) when this session is not inside it. The agent
stages the reply in `outreach/drafts.md` with `**Source:** inbound:<message id>`, runs `precondition.py` on it, and hands back a path and a verdict.

A reply that closes the thread (a rejection, or "not my search" with no pointer) is not drafted: the agent says so, and you relay it.

## 3. Hand it over

Say who the draft is for, that it is staged and **not sent**, and where it is (`outreach/drafts.md`, or the dashboard's messages section). Sending is theirs: they review it, then send it
themselves, or approve the staged mail draft through the outbox. Never click Send, Connect or Invite, and never say a message went out.
