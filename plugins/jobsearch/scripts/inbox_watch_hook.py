#!/usr/bin/env python3
"""Tell the session about a waiting inbox on every prompt, and after compaction — dev #1144.

A plugin update or `/reload-plugins` silently disarms the mod's `jobsearch_watch` watcher, and the "drain the queue every
turn" fallback lived only in the coordinator skill's prose, which drifted after compaction. This hook is the mechanical
half: whenever `data/inbox.jsonl` holds pending rows it prints one line (the count, the urgent count, and the watcher's
state), so the session reads it without remembering anything. It prints NOTHING when nothing is pending.

Run by hooks.json, three ways (the contract: https://code.claude.com/docs/en/hooks, DOCUMENTED):
  UserPromptSubmit             stdout of an exit-0 hook is added to the prompt as context for Claude;
  SessionStart, matcher compact  the same, at the start of the compacted conversation;
  PostToolUse, matcher mcp__jobsearch__jobsearch_watch   records that the session armed the watcher (the mod cannot
                               write a file; its trust gate forbids it), and prints nothing.

⛔ NEVER exit 2: on UserPromptSubmit exit 2 BLOCKS THE PROMPT. Every path exits 0. Loud on its own failure means a
`NOT CHECKED` line on stdout (Claude sees it), never silence and never a blocked prompt. It writes only the per-session
marker above, and nothing when no profile is bound (the unbound rule, dev 618).

Runs on every prompt: stdlib, one small file read, the engine's own `inbox.replay`.
"""

import json
import os
import sys


def _payload():
    try:
        if not sys.stdin.isatty():
            doc = json.loads(sys.stdin.read() or "{}")
            return doc if isinstance(doc, dict) else {}
    except Exception:                                   # noqa: BLE001 - a malformed payload is not a reason to speak
        pass
    return {}


def main():
    event = ""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, here)
        data = _payload()
        event = str(data.get("hook_event_name") or "")
        from _root import engine_root, profile_root, state_root, is_unbound
        from inbox_hook import report

        root = profile_root()
        if is_unbound(root):
            return 0                                    # not a jobsearch session: say nothing, write nothing
        state_dir = state_root()
        version = report.plugin_version(engine_root())
        session = data.get("session_id")
        if event == "PostToolUse":
            if report.armed_by(data.get("tool_name"), data.get("tool_response")):
                report.write_marker(state_dir, session, version)
            return 0
        for text in report.compose(root, state_dir, session, version):
            print(text)
    except Exception as e:                              # noqa: BLE001 - a hook never fails a prompt, and never hides
        msg = "jobsearch: NOT CHECKED: the inbox hook failed (%s: %s), so pending items are unknown." % (
            type(e).__name__, str(e)[:100])
        print(msg, file=sys.stderr if event == "PostToolUse" else sys.stdout)
    return 0


if __name__ == "__main__":
    import _textio; _textio.reconfigure_stdio(); sys.exit(main())
