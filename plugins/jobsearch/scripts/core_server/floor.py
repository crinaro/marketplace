"""The Claude Code floor line (W-floor; docs/design-jobsearch-harness-neutral.md section 7.1, B1; dev 1237).

Exec-form hooks need Claude Code 2.1.139. On 2.1.138 an exec-form hook silently does not run and an exit-2 guard does not block (probe P9, TESTED), so every guard fails OPEN with
no error. MCP servers start on every version that loads the plugin and hooks do not, so this server is the only place the person can be told. It reads `clientInfo` from
`initialize` and, for a client named `claude-code` below the floor, adds `NOT READY: jobsearch's guards need Claude Code 2.1.139 or later; this is <version>` to EVERY tool result.

THE RULES (gmail-multi's `gmail_server/client_floor.py` keeps the same ones; the two are separate copies, never shared across plugins)
  * Only a client named `claude-code` (any case) is judged; OpenCode and a test harness get no line.
  * A `claude-code` whose version cannot be read as three integers gets no line: the check cannot answer, and a spurious NOT READY on every session trains the reader to skip it.
  * A version is compared as integers, never as text (`2.1.99` is below `2.1.139`); a suffix after the third integer is ignored.
  * The floor is `hostcheck.host.EXEC_FORM_FLOOR`, the one constant `doctor` and the hooks test already hold equal to hooks.json. This module never states a second one.

Capability module: standard library and `hostcheck.host`. Python 3.9+."""

import re

from hostcheck import host

CLIENT_NAME = "claude-code"
_VERSION_RE = re.compile(r"^\s*v?(\d+)\.(\d+)\.(\d+)")


def version_of(text):
    """`(a, b, c)` from a version string, or None when it does not start with three integers."""
    m = _VERSION_RE.match(text) if isinstance(text, str) else None
    return tuple(int(g) for g in m.groups()) if m else None


def is_claude_code(client_info):
    name = client_info.get("name") if isinstance(client_info, dict) else None
    return isinstance(name, str) and name.strip().lower() == CLIENT_NAME


def floor_line(client_info):
    """The NOT READY line for a Claude Code `clientInfo` below the floor, else None."""
    if not is_claude_code(client_info):
        return None
    v = version_of(client_info.get("version"))
    if v is None or v >= host.EXEC_FORM_FLOOR:
        return None
    return "NOT READY: jobsearch's guards need Claude Code %s or later; this is %s" % (".".join(str(n) for n in host.EXEC_FORM_FLOOR), client_info["version"].strip())
