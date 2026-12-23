#!/usr/bin/env python3
"""`jobsearch-core`: jobsearch's own MCP server (stdio, JSON-RPC 2.0), standard library only (jobsearch 0.103.0; docs/design-jobsearch-harness-neutral.md section 3, B1; dev 1237).

It answers `initialize` at once, then does jobsearch's start-up work on a background thread (the profile's version stamp, `journal.py --fired`, the profile half of `migrate.py`,
`drift_guard.py`, `ensure_connectors.py` on Claude Code only, the Node check, the gmail-multi check, and on Windows the Python, Git Bash and home checks) and writes each job's outcome to
`core_status.json` (core_server/status_file.py). It offers two tools: `status` (every NOT READY line, then what is waiting) and `run` (one engine script from the enum generated from the
agent bodies, as argv, no shell, 120 s). On a Claude Code below 2.1.139 every tool result starts with the NOT READY floor line (W-floor).

Declared in `plugin.json` `mcpServers` as `jobsearch-core`; Claude Code starts it with the session. The code is `core_server/`; this file only starts it.

    python3 jobsearch_core.py            serve on stdin and stdout
    python3 jobsearch_core.py --notices  the SessionStart hook: wait up to 10 s for the start-up outcome (core_status.json) and print the person-facing lines; NOT READY when the server never
                                         reported (core_server/notices.py). Exit 0 on every path. It starts no job.

Python 3.9+. Standard library only."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXIT_WAIT = 20                  # seconds the process waits, after the client closes stdin, for a start-up still running
sys.path.insert(0, HERE)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--notices"]:
        from core_server import notices
        return notices.main()
    if argv:
        print("jobsearch_core.py: takes no arguments but --notices (got %s); it serves MCP on stdin and stdout" % " ".join(argv), file=sys.stderr)
        return 2
    from core_server import protocol, server
    core = server.Core(HERE)
    code = protocol.serve(core, sys.stdin, sys.stdout, server.engine_version_of(HERE) or "0")
    core.wait(EXIT_WAIT)
    return code


if __name__ == "__main__":
    import _textio; _textio.reconfigure_stdio(); sys.exit(main())
