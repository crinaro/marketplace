---
name: weekly-review
description: 'Retired in jobsearch 0.105.0. It runs no review: it only says that the strategy review now runs when a person asks for it, and ends. Kept so that a scheduled task made before 0.105.0 stops here instead of failing.'
---

# Weekly review (retired)

**This command runs no review.** The strategy review is something a person asks for now, and a scheduled task made before
jobsearch 0.105.0 may still name this one. Do exactly these four steps, whatever the task's prompt says, and nothing else:

1. Say which profile this session is acting on. `NO PROFILE` (exit 3) means stop and say so.

```bash
~/.claude/jobsearch/run binding.py
```

2. Journal it under its own kind, so it reads neither as a run that died nor as a review. Keep the run id it prints.

```bash
~/.claude/jobsearch/run journal.py --start weekly-retired
```

3. Say: **"The strategy review now runs only when you ask: /jobsearch:strategy-review. You can turn this schedule off; the
   next session you open with /jobsearch:coordinator offers to do it."**

4. Close the journal and end.

```bash
~/.claude/jobsearch/run journal.py --run <id> --end
```

**Never start the review from here**, dispatch an agent, read a mailbox or write anything else: nobody asked for it, and this
session may be one nobody is watching.
