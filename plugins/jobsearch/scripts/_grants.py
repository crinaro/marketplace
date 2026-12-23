"""_grants: the settings reader and rule matchers a connector preflight shares (jobsearch 0.96.0; dev 784, docs/design-jobsearch-0.96.0.md 2G.4).

A core module. The definitions below were MOVED UNEDITED out of `mail_ingest.py` (dev #799, `docs/design-mail-any-connector.md` section 7.1 and
section 14), so the mail preflight's verdicts are byte-for-byte what they were and `searching/connector_preflight.py` reads the same settings
with the same matchers. `mail_ingest.py` imports every name from here. What `covered` means is the caller's: "no gap found in the settings read",
never "will not prompt" (the CLI's `--allowedTools` and `--permission-mode` are invisible to it).

WHERE THE SETTINGS ARE READ FROM (coordinator ruling, 2026-12-01, 0.96.0 item 13). `settings_sources()` resolves four paths, and three of them used to
come from the HOST with nothing to redirect them: `managed` (a fixed system path), `local` and `project` (the working directory's git root) and
`user` (`CLAUDE_CONFIG_DIR`, else `~/.claude`). A preflight run in development read the maintainer's real settings files. Now every path has an
explicit argument and an environment override, and a maintainer CHECKOUT (a copy that is not the marketplace-installed one, `_root.is_installed_engine`)
REFUSES to fall back to the host for any of them:
    managed   `managed_path`, else $CLAUDESEARCH_MANAGED_SETTINGS (Claude Code documents no variable for the managed path; this one is ours),
              else the platform's fixed path
    local and project   `cwd`, else $CLAUDESEARCH_PROJECT_DIR (both are `<dir>/.claude/...`, no git-root walk), else the working directory
    user      `config_dir`, else $CLAUDE_CONFIG_DIR, else `<home or ~>/.claude`
The marketplace maintainers' own wrapper points all of them at a scratch directory. An installed engine on a user's machine sets none of them and reads what it
always read.

Python 3.9+, standard library, `_atomic` and `_root` only."""

import json
import os
import re
import sys

import _atomic
import _root

MANAGED_ENV = "CLAUDESEARCH_MANAGED_SETTINGS"
PROJECT_ENV = "CLAUDESEARCH_PROJECT_DIR"


class HostSettingsRefused(Exception):
    """A maintainer checkout was asked to read the host's real Claude settings: a source was left to the host's own default."""


def _checkout():
    return not _root.is_installed_engine(_root.engine_root())


def _pinned(what, env):
    return HostSettingsRefused("%s settings would be read from this machine: a maintainer checkout never reads them. Pass the path, or set %s "
                               "(the maintainers' wrapper for running a shipped script sets all three)" % (what, env))


def default_managed_path():
    if sys.platform == "darwin":
        return "/Library/Application Support/ClaudeCode/managed-settings.json"
    if sys.platform.startswith("win"):
        return r"C:\Program Files\ClaudeCode\managed-settings.json"
    return "/etc/claude-code/managed-settings.json"


def _git_root(start):
    d = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def settings_sources(cwd=None, home=None, config_dir=None, managed_path=None):
    """[(label, path)] in precedence order: managed, local, project, user (R2-S1). Where each comes from: the module docstring.
    Raises `HostSettingsRefused` when a maintainer checkout would fall back to the host for any of them."""
    managed = managed_path or os.environ.get(MANAGED_ENV)
    if not managed:
        if _checkout():
            raise _pinned("managed", MANAGED_ENV)
        managed = default_managed_path()
    project = None if cwd else os.environ.get(PROJECT_ENV)
    if project:
        project = os.path.abspath(project)
        git_root = project
    else:
        if not cwd and _checkout():
            raise _pinned("local and project", PROJECT_ENV)
        cwd = cwd or os.getcwd()
        project = os.path.abspath(cwd)
        git_root = _git_root(cwd) or cwd
    cfg = config_dir or os.environ.get("CLAUDE_CONFIG_DIR")
    if not cfg:
        if not home and _checkout():
            raise _pinned("user", "CLAUDE_CONFIG_DIR")
        cfg = os.path.join(home or os.path.expanduser("~"), ".claude")
    return [("managed", managed),
            ("local", os.path.join(git_root, ".claude", "settings.local.json")),
            ("project", os.path.join(project, ".claude", "settings.json")),
            ("user", os.path.join(cfg, "settings.json"))]


def read_settings(sources):
    """[(label, path, data)] for each source that EXISTS; `data` is None for an unreadable one. A
    file that is present and cannot be read is never treated as absent."""
    out = []
    for label, path in sources:
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                data = None
        except (OSError, ValueError):
            data = None
        out.append((label, path, data))
    return out


def _rules(settings, kind):
    out = []
    for _label, _path, data in settings:
        perms = (data or {}).get("permissions")
        if isinstance(perms, dict) and isinstance(perms.get(kind), list):
            out.extend(r.strip() for r in perms[kind] if isinstance(r, str))
    return out


def _mcp_rule_matches(rule, server, tool):
    return rule in ("mcp__%s" % server, "mcp__%s__*" % server, "mcp__%s__%s" % (server, tool))


def _glob_re(pattern):
    out, i = [], 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
            if pattern.startswith("/", i) and out[-1] == ".*":
                out[-1] = "(?:.*/)?"
                i += 1
            continue
        out.append("[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$")


def _edit_rule_matches(rule, target):
    """Does an `Edit(//abs/glob)` rule match `target`? Only the `//`-anchored absolute form counts
    (section 14 R2-S0): a `Write(...)` rule never matches, and a relative form is not counted."""
    m = re.match(r"^Edit\((//.+)\)$", rule)
    if not m:
        return False
    return bool(_glob_re(m.group(1)[1:]).match(target))


def _default_mode(settings):
    for _l, _p, data in settings:
        perms = (data or {}).get("permissions")
        if isinstance(perms, dict) and isinstance(perms.get("defaultMode"), str):
            return perms["defaultMode"]
    return None


def parse_tool_name(name):
    m = re.match(r"^mcp__(.+?)__(.+)$", name or "")
    return (m.group(1), m.group(2)) if m else (None, None)


def _state_path(cdir):
    return os.path.join(cdir, "server.json")


def _read_server_state(cdir):
    try:
        with open(_state_path(cdir), encoding="utf-8") as fh:
            v = json.load(fh).get("server")
        return v if isinstance(v, str) else None
    except (OSError, ValueError, AttributeError):
        return None


def _write_server_state(cdir, server):
    try:
        _atomic.write_text(_state_path(cdir), json.dumps({"server": server}) + "\n")
    except OSError:
        pass


# ── jobsearch's OWN servers (jobsearch 0.103.0, dev 1237, design-jobsearch-harness-neutral.md section 11 "What else changes for an existing macOS user", B1) ──────────────────
# `jobsearch-core` and `jobsearch-browser` are plugin servers, so a tool of theirs is `mcp__plugin_jobsearch_<server>__<tool>` and the rule that covers a whole server is
# `mcp__plugin_jobsearch_<server>__*` (a subagent's `tools:` line uses the same entry, probe P6). An unattended run (S2) whose settings lack an allow rule for them stalls on a
# prompt nobody answers, so the preflight REFUSES at start, naming the rule, as it does for a connector today. THE ENGINE NEVER EDITS A PERSON'S settings.json FOR THESE: what may
# run unprompted is the person's decision; setup offers the two rules in the owner's two modes. Allow rules naming the retired `mcp__Claude_Browser__*` and
# `mcp__claude-in-chrome__*` tools are left alone: they name tools jobsearch no longer calls, and the engine never removes a person's own rules.
OWN_SERVERS = ("jobsearch-core", "jobsearch-browser")


def own_server_id(server):
    """The `<server>` part of a tool name `mcp__<server>__<tool>` for one of jobsearch's own servers."""
    if server not in OWN_SERVERS:
        raise ValueError("%r is not one of jobsearch's own servers (%s)" % (server, ", ".join(OWN_SERVERS)))
    return "plugin_jobsearch_%s" % server


def own_server_rule(server):
    """The allow rule that covers every tool of one of jobsearch's own servers."""
    return "mcp__%s__*" % own_server_id(server)


def own_server_gaps(settings, servers=OWN_SERVERS):
    """`{server: [line, ...]}` for each of jobsearch's own servers the settings read do NOT show allowed (an empty dict: every one is covered).

    `settings` is `read_settings(...)`'s output. The lines say why and name the rule: a settings file that exists and cannot be read (whether the rule is there is not known), a
    deny or ask rule that matches (a prompt would stall an unattended run), or no allow rule. Judged on `mcp__plugin_jobsearch_<server>__<any tool>`, so the three rule shapes
    `_mcp_rule_matches` accepts all cover it."""
    unreadable = [(label, path) for label, path, data in settings if data is None]
    allow, deny, ask = (_rules(settings, kind) for kind in ("allow", "deny", "ask"))
    out = {}
    for server in servers:
        sid, rule = own_server_id(server), own_server_rule(server)
        if unreadable:
            label, path = unreadable[0]
            out[server] = ["%s settings at %s exist but are not a readable JSON object, so whether %s is allowed is not known" % (label, path, rule)]
        elif any(_mcp_rule_matches(r, sid, "status") for r in deny + ask):
            out[server] = ["%s is denied or asks, so a prompt would stall an unattended run" % rule, "remove it from permissions.deny / permissions.ask"]
        elif not any(_mcp_rule_matches(r, sid, "status") for r in allow):
            out[server] = ["%s is not covered by an allow rule" % rule, "add to permissions.allow: %s" % rule]
    return out
