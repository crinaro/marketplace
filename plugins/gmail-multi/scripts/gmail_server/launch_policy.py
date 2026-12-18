"""The launch policy of `gmail_mcp_server.py`: what a program that starts this server may limit it to.

docs/design-jobsearch-harness-neutral.md §2.1 and §2.3 (gmail-multi 0.7.0). A consumer plugin (jobsearch) starts its
OWN instance of the installed server with flags, so that its sessions never see a send tool and never reach a mailbox
outside its own profile, on any harness, with or without a hook. The server is the first line of that control.

THE FLAGS (`--flag value` and `--flag=value` are the same)
  --draft-only       `tools/list` omits `gmail_send_message`, `gmail_reply` and `gmail_forward`; a `tools/call` for
                     one is the JSON-RPC "Unknown tool" error and never reaches a handler, so never the credential
                     store. `gmail_create_draft` stays.
  --accounts a,b     THE CEILING, fixed at launch. The accounts the process may touch are exactly these, whatever the
                     environment variable or the registry say: neither can widen it. `account: "all"` means this
                     list. An account outside it is `REFUSED-BY-POLICY`. An empty list refuses to start.
  --scope-file PATH  `{"schema": 1, "accounts": [...], "source": "..."}`, READ ON EVERY CALL (never cached, like the
                     registry), so an account added to it mid-session is reachable on the next call. The accounts
                     allowed are the file's INSIDE the ceiling (or inside the normal list when there is no ceiling).
                     A file that is missing, unreadable, malformed or naming no account inside the ceiling makes
                     every mailbox tool answer `NOT READY: <path>: <reason>`. The tools stay LISTED: a missing tool
                     would read as "this server cannot do that", which is the wrong thing to tell the person.
  --capabilities     prints ONE JSON line (name, version, policy, flags, registry_schema) and exits 0. No network, no
                     credential read, no registry read. It is the handshake a launcher runs before it trusts this
                     server with the flags above; an older server rejects the flag, which reads as "too old".

WITH NO FLAGS the policy is `NO_POLICY` and nothing here changes what the server does: `listed()` returns the list it
was given, `effective_accounts()` returns what the caller's `base` returns, `refused_tool()` is False.

A MISSING THING NEVER READS AS AN EMPTY THING. A scope file that cannot be read is NOT READY, never an empty list
(which would read as "no mail") and never an unfiltered one (which would read as "every account").

Capability module: no `__main__`, nothing runs at import. Standard library only. Python 3.9+.
"""

import json
import os
from collections import namedtuple

SEND_TOOLS = ("gmail_send_message", "gmail_reply", "gmail_forward")
POLICY_LEVEL = 1
FLAGS = ("--draft-only", "--accounts", "--scope-file")
REGISTRY_SCHEMAS = (1, 2, 3)
SCOPE_SCHEMA = 1

Policy = namedtuple("Policy", "draft_only accounts scope_file capabilities")
NO_POLICY = Policy(False, None, None, False)


class LaunchError(ValueError):
    """The arguments the server was started with are not a policy it can honour. The message says why."""


class PolicyError(ValueError):
    """A call outside the launch policy (`REFUSED-BY-POLICY`)."""


class NotReady(RuntimeError):
    """The policy names a scope this process cannot read right now. The message starts with `NOT READY:`."""


def _split(value):
    names = []
    for raw in value.split(","):
        name = raw.strip()
        if name and name not in names:
            names.append(name)
    return names


def parse(argv):
    """The `Policy` an argument list asks for. Raises `LaunchError` for an unknown argument, a flag with no value,
    or an `--accounts` that names no address (an empty ceiling would read as "no mail", so it refuses to start)."""
    draft_only, ceiling, scope_file, capabilities = False, None, None, False
    args = list(argv)
    while args:
        arg = args.pop(0)
        flag, eq, inline = arg.partition("=")
        if arg == "--draft-only":
            draft_only = True
        elif arg == "--capabilities":
            capabilities = True
        elif flag in ("--accounts", "--scope-file"):
            if eq:
                value = inline
            elif args and not args[0].startswith("--"):
                value = args.pop(0)
            else:
                value = ""
            if flag == "--accounts":
                ceiling = _split(value)
                if not ceiling:
                    raise LaunchError("--accounts names no address; refusing to start (an empty list would "
                                      "read as 'no mail')")
            else:
                if not value.strip():
                    raise LaunchError("--scope-file names no path; refusing to start")
                scope_file = value.strip()
        else:
            raise LaunchError("unknown argument %r" % arg)
    return Policy(draft_only, tuple(ceiling) if ceiling is not None else None, scope_file, capabilities)


def refused_tool(policy, name):
    """True when `policy` withholds the tool `name`: a send tool on a draft-only instance."""
    return policy.draft_only and name in SEND_TOOLS


def listed(policy, specs):
    """The tool specs `tools/list` answers with: `specs` itself when nothing is withheld."""
    if not policy.draft_only:
        return specs
    return [t for t in specs if t["name"] not in SEND_TOOLS]


def read_scope(path):
    """`(accounts, source)` from the scope file, read now. Raises `NotReady` naming the file when it is absent,
    unreadable, not a JSON object, on another schema, or its `accounts` is not a list of addresses."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise NotReady("NOT READY: %s: the scope file does not exist. The program that launched this server "
                       "writes it; finish its setup, then restart." % path)
    except (OSError, ValueError) as exc:
        raise NotReady("NOT READY: %s: the scope file cannot be read (%s: %s)." % (path, type(exc).__name__, exc))
    if not isinstance(data, dict):
        raise NotReady("NOT READY: %s: the scope file is not a JSON object (it is %s)." % (path, type(data).__name__))
    source = data.get("source")
    named = "%s (from %s)" % (path, source) if isinstance(source, str) and source.strip() else path
    if data.get("schema") != SCOPE_SCHEMA or isinstance(data.get("schema"), bool):
        raise NotReady("NOT READY: %s: the scope file is schema %r; this server reads schema %d."
                       % (named, data.get("schema"), SCOPE_SCHEMA))
    accounts = data.get("accounts")
    if not isinstance(accounts, list) or not all(isinstance(a, str) for a in accounts):
        raise NotReady("NOT READY: %s: the scope file's `accounts` is not a list of addresses." % named)
    return _split(",".join(accounts)), named


def effective_accounts(policy, base):
    """The accounts a call may touch, resolved NOW. `base()` is the list the server would use with no policy
    (environment override or registry); it is called only when the policy leaves the choice to it.

    * no ceiling and no scope file: `base()`, unchanged;
    * a ceiling alone: the ceiling, whatever `base()` says (it is not even called);
    * a scope file: the file's accounts inside the ceiling (inside `base()` when there is none), in the
      ceiling's order. None inside means `NotReady`, never an empty list."""
    if policy.scope_file is None:
        return list(policy.accounts) if policy.accounts is not None else base()
    wanted, named = read_scope(policy.scope_file)
    allowed = list(policy.accounts) if policy.accounts is not None else base()
    inside = [a for a in allowed if a in wanted]
    if not inside:
        raise NotReady("NOT READY: %s: the scope file names no account this server may use (%s)."
                       % (named, "its ceiling is " + ", ".join(allowed) if allowed else "it has no accounts"))
    return inside


def provenance(policy):
    """The label `gmail_accounts` shows for the accounts the policy chose, or None when it chose none."""
    if policy.scope_file is not None:
        return "via --scope-file"
    return "via --accounts" if policy.accounts is not None else None


def unknown_account(policy, spec, known):
    """The error for an account `known` does not hold: `REFUSED-BY-POLICY` under a ceiling or a scope file."""
    if policy.accounts is None and policy.scope_file is None:
        return ValueError("Unknown account %r. Configured: %s" % (spec, ", ".join(known)))
    return PolicyError("REFUSED-BY-POLICY: account %r is outside what this server was launched to use. "
                       "It may use only: %s" % (spec, ", ".join(known)))


def capabilities_line(version):
    """The one JSON line `--capabilities` prints."""
    return json.dumps({"name": "gmail-multi", "version": version, "policy": POLICY_LEVEL,
                       "flags": list(FLAGS), "registry_schema": list(REGISTRY_SCHEMAS)}, sort_keys=True)


def plugin_version(scripts_dir):
    """The version in `.claude-plugin/plugin.json` beside the scripts directory. Raises `LaunchError` naming the
    file when it cannot be read: a handshake with no version would be a guess."""
    path = os.path.join(os.path.dirname(os.path.abspath(scripts_dir)), ".claude-plugin", "plugin.json")
    try:
        with open(path, encoding="utf-8") as fh:
            version = json.load(fh)["version"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise LaunchError("cannot read this plugin's version from %s (%s: %s)" % (path, type(exc).__name__, exc))
    if not isinstance(version, str) or not version.strip():
        raise LaunchError("the version in %s is not a string" % path)
    return version.strip()


def startup(argv, scripts_dir, out, err):
    """Everything `main()` does before it serves: `(policy, exit_code)`. `exit_code` is None to carry on and serve;
    otherwise the process exits with it (0 after `--capabilities`, 2 for arguments it refuses)."""
    try:
        policy = parse(argv)
        if policy.capabilities:
            out.write(capabilities_line(plugin_version(scripts_dir)) + "\n")
            return policy, 0
    except LaunchError as exc:
        err.write("gmail-multi: %s\n" % exc)
        return NO_POLICY, 2
    if policy != NO_POLICY:
        err.write("gmail-multi policy: draft_only=%s accounts=%s scope_file=%s\n"
                  % (policy.draft_only, "registry" if policy.accounts is None else len(policy.accounts),
                     "yes" if policy.scope_file else "no"))
    return policy, None
