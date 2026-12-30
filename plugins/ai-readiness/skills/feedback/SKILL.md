---
name: feedback
description: 'Report a problem with ai-readiness or suggest an improvement. Lays out the text for the person to send themselves; sends nothing.'
---

# Give feedback on ai-readiness

1. Ask whether it is a problem or a suggestion, and what happened or what would be better, in the person's own words. If they already
   said, do not ask again.
2. Give it a short title. Call `mcp__plugin_ai-readiness_helper__feedback` (it may be deferred; find it by name) with `kind`, `title` and
   `text`. Use only what they said. Never open the report and add nothing from it. If it refuses because the text holds something private,
   say which kind and ask them to reword it.
3. Show the whole message it returned. Ask them to look for the name of a client, an employer or a person, which the check cannot
   recognise.
4. They send it: as an issue on the public tracker, where it stays, or by email if they have no GitHub account. You send nothing, and you
   do not open a browser or a mail tool for it unless they ask.

If the tool does not exist, say the helper did not start and give the tracker's address:
<https://github.com/crinaro/marketplace/issues>.
