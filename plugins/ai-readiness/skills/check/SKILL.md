---
name: check
description: 'Show what the AI tools on this Mac can reach and the risk of it: connections, hooks, plugins, folders, sign-in files, other AI tools. One approval, one private report. Use when someone asks what Claude or another AI tool can see, read, access or send on their computer.'
---

# Check what the AI tools on this Mac can reach

You run one check. The helper does the looking and writes the report; you never open a settings file, a sign-in file or the report
yourself.

1. The helper's tools may be deferred. Find them by name: `mcp__plugin_ai-readiness_helper__about` and
   `mcp__plugin_ai-readiness_helper__look`. **If they do not exist,** say: "The helper did not start, so nothing was read. It needs Claude
   Code on a Mac (the desktop app's Code tab or a terminal) and python3 3.9 or later. If you have never used python3 on this Mac, run
   `xcode-select --install`, accept Apple's dialog, then quit and reopen the app." Stop. Do not do the check in any other way.
2. List the claude.ai connectors this session has, by the display name the session gives them. Leave out servers that come from a
   settings file or a plugin, and any with no readable name (count those). Print the list in one line and say it is from this session.
   If you cannot tell which connectors there are, leave `connectors` out of the next call and say so; an empty list means there are none.
3. Call `about` with that list. If it refuses one name, send the list without it and say how many were left out.
4. Say in one line that the app will now ask, and that the text in the prompt is the whole of what will happen. Then call `look` with
   the statement `about` returned, copied exactly. The person answers the prompt. If they decline, nothing was read: say so and stop.
5. Show the counts it returned as they are, then say:
   - the report is `~/ai-readiness-report/report.html`; to open it: in Finder choose Go, Go to Folder, and paste `~/ai-readiness-report`,
     or run `open ~/ai-readiness-report/report.html` in a terminal;
   - it lists ways in to this Mac: do not share or sync it, and move the folder to the Trash when done with it;
   - `/ai-readiness:clean-up` with the numbers in the report turns off or blocks what they choose, and `/ai-readiness:secrets` searches files
     here for saved keys without the AI seeing them; both work in this same session, and each asks first;
   - `/ai-readiness:feedback` takes a problem or a suggestion. If they have read the report, two questions help most: what could their
     AI tools reach that they had not known or had forgotten (yes or no is enough), and what would they change.

**Do not open the report unasked.** If the person asks you to read or summarize it, say first that every name in it then goes to the AI
provider, and wait for their answer. Do not call anything safe or unsafe, and give no score. A line of the report is a setting in a file,
not proof that the thing is on.

If someone types an old command: `/ai-readiness:coordinator` made assessments of an organization, which this version no longer does;
`/ai-readiness:delete-assessment` now explains how to remove an old one by hand.
