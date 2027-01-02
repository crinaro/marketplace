# Installing, in detail

The short version is on [the marketplace page](../../README.md#install).

## Claude Code: every project

The same command without `--scope project`. `/plugin install <name>@crinaro-marketplace` does this as well.

## Claude Code: from every project to one

In the project's folder, install it there first, then remove the copy that reaches every project:

```bash
claude plugin install site-studio@crinaro-marketplace --scope project
claude plugin uninstall site-studio@crinaro-marketplace --scope user --keep-data
```

For jobsearch, do the same for gmail-multi, unless you use gmail-multi in other projects.

## OpenCode: every project

`opencode plugin add` always installs for every project:

```bash
opencode plugin add "github:crinaro/marketplace#opencode-site-studio::path:plugins/site-studio"
```

`opencode plugin remove` with the same address takes it out again.

## From a local copy

Adding the marketplace from a **local path** registers it as a `directory` source. That works on
the machine you did it on and nowhere else: a clone or a cloud session will report
`Unknown command` for a command you typed correctly, with nothing to explain it. Add it
from this repository's URL instead.
