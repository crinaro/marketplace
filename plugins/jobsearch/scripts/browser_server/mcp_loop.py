"""The MCP server loop of jobsearch-browser: JSON-RPC 2.0 over stdio, one JSON object per line (design-jobsearch-harness-neutral.md
section 4.1; criterion B5b of group jobsearch-0.103.0). What a call does is `proxy.py`.

  initialize            answers the client's protocol version, the `tools` capability and the server's name, and records the client's
                        name (`notready.CLIENT`), so a Windows NOT READY line names the program to restart (dev 1237).
  tools/list            ALWAYS lists the 14 tools (`capabilities.tool_specs`), whatever the state of Node, the runtime or the saved
                        sign-in: each call then answers its own NOT READY line. An empty catalog is never the signal.
  tools/call            runs on its own thread, so one slow page never holds up another lane's call, and in its lane's queue (`proxy.arrive`),
                        so one agent's parallel calls run in the order they arrived; its answer is always a result
                        (`isError` for a refusal or a NOT READY), never a JSON-RPC error and never silence.
  anything else         ping is answered; a notification (no id) never is; an unknown method is a -32601 error.

A tick thread asks the proxy every few seconds for the periodic write-back (every 2 minutes per open lane). When stdin closes the loop
waits briefly for calls in flight, then the proxy writes every lane's refreshed sign-in back and stops every lane's whole process tree.

Every write to stdout holds one lock (a reply from a call thread never interleaves with another's). stdio is reconfigured by the entry
point (`jobsearch_browser.py`) before anything is read.

Python 3.9+, standard library only.
"""

import json
import threading

from browser_server import capabilities, notready

TICK_S = 5.0
DRAIN_S = 10.0
SERVER_VERSION = "0.1.0"
DEFAULT_PROTOCOL = "2025-06-18"


class Server:
    def __init__(self, proxy, stdout, tick_s=TICK_S, drain_s=DRAIN_S):
        self.proxy, self.out, self.tick_s, self.drain_s = proxy, stdout, tick_s, drain_s
        self.out_lock, self.threads, self.stopping = threading.Lock(), [], threading.Event()

    def send(self, payload):
        line = json.dumps(payload) + "\n"
        with self.out_lock:
            self.out.write(line)
            self.out.flush()

    def respond(self, mid, result=None, error=None):
        payload = {"jsonrpc": "2.0", "id": mid}
        payload["error" if error is not None else "result"] = error if error is not None else result
        self.send(payload)

    def call_tool(self, mid, params, ticket):
        try:
            with ticket:
                content, is_error = self.proxy.call(params.get("name"), params.get("arguments"))
        except Exception as exc:   # noqa: BLE001 - never silence
            content, is_error = [{"type": "text", "text": "ERROR (jobsearch-browser): %s" % type(exc).__name__}], True
        self.respond(mid, {"content": content, "isError": bool(is_error)})

    def handle(self, req):
        if not isinstance(req, dict):
            return
        method, mid, params = req.get("method"), req.get("id"), req.get("params") or {}
        if mid is None:
            return   # a notification: never answered
        if method == "initialize":
            info = params.get("clientInfo") if isinstance(params, dict) else None
            notready.CLIENT["name"] = info.get("name") if isinstance(info, dict) else None
            self.respond(mid, {"protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL, "capabilities": {"tools": {}},
                               "serverInfo": {"name": capabilities.SERVER_NAME, "version": SERVER_VERSION}})
        elif method == "tools/list":
            self.respond(mid, {"tools": capabilities.tool_specs()})
        elif method == "tools/call":
            params = params if isinstance(params, dict) else {}
            thread = threading.Thread(target=self.call_tool, args=(mid, params, self.proxy.arrive(params.get("arguments"))), daemon=True)
            self.threads = [t for t in self.threads if t.is_alive()] + [thread]
            thread.start()
        elif method == "ping":
            self.respond(mid, {})
        else:
            self.respond(mid, error={"code": -32601, "message": "Unknown method: %s" % method})

    def ticker(self):
        while not self.stopping.wait(self.tick_s):
            self.proxy.tick()

    def serve(self, stdin):
        """Read requests until `stdin` closes, then drain, write back and stop every lane."""
        self.proxy.refresh_status(force=True)
        threading.Thread(target=self.ticker, daemon=True).start()
        try:
            for line in stdin:
                if not line.strip():
                    continue
                try:
                    req = json.loads(line)
                except ValueError:
                    continue
                try:
                    self.handle(req)
                except Exception as exc:   # noqa: BLE001
                    if isinstance(req, dict) and req.get("id") is not None:
                        self.respond(req["id"], error={"code": -32603, "message": str(exc)[:200]})
        finally:
            for thread in list(self.threads):
                thread.join(self.drain_s)
            self.stopping.set()
            self.proxy.shutdown()
        return 0
