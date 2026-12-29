---
name: resume
description: 'Update the person''s resume, the one Markdown source the resume page and its PDF are made from. Use for any resume change to the site or to make the PDF. Not for tailoring a resume to a job application, which belongs to a job-search plugin (jobsearch''s application-session).'
---

# Resume

The resume has one source: the Markdown file `site/site.json`'s `resume.path` names. The resume
page and its PDF are both made from it; never edit the page or the PDF directly.

## 1. Change the source

Make the change the person asks for in the Markdown source. Every fact is theirs: a date, title or
result they did not give is a question, not a guess.

After you write or reword a line, run `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/wording.py"` from the dev repo,
before the PDF is made. It lists wording to look at in the lines that are new since the last commit, and on the resume also a bullet with no number or with
an "I". Fix what you wrote; show the person a line in their own words and let them choose. Never add a number they did not give: ask for
it. These are suggestions, `BRAND.md` and the person win, and on a resume that is not in English skip this.

### The header, the headings and role cards (schema 4; offer, never assume)

On a site at schema 4 the resume's front matter may also hold `tagline` (one line under the title) and
`links` (a map of label to an `https` address, printed in the header). Both are the person's words and
addresses: write only what they give you.

Two `resume` settings in `site/site.json` change how the body prints, and both are the person's choice:

- **`layout: cards`** turns each `###` heading written as `Role · Organisation` (a space, a middle dot,
  a space) into a role card that runs to the next heading of level three or above. The page and the PDF
  both print the cards. The default is `plain`.
- **`headings: as-written`** prints a `#` as h1 instead of h2, so the outline matches the page the
  person moved from. The default `shift` prints it as h2, because the page title owns the h1.

To set one, put that one key in the site's `resume` object at the value the person chose, then run
`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/siteconfig.py" check site/site.json`. A site below schema 4 refuses
these keys (`needs "schema": 4`): raise it first with `build.py raise-schema --to 4`, show its report and
wait for the person's yes, as `/site-studio:add-work` does. Raising changes no page.

### Work that belongs to an entry (schema 12; offer, never assume)

On a site at schema 12 a piece may name the resume entry it belongs to, with `resume: <id>` in its front matter. The resume page then
prints, under that entry, a line listing the pieces that name it ("Projects: ..."), and each piece's page prints a line linking back
("Part of ..."). The words are the person's choice: `resume.piecesLabel` and `resume.pieceLabel` in `site/site.json`.

- **An entry is a heading.** Its id is the `{#id}` the person writes at the end of the heading (`## Studio II {#t-studio-2}`; the
  `{#id}` is not printed), or, with none, the id the heading's own words give (lower case, hyphens: `Studio II` is `studio-ii`). Offer
  an explicit `{#id}` to any heading a piece will name: it stays the same when the person rewords the heading.
- **When a heading changes**, ask which pieces belong to that entry (`grep "resume:" content/*/*/index.md`). A heading with no `{#id}`
  that the person rewords gets a new id, and a piece naming the old one is then refused by the build ("`resume: ... names no resume
  entry`", with the resume's entries listed), before anything is published. Fix it by giving the heading its old id as an explicit
  `{#id}`, or by changing the piece's `resume:`. The same id on two headings is refused too.
- **Ask, never guess:** which entry a piece belongs to is the person's answer. Do not write `resume:` on a piece they did not name.
- A site below schema 12 refuses none of this (the key is free text there and nothing prints). Raise it first with
  `build.py raise-schema --to 12`, show its report and wait for the person's yes, as above.

## 2. Make the PDF

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/resume_pdf.py"` builds the resume page with drafts and
prints it to PDF at the paper size in `resume.paper` (Letter or A4), with backgrounds. It writes
the sidecar `resume.pdf.json` beside the PDF (hashes of the source, the PDF and its text), which is
committed and never published.

- **It needs Chrome.** With no Chrome it refuses and names the install step.
- **The build refuses a stale PDF:** if the source changed and the PDF was not remade, the next
  build says so. Remake it here. At schema 12 the resume page also holds the lists of pieces under its entries, so adding or
  removing a `resume:` on a piece changes the page's text. **The build does not notice that**: it compares only the resume file's own
  bytes and the PDF's, so an older PDF is still accepted, it simply lacks the new titles (and the privacy gate refuses it only when
  its text falls under 95% of the page's words). Remake the PDF after such a change, and say so; do not tell the person the build
  will catch it. The PDF holds the titles of those pieces; whether its links stay clickable depends on the PDF the browser prints
  (the plugin has not measured it), so say "titles, links where the PDF keeps them" and never promise the links.
- **The sidecar is the PDF's proof.** The build refuses a resume PDF with no sidecar beside it, and the gate accepts the PDF only when
  its own text holds at least 95% of the words of the resume page. `resume_pdf.py` checks exactly that on the PDF it prints.
  A site that comes from another builder has a PDF and no sidecar: `/site-studio:adopt` reads the existing PDF with the plugin's
  reader, and where it finds 95% of the page's words its `apply` writes the sidecar and **the PDF does not change**
  (`adopt.py proof` says where it stands). Where the reader finds less (joined letters, hyphens at line ends and languages
  written without spaces fool it), the answers are the person's and adopt's own: `adopt.py proof --as-is` (the person says the PDF
  is right; the privacy review then opens it), or `adopt.py proof --print` (a new PDF printed with Chrome from the converted
  page; visitors then get a different file). Do not write or edit a sidecar by hand.
- **The PDF's file name is an address.** `site/site.json`'s `resume.pdf` names the file, and it is
  published as `resume/<that name>`. If the person's earlier site published it under another name,
  `/site-studio:adopt` sets `resume.pdf` to that name and renames the committed PDF and its sidecar
  to match, so the old address keeps working. Never rename the PDF, or change `resume.pdf`, by hand:
  a link someone holds would stop working, and the next publish refuses until the old address is
  kept or released on purpose (see `/site-studio:publish`).

## 3. Look and save

Show the resume page with `/site-studio:preview`, and the PDF. Then commit the source, the PDF and
the sidecar with explicit paths, and note the change in `HANDOFF.md`. The PDF is public once
published, so it goes through `/site-studio:review` like any document.

Tailoring a resume to one job application is not this plugin's work: a job-search plugin
(`jobsearch`) does that.
