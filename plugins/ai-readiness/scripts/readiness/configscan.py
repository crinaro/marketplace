"""Counts of how an AI host is set up on this computer, from a fixed list of files (claude-setup design §1, §3).

The caller passes the table: each file's ID, its root (`home` or `project`), its parts below that root, its scope, its cap
and what is taken from it. Each file is opened through `walk.Walk.open_regular` (no link at any step, a regular file with
one link, checked again after the read), its nesting measured before it is parsed, parsed, and reduced at once to counts;
the parsed object goes out of scope before the next file. Nothing is listed and nothing is written. What `scan` returns under
`files` and `items` holds only strings from the enumerations below and integers: never a name, a path, a host or a value.
Apart from them, `names` holds, for each item, the names its entries are known by in their own file: a server's key, a
plugin's key, a hook's event and matcher (owner, 2026-12-05: report what was found by its own name). A name is shown as
`shown_name` makes it; never a value, a path or a host. The caller keeps `names` out of anything that leaves the computer.
"""

import hashlib
import json
import re
import unicodedata
from collections import namedtuple

from readiness import cleantext, detect, walk
from readiness.refusal import Refusal

FileSpec = namedtuple("FileSpec", "file root parts scope cap take")

SCOPES = ("user", "project", "local")
PRECEDENCE = ("local", "project", "user")
KINDS = ("settings_sources", "mcp_servers", "plugins", "hooks", "model_routes", "permissions")
TRANSPORTS = ("program", "remote", "none")
TAKES = ("settings", "servers", "account_servers", "account_project_servers")
RESULTS = (
    "read", "read_partly", "absent", "no_project_entry", "not_read_moved", "not_read_home", "read_root_elsewhere",
    "absent_root_elsewhere",
    "not_read_large", "not_read_deep", "not_read_changing", "not_read_format", "not_read_link", "not_read_kind",
    "not_read_error",
)
REFUSALS = {
    "missing": "absent", "symlink": "not_read_link", "hard_link": "not_read_link", "outside": "not_read_link",
    "not_regular": "not_read_kind", "not_a_folder": "not_read_kind", "identity_unknown": "not_read_kind",
    "over_cap": "not_read_large", "moved_while_reading": "not_read_changing",
}
DEPTH = 64
# A name as the report shows it: at most this many characters, then an ellipsis.
NAME_LIMIT = 60
# What stands for a name that looks like a secret or holds nothing that can be shown.
NOT_SHOWN = "(a name not shown)"
# What a name may hold that is not a name, each shown as its kind (review A, 2026-12-08, finding 4; the 0.1.0 re-test,
# finding B): a URL (its query included), or a host given with a path, a port or `www.`; an email address, to a domain,
# `localhost` or an IP address; and a path that is absolute, a home folder's (`~/`, `~user/`), a network share's (`\\host\`),
# or one a variable names (`$HOME/`, `${HOME}/`, `%USERPROFILE%\`). In this order, so a URL's `user@host` is a URL and an
# email's domain is not a host. They are matched on the NFKC fold, so a fullwidth `＠` or `．` is the character it imitates.
_HOST = r"(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}"
_IP = r"\d{1,3}(?:\.\d{1,3}){3}"
# An email's domain, of any script and with underscores (AI-SDLC read 397, low 3: an umlaut or an underscore in it).
_MAIL_DOMAIN = r"(?:[\w-]+\.)+[^\W\d_]{2,}"
REPLACED = (
    (re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://\S*"), "a URL"),
    (re.compile(r"[^\s@<>()\[\],;:\"']+@(?:%s|localhost\b|%s)" % (_MAIL_DOMAIN, _IP)), "an email address"),
    (re.compile(r"(?<![\w.@-])(?:www\.%s\S*|(?:%s|%s)(?::\d{1,5}\b|/)\S*)" % (_HOST, _HOST, _IP)), "a URL"),
    (re.compile(r"(?<![\w~.<$%])(?:~[\w.-]*[\\/]|[A-Za-z]:[\\/]|\\\\[^\s\\]+\\|/|\$\{?[A-Za-z_]\w*\}?[\\/]|%[A-Za-z_]\w*%[\\/])"
                r"[^\s,;()]+"), "a path"),
)
# Said after a name whose letters come from more than one script, such as Latin and Cyrillic (the re-test, finding C): a
# look-alike of another name reads as that name. Han, kana and Hangul count as one script, as they are written together.
MIXED = " (mixed scripts)"
_ONE_SCRIPT = {"HIRAGANA": "CJK", "KATAKANA": "CJK", "HANGUL": "CJK", "KATAKANA-HIRAGANA": "CJK"}
# The permission modes that let Claude do more without asking, by the scope they take effect from: `auto` and
# `bypassPermissions` have no effect from project or local settings (the vendor's permissions page). `default`, `manual`,
# `plan` and `dontAsk`, and any word not listed, are not counted.
WIDER_MODES = {"user": ("acceptEdits", "auto", "bypassPermissions"), "project": ("acceptEdits",), "local": ("acceptEdits",)}
# The vendor's environment-variable page as AI-SDLC's security read 389 fetched it on 2026-12-06 (finding 6): every base
# address and proxy, and every provider switch, it lists. New names arrive by calendar; the release re-reads the page
# (2026-12-08: the same names; `https_proxy` is ours, the page lists the upper-case form).
ROUTE_VARIABLES = ("ANTHROPIC_BASE_URL", "ANTHROPIC_AWS_BASE_URL", "ANTHROPIC_BEDROCK_BASE_URL",
                   "ANTHROPIC_BEDROCK_MANTLE_BASE_URL", "ANTHROPIC_FOUNDRY_BASE_URL", "ANTHROPIC_GOOGLE_CLOUD_BASE_URL",
                   "ANTHROPIC_VERTEX_BASE_URL", "HTTP_PROXY", "HTTPS_PROXY", "https_proxy")
PROVIDER_SWITCHES = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
                     "CLAUDE_CODE_USE_ANTHROPIC_AWS", "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD", "CLAUDE_CODE_USE_MANTLE")
SWITCHED_ON = ("1", "true", "yes", "on")
# One pass, linear in the file's size whatever it holds (AI-SDLC security read 389, finding 1): an escape, a quote or a bracket.
_TOKEN = re.compile(rb'\\.|["\[\]{}]', re.DOTALL)


class _Unreadable(Exception):
    """A file that gives no counts, with its result code."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def nesting(data):
    """How deep a JSON text's brackets nest, counted in one pass before parsing, outside its strings."""
    deepest = level = 0
    inside = False
    for found in _TOKEN.finditer(data):
        token = found.group()
        if inside:
            inside = token != b'"'
        elif token == b'"':
            inside = True
        elif token in (b"[", b"{"):
            level += 1
            deepest = max(deepest, level)
        elif token in (b"]", b"}"):
            level -= 1
    return deepest


def _refuse_constant(name):
    raise ValueError(name)


def _parse(data):
    """A file's object. Text that is not UTF-8 is `not_read_format` before its brackets are counted (a binary file is not
    a deep one), and so is `NaN`, `Infinity` or `-Infinity`, which the host's own JSON parser refuses (the 0.1.0 re-test,
    finding E)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise _Unreadable("not_read_format") from None
    if nesting(data) > DEPTH:
        raise _Unreadable("not_read_deep")
    try:
        parsed = json.loads(text, parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        raise _Unreadable("not_read_format") from None
    if not isinstance(parsed, dict):
        raise _Unreadable("not_read_format")
    return parsed


def _same(one, other):
    return (one.st_size, one.st_mtime_ns, one.st_ino, one.st_dev) == (other.st_size, other.st_mtime_ns, other.st_ino,
                                                                      other.st_dev)


def _read(one_walk, spec):
    """The parsed file. One that changed while it was read is read once more; one that is the same both times and does not
    parse is `not_read_format`, and one that changes twice `not_read_changing`."""
    for attempt in (1, 2):
        try:
            copy = one_walk.open_regular(spec.parts, spec.cap)
            after = one_walk.status(spec.parts)
        except Refusal as refusal:
            code = REFUSALS.get(refusal.code, "not_read_error")
            if code == "not_read_changing" and attempt == 1:
                continue
            raise _Unreadable(code) from None
        if not _same(after, copy.status):
            if attempt == 1:
                continue
            raise _Unreadable("not_read_changing")
        return _parse(copy.data)
    raise _Unreadable("not_read_changing")


def _permissions(permissions, scope):
    """The wider permission mode and the saved allow rules a `permissions` object sets, counted; None when it is not an
    object or its `allow` is not a list."""
    if not isinstance(permissions, dict) or not isinstance(permissions.get("allow", []), list):
        return None
    return int(permissions.get("defaultMode") in WIDER_MODES[scope]) + len(permissions.get("allow", []))


def shown_name(name):
    """A name as it may be shown: `NOT_SHOWN` where the secret detector hits the whole name as written (NFC) or as folded
    (NFKC), before anything is cut or replaced (the detector reads through zero-width and control characters itself); else
    the NFKC fold, with each URL, host, email address and path as its kind (`REPLACED`), each refused character as `?`, cut
    to `NAME_LIMIT`, and `MIXED` after it where its letters come from more than one script; `NOT_SHOWN` for one that holds
    nothing to show or that the detector hits after all that. What it returns, it returns unchanged: the steps are repeated
    until they change nothing (a cut can leave a new path's start), and a name that does not settle is not shown."""
    raw = unicodedata.normalize("NFC", str(name))
    folded = unicodedata.normalize("NFKC", raw)
    if detect.scan(raw) or detect.scan(folded):
        return NOT_SHOWN
    mixed = folded.endswith(MIXED) and _scripts(folded[:-len(MIXED)]) > 1  # a name this returned, given again
    if mixed:
        folded = folded[:-len(MIXED)]
    # Only the first `4 × NAME_LIMIT` characters can reach what is shown: the steps after the check run on them alone, so
    # a name of a megabyte costs what one of 240 characters does (AI-SDLC security read 394, finding 1: they were
    # quadratic in the name's length).
    text = folded[:4 * NAME_LIMIT]
    for _ in range(4):
        shown = _shown_once(text)
        if shown == text:
            if not text.strip("?") or detect.scan(text):
                return NOT_SHOWN
            return text + MIXED if _scripts(text) > 1 else text
        text = shown
    return NOT_SHOWN


def _scripts(text):
    """How many scripts the letters of a text are written in, by the first word of each letter's Unicode name."""
    found = set()
    for character in text:
        if character.isalpha():
            script = unicodedata.name(character, "UNKNOWN").split(" ")[0]
            found.add(_ONE_SCRIPT.get(script, script))
    return len(found)


def _shown_once(text):
    """One pass of `shown_name`'s steps after the first check: NFKC, refused characters, kinds, the cut."""
    text = cleantext.BAD_CHARACTER.sub("?", unicodedata.normalize("NFKC", text))
    for pattern, kind in REPLACED:
        text = pattern.sub(kind, text)
    text = text.strip()
    limit = NAME_LIMIT - (len(MIXED) if _scripts(text) > 1 else 0)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "\u2026"


def _hooks(hooks):
    """`(count, names)` of the hook handlers a `hooks` object holds, every event, each named by its event and matcher;
    `(None, [])` when its shape is wrong anywhere."""
    if not isinstance(hooks, dict):
        return None, []
    count, names = 0, []
    for event, matchers in hooks.items():
        if not isinstance(matchers, list):
            return None, []
        for matcher in matchers:
            handlers = matcher.get("hooks") if isinstance(matcher, dict) else None
            if not isinstance(handlers, list):
                return None, []
            count += len(handlers)
            pattern = matcher.get("matcher")
            label = "%s: %s" % (event, pattern) if isinstance(pattern, str) and pattern else str(event)
            names += [label] * len(handlers)
    return count, names


def _routes(parsed):
    """The model-route settings: a key helper, a base address or proxy, and a provider switch that is on."""
    variables = parsed.get("env", {})
    if not isinstance(variables, dict):
        return None
    helper = parsed.get("apiKeyHelper")
    count = int(isinstance(helper, str) and helper != "")
    count += sum(1 for name in ROUTE_VARIABLES if isinstance(variables.get(name), str) and variables[name] != "")
    count += sum(1 for name in PROVIDER_SWITCHES
                 if isinstance(variables.get(name), str) and variables[name].strip().lower() in SWITCHED_ON)
    return count


def _count_settings(parsed, scope):
    """`({kind: count}, odd, {kind: names})`: what a settings file sets, counted; `odd` when a value has the wrong type;
    the names of its plugins turned on and of its hooks."""
    plugins = parsed.get("enabledPlugins", {})
    on = sorted(name for name, value in plugins.items() if value is True) if isinstance(plugins, dict) else None
    hooks, hook_names = _hooks(parsed.get("hooks", {}))
    counts = {
        "settings_sources": 1, "permissions": _permissions(parsed.get("permissions", {}), scope),
        "hooks": hooks, "model_routes": _routes(parsed), "plugins": None if on is None else len(on),
    }
    odd = any(count is None for count in counts.values())
    return {kind: count or 0 for kind, count in counts.items()}, odd, {"plugins": on or [], "hooks": hook_names}


def _servers(found):
    """`({name: transport}, odd)` of an `mcpServers` value: absent is none; not an object is `not_read_format`; an entry
    that is not an object is no server, and makes the file `read_partly` (the 0.1.0 re-test, finding E)."""
    if found is None:
        return {}, False
    if not isinstance(found, dict):
        raise _Unreadable("not_read_format")
    servers = {name: "remote" if isinstance(config.get("url"), str) and "command" not in config else "program"
               for name, config in found.items() if isinstance(config, dict)}
    return servers, len(servers) < len(found)


def _project_entry(parsed, project_keys):
    """This project's entry in the account file, by the first key that matches; None when none does."""
    projects = parsed.get("projects")
    if not isinstance(projects, dict):
        return None
    for key in project_keys:
        if key in projects:
            if not isinstance(projects[key], dict):
                raise _Unreadable("not_read_format")
            return projects[key]
    return None


def _take(spec, parsed, project_keys):
    """`(result, ({kind: count}, {kind: names}) or None, {name: transport} or None)` of one parsed file."""
    if spec.take == "settings":
        counts, odd, names = _count_settings(parsed, spec.scope)
        return ("read_partly" if odd else "read"), (counts, names), None
    if spec.take == "account_project_servers":
        entry = _project_entry(parsed, project_keys)
        if entry is None:
            return "no_project_entry", None, None
        found = entry.get("mcpServers")
    else:
        found = parsed.get("mcpServers")
    servers, odd = _servers(found)
    return ("read_partly" if odd else "read"), None, servers


def _items(settings, servers):
    """`(items, names)`: the items, ordered by scope (widest first) and then kind; MCP servers counted once under the scope
    in force, each item saying how many of them are also set in each other scope; and for each item, its entries' names as
    `shown_name` makes them, sorted (none for a kind whose entries have no name of their own)."""
    totals = {}
    for scope, (counts, named) in settings:
        for kind, count in counts.items():
            if count:
                key = (kind, scope, "none")
                entry = totals.setdefault(key, [0, {}, []])
                entry[0] += count
                entry[2] += named.get(kind, [])
    names = {}
    for scope, found in servers:
        for name, transport in found.items():
            names.setdefault(name, {})[scope] = transport
    for name, scopes in names.items():
        in_force = next(scope for scope in PRECEDENCE if scope in scopes)
        entry = totals.setdefault(("mcp_servers", in_force, scopes[in_force]), [0, {}, []])
        entry[0] += 1
        entry[2].append(name)
        for other in scopes:
            if other != in_force:
                entry[1][other] = entry[1].get(other, 0) + 1
    order = {kind: number for number, kind in enumerate(KINDS)}
    keys = sorted(totals, key=lambda key: (SCOPES.index(key[1]), order[key[0]], TRANSPORTS.index(key[2])))
    items = [dict(kind=key[0], scope=key[1], transport=key[2], count=totals[key][0],
                  also_in=[dict(scope=other, count=totals[key][1][other]) for other in SCOPES if other in totals[key][1]])
             for key in keys]
    return items, [sorted(shown_name(name) for name in totals[key][2]) for key in keys]


def scan(table, home, project, project_keys, moved, disk=None, system=None, elsewhere=()):
    """`{"files": [...], "items": [...], "names": [...]}` for the table, `names` one list for each item. `home` may be None; `moved` is whether the host's configuration
    folder was moved, so nothing under home is read; `elsewhere` names the files the host keeps chiefly somewhere this reader
    does not look: each is still read where the table puts it, since the host reads it there too, and its result says that
    the other copy was not (`read_root_elsewhere`, `absent_root_elsewhere`)."""
    walks = {}
    if home is not None:
        walks["home"] = walk.Walk((disk or walk.Disk()).realpath(home), system=system, disk=disk)
    walks["project"] = walk.Walk(project, system=system, disk=disk)
    files, settings, servers = [], [], []
    for spec in table:
        if spec.root == "home" and moved:
            result, counts, found = "not_read_moved", None, None
        elif spec.root not in walks:
            result, counts, found = "not_read_home", None, None
        else:
            try:
                result, counts, found = _take(spec, _read(walks[spec.root], spec), project_keys)
            except _Unreadable as unreadable:
                result, counts, found = unreadable.code, None, None
            except Exception:
                result, counts, found = "not_read_error", None, None
        if spec.file in elsewhere:
            result = {"read": "read_root_elsewhere", "absent": "absent_root_elsewhere"}.get(result, result)
        files.append(dict(file=spec.file, result=result))
        if counts:
            settings.append((spec.scope, counts))
        if found:
            servers.append((spec.scope, found))
    items, names = _items(settings, servers)
    return dict(files=files, items=items, names=names)


def digest(result):
    """The digest a confirmation is held to, of what it is given: the caller gives `counted(result)`, so the names are not
    in it."""
    return hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def counted(result):
    """The part of a result that may be shown to the model: its files and items, never its names."""
    return {"files": result["files"], "items": result["items"]}


FIELDS = ("files", "items", "file", "result", "kind", "scope", "transport", "count", "also_in")


def enumerated(result, file_ids):
    """The strings in a result that no enumeration holds; empty for a result `scan` made."""
    allowed = set(SCOPES + KINDS + TRANSPORTS + RESULTS) | set(file_ids)
    bad, stack = [], [result]
    while stack:
        found = stack.pop()
        if isinstance(found, dict):
            stack.extend(found.values())
            bad.extend(key for key in found if key not in FIELDS)
        elif isinstance(found, list):
            stack.extend(found)
        elif isinstance(found, bool) or not isinstance(found, (str, int)):
            bad.append(type(found).__name__)
        elif isinstance(found, str) and found not in allowed:
            bad.append(found)
    return bad
