"""migrate.py under an OpenCode install (jobsearch 0.103.0, P2; docs/design-opencode-gmail-jobsearch.md section 5.3 item 4, finding 2643).

Capability module of `migrate.py` (kept out of the entry point, which is over its line budget and may not grow). Under an OpenCode install (`_root.install_class` is
`opencode`) `migrate.py` runs the PROFILE half only, whatever flag it was given: the machine half (the install heal, the update line, the launcher heal, the cache prune) and the
trampoline act on a Claude Code install and never run there, so nothing under `~/.claude/plugins/` and no `~/.claude/jobsearch/run` is written. What the run would have said
through SessionStart JSON goes to the profile's notices file (`s7_notices.py`) and stdout carries the same lines as plain text, so jobsearch-core's start-up job reads them as it
does on Claude Code. `--machine-half` is a no-op that says so. Standard library only; runs nothing on import.
"""
import io
import sys

import _root
import s7_notices


def on_opencode():
    """Is THIS copy the OpenCode package (S7)? `_root.install_class`: a Claude install and a checkout are not."""
    return _root.install_class(_root.engine_root()) == "opencode"


def run(main_fn, system_messages, diag):
    """The S7 run of `migrate.main`: `main_fn` is the profile-half `_main`, `system_messages` the queue it fills, `diag` the diagnostics writer."""
    if "--machine-half" in sys.argv[1:]:
        print("jobsearch: the machine half acts on Claude Code's own install and does not run on an OpenCode install")
        return 0
    sys.argv = [a for a in sys.argv if a != "--machine-half"]
    if "--profile-half" not in sys.argv[1:]:
        sys.argv.append("--profile-half")
    real, buf = sys.stdout, io.StringIO()
    sys.stdout = buf
    try:
        code = main_fn()
    finally:
        sys.stdout = real
    text = buf.getvalue()
    lines = list(system_messages) + [x for x in text.splitlines() if x.strip() and x not in system_messages]
    real.write("".join(m + "\n" for m in system_messages if m not in text) + text)   # the queued lines, as plain text: no SessionStart JSON here
    try:
        profile = _root.profile_root()
        if profile and not _root.is_unbound(profile):
            s7_notices.write(profile, "migrate.py", lines)
    except Exception as e:                      # noqa: BLE001 -- a notice that cannot be written must not fail the start-up
        diag("migrate", verdict="s7-notices-error", reason=type(e).__name__)
        print("jobsearch: could not write the S7 notices file (%s: %s)" % (type(e).__name__, e), file=sys.stderr)
    return code
