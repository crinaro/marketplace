<h1><img src=".claude-plugin/icon.png" width="40" height="40" align="top" alt=""> site-studio</h1>

site-studio builds your website from a folder of your work, shows it to you first, and publishes it free on GitHub Pages when you say so.

site-studio gives you tools, patterns and templates to reuse, and you and your session decide how your site looks. Writing
your own markup and styles is the normal way to work here, not a workaround. If something you added would help other people,
site-studio can draft a suggestion from any site. It is sent only when you say yes.

## What it does for you

| you type | you get |
|---|---|
| `/site-studio:setup` | a new site, in a private repository only you can see |
| `/site-studio:add-work` | a project page, or a whole folder of projects. Location data is taken out of your photos |
| `/site-studio:resume` | a resume page and a matching PDF, both from one text |
| `/site-studio:look` | the colors, type and layout changed the way you ask |
| `/site-studio:preview` | the site on your own computer, before anyone else sees it |
| `/site-studio:publish` | a check of the whole site, what would go out, and then the site made public |
| `/site-studio:adopt` | the site you already have, moved over and compared page by page |

Six helpers work with you. Three bring ideas for your brand, your portfolio and your online presence. One works on the words. Two check how the pages look and what they give away about you. [Every command](../../docs/user/site-studio/features.md#every-command).

### Three ways to build

| Portfolio | Hand-written site | Page of links |
|---|---|---|
| <a href="../../docs/user/images/site-studio-example-portfolio.png"><img src="../../docs/user/images/site-studio-example-portfolio.png" width="260" alt="A portfolio for an invented architecture student, with three drawings on the home page"></a> | <a href="../../docs/user/images/site-studio-example-custom.png"><img src="../../docs/user/images/site-studio-example-custom.png" width="260" alt="A hand-written page for an invented marketer, with large numbers on bright tiles"></a> | <a href="../../docs/user/images/site-studio-example-links.png"><img src="../../docs/user/images/site-studio-example-links.png" width="260" alt="A page of three links for an invented neighborhood garden, with drawn flowers"></a> |
| **When your work should do the talking.** Made from your text and pictures: a home page, your work, an about page and a resume. | **When you want every page your way.** You write the pages, with shared parts, menus, lists and your own domain. | **When people need one address.** Every link in one place, for you, your club or your team, with drawings or pictures of your own. |

*These people and places are invented. The sites were built with site-studio. Setup asks which one you want.*

## What you need

- **A Mac or Windows.** Linux works from the command line.
- **One of these apps,** signed in to an AI provider: the Claude desktop app (Code tab), Claude Code in a terminal, or [OpenCode](https://opencode.ai).
- **Python 3.9 or later and git.** On a Mac, Apple's Command Line Tools bring both. On Windows, git comes with Git for Windows, which you need.
- **A GitHub account, and `gh`**, GitHub's command line tool, signed in to it.
- **Google Chrome**, for importing photos, making the resume PDF and checking how pages look.
- **Node**, only to move a site that has its own builder.

Setup checks for these, tells you what's missing and asks before it installs anything.

## Install

Install it in the folder your site will live in, so it costs nothing in your other projects.

**Claude Code.** In a terminal, in that folder:

```bash
claude plugin marketplace add crinaro/marketplace
claude plugin install site-studio@crinaro-marketplace --scope project
```

Open a new session there and type `/site-studio:setup`.

**OpenCode.** Put this in a file named `opencode.json` in that folder, or add the `plugins` part to the one you have:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugins": [
    "github:crinaro/marketplace#opencode-site-studio::path:plugins/site-studio"
  ]
}
```

Restart OpenCode and type `/site-studio:setup`. [More about OpenCode](../../docs/user/site-studio/opencode.md), including running the helpers on a model of your own.

**Already have a site?** Type `/site-studio:adopt`. It takes in a site made by hand or by another builder, and your old site stays up until you switch.
[Move a site you already have](../../docs/user/site-studio/moving-a-site.md).

## What it reads, changes and sends

- **It reads** the folders and files you give it.
- **It changes** two GitHub repositories you own. The **private** one holds your text, notes and original photos. The **public** one holds only the finished pages.
- **Nothing goes public until you say so.** A publish starts with a full check. Phone numbers, street addresses, words you marked private and broken links stop it. So
  does ending an address people already use.
- **Your site can have checks of its own.** You see them before the yes, and a check that fails stops the publish.
- **The AI provider** sees what Claude or OpenCode reads while it works. To keep that on your own computer, [use a local model in OpenCode](../../README.md#claude-or-a-model-of-your-choice).
- **Crinaro** receives nothing, unless you file a problem report.

**Keep drafts and originals in the private repository.** Anything that was ever public stays in that repository's history.

**An update never changes how your published site looks or works.** A new feature applies only when you turn it on.

[How publishing works](../../docs/user/site-studio/publishing.md). [Privacy and your data](PRIVACY.md).

## What it can't do

- It publishes to GitHub Pages only.
- The checks know shapes and the words you gave them. They can miss something private, so look at the preview yourself.
- It can't promise that a moved site matches in every browser. It shows you each difference it finds, and you decide.
- Moving a hand-made site over hasn't been tried on a real site yet. The move checks itself against what visitors are served today.
- **What was tested.** The tests run on invented sites. Windows was tested on GitHub's Windows machines, and setup and preview on a personal Windows PC. Publishing from a personal Windows PC
  hasn't been confirmed since the last fix to it.

More detail: [every feature and setting](../../docs/user/site-studio/features.md), and `reference/content-model.md` in the installed plugin for the full list of settings.

## Help

Type `/site-studio:report`. You read the whole report first, and it becomes a **public issue** only if you say yes. A script refuses a report that holds your site's text, your name, an address
or a key. It can't catch everything, so read the text before you agree. You can also use the [public tracker](https://github.com/crinaro/marketplace/issues).

## License

Apache License 2.0. See [LICENSE](../../LICENSE).
