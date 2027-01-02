# Privacy and your data: ai-readiness

**The plugin sends nothing to Crinaro or anyone else.** Its helper opens no network connection and starts no other program. There is no
telemetry.

## What it reads

Nothing before you approve the app's prompt, which says what will be read. **The check** reads the settings files, folder names and sign-in file
names listed in [What the check opens, and when](../../docs/user/ai-readiness/details.md#what-the-check-opens-and-when). Settings files can hold keys; the helper takes only the listed settings from them and
keeps nothing else. The check never opens a sign-in file.

**The secret search**, `/ai-readiness:secrets`, has its own prompt and does open files that hold secrets: shell start files and histories, those settings
files, the sign-in and `.env` files the check found, and Claude's saved conversations, even where a rule of yours covers them. A value stays in the
helper's memory while its line is searched. It is never written, shown, logged or sent, and neither is a part or a length of it.

**The clean-up** reads the settings files it is about to change.

## What the AI provider sees

The conversation, as always: how many of each kind were found, which other AI tools have settings here, the starting mode, how
many folders were skipped and why, whether the project holds an old `ai-readiness` folder, and the names of your claude.ai connectors. Not the names found on your Mac, not your folders, and not how many sign-in files there are. If you ask Claude to
read a report, everything in it goes to the provider too.

The secret search adds counts: how many of two groups, in how many files, how many files were opened or not, and how far back the conversations went.
**The clean-up adds the names of the things you pick,** because the prompt you approve is part of the conversation.

## What it writes

Two files, `report.html` and `secrets.html`, in `~/ai-readiness-report`, a folder only your account can open, with a `.gitignore` beside them. Each run
replaces its own. The second holds the kind of each find, its file and line, or the project and date of a conversation. The first
holds names of your servers, plugins, connectors, folders and sign-in files. It never holds a password, a key, a command, a web address or an
email address; a name that looks like one is printed as "(a name not shown)". That check works by shape, so a secret written as plain words, or
the name of a client, can still show.

The clean-up, after you approve the change, also writes your Claude Code `settings.json` and, when you keep a plugin in one project, that project's
`.claude/settings.local.json`. It keeps no copy of either on the disk.

Any program you run can read the reports. To delete them, move the folder to the Trash and empty it. Uninstalling the plugin leaves them, and any setting it changed, in place.
Backups and synced copies are yours to remove.

## Feedback

`/ai-readiness:feedback` lays out a message and sends nothing. If you send it to the public tracker, it is public and stays. The message holds what
you typed, the plugin's version and the macOS version.

## Files from version 0.1

Never opened, changed or deleted by this version. The README says how to remove them.

Questions: marketplace@crinaro.ai
