# gmail-multi in detail

The detail behind [the gmail-multi page](../../../plugins/gmail-multi/README.md): every program it runs, where your account list lives, and what
another plugin can ask of it.

## What it runs, sends and fetches

Everything below is the complete list. Nothing in the plugin downloads code and runs it, and nothing
is installed at install time: the plugin is Python standard library and its own files.

**Programs it runs.**

- `python3`, on the plugin's own scripts: the mail server (`gmail_mcp_server.py`) and two
  session-start hooks.
  - `heal_install.py` repairs this plugin's own install record after a version move. It reads the
    marketplace clone with `git show`.
  - `migrate.py` upgrades the account list in place.
  In OpenCode neither hook runs; the server moves the account list itself on its first call.
- To read the app password, your OS credential store's own tool: `security` on macOS,
  `secret-tool` on Linux, or PowerShell's PasswordVault on Windows.

**What it sends, and where.** It connects only to Google's mail servers:

- `imap.gmail.com`, to search, read and draft;
- `smtp.gmail.com`, to send, reply and forward, each only after you approve that call.

The one credential it reads is the Gmail app password **you** store in your OS credential store,
and it goes only to those two servers, over TLS. `myaccount.google.com` appears only as the link
where you create an app password. Nothing is sent to the plugin's authors.

## Your account list

`accounts.json` is **one file per machine**, and it is this plugin's registry: a plain list of
the addresses you have added (`{"schema": 3, "home": "neutral", "accounts": [...]}`). `accounts.py`
is its only writer. `accounts.py --status --json` prints the same state for a script to read.

**Where it lives (0.7.0).** The registry's home is `~/.config/gmail-multi/accounts.json`, a
folder any program can use, not only Claude Code. The first session after updating to 0.7.0 moves
your list there on its own, keeps a copy of the old one as `accounts.json.pre-0.7.0`, and leaves a
short pointer file, `{"schema": 3, "moved_to": "<full path>"}`, at the old place
(`~/.claude/gmail-multi/accounts.json`). There is nothing for you to do. If the move cannot finish,
for example two different lists exist, it says so and names both files; it never guesses which one
is right. Readers look in this order: the file named by `GMAIL_MULTI_CONFIG` if you set it, then the
new home, then the old place (following the pointer, one step, and no further). `XDG_CONFIG_HOME` is
never read, on purpose: a desktop app starts the server without your shell's settings, and one
program must not look in a different place from another.

**You must say which account, every time.** A call that leaves `account` unset is refused,
and the refusal lists your registered addresses. This is deliberate: an unset account
used to mean "every address on the machine", which is the wrong default for a tool that can
also send. To search everything on purpose, pass `account="all"` to `gmail_search`. Reads and
drafts of a single message (`gmail_get_message`, `gmail_get_attachment`,
`gmail_create_draft`) and every send take exactly one address; `all` is refused there.

## Sending always needs you present

`gmail_send_message`, `gmail_reply` and `gmail_forward` are marked so that Claude Code asks you
to approve **each call**, even when permissions are otherwise pre-approved. Where no person
can answer (`dontAsk` mode, a headless run), the send is **refused, not sent**. A Claude Desktop
scheduled task is not confirmed either way yet, so do not rely on a scheduled task being able to
send. Drafts are unaffected, so unattended work can still leave a draft in `[Gmail]/Drafts` for
you to send yourself. The approval prompt needs Claude Code v2.1.214 or later; an older client
is expected to ignore the marker and apply its ordinary permission handling.

### After a send

Every send says what is known: sent, not sent, or unknown. If the connection drops right after the message is handed over, nobody can tell whether
it went. The answer then says so, and tells you to check `[Gmail]/Sent Mail` before you try again.

### Together with jobsearch

jobsearch never sends. When both plugins are installed, its refusal wins over the question here, so every send is refused in a job-search session in
Claude Code. That rule is jobsearch's.

## For a plugin that reads your account list

The registry is a **published, read-only interface** for other plugins. A consumer
(jobsearch is the one in this marketplace) keeps only the addresses it uses, and checks each
one against this list. An address it names that is not registered here is reported loudly,
with the fix: add it with `/gmail-multi:accounts`. Nothing outside this plugin writes the
registry, and this plugin no longer reads anything from a consumer's files.

- jobsearch narrows further for itself: inside a job-search session it allows only the
  addresses listed in that profile, and it hides `gmail_accounts` (the machine-wide list)
  from the session. That is jobsearch's guard, and it applies only where jobsearch is
  installed.
- On its own, this plugin applies the two rules above (an account must be named, and it must
  be registered). It does not know which program is calling, so any narrower scope is the
  caller's.

**Upgrading from 0.4.x.** Earlier versions let a consumer's profile file be listed under
`include`, so a profile's mailboxes joined this list by delegation. 0.5.0 folds every
included address into `accounts` itself the first time a session starts, keeps your old file
as `accounts.json.v1` beside it, and removes `include`. If an included file cannot be read, <!-- retired-terms: ok -->
the registry is left exactly as it was, the step is reported as pending, and it is retried at
the next session start. The old flags for delegating a profile file no longer exist.

## Launch flags: for a plugin that starts its own gmail-multi

You do not need these to use the plugin. They are for a **consumer plugin** (jobsearch is the one
here, in a later release) that starts its own copy of this server and wants to limit what that copy can
do. All are optional; with none, the server behaves exactly as before.

| flag | what it does |
|---|---|
| `--draft-only` | `gmail_send_message`, `gmail_reply` and `gmail_forward` are left out of the tool list and refused if called. `gmail_create_draft` stays. |
| `--accounts a,b` | a ceiling: the server uses these addresses and no others, and `all` means only these. Neither the registry nor a scope file can widen it; an address here that has no stored app password fails loudly when used. An empty list is refused when the server starts. |
| `--scope-file <path>` | the addresses allowed are read from this JSON file at every call, and only those inside the `--accounts` ceiling count. A missing or unreadable file answers `NOT READY` naming the file; it is never read as "no limit" or as an empty list. |
| `--capabilities` | prints one JSON line (the version, the registry schemas it reads, and the flags it supports) and exits, with no network and no credential read. A consumer runs it first to check this install is new enough: a gmail-multi older than 0.7.0 does not know the flag, and is refused by name. |

## Agents

One agent and one skill ship with the connector, for work that spans several accounts:

- `mail-reader` searches and reads across your accounts and hands back a short digest, so the
  raw mail stays out of your conversation. It has read-only tools and cannot draft or send.
- the `coordinator` skill checks which accounts are registered and reachable, then routes:
  reading to `mail-reader`; drafting and sending stay in your own session, where you approve
  them.

## Tools

Read/draft: `gmail_accounts` · `gmail_search` · `gmail_get_message` ·
`gmail_get_attachment` · `gmail_create_draft`. Send: `gmail_send_message` ·
`gmail_reply` · `gmail_forward`. See the schemas in `scripts/gmail_mcp_server.py`.

**Attachments on a draft (0.6.0).** `gmail_create_draft` takes an optional `attachments` list of absolute
paths to `.docx` or `.pdf` files: at most 5, 5 MB each and 10 MB together, no symlinks; the bytes must
match the type. If any is refused, no draft is made and the error names the file and the rule. For each
file attached, the result prints `attached <sha256> <bytes> <filename>`. Send, reply and forward do not
take attachments.

Python 3.9+, standard library only. Deployment surface support: `docs/deployment.md` in the
source repository (a maintenance file that an installed copy does not carry).
