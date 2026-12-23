"""The one-time pinned install of Playwright MCP (design-jobsearch-harness-neutral.md section W.3, section 4.1; criterion B6 of group
jobsearch-0.103.0).

`browser_signin.py` calls `ensure` before the first sign-in. It installs `@playwright/mcp@<pin>` once into
`~/.config/jobsearch/browser/runtime/` by running

    node <npm-cli.js> install --prefix <runtime> --no-save @playwright/mcp@<pin>

NEVER `npx` (a `.cmd` shim on Windows, which cannot be spawned without a shell, DOCUMENTED) and never `npm` by name (the same shim): npm's
own script is run by `node`. `npm-cli.js` is looked for beside `node` (`<node dir>\\node_modules\\npm\\bin`, the Windows layout) and under
`<prefix>/lib/node_modules/npm/bin` (the POSIX layout, tried for `node` as found and for the path it resolves to, so a Homebrew link or an
nvm folder still reaches its npm). Both layouts are INFERRED; the macOS one was run against the real registry on 2026-12-20 (a scratch
install, below); PW5 records the Windows runner's.

THE INTEGRITY IS CHECKED, not assumed. npm writes `node_modules/.package-lock.json` (its hidden lockfile) for every install, `--no-save`
included, and that file carries the `sha512-` integrity of the tarball it unpacked. `verify` requires that value to equal `node.INTEGRITY`
(the pin's registry value, a constant of this package) and the installed `package.json`'s version to equal `node.PIN`. When they differ the
package is REMOVED, so that no lane can start an unverified copy (`node.entry_file` then says it is not installed), and setup refuses naming
both values. A lockfile that is missing is a refusal too: an integrity nobody could read is not an integrity that matched. MEASURED
2026-12-20: a scratch install of 0.0.87 with Node 24.18.0 wrote a hidden lockfile whose `node_modules/@playwright/mcp` entry held
exactly `node.INTEGRITY` and version `0.0.87`.

The floor follows the pin: once the package is on disk, `node.check_node` is run again WITH the runtime, so the package's own
`engines.node` raises the floor and a refusal names both versions.

Python 3.9+, standard library only. Every collaborator (`run`, `isfile`, the environment) is a parameter, so a test drives the install with
a fake `npm-cli.js` and a scratch folder.
"""

import json
import ntpath
import os
import posixpath
import shutil

from browser_server import node, proc
from browser_server.node import NodeNotReady
from browser_server.notready import with_restart

INSTALL_TIMEOUT_S = 600
LOCKFILE = ("node_modules", ".package-lock.json")


def npm_cli_candidates(node_path, os_name=None, realpath=os.path.realpath):
    """Where `npm-cli.js` may be, from the path of `node`, best first."""
    if (os_name or os.name) == "nt":
        return [ntpath.join(ntpath.dirname(node_path), "node_modules", "npm", "bin", "npm-cli.js")]
    out = []
    for path in (node_path, realpath(node_path)):
        root = posixpath.dirname(posixpath.dirname(path))
        candidate = posixpath.join(root, "lib", "node_modules", "npm", "bin", "npm-cli.js")
        if candidate not in out:
            out.append(candidate)
    return out


def npm_cli(node_path, os_name=None, isfile=os.path.isfile, realpath=os.path.realpath):
    """The path of `npm-cli.js` beside `node_path`, else raises `NodeNotReady` naming where it looked."""
    os_name = os_name or os.name
    candidates = npm_cli_candidates(node_path, os_name, realpath)
    for candidate in candidates:
        if isfile(candidate):
            return candidate
    raise NodeNotReady(with_restart("NOT READY: jobsearch's browser setup could not find npm's npm-cli.js for %s (looked in %s); "
                                    "install Node %d+ from nodejs.org, which brings npm" % (node_path, ", ".join(candidates), node.OWNER_FLOOR), os_name))


def install_argv(node_path, cli, runtime):
    """The install command: `node <npm-cli.js> install --prefix <runtime> --no-save @playwright/mcp@<pin>`. No `npx`, no `npm`."""
    return [node_path, cli, "install", "--prefix", runtime, "--no-save", "%s@%s" % (node.PACKAGE, node.PIN)]


def _installed_entry(runtime):
    path = os.path.join(runtime, *LOCKFILE)
    try:
        with open(path, encoding="utf-8") as fh:
            packages = (json.load(fh) or {}).get("packages") or {}
    except (OSError, ValueError):
        return None
    entry = packages.get("node_modules/" + node.PACKAGE)
    return entry if isinstance(entry, dict) else None


def verify(runtime=None):
    """`[problem]` naming why the installed runtime is not the pinned package; [] when it is, byte for byte by npm's integrity."""
    runtime = runtime or node.runtime_dir()
    try:
        with open(os.path.join(node.package_dir(runtime), "package.json"), encoding="utf-8") as fh:
            version = json.load(fh).get("version")
    except (OSError, ValueError):
        return ["%s is not installed in %s" % (node.PACKAGE, runtime)]
    entry = _installed_entry(runtime)
    problems = []
    if version != node.PIN:
        problems.append("the installed version is %s, not the pin %s" % (version, node.PIN))
    if entry is None:
        problems.append("npm's lockfile %s is missing or lists no %s, so the integrity cannot be checked" % (os.path.join(runtime, *LOCKFILE), node.PACKAGE))
    elif entry.get("integrity") != node.INTEGRITY:
        problems.append("the installed integrity %s is not the pinned %s" % (entry.get("integrity"), node.INTEGRITY))
    try:
        node.entry_file(runtime)
    except NodeNotReady as exc:
        problems.append(str(exc))
    return problems


def remove(runtime=None):
    """Remove the installed package, so a lane can never start a copy that did not match the pin."""
    shutil.rmtree(node.package_dir(runtime or node.runtime_dir()), ignore_errors=True)


def ensure(environ=None, os_name=None, runtime=None, run=None, isfile=os.path.isfile, say=None):
    """The path of a usable `node` once the pinned runtime is installed and verified; raises `NodeNotReady` (or another
    `NotReady`) with the person-facing line. Installs only when `verify` finds the runtime wanting."""
    say = say or (lambda line: None)
    runtime = runtime or node.runtime_dir()
    os_name = os_name or os.name
    node_path = node.check_node(environ, os_name, None, run, isfile)
    if not verify(runtime):
        say("The pinned browser runtime (%s %s) is already installed and matches its integrity." % (node.PACKAGE, node.PIN))
    else:
        cli = npm_cli(node_path, os_name, isfile)
        os.makedirs(runtime, exist_ok=True)
        say("Installing the pinned browser runtime (%s %s) into %s; this takes a minute." % (node.PACKAGE, node.PIN, runtime))
        code, text = (run or proc.run_text)(install_argv(node_path, cli, runtime), INSTALL_TIMEOUT_S)
        if code != 0:
            tail = " | ".join(line.strip() for line in (text or "").strip().splitlines()[-3:])[:240]
            raise NodeNotReady("NOT READY: installing %s %s failed (npm exit %s): %s" % (node.PACKAGE, node.PIN, code, tail or "no output"))
        problems = verify(runtime)
        if problems:
            remove(runtime)
            raise NodeNotReady("NOT READY: the installed %s %s is not the pinned package and was removed: %s" % (node.PACKAGE, node.PIN, "; ".join(problems)))
        say("Installed %s %s; its integrity matches the pin." % (node.PACKAGE, node.PIN))
    return node.check_node(environ, os_name, runtime, run, isfile)
