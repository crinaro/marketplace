"""Node, the pinned Playwright MCP runtime, and the one launch line (design-jobsearch-harness-neutral.md section 4.1,
section W.3; criterion B5a of group jobsearch-0.103.0).

A lane's child is `node <runtime>/node_modules/@playwright/mcp/<bin entry> <flags>` on every OS, from a copy the setup
step (`browser_signin.py`, B6) installed once into `~/.config/jobsearch/browser/runtime/`. Never `npx`: it is a `.cmd`
shim on Windows, which cannot be spawned without a shell (DOCUMENTED). So this module answers three questions, each with
a `NOT READY` line instead of a guess:

  find_node / check_node   Is there a `node` of at least the floor? Looked for on `PATH`, then in the usual install folders
                           (INFERRED locations: `/opt/homebrew/bin`, `/usr/local/bin`, the nvm link; on Windows
                           `%ProgramFiles%\\nodejs` and the nvm-windows link). The floor is the larger of the owner's 20 (OQ-1)
                           and the pinned package's own `engines.node`, read from its `package.json`, so the floor follows the pin
                           rather than this file; a refusal names both.
  entry_file               The file to run, read from the package's `bin` field, never hard-coded.
  child_argv               The argument list of one lane's child (every flag DOCUMENTED, design section 4.1).

The pin is a constant here. Its integrity is the npm registry's `sha512-` value for that tarball (the probe kit recorded it in
PW5); B6 checks the installed package against it, and this module only names it.

Python 3.9+, standard library only. `node --version` is run through `proc.run_text` (ASCII, `errors="replace"`).
"""

import json
import ntpath
import os
import posixpath
import re

from browser_server import proc
from browser_server.notready import NotReady, with_restart

PIN = "0.0.87"
INTEGRITY = "sha512-ivU11P0el3ZO0LcZtOT/4H0bhJ6fKqQvDZqz1GvMDbUeFxHlW4f2Y6ufJuxXWqcHfNfo6ihYHhiXyjL0ZbcO+Q=="
PACKAGE = "@playwright/mcp"
OWNER_FLOOR = 20


class NodeNotReady(NotReady):
    """Node is missing, too old, or the pinned runtime is not installed."""


def config_dir():
    """`~/.config/jobsearch`: home as Python resolves it (`USERPROFILE` on Windows), never the `HOME` variable."""
    return os.path.join(os.path.expanduser("~"), ".config", "jobsearch")


def browser_dir():
    return os.path.join(config_dir(), "browser")


def runtime_dir():
    return os.path.join(browser_dir(), "runtime")


def package_dir(runtime=None):
    return os.path.join(runtime or runtime_dir(), "node_modules", *PACKAGE.split("/"))


def _env_get(environ, name):
    if name in environ:
        return environ[name]
    for key, value in environ.items():
        if key.upper() == name.upper():
            return value
    return None


def search_dirs(environ, os_name):
    """The install folders looked in after `PATH`."""
    if os_name == "nt":
        dirs = [ntpath.join(_env_get(environ, name), "nodejs") for name in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")
                if _env_get(environ, name)]
        link = _env_get(environ, "NVM_SYMLINK")
        return dirs + ([link] if link else [])
    home = os.path.expanduser("~")
    dirs = ["/opt/homebrew/bin", "/usr/local/bin", posixpath.join(home, ".nvm", "current", "bin")]
    nvm = _env_get(environ, "NVM_BIN")
    return dirs + ([nvm] if nvm else [])


def find_node(environ=None, os_name=None, isfile=os.path.isfile):
    """(path of `node` or None, [folders looked in], the PATH value). `PATH` entries come first, then `search_dirs`."""
    environ = os.environ if environ is None else environ
    os_name = os_name or os.name
    path_value = _env_get(environ, "PATH") or ""
    joiner, name = (ntpath.join, "node.exe") if os_name == "nt" else (posixpath.join, "node")
    folders = [p for p in path_value.split(";" if os_name == "nt" else ":") if p]
    searched = folders + [d for d in search_dirs(environ, os_name) if d not in folders]
    for folder in searched:
        candidate = joiner(folder, name)
        if isfile(candidate):
            return candidate, searched, path_value
    return None, searched, path_value


def parse_version(text):
    """(major, minor, patch) from `node --version` output such as `v24.18.0`, or None."""
    m = re.search(r"v?(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def engines_floor(runtime=None):
    """The major version the installed package's `engines.node` asks for (`>=18` gives 18), or None when it names none."""
    try:
        with open(os.path.join(package_dir(runtime), "package.json"), encoding="utf-8") as fh:
            engines = (json.load(fh).get("engines") or {}).get("node") or ""
    except (OSError, ValueError):
        return None
    m = re.search(r"(\d+)", engines)
    return int(m.group(1)) if m else None


def check_node(environ=None, os_name=None, runtime=None, run=None, isfile=os.path.isfile):
    """The path of a usable `node`, else raises `NodeNotReady` with the design's line (Windows adds the restart sentence)."""
    os_name = os_name or os.name
    path, searched, path_value = find_node(environ, os_name, isfile)
    if not path:
        raise NodeNotReady(with_restart("NOT READY: jobsearch-browser needs Node %d+; not found on PATH %s (also looked in %s)" % (
            OWNER_FLOOR, path_value or "(empty)", ", ".join(searched) or "nowhere"), os_name))
    code, text = (run or proc.run_text)([path, "--version"], 20)
    version = parse_version(text)
    pinned = engines_floor(runtime)
    floor = max(OWNER_FLOOR, pinned or 0)
    if version is None:
        raise NodeNotReady("NOT READY: jobsearch-browser could not read the version of %s (node --version exit %s: %s)" % (
            path, code, (text or "").strip()[:80]))
    if version[0] < floor:
        raise NodeNotReady(with_restart("NOT READY: jobsearch-browser needs Node %d+ (jobsearch asks for %d+; Playwright MCP %s asks for %s); found %s at %s" % (
            floor, OWNER_FLOOR, PIN, ("%d+" % pinned) if pinned else "no stated floor", ".".join(str(x) for x in version), path), os_name))
    return path


def entry_file(runtime=None):
    """The absolute path of the package's `bin` entry. Raises `NodeNotReady` naming the setup step when it is not
    installed or its `package.json` names no entry."""
    pkg = package_dir(runtime)
    try:
        with open(os.path.join(pkg, "package.json"), encoding="utf-8") as fh:
            bins = json.load(fh).get("bin")
    except (OSError, ValueError):
        bins = None
    if isinstance(bins, dict):
        bins = bins.get("playwright-mcp") or next(iter(bins.values()), None)
    if not isinstance(bins, str) or not bins:
        raise NodeNotReady("NOT READY: jobsearch-browser's pinned browser runtime (%s %s) is not installed; run /jobsearch:browser-signin" % (PACKAGE, PIN))
    path = os.path.normpath(os.path.join(pkg, bins))
    if not os.path.isfile(path):
        raise NodeNotReady("NOT READY: jobsearch-browser's runtime lacks its entry file %s; run /jobsearch:browser-signin" % path)
    return path


def child_argv(node, entry, seed, out_dir, headless=True, extra=()):
    """One lane's child: `node <entry> --isolated --storage-state <seed> --snapshot-mode full --caps=storage --output-dir
    <lane folder>`, plus `--headless` when no person is there to see a window (an unattended run), plus `extra`."""
    argv = [node, entry, "--isolated", "--storage-state", seed, "--snapshot-mode", "full", "--caps=storage",
            "--output-dir", out_dir]
    if headless:
        argv.append("--headless")
    return argv + list(extra)
