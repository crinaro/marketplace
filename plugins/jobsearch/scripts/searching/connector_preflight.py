"""connector_preflight: which server is a board's connector, may a scheduled run call it without a prompt, and what a run prints when it cannot
(jobsearch 0.96.0; dev 784, docs/design-jobsearch-0.96.0.md 1.1, 2G.4, 2G.6). Decisions only: the caller (`connector_sweep.py`) reads the session's
tool names, the settings and the binding, and writes the binding.

A claude.ai connector's tools are named `mcp__<server>__<tool>` and the server is named differently per surface: a per-account UUID on a desktop session
(S1) and a scheduled task (S2), `claude_ai_<Name>` on a terminal session with a claude.ai login (S3a). No static allow-list can name a UUID, and a
tool's description is never read, so the server is resolved by what it HOLDS:

    1  candidates are the CONNECTOR-SHAPED servers (a UUID, or a `claude_ai_` name) holding the entry's search tool; `mcp__ccd_*` and every other
       family never are
    2  S3a: a candidate named `claude_ai_<Name>` whose <Name>, case folded with `_` and `-` removed, equals a `server_hints` value is the server
    3  S1, S2: the profile's BINDING (`<profile>/.jobsearch/connectors/<entry>.json`, modelled on mail's `server.json`) is the server while it still
       holds every tool of the entry
    4  else the candidates whose held tools FIT: every tool the entry names, and, for an entry with no `details` tool, none of another entry's `details`
       tool (Indeed's `get_job_details` marks Indeed's server). Exactly one fits: it is the server and is bound (a binding whose server has gone is
       rebound and prints SERVER NAME CHANGED). Several fit: `connector-ambiguous`, once, until `connector_sweep.py bind` names one
    5  none: `connector-absent`, or `connector-elsewhere` when the session shows a documented marker of one that never receives claude.ai connectors

THE GRANT CHECK (S2) is mail's, through `_grants`: for the tool the sweep calls, an allow rule `mcp__<server>`, `mcp__<server>__*` or
`mcp__<server>__<tool>` in the managed, local, project or user settings. A deny or ask rule, no allow rule, or a settings file that exists and cannot
be read is `grant-needed`, naming the rule to add or to remove, because a prompt in an unattended run is a stall. `covered` means "no gap found in the
settings read", never "will not prompt": the CLI's `--allowedTools` and `--permission-mode` are invisible here (NOT CLAIMED, as mail's M2).

THE CODES are `journal.REASONS` values (`CODES`), each with its words and remedy (`REMEDY`), which the run summary prints beside the channel id.
`connector-unreachable` is the agent's, never this module's. Pure: no file is read or written. Python 3.9+, standard library and `_grants` only."""

import re

import _grants

CODES = ("connector-absent", "connector-elsewhere", "connector-ambiguous", "grant-needed", "connector-unreachable")
REMEDY = {
    "connector-absent": ("connector absent", "connect its connector at claude.ai/customize/connectors; run /login if the session token was rejected; "
                                              "a project /mcp toggle that is off or an organisation block also hides it"),
    "connector-elsewhere": ("connector not available in this session", "this board is swept from a Claude Code session signed in with a claude.ai "
                                                                       "subscription; nothing is broken here"),
    "connector-ambiguous": ("several servers fit", "name this board's server once: connector_sweep.py bind --entry <board> --server <name>"),
    "grant-needed": ("grant needed", "add the allow rule preflight names to permissions.allow, or remove the deny or ask rule it names"),
    "connector-unreachable": ("connector unreachable", "it is connected but a dispatched agent cannot reach its tool on this surface; report it with "
                                                       "report_issue.py (tool names carry no personal data)"),
}
# a session that never receives claude.ai connectors (mcp page, "Use MCP servers from claude.ai"); the shell's environment reflecting the
# session's sign-in is INFERRED, so a session these miss reads `connector-absent`, whose remedy still names every documented reason
ELSEWHERE_ENV = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "WSL_DISTRO_NAME")
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")   # pinned equal to guard_mail_scope._UUID_RE
CLAUDE_AI = "claude_ai_"


class Verdict(object):
    """One preflight answer. `code` is None when covered. `server` is what resolved (or None); `bind` is the server the caller writes as the
    binding (None: write nothing); `candidates` the servers a `connector-ambiguous` names; `lines` the remedy lines printed under it."""

    def __init__(self, code, server=None, bind=None, lines=(), candidates=()):
        self.code, self.server, self.bind = code, server, bind
        self.lines, self.candidates = list(lines), list(candidates)

    @property
    def covered(self):
        return self.code is None


def connector_shaped(server):
    """True for a server a claude.ai connector can have: a per-account UUID, or `claude_ai_<Name>`. The rule `guard_mail_scope._shaped` applies to mail."""
    return bool(UUID_RE.match(server or "")) or str(server or "").lower().startswith(CLAUDE_AI)


def _norm(name):
    return re.sub(r"[_-]", "", str(name)).casefold()


def held_by_server(tool_names):
    """`{server: {tool, ...}}` for the connector-shaped servers among full `mcp__<server>__<tool>` names."""
    held = {}
    for name in tool_names:
        server, tool = _grants.parse_tool_name(name)
        if server and connector_shaped(server):
            held.setdefault(server, set()).add(tool)
    return held


def _fits(block, held, server, other_details):
    mine = set(block["tools"].values())
    return mine <= held[server] and not (held[server] & (set(other_details) - mine))


def resolve_server(block, tool_names, binding, other_details=()):
    """`(server, candidates, note)` for an entry's connector `block`. `server` is the one resolved, or None. `candidates` are the servers still in
    play when `server` is None (several fit, or the named ones several). `note` is the old name when a binding was replaced (SERVER NAME CHANGED)."""
    held = held_by_server(tool_names)
    search = block["tools"]["search"]
    cands = sorted(s for s, t in held.items() if search in t)
    hints = {_norm(h) for h in block["server_hints"]}
    named = [s for s in cands if s.lower().startswith(CLAUDE_AI) and _norm(s[len(CLAUDE_AI):]) in hints]
    if named:
        return (named[0], [], None) if len(named) == 1 else (None, named, None)
    if binding in cands and _fits(block, held, binding, other_details):
        return binding, [], None
    fits = [s for s in cands if _fits(block, held, s, other_details)]
    if len(fits) == 1:
        return fits[0], [], (binding if binding and binding != fits[0] else None)
    return None, fits, None


def elsewhere_marker(env, settings):
    """The documented marker that this session never receives claude.ai connectors, or None: an environment variable set (`ELSEWHERE_ENV`) or an
    `apiKeyHelper` in a settings source `_grants` read."""
    for key in ELSEWHERE_ENV:
        if str((env or {}).get(key, "")).strip():
            return key
    return next(("apiKeyHelper in the %s settings" % label for label, _path, data in settings if isinstance(data, dict) and data.get("apiKeyHelper")), None)


def grant_gap(server, tool, settings):
    """`[]` when the settings read show `mcp__<server>__<tool>` allowed and not denied or asked, else the lines that say why not (mail's check:
    an unreadable file, a deny or ask rule, a missing allow rule). `settings` is `_grants.read_settings(...)`'s output."""
    name = "mcp__%s__%s" % (server, tool)
    for label, path, data in settings:
        if data is None:
            return ["%s settings at %s exist but are not a readable JSON object, so whether %s is allowed is not known" % (label, path, name)]
    allow, deny, ask = (_grants._rules(settings, k) for k in ("allow", "deny", "ask"))
    if any(_grants._mcp_rule_matches(r, server, tool) for r in deny + ask):
        return ["%s is denied or asks, so a prompt would stall an unattended run" % name,
                "remove it from permissions.deny / permissions.ask, or turn this board off: record.py source off <board>"]
    if not any(_grants._mcp_rule_matches(r, server, tool) for r in allow):
        return ["%s is not covered by an allow rule" % name, "add to permissions.allow: mcp__%s" % server]
    return []


def verdict(block, tool_names, binding, other_details, env, settings):
    """The preflight answer for one entry's `block`: resolution, then the grant check, then the verdict. The first gap wins and the later checks
    do not run (an unresolved server has no tool to check)."""
    server, cands, replaced = resolve_server(block, tool_names, binding, other_details)
    if server is None and cands:
        return Verdict("connector-ambiguous", candidates=cands, lines=["servers that hold %s: %s" % (block["tools"]["search"], ", ".join(cands))])
    if server is None:
        marker = elsewhere_marker(env, settings)
        if marker:
            return Verdict("connector-elsewhere", lines=["this session shows %s" % marker])
        return Verdict("connector-absent")
    note = ["SERVER NAME CHANGED (%s -> %s)" % (replaced, server)] if replaced else []
    gap = grant_gap(server, block["tools"]["search"], settings)
    if gap:
        return Verdict("grant-needed", server=server, bind=server, lines=note + gap)
    return Verdict(None, server=server, bind=server, lines=note)


def accepts_tool(block, bound_server, tool_name):
    """`(True, None)` or `(False, why)`: `tool_name` is exactly `mcp__<bound server>__<search>` or `__<details>` of this entry. An exact match, so it
    needs no copy of any mail or browser table: a mail tool, another entry's server and a browser family all fail it."""
    if not bound_server:
        return False, "no server is bound for this board in this profile: run `connector_sweep.py preflight` first"
    server, tool = _grants.parse_tool_name(tool_name)
    if server is None:
        return False, "%r is not an MCP tool name (mcp__<server>__<tool>)" % (tool_name,)
    if server != bound_server:
        return False, "server %s is not this board's bound server (%s)" % (server, bound_server)
    if tool not in block["tools"].values():
        return False, "tool %s is not one of this board's tools (%s)" % (tool, ", ".join(sorted(block["tools"].values())))
    return True, None


FALLBACK_LINE = "FALLBACK browser · connector NOT CHECKED reason=%s (%s) · %s"


def not_attempted_block(run_id, channel_id, code):
    """The one-batch ROLES v1 block `deferred.py --add-roles` takes as a connector board's hand-back when the board was not swept: the head, the
    `CHANNEL ... not-attempted` line under its code, and the other line `parse_roles` requires, `SEEN distinct=0`."""
    return ["--- ROLES v1 run=%s surface=board window=none ---" % run_id,
            "CHANNEL %s not-attempted reason=%s" % (channel_id, code), "SEEN distinct=0", "--- END ROLES ---"]


def render(v, channel_id, run_id, browser_fallback):
    """The lines a preflight prints. Covered: `CONNECTOR <id> covered server=<s>`. Otherwise `CONNECTOR <id> NOT CHECKED reason=<code>`, the remedy
    lines, then the block for `deferred.py --add-roles`; for an entry with a browser access (`browser_fallback`, Indeed) `FALLBACK browser` instead of
    the block, and the board step dispatches board-sweeper for the same batch (OD-1). The FALLBACK line carries the connector's code, words and remedy
    (0.96.0 final review F8, "absent is loud"): the run quotes it in its summary, because the batch's one stored block is the browser's."""
    if v.covered:
        return ["CONNECTOR %s covered server=%s" % (channel_id, v.server)] + ["  " + x for x in v.lines]
    words, remedy = REMEDY[v.code]
    lines = ["CONNECTOR %s NOT CHECKED reason=%s" % (channel_id, v.code), "  %s: %s" % (words, remedy)] + ["  " + x for x in v.lines]
    if v.code == "connector-ambiguous":
        lines += ["  connector_sweep.py bind --entry %s --server %s" % (channel_id, s) for s in v.candidates]
    return lines + ([FALLBACK_LINE % (v.code, words, remedy)] if browser_fallback else not_attempted_block(run_id, channel_id, v.code))
