# Sharing the report

The report and the evidence file are a map of where your organization is weak. Treat them like a list of unlocked doors.

## What the report holds

Roles, not names; counts; the findings you confirmed or disputed, and the ways to close each gap. **No quotation from your
files**: those are only in the evidence file. Page one counts what was read, refused, unconfirmed, disputed and not
checked, and says that the session recorded your approvals. Next to last come the plugin's statements about its own
limits, and last a short list of where to look next. It holds no score and recommends no product.

The report is a target of two printed pages on US Letter, and longer where there is more of value. Nothing is cut for
length.

## Before you pass it on

1. Read it. A model reads the draft as the executive it is meant for; the report says whether a person in that role has
   read it, and no person has unless it says so.
2. Decide who needs it, and give them the report only. The evidence file is for whoever must check a finding, and is to
   be kept as carefully as the report.
3. Put a deletion date on it, and tell the people who get it.

## How to pass it on

Print it to PDF from your browser, or copy `report-1.html`. Do not paste it into a public tracker or an open channel.
A report about just you names the servers, plugins and hooks the configuration scan found; a report about a group does
not. If a just-you report is in the same `report/` folder, share the group report on its own, never the folder.
The plugin refuses a report in which it finds a secret or a customer's record; it misses some, so read it too.

Open it in a browser rather than through Claude; the README's list of limits says why.

## If you are an advisor

What you may keep is a matter of your agreement with the client. The plugin cannot enforce it. The report carries a
statement to that effect. Under the plugin's own rules the evidence file is not yours to keep, and you may keep the
report only while a written agreement with the client names how long.

## Summaries from other assessments

A summary of another assessment (JSON, in the published format in [schemas.md](schemas.md)) may be copied into
`ai-readiness/imports/`. It is read as something a role stated, and refused when older than 90 days, dated in the
future, from another organization, or not in the format.
