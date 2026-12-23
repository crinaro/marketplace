"""The page scripts jobsearch-browser runs BY NAME (design-jobsearch-harness-neutral.md sections 4.2, 4.5; criterion P1 of group
jobsearch-0.103.0; findings 2636, 2631).

WHY THIS EXISTS. Three browsing agents wait for a page's content, judge a LinkedIn page for an account warning and read the job ids of a
results page BY A SCRIPT that runs in the page, and a script's result is read by another script, never by the model. jobsearch-browser
offers no `browser_evaluate` (it is the way round every refusal in `refusals.py`), so those steps could not run. The answer is a tool,
`page_script`, that takes the NAME of one of jobsearch's own scripts: the server holds the text, sends Playwright's `browser_evaluate`
THAT TEXT AND NOTHING ELSE, and the agent can never send script text. A name outside `NAMES` is refused (`refusals.decide`, code
`script`); an argument `page_script` does not declare is refused by `capabilities.forward`; `browser_evaluate` by name stays refused.

THE TEXTS ARE NOT COPIED. Each name resolves to the constant where it lives: `browser_fallback/ready_js.py` (`READY_JS` by step kind;
moved out of `page_ready.py`, an entry point, which nothing may import: segmentation rule G5), `browser_fallback/page_warning.py`
(`script(kind)`) and `browser_fallback/link_read.py` (`LINKS_JS`). They are looked up at the call, not at import (rule G3).

THE RESULT. Playwright MCP 0.0.87 answers `browser_evaluate` with `### Result` then the value pretty-printed as JSON, then
`### Ran Playwright code` and the code it ran (MEASURED against the real pinned package, headless, a synthetic 127.0.0.1 page,
2026-12-21), or `### Error` and a stack with `isError`. `unwrap` hands the agent the value as one line of compact JSON, which is what
`page_ready.py --verdict|--decide`, `linkedin_sweep.py search-warning|page-warning` and `search_page.py links --result` parse; an error
is passed on as Playwright wrote it (their `--tool-error` / "the tool's own error text" path), and a result it cannot read is passed on
whole, which those scripts refuse as unparsable. Never a guess at a value.

Python 3.9+, standard library only.
"""

import json
import re

from browser_fallback import link_read, page_warning, ready_js

# name -> (the family, the key inside it). The names an agent body writes; `test_page_scripts.py` holds every name a body uses to this
# table and every name here to a body that uses it.
SOURCES = {
    "ready-board-sweep": ("ready", "board-sweep"),
    "ready-posting-read": ("ready", "posting-read"),
    "ready-posting-read-linkedin": ("ready", "posting-read-linkedin"),
    "ready-linkedin-results": ("ready", "linkedin-results"),
    "ready-profile-read": ("ready", "profile-read"),
    "ready-research-render": ("ready", "research-render"),
    "warning-results": ("warning", "results"),
    "warning-posting": ("warning", "posting"),
    "warning-reply": ("warning", "reply"),
    "links": ("links", ""),
}
NAMES = tuple(SOURCES)

_RESULT_RE = re.compile(r"^### Result\r?\n(.*?)(?:\r?\n### [A-Z][^\n]*)?\s*$", re.S)
_AFTER_RESULT = re.compile(r"\r?\n### Ran Playwright code")


def text_of(name):
    """The shipped script text of `name`. `KeyError` for a name that is not one of `NAMES`: never a lookup by anything else."""
    family, key = SOURCES[name]
    if family == "ready":
        return ready_js.scripts()[key]
    if family == "warning":
        return page_warning.script(key)
    return link_read.LINKS_JS


def function_for(name):
    """The `function` argument of Playwright's `browser_evaluate` for script `name`: an arrow function returning the script's own call, so a
    script that is an expression (every one is an immediately called function) is run and its promise awaited."""
    return "() => (" + text_of(name) + "\n)"


def unwrap(text):
    """The value a `browser_evaluate` answer carries, as one line of compact JSON; the text unchanged when it is not that shape (an error
    reads the same as Playwright wrote it, a surprise reads as itself). Never raises."""
    head = _AFTER_RESULT.split(text or "", 1)[0] if isinstance(text, str) else None
    match = _RESULT_RE.match(head) if head is not None else None
    if match is None:
        return text
    body = match.group(1).strip()
    try:
        return json.dumps(json.loads(body), ensure_ascii=False, separators=(",", ":"))
    except ValueError:
        return text
