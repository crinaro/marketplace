---
name: report
description: Report a problem with the architecture-studio plugin itself as a public GitHub issue, after you have read the exact text
disable-model-invocation: true
argument-hint: '[what went wrong]'
---

# Report a problem with architecture-studio

For a fault in this plugin. A problem in Rhino, InDesign or Revit itself belongs with its maker. The report is **public**: anyone can read it.

1. Ask what the person did, what happened, and what they expected, if they have not said.
2. Write `.architecture-studio/request.json` in their words. Do not add names of people, the school, the course, the project, files, sheets or layers, and no paths or addresses. Describe them instead: "a sheet", "a layer with a long name".

```json
{"title": "The laser check stops", "what": "It stopped after the first layer.", "expected": "A report.", "job": "rhino", "code": "failed"}
```

`job` is `setup`, `boards`, `rhino`, `revit` or `report`. `code` is the word in brackets after `STOPPED`, if there was one. Leave out what does not apply.

3. `python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/report.py" show --from .architecture-studio/request.json`

This files nothing. If it stops and names something to take out, change the words with the person and show it again. The script adds only the plugin's, Python's and the programs' versions.

4. Show the person **the whole text exactly as printed**, and ask if it should be filed as a public issue. A yes to anything else is not a yes to this.
5. On a yes, run the command that `show` printed:

`python3 -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/report.py" file --from .architecture-studio/request.json --digest <the digest>`

The app asks once more before it runs. If nobody can answer there, nothing is filed.

6. Give the person the address after `FILED`. If it says `NOT FILED`, say so, and offer the page it names, where they can paste the text themselves. Never file it another way.
