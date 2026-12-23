---
name: linkedin
description: Check whether LinkedIn is signed in for the job search, walk the user through signing in if it is not, then run and record one LinkedIn reply pass (what clears a `LINKEDIN SWEEP NOT RUNNING` block).
disable-model-invocation: true
---

# LinkedIn sign-in

**LinkedIn is where the outreach funnel lives.** Replies to invitations, message requests,
acceptances and contact paths exist nowhere else on a reliable path. **A mailbox may receive some LinkedIn mail** (seen in one:
invitations, message notices, InMail replies, job alerts, application-viewed notices) **and never all of it**: it depends on each member's
LinkedIn email settings and on which address LinkedIn has. Mail is one partial source beside the browser pass: a notice is positive evidence to act
on, and no notice proves nothing, so the browser pass is what looks. A search with no session finds nothing and reports a quiet week.

## 0. ⭐ FIRST — IS THERE A BROWSER AT ALL?

The browser is **jobsearch-browser**, which only the browsing agents hold (jobsearch 0.103.0; this session opens no page). Check the machine first:

```bash
~/.claude/jobsearch/run whoami.py --can browser
```

Exit 1 means Node 20+ is not on the PATH, so jobsearch-browser cannot run here. Say exactly that and stop:

> LinkedIn needs jobsearch's own browser, and this machine does not have Node 20 or newer. Install it, then run `/jobsearch:browser-signin`.

**Do NOT report `BROWSER UNAVAILABLE`, and do NOT substitute a WebFetch.** They mean different
things and the distinction matters: `BROWSER UNAVAILABLE` says the browser is broken and the sweep
should be queued; "no browser on this machine" says the sweep belongs somewhere else. And a
WebFetch of LinkedIn returns a logged-out page as HTTP 200 with plausible content — a confident,
worthless answer, which is also why CLAUDE.md bars taking any LinkedIn fact from a fetch.

## 1. Check the session

The session is checked by the pass in step 4, not by this session: dispatch `linkedin-runner` (it opens the feed in its own lane and reads the person's name there). Get the user's own name with
`~/.claude/jobsearch/run profile.py` — **never hard-code or guess it**; the runner takes it from the same place.

⚠️ **MATCH THE FIRST AND LAST NAME TOKENS, NOT THE WHOLE STRING.** A profile's `full_name` often
carries a middle initial that LinkedIn does not display: "the candidate M. the candidate" in `user.json` against
"the candidate" on the page. A strict substring match reports a logged-OUT session for one that is
perfectly signed in — and the run then queues work it could have done.

**Signed in** → the runner's feed read carries both name tokens plus their headline. Say so, stop.

**Not signed in** → the runner hands back `BROWSER UNAVAILABLE` with the reason jobsearch-browser gave (`NOT READY: ...`).

⚠️ **A logged-out LinkedIn page still returns HTTP 200 with plausible content.** Never treat
"the page loaded" as "the session works" — check for the name specifically. This failure is silent
and looks exactly like "nothing new," which is how a whole run once reported an empty inbox it
could not actually see.

## 2. If not signed in — ⛔ THE USER SIGNS IN, NOT YOU

Send them to **`/jobsearch:browser-signin`**, which opens a window of jobsearch's own browser for LinkedIn and saves the sign-in. Tell them, in plain terms:

> Please run `/jobsearch:browser-signin` and sign in to LinkedIn in the window it opens yourself, including any 2FA. I won't see or handle your password.

**Do not type a password, do not accept one pasted in chat, and do not offer to store one.** A
password in a transcript is retained. **Do not attempt any CAPTCHA or bot check.** If one appears, the user clears it, in that window.

Then re-run this command and confirm.

## 2b. ⛔ A warning ends the check (jobsearch 0.94.0, dev 1065; design-role-first.md 19.6)

The plain sign-in page is what this command exists for. **Anything else LinkedIn puts in front of the feed is a warning, and a page you cannot tell from
the feed or from the plain sign-in page counts as one:** a security or identity check, a CAPTCHA or other bot check, an unusual-activity page, a
commercial-use-limit page, a notice that the account is restricted. Stop at once: no retry, no reopening of the page, no waiting on it, no answer, no click on
it, and **open no other LinkedIn page in this run.** Close your page, tell the person what you saw in plain words, and ask them to open LinkedIn themselves and
look. This command writes nothing about it: a warning is recorded by the passes that judge a page by script (the search's `linkedin_sweep.py search-warning`, and
`linkedin_sweep.py page-warning` for a posting page or a reply-pass page), and a warning on a page of THIS command is reported to the person, never recorded.

## 3. Report which surface the search will use

| state | what the daily run does |
|---|---|
| jobsearch-browser signed in | The only browser. Nothing touches the user's own Chrome |
| not signed in, or Node missing | Reports `BROWSER UNAVAILABLE` and **queues the sweep** via `deferred.py` — the work is not lost, it waits for a session that can do it |

The LinkedIn job search is a step of its own: `/jobsearch:search linkedin attended`, or the scheduled search of the daily run when it can
read. This sign-in is what both need; this command never starts a search.

## 4. ⭐ Run and record one reply pass (dev 1147)

Signed in, run ONE LinkedIn reply pass and record it: that is how replies and acceptances
reach the profile; checking the sign-in alone records nothing. Not signed in, or no browser: stop at the steps above; nothing is recorded.

```bash
~/.claude/jobsearch/run journal.py --start linkedin            # prints the run id; use it below
~/.claude/jobsearch/run linkedin_sweep.py worklist --run <id>
~/.claude/jobsearch/run journal.py --run <id> --pass linkedin --phase dispatched
```

Dispatch `linkedin-runner` with that WORKLIST for the reply check only (no job search, no message), exactly as the daily run's LinkedIn reply sweep
does (`skills/daily-run/SKILL.md`). From its hand-back's `SURFACE` lines write the `returned` row, then judge and record the block:

```bash
~/.claude/jobsearch/run journal.py --run <id> --pass linkedin --phase returned --reached <tokens> --unreachable <tokens> --not-attempted <tokens>
~/.claude/jobsearch/run linkedin_sweep.py record --run <id> --file <the hand-back file's path> --check
~/.claude/jobsearch/run linkedin_sweep.py record --run <id> --file <the hand-back file's path>
```

`record` takes no pane flag (jobsearch 0.103.0). A pass that read every list it attempted clears the block; one that left a list unread does not. Tell the person in one line what was recorded, and close the run with `journal.py --run <id> --end`.

## When to suggest this

Run it as part of setup, and **any time a run reports `BROWSER UNAVAILABLE` or a suspiciously
quiet LinkedIn pass.** A session can lapse silently; re-checking costs one page load, and the
alternative is a funnel that looks empty because nothing could see it.
