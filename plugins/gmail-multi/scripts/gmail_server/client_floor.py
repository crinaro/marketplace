"""The Claude Code floor line of `gmail_mcp_server.py` (dev 1237, B12, W-floor; docs/design-jobsearch-harness-neutral.md section 7.1).

Exec-form hooks need Claude Code 2.1.139. On 2.1.138 an exec-form hook silently does not run and an exit-2 guard does not block (probe P9), so the draft-only guard FAILS
OPEN with no error. The server reads `clientInfo` from `initialize` and, for Claude Code below the floor, prefixes its FIRST tool result, once, with
`NOT READY: jobsearch's guards need Claude Code 2.1.139 or later; this is <version>`. It is the only signal that works there: MCP servers start on every version that loads
the plugin, hooks do not.

THE RULES
  * Only a client named `claude-code` (any case) is judged. Any other client (OpenCode, a test harness) gets no line.
  * A `claude-code` whose version cannot be read as three integers gets no line either: the check cannot answer, and a spurious NOT READY on every session would train the
    reader to skip it. A version is compared as integers, never as text (`2.1.99` is below `2.1.139`); a suffix after the third integer is ignored.
  * The line is owed once, to the first tool result (a result or an error); a method that is not a tool call does not use it up.

THE STATE. One server process serves one client, so the owed line is one module variable: `owe(client_info)` sets it from `initialize`, `take(text)` pays it. `owe(None)` clears it.
Importing this module does nothing.

Capability module: no `__main__`, standard library only. Python 3.9+.
"""

import re

CLAUDE_CODE_FLOOR = (2, 1, 139)
CLAUDE_CODE_NAME = "claude-code"
_VERSION_RE = re.compile(r"^\s*v?(\d+)\.(\d+)\.(\d+)")
_owed = None  # the line still owed to the first tool result; None when nothing is owed


def floor_line(client_info):
    """The NOT READY line for a Claude Code `clientInfo` below the floor, else None."""
    if not isinstance(client_info, dict):
        return None
    name = client_info.get("name")
    version = client_info.get("version")
    if not isinstance(name, str) or name.strip().lower() != CLAUDE_CODE_NAME:
        return None
    m = _VERSION_RE.match(version) if isinstance(version, str) else None
    if m is None:
        return None
    if tuple(int(g) for g in m.groups()) >= CLAUDE_CODE_FLOOR:
        return None
    return ("NOT READY: jobsearch's guards need Claude Code %s or later; this is %s"
            % (".".join(str(n) for n in CLAUDE_CODE_FLOOR), version.strip()))


def owe(client_info):
    """Record, from `initialize`, the line this client is owed (None when it is owed none, which also clears an earlier one)."""
    global _owed
    _owed = floor_line(client_info)


def take(text):
    """`text` with the owed line in front of it, once; every later result comes back untouched."""
    global _owed
    owed, _owed = _owed, None
    return text if owed is None else owed + "\n\n" + text
