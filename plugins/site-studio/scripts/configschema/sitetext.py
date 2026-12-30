"""sitetext: `site.json` `text` (schema 13), the names the hand-page forms use, and the one test of whether a page uses such a form
(design-site-studio-handmade-sites section 6, dev 1274).

STABLE SIGNATURES:

  SiteConfig.text              -> {name: one plain line}, `{}` when the site has none. `{{text:<name>}}` prints it, escaped where it stands; no
                                  token in it is read and no character reference in it is decoded.
  text_check(data, col)        -> the checked object; every fault goes to the collector `col`.
  only_hand_made(data, key, col) -> False, with the refusal in `col`, when the site is a `portfolio` (the new keys are for hub and custom).
  FORM_RE                      what makes `{{...` one of the new forms: after optional spaces and one `#` or `/`, one of `part`, `menu`, `menuLinks`,
                                  `value`, `text`, `content` as a whole word. Every such place is read or refused by `pageparts.calls`, never text. On one line, as 0.18.0's gate
                                  looked for it: a `{{` whose word is on the next line passed there and stays text.
  uses_forms(cfg, text)        -> True when the hand-made page `text` is put together by `pageparts`; False means it takes 0.18.0's path, byte for
                                  byte: a portfolio site, a site below schema 13, or a page with none of the forms.
  first_form(text)             -> (the form as `{{part}}`, its line) of the first new form outside comments, or None.
  page_forms(cfg, files)       -> [(path, form, line)], one per `site/src` page of a hub or custom site that holds one: the schema-13 reasons of
                                  a tree. It leaves out the one spelling 0.18.0 let through, a space after the `#` or `/`: that page stays as it is
                                  below 13 and is refused from 13. A portfolio site has none: its pages are read as 0.18.0 read them, which refuses the forms.
  NAME_RE, PART_NAME_RE        a value, a site text or a menu; and a part.

Standard library and this package only: `pageparts` imports this module, never the other way."""

import re

from configschema.diagnostics import SiteConfigError
from configschema.frontmatter import _expanded_file, _text_of
from configschema.valuecheck import _bad, _one_line

NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
PART_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
NAME_RULE = "letters, digits, - and _, starting with a letter"
FORM_RE = re.compile(r"\{\{[^\S\n]*([#/]?)[^\S\n]*(part|menuLinks|menu|value|text|content)(?![A-Za-z0-9_])")
_FORM_REFUSED_BY_180 = re.compile(r"\{\{[^\S\n]*([#/]?)(part|menuLinks|menu|value|text|content)(?![A-Za-z0-9_])")
CONTROL_RE = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")      # none may stand in a value or a site text: each is one plain line
# What the build takes out of a page before it reads a token (`building.tokens.strip_html_comments`, held equal by `test_sitetext`).
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_STYLE_BLOCK = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.S | re.I)


def _blank(m):
    return re.sub(r"[^\n]", " ", m.group(0))


def uses_forms(cfg, text):
    """See the module docstring."""
    return cfg.siteKind != "portfolio" and cfg.schema >= 13 and first_form(text) is not None


def first_form(text, form=FORM_RE):
    """See the module docstring."""
    if "{{" not in text:
        return None
    text = _HTML_COMMENT.sub(_blank, text.replace("\r\n", "\n").replace("\r", "\n"))
    text = _STYLE_BLOCK.sub(lambda m: m.group(1) + _CSS_COMMENT.sub(_blank, m.group(2)) + m.group(3), text)
    m = form.search(text)
    return ("{{%s%s}}" % (m.group(1), m.group(2)), text.count("\n", 0, m.start()) + 1) if m else None


def page_forms(cfg, files):
    """See the module docstring."""
    if cfg.siteKind == "portfolio":
        return []
    out = []
    for path in sorted(files or ()):
        if path.startswith("site/src/") and _expanded_file(path):
            found = first_form(_text_of(files[path]), _FORM_REFUSED_BY_180)
            if found:
                out.append((path,) + found)
    return out


def only_hand_made(data, key, col):
    """See the module docstring."""
    if data.get("siteKind", "portfolio") != "portfolio":
        return True
    col.add("site.json: '%s' is for a hub or custom site, whose pages are written by hand; a portfolio site's pages are generated" % key, key,
            "siteKind portfolio", "siteKind hub or custom", "remove '%s'" % key)
    return False


def plain_line(value, where):
    """One non-empty line of text with no control character; raises `SiteConfigError`. For a text, a menu label and its like."""
    value = _one_line(value, where)
    if CONTROL_RE.search(value):
        raise SiteConfigError("site.json: '%s' holds a control character" % where, path=where, found="a control character",
                              expected="one plain line of text", fix="write '%s' again with plain spaces" % where)
    return value


def named(raw, key, col):
    """[(name, value)] of the object `raw` whose names follow `NAME_RE`; every other name is refused in `col`."""
    if not isinstance(raw, dict):
        col.run(_bad, key, "an object", raw)
        return []
    out = []
    for name in raw:
        if NAME_RE.match(name):
            out.append((name, raw[name]))
        else:
            col.add("site.json: '%s' has the name %r; a name is %s" % (key, name, NAME_RULE), key, repr(name), NAME_RULE, "rename it")
    return out


def text_check(data, col):
    """See the module docstring."""
    out = {}
    for name, value in named(data["text"], "text", col):
        ok, line = col.run(plain_line, value, "text.%s" % name)
        if ok:
            out[name] = line
    if data["text"]:
        only_hand_made(data, "text", col)
    return out
