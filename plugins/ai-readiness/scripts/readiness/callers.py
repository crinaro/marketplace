"""Who is calling: what the hook signs and what the helper checks (design 5.2, T3).

Owes both sides one set of words. `read_grants` reads the table of tools and holders, strictly. `sign` makes the caller field
the hook adds to a call; `verify` turns one into a `Caller` or refuses. `Checker` is the helper's whole check of one call:
signature, the host's own call id where it gives one, no call used twice, and the caller holds the tool. Names and holders
come from the table passed in.

The signature is the first 128 bits of HMAC-SHA256, by the run's key, over canonical JSON of the tool, the agent's name, its
id, the call's id, the worktree and every argument but the caller field. Arguments are text, whole numbers a double holds
exactly, booleans and lists of those: what comes through both programs' JSON unchanged.
"""

import hashlib
import hmac
import json
import re
from collections import namedtuple

from readiness.refusal import Refusal

CALLER_FIELD = "plugin_signature"
NOBODY = "-"
MAIN, AGENT = "main", "agent"
AGENT_SIDE = "agent"
ALLOW, ASK = "allow", "ask"
META_CALL_ID = "claudecode/toolUseId"
ACT_CHARACTERS = 900
NUMBER_LIMIT = 1 << 53
DIGITS = 100
LISTED = 10000
WORKTREE_CHARACTERS = 4096
GRANTS_BYTES = 1 << 20
GRANTS_VERSION = 1

CALL_ID = re.compile(r"^[!-~]{1,200}\Z")
MAC = re.compile(r"^[0-9a-f]{32}\Z")
TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{1,59}\Z")
PLUGIN_NAME = re.compile(r"^[a-z][a-z0-9-]{1,59}\Z")
AGENT_NAME = re.compile(r"^[a-z][a-z0-9-]{1,59}:[a-z][a-z0-9-]{1,59}\Z")
HALF = re.compile("[\ud800-\udfff]")

Caller = namedtuple("Caller", "kind agent agent_id tool_use_id worktree")
Tool = namedtuple("Tool", "name side decision holders signed token phases when before_route shows", defaults=((),))


# strict JSON


def _object(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key twice")
    return found


def _integer(digits):
    if len(digits) > DIGITS:
        raise ValueError("too many digits")
    return int(digits)


def _constant(name):
    raise ValueError(name)


def strict_json(data, limit):
    """Bytes as JSON: UTF-8, no more than `limit`, no key twice, no number that is not one; `over_cap` or `not_json`."""
    if len(data) > limit:
        raise Refusal("over_cap", limit=limit)
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_object, parse_int=_integer, parse_constant=_constant)
    except (ValueError, RecursionError):
        raise Refusal("not_json") from None


# the table of tools


class Grants:
    """The tools, who holds each and what the host is told to do with a call, from `read_grants`."""

    def __init__(self, plugin, host_prefix, server_name, server_source, agents, tools):
        self.plugin = plugin
        self.host_prefix = host_prefix
        self.server_name = server_name
        self.server_source = server_source
        self.agents = agents
        self.tools = tools

    def tool(self, name):
        """A `Tool` by its own name."""
        if not isinstance(name, str) or name not in self.tools:
            raise Refusal("unknown_tool")
        return self.tools[name]

    def tool_of_host_name(self, host_name):
        """A `Tool` by the host's full name for it."""
        if not isinstance(host_name, str) or not host_name.startswith(self.host_prefix):
            raise Refusal("unknown_tool")
        return self.tool(host_name[len(self.host_prefix):])

    def check_holder(self, tool, caller):
        """Refuse a caller that does not hold a tool: names are compared whole."""
        if (MAIN if caller.kind == MAIN else caller.agent) not in tool.holders:
            raise Refusal("not_granted", tool=tool.name)


def _need(condition):
    if not condition:
        raise Refusal("grants_malformed")


def _text(value, pattern):
    _need(isinstance(value, str) and pattern.match(value))
    return value


def read_grants(data, limit=GRANTS_BYTES):
    """The table from its file's bytes, or `grants_malformed`: every rule a caller's check rests on is held here."""
    try:
        return _grants(strict_json(data, limit))
    except (KeyError, TypeError, AttributeError, Refusal):
        raise Refusal("grants_malformed") from None


def _grants(table):
    _need(isinstance(table, dict) and table["version"] is not True and table["version"] == GRANTS_VERSION)
    plugin, server = _text(table["plugin"], PLUGIN_NAME), _text(table["server"], PLUGIN_NAME)
    _need(table["host_prefix"] == "mcp__plugin_%s_%s__" % (plugin, server))
    _need(table["mcp_server"] == {"name": "plugin:%s:%s" % (plugin, server), "source": "plugin"})
    agents = tuple(_text(name, AGENT_NAME) for name in table["agents"])
    _need(agents and len(set(agents)) == len(agents) and all(name.split(":")[0] == plugin for name in agents))
    sides = {}
    for side, said in table["sides"].items():
        _need(said["decision"] in (ALLOW, ASK))
        sides[side] = said["decision"]
    _need(isinstance(table["tools"], dict) and table["tools"])
    tools = {name: _tool(name, said, sides, agents) for name, said in table["tools"].items()}
    origin = table["mcp_server"]
    return Grants(plugin, table["host_prefix"], origin["name"], origin["source"], agents, tools)


def _tool(name, said, sides, agents):
    """One tool's line. An agent's tool is never main's, and a prompt is declared where the decision is to ask."""
    _text(name, TOOL_NAME)
    side, holders, phases, when = said["side"], said["holders"], said["phases"], said["when"]
    _need(side in sides and isinstance(holders, list) and holders and len(set(holders)) == len(holders))
    _need(all(holder in agents for holder in holders) if side == AGENT_SIDE else holders == [MAIN])
    for flag in ("prompt", "signed", "token", "before_route"):
        _need(isinstance(said[flag], bool))
    _need(said["prompt"] == (sides[side] == ASK) and said["token"] == (side == AGENT_SIDE))
    _need(said["signed"] or (side != AGENT_SIDE and sides[side] == ALLOW))
    _need(phases == "all" or (isinstance(phases, list) and all(isinstance(phase, str) for phase in phases)))
    _need(isinstance(when, dict))
    shows = said.get("shows", [])
    _need(isinstance(shows, list) and len(set(shows)) == len(shows) and all(TOOL_NAME.match(one) for one in shows))
    return Tool(name, side, sides[side], tuple(holders), said["signed"], said["token"], phases, when, said["before_route"],
                tuple(shows))


# arguments


def _plain_one(value):
    if isinstance(value, bool):
        return True
    if isinstance(value, int):
        return -NUMBER_LIMIT < value < NUMBER_LIMIT
    return isinstance(value, str) and not HALF.search(value)


def check_plain(arguments):
    """Refuse an argument that would not come through both programs' JSON as it went in."""
    if not isinstance(arguments, dict):
        raise Refusal("argument_type")
    for name, value in arguments.items():
        listed = value if isinstance(value, list) else [value]
        if not _plain_one(name) or len(listed) > LISTED or not all(_plain_one(one) for one in listed):
            raise Refusal("argument_type")


def without_caller(arguments):
    """The arguments but the caller field."""
    return {name: value for name, value in arguments.items() if name != CALLER_FIELD}


def act_characters(arguments):
    """How long a person's act is as the host shows it: compact JSON of its arguments, the caller field apart."""
    return len(json.dumps(without_caller(arguments), ensure_ascii=False, separators=(",", ":")))


def check_act_length(arguments):
    """Refuse a person's act too long for a prompt to be read in full."""
    count = act_characters(arguments)
    if count > ACT_CHARACTERS:
        raise Refusal("act_too_long", characters=count, limit=ACT_CHARACTERS)


def canonical(value):
    """Canonical JSON bytes: keys in order, nothing between, ASCII."""
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii")


# the caller field


def _mac(key, tool, arguments, tool_use_id, agent, agent_id, worktree):
    signed = {"tool": tool, "a": agent, "i": agent_id, "t": tool_use_id, "w": worktree, "args": without_caller(arguments)}
    return hmac.new(key, canonical(signed), hashlib.sha256).hexdigest()[:32]


def sign(key, tool, arguments, tool_use_id, agent="", agent_id="", worktree=""):
    """The caller field of one call. `agent` and `agent_id` are both empty for the main conversation; `worktree` when none."""
    check_plain(without_caller(arguments))
    field = {"a": agent, "i": agent_id, "t": tool_use_id}
    if worktree:
        field["w"] = worktree
    _check_form(field)
    return packed(dict(field, m=_mac(key, tool, arguments, tool_use_id, agent, agent_id, worktree)))


def packed(field):
    """The caller field as the one line a prompt shows: the signature, the call, the agent and its id, the worktree."""
    parts = [field["m"], field["t"]]
    if field["a"] or field["i"] or "w" in field:
        parts += [field["a"] or NOBODY, field["i"] or NOBODY]
    return " ".join(parts + ([field["w"]] if "w" in field else []))


def unpacked(text):
    """The parts of a caller field, or `caller_form`. Only what `packed` makes is taken."""
    parts = text.split(" ", 4) if isinstance(text, str) else []
    if len(parts) not in (2, 4, 5):
        raise Refusal("caller_form")
    mac, call, agent, agent_id = (parts + [NOBODY, NOBODY])[:4]
    field = {"a": "" if agent == NOBODY else agent, "i": "" if agent_id == NOBODY else agent_id, "t": call, "m": mac}
    if len(parts) == 5:
        field["w"] = parts[4]
    if packed(field) != text:
        raise Refusal("caller_form")
    return field


def same_mac(expected, given):
    """Whether two signatures are equal, all of both, in a time that does not depend on where they differ."""
    return hmac.compare_digest(expected.encode("ascii"), given.encode("ascii"))


def _check_form(field):
    """Refuse a caller field the hook could not have made, its signature apart."""
    if not all(isinstance(value, str) and not HALF.search(value) for value in field.values()):
        raise Refusal("caller_form")
    both = bool(field["a"]) == bool(field["i"])
    if not both or not CALL_ID.match(field["t"]) or (field["i"] and not CALL_ID.match(field["i"])):
        raise Refusal("caller_form")
    if "w" in field and not 0 < len(field["w"]) <= WORKTREE_CHARACTERS:
        raise Refusal("caller_form")


def _field(arguments):
    """The caller field in its exact form, or its refusal."""
    if CALLER_FIELD not in arguments:
        raise Refusal("unsigned")
    field = unpacked(arguments[CALLER_FIELD])
    _check_form(field)
    if not MAC.match(field["m"]):
        raise Refusal("caller_form")
    return field


def verify(key, tool, arguments, agents, meta=None):
    """The `Caller` a call's arguments are signed for, or a refusal.

    `unsigned`: no caller field. `caller_form`: not one the hook makes. `signature_wrong`: another key, another tool, an
    argument changed, or a caller changed. `unknown_caller`: signed, for an agent that is not ours. `call_mismatch`: the
    host's metadata carries another call id; where it carries none that comparison is skipped.
    """
    if not isinstance(arguments, dict):
        raise Refusal("argument_type")
    field = _field(arguments)
    rest = without_caller(arguments)
    check_plain(rest)
    expected = _mac(key, tool, rest, field["t"], field["a"], field["i"], field.get("w", ""))
    if not same_mac(expected, field["m"]):
        raise Refusal("signature_wrong")
    if isinstance(meta, dict) and META_CALL_ID in meta and meta[META_CALL_ID] != field["t"]:
        raise Refusal("call_mismatch")
    if not field["a"]:
        return Caller(MAIN, None, None, field["t"], field.get("w"))
    if field["a"] not in agents:
        raise Refusal("unknown_caller")
    return Caller(AGENT, field["a"], field["i"], field["t"], field.get("w"))


class Calls:
    """The call ids already used: those the store's events hold, passed in, and every call since."""

    def __init__(self, seen=()):
        self._seen = set(seen)

    def __contains__(self, tool_use_id):
        return tool_use_id in self._seen

    def claim(self, tool_use_id):
        """Use a call's id, once."""
        if tool_use_id in self._seen:
            raise Refusal("replayed")
        self._seen.add(tool_use_id)


class Checker:
    """The helper's check of one call, and how many calls it could tell the caller of.

    A call counts as attested when its caller is known: signed, for this call, not used before. A caller known and refused
    for not holding the tool is attested. A tool that is not signed (the one that makes the key) is not counted.
    """

    def __init__(self, key, grants, seen=()):
        self.key = key
        self.grants = grants
        self.calls = Calls(seen)
        self.attested = 0
        self.not_attested = 0

    def check(self, tool_name, arguments, meta=None):
        """`(Caller, arguments without the caller field)`, or a refusal; the caller is None for a tool that is not signed."""
        try:
            tool = self.grants.tool(tool_name)
            if not isinstance(arguments, dict):
                raise Refusal("argument_type")
            if not tool.signed:
                return None, without_caller(arguments)
            caller = verify(self.key, tool.name, arguments, self.grants.agents, meta)
            self.calls.claim(caller.tool_use_id)
        except Refusal:
            self.not_attested += 1
            raise
        self.attested += 1
        self.grants.check_holder(tool, caller)
        return caller, without_caller(arguments)
