"""Reads of the machine `jobsearch-core` reports (docs/design-jobsearch-harness-neutral.md sections 2.3, 3.1 jobs 7 and 8, W.1, W.3, B1; dev 1237).

Each function answers `(state, detail, lines)` like a start-up job, and none of them writes anything. They look at the machine through seams (`run`, `which`, `isfile`, `env`, `home`, `windows`),
so every case in the tests is a fake machine, and a thing that cannot be looked at is `not_checked` with its reason, never a quiet ok (trap 1).

  node_check      Node and npx from PATH, then the usual install folders; Node 20 or later, or the pinned Playwright package's own `engines.node` when it is installed
  gmail_check     is gmail-multi installed for this project (Claude Code: `installed_plugins.json`, read by `install_scope`; OpenCode: its package beside jobsearch's in the package cache); G-missing
  windows_check   Python, Git Bash and the two homes, from `hostcheck.host.windows_rows`; the ONE copy of those three questions (W-gitbash, W-home)
  browser_status  what `jobsearch-browser` last wrote to `~/.config/jobsearch/browser/status.json`

Capability module: standard library, `hostcheck.host`, `core_server.floor`, `core_server.install_scope`. Python 3.9+."""

import json
import ntpath
import os
import posixpath
import re
import shutil
import sys

from core_server import floor, install_scope
from hostcheck import host

BROWSER_STATUS_REL = (".config", "jobsearch", "browser", "status.json")
PLAYWRIGHT_PACKAGE_REL = ("runtime", "node_modules", "@playwright", "mcp", "package.json")


def _env_get(env, name):
    return next((env[k] for k in env if k.lower() == name.lower()), None)


def node_folders(env, windows, home):
    """The folders Node is looked for in after PATH (INFERRED locations; PW5 records the runner's)."""
    if windows:
        out = [ntpath.join(_env_get(env, "ProgramFiles"), "nodejs")] if _env_get(env, "ProgramFiles") else []
        return out + ([_env_get(env, "NVM_SYMLINK")] if _env_get(env, "NVM_SYMLINK") else [])
    out = ["/opt/homebrew/bin", "/usr/local/bin"]
    if _env_get(env, "NVM_BIN"):
        out.append(_env_get(env, "NVM_BIN"))
    return out + [os.path.join(home, ".nvm", "current", "bin")]


def find_tool(name, env, which, isfile, windows, home):
    """`(path | None, folders looked in)`: `name` on PATH, then in `node_folders`. On Windows `npx` is `npx.cmd`."""
    found = which(name)
    if found:
        return found, []
    folders = node_folders(env, windows, home)
    for folder in folders:
        for leaf in ((name + ".cmd", name + ".exe") if windows else (name,)):
            candidate = (ntpath if windows else posixpath).join(folder, leaf)
            if isfile(candidate):
                return candidate, folders
    return None, folders


def pinned_node_floor(browser_dir, minimum):
    """`max(minimum, engines.node of the installed pinned package)`; the package's own word wins when it asks for more (design W.3)."""
    try:
        with open(os.path.join(browser_dir, *PLAYWRIGHT_PACKAGE_REL), "r", encoding="utf-8") as fh:
            want = (json.load(fh).get("engines") or {}).get("node")
    except (OSError, ValueError, AttributeError):
        return minimum
    m = re.search(r"(\d+)", want) if isinstance(want, str) else None
    return max(minimum, int(m.group(1))) if m else minimum


def node_check(env=None, run=None, which=None, isfile=None, windows=None, home=None, browser_dir=None, harness=None):
    """Node for jobsearch-browser. On Windows a NOT READY line ends with the program to restart, named for `harness` (the MCP client's name; dev 1237)."""
    env = os.environ if env is None else env
    run = run or host.run_text
    which = which or shutil.which
    isfile = isfile or os.path.isfile
    windows = (os.name == "nt") if windows is None else windows
    home = home or os.path.expanduser("~")
    need = pinned_node_floor(browser_dir or os.path.join(home, ".config", "jobsearch", "browser"), host.NODE_FLOOR)
    node, folders = find_tool("node", env, which, isfile, windows, home)
    npx, _ = find_tool("npx", env, which, isfile, windows, home)
    tail = "; restart %s" % host.app_name(harness) if windows else ""
    if node is None:
        line = "NOT READY: jobsearch-browser needs Node %d+; not found on PATH %s (also looked in %s)%s" % (need, _env_get(env, "PATH") or "(empty)", ", ".join(folders) or "nowhere", tail)
        return "not_ready", "node not found", [line]
    rc, out = run([node, "--version"])
    v = floor.version_of(out) if rc == 0 else None
    if v is None:
        return "not_checked", "`%s --version` gave nothing readable (%s)" % (node, out or "no output"), []
    if v[0] < need:
        return "not_ready", "node %s is below %d" % (".".join(map(str, v)), need), ["NOT READY: jobsearch-browser needs Node %d+; %s is %s%s" % (need, node, ".".join(map(str, v)), tail)]
    return "done", "node %s at %s%s" % (".".join(map(str, v)), node, "" if npx else " (npx not found; the browser server starts node itself)"), []


OPENCODE_PACKAGES = ("jobsearch-opencode", "gmail-multi-opencode")   # the two plugin-root package.json names (B9)


def opencode_installed(home=None, env=None):
    """-> {package name: True} for each OpenCode package found under `<cache>/opencode/npm/git-<name>-<hash>/<ts>/node_modules/<name>/package.json`,
    or None when that layout holds no package at all (the cache is absent, or it is not laid out as it was TESTED on macOS: P-10),
    so the caller cannot tell absent from unreadable. `<cache>` is `$XDG_CACHE_HOME` or `~/.cache`."""
    env = os.environ if env is None else env
    base = _env_get(env, "XDG_CACHE_HOME") or os.path.join(home or os.path.expanduser("~"), ".cache")
    root = os.path.join(base, "opencode", "npm")
    try:
        sources = sorted(os.listdir(root))
    except OSError:
        return None
    found = {}
    for source in (s for s in sources if s.startswith("git-")):
        try:
            stamps = sorted(os.listdir(os.path.join(root, source)))
        except OSError:
            continue
        for stamp in stamps:
            for name in OPENCODE_PACKAGES:
                if os.path.isfile(os.path.join(root, source, stamp, "node_modules", name, "package.json")):
                    found[name] = True
    return found or None


def gmail_check(harness, config_dir=None, home=None, env=None, dirs=()):
    """G-missing. On Claude Code: a record of `gmail-multi@<marketplace>` that reaches this session's project (`dirs`), by the one rule `install_scope` holds for this check and for `ensure_connectors.py`."""
    if harness == "opencode":
        found = opencode_installed(home, env)
        if found is None or "jobsearch-opencode" not in found:
            return "not_checked", "OpenCode's package cache could not be read as `<cache>/opencode/npm/git-<name>-<hash>/<ts>/node_modules/<package>`, so whether gmail-multi is installed is not known", []
        if "gmail-multi-opencode" not in found:
            return "not_ready", "jobsearch's package is in OpenCode's cache and gmail-multi's is not", ["NOT READY: gmail-multi is not installed. Add gmail-multi's OpenCode package to OpenCode's plugin list beside jobsearch's (jobsearch carries no copy), then restart OpenCode."]
        return "done", "gmail-multi is installed", []
    if harness != "claude-code":
        return "not_checked", "the gmail-multi check for %s arrives with that harness's adapter" % harness, []
    config_dir = config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    registry = os.path.join(config_dir, "plugins", "installed_plugins.json")
    plugins = install_scope.read_plugins(registry)
    if plugins is None:
        return "not_checked", "%s could not be read, so whether gmail-multi is installed is not known" % registry, []
    keys = [k for k, records in plugins.items() if k.split("@", 1)[0] == "gmail-multi" and records]
    if not keys:
        return "not_ready", "gmail-multi has no install record in %s" % registry, ["NOT READY: gmail-multi is not installed. Install it from the marketplace, then restart."]
    for key in keys:
        scope, _folder = install_scope.own_scope(plugins, "jobsearch@" + key.split("@", 1)[1], dirs, config_dir)
        if install_scope.present(plugins, key, dirs, config_dir, scope):
            return "done", "gmail-multi is installed", []
    return "not_ready", "gmail-multi's records in %s are for other projects, or turned off" % registry, [
        "NOT READY: gmail-multi is installed, but not for this project. In this folder run `claude plugin install %s --scope project`, then restart." % keys[0]]


def windows_check(env=None, run=None, isfile=None, which=None, python=None, home=None, harness=None):
    """W-gitbash and W-home, and Python: `hostcheck.host.windows_rows` and nothing of our own. A FAIL row is a NOT READY line, a warn row is `not_checked`.
    `harness` is the MCP client's name: on `opencode` OPENCODE_GIT_BASH_PATH is honoured and a line says to restart OpenCode (dev 1237)."""
    env = os.environ if env is None else env
    rows = host.windows_rows(env, run or host.run_text, isfile or os.path.isfile, which or shutil.which, python or sys.version_info[:3], home, harness)
    lines = []
    for mark, label, text in rows:
        if mark == host.BAD:
            lines.append(text if text.startswith("NOT READY") else "NOT READY: %s: %s" % (label, text))
    unchecked = [text for mark, _label, text in rows if mark == host.WARN]
    if lines:
        return "not_ready", "%d of %d Windows checks failed" % (len(lines), len(rows)), lines
    if unchecked:
        return "not_checked", "; ".join(unchecked), []
    return "done", "; ".join("%s: %s" % (label, text) for _mark, label, text in rows), []


def browser_status(home=None):
    """`(state, detail, lines, sites)` from `jobsearch-browser`'s file: schema 1, `{"at", "not_ready": [line], "sites": {site: {"signed_in", "last_good_use"}}}`. Absent is not an error."""
    path = os.path.join(home or os.path.expanduser("~"), *BROWSER_STATUS_REL)
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return "skipped", "jobsearch-browser has written no status file yet", [], {}
    except (OSError, ValueError) as exc:
        return "not_checked", "%s is unreadable (%s)" % (path, type(exc).__name__), [], {}
    if not isinstance(doc, dict) or doc.get("schema") != 1:
        return "not_checked", "%s is not a schema 1 status file" % path, [], {}
    lines = [str(x) for x in doc.get("not_ready") or []]
    sites = doc.get("sites") if isinstance(doc.get("sites"), dict) else {}
    return ("not_ready" if lines else "done"), "status of %s" % (doc.get("at") or "an unknown time"), lines, sites
