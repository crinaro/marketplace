---
name: linkedin
description: Check whether LinkedIn is signed in for the job search, walk the user through signing in if it is not, then run and record one LinkedIn reply pass with the Browser pane shown (what clears a hidden-pane block).
disable-model-invocation: true
---

# LinkedIn sign-in

**LinkedIn is where the outreach funnel lives.** Replies to invitations, message requests,
acceptances and contact paths exist nowhere else on a reliable path. **A mailbox may receive some LinkedIn mail** (seen in one:
invitations, message notices, InMail replies, job alerts, application-viewed notices) **and never all of it**: it depends on each member's
LinkedIn email settings and on which address LinkedIn has. Mail is one partial source beside the browser pass: a notice is positive evidence to act
on, and no notice proves nothing, so the browser pass is what looks. A search with no session finds nothing and reports a quiet week.

## 0. ⭐ FIRST — IS THERE A BROWSER AT ALL?

**A headless / CLI session (`claude -p`) normally cannot do this work — but do not assume,
check.** Verified 2026-08-05: a terminal-launched session had neither `mcp__Claude_Browser__*` nor
`mcp__claude-in-chrome__*`. Re-probed 2026-08-14: an *app-spawned* headless session carried the
pane's read tools (`navigate`, `get_page_text`) without `computer`, and `claude -p --chrome`
carried the full `mcp__claude-in-chrome__*` family. So the presence of one tool does not imply
the family: check for the specific tools each step needs. When they are absent, nothing is wrong
with the LinkedIn session — this surface simply cannot run the command.

If neither tool family is available, say exactly that and stop:

> LinkedIn sign-in has to be done in the Claude desktop app — this session has no browser. Open
> the app and run `/jobsearch:linkedin` there.

**Do NOT report `BROWSER UNAVAILABLE`, and do NOT substitute a WebFetch.** They mean different
things and the distinction matters: `BROWSER UNAVAILABLE` says the browser is broken and the sweep
should be queued; "no browser in this session" says the sweep belongs somewhere else. And a
WebFetch of LinkedIn returns a logged-out page as HTTP 200 with plausible content — a confident,
worthless answer, which is also why CLAUDE.md bars taking any LinkedIn fact from a fetch.

## 1. Check the session

Open LinkedIn in Claude's own in-app browser and read the page:

- `mcp__Claude_Browser__preview_start` with `https://www.linkedin.com/feed/`, as a tab of your own (a fresh tab for the page, never a `navigate` on a tab
  that is already open; jobsearch 0.94.0, N8). Keep the `tabId` it returns and close the tab when you are done.
- `mcp__Claude_Browser__get_page_text` with that `tabId`

Get the user's own name with `~/.claude/jobsearch/run profile.py` — **never hard-code or guess it**.

⚠️ **MATCH THE FIRST AND LAST NAME TOKENS, NOT THE WHOLE STRING.** A profile's `full_name` often
carries a middle initial that LinkedIn does not display: "the candidate M. the candidate" in `user.json` against
"the candidate" on the page. A strict substring match reports a logged-OUT session for one that is
perfectly signed in — and the run then queues work it could have done. Caught 2026-08-05 while
testing this command.

**Signed in** → the feed text carries both name tokens plus their headline. Say so, name the
surface, stop.

**Not signed in** → a sign-in wall, or the feed without their name.

⚠️ **A logged-out LinkedIn page still returns HTTP 200 with plausible content.** Never treat
"the page loaded" as "the session works" — check for the name specifically. This failure is silent
and looks exactly like "nothing new," which is how a whole run once reported an empty inbox it
could not actually see.

## 2. If not signed in — ⛔ THE USER SIGNS IN, NOT YOU

Tell them, in plain terms:

> The Browser pane is open on LinkedIn's sign-in page. Please sign in there yourself — including
> any 2FA — and tell me when you're done. I won't see or handle your password.

**Do not type a password, do not accept one pasted in chat, and do not offer to store one.** A
password in a transcript is retained. If a password manager integration is available, the user
approves each item in the password manager's own prompt and the value never reaches this session —
that is the only acceptable assisted path.

**Do not attempt any CAPTCHA or bot check.** If one appears, the user clears it, in their own browser.

Then re-run the check in step 1 and confirm.

## 2b. ⛔ A warning ends the check (jobsearch 0.94.0, dev 1065; design-role-first.md 19.6)

The plain sign-in page is what this command exists for. **Anything else LinkedIn puts in front of the feed is a warning, and a page you cannot tell from
the feed or from the plain sign-in page counts as one:** a security or identity check, a CAPTCHA or other bot check, an unusual-activity page, a
commercial-use-limit page, a notice that the account is restricted. Stop at once: no retry, no reopening of the page, no waiting on it, no answer, no click on
it, and **open no other LinkedIn page in this run.** Close your tab, tell the person what you saw in plain words, and ask them to open LinkedIn themselves and
look. This command writes nothing about it: a warning is recorded by the passes that judge a page by script (the search's `linkedin_sweep.py search-warning`, and
`linkedin_sweep.py page-warning` for a posting page or a reply-pass page), and a warning on a page of THIS command is reported to the person, never recorded.

## 3. Report which surface the search will use

| state | what the daily run does |
|---|---|
| in-app browser signed in | **Preferred.** No Chrome, no extension, nothing that touches the user's own browser |
| in-app not signed in, Chrome extension connected | Falls back to the extension and their real Chrome session |
| neither | Reports `BROWSER UNAVAILABLE` and **queues the sweep** via `deferred.py` — the work is not lost, it waits for a session that can do it |

The LinkedIn job search is a step of its own: `/jobsearch:search linkedin attended` in the desktop app, or the scheduled search of the daily run when it can
read. This sign-in is what both need; this command never starts a search.

## 4. ⭐ Run and record one reply pass (dev 1147)

Signed in, and with the Browser pane shown, run ONE LinkedIn reply pass and record it. This is what clears the `LINKEDIN SWEEP NOT RUNNING` block, which
names this command; checking the sign-in alone records nothing. Not signed in, or no browser: stop at the steps above; nothing is recorded.

```bash
~/.claude/jobsearch/run journal.py --start linkedin            # prints the run id; use it below
~/.claude/jobsearch/run linkedin_sweep.py worklist --run <id>
~/.claude/jobsearch/run journal.py --run <id> --pass linkedin --phase dispatched
```

Dispatch `linkedin-runner` with that WORKLIST for the reply check only (no job search, no message), exactly as the daily run's LinkedIn reply sweep
does (`skills/daily-run/SKILL.md`). From its hand-back's `SURFACE` lines write the `returned` row, then judge and record the block:

```bash
~/.claude/jobsearch/run journal.py --run <id> --pass linkedin --phase returned --reached <tokens> --unreachable <tokens> --not-attempted <tokens>
~/.claude/jobsearch/run linkedin_sweep.py record --run <id> --file <the hand-back file's path> --pane-state <displayed|hidden> --check
~/.claude/jobsearch/run linkedin_sweep.py record --run <id> --file <the hand-back file's path> --pane-state <displayed|hidden>
```

**`--pane-state` is what YOUR OWN `tabs_context` says about the pane, read in this session right after the runner returns,** never the runner's `PANE`
line: a subagent reads a shown pane as hidden. A pass that read every list it attempted clears the block whatever either says; one that left a list unread
clears it when the pane was shown. Tell the person in one line what was recorded, and close the run with `journal.py --run <id> --end`.

## When to suggest this

Run it as part of setup, and **any time a run reports `BROWSER UNAVAILABLE` or a suspiciously
quiet LinkedIn pass.** A session can lapse silently; re-checking costs one page load, and the
alternative is a funnel that looks empty because nothing could see it.
