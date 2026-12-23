"""The running engine's own manifest: its version and its manifest fields, wherever the engine was installed (design
docs/design-opencode-gmail-jobsearch.md section 5.3 item 3; dev 1237, finding 2643).

Claude Code installs a plugin WITH its `.claude-plugin/plugin.json`. An OpenCode install leaves every dot-folder out (TESTED, P-10), so
the same engine on S7 has no `.claude-plugin/` at all, and 23 scripts that opened it to learn the version, the tracker or the author
read nothing there. This module is the one reader: `<root>/.claude-plugin/plugin.json` when that file EXISTS, else the plugin-root
`package.json` OpenCode's package carries. A gate holds the two files' `version`, `repository` and `author` equal
(`test_engine_version_readers.py` here, check_opencode_parity.py's version check there), so which one answered cannot change the answer.

**An S1 install and a checkout behave exactly as before:** the fallback is taken only when `plugin.json` is ABSENT. A `plugin.json` that is
present but unreadable stays unreadable (the caller's own default or refusal), never quietly answered from the other file.

`root` is the engine root (the directory holding `scripts/`), `_root.engine_root()` for a script that does not already know it.
The scripts that never run on an OpenCode install (the Claude install's heal, launcher and update check; the cache walk of the install
cache) read `.claude-plugin` themselves, and the scan in `test_engine_version_readers.py` names them in a dated table: any other reader
of that folder is red.
Standard library only; imports nothing of the engine, so it is safe to load first.
"""

import json
import os

PLUGIN_JSON = os.path.join(".claude-plugin", "plugin.json")
CATALOG_JSON = os.path.join(".claude-plugin", "marketplace.json")   # a marketplace checkout's catalog, one level above a plugin
PACKAGE_JSON = "package.json"


def default_root():
    """The engine root this module sits in: the folder above `scripts/`."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def has_plugin_json(root):
    """Whether `root` holds a Claude install's own `.claude-plugin/plugin.json` (the launcher's and migrate's test for a COMPLETE
    cache copy: an OpenCode copy never passes it, which is what keeps one from being taken for a Claude install)."""
    return os.path.isfile(os.path.join(root, PLUGIN_JSON))


def manifest_path(root=None):
    """The file the manifest is read from: `.claude-plugin/plugin.json` if it exists, else `package.json` if it exists, else None."""
    root = root or default_root()
    for rel in (PLUGIN_JSON, PACKAGE_JSON):
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            return path
    return None


def manifest(root=None):
    """The manifest as a dict, or None when no manifest file exists, it cannot be read, or it is not a JSON object."""
    path = manifest_path(root)
    if path is None:
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def field(root, key, default=None):
    """One top-level manifest field, or `default` when the manifest or the field is missing, empty or unreadable."""
    value = (manifest(root) or {}).get(key)
    return value if value else default


def version(root=None, default=""):
    """The engine's version as a string, or `default` when it is missing, empty or unreadable."""
    value = field(root, "version")
    return str(value) if value else default
