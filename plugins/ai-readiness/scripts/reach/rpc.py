"""The helper's wire: JSON-RPC 2.0, one message to a line, over byte streams (design 1, 3.5, 4.2, 5.1).

Built to MCP revision 2025-11-25. `initialize` is answered with the one version supported here, never with the client's
own; `server/discover` and every other unknown method are answered "method not found", which is how a client of a later
revision falls back. A message with no id is a notification and is never answered. `tools/list` comes from the table the
caller passes, each tool declaring the result size and, for a person's act, that the host must ask on every call.
`tools/call` hands the name, the arguments and the call's own `_meta` to one handler that returns the result's text.

What may reach the model is fixed here: nothing but the handler's own text or a fixed code. An exception is never put into
a message and nothing is ever written to the error output. Input is read as strict UTF-8 JSON of bounded size, depth and
number length, with no key twice and no number that is not finite. One message is handled at a time; the end of input ends
the loop. Everything is bytes, so line ends are never translated, and output is ASCII with `\\n` only.
"""

import json
import re
from collections import namedtuple

from reach.refusal import Refusal

PROTOCOL = "2025-11-25"
LINE_BYTES = 1 << 20
DESCRIPTION_CHARACTERS = 4096
TOOLS_LISTED = 20
DIGITS = 100
JSON_DEPTH = 32
RESULT_CHARACTERS, RESULT_BYTES, RESULT_SIZE_DECLARED = 12000, 16000, 20000
TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{1,59}\Z")
META_SIZE = "anthropic/maxResultSizeChars"
META_PROMPT = "anthropic/requiresUserInteraction"
ID_CHARACTERS = 200

PARSE_ERROR, INVALID_REQUEST, NO_METHOD, INVALID_PARAMS, INTERNAL = -32700, -32600, -32601, -32602, -32603
MESSAGES = {
    PARSE_ERROR: "Parse error",
    INVALID_REQUEST: "Invalid request",
    NO_METHOD: "Method not found",
    INVALID_PARAMS: "Invalid params",
    INTERNAL: "Internal error",
}
INTERNAL_CODE = "internal_error"

TOKEN = re.compile(r'\\.|["\[\]{}]', re.DOTALL)

ToolSpec = namedtuple("ToolSpec", "name description schema interactive")


# strict input


def _once(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key twice")
    return found


def _whole_number(digits):
    if len(digits) > DIGITS:
        raise ValueError("too many digits")
    return int(digits)


def _real_number(digits):
    if len(digits) > DIGITS:
        raise ValueError("too many digits")
    value = float(digits)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("not finite")
    return value


def _constant(name):
    raise ValueError(name)


def check_depth(text, limit):
    """Refuse a text nested deeper than `limit`, counting brackets outside strings, before any parser runs."""
    depth, quoted = 0, False
    for found in TOKEN.finditer(text):
        mark = found.group()
        if mark == '"':
            quoted = not quoted
        elif quoted or len(mark) == 2:
            continue
        elif mark in "[{":
            depth += 1
            if depth > limit:
                raise Refusal("json_too_deep")
        else:
            depth -= 1


def parse(data, limit=LINE_BYTES):
    """One message's bytes as JSON, or `not_json`: strict UTF-8, no byte past `limit`, no key twice, no constant such as NaN,
    no number of more than `DIGITS` digits or beyond a double, no nesting beyond the depth cap."""
    if len(data) > limit:
        raise Refusal("line_too_long")
    try:
        text = data.decode("utf-8", "strict")
        check_depth(text, JSON_DEPTH)
        return json.loads(text, object_pairs_hook=_once, parse_int=_whole_number, parse_float=_real_number,
                          parse_constant=_constant)
    except Refusal:
        raise
    except (ValueError, RecursionError):
        raise Refusal("not_json") from None


# the reply


def _line(message):
    """One reply as bytes: compact, ASCII, one line."""
    return json.dumps(message, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


def _failure(request_id, code):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": MESSAGES[code]}}


def _success(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _valid_id(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, str) and len(value) <= ID_CHARACTERS


def _tool_listing(spec):
    """One tool as the host lists it."""
    meta = {META_SIZE: RESULT_SIZE_DECLARED}
    if spec.interactive:
        meta[META_PROMPT] = True
    return {"name": spec.name, "description": spec.description, "inputSchema": spec.schema, "_meta": meta}


def _table(tools):
    """The tools as listed, or `tool_table_invalid`: plain names once each, a described tool, a schema of an object."""
    listed, seen = [], set()
    for spec in tools:
        if not isinstance(spec, ToolSpec) or not isinstance(spec.name, str) or not TOOL_NAME.match(spec.name):
            raise Refusal("tool_table_invalid", why="a name")
        if spec.name in seen:
            raise Refusal("tool_table_invalid", why="a name twice")
        ok = (isinstance(spec.description, str) and 0 < len(spec.description) <= DESCRIPTION_CHARACTERS
              and isinstance(spec.schema, dict) and spec.schema.get("type") == "object"
              and isinstance(spec.interactive, bool))
        if not ok:
            raise Refusal("tool_table_invalid", why="a description, schema or flag", name=spec.name)
        seen.add(spec.name)
        listed.append(_tool_listing(spec))
    if not listed or len(listed) > TOOLS_LISTED:
        raise Refusal("tool_table_invalid", why="how many")
    try:
        _line(listed)
    except (TypeError, ValueError):
        raise Refusal("tool_table_invalid", why="not JSON") from None
    return listed


class Server:
    """`Server(name, version, tools, handler)`: `handler(name, arguments, meta)` returns a tool's result as text.

    `tools` is a list of `ToolSpec`. A handler that raises is answered with a fixed text: "refused: " and the code of a
    `Refusal` (or its own fixed sentence), or `internal_error` for anything else. Nothing of the exception is kept.
    """

    def __init__(self, name, version, tools, handler):
        if not (isinstance(name, str) and isinstance(version, str) and name and version):
            raise Refusal("tool_table_invalid", why="the server's name")
        self._info = {"name": name, "version": version}
        self._listed = _table(tools)
        self._known = {item["name"] for item in self._listed}
        self._handler = handler
        self.initialized = False
        self.client = {}

    def handle_bytes(self, data):
        """One line's bytes (no line end) to the reply's bytes, or None when nothing is to be sent."""
        try:
            message = parse(data)
        except Refusal:
            return _line(_failure(None, PARSE_ERROR))
        try:
            reply = self.handle(message)
            return None if reply is None else _line(reply)
        except Exception:
            known = message.get("id") if isinstance(message, dict) else None
            return _line(_failure(known if _valid_id(known) else None, INTERNAL))

    def handle(self, message):
        """One message as an object to the reply as an object, or None."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _failure(None, INVALID_REQUEST)
        if "id" not in message:
            return None
        request_id, method = message["id"], message.get("method")
        if not _valid_id(request_id):
            return _failure(None, INVALID_REQUEST)
        if not isinstance(method, str):
            return None if ("result" in message or "error" in message) else _failure(request_id, INVALID_REQUEST)
        params = message.get("params", {})
        if not isinstance(params, dict):
            return _failure(request_id, INVALID_PARAMS)
        return self._answer(request_id, method, params)

    def _answer(self, request_id, method, params):
        if method == "ping":
            return _success(request_id, {})
        if method == "initialize":
            return self._initialize(request_id, params)
        if method not in ("tools/list", "tools/call"):
            return _failure(request_id, NO_METHOD)
        if not self.initialized:
            return _failure(request_id, INVALID_REQUEST)
        if method == "tools/list":
            return _success(request_id, {"tools": self._listed})
        return self._call(request_id, params)

    def _initialize(self, request_id, params):
        if self.initialized:
            return _failure(request_id, INVALID_REQUEST)
        if not isinstance(params.get("protocolVersion"), str):
            return _failure(request_id, INVALID_PARAMS)
        self.initialized = True
        self.client = params["clientInfo"] if isinstance(params.get("clientInfo"), dict) else {}
        return _success(request_id, {"protocolVersion": PROTOCOL, "capabilities": {"tools": {"listChanged": False}},
                                     "serverInfo": dict(self._info)})

    def _call(self, request_id, params):
        name, arguments, meta = params.get("name"), params.get("arguments", {}), params.get("_meta", {})
        if not isinstance(name, str) or name not in self._known or not isinstance(arguments, dict) \
                or not isinstance(meta, dict):
            return _failure(request_id, INVALID_PARAMS)
        try:
            text, failed = self._checked(self._handler(name, arguments, meta)), False
        except Refusal as refusal:
            text, failed = refusal.said or "refused: " + refusal.code, True
        except Exception:
            text, failed = "refused: " + INTERNAL_CODE, True
        return _success(request_id, {"content": [{"type": "text", "text": text}], "isError": failed})

    @staticmethod
    def _checked(text):
        """The handler's text if it is text that fits what a result may be; else a refusal, which becomes a fixed code."""
        if not isinstance(text, str):
            raise Refusal("result_not_text")
        try:
            size = len(text.encode("utf-8", "strict"))
        except UnicodeEncodeError:
            raise Refusal("result_not_utf8") from None
        if len(text) > RESULT_CHARACTERS or size > RESULT_BYTES:
            raise Refusal("result_too_long")
        return text


# the loop


def read_line(reader, limit=LINE_BYTES):
    """The next line's bytes without its end; None at the end of input; False for a line over `limit`, which is read to its end."""
    chunk = reader.readline(limit + 1)
    if not chunk:
        return None
    if chunk.endswith(b"\n"):
        chunk = chunk[:-1]
        return chunk if len(chunk) <= limit else False
    if len(chunk) <= limit:
        return chunk
    while chunk and not chunk.endswith(b"\n"):
        chunk = reader.readline(limit)
    return False


def serve(server, reader, writer, limit=LINE_BYTES):
    """Answer one line at a time until the input ends: 0 then, or 1 when the output cannot be written."""
    while True:
        line = read_line(reader, limit)
        if line is None:
            return 0
        if line is False:
            reply = _line(_failure(None, PARSE_ERROR))
        elif not line.strip():
            continue
        else:
            reply = server.handle_bytes(line)
        if reply is None:
            continue
        try:
            writer.write(reply)
            writer.flush()
        except (OSError, ValueError):
            return 1
