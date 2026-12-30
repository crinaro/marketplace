---
name: secrets
description: 'Search shell histories, settings, sign-in files and saved Claude conversations on this Mac for passwords, keys and tokens, with a local program; no value reaches the AI. Use when someone asks whether secrets are lying in files or old conversations. Asks first.'
---

# Search this Mac for saved secrets

A local program does the search. **You never open a file it searches, and never search for a secret yourself**: that would send it to the
AI provider.

1. The tools may be deferred. Find them by name: `mcp__plugin_ai-readiness_helper__about` and `mcp__plugin_ai-readiness_helper__scan`. If
   they do not exist, the helper did not start: say so and stop.
2. Call `about` with `task` set to `secrets`. If it says there is no check in this session, offer `/ai-readiness:check`; the search uses
   the list a check makes.
3. Say in one line that the app will now ask, and that the prompt holds the whole of what will happen. Call `scan` with the statement,
   copied exactly. It takes up to a minute. If they decline, nothing was read: say so and stop.
4. Show the counts as they are. If no file could be opened, say that first: it is not a clean result. Then say:
   - the report is `~/ai-readiness-report/secrets.html`; open it from Finder (Go, Go to Folder, `~/ai-readiness-report`) or with
     `open ~/ai-readiness-report/secrets.html` in a terminal;
   - it is a list of where secrets are: do not share or sync it, and move the folder to the Trash when done with it;
   - the first step for anything real is to replace the key at the service that gave it. Taking it out of the file comes second.

**Never ask the person to paste a secret, and do not open the report or a file it names unasked.** If they ask you to, say first that what
is read goes to the AI provider, and wait for their answer. It finds shapes: do not call the Mac clean when it finds none, nor call
every find a secret.
