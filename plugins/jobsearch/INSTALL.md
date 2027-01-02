# Installing jobsearch as a plugin

The engine is laid out as a Claude Code plugin: `.claude-plugin/plugin.json`, `agents/`, `skills/`,
`scripts/`, `tasks/`, `docs/`. Skills invoke their own code as
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/…"`, so the engine works from wherever it is installed.

## The two roots, and why they are different

| | resolves to | used for |
|---|---|---|
| `${CLAUDE_PLUGIN_ROOT}` | where the plugin is installed | the engine's own scripts, schemas, prompts |
| **profile root** | **your working directory** (walk up to `config.json`/`data/`), or `CLAUDESEARCH_ROOT` | your resume, config, pipeline, history |

**They are never the same directory under a plugin install.** `scripts/_root.py` enforces the
split. Conflating them does not raise — it silently reads an empty profile and reports it as fact.
That is what emptied a real dashboard on 2026-08-05.

**So: always run from your search directory.** The engine finds you; you do not point at it.

## Install

Install it in your search folder only, so it costs nothing in your other projects. In a terminal, in that folder:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install jobsearch@crinaro-marketplace --scope project
```

Without `--scope project` it is installed for every project. The `/plugin` command in a session can install it too.
Nothing should edit `~/.claude/plugins/known_marketplaces.json` by hand.

⭐ **Adding the marketplace from a local folder gets you a `directory` source, which is valid on exactly one machine.** It is the right
thing for developing the plugin and the wrong thing for using it from another clone on another
*local* machine, where the symptom is `Unknown command` for a correctly-spelled skill, with no error.
For another local machine, declare the marketplace as a **`github` source in your own repo's
`.claude/settings.json`** — see [Install](../../README.md#install). A **private** repository
additionally needs authentication on that machine.

**Where this plugin runs.** On your own machine only: the Claude Code Desktop app (including its
scheduled tasks), `claude` interactively in a terminal, or OpenCode (see below), on macOS or Windows
(Linux through the command line), with a phone able to drive a Claude Code session through Remote Control.
**Not supported:** `claude -p` and the Agent SDK, Claude Code on the web or any cloud session, and remote or CI
OpenCode hosts. Nothing refuses to start there; it is unsupported by
documentation. A cloud session does not install the plugins a repository declares, so declaring the
marketplace for one does not make it work, and a "container" install is not a supported route. LinkedIn
additionally needs jobsearch's own browser and one sign-in (below). See [Where this runs](../../docs/user/jobsearch/what-it-runs.md#where-this-runs) and
[How it works — What needs a desktop](../../docs/user/jobsearch/how-it-works.md#what-needs-a-desktop).

**Mods.** The status pane and the review panes come from the plugin's mod, which needs Claude Code 2.1.287 (CLI)
or 2.1.286 (Desktop) or later. Without it (an older version, `disableAllHooks`, or an organisation that allows
only managed mods) everything still works: `/jobsearch:status`, `/jobsearch:review-resume` and
`/jobsearch:review-linkedin` print as text.

## What you need first

| | |
|---|---|
| **Claude Code** | 2.1.139 or later; 2.1.295 or later is better. Or OpenCode |
| **Python 3.9+** | available as `python3`. On Windows, use the Python install manager |
| **Git for Windows** | **on Windows only, and required** there, in Claude Code and in OpenCode: it brings Git Bash, which the skills use. No WSL |
| **Node.js 20+** | for jobsearch's browser |

After installing any of these on Windows, restart the app you use (the Claude app, or OpenCode): a program already running
does not see what an installer just added.

## Sign in to jobsearch's browser

jobsearch reads LinkedIn and Indeed in a browser of its own, never your Chrome. Run `/jobsearch:browser-signin` once, in
a session you are watching. It installs the browser and opens a window for each site; **you** sign in there, and no
password or code goes to Claude. The browser needs macOS, or Windows 11 (or Windows Server 2019 or later); on Windows 10
the rest of jobsearch still runs. Run it again when jobsearch says `NOT READY: signed out of <site>`.

## How many pages the browser opens at once

Two, by default. You can set `JOBSEARCH_BROWSER_LANES` to a whole number from 1 to 4. `JOBSEARCH_BROWSER_SITE_LANES`
(also 1 to 4, default the same number) limits how many of them may be on one site. Any other value makes the browser
answer `NOT READY` naming the setting; remove it to get the default. More pages means more requests to LinkedIn at once.

- **Claude Code (app or terminal):** add it to the `env` block of `~/.claude/settings.json` (on Windows,
  `%USERPROFILE%\.claude\settings.json`), then quit and reopen:

  ```json
  { "env": { "JOBSEARCH_BROWSER_LANES": "3" } }
  ```

  In a terminal you can instead set it in your shell before starting `claude`.
- **OpenCode, terminal:** set it in the terminal before you start OpenCode, after quitting any OpenCode already running:
  `JOBSEARCH_BROWSER_LANES=3 opencode` on macOS; in Windows PowerShell, `$env:JOBSEARCH_BROWSER_LANES="3"` and then `opencode`.
- **OpenCode desktop app:** there is no setting in the app for this. On Windows you can add it as a user environment
  variable and restart OpenCode; on macOS we have no tested way, so use the default.

We checked on a Mac that the Claude Code setting reaches a plugin's browser server. The OpenCode ways are untried; if the
number you set has no effect, please report it.

## Install in OpenCode

jobsearch needs **gmail-multi** installed beside it. It is a separate install in OpenCode. For your search folder only
(recommended), put this in `opencode.json` in that folder and restart OpenCode:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-gmail-multi::path:plugins/gmail-multi",
    "github:crinaro/marketplace#opencode-jobsearch::path:plugins/jobsearch"
  ]
}
```

For every project, use `opencode plugin add` instead. The README, *Using jobsearch in OpenCode*, has those lines and says
what is different there.

## What you can type

Every `/jobsearch:` command and skill, in plain words and grouped by what you want to do, is on the
[Commands](../../docs/user/jobsearch/commands.md) page. Start with `/jobsearch:coordinator`.

## Install the rulebook into your profile

A plugin cannot ship project context: Claude Code loads `CLAUDE.md` from the working directory,
which is your profile, never the plugin. The rulebook therefore ships as a template —
[`RULEBOOK.md`](RULEBOOK.md) at the plugin root — and reaches your sessions only as an installed
copy. From your search directory:

    python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/install_rulebook.py"           # installs it as CLAUDE.md
    python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/install_rulebook.py" --check   # is my copy current?

The copy carries a provenance stamp naming the engine version it came from; `--check` reports
MISSING / UNMANAGED / STALE / OK. **Edit the plugin's `RULEBOOK.md`, never the installed copy** —
a re-run overwrites it. A missing rulebook fails silently (the session simply starts without
rules), which is why `--check` exists; a stale one is worse, because it is read as authoritative.

## Multi-profile (an agency running several searches)

`CLAUDESEARCH_ROOT` selects the profile explicitly, so one engine serves many:

    CLAUDESEARCH_ROOT=~/clients/alice python3 -X utf8 "$ENGINE/scripts/coordinator.py"
    CLAUDESEARCH_ROOT=~/clients/bob   python3 -X utf8 "$ENGINE/scripts/coordinator.py"

⚠️ **Cross-profile contamination is the safety-critical risk in that mode.** The drafting agents
read "the candidate's" resume; with several profiles a root bug puts one person's history into
another person's cover letter. That needs a gate before the agency case is supported for real.

## Mail comes from the `gmail-multi` connector, installed for you

`jobsearch` does not declare its own Gmail MCP server. `plugin.json` names `gmail-multi` under
`metadata.connectors`, and jobsearch installs it from the same marketplace it came from the first
time it is missing, for this project or for every project, whichever jobsearch itself is (Claude Code only; in OpenCode you add it yourself, above) — do not hand-write a `.mcp.json`.
That connector is what searches, reads, and drafts across your mailboxes, and it **can also send,
reply, and forward** — capability the connector deliberately carries so it works like any
general-purpose mail tool for anyone who installs it on its own.

**`jobsearch` itself still never sends.** It only ever creates drafts for you to review and send
yourself. Until 2026-08-22 that was guaranteed by the connector having no send tools at all; now
that the connector can send, `jobsearch` enforces draft-only as a **policy**: a `PreToolUse` hook
(`scripts/guard_mail_send.py`) denies the connector's send/reply/forward tools for the whole
session while `jobsearch` is loaded, and fails closed (denies) if it cannot even read the request.
That is a review control on the tools this plugin routes mail through, not a sandbox around every
way mail could leave your machine — it does not, for example, stop a shell command from sending
mail some other way. Full per-surface detail (where the deny is measured live, where it holds only
because the tools themselves are absent, and the one surface — a server-side `claude.ai` install —
where it should be assumed **not** in force) is recorded in the plugin's surface matrix, "The mail-send guard" section — a maintenance
document kept in the marketplace repository rather than shipped with the plugin, so it is not
in your installed copy.

**Credentials are yours.** Both plugins read them from your OS keychain (service
`claudesearch-imap`), keyed by mailbox address. There is no fallback account: if `user.json` is
missing or malformed, mail commands fail loudly rather than guessing, because silently reading
someone else's mailbox is never the wanted behaviour.

⚠️ **Claude Code will ask you to approve the connector's MCP server the first time.** Approve it
for the project, **not** "all future MCP servers" — it is externally sourced, and a blanket
approval would let a future update register a server without asking you.

**If you are upgrading from a version older than 0.31.0:** the plugin's own vendored copy of the
mail-reading code, `scripts/gmail_mcp_server.py`, was renamed to `scripts/mail_client.py` (it now
carries only the handful of read-only functions the plugin's automated sweeps use — no send path
in it, then or now). Migration `m_0_31_0_mail_client_rename` runs itself at session start and
repoints any reference to the old filename in your profile's own incident archive; nothing for you
to run by hand.
