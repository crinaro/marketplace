#!/usr/bin/env python3
"""browser_signin.py: the one-time setup of jobsearch's own browser (design-jobsearch-harness-neutral.md section 4.3, section W.3, section W.8;
criterion B6 of group jobsearch-0.103.0). The skill `/jobsearch:browser-signin` runs it.

    python3 browser_signin.py                       # install the pinned runtime once, then sign in to every site
    python3 browser_signin.py --site linkedin.com   # one site (repeatable)
    python3 browser_signin.py --done                # tell a waiting sign-in that the person has signed in

1. It installs `@playwright/mcp@<pin>` once into `~/.config/jobsearch/browser/runtime/` through `node <npm-cli.js>` (never `npx`) and checks
   the package's integrity against the pin (`browser_server/runtime_install.py`).
2. For each site it opens ONE HEADED browser window at the site's sign-in page and waits for the person (Enter here, or `--done`).
3. It saves the storage state through `state.py` and `acl.py` (`~/.config/jobsearch/browser/state.json`, mode 0600 in a 0700 folder; on Windows an
   owner-only ACL read back) and prints the cookie COUNT per domain, never a name or a value.

NO AGENT AND NO SCRIPT TYPES A PASSWORD, A CODE OR AN ADDRESS. The only two messages sent to the browser are `browser_navigate` and
`browser_storage_state` (`browser_server/signin_flow.py`'s `Session`); the person signs in by hand.

It refuses, before installing or opening anything, on Windows 10 (Playwright's list names Windows 11+ and Windows Server 2019+) and in an unattended
session. Exit 0 when every site was saved, 1 on any refusal or failure (the `NOT READY` line says which), 2 on a usage error.

Python 3.9+, standard library only.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _textio  # noqa: E402
from browser_server import acl, node, runtime_install, signin, signin_flow, state  # noqa: E402
from browser_server.notready import NotReady  # noqa: E402


def say(line):
    print(line, flush=True)


def parse(argv):
    parser = argparse.ArgumentParser(prog="browser_signin.py", description="Sign in to the sites jobsearch's own browser uses.")
    parser.add_argument("--site", action="append", choices=[s for s, _ in signin.SITES], help="a site to sign in to (default: all of them)")
    parser.add_argument("--timeout-minutes", type=float, default=signin_flow.WAIT_S / 60, help="how long to wait for you at each site")
    parser.add_argument("--done", action="store_true", help="tell a waiting sign-in that you have signed in")
    return parser.parse_args(argv)


def main(argv=None, environ=None, os_name=None, winver=None, platform=None, ensure=runtime_install.ensure, entry_file=node.entry_file,
         start=None, stdin=None, out=say):
    """The exit code. Every collaborator is a parameter, so a test drives it with a fake `node`, a fake child and a scratch home."""
    args = parse(sys.argv[1:] if argv is None else argv)
    browser_dir = node.browser_dir()
    try:
        if args.done:
            signin_flow.mark_done(browser_dir)
            out("Noted: jobsearch will save the sign-in now.")
            return 0
        lines = signin_flow.refusals(environ, os_name, winver, platform)
        if lines:
            for line in lines:
                out(line)
            return 1
        state.refuse_in_git_tree(state.state_path(browser_dir))
        acl.protect_dir(browser_dir, os_name, environ)
        node_path = ensure(environ, os_name, say=out)
        sites = args.site or [s for s, _ in signin.SITES]
        kw = {"start": start} if start else {}
        saved, failed = signin_flow.run_sites(sites, browser_dir, node_path, entry_file(), out, environ, stdin=stdin,
                                              timeout_s=args.timeout_minutes * 60, os_name=os_name,
                                              hint="python3 %s --done" % os.path.abspath(__file__), **kw)
    except NotReady as exc:
        out(str(exc))
        return 1
    if failed:
        out("Not saved: %s. Run /jobsearch:browser-signin again for them." % ", ".join(signin.name_of(s) for s in failed))
        return 1
    out("Done. A cookie count says a site set cookies, not that you are signed in: jobsearch finds out the first time it uses the site, "
        "and says NOT READY: signed out of <site> when it was not.")
    return 0


if __name__ == "__main__":
    _textio.reconfigure_stdio()
    sys.exit(main())
