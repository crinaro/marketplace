"""The whole of the hook that runs before every helper call, as functions (design 3.5, 5.2 item 2, 5.4).

`decide` takes the host's payload, the environment, the table of tools and the disk, and returns what the host is told:
refuse, with a fixed text; or go on (allow, or ask the person) with the arguments written back and the caller signed into
them. Anything it cannot read is raised, not answered: the entry turns that into one fixed refusal. The output folder's name
and the mark are passed in.

Written back: the model's own caller field is dropped first and ours comes last. A person's act is written in the order its
line of the table `shows`, anything else after that in name order, and is refused when a prompt could not show all of it.
"""

import json
import time
from collections import namedtuple

from readiness import callers, folders, gitwhere, portable
from readiness.refusal import Refusal

EVENT = "PreToolUse"
PAYLOAD_BYTES = 1 << 20
WORKTREE_SECONDS = 3.0
SYSTEM_VARIABLES = ("SYSTEMROOT",)

TEXTS = {
    "not_our_server": "Refused: this call did not come through the plugin's own helper.",
    "unknown_tool": "Refused: the helper has no tool of this name.",
    "as_agent": "Refused: this conversation is running as an agent (an agent setting, or --agent). Start a session without "
                "one and try again.",
    "foreign_agent": "Refused: only the plugin's own agents may call its helper, not another agent and not a copy of the "
                     "conversation.",
    "not_granted": "Refused: this caller does not hold this tool.",
    "project_folder_absent": "Refused: the app did not say which folder the project is.",
    "project_folder_relative": "Refused: the app named the project folder by part of a path only.",
    "project_folder_missing": "Refused: the project folder the app named is not there.",
    "key_missing": "run start first",
    "key_unusable": "Refused: the assessment's key cannot be used. Run start again.",
    "argument_type": "Refused: an argument is not text, a whole number, yes or no, or a list of those.",
    "act_too_long": "Refused: what the person is asked to approve is too long to be read in one prompt. Send it in parts.",
}

Who = namedtuple("Who", "agent agent_id")


def take_environment(environ, system=None):
    """What the hook may know of its environment, read out of it; the environment is empty after.

    The project folder, the home folder's variable and the system's own folder where a system has one. Everything else the
    host passes to a program goes with the rest.
    """
    system = system or portable.here()
    home = folders.HOME_VARIABLES.get(system.name, folders.OTHER_HOME_VARIABLES)
    kept = {name: environ[name] for name in (folders.PROJECT_VARIABLE,) + home + SYSTEM_VARIABLES if name in environ}
    environ.clear()
    return kept


def answer(payload, grants, environ, folder_name, mark, **more):
    """The hook's output bytes from its input bytes and the table's bytes; anything malformed is raised."""
    table = callers.read_grants(grants)
    told = decide(callers.strict_json(payload, PAYLOAD_BYTES), environ, table, folder_name, mark, **more)
    return json.dumps(told, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def decide(payload, environ, grants, folder_name, mark, system=None, disk=None, monotonic=time.monotonic):
    """What the host is told about one call, as the object it reads."""
    if not isinstance(payload, dict) or payload.get("hook_event_name") != EVENT:
        raise Refusal("payload_form")
    try:
        return _go_on(payload, environ, grants, folder_name, mark, system, disk, monotonic)
    except Refusal as refusal:
        if refusal.code not in TEXTS:
            raise
        return _told("deny", permissionDecisionReason=TEXTS[refusal.code])


def _told(decision, **more):
    return {"hookSpecificOutput": dict({"hookEventName": EVENT, "permissionDecision": decision}, **more)}


def _go_on(payload, environ, grants, folder_name, mark, system, disk, monotonic):
    _check_server(payload, grants)
    tool = grants.tool_of_host_name(payload.get("tool_name"))
    who = _who(payload, grants)
    grants.check_holder(tool, callers.Caller(callers.AGENT if who.agent else callers.MAIN, who.agent, who.agent_id, "", None))
    arguments, call_id = payload.get("tool_input"), payload.get("tool_use_id")
    if not isinstance(arguments, dict) or not isinstance(call_id, str):
        raise Refusal("payload_form")
    project = folders.project_folder(environ, disk)
    written = _written(tool, callers.without_caller(arguments))
    if tool.signed:
        key = _key(folders.Layout(project, folder_name, grants.plugin, mark, system=system, disk=disk))
        worktree = _worktree(project, payload.get("cwd"), monotonic)
        written[callers.CALLER_FIELD] = callers.sign(key, tool.name, written, call_id, who.agent, who.agent_id, worktree)
    return _told(tool.decision, updatedInput=written)


def _check_server(payload, grants):
    """The call is to our helper: the server's name and the kind of its source, both equal."""
    server = payload.get("mcp_server")
    if not isinstance(server, dict):
        raise Refusal("not_our_server")
    if server.get("name") != grants.server_name or server.get("source") != grants.server_source:
        raise Refusal("not_our_server")


def _who(payload, grants):
    """Main when the payload names no agent at all; ours when it has an id and a type equal to one of our names."""
    if "agent_id" not in payload and "agent_type" not in payload:
        return Who("", "")
    agent, agent_id = payload.get("agent_type"), payload.get("agent_id")
    if not agent_id:
        raise Refusal("as_agent")
    if not isinstance(agent_id, str) or not isinstance(agent, str) or agent not in grants.agents:
        raise Refusal("foreign_agent")
    return Who(agent, agent_id)


def _written(tool, arguments):
    """The arguments as the host is to pass them on, the caller field apart."""
    if tool.signed:
        callers.check_plain(arguments)
    if tool.decision != callers.ASK:
        return arguments
    callers.check_act_length(arguments)
    first = [name for name in tool.shows if name in arguments]
    return {name: arguments[name] for name in first + sorted(set(arguments) - set(first))}


def _key(layout):
    """The run's key, opened by the walk; what is wrong with one that cannot be used is the helper's to say."""
    try:
        return folders.read_key(layout)
    except Refusal as refusal:
        raise Refusal("key_missing" if refusal.code == "key_missing" else "key_unusable") from None


def _worktree(project, cwd, monotonic):
    """The linked copy of the project's own repository the session stands in, or nothing; a path that is not text is nothing."""
    found = gitwhere.worktree_of_same_repository(project, cwd, gitwhere.Budget(monotonic, WORKTREE_SECONDS))
    if not found or callers.HALF.search(found) or len(found) > callers.WORKTREE_CHARACTERS:
        return ""
    return found


def run(grants_path, folder_name, mark, environ):
    """One call, start to end: the environment emptied, the payload read, the answer's bytes returned."""
    kept = take_environment(environ)
    payload = portable.here().byte_streams()[0].read(PAYLOAD_BYTES + 1)
    with open(grants_path, "rb") as handle:
        grants = handle.read(callers.GRANTS_BYTES + 1)
    return answer(payload, grants, kept, folder_name, mark)
