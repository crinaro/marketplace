# site-studio in OpenCode

[Back to site-studio](../../../plugins/site-studio/README.md)

From 0.13.0 you can also use site-studio in [OpenCode](https://opencode.ai) (the command line, the terminal
screen or the desktop app), on your own computer. In OpenCode, site-studio is a plugin that OpenCode installs from
this marketplace's public repository and keeps up to date by itself.

**For one project (recommended):** put this in a file named `opencode.json` in the project's folder, or add the `plugins`
part to the one you have, then restart OpenCode:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-site-studio::path:plugins/site-studio"
  ]
}
```

**For every project,** from a terminal:

```bash
opencode plugin add "github:crinaro/marketplace#opencode-site-studio::path:plugins/site-studio"
```

OpenCode checks that branch when it starts and again every 24 hours, and loads a newer site-studio when one is
published; `opencode plugin update` does it at once. If a new version fails to load, the previous one keeps
running. The branch `opencode-site-studio` moves only when a site-studio release is published, so you never
receive work in progress. You need the same things as in Claude Code (Python 3.9 or newer, git, gh, Chrome for the steps
that use it), and your own model provider set up in OpenCode; site-studio does not choose or change it. From 0.15.0 it
runs on Windows too: with Git for Windows installed, it uses Git Bash.

What is the same: the skills, the commands and the six helper agents are registered under the same names, so
`/site-studio:look`, `/site-studio:review` and the rest are typed the same way, and both run the same scripts of
their own copy of the plugin. The starter `CLAUDE.md` in your private repository is read by OpenCode too.

What is different, and why:

- **Publishing, adopt and setup ask you in OpenCode's own prompt (from 0.14.0).** Each command that would publish
  or change your public repository stops first and shows OpenCode's permission prompt, with **Allow once** and
  **Reject**. Choose Allow once only if you asked for it; there is no "always". This has been tried in OpenCode's
  terminal screen, including with `--auto` on, which still leaves the choice to you.
- **Typing `/site-studio:publish` is your yes (from 0.19.2).** That one publish, and the dry runs before it, go ahead
  with no second question, for up to an hour. Every check still runs, and a publish you did not type yourself still asks.
- **If site-studio did not load, nothing is published (from 0.19.2).** OpenCode can start without a plugin and not tell
  you. The publish then stops and says so. Quit OpenCode, open it again, and check that typing `/site-studio` lists its
  commands. In the OpenCode desktop app the prompt did not appear in the one try made by hand, so look for that list first.
- **Anything that cannot show you that prompt refuses.** `opencode run` (with or without `--auto`) and any run nobody
  is watching are refused, with a line saying why; a run nobody answers is refused after 15 minutes. (`opencode run
  --command site-studio:publish` is the typed command, so it publishes.) A dry run you did not type a publish for asks
  too, because the plugin sees only the command, not which folder it is for. While a prompt waits, other commands in
  that session wait as well.
- **A hand `git push`, `gh secret set`, `gh api -X` or `gh repo create` also asks**, in a folder that holds a
  site-studio site, as your private repository's Claude Code settings ask there. In a folder before setup has made the
  site, it does not.
- **Not covered:** an editor that connects to OpenCode (for example over ACP), OpenCode's web screen, and other
  OpenCode clients may answer the prompt for you; use the terminal screen or Claude Code to publish. Every
  OpenCode version asks, so an OpenCode update does not stop you publishing. An answer that arrives faster than a person
  can read the prompt is refused, and so is an OpenCode version a site-studio update lists as not asking properly.
- **No start-up line.** OpenCode has no session-start hook, so the plugin's "is anything missing" line at the start of
  a session does not appear. Ask "what can I do" or "what next" and Claude reads where your site stands.
- **The helper agents have no run cap, no pinned model and no colour,** and an agent that could write files can also
  edit them. They use the model your session uses, unless you choose one (below).
- **Windows:** everything runs, publishing included (from 0.16.0), and a publish asks you first, as on a Mac. It needs Git
  for Windows (Git Bash). This was tested on GitHub's Windows machines, not on a personal Windows PC.

**Moving one project between the two:** use a project in Claude Code or in OpenCode, one at a time. Running both
on the same project at once is not supported, and has not been tried. If the copy of site-studio on one side is
older than the settings your site was last saved with, it says "newer than this plugin understands… update
site-studio" and changes nothing; update that side and go on.

**Not yet verified:** the helper agents' restricted permissions are described by OpenCode's documentation and not yet
watched working on a real run. The install lines above were tried against the published repository on a Mac.

## Running the helper agents on another model

With nothing set, every site-studio helper agent uses the model of your OpenCode session. So the simplest way to
change the model, including to one running on your own computer, is to change your session's model in OpenCode.

To give the agents their own model, choose one by level or by agent. There are two levels in use: `deep` is
`privacy-guard`, and `standard` is the other five (`brand-advisor`, `content-editor`, `portfolio-advisor`,
`presence-advisor`, `visual-qa`). Ask site-studio for it ("run the agents on another model"), or run the script
yourself:

```
python3 -X utf8 <site-studio folder>/scripts/opencode_models.py --model standard=ollama/qwen3:8b --model deep=ollama/qwen3:32b
```

Each `--model` is a level or an agent's name (such as `site-studio:visual-qa`), then `=`, then the model written as
`provider/model`, the way OpenCode lists it. The script prints a block; paste it into `opencode.jsonc` in your
project (or into your global OpenCode settings file). The script never changes your settings itself, and it refuses a
model name that is not in the `provider/model` form, because OpenCode would quietly ignore it. With no `--model` it
lists the agents and their levels.

**A model on your own computer.** OpenCode finds Ollama and LM Studio by itself when they run with their usual
settings, so their models appear in OpenCode's model list (for example `ollama/qwen3:8b`). For another local server
that speaks the OpenAI-style interface, add it to `opencode.jsonc` yourself:

```jsonc
"providers": {
  "mylocal": {
    "package": "@opencode/ai/providers/openai-compatible",
    "settings": { "baseURL": "http://127.0.0.1:8080/v1" },
    "models": {
      "my-model": { "capabilities": { "tools": true }, "limit": { "context": 32768 } }
    }
  }
}
```

Then the model is `mylocal/my-model`. Put the model's real context size in `limit.context` (OpenCode otherwise
assumes a much larger one), and keep `tools` on: the agents work by calling tools. Spell both keys exactly as shown;
a misspelled key is ignored without a warning.

**What is checked:** site-studio's checks prove the agents load in OpenCode. They do not show how well a given
model, a small local one especially, does the agents' work; try it on your own site and judge. We've tested with Claude
models, the free models available in OpenCode, and Qwen4 running locally.
