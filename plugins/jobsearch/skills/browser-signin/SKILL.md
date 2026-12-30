---
name: browser-signin
description: "One-time setup of the browser jobsearch uses for LinkedIn and Indeed: installs it once, then opens a window for each site so the person signs in themselves, and saves the sign-in. Use when jobsearch says NOT READY: not signed in or signed out, or after setup. Not for browsing a site; that is the browsing agents' job."
disable-model-invocation: true
---

Set up **jobsearch's own browser**, once: install it, then let the person sign in to each site in a window of its own. Everything after this, the browsing agents
reading LinkedIn and Indeed, uses what is saved here. It never uses the person's own Chrome and never reads Chrome's cookies.

## ⛔ Nobody here types a password, a code or an address

**No agent and no script types a password, a one-time code or an email address, and none clicks anything in that window.** The person does all of it, themselves, in
the window. The script sends the browser exactly two messages: *go to the site's own sign-in page* and, at the end, *save the sign-in*. Do not ask the person for a
password or a code in chat, do not offer to type one, and do not try to help with a puzzle or a "is this you?" check: say it is theirs to do in the window.
If the person pastes a password or code into the chat anyway, do not use it and tell them to type it in the window instead.

## 1. Check it can run here

The script refuses on its own, before it installs or opens anything, and prints one `NOT READY:` line. Pass the line to the person in plain words:

- **Windows 10**: *"jobsearch's browser needs Windows 11 (Playwright's requirement: Windows 11+ or Windows Server 2019+)."* The rest of jobsearch still runs.
- **An unattended session** (a scheduled run, CI, no display): signing in needs a person at the screen. Stop and tell them to run `/jobsearch:browser-signin` in a
  session they are watching. Never set `CLAUDE_CODE_SESSION_ATTENDED` to get past this. `JOBSEARCH_BROWSER_HEADLESS` has no part in it: the sign-in window always
  shows.
- **Node 20+ missing or too old**: it names where it looked. They install Node 20 or later from nodejs.org, and on Windows restart the app they are using (the Claude app, or OpenCode) afterwards.

## 2. Run it, in the background

The script waits for the person, so a foreground run would block this session. Start it **in the background**:

```bash
~/.claude/jobsearch/run browser_signin.py
```

(`--site linkedin.com` or `--site indeed.com` limits it to one site; the default is both.) The first run installs the pinned browser runtime into
`~/.config/jobsearch/browser/runtime/`, which takes a minute or two and needs the network; it checks the package's integrity against jobsearch's pin and refuses
and removes the copy when they differ.

Then, for each site, a browser window opens at the site's sign-in page. Tell the person, in these words or close to them:

> A browser window has opened for jobsearch. Sign in to LinkedIn there yourself. When you are signed in, tell me, and I will let jobsearch know.

## 3. When the person says they are signed in

Run, for that site:

```bash
~/.claude/jobsearch/run browser_signin.py --done
```

That is the only thing to run: it tells the waiting script to save. (This session's shell has no keyboard, so pressing Enter in it does nothing; a person running
the script in their own terminal presses Enter instead.) Read the background run's output. It does the next site the same way, then ends.
If the person closes a window or does nothing for 15 minutes, that site is **not saved** and the output says so; offer to run it again for that site.

## 4. Report what was saved

The output ends with **cookie counts per domain**, never a name or a value. Say what it says and no more. **A count is not proof of a sign-in**: a site sets cookies
before anyone has signed in. jobsearch finds out the first time a browsing agent uses the site, and says `NOT READY: signed out of <site>` when it was not;
then this skill runs again for that site.

Where it lives: `~/.config/jobsearch/browser/state.json`, outside the profile and outside the plugin, readable by the account only (mode 0600; on Windows an owner-only
access list that the script reads back). It is a secret: do not print it, open it, copy it into the profile or commit it. The script refuses to save inside a git
working tree.

After this, the browsing agents work without showing a window. A person who wants to watch them sets `JOBSEARCH_BROWSER_HEADLESS=0` in the environment jobsearch's
browser server starts with, and restarts the app.

## What this skill does not do

- It does not browse, search or read any page. That is the browsing agents, through jobsearch's browser server.
- It does not send, connect, apply or post anything.
- It does not fix a sign-in that a site keeps refusing (a new-device check, a locked account): that is between the person and the site.
