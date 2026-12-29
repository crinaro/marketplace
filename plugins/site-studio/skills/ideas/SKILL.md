---
name: ideas
description: 'Call the advisors in on a topic and put two or three concrete options in front of the person. Use for open questions about the look, the content or the presence. Nothing here publishes. Not for checking a build before it is published (review).'
---

# Ideas

Two or three concrete options for the person to choose between, grounded in their own decisions
and in real references. Nothing here edits the site or publishes.

## 1. Frame the question

Say it back in one sentence and name which of the three it touches:

- **the look or the message** (identity, layout, how images are presented, what the site says
  first): `brand-advisor`;
- **the content** (which pieces, in what order, how each tells its story): `portfolio-advisor`;
- **the presence** (titles, social previews, profile text, how people find the site):
  `presence-advisor`.

## 2. Dispatch, in parallel when it touches more than one

Call each advisor by its scoped name: `site-studio:brand-advisor`, `site-studio:portfolio-advisor`,
`site-studio:presence-advisor`. The bare name can be taken over by a file in the person's own
`.claude/agents/` with the same name, and the scoped name is not (adopt warns about such a file).
Each brief names the dev repo's root, the scripts directory (`"${CLAUDE_PLUGIN_ROOT}/scripts"`,
expanded) and that advisor's own REQUIRES from its definition. Pass on any constraint the person
said in this session that is not yet in `decisions/`.

**The site's addendum for `brand-advisor` (dev #1010).** `brand-advisor` has no shell, so you run it for it: before you
dispatch it, run `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/addendum.py" brand-advisor` from the dev repo, and paste what it
printed, verbatim, into that brief under the heading `## Site addendum (addendum.py brand-advisor)`. If it printed
nothing, write `nothing printed` under the heading. If it printed one line starting `site-studio: addendum`, paste that
line the same way and tell the person. The other two advisors run it themselves.

## 3. Put the options in front of the person

Read each advisor's file. Give two or three options in all, not three per advisor: what changes,
what it builds on, a real reference, and what it costs. Then one recommendation and the questions
the person must answer first.

**Show before you ask.** Show a quick preview of each visual option (a rendered sample or a screenshot)
before asking the person to choose. Build the option as a sample on the person's own site and look at it with
`preview.py` and `render.py`, or capture a screenshot of the real reference, and put each beside its option.
An option about words or order needs no picture; an option about how the site looks does, and it is not
put to the person as words alone.

## 4. Record what the person decides

Write the decision to `decisions/` (what was chosen, the date, the options that lost) and note it
in `HANDOFF.md`. If nothing was decided, record the open question instead. Building the change is
the next step (`add-work`, `resume`, or an edit to `site/src/` with the person), then `preview`. After an edit in which you wrote page text,
run `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/wording.py"` from the dev repo before the commit: it lists wording
to look at in the new text only. Suggestions: `BRAND.md` and the person win, and on a site that is not in English skip it.
