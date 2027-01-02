"""checkskey: `site.json` `checks` (schema 14), the site's own commands that must pass before a publish (design-site-studio-full-site section 4.2,
dev 1293). This module reads the key. `deploying/ownchecks.py` runs the commands; nothing here starts one.

STABLE SIGNATURES:

  SiteConfig.checks            -> [{"name": one line, "run": [word, ...], "minutes": n}], [] when there are none; `minutes` is left out at its default
  checks_check(data, col)      -> the checked list; every fault goes to the collector `col`
  shown(check)                 -> the command as the person is shown it: a JSON list, so `["a b"]` and `["a", "b"]` never look alike
  minutes(check)               -> how long it may take"""

import json
import unicodedata

from configschema.configkeys import CHECK_COMMAND_MAX, CHECK_KEYS, CHECK_MINUTES, CHECK_MINUTES_DEFAULT, CHECKS_MAX
from configschema.valuecheck import _bad, _kind, _shown

NAME_MAX = 80


def shown(check):
    """See the module docstring."""
    return json.dumps(check["run"], ensure_ascii=False)


def minutes(check):
    """See the module docstring."""
    return check.get("minutes", CHECK_MINUTES_DEFAULT)


def _hides(text):
    """True when `text` holds a character a person would not see, or that changes how the rest of the line reads (categories C* and Zl, Zp)."""
    return any(unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") for c in text)


def _line_fault(value, where, most, col):
    """True, with the refusal in `col`, unless `value` is one visible line of at most `most` characters."""
    if not isinstance(value, str) or not value.strip():
        col.add("site.json: '%s' must be one line of text, got %s" % (where, "nothing" if isinstance(value, str) else _kind(value)), where, _kind(value),
                "one line of text", "write '%s' as one line" % where)
    elif _hides(value):
        col.add("site.json: '%s' holds a character that cannot be seen" % where, where, "a hidden character", "one plain line", "write '%s' again with plain characters" % where)
    elif len(value) > most:
        col.add("site.json: '%s' is %d characters long; the most is %d" % (where, len(value), most), where, "%d characters" % len(value), "at most %d" % most,
                "shorten it")
    else:
        return False
    return True


def _one(raw, i, col):
    """One checked entry, or None with its faults in `col`."""
    at, before = "checks[%d]" % i, len(col.problems)
    if not isinstance(raw, dict):
        col.run(_bad, at, "an object with name and run", raw)
        return None
    for key in raw:
        if key not in CHECK_KEYS:
            col.add("site.json: '%s' has the unknown key '%s'" % (at, key), at, _shown(key), "one of: " + ", ".join(CHECK_KEYS), "remove '%s'" % key)
    _line_fault(raw.get("name"), at + ".name", NAME_MAX, col)
    run = raw.get("run")
    if not isinstance(run, list) or not run:
        col.add("site.json: '%s.run' must be a list of words, such as [\"python3\", \"tools/check.py\"]" % at, at + ".run", _kind(run), "a list of words",
                "write the program and each of its arguments as its own text")
    elif not any([_line_fault(w, "%s.run[%d]" % (at, n), CHECK_COMMAND_MAX, col) for n, w in enumerate(run)]) and len(shown(raw)) > CHECK_COMMAND_MAX:
        col.add("site.json: the command of '%s' is %d characters long; the most is %d, so the publish question can show all of it" % (at, len(shown(raw)), CHECK_COMMAND_MAX),
                at + ".run", "%d characters" % len(shown(raw)), "at most %d" % CHECK_COMMAND_MAX, "put the work in a script of your repository and name the script")
    held = raw.get("minutes", CHECK_MINUTES_DEFAULT)
    if isinstance(held, bool) or not isinstance(held, int) or not CHECK_MINUTES[0] <= held <= CHECK_MINUTES[1]:
        col.add("site.json: '%s.minutes' must be a whole number from %d to %d" % ((at,) + CHECK_MINUTES), at + ".minutes", _shown(held),
                "%d to %d" % CHECK_MINUTES, "set it to a whole number from %d to %d, or remove it" % CHECK_MINUTES)
    if len(col.problems) > before:
        return None
    out = {"name": raw["name"], "run": list(run)}
    return dict(out, minutes=held) if held != CHECK_MINUTES_DEFAULT else out


def checks_check(data, col):
    """See the module docstring."""
    raw = data["checks"]
    if not isinstance(raw, list):
        col.run(_bad, "checks", "a list of checks", raw)
        return []
    if len(raw) > CHECKS_MAX:
        col.add("site.json: 'checks' holds %d; the most is %d" % (len(raw), CHECKS_MAX), "checks", len(raw), "at most %d" % CHECKS_MAX, "join some of them in one script")
    out, names = [], set()
    for i, entry in enumerate(raw):
        held = _one(entry, i, col)
        if held is None:
            continue
        if held["name"] in names:
            col.add("site.json: two checks have the name %s" % _shown(held["name"]), "checks[%d].name" % i, _shown(held["name"]), "each name once", "rename one of them")
        names.add(held["name"])
        out.append(held)
    return out
