---
name: delete-assessment
description: 'Explains how to remove, by hand, an assessment made by ai-readiness 0.1. Does nothing itself.'
disable-model-invocation: true
---

# Remove an assessment made by an earlier version

Tell the person this, and do nothing else. Do not open, move or delete anything yourself.

- This version no longer makes assessments of an organization and has nothing that opens an old one. An unfinished one cannot be
  continued; its answers stay readable as text in `run-1.jsonl` and the files like it.
- The old one is the folder `ai-readiness` inside the project it was made in. Its finished reports are in `ai-readiness/report` and open in
  any browser. Copy out one they want to keep.
- To delete it: in Finder, move that `ai-readiness` folder to the Trash and empty the Trash. It is a list of weak points, so it is worth
  deleting. Copies in a backup, a synced folder or a repository are not reached.
- `/ai-readiness:check` is what this plugin does now.
