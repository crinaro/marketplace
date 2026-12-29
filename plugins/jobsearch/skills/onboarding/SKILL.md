---
name: onboarding
description: Set up a NEW user's job search from scratch — read their resume, fill user.json and config.json, build presence/claims.md and presence/projects.md, and elicit the facts a resume never contains (comp floors, relocation, hard boundaries). Use when someone is installing this for the first time, says "set up my job search", "onboard me", or has run init_profile.py and needs the conversational half.
---

# Onboarding — the conversational half

## ⚠️ HOW SCRIPTS ARE RUN HERE

**Every engine script is called through the launcher, by bare name:**

    ~/.claude/jobsearch/run validate_data.py

The plugin-root variable is NOT set inside a Bash tool call, and each Bash call is a FRESH SHELL, so
a variable exported once does not carry. Resolving the engine per command worked but produced a
COMPOUND command with a QUOTED path — **which a permission allowlist cannot match, so every call
stopped for approval. An unattended run that stops for a prompt is a run that does not happen.**
The launcher makes each call a single unquoted command with a stable prefix; one allowlist entry
covers all of them, and the engine can move without editing any skill.

If the launcher is missing, reinstall it with
`python3 -X utf8 <plugin>/scripts/install_launcher.py`.



`scripts/init_profile.py --scaffold` already made the files. **Your job is the part that needs a
human: reading their resume, and asking what a resume does not contain.**

**⚠️ THIS IS THE MOST EXPENSIVE CONVERSATION THE SYSTEM WILL EVER HAVE, AND IT IS WORTH IT.**
Everything downstream — every screen, every draft, every pass/pursue call — reads what you write
here. A rushed onboarding produces a system that confidently does the wrong thing forever. Take the
time; it is one-time.

## 0. Scaffold first if it has not been done

```bash
~/.claude/jobsearch/run init_profile.py --check
```

Missing files → `--scaffold`. **Never hand-create these**; the script guarantees they validate.

**Tell the candidate which job sources the scaffold turned on, in plain words (0.76.0).** The scaffold output has a
`default sources` block (company feeds and the alert-email senders the owner chose are on; the LinkedIn job search
and the curated and portfolio boards are off) and, when a browser sweep is on by default, a `NOTICE` line. **Relay
every `NOTICE` line to the candidate verbatim, once, now:** it says which site is read in their signed-in browser
pane, that it takes no action there, and the exact command that stops it (`record.py source off <id>`). Do not
paraphrase the command. Then say the one sentence that covers every source: *"`/jobsearch:sourcing` shows each source
and turns any of them on or off."* **Then mark each notice shown**, so the coordinator does not announce it a second
time (it prints a notice once and marks it itself; this step is the first telling): for each `source-notice:<entry>`
ask the scaffold wrote, run `~/.claude/jobsearch/run record.py set source-notice:<entry> resolved_on <today> --file
asks` and `... resolution shown --file asks`.

## 1. Read the resume — and copy it, do not summarize it

Ask for it in any form (paste, file, PDF). Then:

- **`presence/claims.md` gets the resume VERBATIM.** Its own sentences, its own numbers, its own bullets.
  **`presence/claims.md` is the CLAIM UNION, not a printed artifact** — the source of truth for every
  background claim the system ever makes, in send-ready wording. A new profile has no declared
  variants, so `presence/claims.md` also doubles as the one printed resume: that is the normal, degenerate
  case, not a different mechanism. If the candidate later needs more than one printed page (e.g.
  an executive-facing page and a technical-facing page), each becomes its own variant file,
  declared in `data/resume_variants.jsonl` — see `docs/data_model.json`'s `resume_variants` store
  entry. A printed version the candidate already has as a file (`.docx`, `.md`, `.txt`, or a Google Doc
  fetched through the Drive connector as one of those) goes into its declared variant with
  `~/.claude/jobsearch/run record.py presence-import <variant-id> --from-file <file>`, which copies it word for word and records it.
  Then `~/.claude/jobsearch/run record.py presence-docx <variant-id> --attended` writes the variant's Word file in
  the default layout (local `.docx` output only). Tell the candidate that they may fix its spacing, text size and
  margins in Word, the team keeps that layout on every update, and a change to its words is asked about, never
  overwritten silently.
  **Paraphrasing at this step
  poisons everything downstream** — a summarized bullet once dropped the clause naming an
  employer's marquee customers, and the sentence survived while the credential in it did not.
  Copy. Do not improve.
- **`user.json`** gets name, city/metro, contact details, LinkedIn URL, mailboxes.
- **`presence/projects.md`** gets one entry per substantial thing they built, each with a
  **`Surface when:`** trigger naming the kind of JD it answers. This is what later drafts grep.

## 2. Elicit what the resume does NOT say — the actual value of this step

A resume is a public document, written to be safe. The facts that win roles are usually absent from
it. **Ask these, and record the answers in a `## Additional Detail (elicited beyond the resume)`
section of `presence/claims.md`:**

1. **Customers, scale and numbers that were left off.** "Your resume says you built X — who used
   it? How many? What did it save?" Marquee customer names are routinely omitted and are routinely
   the most persuasive fact available.
2. **Compensation, precisely, and the BASIS.** Floors are **base salary**, not total. Ask for a
   floor per setting — remote, hybrid, onsite-local, relocation — because they genuinely differ.
   **An office inside their commute radius is a LOWER bar than relocation**; conflating them
   silently mis-screens roles.
3. **Geography.** Commute anchor and realistic radius in minutes. Where would they actually move,
   and for what? Remote acceptable?
4. **⭐ What they will NOT do.** The most under-asked question in job search. Deep-IC roles with no
   org influence? Pure sales quotas? Domains they are done with? **Record these as
   `positioning.scope_boundaries`.** Naming a limit makes everything else more credible — and it
   stops the system spending weeks sourcing roles they would decline.
5. **Titles they are actually targeting**, plus the ladder synonyms their industry uses (Staff VP,
   Executive Director, Lead Director, Managing Director all mean different things in different
   sectors).
6. **Availability**, and whether their current employer knows.

**Ask these one or two at a time, conversationally.** A wall of twenty questions gets skimmed
answers, and skimmed answers become confident wrong screens.

## 2b. ⭐ Affiliations — one question, asked of everyone (jobsearch 0.91.0)

Ask exactly this, once:

> **"Which schools, bootcamps, past employers and communities are you part of? List them in the order you would lean
> on them."**

**Past employers default from the resume you read in step 1:** show them as a list for the candidate to confirm,
trim or reorder, and add nothing they did not confirm. Schools, bootcamps and communities (a guild, an alumni group, a
meetup they run) come from their answer only. **The order is theirs**: it is the order later outreach leans on them, so
keep it exactly as they give it. A LinkedIn page address is optional; take one only if they give it (a school,
company or group page, in any of LinkedIn's spellings: the script stores one form). For a school or bootcamp, ask
whether it has a career services office they can use (`"career_services": true`, or its https address).

Record the answer with the one writer, never by editing `user.json`:

```bash
~/.claude/jobsearch/run record.py affiliations '[{"kind": "school", "name": "<as they write it>", "linkedin_url": "<optional>"}, {"kind": "employer", "name": "<as they write it>"}]'
~/.claude/jobsearch/run record.py affiliations --none      # they answered, and there are none
~/.claude/jobsearch/run record.py affiliations             # read back: AFFILIATIONS listed | none | not-asked
```

`kind` is one of `school`, `bootcamp`, `employer`, `community`. A refusal prints what to fix and writes nothing; read it
to them and ask again. **`--none` only when they said "none"**: if they set the question aside, write nothing, and
it stays "not asked" (the next attended daily run asks it once). An affiliation only shapes a lookup link the
candidate opens; nothing searches for people from it.

## 2c. ⭐ LinkedIn headline and skills — one question (presence-report)

Ask once: **"Do you have a LinkedIn profile? If so, what do its headline and skills say today?"** Record the answer
with the one writer (`kind` stated, by the candidate):

```bash
~/.claude/jobsearch/run record.py presence-state linkedin status none          # no LinkedIn profile
~/.claude/jobsearch/run record.py presence-state linkedin status skip          # has one, will not state it
~/.claude/jobsearch/run record.py presence-state linkedin headline --text-file <f>
~/.claude/jobsearch/run record.py presence-state linkedin skills --from-file <f>    # one skill per line
```

**A stated `none` or `skip` ends the question**: nothing asks it again until they state `active` (stating a headline
or skills does that). If they set it aside, write nothing; the next `/jobsearch:strategy-review` asks it. The
engine never edits their profile: the coverage report only compares what they stated with what they are aiming for.

## 3. Show the cadence — say the trade-off out loud

```bash
~/.claude/jobsearch/run cadence.py
```

The default reads messages from people on every weekday at 8:00 and 15:00, polls the LinkedIn job search on Tuesday and Friday and the employer career pages on Monday. **Tell them what that costs them in latency**,
not just in tokens: a reply may sit until the next message hour, never because a setting withheld it, since reading messages and drafting replies is on in every setting.
**They should choose knowing that**, rather than discover it when a recruiter's message sits for a day. Changing it later is `/jobsearch:cadence`.

## 4. Hand over credentials — never take them

Point at `CREDENTIALS.md` and stop. **Do not ask for a password, do not offer to store one, do not
accept one if it is pasted.** If they paste a credential, tell them plainly to rotate it.

They need: an IMAP app password in their own OS keychain, and, if they want LinkedIn or
Indeed read, one run of `/jobsearch:browser-signin`: jobsearch has its own browser (Node 20 or later)
and they sign in to each site themselves, in its window. **Say clearly that this runs on the computer
where they signed in, never from a phone or the cloud**; it is roughly half the outreach funnel.

## 5. Verify, then prove it works

```bash
~/.claude/jobsearch/run validate_data.py     # must be clean on an empty profile
~/.claude/jobsearch/run profile.py           # reads back what you just wrote
~/.claude/jobsearch/run profile.py --screen-all
```

**Read `profile.py` back to them.** It renders their comp tiers, geography and signature from the
config — if anything reads wrong, it is wrong in the data, and this is the cheapest moment to fix
it.

## 5b. ⭐ Seed the search plan — every run works the network

A new profile gets one search plan whose outcomes are **`access` and `role`** (jobsearch 0.86.0, owner ruling 1): the daily
run works the candidate's network on every run, whatever the plan says, and sources roles on top of that. Seed it once:

```bash
~/.claude/jobsearch/run record.py create default-plan '{"subject_kind":"search","subject_id":"default","outcomes":["access","role"],"status":"active","play_id":null}' --file plans
```

Then `validate_data.py` must still be clean. Do not seed `outcomes: ["role"]` alone: that is the pre-0.86.0 shape, which the
migration only exists to carry forward for profiles that already have it. The plan's `goal` and `approach` stay empty; the
candidate writes those, and no shipped code path writes them.

## 6. Seed the pipeline with ONE role, end to end

Do not leave them with an empty system. Take one real job posting they care about, walk it all the
way through — sourced, researched, screened against their comp floors, a draft written — and show
them the dashboard. **A system that has done one useful thing gets used; an empty one gets
abandoned.**

## 7. ⭐ One question: by itself, or only when they ask? (jobsearch 0.105.0)

Everything so far runs only when they ask. Ask exactly this, once:

> **"Should the search run on a schedule, or only when you ask? On a schedule it reads your messages at the hours above and drafts replies while you are busy; the computer has to be on
> and the Claude app open. If only when you ask, a message waits until you start a run."**

- **On a schedule:** run `~/.claude/jobsearch/run cadence.py runs scheduled`, then invoke `/jobsearch:setup-routines`. It creates one task, `search-daily`, as a thin pointer to the plugin's
  own skill, with the cron taken from the message cadence they chose in step 3.
- **Only when they ask:** run `~/.claude/jobsearch/run cadence.py runs on-demand`, and create nothing. Tell them the command: `/jobsearch:daily-run`. Nothing will report a
  missing schedule after that.
- **They set it aside:** write nothing, create nothing, and say `/jobsearch:cadence` sets it later.
- **On OpenCode, do not ask:** nothing can be scheduled there. Say that it runs when they ask, with `/jobsearch:daily-run`.

Both are complete setups; do not steer them. Either can be changed any time with `/jobsearch:cadence`.

⚠️ **Never hand-write a scheduled-task prompt.** Pinning run steps into a per-machine file is
precisely what made an earlier version unmaintainable: a plugin improvement could never reach an
installed routine, and one prompt drifted so far it was still telling runs to edit files retired
weeks earlier.

## 8. Verify, and hand them the one command they need to remember

```bash
~/.claude/jobsearch/run doctor.py
```

Green means the profile is healthy AND current with the installed plugin. **Tell them this is the
command to run after any plugin update** — it is the only thing that catches a config that has
fallen behind the engine, or a schedule that no longer matches the message cadence they chose.

Then tell them, in one line each: when the runs happen, or that they start one with `/jobsearch:daily-run`; that `/jobsearch:strategy-review` looks at how
the search is going whenever they want it, and never by itself; and that **nothing is ever sent on their behalf.**

## Last steps — connect the two surfaces the search actually reads

**Both are required, and BOTH FAIL SILENTLY IF SKIPPED.** A profile with neither is a search that
reports a quiet week forever, because it has nothing to read.

1. **`/jobsearch:mailboxes`** — the mail accounts. An unreachable account does not raise; the
   sweep just covers less and reports the smaller result as the whole picture.
2. **`/jobsearch:linkedin`** — the browser session. **A mailbox may receive some LinkedIn mail and never all of it**
   (it depends on the member's LinkedIn email settings and on which address LinkedIn has), so mail is one partial source
   beside the browser: a notice is positive evidence to act on, and no notice proves nothing. The browser is what looks for
   replies, acceptances and message requests. Once signed in, the session persists across runs. The LinkedIn job search
   (off until `/jobsearch:sourcing` turns it on) is a step of its own: it runs from the scheduled daily run when its page
   reads, and `/jobsearch:search linkedin attended` runs it with the person present. If LinkedIn ever
   shows a warning, the scheduled search turns itself off and the next session starts with a `LINKEDIN WARNING` line.

⛔ **The user signs in themselves, in their own browser.** Never ask for a password, never store
one, never sign in on their behalf.

## What NOT to do

- **Do not invent a fact to fill a field.** An empty field is honest; a plausible guess becomes a
  claim in a cover letter three weeks later.
- **Do not set comp floors "provisionally."** They are the screen. A guessed floor silently
  discards real roles or fills the pipeline with ones they would never take.
- **Do not create a schedule they did not ask for**, and do not call a search that runs on demand unfinished.
- **Do not skip the boundaries question** because it feels negative. It is the highest-signal
  answer in this whole conversation.
