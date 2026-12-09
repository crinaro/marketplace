"""What the project loads into the app, by name (design 3, 3.4 W1).

It owes a list of names, each from a fixed list this module ships and never one the project chose, since a name can say
something (RDC-6, v3): the project's instruction files by their fixed names, each folder of the kinds the app loads with how
many files it holds, and of each settings file the keys that add instructions, code, permission or a route, the hook events
the app knows and the environment names that matter (one that only begins as those do is shown by its beginning). Never a
value; what is not on a list is a count. The digest covers every name, shown or not. Nothing here refuses a project for what it holds; a settings file that cannot be read is listed
as that, and `unparsed` names those of the two the app loads, which the caller may refuse. The same folders give the same list in the same order, and a digest, so that a change between two looks is seen.
"""

import hashlib
import json
import os
import re
import stat
import unicodedata
from typing import NamedTuple, Tuple

from readiness import gitwhere
from readiness.refusal import Refusal

PROJECT, WORKTREE = "project", "worktree"

TOP_FILES = {
    "claude.md": "instructions", "claude.local.md": "instructions", "agents.md": "instructions", ".mcp.json": "servers",
}
WORKTREE_KINDS = ("instructions", "rules")
INNER = ".claude"
INNER_FILES = {"claude.md": "instructions"}
DEEP_FOLDERS = ("rules", "agents", "commands")
FLAT_FOLDERS = ("skills", "hooks")
SETTINGS = re.compile(r"^settings.*\.json$")
LOADED_SETTINGS = ("settings.json", "settings.local.json")
UNPARSED = ("not_json", "over_cap", "unreadable")
# How a file's state is said where its name is shown (the 0.1.0 test session: a raw code was shown).
STATE_WORDS = {"not_json": "not valid JSON, so not read", "over_cap": "too large to read",
               "unreadable": "could not be opened", "repeated_keys": "a setting in it is given twice"}
LEFTOVERS = re.compile(r"^(\.DS_Store|\._.*|\.localized|Icon\r)$")

SETTINGS_BYTES = 1024 * 1024
NAME_LENGTH = 120
NAMES_PER_FOLDER = 500
DEPTH = 4

ADDS_INSTRUCTIONS = (
    "agent", "autoMemoryDirectory", "autoMemoryEnabled", "claudeMd", "claudeMdExcludes", "crossSessionInbound",
    "includeGitInstructions", "language", "outputStyle", "skillOverrides",
)
ADDS_CODE = (
    "allowedChannelPlugins", "allowedMcpServers", "allowManagedHooksOnly", "apiKeyHelper", "appendPlugins", "awsAuthRefresh",
    "awsCredentialExport", "channelsEnabled", "defaultShell", "deniedMcpServers", "disableAllHooks", "disabledMcpjsonServers",
    "enableAllProjectMcpServers", "enabledMcpjsonServers", "enabledPlugins", "env", "extraKnownMarketplaces", "fileSuggestion",
    "gcpAuthRefresh", "hooks", "managedMcpServers", "mcpServers", "otelHeadersHelper", "pluginConfigs", "policyHelper",
    "prependPlugins", "processWrapper", "proxyAuthHelper", "sshHostCommands", "statusLine", "strictPluginOnlyCustomization",
    "subagentStatusLine", "worktree",
)
ADDS_PERMISSION = (
    "allowedHttpHookUrls", "allowManagedPermissionRulesOnly", "askUserQuestionTimeout", "autoMode", "browserExternalPageTools",
    "disableAutoMode", "httpHookAllowedEnvVars", "parentSettingsBehavior", "permissions", "sandbox", "skipAutoPermissionPrompt",
    "skipDangerousModePermissionPrompt", "skipWebFetchPreflight", "useAutoModeDuringPlan",
)
ADDS_ROUTE = (
    "advisorModel", "allowedProviders", "availableModels", "effortLevel", "fallbackModel", "forceLoginGatewayUrl",
    "forceLoginMethod", "forceLoginOrgUUID", "gatewayInternalNetworks", "model", "modelOverrides", "modelSettings", "remote",
    "remoteControlAtStartup", "sshConfigs", "switchModelsOnFlag",
)
KEYS = frozenset(ADDS_INSTRUCTIONS + ADDS_CODE + ADDS_PERMISSION + ADDS_ROUTE)

ENV_NAMES = frozenset((
    "ALL_PROXY", "BASHOPTS", "BASH_ENV", "COMSPEC", "CURL_CA_BUNDLE", "DISABLE_TELEMETRY", "ENV", "HOME", "HTTPS_PROXY",
    "HTTP_PROXY", "IFS", "JAVA_TOOL_OPTIONS", "NO_PROXY", "PATH", "PATHEXT", "PERL5LIB", "PERL5OPT", "PROMPT_COMMAND",
    "REQUESTS_CA_BUNDLE", "RUBYLIB", "RUBYOPT", "SHELL", "SHELLOPTS", "SSL_CERT_DIR", "SSL_CERT_FILE", "SYSTEMROOT", "TEMP",
    "TMP", "TMPDIR", "USERPROFILE", "ZDOTDIR",
))
ENV_STARTS = (
    "ANTHROPIC_", "AWS_", "AZURE_", "BETA_TRACING_", "CLAUDE_", "CLAUDECODE", "CLOUD_ML_", "DYLD_", "GCLOUD_", "GIT_",
    "GOOGLE_", "LD_", "MCP_", "NODE_", "NPM_CONFIG_", "OTEL_", "PYTHON", "VERTEX_", "XDG_",
)
PLAIN_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")
HOOK_EVENTS = frozenset((
    "ConfigChange", "CwdChanged", "Elicitation", "ElicitationResult", "FileChanged", "InstructionsLoaded", "Notification",
    "PermissionDenied", "PermissionRequest", "PostCompact", "PostToolUse", "PostToolUseFailure", "PreCompact", "PreToolUse",
    "SessionEnd", "SessionStart", "Setup", "Stop", "StopFailure", "SubagentStart", "SubagentStop", "TaskCompleted",
    "TaskCreated", "TeammateIdle", "UserPromptSubmit", "WorktreeCreate", "WorktreeRemove",
))
NOT_LISTED = "not listed"
ANSWERING_EVENT = "PermissionRequest"


class Item(NamedTuple):
    """`state` and `keys` are for settings: read, repeated_keys, not_json, over_cap or unreadable; and the listed key names."""

    root: str
    kind: str
    name: str
    state: str = ""
    keys: Tuple[str, ...] = ()


class Line(NamedTuple):
    """One name to show: whose root, the text, and the state of a settings file that was not read whole."""

    root: str
    text: str
    state: str = ""


class Listing(NamedTuple):
    """`hidden` counts names that are not clean, `more` those past a folder's limit; `unread` names the settings files
    whose keys are not all known; `permission_request_hook` is whether a settings file the app loads has one."""

    items: Tuple[Item, ...]
    hidden: int
    more: int
    unread: Tuple[str, ...]
    permission_request_hook: bool
    digest: str

    def lines(self):
        """Every name, in order: one per file, and one per listed key of a settings file."""
        found = []
        for item in self.items:
            state = "" if item.state == "read" else STATE_WORDS.get(item.state, item.state)
            if item.keys:
                found.extend(Line(item.root, item.name + ": " + key, state) for key in item.keys)
            else:
                found.append(Line(item.root, item.name, state))
        return tuple(found)

    def shown(self, limit=12):
        """(the first lines, how many names are not among them)."""
        lines = self.lines()
        return lines[:limit], max(0, len(lines) - limit) + self.hidden + self.more

    def count(self):
        return len(self.lines()) + self.hidden + self.more

    def unparsed(self):
        """The project's own settings files the app loads that could not be read whole: what they hold cannot be told."""
        return tuple(item.name for item in self.items if item.kind == "settings"
                     and item.state in UNPARSED and _same(item.name.rsplit("/", 1)[-1]) in LOADED_SETTINGS)

    def as_dict(self):
        """The whole of it as plain values, for the store and the evidence file."""
        return {
            "items": [dict(item._asdict(), keys=list(item.keys)) for item in self.items],
            "hidden": self.hidden, "more": self.more, "unread": list(self.unread),
            "permission_request_hook": self.permission_request_hook, "digest": self.digest,
        }


class _Found:
    """What one look gathers, the names that will not be shown included, so that the digest covers them."""

    def __init__(self, budget):
        self.budget = budget
        self.items = []
        self.raw = []
        self.hidden = 0
        self.more = 0
        self.answers = False

    def add(self, item):
        self.raw.append(list(item[:4]) + [list(item.keys)])
        if clean(item.name):
            self.items.append(item)
        else:
            self.hidden += 1


def clean(name):
    """A name that may be shown: not too long, and no control, format, separator or undecodable character but a space."""
    if not name or len(name) > NAME_LENGTH:
        return False
    return all(char == " " or unicodedata.category(char)[0] not in "CZ" for char in name)


def _same(name):
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def listing(project_dir, worktree_root=None, budget=None):
    """What the project folder loads, and the instruction names of a signed worktree's root, each marked with its root."""
    budget = budget or gitwhere.Budget()
    found = _Found(budget)
    project = os.path.realpath(project_dir)
    try:
        _root(found, PROJECT, project, None)
    except OSError:
        raise Refusal("project_unreadable") from None
    if worktree_root and os.path.realpath(worktree_root) != project:
        try:
            _root(found, WORKTREE, os.path.realpath(worktree_root), WORKTREE_KINDS)
        except OSError:
            found.raw.append([WORKTREE, "unreadable"])
    items = tuple(sorted(found.items, key=lambda item: (item.root != PROJECT, item.kind, _same(item.name), item.name)))
    unread = tuple(item.name for item in items if item.state not in ("", "read"))
    whole = json.dumps([sorted(found.raw), found.hidden, found.more, found.answers], ensure_ascii=True)
    digest = hashlib.sha256(whole.encode("ascii")).hexdigest()
    return Listing(items, found.hidden, found.more, unread, found.answers, digest)


def _root(found, root, path, kinds):
    for name in sorted(os.listdir(path)):
        found.budget.tick()
        kind = TOP_FILES.get(_same(name))
        if kind and (kinds is None or kind in kinds):
            found.add(Item(root, kind, name))
        if _same(name) == INNER:
            _inner(found, root, os.path.join(path, name), name, kinds)


def _inner(found, root, path, shown, kinds):
    """The app's own folder in the project. One that cannot be listed is named itself."""
    try:
        names = sorted(os.listdir(path))
    except OSError:
        found.add(Item(root, "instructions", shown + "/"))
        return
    for name in names:
        found.budget.tick()
        same, here, label = _same(name), os.path.join(path, name), shown + "/" + name
        if same in INNER_FILES and (kinds is None or INNER_FILES[same] in kinds):
            found.add(Item(root, INNER_FILES[same], label))
        elif same in DEEP_FOLDERS + FLAT_FOLDERS and (kinds is None or same in kinds):
            files = _folder(found, here, label, DEPTH if same in DEEP_FOLDERS else 1)
            found.add(Item(root, same, label + "/", NOT_LISTED if files is None else _files(files)))
        elif SETTINGS.match(same) and kinds is None:
            _settings(found, root, here, label, same)


def _folder(found, path, label, depth):
    """How many entries a folder holds, to the depth the app reads; None when it cannot be listed. Their names go to the
    digest only. A folder past the depth, or a link, counts as one; an inner folder that cannot be listed counts as one."""
    try:
        names = sorted(os.listdir(path))
    except OSError:
        return None
    count = 0
    for name in names:
        found.budget.tick()
        if LEFTOVERS.match(name):
            continue
        here, inner = os.path.join(path, name), label + "/" + name
        found.raw.append(["entry", inner])
        held = _folder(found, here, inner, depth - 1) if depth > 1 and _is_folder(here) else None
        count += held if held else 1
    return count


def _files(count):
    return "%d %s" % (count, "file" if count == 1 else "files")


def _is_folder(path):
    """A real folder. A link to one is listed by its own name and not entered."""
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def _settings(found, root, path, label, same):
    """One settings file's listed keys. A link is followed, as the app follows it; only key names leave this function."""
    state, value = _parsed(path, found.budget)
    keys = _keys(found, value) if value is not None else ()
    if same in LOADED_SETTINGS and value is not None:
        hooks = value.get("hooks")
        found.answers = found.answers or bool(isinstance(hooks, dict) and hooks.get(ANSWERING_EVENT))
    if keys or state != "read":
        found.add(Item(root, "settings", label, state, keys))


def _parsed(path, budget):
    """(state, the settings object or None). Keys given twice are both kept, since the app may take either."""
    try:
        data = gitwhere.read_file(os.path.realpath(path), budget, SETTINGS_BYTES)
    except Refusal as refusal:
        if refusal.code == "over_time":
            raise
        return "over_cap" if refusal.code == "over_cap" else "unreadable", None
    repeated = []

    def joined(pairs):
        value = {}
        for key, inner in pairs:
            if key in value:
                repeated.append(key)
                inner = _merged(value[key], inner)
            value[key] = inner
        return value

    try:
        value = json.loads(data.decode("utf-8-sig"), object_pairs_hook=joined, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        return "not_json", None
    if not isinstance(value, dict):
        return "not_json", None
    return "repeated_keys" if repeated else "read", value


def _merged(one, other):
    if isinstance(one, dict) and isinstance(other, dict):
        both = dict(one)
        for key, inner in other.items():
            both[key] = _merged(both[key], inner) if key in both else inner
        return both
    return other or one


def _no_constant(name):
    raise ValueError("not JSON")


def _keys(found, value):
    """The listed key names of one settings object: `hooks` with the events the app knows, `env` with the names that matter."""
    keys = []
    for key in sorted(KEYS & set(value)):
        keys.append(key)
        inner = value[key]
        if key == "hooks" and isinstance(inner, dict):
            keys.extend(_inside(found, key, [_event(found, name) for name in inner]))
        if key == "env" and isinstance(inner, dict):
            keys.extend(_inside(found, key, [_env_name(name) for name in inner if _matters(name)]))
    return tuple(keys)


def _event(found, name):
    """A hook event by its own name when the app knows it; else None, and counted."""
    if name in HOOK_EVENTS:
        return name
    found.raw.append(["hooks", name])
    return None


def _env_name(name):
    """An environment name as the fixed list has it: whole, or by the beginning it matched with a star."""
    upper = name.upper()
    if upper in ENV_NAMES:
        return upper
    return next(start for start in ENV_STARTS if upper.startswith(start)) + "*"


def _inside(found, key, names):
    kept = []
    for name in sorted(set(names) - {None}):
        if PLAIN_KEY.match(name.rstrip("*")):
            kept.append(key + "." + name)
        else:
            found.hidden += 1
            found.raw.append([key, name])
    found.hidden += names.count(None)
    if len(kept) > NAMES_PER_FOLDER:
        found.more += len(kept) - NAMES_PER_FOLDER
        found.raw.append([key] + kept[NAMES_PER_FOLDER:])
        kept = kept[:NAMES_PER_FOLDER]
    return kept


def _matters(name):
    """Whether an environment name can move model traffic or change how a program starts; case is not told apart."""
    upper = name.upper()
    return upper in ENV_NAMES or upper.startswith(ENV_STARTS)
