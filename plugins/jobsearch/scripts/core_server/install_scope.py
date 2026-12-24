"""Where a plugin is installed in Claude Code: for every project, or for one (dev 1253).

`installed_plugins.json` holds one record per install. MEASURED 2026-12-23 on Claude Code 2.1.357, scratch config: a `project` or
`local` record carries `projectPath`, the folder the install was run in; a `user` record carries none. The on/off switch is not in
the record: it is `enabledPlugins` in the settings file of that scope, and a plugin turned off keeps its record.

Two callers ask the same question here, so they cannot disagree: `ensure_connectors.py` (which installs a missing connector) and
`machine.gmail_check` (which reports one). A connector is PRESENT when its record reaches this project, never when it merely has one
for some other project, and it is installed at the scope jobsearch itself has, so a jobsearch kept to one project never puts a
connector in every other one.

Capability module: standard library only, reads only. Python 3.9+."""

import json
import os

HERE = ("project", "local")          # the scopes a record ties to one folder


def read_plugins(registry_path):
    """`{"<plugin>@<marketplace>": [record, ...]}`, or None when it cannot be read. None is not an empty map: unknown is not empty."""
    try:
        with open(registry_path, "r", encoding="utf-8") as fh:
            plugins = json.load(fh).get("plugins")
    except (OSError, ValueError, AttributeError):
        return None
    return plugins if isinstance(plugins, dict) else None


def _records(plugins, key):
    return [r for r in (plugins.get(key) or []) if isinstance(r, dict)]


def _norm(path):
    return os.path.normcase(os.path.realpath(path))


def _holds(folder, path):
    """Is `path` the folder itself or inside it? A session opened in a subfolder or in a worktree under the project counts as the project."""
    top, here = _norm(folder), _norm(path)
    return here == top or here.startswith(top.rstrip(os.sep) + os.sep)


def record_here(plugins, key, dirs):
    """The `project` or `local` record of `key` that reaches one of `dirs` (the nearest folder wins), or None."""
    found = [r for r in _records(plugins, key) if r.get("scope") in HERE and r.get("projectPath")
             and any(_holds(r["projectPath"], d) for d in dirs if d)]
    return max(found, key=lambda r: len(_norm(r["projectPath"]))) if found else None


def record_everywhere(plugins, key):
    """A record that ties `key` to no folder: `user`, `managed`, or one from before records named a scope."""
    return next((r for r in _records(plugins, key) if r.get("scope") not in HERE), None)


def switch(settings_path, key):
    """`enabledPlugins[key]` in one settings file: True, False, or None when the file does not say."""
    try:
        with open(settings_path, "r", encoding="utf-8") as fh:
            value = (json.load(fh).get("enabledPlugins") or {}).get(key)
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, bool) else None


def _off_everywhere(config_dir, key):
    return switch(os.path.join(config_dir, "settings.json"), key) is False


def _decided_here(dirs, key):
    """Did somebody turn `key` on or off for this project by hand? Then it is their choice and nothing is installed over it."""
    return any(switch(os.path.join(d, ".claude", name), key) is not None
               for d in dirs if d for name in ("settings.json", "settings.local.json"))


def own_scope(plugins, key, dirs, config_dir):
    """`(scope, folder)` of the plugin asking (it is running, so it is on somewhere): this project's record, else `user`, else, when its
    only records are other projects' or its `user` copy is off, `project` in the first of `dirs`. No record at all reads as `user`."""
    here = record_here(plugins, key, dirs)
    if here:
        return here["scope"], here["projectPath"]
    first = next((d for d in dirs if d), None)
    everywhere = record_everywhere(plugins, key)
    if first and _records(plugins, key) and (everywhere is None or _off_everywhere(config_dir, key)):
        return "project", first
    return "user", None


def present(plugins, key, dirs, config_dir, scope):
    """Does `key` already reach this project, for a consumer installed at `scope`? A `user` copy that is turned off does not reach a
    project-only consumer, unless this project's own settings already say on or off."""
    if record_here(plugins, key, dirs):
        return True
    if record_everywhere(plugins, key) is None:
        return False
    return scope == "user" or not _off_everywhere(config_dir, key) or _decided_here(dirs, key)
