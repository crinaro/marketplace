# Move a site you already have to site-studio

[Back to site-studio](../../../plugins/site-studio/README.md)

## Where to start

**If you have one repository today**, site-studio does not split it for you, and what it can do
depends on what that repository holds:

- **It has `site/site.json` and its own copy of these tools:** use adopt, below. **If that one
  repository also serves its own GitHub Pages site** (one repository doing both jobs), adopt stops
  and tells you why: it never archives a workflow that publishes your own source. The way out is to
  create a new private repository, move your source there, keep only the published site in the
  existing public repository (which already serves it), and run adopt again. Two repositories is the
  pattern site-studio is built for.
- **It is a hand-made site without `site/site.json`:** adopt can take it from the public repository GitHub Pages serves.
  Make a new, empty private repository, open it, and type `/site-studio:adopt`. It copies your pages into `site/src/`,
  compares them with what a visitor is served today, and hands publishing over last. **UNVERIFIED** until it has run on a
  real site.
- **You have a private repository with your work in it, and a public one that serves the site** (0.20.0): open the private one and
  type `/site-studio:setup`. It starts a hand-made site in the repository you have, and publishes to the public one you have. It changes
  no file that was there. Your old site stays as it is until your first publish, and that publish stops and names each address it would end.

Whichever way you go, keep source material (originals, notes, drafts) in a private repository and
only published pages in a public one. Anything that was ever public stays in that repository's git
history, so treat it as published.

## Move an existing site over (adopt)

Type `/site-studio:adopt` if you already have a site repository that carries **its own copy of
these tools** (its own scripts, agents or builder), including a site built from the template
site-studio replaces. It reads `site/site.json`. A hand-made site without that file goes in the way
"Where to start" says.

Adopt works in two stages, and it tells you which one it is in.

**First it measures, and changes nothing your visitors see.**

- It lists every problem it finds with its fix, groups them by cause, and fixes the mechanical ones
  itself, listing each fix. From 0.5.0 a piece key that some view or setting of site-studio reads is
  never called unused: where your portfolio does not use that view, a note says which view reads the
  key and that you can list it to print it as it is, or set the view.
- It builds your site with your own builder and with site-studio's and compares the two (the
  **parity** check). It converts your content to site-studio's form only where the comparison shows a
  visitor would not see a difference, and it tells you about every difference it finds. A
  difference that is only in markup a visitor never sees is reported as its own result, not hidden.
- Where a setting has to be chosen to make the two match (a page's order, whether a card shows a
  number, which look the pages use), it tries the choices and keeps the one that matches, or the one
  with clearly fewer differences when none matches. Without `node` it cannot measure, so it asks you
  and never guesses.
- **From 0.6.0, what is left to accept is one list, with pictures.** Every difference a visitor would
  see that no setting, look or kept page removed is an *ACCEPT candidate*, one row per page.
  `adopt.py parity --keep <folder>` makes pictures of each such page from both builds (wide and
  narrow, light and dark) and a file, `compare.html`, that puts them old beside new; it prints the
  file's path for you to open. Claude puts that folder beside your repository, so it is still there
  when you come back. Accepting needs those pictures: it is refused until they exist and are of the
  same differences. This is the one adopt step that starts a browser (headless Chrome); on a computer
  without Chrome you are shown the differences as text instead, and can accept them that way.
- **From 0.6.0, a page can be kept exactly as your old site served it** (`carried`), such as your
  404 page. It no longer changes when the site does (a new menu item will not appear on it), every
  build reminds you of that, and the first build after your site's address changes stops until you
  correct the page's addresses. Adopt offers the pages only your old builder makes; a page that
  differs can be kept that way by your choice.
- **From 0.6.0 adopt measures more of a template site's settings**: the featured shelf grouped as
  each portfolio's index, a count on each group heading, a piece's dated roles, a back link per
  portfolio, the menu's title item and extra links, the separator in each page's title, where
  images are published (so old image addresses keep working), and the index views (roles, map,
  steps, showcase). The look it works out from your old pages is kept part by part: a part that
  would lose content goes back to site-studio's markup, and the rest stays.
- **A difference that is not one is no longer counted.** Two addresses that name the same file (a
  link written `./` on one site and `../work/` on the other, a stylesheet with a version number
  added) are markup a visitor does not see, and parity prints them under their own heading, apart
  from what a visitor sees.
- Every file in the repository gets one fate, shown to you: published, kept as a draft, archived,
  part of the old builder, or kept as it is. A file your old builder used and site-studio cannot
  hold is named, because a visitor would lose it; that stops the adoption until you decide.
- **From 0.9.0, the files adopt could not test are said, with the reason, before `apply`.** A file it ran out of
  runs or time on, or that your own builder would not answer for, is listed as undisposed with why, and a short list of
  commands settles it (`adopt.py file <path or folder> keep`, then `adopt.py parity` again). Adopt now spends up to four
  minutes more on `parity` to test such files in groups (six if your builder hangs), only on a site that needs it, and
  Claude runs it in the background. Keeping a file leaves it where it is in your private repository; it does not hide a
  file your old builder used and site-studio cannot hold.
- **From 0.9.0, adopt suggests a layout for your references, and writes it unless you say no.** For each reference it
  works out which piece it is for (`project`), what it is (`type`, such as Post or Film) and where its audience saw it
  (`channel`, such as Instagram), from the pages and the address. Claude reads you every word before you say yes, and
  `adopt.py setting referenceLayout none` leaves your references as they are (`project,channel` is the answer for a site not
  in English). Nothing a visitor sees changes. **The cost:** a site with references adopted this way is settings version 9,
  and an older copy of site-studio on another computer says "update site-studio". While your own builder is still your
  publisher, adopt writes none of it. It never writes a closed list of your words into `site/site.json`: the closing text
  is printed for you to copy.
- **From 0.9.0, an unlisted Vimeo link can play.** By default the build leaves an unlisted video's private code out of the
  player, so the video shows Vimeo's own notice. Where your old pages carried the code, adopt can turn on
  `"blocks": {"unlistedVideos": true}`; that puts the code in the page, where any visitor can read it, so Claude says so first.
- **From 0.10.0, what the publish would refuse is said before `apply`, with who can fix it.** `check`, `inventory`, `parity`,
  `apply --dry-run` and `apply` ask the same publish checks of the same converted site and print one list, grouped as what adopt
  fixes, what the site's own pages need, what only you can do, and what only the plugin can (that last is filed upstream; the
  others never are). After a `parity`, `check` exits 1 with "can be converted, but the publish would refuse it" while that list is
  not empty. `adopt.py check --online` also reads your public repository, its Pages settings and its published addresses (it needs
  `gh`, logged in, and the network, and changes nothing), and lists what `apply` can still stop on. A check that could not run
  is shown as not checked, never as passed.
- **From 0.10.0, your resume PDF is proved by adopt.** Where the plugin's reader finds at least 95% of your resume page's words in
  your existing PDF, `apply` writes the proof beside it and the PDF does not change. Where it finds less (the reader can be wrong
  about joined letters, hyphenation and languages written without spaces), `adopt.py proof --as-is` is your word that the PDF is
  right (the privacy review then opens it), and `adopt.py proof --print` prints a new one with Chrome (visitors then get a
  different file). A privacy review applies until 00:00 UTC of its day: run `apply` again before then, or the review is made again.
- **From 0.10.0, three more settings, none changing a published page unless its owner sets the key.** `images.sizes`: where your old
  pages' pictures had no size, adopt leaves them as they were (`as-written`) and the publish check stops asking for sizes; `held`
  adds sizes to generated pages with one small extra stylesheet and is only ever your choice (its costs: one more file, and an
  older browser, from before about 2022, or a missing file gets the plain layout; parity reads it as a difference you accept,
  and it needs a privacy review). `sitemap: indexable` leaves redirect and `noindex` pages out of `sitemap.xml`, set when your old
  sitemap did not list them. `blankMeta: "omit"` prints no row or card separator for a front matter line with no value, set when
  your old site showed none. The publish check also counts the pictures that load only as a visitor scrolls apart, up to
  `budgets.lazyImagesMaxMB` (20 MB by default, never below `pageImagesMaxMB`), and tells, rather than refuses, pieces that share a
  title (including "Untitled"); a hand-written page with no title is still refused.
- **From 0.10.0, a residual unit of an old file can be answered "the plugin covers this; drop it"** (`adopt.py unit <path> <id>
  covered`, or `unit <path> --rest covered` for the rest). The words stay in `archive/`, and the commit lists each one.
- Your content stays. Nothing is deleted: what is no longer needed moves into an `archive/` folder.
- A standing rule in one of your own agent files can be carried into your `CLAUDE.md` under
  "Standing rules carried by adopt". Files under `.claude/rules/` also reach the plugin's agents
  (measured on one Claude Code version, in a terminal session).

**Then `adopt.py apply` does the rest, in one run, and asks you first.** It publishes the converted
site to your public repository, waits for GitHub Pages to build it, moves your old builder into
`archive/`, and pushes that to your dev repository's `main`. It ends in one of two states:

- **completed:** site-studio has published your site and your old builder is archived. **From then
  on, pushing to your dev repository does not publish anything.** Publishing is
  `/site-studio:publish`.
- **blocked:** something stopped it, and it says what and what to do next (the command ends with exit
  code 4, so a script can tell). Nothing of your old builder moved, and **your old builder keeps
  publishing**. Your own builder stays the publisher until the comparison is equal, or you have been
  shown the differences and accepted them.

Adopt needs your own computer and a session that can ask you the question: in a session set not to
ask, `apply` is refused and Claude leaves a note in `HANDOFF.md` saying what to do next.

### What adopt promises, and what it does not

**It promises:**

- It changes nothing your visitors see without showing you the difference first, and it never
  deletes your content: what is no longer needed moves into `archive/`.
- Your own builder keeps publishing until site-studio's version is measured to match, or you have been
  shown the differences and said yes.
- It asks before it publishes, and a stop leaves your repository's `main` as it was.

**It does not promise:**

- **That your site converts in one run.** A real site built from a template can end *accepted* (you
  were shown named differences and said yes) or *blocked* (nothing moved, your old builder still
  publishing). It is never silently changed.
- **That the two builds are equal.** site-studio has measured an exact match only on small example sites it
  builds for its own tests; on its example template site the one difference left is the description
  each page shows in a search result, which it asks you to accept. It compares the built files (markup, styles and scripts), not screenshots,
  and it leans toward calling a difference visible. The pictures `--keep` makes are for you to look at;
  nothing compares them by pixel, and nothing can tell that you opened them.
- **That a site adopted with 0.6.0 opens in an older copy of site-studio.** A measured setting new in
  0.6.0 makes the site schema 6; a copy older than 0.6.0 on another computer says "update
  site-studio" and changes nothing.
- **That a site adopted with 0.9.0 opens in an older copy of site-studio** when it has references (the suggested
  layout) or an unlisted video turned on: both make the site settings version 9, and a copy older than 0.9.0 says
  "update site-studio" and changes nothing.
- **That a site adopted with 0.10.0 opens in an older copy of site-studio** when adopt set `images.sizes`, `sitemap` or
  `blankMeta`: each makes the site settings version 10, and a copy older than 0.10.0 says "update site-studio" and changes nothing.
  So does adopt's own working file when it holds an answer new in 0.10.0.
- **That it can reproduce every part of a template's markup.** In this version, on the example
  template, the part of adopt that works out a site's markup from its old pages handles every part
  it was tested on. A real site may have parts it cannot work out; adopt then keeps site-studio's
  own markup there, and the site can end blocked on those pages.

**What stops an adopt today, so it is not a surprise:**

- **Publishing needs a privacy review of exactly what it would publish.** A review is a person-and-agent
  step bound to one exact build, so adopt looks for one before it gives up. If you already reviewed
  the same build (on an earlier adopt branch, or on `main`), it uses that review. If not, and your new
  site looks identical to your old one (parity EQUAL), adopt runs the same automated privacy checks
  `/site-studio:review` starts with, on the exact files it would publish: phone numbers, street
  addresses and email addresses, hidden photo data such as location, and files nothing links to. When
  all of them pass, it publishes and **tells you plainly that no review was done by an agent**, in what
  it prints and in `HANDOFF.md`; run `/site-studio:review` whenever you want one. A difference you
  accepted, or markup-only differences, always need the normal review, and so does anything the
  checks find. Then adopt stops at the publish step, names what it found and `/site-studio:review`,
  and nothing is published. Your old builder keeps publishing.
- **Video embeds.** An old site's video is often a live player on the page. By default site-studio's
  video block is an image that loads the video only when a visitor clicks it (with no script, a
  link). Adopt measures this: where your old pages hold live players, it sets `"blocks": {"videoEmbed":
  "live"}` in `site.json`, so each video keeps the player's own address with nothing added, and the
  look it works out from your old pages puts the player on the page as before. Every site that does
  not set it, and every new site, keeps the click-to-load image.
- **Page descriptions.** The description a search engine shows under each page's title can differ from
  your old site's. No page shows it, but a person sees it in a search result, so site-studio counts it
  as a difference. Adopt names each page, with the old and the new words, as something for you to
  accept, and says it is the only difference when it is. Once you accept it the result reads
  *accepted*, not *equal*, and you can edit a page's `description:` afterwards.

**When adopt is blocked by something in site-studio itself**, it prints what it would report to the
site-studio project: a short description made only of version numbers and the names of site-studio's
own parts, never your file names, text or addresses. It files it only if you say yes. When you update
the plugin, a line at the start of a session tells you if the new version may clear your blockers;
`adopt.py remeasure` measures again.

The adopt skill holds the detail; ask Claude to walk you through it.
