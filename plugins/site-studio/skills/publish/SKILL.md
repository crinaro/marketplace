---
name: publish
description: 'Publish the built site to its public repo once the dry run passes. Not for checking the site first (review).'
disable-model-invocation: true
---

# Publish

The person typed this, and typing it is their yes to this one publish: do not ask in the chat whether to
publish. What goes public stays public, so every step is checked by a script, and a stop below that is
the person's to settle still stops. Never reproduce these steps another
way, and never push the public repo by hand.

Every script runs as `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py"`.

## Where publishing runs

- **The person's own computer** (the desktop app or a terminal, macOS or Linux): yes.
- **A cloud session** (`CLAUDE_CODE_REMOTE` is `true`): no. `deploy.py` and the guard refuse with:
  "site-studio publishes only from a session on your own computer. Open this repo there and
  type /site-studio:publish." That is policy; say it and stop.
- **A scheduled run or `claude -p`:** no one can answer Claude Code's prompt, so it never publishes.

## 1. The reviewed commit must be on `origin/main`

The public site is published from a reviewed commit that is on the dev repo's `origin/main`.
**`deploy.py` refuses otherwise**: it checks `git merge-base --is-ancestor HEAD origin/main` after
a fetch, and refuses when HEAD is not on `origin/main`.

- The tree must be clean. The review's own commit (`.site-studio/reviews.jsonl`) is committed by
  `review_record.py`; it still has to be pushed.
- **On a `claude/*` worktree branch** (the desktop app's default): push that branch, then merge it
  into `main` (a pull request in the private dev repo, or a fast-forward the person approves),
  then `git fetch origin`. Pushing asks the person each time.
- On `main`: push it.

Then confirm `git merge-base --is-ancestor HEAD origin/main` exits 0 before going on.

## 2. Dry run

`deploy.py --dry-run`. It builds the publish build, runs every gate, clones the public repo into a
temporary folder, reads the repo's Pages source with one `gh` call, checks the published addresses
(next section), makes a local commit of exactly the build's files, refuses if any private path
is in it, recomputes the digest from that commit's own tree, runs every gate again on it, and
prints the file list, the addresses this publish ends on purpose, the privacy review row and
`confirm: <digest>`. It needs no Chrome. It records what it printed in
`.site-studio/review/dryrun.json`, and the guard and `--confirm` read that record.

## 2b. Published addresses are protected

Every path the public repo serves today is an address a visitor, a bookmark or a search result may
hold. **The dry run refuses while any of them is neither built nor kept on purpose**, listing each
with its own fix:

- **A page** (HTML) is kept by a redirect: add it to `site/site.json`'s `redirects`.
- **A file under a `media/` folder** (a piece's, the home's or the about page's) is published only when a
  page, a stylesheet or a carried page uses it, and the build, the preview and the dry run each say which
  files they left out ("N file(s) in content/<portfolio>/<piece>/media/ are not used by any page and are
  not published"). To keep one published anyway, list its repo path in `publishMedia` in
  `site/site.json` (and set `"schema": 11`); a copy of it under `site/src/` is not needed. The file stays
  in the repo either way.
- **Any other file** (a PDF, an image outside a `media/` folder) cannot be kept by a redirect page. Keep
  it by a file at that path (the same name, or a copy under `site/src/`), or release it on purpose.
- **`publish/release`: the build no longer publishes an address the public site serves, because no page
  uses the file.** A site published before 0.11.0 may hold such a file. The dry run stops and lists each
  one, with the two ways out, and neither is the plugin's to choose: **release it** with `deploy.py drop`
  (as below), or **keep it** by adding its repo path to `publishMedia` in `site/site.json` and setting
  `"schema": 11`. The person decides each one; then commit, push that commit to `origin/main`, and run the
  dry run again. This is a stop for the person, not a fault to report.
- **`publish/reserve` (0.12.0): the build serves again an address the person released earlier** (a page
  names the file again, or `publishMedia` lists it). A release stands for one withdrawal, so the publish
  stops and names each address rather than let a later withdrawal go out unasked. The way out is the
  person's: **end the release** with `deploy.py drop --undo <output path>` (it removes that entry from
  `.site-studio/addresses.json` and changes nothing else), then commit, push that commit to `origin/main`,
  and run the dry run again. This is a stop for the person, not a fault to report.
- **To release addresses on purpose:** `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy.py" drop <path>...
  --reason "<why>"`. It writes the record `.site-studio/addresses.json` and `site/site.json`, commits
  exactly those two paths, and publishes nothing. The person decides each release; never drop an
  address to get a refusal out of the way.
- **The order is: drop (or move), then push that commit to `origin/main`, then the dry run, then
  confirm.** A drop that is not on `origin/main` is not honoured, and the dry run says to push it.
- `/site-studio:add-work` moves a piece with `move.py`, which keeps every address the piece had and
  records the files it releases.

## 2c. Stops of a hand-made site, and private details (0.19.0)

Each is the person's to settle, not a fault to report. No check can be waived: never offer a way round one.

- **Private details already on the site.** Since 0.19.0 an unchanged site can be refused for one of four things, each public today: a phone number or
  street address in a script, JSON, XML, web manifest or source map; the same in a comment or a `data-*`, `value`, `label` or `aria-*` attribute; a
  private term, an unlisted email, a phone number or a street address in any other text file (`.csv`, `.ics`, `.vcf` ...); a folder path that names an
  account on a computer. The finding names the file and line and hides most of the value. The fix is in the file, or in what wrote it.
- **"save `<domain>` under Settings, Pages, Custom domain":** `cutover` is true, GitHub does not serve the site at its domain yet, and the site has links
  that work only there. The person saves the domain in GitHub, then runs the dry run again.
- **A menu:** with `menus` set, a page that no menu covers, or whose `<nav>` differs from its menu, is refused. A `<nav>` that starts `hidden` and is
  opened by a script counts as missing.
- **`site/prebuilt/` is not current:** the output or its sources changed since the record. The person runs their generator, then
  `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/build.py" prebuilt-record`, and commits the output, `site/prebuilt.json` and the sources together.
  Never run the generator for them unasked, and never record an output to get past the refusal.

**Read out what the dry run lists under "site.json declares:" and "not checked, so look at it yourself:"** before publishing: paths given to other
sites, menus, what a generator's pages were made from, and what no check reads.

## 2d. The Pages source

The same read of the Pages source also refuses when Pages is set to publish from a workflow or from
another branch or folder than `main` at the root (the published tree is then not what the dry run
checked), and when `gh` cannot read it: publishing already needs `gh`, so an unread source is a
stop, with the error named and "retry". Pages switched off is a read, not a failure: nothing is
served yet. An empty public repo has nothing to protect, so neither check runs.

A site adopted with parity `MARKUP-ONLY` is checked again at every publish: if a stylesheet or
script now names something the two builds differed on, the dry run refuses naming it, and the way out
is `adopt.py remeasure`.

## 2e. The site's own checks (0.20.0)

`checks` in `site/site.json` (schema 14) names commands of the person's own that must pass before a publish. The dry run prints each one,
whole, and runs none. The publish runs them after the yes, before anything is pushed. Each runs in a fresh copy of the commit, and one that
fails, hangs, can't start or leaves a program running publishes nothing. It is their own code, run on their computer with their login, and
site-studio does not contain it: read the commands out before you go on.

- **A check that stops the publish:** say which, and read out its last lines. The fix is in the site or in the check. No check can be skipped.
- **The publish refuses when the list or any committed file changed after the dry run.** Run the dry run again.
- **Run the publish in the background when there are checks.** They may take 5 minutes together, and Pages up to 10 more.
- **In OpenCode** the typed command came before these commands were shown. When the dry run says OpenCode has to show them once, run the
  line with `--checks` that it prints, before the publish. OpenCode asks, with the commands in the question, then the checks run and nothing
  is published. Later publishes need it again only when the list, or a committed file a command names, changed.
- **To try the checks alone:** a dry run, then `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy.py" --checks`. It always asks, and it
  stands alone in its command.
- **On Windows** a check can't start a batch file, and `npm` is one. Name the program it starts, such as `node` and the script.

## 3. The privacy record

The dry run reads the review row for this exact digest. Anything other than `clear` or `accepted`
refuses, and names `/site-studio:review` as the step to run. A review is for one build: any byte
changed since means a new digest and a new review.

## 4. Say what is about to go out

Show the file count, the review row (verdict, date, how many files were opened, accepted findings) and
the commit message, then go on to step 5 without asking: the typed command was the yes.

**One case does ask first: this publish releases addresses** (the dry run names them with their reasons).
Visitors lose those pages, and the person may not have known it when they typed the command. Name them
and wait for a yes. `--confirm` refuses a list that is not the one the dry run recorded.

## 5. Confirm

`deploy.py --confirm <digest> "<message>"`, with the digest the dry run printed.

**In OpenCode** the typed command covers this run and the dry runs before it, for an hour and for one
publish. A second one, or a publish script in the same call as another command that asks, shows
OpenCode's prompt. If the script says OpenCode started it without site-studio's question, read that out
and stop: never set anything by hand to get past it.

**In Claude Code the plugin's guard still asks the person once before this runs.** A `PreToolUse` hook matches
`deploy.py --confirm` and decides from the session's permission mode:

| permission mode | the guard |
|---|---|
| `default`, `acceptEdits`, `plan` | **asks** the person, showing the file count, the review row and the digest |
| `auto` | **asks**: in auto mode a hook's ask normally goes to the permission prompt, but that has not been verified, so "publish asks you first" is UNVERIFIED in auto mode |
| `bypassPermissions`, `dontAsk`, **any other value, or no mode at all** | **denies**, naming the reason: publishing asks every time, and this session is set not to ask, or its mode is unknown. Switch the permission mode and type /site-studio:publish again |
| a cloud session | **denies**, with the policy sentence above |

For a site with checks of its own, the question also shows each command, from the dry run's record.

The ask is the person's act. Never try to get past a denial. The same guard, by the same table,
asks before `adopt.py apply` (it publishes the converted site through this same `deploy.py`) and
before `adopt.py report --file` (it opens public issues). `deploy.py --adopt` is `adopt.py apply`'s
own flag: it lets HEAD be one fast-forward ahead of `origin/main`, because `apply` pushes that
commit. Never pass it by hand.

The hook reads only a command that names `deploy.py`. Heredoc bodies (a commit message passed as `<<'EOF'`) are data and are removed before the command is read, so a body that merely mentions `deploy.py` is not a publish and is not blocked; a heredoc fed to a shell (`bash <<EOF`) is still read as commands. A command that names `deploy.py` and cannot be read is denied, and the message says what was blocked without pointing at this command.

`--confirm` then repeats the dry run's checks and refuses if the digest differs from the one
confirmed, pushes, checks the remote head is the pushed commit, and re-reads the public repo from a
fresh clone. A mismatch is red: "pushed, but the public tree differs from what you approved".

**If `deploy.py` refuses before pushing, nothing was pushed.** A refusal about published addresses or
the Pages source is covered in 2b to 2d above. Otherwise it is one of four checks on the target. Say which,
in its own words:

- **V1, the dev repo's own address:** `publicRepo` in `site.json` is the private dev repo, so
  publishing would overwrite it. Or the dev repo's `origin` is an SSH host alias (such as
  `github-work:o/r`) or not on github.com, so it cannot be compared. Fix: set `origin` to
  `https://github.com/<o>/<r>.git`, or to its SSH form on the host `github.com`; to keep a per-repo
  SSH key, use `git config core.sshCommand`. The refusal names the alias.
- **V2, the public repo:** `gh` cannot read it, it was renamed, it is not public, it is archived,
  or this login cannot push to it. Fix what the line names, or run `/site-studio:setup`'s step 1.
- **V3, where git would really push:** a git setting rewrites the public repo's address to a
  different repo, host or alias. A rewrite to the same repo over SSH is fine. An SSH push goes as
  the account that owns the SSH key, which can differ from the `gh` login V2 read.
- **V4, `main` moved:** the public repo's `main` changed after the dry run. Run the dry run again.
  The script never forces its way past this.

## 6. Pages

`deploy.py` polls the Pages build every 10 seconds for up to 10 minutes, through `gh`, never by
fetching the domain (caches lag):

- **published:** the build is `built` for the pushed commit;
- **failed (red):** the build `errored`;
- **at the time limit (amber):** "pushed and verified; Pages has not finished building after 10
  minutes". Never call that live.

## 7. The Pages check

After `deploy.py` reports, whether it published, is still waiting or is red, run
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/pages_check.py"`. It only reads. Read out every line it
prints, each with the "Who" it names ("you", "GitHub", "you, at your DNS provider"), and its
summary line. It is interactive and can take a few seconds to a minute. **The check never blocks or
undoes a publish:** exit 3 is amber (something to resolve or waiting), exit 1 means it could not
run (say why); neither changes what was published.

- **A line that says `main` is not protected** (against force-push or deletion): offer, with an
  ask, `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" protect`.
- **A line that says the site-studio ruleset has been changed:** offer, with an ask,
  `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" protect --fix`. If that line says there are
  several rulesets with that name, `protect` refuses; read it out and leave it to the person.
- **A line that says rulesets are not available on this plan** is an `[info]` line, not a
  to-resolve one. **Never offer plain `protect` for it**: a ruleset cannot be added on that plan.
  Say that publishing is unaffected. Once per session, you may offer, with an ask, the fallback
  that works without rulesets: `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/repos.py" protect --classic`
  (classic branch protection that blocks only force-push and deletion of `main`). If `protect`
  itself exits 5 after an offer, the same one `--classic` offer applies. Nothing more.
- A "no" to the offer is respected for the rest of the session.
- Lines about other people who can push, a rule that can refuse a push, or a check that could not
  run are the person's to resolve. Read them out; do not act on them.

## 8. Record

In `HANDOFF.md`: what was published, the public commit, the digest, the Pages status, what the Pages
check still reported, the date.
Commit it with its explicit path.
