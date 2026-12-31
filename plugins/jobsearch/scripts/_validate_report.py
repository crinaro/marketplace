"""What differs between the `claude plugin validate --json` reports of the pinned Claude Code (2.1.305) and a newer
one (2.1.346, 2.1.358), for `check_mod_surface.py` (dev 1281). Core module: standard library only, Python 3.9+.
"""

import json
import os

# What a newer `claude plugin validate` (2.1.346, 2.1.358) also says of THIS mod, reviewed 2026-12-30 (dev 1281)
# and accepted by its whole text: the one tool it registers, and that its command names come from a list
# (`$.command.register`; the commands it handles are in EXPECTED_HOOKS). Any other text is a failure.
REVIEWED_NOTES = (
    "./register.ts spelled at $.tool.register: jobsearch_watch",
    "./register.ts may register what it does not spell at: $.command.register",
)
PANE_HOOK = "ui.render{component=Pane}"
PANE_HOOK_NEWER = PANE_HOOK + " (default matcher key: plugin)"


def older_hooks(body):
    """The `hooks:` line's list as 2.1.305 writes it."""
    return body.replace(PANE_HOOK_NEWER, PANE_HOOK)


def hooks_entries(report, plugin):
    """(the entries for `hooks/hooks.json`, the problems of every other hooks entry). Claude Code 2.1.305
    reports hooks.json alone; a newer one (2.1.346, 2.1.358) adds one entry for each file under
    `hooks/tests/` with something to say, a type warning for instance (dev 1281). Such an entry passes only
    when it is a file of `hooks/tests/` and declares nothing: a note or a gating hook there is code the
    rules never read, and so is an entry for any other file."""
    def rel(entry):
        return os.path.relpath(os.path.realpath(entry.get("file") or ""), os.path.realpath(plugin)).replace(os.sep, "/")
    main, problems = [], []
    for entry in report.get("contents", []):
        if entry.get("type") != "hooks":
            continue
        name = rel(entry)
        if name == "hooks/hooks.json":
            main.append(entry)
        elif not name.startswith("hooks/tests/"):
            problems.append("the validate report has a hooks entry for %s, which is neither hooks/hooks.json nor a test" % name)
        elif entry.get("notes") or entry.get("gatingHooks"):
            problems.append("the validate report says the test file %s declares hooks or calls: %s"
                            % (name, json.dumps(entry.get("notes") or entry.get("gatingHooks"))[:200]))
    return main, problems
