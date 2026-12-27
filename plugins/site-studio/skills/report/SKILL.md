---
name: report
description: 'Report a fault in site-studio itself to its makers, as a public issue, after you read the exact text and say yes. Not for what an error on your site means (coordinator).'
disable-model-invocation: true
---

# Report a problem

The person typed this. A report is a public issue: anyone can read it, for good. So it says how site-studio misbehaved and nothing about
their site, they read every word first, and it is filed only on their yes. It works in any folder, with or without a site.

## 1. Ask what happened

Ask: what they did, what site-studio did, and what they expected. If this session already shows it, say it back in one sentence and ask if
that is right. If it turns out to be a refusal doing its job, explain the fix and stop: there is nothing to report.

## 2. Write the draft

Describe **the rule that misbehaved**, not the site it happened on: "the preview stops when a page has no picture", never which page. Leave out
names, addresses, page titles, file names, folder paths and any text from the site. Find the system's temporary folder:

`python3 -c "import tempfile; print(tempfile.gettempdir())"`

Write the draft there as `site-studio-report.md`, with your file-writing tool, never in the site's folder:

```text
title: one short line saying what goes wrong
## What happened
...
## What I expected
...
## Command
the site-studio command that shows it, if there is one
```

Only the title and `## What happened` are needed. On OpenCode, the app may ask the person before you write outside their project: say why first.

## 3. Print it, and show all of it

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/problem.py" --draft <the draft>`

It files nothing. Run it from the site's folder (or add `--repo <that folder>`), so it can compare the draft with the site. It adds the plugin's
version, the settings' schema number, the Python version, the operating system and the app, and nothing else about the computer.

If it refuses, nothing can be filed yet. Change the draft and run it again; never work around a refusal:

- **shapes**: a path, an email address, a phone number, a web address, a long number or a key. Take it out. Name a script as `scripts/build.py`.
- **names**: a name of theirs, or a word, title or file name from their site. Say "the page" or "the folder" instead.
- **quotes**: five words in a row that also stand on their site. Say it in other words.
- **unread**: a file it had to compare with could not be read. Fix that file first, or stop here.
- **the draft itself** (no title, an unknown heading, too long): write it as above.

When it prints, show the person **the whole printed text, word for word**, and what it was compared with. Say plainly that a name written in
lower case may not be caught, so they should read it for anything of theirs. Then ask: "File this as a public issue?"

## 4. File it, only on their yes

Run the last line it printed, exactly as it stands and as a command of its own. The app asks the person once more, with the title and a digest: that
question is theirs to answer.

- **"the text to file is not the text that was shown"**: something changed since. Print again, and show it again.
- **"Already reported"**: the address of the same report is printed. Give it to them; nothing was filed.
- **"NOT FILED"** (no `gh`, not signed in, no connection): give them the address and the text it prints, to paste themselves.
- **It must be filed from a session on their own computer**: a cloud session refuses, and a mode that never asks is denied. On OpenCode,
  `opencode run` cannot file, because no one can answer the question there: use the terminal interface or the desktop app.

If they say no, file nothing, and delete the draft. After it is filed, give them the address and delete the draft.
