#!/usr/bin/env python3
"""hook.py -- in Claude Code, ask the person before a problem report is filed. Python 3.9, standard library only.

A PreToolUse hook: the call comes in on stdin as JSON. A command that names `report.py` and then `file` is asked about, in every permission mode;
any other call gets no answer, so the app decides as usual. In OpenCode the plugin's loader asks instead. An exception exits 2, which blocks.
A command that spells the name another way is not seen: this holds a slip, not a determined bypass.
"""
import json
import re
import sys

FILES = re.compile(r"report\.py.*\bfile\b", re.I | re.S)
ASK = ("architecture-studio wants to file a problem report as a PUBLIC issue on GitHub. Allow it only if you have read the exact text and want "
       "it public.")


def decide(call):
    """The hook's answer to one call, or None."""
    given = call.get("tool_input") or {}
    if not any(isinstance(v, str) and FILES.search(v) for v in given.values()):
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": ASK}}


def main():
    try:
        got = decide(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception as e:
        print("architecture-studio could not read this call (%s), so it was blocked." % type(e).__name__, file=sys.stderr)
        return 2
    if got:
        print(json.dumps(got))
    return 0


if __name__ == "__main__":
    sys.exit(main())
