#!/usr/bin/env python3
"""jobsearch-browser: the MCP server that stands between a harness and Playwright MCP (design-jobsearch-harness-neutral.md section 4;
criterion B5b of group jobsearch-0.103.0). `plugin.json` declares it.

    python3 jobsearch_browser.py          # an MCP server on stdio; the harness starts it

It offers 14 tools (`browser_server/capabilities.py`), each taking `lane`, and runs one Playwright MCP child per lane as
`node <runtime>/node_modules/@playwright/mcp/cli.js` on every OS, from the copy `browser_signin.py` installs once into
`~/.config/jobsearch/browser/runtime/`. It refuses before the page, in the server: no selector, no unresolvable ref, no unnamed
element, nothing outbound (send, connect, invite, apply, share, post, inmail, submit, easy apply), no manual-only board, no typing that
submits, no Enter (`browser_server/refusals.py`). A refusal is an `isError` result naming why; it never reaches Playwright and it is logged to
`<profile>/.jobsearch/browser_decisions.jsonl` with no page text.

When Node, the pinned runtime or the saved sign-in is missing the tools stay listed and each call answers its own `NOT READY` line.
It writes `~/.config/jobsearch/browser/status.json` (`browser_server/statusfile.py`) for `jobsearch-core`'s `status`.

No lane shows a window unless `JOBSEARCH_BROWSER_HEADLESS=0` in this server's environment asks for it; signing in (`browser_signin.py`) always
shows its own (dev 1273). Each lane's refreshed sign-in is written back every 2 minutes and at close, merged three-way into the saved
state, never deleting a cookie and keeping stored data only of the sites with a saved sign-in; every lane's whole process tree is stopped at
close (`browser_server/proc.py`). `page_close` closes the page and leaves the lane's browser ready for its next one: it closes, written back
first, after 90 seconds with no call, or at once when a lane past the limit needs the place (dev 2687, 1273). A lane whose page is still open
closes after 3 minutes with no call. The limit is `JOBSEARCH_BROWSER_LANES` in this server's environment, 1 to 4 (default 2), and
`JOBSEARCH_BROWSER_SITE_LANES` the lanes one site may hold; any other value answers NOT READY naming it (dev 2688).

Python 3.9+, standard library only. No `select` on a pipe (it raises on Windows): every child pipe has its own reader thread.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _textio  # noqa: E402
from browser_server import mcp_loop, proxy  # noqa: E402


def main(stdin=None, stdout=None, **proxy_kw):
    """Serve on `stdin` and `stdout` (the process's own by default) until stdin closes; the exit code."""
    return mcp_loop.Server(proxy.Proxy(**proxy_kw), stdout or sys.stdout).serve(stdin or sys.stdin)


if __name__ == "__main__":
    _textio.reconfigure_stdio()
    sys.exit(main())
