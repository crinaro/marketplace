---
name: setup
description: 'Start a new site from nothing: get this computer ready, create the two repositories (a private one for your content, a public one for the published site), and turn on GitHub Pages and an optional custom domain, one plain step at a time. Not for a folder that already holds a site, or a site repo with its own copy of site-studio''s scripts (adopt).'
disable-model-invocation: true
---

# Set up a site

The person typed this. Go one step at a time. Before each step, say in one plain sentence what it
does. Ask before every install. Every password is typed by the person into the system's own
prompt, never into this chat. Never run `sudo`.

Every script runs as `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py"`.

## Step 0: is there already a site here?

Before anything is created, run:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" existing-site --dir .`

It only reads. Its exit code decides:

- **0, nothing found in this folder:** go on. This run asked the folder only; Step 2 asks GitHub too,
  once the owner and the name are known.
- **4, a site exists** in this folder (its line names what it found): **stop here.** Say "this folder
  already holds a site; type /site-studio:adopt", and do nothing else. Setup never converts a site and
  never writes over one; adopt is the one way to take an existing site in.
- **5, a GitHub Pages site exists and this folder has no `site/site.json`** (its line names the
  repository, `<owner>/<name>`, that answered): **stop here and offer three choices, once.** (1) **"Replace
  that site with site-studio":** a hand-made site is taken in by `/site-studio:adopt`, which copies
  what visitors are served into a private dev repo and publishes nothing until the person says so
  (adopt's "A hand-made site" section says how). Setup is not what creates that dev repo:
  say so, and do nothing else here. (2) **"Build it again from parts, in the private repo I already have":**
  go to "Start in a repo you already have", at the end of this page. (3) **"A separate new site":** go on
  under another name, as Step 2 says. Never choose for the person, and never write to the repository that was found. This is
  the line that used to send the person to adopt and back again.
- **Every other exit (3, and 1 or 2 as well):** NOT CHECKED. Read out its line, say that setup could
  not check, and ask the person whether this folder already holds a site. Go on only if they say no.
  An exit that is not 0 or 4 is never read as "nothing here".

## Step 1: this computer

Run `doctor.py` and read its report. Fix only what it reports, by platform:

- **macOS:** the Command Line Tools (`xcode-select --install`, which brings git and Python); then
  the GitHub CLI `gh` (GitHub's macOS installer, or Homebrew if it is already there); then
  `gh auth login` and `gh auth setup-git`; then Chrome, into `/Applications`, or into
  `~/Applications` when the person has no admin rights.
- **Linux:** do not guess the package manager and do not run the install. Name what is missing and
  point at the vendor pages: `git` and `python3` 3.9 or newer from the distribution; `gh` from
  GitHub CLI's Linux install page; Chrome or Chromium on `PATH`, or `CHROME_PATH` set. The person
  runs the install. Then `gh auth login` and `gh auth setup-git`.
- **Windows (tested on GitHub's Windows machines, not on a personal PC):** do not run an install. Name what is missing and point at the
  vendor pages: **Git for Windows** (it brings Git Bash, which the plugin's hooks need: without it every session shows a hook error and Monitor
  and terminal tools are blocked), `gh` from GitHub CLI's Windows install page, Python 3.9 or newer, and Chrome. **Then have
  the person close and reopen the terminal, OpenCode or the Claude app, before the next command**: a program that was already open cannot see a new
  one, so `gh` right after its install answers "not recognized". Reopen first when that happens; nothing is wrong with the install. Then
  `gh auth login` and `gh auth setup-git`. Everything runs on Windows, publishing included (0.16.0). Each public step asks the person first, and
  the command they see starts with a one-time code (`SITE_STUDIO_ASK`). Run those steps with the PowerShell or Bash tool only. If one is
  refused with one line, read the line out and do what it says; never set the code yourself and never repeat a command to get past a "no".
  When something else does not work on Windows, `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/windows_probe.py"` checks each part, prints one line per
  part and publishes nothing; it ends with the command that reports the result, which the person may run or leave.

Run `doctor.py` again. Go on only when its report is clean, or the person chooses to go on without
Chrome (then adding photos and capturing pages will refuse until Chrome is there; say so).

## Step 2: the kind, the owner, and the name

1. **The kind, first, in plain words:** "a portfolio of your work, a page of links (for you or for a
   group), or a site you will make by hand". These are `portfolio`, `hub` and `custom`. A person who
   describes a site they already have is not setting one up: stop, and say which way in fits.
   `/site-studio:adopt` takes a site whose repository has `site/site.json` (its own copy of these
   tools) and, from 0.12.0, a hand-made GitHub Pages site (`adopt.py hand-made`); a person who
   describes either is sent to adopt. A person who wants a separate new `custom` site here instead
   starts one under a name where no site is served yet, and copies their pages into `site/src/`
   (see step 5 for which names are free).
   - `portfolio`: the generated home, portfolios, about and resume pages.
   - `hub`: one hand-written page of links (`site/src/index.html`), built as written, nothing
     generated. It may concern several people.
   - `custom`: any other hand-made site, built the same way.
2. The owner: the person's own GitHub account or an organization.
3. The site name. Explain the two kinds of GitHub Pages site plainly: the account's own site,
   served at the root of `<owner>.github.io`, or a project site, served under `/<repo>/` until a
   custom domain is set.
4. **The resume paper size, Letter or A4, only for `portfolio`.** Ask; do not guess it from the
   computer's language. A hub or custom site has no resume, so do not ask.
5. **Ask GitHub whether a site is already there.** Run
   `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" existing-site --dir . --repo <owner>/<name>`
   and treat its exit exactly as in Step 0: 0 go on, 4 stop, 5 the three choices, anything else NOT
   CHECKED (ask the person). It asks about two names only, `<owner>/<name>` and `<owner>/<owner>.github.io`, so say
   what it said: "no site found under <name> or <owner>.github.io", never "no site exists".
   On 4 or 5, read out its line, which names the repository it found. On 4 point at
   `/site-studio:adopt`. On 5 give the three choices of Step 0: the person's own hand-made site is
   adopted or built again from parts, and "a separate new site" is only possible under another name. If the
   site found is the account's own `<owner>.github.io`, every name under this owner stops here, so
   say that plainly: setup can go on only under another owner (an organization the person runs)
   whose own site is not served yet. Never suggest writing to the repository that was found.

## Step 3: the two repositories

`repos.py create --owner <owner> --name <name> --kind <kind>`. It makes the private dev repo
(`<name>-dev`) and the public repo (`<name>`), fills the dev repo from the plugin's starter site for
that kind, commits and pushes it. **On Windows, and in OpenCode, it makes only the private repo and names the next command,
`repos.py create-public --owner <owner> --name <name>`: run that next, and the person is asked first.** A `hub` or `custom` starter has no `content/` folder: its home
page is `site/src/index.html`, and `site/site.json` carries `siteKind`.

Then confirm, by reading the files, that the dev repo has:

- **its `CLAUDE.md` pointer line, exactly:**

  `If /site-studio commands are unknown, this session does not have the plugin (cloud sessions do not install repo-declared plugins); open the repo on your own computer.`

- **`.gitignore`** with `.claude/worktrees/` (the desktop app keeps session worktrees inside the
  repo), `site/dist/`, `.site-studio/review/` and `originals/`;
- **`.claude/settings.json`** registering this plugin from its marketplace (so a fresh clone
  carries it), with ask rules for the deploy script, `repos.py protect` and `repos.py
  first-publish`, `git push`, `gh secret set` and `gh api` write calls. These rules are a second
  tripwire behind the plugin's own publish guard, not a security boundary.

If any of the three is missing, say which and stop: that is a defect in the plugin to report, not
something to patch by hand here.

## Step 3b: protect the public site's `main` (optional; ask first)

Say in one sentence: "This stops anyone, you included, from force-pushing to the public site's
`main` or deleting it; publishing still works, because it only adds commits." Ask. Run it on yes,
and only on yes:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" protect`

Read out what it printed. Its exit code says what happened:

- **0:** the protection is in place, or was just added.
- **3:** a ruleset of that name exists but differs from the plugin's. Read out each difference, ask,
  and on yes run `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" protect --fix`.
- **5, GitHub's rulesets are not available on this plan:** say "GitHub's rulesets are not available
  on this plan; classic branch protection gives the same two protections (no force-push, no
  deletion) and publishing still works." Ask, and on yes run
  `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" protect --classic`. If that is refused too, or
  the person says no, report it as **not available on this plan** and go on: `main` is not
  protected against force-push or deletion, and publishing still works.
- **1, any other refusal** (most often "only an admin of the repo can add this"): read out its
  line, which names where to add the protection by hand, and go on.

A "no" is respected for the rest of the session. Protection is never a condition of publishing.

## Step 4: the first publish, and what is left on GitHub's side

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" first-publish`. It builds and checks the starter
site, pushes it to the public repo, turns on Pages from `main`, and reads back the first Pages
build. Report what it printed; a build still running after its wait is said as "not live yet",
never as live.

Then run the Pages check, which only reads and never changes anything:
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/pages_check.py"`. Read out every line it printed, each with
the "Who" it names (for example "you" or "GitHub"), and its summary line. Exit 3 is amber, not a
failure: it means something is still to resolve or still waiting. Exit 1 means the check could not
run; say why, and go on. On a new site a build that is still running, or a rule to add, is normal.

## Step 5: a custom domain (optional)

Only if the person wants one. The split is fixed: the plugin edits `site/site.json` and checks;
**the person does everything at GitHub and at the DNS provider.** The plugin never verifies the
domain, never sets the Pages custom domain and never turns on HTTPS. It makes no write call for
any of them, so there is nothing for it to retry or repair.

1. **The plugin:** set `domain` in `site/site.json` and leave `cutover` false for now. Run
   `pages_check.py`: it says the domain is planned.
2. **The person, verifying the domain** (this stops anyone else publishing on it): add the DNS TXT
   record GitHub shows under the profile's (or the organization's) Settings, then Pages, then Add a
   domain, and press Verify there. Read out the exact line `pages_check.py` prints; do not invent
   a record name.
3. **The person, at the DNS provider:** add the records `pages_check.py` names for an apex or a
   subdomain. Wait for the person to say the DNS is changed.
4. **The person, the custom-domain field, before the site is published with `cutover: true`:** they type
   the domain under the public repo's Settings, then Pages, then Custom domain, and save. Until then GitHub serves the
   site under `/<repo>/`, where links that start with `/` break, and the dry run refuses a site that has any.
   Saving adds a commit with a `CNAME` file to `main`. Say that this is expected and harmless: the
   next publish replaces the whole tree and carries the same file.
5. **The plugin:** set `cutover: true`. The person publishes with `/site-studio:publish` (the
   build then writes the `CNAME` file).
6. **The person, Enforce HTTPS:** tick it under the repo's Settings, then Pages, once GitHub offers
   it. That can take up to a day after the certificate is issued.

After every action of the person's, run `pages_check.py` again and read out what it still says.
**Loop until the only lines left are waits** (GitHub checking DNS, or getting the certificate), then
say plainly what is still waiting and who it waits on, and stop. Do not poll for hours: tell the
person to run `pages_check.py` again later. A to-resolve line is theirs to fix; read it, say who
fixes it, and wait for them.

## Step 6: say plainly

GitHub Pages is for a personal or project site, not for running an online business. Say so if the
person describes a shop or a paid service.

Record in `HANDOFF.md`: the site kind, the two repos, the Pages URL, whether `main` is protected, the domain
state, and what `pages_check.py` last said was still to resolve or waiting.

## Start in a repo you already have

For a person who has a private repo for the site and a public one that GitHub Pages serves today, and who
wants to write the pages again from shared parts. Do Step 1 first, then this in place of Steps 2 to 5. To keep
the live pages as they are, use `/site-studio:adopt` instead: it copies them.

1. **Start.** In the private repo's folder, run
   `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" start-here --public <owner>/<name> --kind custom --name "<whose site it is>" --title "<site title>"`
   (`--kind hub` for a page of links). It checks both repos first. When it cannot start, it lists every reason at once
   and writes nothing: read them all out, and let the person settle each one. When it can, it commits its own
   files here. It changes no file that was there, pushes nothing and writes nothing on GitHub.
2. **The files that were there already.** For `CLAUDE.md`, `.gitignore` and `.claude/settings.json` it prints
   what each one lacks. Show the person the lines, ask, and on yes add them without changing anything else.
   Commit that on its own. If they say no to a line, leave it out and say what it was for.
3. **Turn off the old publisher, before the first publish.** It names each workflow here that looks able to
   push or deploy. Open each one with the person and say what it does. The person turns off the ones that
   publish this site, in the repo's Actions tab, or asks you to remove the file. Then ask whether another
   computer or another repo publishes the site too: nothing here can see that. Two publishers would overwrite
   each other.
4. **The pages.** No page was written, so nothing can take the place of a live page by accident. Write the
   home page first, at `site/src/index.html`, then run `build.py raise-schema --to 14`, which the shared parts need, and show its report.
   Write the other pages with the parts in `site/parts/`. `layout.html` names `css/site.css` and `js/site.js`: write
   those two, or take their lines out.
5. **The old addresses.** The first publish is refused while a file the public repo serves today is neither
   built nor released, and it names each one. Keep an address with a page or a file at the same path, or with
   a `redirects` entry. Release one only when the person says so: `deploy.py drop <path> --reason "<why>"`.
   `CNAME` cannot be released while GitHub Pages has the domain. The domain is already in `site/site.json`, and the build writes that file.
6. **Publish.** Push the commits to `main`, then the person types `/site-studio:publish`. The first publish gets the
   same privacy review and the same question as every later one. Do not run `repos.py first-publish`: it is only for a new, empty public repo.
   Afterwards run `pages_check.py` and record the site in `HANDOFF.md`, as in Steps 4 and 6.
