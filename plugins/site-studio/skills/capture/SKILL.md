---
name: capture
description: 'Save public web pages the person names as references and preview cards, one page per URL, from one link or a pasted list, logged out; or a sign-in-only post from a screenshot or export the person supplies. Use to bring in a post, article or old page. Never crawls, never signs in; a profile comes in through import-profile. Not for adding work from files (add-work).'
---

# Capture

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/capture.py" <url> …` (or `--from-list FILE`, or `--supplied`, below) saves each page the person named into
`content/references/<slug>/`: `reference.json` (the URL, title, description, site, published date,
kind and capture date, and the person's role, project, type and channel for it when they gave them), `text.md` (raw material, never
published as it is) and a card image. After each page it prints a **suggested layout** (below); the suggestion is never saved by itself.

The rules, all enforced by the script:

- **One page per URL, the URLs the person gave.** Never follow links, never crawl.
- **Logged out**, in a fresh browser profile (a screenshot the person supplies is the one other way in, below). A page that needs a login is reported as "not
  publicly viewable" and is not captured. Never sign in, and never ask for a password.
- A 45-second limit per page.
- **It needs Chrome**, except `--supplied`. With no Chrome, it refuses and names the install step. On Windows it runs as it does elsewhere (new in 0.12.0 and still UNVERIFIED there).
- **An unlisted Vimeo link** (`vimeo.com/<id>/<code>`) is loaded from its player with the code, so the video the person named is the
  one captured. Capture publishes nothing; the code stays in `reference.json`'s `url` as they gave it.
- **In a cloud session**, capture works only when the session's network allows the site; when it
  does not, the script names the blocked host and the two fixes. Say them.

For the person's own old site, you may read that site's `sitemap.xml` to list its pages, and the
person picks which to capture. That is a list they approve, not a crawl.

### Ask what they did on it

Before you capture a page, ask the person one question about it: **"What did you do on this?"** A
reference card shows the answer as a short role line (for example "Wrote the feature and art-directed
its photographs"), so it should be a few words in the person's own voice, on one line. Pass it as
`--role "<their words>"`, one page at a time (`--role` takes exactly one URL). Write only what they
said: never guess a role from the page, and never fill one in for them. If they have nothing to say
about a page ("I only want it listed"), leave `--role` off and the reference has no role line.

`role` is a schema 4 setting. On a site whose `site/site.json` says a lower schema, `capture.py` refuses
the `--role` run before it opens a browser, writes nothing, and says so. Tell the person, and offer to raise the site first with
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/build.py" raise-schema --to 4 --repo <dev repo>` (show its report
and wait for their yes, as `/site-studio:add-work` does), then capture again. If it prints `NOT CHECKED`
(the site's schema could not be read), say that to the person too: the role is stored, and the build
refuses it unless the site is at schema 4. To add or change a role on a page already captured, edit the
`role` line in its `reference.json` (again, only on a site at schema 4).

### The suggested layout: which piece, what it is, where it was seen

After every page the script prints a block headed `suggested layout`. It names three keys, each with where its value came from, so the
facts sit in their own keys before the site's look changes:

- `project`: which of the site's pieces the reference is for. The block lists the site's pieces (the first ten). **Ask the person
  "Which piece is this for?"** and show that list. Never pick one for them; "none" or "not sure" is an answer, and leaves it out.
- `type`: what it is (`type Post (the address)`). `channel`: where its audience saw it (`channel Instagram (the address)`). They come
  only from the address (`instagram.com/p/…` is an Instagram post); a link to a file host such as Vimeo or Google Drive gives no
  channel, because the address cannot say where it was seen, and an address the plugin does not know gives neither. Say each in plain
  words and ask for a yes or a better word: the person may use their own (**one line, 80 characters at most**), and when the site sets
  its own list of types or channels, one of those.

**Nothing in the block is saved until the person says yes.** For each word they confirm or give, run capture again for that page with
`--force --name <the name that leads the block> --project "<piece>" --type "<word>" --channel "<word>"` (only the flags they gave; `--force` keeps
everything else in the reference, `role` included, when the address is the same). Write only their words, never the suggestion on its own
authority. They may also say no to all three; a reference with none of them is complete.

**Below schema 9** the block still prints, headed "to keep this, the site must be at schema 9". The three keys are a schema 9 setting,
exactly as `role` is a schema 4 one: run
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/build.py" raise-schema --to 9 --repo <dev repo>`, show its report, and **wait for their yes**
before capturing again with the flags (the flags are refused, before any browser starts, on a site below 9). Tell the person plainly that
a site at schema 9 can no longer be read by an older site-studio, though nothing a visitor sees changes. If the block says `NOT CHECKED`, the
site's schema could not be read: tell the person, and note that the build refuses these keys unless the site is at schema 9. A hub or
custom site gets one line and takes none of the flags: its references are not loaded.

### A pasted list of links (0.12.0)

When the person pastes many links, put them in a text file, one address per line (a line starting with `#` is a note), and run
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/capture.py" --from-list <file> --repo <dev repo>`. A line that is not an `http://` or `https://` address
refuses the **whole** list before any browser starts, naming each such line: show the person, fix the file with them, run it again. A repeated
address is captured once. It then does exactly what one address does: logged out, one page per address, never crawling. `--name`, `--role`,
`--project`, `--type` and `--channel` are for one page, so they are refused with a list; ask what they did on a page, or which piece it is for,
by capturing that page alone afterwards with `--force`. **A video address (YouTube, Vimeo, a reel, a short) is not captured**: it is printed
as a proposed `:::videos` row, `<title> | <address>`, for a page the person names. Show them the row and write it only on their word.
Exit 1 when any address was not captured: say which, and why. A list runs on Windows as it does elsewhere; if Chrome is not found there, the
refusal names the install step, and `--supplied` below is the way for a page the person can screenshot.

### A post that needs a sign-in: a screenshot the person supplies (schema 12, 0.12.0)

A post the person can only see signed in (a private account, an app) cannot be captured, and the plugin never signs in or asks for a
password. The person can **give you files instead**: a screenshot of the post, and optionally the platform's own export file (`.json` or
`.html`) that holds its text.

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/capture.py" --supplied <screenshot> --url <the post's address> [--export <file>] [--title "<their words>"] --repo <dev repo>`

- The card is the screenshot, imported as any picture is (metadata stripped). **No browser starts to read anything**, so this runs wherever Chrome
  is not installed too (a screenshot that needs the resize step, over 2000 px or rotated, does start Chrome, and is refused with the reason when
  Chrome is not found).
- `--url` is required: it is the address printed on the card as a link. `--title` is the person's one-line title; without it the title is the
  address's host.
- With `--export`, `text.md` holds the one post the file names at that address (the file may be a whole account, so **it is read, never copied
  into the repo**, and only that post's own text is kept). The export shapes are this plugin's reading of a plain post structure and are
  **unverified against any platform's real export**: show the person `text.md` and let them correct it. An export with no screenshot is refused:
  a reference card needs a picture.
- The reference stores `supplied: "screenshot"` or `"export"` and never prints it: a visitor sees a card like any other. It needs the site at
  schema 12 (raise it as above, with the person's yes), and a portfolio site.
- **A screenshot of a post can show other people.** Send it to `privacy-guard` before it is saved or published, and never publish it on the
  agent's word alone.
- A later capture of the same address with `--force` fetches the page and **replaces** a supplied card; the run says `supplied` is gone.

After capture, show the card and the saved fields (the role included). `captured` is the date the page was captured; `fetched`, when a
reference has one (adopting an old site writes it), is the address the reference was captured from. Neither is printed on the site. The card is public once a page uses it, so it
goes through `/site-studio:review` like any image. A profile (LinkedIn or similar) is not captured
here: the person downloads their own copy, and `/site-studio:import-profile` reads it.
