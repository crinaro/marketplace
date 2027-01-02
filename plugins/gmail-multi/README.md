<h1><img src=".claude-plugin/icon.png" width="40" height="40" align="top" alt=""> gmail-multi</h1>

gmail-multi searches and sends from all your Gmail accounts in one place, and asks you before every send.

## What it does for you

| you type or ask | you get |
|---|---|
| `/gmail-multi:accounts` | your accounts added, checked or removed |
| "Find the lease the landlord sent" | one search over every account, with each result marked with its mailbox |
| "Get the attachment" | the file, saved where you ask |
| "Draft a reply from my work address" | a draft in that account, for you to read and send |
| "Send it" | the message shown to you first, and sent after your yes |

If an account can't be searched, the answer names it. You won't be told "nothing found" when half your mail wasn't looked at.

## What you need

- A Mac, Windows or Linux.
- **One of these apps:** the Claude desktop app (Code tab), Claude Code in a terminal, or [OpenCode](https://opencode.ai).
- **Claude Code 2.1.139 or later, and 2.1.214 or later if you send mail.** An older one may not ask you before a send.
- Python 3.9 or later. On Windows, install it with the Python install manager.
- For each Gmail account, 2-Step Verification turned on and an **app password**. That's a separate password Google makes for one program. Never use your
  account password.

After installing Python, close and reopen the terminal, OpenCode or the Claude app. A program that was already open can't find it.

## Install

Install it in the project you'll use it in, so it costs nothing in your others.

**Claude Code.** In a terminal, in the project's folder:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install gmail-multi@crinaro-marketplace --scope project
```

**OpenCode.** Put this in a file named `opencode.json` in the project's folder, or add the `plugins` part to the one you have. Then restart OpenCode:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-gmail-multi::path:plugins/gmail-multi"
  ]
}
```

Then type `/gmail-multi:accounts` in a session and give it each address. It shows you a command that stores that account's app password on your
computer. You run it yourself, so the AI never sees the password. Your account list is shared by every project on the computer.

To install it for every project instead, see [Install](../../README.md#install) on the marketplace page.

## What it reads, changes and sends

- **It reads** mail in the accounts you added, and only when asked. You name the account, or say all of them.
- **It changes** nothing without being asked. Drafts are saved with no further question, because a draft goes nowhere.
- **It sends** through Google's own mail servers, and contacts no others. Each send, reply and forward waits for your yes. When nobody is there to answer,
  nothing is sent.
- **The AI provider** sees the mail it reads for you. To keep that on your own computer, [use a local model in OpenCode](../../README.md#claude-or-a-model-of-your-choice).
- **Crinaro** receives nothing.
- **Your app passwords** stay in your computer's own password store.

[Every program it runs and where your account list lives](../../docs/user/gmail-multi/details.md). [Privacy and your data](PRIVACY.md).

## What it can't do

- It can't attach files to a message it sends. It can attach Word and PDF files to a draft.
- It works with Gmail only.
- **OpenCode may not show the question before a send.** The send is then refused, which hasn't been tried on a real run. Drafts work, so send them from
  Gmail.
- It isn't known whether a scheduled task in the Claude app can send. Don't rely on it.
- Windows was tested on GitHub's Windows machines, not on a personal PC. OpenCode installs were tried on a Mac.

## Help

[Report a problem](https://github.com/crinaro/marketplace/issues), or write to marketplace@crinaro.ai. Issues are public, so leave out addresses and
mail text.

## License

Apache License 2.0. See [LICENSE](../../LICENSE).
