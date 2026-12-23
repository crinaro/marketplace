"""The refusal rule of jobsearch-browser (design-jobsearch-harness-neutral.md section 4.5; criterion B5b of group
jobsearch-0.103.0). The prototype is `scripts/probes/harness_neutral/p4_proxy.py`, read and not imported; its 24 vectors are
`tests/browser_server/test_refusals.py`.

`decide` is a PURE function: one call in, `Decision` out, nothing read from disk and nothing sent anywhere. The proxy applies it to
every `tools/call` BEFORE the call can reach Playwright MCP, so a refusal is the only thing the agent ever sees of a refused call.

  Allowlist, not denylist.   Only the tools in `capabilities.CAPABILITIES` pass. Every other name, Playwright's own included
                             (`browser_evaluate`, `browser_run_code_unsafe`, `browser_fill_form`, the storage and cookie families,
                             the coordinate clicks), is refused by name: each is a way around the ref check below. Playwright MCP
                             says of itself that it is "not a security boundary", so the boundary is here.
  A click is judged by the element its ref resolves to in the lane's last snapshot, AND by everything a click on it can activate:
  role, accessible name, and a link's `/url` of
    the element itself;
    what it sits IN, when a click there activates it too (it bubbles): an ancestor with a control role (`CONTROL_ROLES`), or a
    hand-made control, which is an element under `[cursor=pointer]` that holds no control of its own. A dialog, form, region, list,
    card or generic that only contains things is not judged, whatever its name says;
    what it HOLDS that is a control or is marked `[cursor=pointer]` (a click lands on the element's centre, which may be that).
  The target must be a bare snapshot ref (`e12`). A CSS selector and an unresolvable ref are REFUSED (fail closed; jobsearch's old
  hook allowed what it could not resolve), and so is a click beneath a line the reader could not read.
  An element with NO accessible name is judged by the text beneath it (names, inline text, `- text:` lines): an outbound word
  refuses, text with a letter or digit in it allows, anything else is `nameless`. What `page_find` showed only part of is not judged
  safe: `page_read` shows it whole. `type_text` still refuses an element with no name.
  The words are jobsearch's own (the OUTBOUND_TERMINAL_VERBS of the click guard retired in 0.103.0, B7b, which this rule replaces) plus `submit` and `easy apply`.
  A manual-only host is refused on `page_open`, on `tabs` with a url, and on a click whose link points there, through
  `board_hosts.blocked_channel`: the one definition triage, `record.py` and the old guard share.
  Keys and typing never press or submit: `press_key` takes only a key that moves, scrolls or edits (`SAFE_KEYS`, alone or with Shift).
  Enter, Space (it presses the focused button), a raw line break (Playwright reads it as Enter), a character and every other chord are
  refused. `type_text` refuses `submit` and any line break or tab in the text (typed `slowly`, each is a key press).

WHAT THE RULE CANNOT SEE (declared, never implied): a page that acts on a moving or editing key, or submits on a plainly named control, a site
that relabels "Apply", a button whose click navigates to a board (only a link's `/url` is read), a redirect onto a board, a click
handler with neither a control role nor a pointer cursor, a label that is only in an image or elsewhere on the page
(`aria-labelledby`), and a page whose accessibility tree differs from its DOM (`aria-owns`).

Python 3.9+, standard library only. Every refusal is a `Decision` with a CODE (the log's only vocabulary: no page text is logged) and a
WHY (what the agent is told; it may name the element, which the agent already sees).
"""

import re
from typing import NamedTuple
from urllib.parse import urljoin, urlsplit

import board_hosts
from browser_server import capabilities, page_scripts, snapshot

OUTBOUND_VERBS = ("send", "connect", "invite", "apply", "share", "post", "inmail", "submit")
OUTBOUND_PHRASES = ("submit application", "easy apply")
_VERB_RE = re.compile(r"\b(?:send|connect|invite|apply|share|post|inmail|submit)\w*\b", re.IGNORECASE)   # the verbs above, a test pins it
REF_PATTERN = r"(?:f\d+)?e\d+"
_REF_RE = re.compile(r"^%s$" % REF_PATTERN)
SUBMIT_KEYS = ("enter", "numpadenter", "\n", "\r")
SAFE_KEYS = frozenset(("pagedown", "pageup", "home", "end", "arrowdown", "arrowup", "arrowleft", "arrowright", "escape", "tab", "backspace", "delete"))
# The roles a click activates. A container role (dialog, form, region, list, group, generic, main, ...) is not one.
CONTROL_ROLES = frozenset(("button", "link", "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "option", "checkbox", "radio",
                           "switch", "treeitem"))
REF_TOOLS = ("click", "hover", "type_text")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_HOST_PORT = re.compile(r"^[A-Za-z0-9.\-]+:\d+(/|$)")

ALLOW, REFUSE = "allow", "refuse"
# The codes a refusal can carry: what the decision log records instead of any page text.
CODES = ("allowlist", "scheme", "manual-host", "submit", "enter", "selector", "unresolved", "nameless", "outbound", "script", "key")


class Decision(NamedTuple):
    verdict: str
    code: str
    why: str
    ref: str = ""
    role: str = ""
    host: str = ""


def normalize_url(url):
    """The address a navigation will really open: space dropped, `\\` read as `/` (a browser does), `https://` supplied when no
    scheme is given (the tool's own default). The proxy forwards THIS string, so what was checked is what opens. None for a
    non-string or an empty one."""
    if not isinstance(url, str) or not url.strip():
        return None
    u = url.strip().replace("\\", "/")
    if u.startswith("//"):
        return "https:" + u
    if _SCHEME.match(u) and not _HOST_PORT.match(u):
        return u
    return "https://" + u


def outbound_name(name):
    """True when `name` names a third-party-directed, outbound-terminal control. Errs toward false positives: a refused click
    is noticed at once, a sent message is not undone."""
    text = (name or "").lower()
    return bool(_VERB_RE.search(text)) or any(p in text for p in OUTBOUND_PHRASES)


def _refuse(code, why, **kw):
    return Decision(REFUSE, code, why, **kw)


def _allow(why, **kw):
    return Decision(ALLOW, "", why, **kw)


def _blocked(url, channels):
    return board_hosts.blocked_channel(url, channels() if callable(channels) else channels)


def _open_decision(url, channels, label):
    """The decision for a call that would open `url` (page_open, tabs with a url)."""
    full = normalize_url(url)
    if full is None:
        return _refuse("scheme", "%s needs an http or https address" % label)
    scheme = urlsplit(full).scheme.lower()
    if scheme not in ("http", "https") or not board_hosts.host_of(full):
        return _refuse("scheme", "%s opens only http or https addresses with a host, not %r" % (label, scheme + ":"))
    channel = _blocked(full, channels)
    if channel is not None:
        host = board_hosts.host_of(full)
        return _refuse("manual-host", "host %s is a manual-only board (%s): the candidate opens it themselves, in their own "
                       "browser, and nothing here navigates to it" % (host, channel.get("id") or "a board channel"), host=host)
    return _allow("opens %s" % board_hosts.host_of(full), host=board_hosts.host_of(full))


def _below(node):
    """Every node under `node`, in document order."""
    todo = list(reversed(node.children))
    while todo:
        child = todo.pop()
        yield child
        todo.extend(reversed(child.children))


def _above(node):
    while node.parent is not None:
        node = node.parent
        yield node


def _texts(node):
    """The text an element with no name shows: its own inline text, then every name and text beneath it."""
    out = [node.value]
    for child in _below(node):
        out += [child.name, child.value]
    return [t for t in out if t]


def _outbound(node):
    """What `node` is known by when that is outbound, else None: its name, or with no name the text beneath it (read as separate
    words and as run together, since a label can be split between elements)."""
    if node.name:
        return node.name if outbound_name(node.name) else None
    texts = _texts(node)
    words = " ".join(texts)
    return words if outbound_name(words) or outbound_name("".join(texts)) else None


def _activates(node, pointer):
    """Whether a click that reaches `node` activates it: a control role, or a hand-made control (under a pointer cursor and holding
    no control of its own, which tells it from a card)."""
    return node.role in CONTROL_ROLES or (pointer and not any(c.role in CONTROL_ROLES for c in _below(node)))


def _unfinished(node):
    """A `page_find` sighting that does not show enough of `node` to judge it: no name, or a link whose address was cut off."""
    return node.partial and (not node.name or (node.role == "link" and not node.url))


def _manual(url, channels, page_url):
    """`(host, channel id)` when `url` points at a manual-only board, else None."""
    if not url:
        return None
    link = urljoin(page_url, url) if page_url else url
    channel = _blocked(link, channels)
    return None if channel is None else (board_hosts.host_of(link) or "", channel.get("id") or "a board")


def _reached(node):
    """What a click on `node` can activate, each with how to say it: itself, what it sits in, what it holds."""
    yield node, "is"
    for above in _above(node):
        if above.role is None or _activates(above, above.pointer or any(a.pointer for a in _above(above))):
            yield above, "sits inside"
    for held in _below(node):
        if held.role not in (None, "text") and _activates(held, held.pointer):
            yield held, "holds"


def _click_decision(ref, el, channels, page_url):
    """A click, judged by every sighting of the ref: any one of them refuses; it is allowed only if one shows it whole and labelled."""
    role = el.get("role") or ""
    seen = el.get("seen") or (snapshot.Node(role, el.get("name"), url=el.get("url")),)
    loaded = []

    def boards():
        if not loaded:
            loaded.append(channels() if callable(channels) else channels)
        return loaded[0]

    labelled = judged = False
    for node in seen:
        whole = not _unfinished(node) and not (node.partial and node.role not in CONTROL_ROLES)   # it may hold more than was shown
        for part, how in _reached(node):
            if part.role is None:
                return _refuse("unresolved", "ref %s sits under a snapshot line that could not be read, so what a click would reach "
                               "is unknown" % ref, ref=ref, role=role)
            label = _outbound(part)
            if label is not None:
                what = "is" if how == "is" else "(%s) %s" % (role, how)
                return _refuse("outbound", "ref %s %s %s %r, an outbound control: sending, connecting, applying and sharing are the "
                               "candidate's to do" % (ref, what, part.role, label[:120]), ref=ref, role=role)
            board = _manual(part.url, boards, page_url)
            if board is not None:
                what = "links to" if how == "is" else "%s a link to" % how
                return _refuse("manual-host", "ref %s %s manual-only host %s (%s)" % (ref, what, board[0], board[1]),
                               ref=ref, role=role, host=board[0])
            if how == "sits inside" and _unfinished(part):
                whole = False
        if node.name or any(c.isalnum() for t in _texts(node) for c in t):
            labelled = True
            judged = judged or whole
    if judged:
        return _allow("%s" % role, ref=ref, role=role)
    again = "; page_find shows only part of an element, so take a page_read" if any(n.partial for n in seen) else ""
    if not labelled:
        return _refuse("nameless", "ref %s (%s) has no accessible name and no text beneath it to judge, so it is refused%s" % (
            ref, role, again), ref=ref, role=role)
    return _refuse("unresolved", "ref %s (%s) cannot be judged from what was shown%s" % (ref, role, again), ref=ref, role=role)


def _target_decision(tool, args, refs, channels, page_url):
    target = str(args.get("ref") or args.get("target") or "")
    if not _REF_RE.match(target):
        return _refuse("selector", "target %r is not a bare snapshot ref (like e12); a selector is never accepted: take a page_read "
                       "and name a ref from it" % target[:60])
    el = (refs or {}).get(target)
    if el is None:
        return _refuse("unresolved", "ref %s is not in this lane's last snapshot; call page_read for a fresh one" % target, ref=target)
    role = el.get("role") or ""
    if tool == "hover":
        return _allow("hover on %s" % role, ref=target, role=role)
    if tool == "click":
        return _click_decision(target, el, channels, page_url)
    if not el.get("name"):
        return _refuse("nameless", "ref %s (%s) has no accessible name to judge, so it is refused" % (target, role), ref=target, role=role)
    if outbound_name(el["name"]):
        return _refuse("outbound", "ref %s is %s %r, an outbound control: sending, connecting, applying and sharing are the "
                       "candidate's to do" % (target, role, el["name"]), ref=target, role=role)
    board = _manual(el.get("url"), channels, page_url)
    if board is not None:
        return _refuse("manual-host", "ref %s links to manual-only host %s (%s)" % (target, board[0], board[1]),
                       ref=target, role=role, host=board[0])
    return _allow("%s" % role, ref=target, role=role)


def _script_decision(args, channels, page_url):
    """`page_script` (P1): the script must be one of jobsearch's own, BY NAME (`page_scripts.NAMES`; never text), and it runs only on a page that is not a
    manual-only board. A script judges and reads a page and clicks, types and navigates nothing, but a board the candidate opens themselves is not
    read by any tool here, and the page the lane is on may have been reached by a redirect or a click."""
    name = args.get("script")
    if not isinstance(name, str) or name not in page_scripts.NAMES:
        return _refuse("script", "page_script runs only a script of jobsearch's own, by name (%s), never script text; %r is not one" % (
            ", ".join(page_scripts.NAMES), str(name)[:40]))
    if page_url and _blocked(page_url, channels) is not None:
        host = board_hosts.host_of(page_url) or ""
        return _refuse("manual-host", "the page is on manual-only host %s: the candidate opens it themselves, and no script runs on it" % host, host=host)
    return _allow("runs %s" % name)


def _key_decision(key):
    """`press_key`: an allowlist, so a key nobody thought of is refused. The raw string is judged, never a tidied one."""
    parts = key.split("+")
    if parts[-1].strip(" ") in SUBMIT_KEYS:
        return _refuse("enter", "Enter can submit a form or send a message")
    if parts[-1] in SAFE_KEYS and all(p == "shift" for p in parts[:-1]):
        return _allow("press_key")
    return _refuse("key", "press_key takes only a key that moves, scrolls or edits (PageDown, PageUp, Home, End, the arrows, Escape, Tab, "
                   "Backspace, Delete), alone or with Shift: Space and other keys can press a focused button. Use type_text for text")


def decide(tool, args, refs, channels, page_url=None):
    """The `Decision` for one call. `tool` is a jobsearch-browser tool name, `args` its arguments (the lane already removed),
    `refs` the lane's last snapshot (`snapshot.parse`), `channels` the manual-channel list or a callable returning it (read only
    when a URL or a link has to be judged), and `page_url` the lane's current page (a relative link resolves against it)."""
    args = args or {}
    if tool not in capabilities.CAPABILITIES:
        what = "a Playwright tool jobsearch-browser never offers" if str(tool).startswith("browser_") else "not a jobsearch-browser tool"
        return _refuse("allowlist", "tool %s is %s (not on the allowlist)" % (str(tool)[:60], what))
    if tool == "page_script":
        return _script_decision(args, channels, page_url)
    if tool == "page_open":
        return _open_decision(args.get("url"), channels, "page_open")
    if tool == "tabs" and args.get("url"):
        return _open_decision(args.get("url"), channels, "tabs")
    if tool == "type_text" and args.get("submit"):
        return _refuse("submit", "typing with submit is an outbound act: type the text, then leave sending to the candidate")
    if tool == "type_text" and re.search(r"[\x00-\x1f\x7f\u2028\u2029]", str(args.get("text") or "")):
        return _refuse("submit", "the text holds a line break, tab or control character, which can submit a form or move to a button: type one plain line")
    if tool == "press_key":
        return _key_decision(str(args.get("key", "")).lower())
    if tool in REF_TOOLS:
        return _target_decision(tool, args, refs, channels, page_url)
    return _allow("%s" % tool)
