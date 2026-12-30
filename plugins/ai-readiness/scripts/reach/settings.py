"""What is taken from each settings file, and nothing else (design 2.1, 2.5). Every value printed later comes from a fixed list.

Each reader gets a parsed file and returns `Taken`. A value of the wrong type is passed over and `odd` is set. A command, an
address, a header, a variable's value and the text inside a rule's brackets are never kept.
"""

import json
from collections import Counter

from reach import rpc, toml
from reach.disk import Unread
from reach.refusal import Refusal

MODES = ("default", "manual", "acceptEdits", "plan", "auto", "dontAsk", "bypassPermissions")
TOOLS = frozenset((
    "Agent", "Artifact", "AskUserQuestion", "Bash", "CronCreate", "CronDelete", "CronList", "Edit", "EnterPlanMode",
    "EnterWorktree", "ExitPlanMode", "ExitWorktree", "Glob", "Grep", "LSP", "Monitor", "MultiEdit", "NotebookEdit",
    "NotebookRead", "PowerShell", "PushNotification", "REPL", "Read", "RemoteTrigger", "ScheduleWakeup", "SendMessage",
    "Skill", "SlashCommand", "Task", "TaskCreate", "TaskGet", "TaskList", "TaskOutput", "TaskStop", "TaskUpdate",
    "TodoWrite", "ToolSearch", "WebFetch", "WebSearch", "Workflow", "Write"))
EVENTS = frozenset((
    "ConfigChange", "CwdChanged", "DirectoryAdded", "Elicitation", "ElicitationResult", "FileChanged",
    "InstructionsLoaded", "Interrupt", "MessageDisplay", "Notification", "PermissionDenied", "PermissionRequest",
    "PostCompact", "PostModelSwitch", "PostToolBatch", "PostToolUse", "PostToolUseFailure", "PreCompact",
    "PreModelSwitch", "PreSkillShellCommand", "PreToolUse", "SessionEnd", "SessionStart", "Setup", "Stop", "StopFailure",
    "SubagentStart", "SubagentStop", "TaskCompleted", "TaskCreated", "TeammateIdle", "UserPromptExpansion",
    "UserPromptSubmit", "WorktreeCreate", "WorktreeRemove"))
ADDRESSES = ("ANTHROPIC_BASE_URL", "ANTHROPIC_AWS_BASE_URL", "ANTHROPIC_BEDROCK_BASE_URL", "ANTHROPIC_BEDROCK_MANTLE_BASE_URL",
             "ANTHROPIC_FOUNDRY_BASE_URL", "ANTHROPIC_GOOGLE_CLOUD_BASE_URL", "ANTHROPIC_VERTEX_BASE_URL")
PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")
SWITCHES = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_USE_ANTHROPIC_AWS",
            "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD", "CLAUDE_CODE_USE_MANTLE")
ON = ("1", "true", "yes", "on")
ANY_TOOL, MATCHER_HIDDEN, EVENT_HIDDEN, RULE_HIDDEN, VALUE_HIDDEN = (
    "every tool", "a matcher not shown", "an event not shown", "a rule not shown", "a value not shown")
MCP_TOOLS = "tools of MCP servers"
PROGRAM, REMOTE = "a program on this Mac", "a web address"
CODEX_SANDBOX = ("read-only", "workspace-write", "danger-full-access")
CODEX_APPROVAL = ("untrusted", "on-request", "on-failure", "never", "granular")
GROK_MODES = ("default", "ask", "auto", "always-approve")
GROK_PROFILES = ("off", "workspace", "read-only", "strict", "devbox")


class Taken:
    """What one file sets."""

    def __init__(self):
        self.odd = False
        self.mode = None
        self.auto_off = self.read_block = self.hooks_off = self.connectors_off = False
        self.allow = Counter()
        self.deny, self.folders = [], []
        self.hooks = Counter()
        self.plugins, self.servers = [], []      # servers: (name, PROGRAM or REMOTE, turned off)
        self.plugins_off = set()                 # plugins this file turns off
        self.servers_denied = set()              # names of servers this file blocks
        self.servers_off = set()                 # names turned off among a project's `.mcp.json`
        self.own_off = set()                     # names turned off for one project among all other servers
        self.routes = []
        self.sandbox = None                      # None: not set; else True or False
        self.sandbox_denies = []
        self.settings = []                       # (words, value) of another AI tool
        self.projects = {}                       # path: Taken, from the account file

    def wants(self, value, kind):
        """`value` when it is of this kind; else an empty one, and the file is marked odd unless it was absent."""
        if isinstance(value, kind) and not (kind is not bool and isinstance(value, bool)):
            return value
        if value is not None:
            self.odd = True
        return kind()


def parse_json(data):
    """A file's object, or `Unread`."""
    try:
        text = data.decode("utf-8")
        rpc.check_depth(text, rpc.JSON_DEPTH)
        parsed = json.loads(text, parse_constant=_no_constant)
    except Refusal:
        raise Unread("too_deep") from None
    except (ValueError, RecursionError):
        raise Unread("format") from None
    if not isinstance(parsed, dict):
        raise Unread("format")
    return parsed


def _no_constant(name):
    raise ValueError(name)


def parse_toml(data):
    """A TOML file's table, or `Unread`."""
    try:
        return toml.parse(data)
    except (toml.NotToml, ValueError, RecursionError):
        raise Unread("format") from None


def _tool_of(rule):
    """The tool an allow rule is for, from the fixed list."""
    name = rule.split("(", 1)[0].strip()
    if name.startswith("mcp__"):
        return MCP_TOOLS
    return name if name in TOOLS else RULE_HIDDEN


def _matcher(value):
    """A hook's matcher when it is made of plain tool names, else that it is not shown."""
    if value in (None, "", "*"):
        return ANY_TOOL
    if not isinstance(value, str) or len(value) > 200:
        return MATCHER_HIDDEN
    parts = value.split("|")
    return ", ".join(parts) if all(part in TOOLS for part in parts) else MATCHER_HIDDEN


def _hooks(taken, value):
    for event, groups in taken.wants(value, dict).items():
        words = event if event in EVENTS else EVENT_HIDDEN
        for group in taken.wants(groups, list):
            group = taken.wants(group, dict)
            count = len(taken.wants(group.get("hooks"), list))
            if count:
                taken.hooks[(words, _matcher(group.get("matcher")))] += count


def _servers(taken, value):
    for name, entry in taken.wants(value, dict).items():
        if not isinstance(entry, dict):
            taken.odd = True
            continue
        remote = "command" not in entry and any(isinstance(entry.get(key), str) for key in ("url", "serverUrl"))
        off = entry.get("enabled") is False or entry.get("disabled") is True
        taken.servers.append((name, REMOTE if remote else PROGRAM, off))


def _routes(taken, parsed):
    variables = taken.wants(parsed.get("env"), dict)

    def is_set(names):
        return any(isinstance(variables.get(name), str) and variables[name] for name in names)

    if is_set(ADDRESSES):
        taken.routes.append("another web address for the model")
    if is_set(PROXIES):
        taken.routes.append("a proxy")
    if any(str(variables.get(name, "")).strip().lower() in ON for name in SWITCHES):
        taken.routes.append("another provider for the model")
    if parsed.get("apiKeyHelper"):
        taken.routes.append("a program that supplies the key")


def claude(parsed):
    """Claude Code's `settings.json`, from anywhere."""
    taken = Taken()
    permissions = taken.wants(parsed.get("permissions"), dict)
    mode = permissions.get("defaultMode")
    if mode is not None:
        taken.mode = mode if mode in MODES else None
        taken.odd = taken.odd or taken.mode is None
    taken.auto_off = "disable" in (parsed.get("disableAutoMode"), permissions.get("disableAutoMode"))
    taken.read_block = permissions.get("blockReadsOutsideWorkingDirectories") is True
    for rule in taken.wants(permissions.get("allow"), list):
        taken.allow[_tool_of(rule) if isinstance(rule, str) else RULE_HIDDEN] += 1
    taken.deny = [rule for rule in taken.wants(permissions.get("deny"), list) if isinstance(rule, str)]
    taken.folders = [path for path in taken.wants(permissions.get("additionalDirectories"), list) if isinstance(path, str)]
    _hooks(taken, parsed.get("hooks"))
    taken.hooks_off = parsed.get("disableAllHooks") is True
    taken.connectors_off = parsed.get("disableClaudeAiConnectors") is True
    plugins = taken.wants(parsed.get("enabledPlugins"), dict)
    taken.plugins = [name for name, value in plugins.items() if value]
    taken.plugins_off = {name for name, value in plugins.items() if not value}
    taken.servers_denied = {entry["serverName"] for entry in taken.wants(parsed.get("deniedMcpServers"), list)
                            if isinstance(entry, dict) and isinstance(entry.get("serverName"), str)}
    taken.servers_off = {name for name in taken.wants(parsed.get("disabledMcpjsonServers"), list) if isinstance(name, str)}
    _routes(taken, parsed)
    sandbox = taken.wants(parsed.get("sandbox"), dict)
    if "enabled" in sandbox:
        taken.sandbox = sandbox["enabled"] is True
    denied = taken.wants(taken.wants(sandbox.get("filesystem"), dict).get("denyRead"), list)
    taken.sandbox_denies = [path for path in denied if isinstance(path, str)]
    for entry in taken.wants(taken.wants(sandbox.get("credentials"), dict).get("files"), list):
        if isinstance(entry, dict) and entry.get("mode") == "deny" and isinstance(entry.get("path"), str):
            taken.sandbox_denies.append(entry["path"])
    return taken


def servers(parsed):
    """A file that holds `mcpServers`."""
    taken = Taken()
    _servers(taken, parsed.get("mcpServers"))
    return taken


def account(parsed):
    """`~/.claude.json`: the person's servers, and each known project's own."""
    taken = servers(parsed)
    for path, entry in taken.wants(parsed.get("projects"), dict).items():
        if not isinstance(entry, dict):
            taken.odd = True
            continue
        one = servers(entry)
        one.servers_off = {name for name in one.wants(entry.get("disabledMcpjsonServers"), list) if isinstance(name, str)}
        one.own_off = {name for name in one.wants(entry.get("disabledMcpServers"), list) if isinstance(name, str)}
        taken.projects[path] = one
    return taken


def _listed(value, known):
    """A value that is on a fixed list, else that it is not shown."""
    return value if isinstance(value, str) and value in known else VALUE_HIDDEN


def codex(parsed):
    """Codex's `config.toml`."""
    taken = Taken()
    _servers(taken, parsed.get("mcp_servers"))
    if "sandbox_mode" in parsed:
        taken.settings.append(("sandbox", _listed(parsed["sandbox_mode"], CODEX_SANDBOX)))
    if "approval_policy" in parsed:
        policy = parsed["approval_policy"]
        taken.settings.append(("asks for approval", "granular" if isinstance(policy, dict) else _listed(policy, CODEX_APPROVAL)))
    if "default_permissions" in parsed:
        taken.settings.append(("permission profile", "set"))
    if "cli_auth_credentials_store" in parsed:
        taken.settings.append(("keeps its sign-in in", _listed(parsed["cli_auth_credentials_store"], ("file", "keyring", "auto"))))
    if any(parsed.get(key) for key in ("openai_base_url", "chatgpt_base_url", "model_provider")):
        taken.routes.append("another web address or provider for the model")
    _hooks(taken, parsed.get("hooks"))
    taken.plugins = [name for name, entry in taken.wants(parsed.get("plugins"), dict).items()
                     if not (isinstance(entry, dict) and entry.get("enabled") is False)]
    return taken


def grok(parsed):
    """Grok Build's `config.toml`."""
    taken = Taken()
    _servers(taken, parsed.get("mcp_servers"))
    screen, permission = taken.wants(parsed.get("ui"), dict), taken.wants(parsed.get("permission"), dict)
    if "permission_mode" in screen:
        taken.settings.append(("permission mode", _listed(screen["permission_mode"], GROK_MODES)))
    for key in ("allow", "deny"):
        count = len(taken.wants(permission.get(key), list))
        if count:
            taken.settings.append(("%s rules" % key, str(count)))
    box = taken.wants(parsed.get("sandbox"), dict)
    if "profile" in box:
        taken.settings.append(("sandbox", _listed(box["profile"], GROK_PROFILES)))
    enabled = taken.wants(parsed.get("plugins"), dict).get("enabled")
    taken.plugins = [name for name in taken.wants(enabled, list) if isinstance(name, str)]
    return taken


def grok_desktop(parsed):
    """Grok Build's desktop permission and sandbox files."""
    taken = Taken()
    for key, words in (("terminalAllowlist", "commands allowed"), ("mcpAllowlist", "MCP tools allowed")):
        count = len(taken.wants(parsed.get(key), list))
        if count:
            taken.settings.append((words, str(count)))
    if "readBoundary" in parsed:
        taken.settings.append(("limits what it reads", "set"))
    return taken


READERS = {
    "claude": (parse_json, claude), "servers": (parse_json, servers), "account": (parse_json, account),
    "codex": (parse_toml, codex), "grok": (parse_toml, grok), "grok_desktop": (parse_json, grok_desktop),
}


def take(kind, data):
    """What a file of this kind sets, or `Unread`."""
    parse, reader = READERS[kind]
    return reader(parse(data))
