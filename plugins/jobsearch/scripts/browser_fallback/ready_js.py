"""The wait-for-content scripts and the numbers they are rendered from (jobsearch 0.103.0, P1; moved unedited out of `page_ready.py`, which is an entry point: nothing may import an entry point, and
`browser_server/page_scripts.py` must hold these texts to run them by name).

`READY_JS[kind]` is the script `page_scripts` runs through `jobsearch-browser`'s `page_script` tool for a step kind; `page_ready.py` re-exports every name here, and its strict `verdict` reads what the script returns. The template, the
polling shape and why a timer and never a frame are in `page_ready.py`'s docstring (public #858, design-browser-fallback.md section 5); this module changes none of them.

Python 3.9+. Standard library only.
"""

import json

from browser_fallback.ready_content import ABOUT_MIN, RESULTS_MIN, render_content

# The polling shape. POLLS x GAP_MS is the nominal bound; HIDDEN_BOUND_MS is the same chain with each timer rounded
# up to a whole second, which is what a hidden page does (Chrome timer throttling). `test_page_ready.py::poll_bound`
# pins POLLS <= 4, POLLS * GAP_MS <= 10000 and HIDDEN_BOUND_MS <= 12000.
POLLS = 4
GAP_MS = 2500
NOMINAL_BOUND_MS = POLLS * GAP_MS
HIDDEN_BOUND_MS = POLLS * (-(-GAP_MS // 1000) * 1000)

# The only identifiers READY_JS may reference. Documentation the test's own failure message can point back to;
# `test_checks.py::ReadyJsAllowlist` derives what the constant really contains, by regex, and checks it.
ALLOWED_CALLS = ("document.readyState", "document.querySelector", "document.body", "innerText",
                 "setTimeout", "Promise",
                 # 0.94.0 (dev 1064): the two content kinds of `browser_fallback/ready_content.py`, read-only
                 "document.querySelectorAll", "getAttribute", "closest", "parentElement", "children", "textContent")

# ⭐ THE SINGLE SOURCE OF SELECTORS. kind -> {"SEL": CSS selector or None (read `body`), "MIN": characters}.
# The kinds are the step kinds of design §4.1. SEL is None for every kind at release: see the module docstring.
STEP_READY = {
    "posting-read": {"SEL": None, "MIN": 200},
    "linkedin-surface": {"SEL": None, "MIN": 200},
    "board-sweep": {"SEL": None, "MIN": 200},
    "research-render": {"SEL": None, "MIN": 200},
    "profile-read": {"SEL": None, "MIN": 200},
}

# 0.94.0 (dev 1064, N11, N12): the two kinds that decide by content. `CHECK` names the content check of `browser_fallback/ready_content.py`; the numbers live there.
CONTENT_READY = {
    "posting-read-linkedin": {"CHECK": "posting-about", "MIN": ABOUT_MIN},
    "linkedin-results": {"CHECK": "results-cards", "MIN": RESULTS_MIN},
}
CONTENT_KINDS = tuple(CONTENT_READY)

# The template. `@@SEL@@`, `@@MIN@@`, `@@GAP@@` and `@@POLLS@@` are the only holes; `render()` fills them and
# nothing else. Byte-equal to design §5 once rendered with SEL = null.
READY_JS_TEMPLATE = """(async () => {
  const SEL = @@SEL@@, MIN = @@MIN@@, GAP = @@GAP@@, POLLS = @@POLLS@@;
  const len = () => { const el = SEL ? document.querySelector(SEL) : document.body;
                      return el ? (el.innerText || '').trim().length : -1; };
  let prev = -2;
  for (let i = 0; i < POLLS; i++) {
    const n = len();
    if (document.readyState === 'complete' && n >= MIN && n === prev) return {ready: true, chars: n};
    prev = n;
    await new Promise(r => setTimeout(r, GAP));
  }
  const n = len();
  return n >= MIN && n === prev && document.readyState === 'complete'
    ? {ready: true, chars: n} : {ready: false, chars: n, state: document.readyState};
})()"""


def render(sel, min_chars, gap_ms=GAP_MS, polls=POLLS):
    """The template with its four holes filled. `sel` is a CSS selector string or None; it is emitted as a JSON
    string literal, so no character of it can end the literal or open a statement. `ValueError` on a `sel` that is
    neither, and on a non-int or non-positive number: a typo must be loud, not rendered."""
    if sel is not None and not isinstance(sel, str):
        raise ValueError("SEL must be a string or None, not %r" % (sel,))
    for name, val in (("MIN", min_chars), ("GAP", gap_ms), ("POLLS", polls)):
        if isinstance(val, bool) or not isinstance(val, int) or val < 1:
            raise ValueError("%s must be a positive int, not %r" % (name, val))
    out = READY_JS_TEMPLATE
    for hole, text in (("@@SEL@@", "null" if sel is None else json.dumps(sel)),
                       ("@@MIN@@", str(min_chars)), ("@@GAP@@", str(gap_ms)), ("@@POLLS@@", str(polls))):
        out = out.replace(hole, text)
    return out


_BUILT = {}


def scripts():
    """READY_JS: step kind -> the script `page_script` runs for it. Rendered from STEP_READY and CONTENT_READY on the first call, so the two cannot disagree and importing this module renders nothing
    (segmentation rule G3). Every caller gets the SAME dict, so `page_ready.READY_JS` and the server's copy cannot drift."""
    if not _BUILT:
        built = {kind: render(spec["SEL"], spec["MIN"]) for kind, spec in STEP_READY.items()}
        built.update({kind: render_content(spec["CHECK"], spec["MIN"], GAP_MS, POLLS) for kind, spec in CONTENT_READY.items()})
        _BUILT.update(built)
    return _BUILT
