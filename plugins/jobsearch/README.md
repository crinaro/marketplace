<h1><img src=".claude-plugin/icon.png" width="40" height="40" align="top" alt=""> jobsearch</h1>

jobsearch keeps your job search in one place: it reads your mail and LinkedIn for replies, checks new roles against what you want, and drafts your
messages and letters for you to send.

## What it does for you

| you type | you get |
|---|---|
| `/jobsearch:coordinator` | what needs you today: replies, interviews, drafts to review and applications to finish |
| `/jobsearch:daily-run` | a full round: mail and LinkedIn read, new roles checked against your pay floor and places, the good ones researched |
| `/jobsearch:search` | a search by hand of the job boards and companies you follow |
| `/jobsearch:review-resume` | advice on your resume |
| `/jobsearch:status` | where everything stands |

- **One page of decisions.** Drafts to review, people who need a next step, roles to pursue and applications to finish.
- **Your own record.** Letters and messages cite sentences from your resume. If a fact is missing, the draft leaves the gap and says so.
- **Plain wording.** Stock phrases and buzzwords are flagged in every draft. You can overrule it.

[Every command](../../docs/user/jobsearch/commands.md).

## What you need

- **A Mac, or Windows 11.** On Windows 10 everything works except the browser that reads LinkedIn and Indeed. On Windows you also need
  [Git for Windows](https://git-scm.com/download/win).
- **One of these apps:** the Claude desktop app (Code tab), Claude Code in a terminal, or [OpenCode](https://opencode.ai).
  Claude Code must be 2.1.139 or later. From 2.1.295, a safety check that crashes blocks the action, so that's the better choice.
- **Python 3.9 or later**, and **Node.js 20 or later** for the browser.
- **A Gmail account with an app password.** That's a separate password Google makes for one program. In Claude Code you can use
  [a mailbox you've connected in claude.ai](../../docs/user/jobsearch/what-it-runs.md#mail-connectors) instead, such as Microsoft 365 or Fastmail.
- **You, at the screen, once,** to sign in to LinkedIn and Indeed.

After installing any of these, close and reopen the terminal, OpenCode or the Claude app. A program that was already open can't find a new one.

## Install

1. **Make a folder for your search and install the plugin in it.** That way it costs nothing in your other projects.

   **Claude Code.** In a terminal, in that folder:

   ```bash
   claude plugin marketplace add crinaro/marketplace
   claude plugin install jobsearch@crinaro-marketplace --scope project
   ```

   It installs [gmail-multi](../gmail-multi/README.md), which reads your mail, at the first session.

   **OpenCode.** Put this in a file named `opencode.json` in that folder, then restart OpenCode:

   ```json
   {
     "$schema": "https://opencode.ai/config.json",
     "plugins": [
       "github:crinaro/marketplace#opencode-gmail-multi::path:plugins/gmail-multi",
       "github:crinaro/marketplace#opencode-jobsearch::path:plugins/jobsearch"
     ]
   }
   ```
2. **Set it up.** Open a session in that folder and type: *Set up my job search here, starting from an empty folder.* It makes the files, reads your resume and asks what a
   resume never says: your pay floor, the places you'd work and what you won't do.
3. **Store your passwords yourself.** The file `CREDENTIALS.md` that setup writes says how.
4. **Sign in to the browser** once: `/jobsearch:browser-signin`.
5. **Start.** Type `/jobsearch:coordinator`.

It runs on a schedule in the Claude desktop app, or only when you ask. Setup asks which. [More about installing](INSTALL.md).

## What it reads, changes and sends

- **It reads** the mailboxes you name, LinkedIn and the job boards you list, and employers' public job pages. It uses a browser of its own, never your Chrome.
- **It changes** files in your search folder, which stays on your computer.
- **You press Send.** It doesn't send mail, apply, connect or post for you. In Claude Code a check refuses those actions. **In OpenCode some of those checks don't run.**
  [What is different in OpenCode](../../docs/user/jobsearch/what-it-runs.md#what-is-different-in-opencode).
- **The AI provider** sees what it reads for you: mail, roles and your resume. To keep that on your own computer, [use a local model in OpenCode](../../README.md#claude-or-a-model-of-your-choice).
- **Crinaro** receives nothing, unless you file a problem report.
- **You type your own passwords.** jobsearch reads the mail app password from your computer's password store, and its browser saves your sign-in on your computer.

[Every program, address and file](../../docs/user/jobsearch/what-it-runs.md). [Privacy and your data](PRIVACY.md).

## What it can't do

- It isn't built or tested for cloud sessions, `claude -p` or a remote OpenCode, and nothing warns you there.
- In OpenCode nothing runs on a schedule, and there are no panes. You start each run.
- LinkedIn can show a warning. The LinkedIn job search then stops until you turn it back on.
- **What was tested.** Setup was tested on fresh installs on a Mac. Windows was tested on GitHub's Windows machines, not on a personal PC, and signing in to the real LinkedIn and Indeed
  there hasn't been tried. On Linux the browser hasn't been tried. Of the mail connections, only Gmail through gmail-multi has been used for real.

## Help

- [How it works](../../docs/user/jobsearch/how-it-works.md), [your mailboxes](../../docs/user/jobsearch/mailboxes.md),
  [your data](../../docs/user/jobsearch/your-data.md) and [reading what it makes](../../docs/user/jobsearch/reading-your-files.md).
- [Report a problem](https://github.com/crinaro/marketplace/issues), or write to marketplace@crinaro.ai. Issues are public, so leave out names, pay and addresses.

## License

Apache License 2.0. See [LICENSE](../../LICENSE).
