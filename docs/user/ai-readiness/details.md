# ai-readiness in detail

The detail behind [the ai-readiness page](../../../plugins/ai-readiness/README.md): what each step opens, what the clean-up changes, and what stops an
AI tool from reading a file.

## What the check opens, and when

Nothing before your yes. After it:

- **It opens settings files, and reads them even if a rule of yours covers them:** Claude's own (yours, this project's, your
  organization's, the desktop app's list of servers), Codex's and Grok Build's, and the same files in your other projects.
- **It lists folder names:** the open project, then your home folder, eight levels down, for ten seconds each at most. In Desktop, Documents and
  Downloads it looks only if your Mac already lets the app in; it never makes your Mac ask. It asks macOS which permissions the app already has.
- **It checks whether sign-in files are there,** by name: SSH keys, cloud tools, GitHub, npm, Docker, `.env` files and others. The check never opens one.
- **It stays out** of folders your `Read` deny rules or sandbox rules close, other people's folders, app data in `~/Library`, other disks, and links.

**What reaches the conversation,** and so the AI provider: how many of each kind were found, which other AI tools have settings here, the mode
a session starts in, how many folders were skipped and why, whether this project holds an old `ai-readiness` folder, and the names of your
claude.ai connectors, which Claude already has. The names it finds on your Mac go only into the report.

## What the clean-up changes

Three things, and nothing else: a plugin of yours turned off (or kept in one project), an MCP server blocked by its name, and `Read` deny
rules for a kind of sign-in file. It writes `settings.json` in your Claude Code settings folder and, for "here", the project's
`.claude/settings.local.json`. Before the prompt it reads those files again; if one changed, is a link, or is not strict JSON, it changes
nothing. **The names of the things you pick go into the conversation,** because the prompt must show them. You can undo the last change in
the same session, and each change says how to take it back by hand later.

A project that turns a plugin on itself keeps it. A blocked name is a setting, not a wall: the same server under another name starts. Plugins
synced from your claude.ai account are not in the report; turn those off in Customize. Connectors, hooks, saved rules, the mode and the
sandbox have steps by hand in the report.

## What the secret search opens

After its own yes, **even where a rule of yours covers the file:** your shell's start files and histories, the settings files the check reads,
the sign-in and `.env` files it found, and Claude's saved conversations with their large pastes and outputs, newest first. The report says how
far back it got. A local program does the search. **No value, or part of one, goes into the report, the conversation or any file.** The conversation
gets counts only.

It knows shapes. It misses a secret written as plain words, and names some things that are not secrets. It does not open the Keychain, your
documents, your code, conversations of other AI tools, or Claude Code's copies of edited files. **If it finds a real key, replace it at the
service that gave it:** taking it out of the file does not make it unread.

## What stops an AI tool from reading a file

From weakest to strongest: a deny rule, which Claude's file tools follow and a script does not; the same rule with the sandbox on, which holds
for every command that runs in the sandbox; taking the secret out of the file; and a separate Mac account or virtual machine that never had it.

## What it cannot tell you

- **A setting in a file is not proof that a thing is on.** Type `/status` in a terminal, or look at Customize and the mode selector in the app.
- **It does not see** the Keychain, sign-ins kept in environment variables, settings an organization delivers another way, rules set during a
  session, what a plugin itself brings, or AI tools other than Claude, Codex and Grok Build.
- **The list of connectors is written by Claude** from what the session shows it. Check it in the app under Customize, Connectors.
- **"No file found" means** not under its usual name, where this looked.
- What each mode lets Claude read comes from the vendor's pages, read on 2026-12-29. A cell the vendor does not state says so.

## If privacy is a concern

Settings limit what Claude does; a separate environment limits what it can reach at all. The report ends with that pattern in seven steps.
Anthropic's guide: [sandbox environments](https://code.claude.com/docs/en/sandbox-environments).

## If you used 0.1

0.1 made an assessment of an organization. 0.2 does not, and it never opens, changes or deletes an old one. `/ai-readiness:coordinator` is
gone. `/ai-readiness:delete-assessment` explains how to remove an old `ai-readiness` folder by hand, which is worth doing: it lists weak points.
