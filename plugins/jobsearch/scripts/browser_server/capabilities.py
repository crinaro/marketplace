"""The capability map of jobsearch-browser: the 14 tools an agent is offered, and what each becomes for Playwright MCP (design-
jobsearch-harness-neutral.md section 4.2; criterion B5b of group jobsearch-0.103.0).

THE ALLOWLIST IS THIS TABLE. A name that is not a key of `CAPABILITIES` is refused by `refusals.decide`, whatever Playwright MCP offers:
`browser_evaluate`, `browser_run_code_unsafe`, `browser_fill_form`, `browser_file_upload`, `browser_drag`, `browser_drop`,
`browser_select_option`, `browser_handle_dialog`, `browser_route`, the whole storage family (`browser_storage_state`,
`browser_set_storage_state`, `browser_cookie_*`, `browser_localstorage_*`, `browser_sessionstorage_*`), `browser_mouse_*` and every other
`--caps` family are NEVER listed and refused if called by name. The proxy's own `browser_storage_state` call (the write-back) does not
go through this map: it is made by the proxy, never on an agent's behalf (`proxy.Proxy.request_state`).

Every tool takes `lane`, an enum of the four browsing agents' names (section 4.4); a call with none, or another, is refused by the
proxy. MCP carries no caller identity, so this is isolation and not a control: every lane has the same refusals.

`forward(tool, args)` turns an accepted call into `(Playwright tool, Playwright arguments)`:
  - only the arguments a capability DECLARES are forwarded (an undeclared one, `filename`, `target` on a screenshot, `isolatedContext`,
    is refused, naming it): `filename` would write a file anywhere, a screenshot `target` can be a selector;
  - `ref` becomes Playwright's `target` (the proxy hands `forward` the normalised address the rule checked, `refusals.normalize_url`);
  - `page_screenshot` always sends `scale: css`, which Playwright MCP 0.0.87 requires (MEASURED, scratch run 2026-12-20).
  - `page_close` is Playwright's own tab close, which the proxy repeats until no tab is left (`proxy.close_page`). It is not
    `browser_close`, which ends the browser and is sent by the proxy alone, when it releases a lane.

`page_script` is the one tool that is not a Playwright tool by another name: it takes the NAME of one of jobsearch's own page scripts
(`page_scripts.NAMES`, an enum), and `forward` turns the name into Playwright's `browser_evaluate` with the SERVER's text of that script
(`page_scripts.function_for`) and no other argument. The agent never sends script text; `browser_evaluate` itself stays refused by name.

`CAPABILITIES` lives here and the generator (B9, a later launch) reads it: a capability with no mapping fails that build.

Python 3.9+, standard library only.
"""

from collections import namedtuple

from browser_server import page_scripts
from browser_server.notready import NotReady

LANES = ("board-sweeper", "jd-reader", "linkedin-runner", "opportunity-researcher")
LANE_DESCRIPTION = "Your own name: the browsing agent whose browser this is. Each agent has its own lane."
SERVER_NAME = "jobsearch-browser"

_STR = {"type": "string"}
_NUM = {"type": "number"}
_BOOL = {"type": "boolean"}


class ArgRefused(NotReady):
    """An argument the capability does not declare."""


Capability = namedtuple("Capability", "playwright description properties required fixed", defaults=({}, (), {}))


CAPABILITIES = {
    "page_open": Capability("browser_navigate", "Open an http or https address and read the page. Boards the candidate opens "
                            "themselves are refused.", {"url": _STR}, ("url",)),
    "page_read": Capability("browser_snapshot", "Read the page now: its accessibility snapshot, with a ref on each element."),
    "page_find": Capability("browser_find", "Find text (or a regular expression) in the page snapshot.",
                            {"text": _STR, "regex": _STR, "maxResults": _NUM}),
    "click": Capability("browser_click", "Click an element by its snapshot ref. Send, connect, apply and similar controls are refused.",
                        {"ref": _STR, "element": _STR, "doubleClick": _BOOL}, ("ref",)),
    "hover": Capability("browser_hover", "Hover an element by its snapshot ref.", {"ref": _STR, "element": _STR}, ("ref",)),
    "type_text": Capability("browser_type", "Type text into an element by its snapshot ref. Never submits.",
                            {"ref": _STR, "text": _STR, "element": _STR, "slowly": _BOOL}, ("ref", "text")),
    "press_key": Capability("browser_press_key", "Press a key that moves, scrolls or edits (PageDown, the arrows, Escape, Tab, Backspace, ...). Enter, Space and every other key are refused.", {"key": _STR}, ("key",)),
    "wait_for": Capability("browser_wait_for", "Wait for text to appear or disappear, or for a time (seconds).",
                           {"time": _NUM, "text": _STR, "textGone": _STR}),
    "tabs": Capability("browser_tabs", "List, open, select or close tabs.",
                       {"action": {"type": "string", "enum": ["list", "new", "close", "select"]}, "index": _NUM, "url": _STR}, ("action",)),
    "page_back": Capability("browser_navigate_back", "Go back one page."),
    "page_close": Capability("browser_tabs", "Close the page.", {}, (), {"action": "close"}),
    "page_resize": Capability("browser_resize", "Resize the browser window.", {"width": _NUM, "height": _NUM}, ("width", "height")),
    "page_script": Capability("browser_evaluate", "Run one of jobsearch's own page scripts on the page by NAME and get its result as one line of JSON. "
                              "The text is the server's: you never send script text.",
                              {"script": {"type": "string", "enum": list(page_scripts.NAMES)}}, ("script",)),
    "page_screenshot": Capability("browser_take_screenshot", "Take a screenshot of the page.",
                                  {"fullPage": _BOOL, "type": {"type": "string", "enum": ["png", "jpeg", "webp"]}}, (), {"scale": "css"}),
}
_ALIASES = {"target": "ref"}   # Playwright's own name for the element argument, accepted so a selector is refused by NAME


def names():
    return tuple(CAPABILITIES)


def tool_specs():
    """The `tools/list` result's tools: every capability, each with the `lane` argument required. Listed whatever the state of
    Node, the runtime or the saved sign-in: an empty catalog is never the signal (design 4.1)."""
    specs = []
    for name, cap in CAPABILITIES.items():
        properties = {"lane": {"type": "string", "enum": list(LANES), "description": LANE_DESCRIPTION}}
        properties.update(cap.properties)
        specs.append({"name": name, "description": cap.description,
                      "inputSchema": {"type": "object", "properties": properties, "required": ["lane"] + list(cap.required),
                                      "additionalProperties": False}})
    return specs


def forward(tool, args):
    """(Playwright tool, Playwright arguments) for an accepted call. Raises `ArgRefused` for an undeclared argument."""
    cap = CAPABILITIES[tool]
    out = dict(cap.fixed)
    for key, value in (args or {}).items():
        if key == "lane":
            continue
        if _ALIASES.get(key) in cap.properties:
            key = _ALIASES[key]
        if key not in cap.properties:
            raise ArgRefused("REFUSED by jobsearch-browser: %s takes no argument %r (it takes: %s)" % (
                tool, str(key)[:40], ", ".join(["lane"] + sorted(cap.properties))))
        out["target" if key == "ref" else key] = value
    if tool == "page_script":
        try:
            return cap.playwright, {"function": page_scripts.function_for(out.get("script"))}
        except (KeyError, TypeError):
            raise ArgRefused("REFUSED by jobsearch-browser: page_script runs only a script of jobsearch's own, by name (%s), not %r" % (
                ", ".join(page_scripts.NAMES), str(out.get("script"))[:40]))
    return cap.playwright, out
