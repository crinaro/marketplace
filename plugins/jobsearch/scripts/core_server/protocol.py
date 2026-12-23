"""MCP over stdio for `jobsearch-core`: JSON-RPC 2.0, one JSON object per line (docs/design-jobsearch-harness-neutral.md section 3.1, B1; dev 1237).

`handle(core, request)` turns one request into one response (or None for a notification); `serve(core, instream, outstream)` is the loop. `core` is anything with `initialize(params)`,
`tools()`, `call(name, arguments)` (raising `UnknownTool`) and `after_initialize()`; `server.Core` is the real one.

THE RULES
  * `initialize` is answered FIRST and AT ONCE; only after its answer is written does `after_initialize` start the background work, so the harness's start-up timeout can never see a
    server that is busy (the unattended-run failure this server exists to prevent).
  * A notification (no `id`) is never answered. A request that fails inside a tool is a RESULT with `isError`, never a protocol error; an UNKNOWN tool is the one protocol error
    (-32601, `Unknown tool: <name>`, the wording gmail-multi's server uses), because a client asking for a tool that is not offered has a wrong picture of the server.
  * stdout carries protocol lines only, written under one lock, flushed per line, `\\n` ending each; everything else goes to stderr.
  * A line that is not JSON is skipped (a client's noise must not end the server); EOF ends it.

Capability module: standard library only. Python 3.9+."""

import json
import sys
import threading

DEFAULT_PROTOCOL = "2025-06-18"
SERVER_NAME = "jobsearch-core"


class UnknownTool(KeyError):
    """`tools/call` named a tool the server does not offer."""


def _reply(msg_id, result=None, error=None):
    payload = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        payload["error"] = error
    else:
        payload["result"] = result
    return payload


def handle(core, req, server_version="0"):
    """One request -> `(response | None, after)`; `after` is a callable to run once the response is written (or None)."""
    if not isinstance(req, dict):
        return None, None
    method, msg_id = req.get("method"), req.get("id")
    params = req.get("params") if isinstance(req.get("params"), dict) else {}
    if msg_id is None:
        return None, None
    if method == "initialize":
        result = core.initialize(params)
        result.update({"protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL, "capabilities": {"tools": {}},
                       "serverInfo": {"name": SERVER_NAME, "version": server_version}})
        return _reply(msg_id, result), core.after_initialize
    if method == "tools/list":
        return _reply(msg_id, {"tools": core.tools()}), None
    if method == "tools/call":
        name, arguments = params.get("name"), params.get("arguments")
        try:
            return _reply(msg_id, core.call(name, arguments if isinstance(arguments, dict) else {})), None
        except UnknownTool:
            return _reply(msg_id, error={"code": -32601, "message": "Unknown tool: %s" % name}), None
        except Exception as exc:                                                            # noqa: BLE001 - surfaced to the model, never swallowed
            return _reply(msg_id, {"content": [{"type": "text", "text": "ERROR (%s): %s: %s" % (name, type(exc).__name__, exc)}], "isError": True}), None
    if method == "ping":
        return _reply(msg_id, {}), None
    return _reply(msg_id, error={"code": -32601, "message": "Unknown method: %s" % method}), None


def serve(core, instream, outstream, server_version="0"):
    """Read requests from `instream` until EOF, writing each response to `outstream`; returns 0."""
    lock = threading.Lock()

    def write(payload):
        with lock:
            outstream.write(json.dumps(payload, ensure_ascii=False) + "\n")
            outstream.flush()

    for line in instream:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        try:
            response, after = handle(core, req, server_version)
        except Exception as exc:                                                            # noqa: BLE001 - one bad request never ends the server
            msg_id = req.get("id") if isinstance(req, dict) else None
            response, after = (_reply(msg_id, error={"code": -32603, "message": str(exc)}) if msg_id is not None else None), None
        if response is not None:
            write(response)
        if after is not None:
            try:
                after()
            except Exception as exc:                                                        # noqa: BLE001
                print("jobsearch-core: could not start the start-up jobs: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
    return 0
