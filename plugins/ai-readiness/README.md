<h1><img src=".claude-plugin/icon.png" width="40" height="40" align="top" alt=""> ai-readiness</h1>

ai-readiness shows you what the AI tools on your Mac can reach, in one private report, with one change you can make for each thing it finds.

## What it does for you

| you type | you get |
|---|---|
| `/ai-readiness:check` | a report of what can act without asking you, what can send information out, and which sign-in files an AI tool could read |
| `/ai-readiness:clean-up 1 3` | the things with those numbers turned off, blocked or closed. You see the exact change first |
| `/ai-readiness:secrets` | a second report of where passwords and keys are saved in files on this Mac. The AI never sees one |
| `/ai-readiness:feedback` | a problem or a suggestion laid out for you to send |

Run the check first. The clean-up and the secret search use what it found, in the same session. It looks at Claude, Codex and Grok Build.

## What you need

- **A Mac**, and the Claude desktop app (Code tab) or Claude Code in a terminal. VS Code should work but hasn't been tested. It doesn't run in OpenCode. On Windows, on Linux and in cloud sessions it
  refuses and reads nothing.
- Claude Code 2.1.331 or later.
- Python 3.9 or later, which comes with Apple's developer tools. **If your Mac doesn't have them, a dialog from Apple asks to install them the first
  time.** Accept it, wait for it to finish, then quit and reopen the app.

On an employer's or school's computer, their rules decide whether you may run it. Security software may notice it, because programs that steal sign-ins
look for the same file names.

## Install

In a terminal, in the folder of the project you'll use it in:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install ai-readiness@crinaro-marketplace --scope project
```

Quit and reopen the app, open a session in that folder, and type `/ai-readiness:check`.

## What it reads, changes and sends

**Before your yes, it reads nothing.** The app shows you what will be read and asks.

- **The check** reads settings files, lists folder names, and looks for sign-in files by name. It doesn't open a sign-in file. It reads the settings files even
  if a rule of yours covers them.
- **The secret search** asks separately. It does open files that hold secrets, even where a rule of yours covers them. A local program does it, and no value, or
  part of one, goes into the report, the conversation or any file.
- **The clean-up** makes three kinds of change: it turns off a plugin of yours, blocks a server by name, or adds a rule that stops Claude's file tools reading a kind of
  sign-in file. You can undo the last one in the same session.
- **The AI provider** sees counts, the names of your claude.ai connectors, and the names of anything you pick to clean up.
- **Crinaro** receives nothing. The plugin uses no network.

**Keep the reports to yourself, because they list ways in to your Mac.** They're in `~/ai-readiness-report`. In Finder, choose Go, then Go to Folder, and paste that.
Move the folder to the Trash when you're done. If you ask Claude to read a report, every name in it goes to the AI provider.

[Exactly what each step opens and changes](../../docs/user/ai-readiness/details.md). [Privacy and your data](PRIVACY.md).

## What it can't do

- It gives no score and no verdict. It shows possible risk, and you decide.
- **It doesn't see** the Mac's Keychain, sign-ins kept in environment variables, rules set during a session, or AI tools other than those three.
- "No file found" means not under its usual name, where it looked.
- A setting in a file isn't proof that something is on. Check in the app, under Customize.
- The secret search misses a password written as plain words, and names some things that aren't secrets. **If it finds a real key, replace it at the service that
  gave it.**
- A rule stops Claude's file tools, not a script. [What stops an AI tool from reading a file](../../docs/user/ai-readiness/details.md#what-stops-an-ai-tool-from-reading-a-file), from weakest to strongest.
- It can't run on a schedule, because a person has to say yes.

## Help

Type `/ai-readiness:feedback`, or use the [public tracker](https://github.com/crinaro/marketplace/issues). Leave out names of clients, employers and people.
If you used version 0.1, [there's an old folder to remove](../../docs/user/ai-readiness/details.md#if-you-used-01).

## License

Apache License 2.0. See [LICENSE](../../LICENSE).
