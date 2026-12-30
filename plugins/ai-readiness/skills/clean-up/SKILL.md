---
name: clean-up
description: 'Turn off a globally installed plugin, block an MCP server or close a sign-in file to Claude, by its number in the ai-readiness report. Use after ai-readiness:check when someone wants less loaded in every project. Shows each change and asks first; can undo.'
---

# Clean up what the check found

The report numbers what can be changed. You never edit a settings file yourself, and never open the report to find a number unless the
person asks and has been told that what is read goes to the AI provider.

1. The tools may be deferred. Find them by name: `mcp__plugin_ai-readiness_helper__plan`, `mcp__plugin_ai-readiness_helper__apply` and
   `mcp__plugin_ai-readiness_helper__undo`. If they do not exist, the helper did not start: say so and stop. Do not make the change in
   any other way.
2. Take the numbers from what the person typed: `3 7` turns things off, blocks a server or adds a sign-in rule. `3 here` keeps plugin 3
   in this project only. `undo` goes to step 6. With no number, say where the report is (`~/ai-readiness-report/report.html`) and ask
   which numbers. Never choose numbers for them.
3. Call `plan` with `numbers`, and `here` for the ones to keep in this project. Nothing changes yet. If it refuses, say why in its words;
   if there is no check in this session, offer `/ai-readiness:check`.
4. Say in one line that the app will now ask, and that the prompt holds the whole change. Call `apply` with the statement, copied
   exactly. If they decline, nothing was changed: say so and stop.
5. Show what it returned, with the ways back by hand. Say that a session already open may keep the old tools until it is restarted, and
   that undo works only in this session.
6. To undo the last change, call `undo` with the statement `apply` returned, copied exactly. The app asks again.

A blocked server name is a setting, not a wall: the same server under another name still starts. A rule for a sign-in file stops Claude's
file tools; a script can still read the file. Say so if they take either for more. Connectors, hooks, saved rules, the mode and the
sandbox are changed by hand; the report has the steps.
