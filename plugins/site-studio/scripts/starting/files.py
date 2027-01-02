"""starting.files -- what `repos.py start-here` writes, and what a file that is already there lacks (design-site-studio-full-site 4.3).

NO PAGE IS WRITTEN, and no stylesheet or script either: a file under `site/src/` takes the place of the live one at the same address, and the address
guard compares addresses, not content. A file that exists is never changed: `lacks` says what it is missing, and the setup skill makes that edit with the person.

  texts(starter, kinds, values)  -> {repo path: text}: every file but `site/site.json`, from the plugin's starter
  site_json(values)              -> the text of `site/site.json`; raises SiteConfigError naming what is wrong in it
  lacks(path, wanted, have)      -> the lines the file `have` is missing, for the three files of MERGED; [] when it lacks nothing
`values` is {public, owner, preview, kind, name, title, domain}.
"""
import json
import os

from configschema import canonical
from starting.template import walk_template

PARTS = "site/parts/"
SITE_JSON = "site/site.json"
MERGED = ("CLAUDE.md", ".gitignore", ".claude/settings.json")      # exists: say what it lacks
WHERE_ABSENT = ("BRAND.md", "decisions/README.md", "HANDOFF.md") + MERGED
CONTENT_RULE = "- Content lives in `content/`"
HAND_MADE_RULE = ("- The site's pages are files you write in `site/src/`, and the parts they share are in `site/parts/`. "
                  "Everything else in this repo stays private; only the built site is ever public.")
# The starter's two notes describe a starter site, and there is none here.
OWN = {
    "BRAND.md": "# Brand notes\n\nPrivate notes on how the site should look and sound. Never published.\n",
    "HANDOFF.md": ("# Handoff\n\nWhere this site stands, for the next session. site-studio appends a line here each time it publishes.\n\n"
                   "- Started in this repo with site-studio, to publish to `@@PUBLIC_REPO@@`. No page is written yet.\n"
                   "- Next: turn off whatever publishes the site today, write the home page at `site/src/index.html`, then the other pages.\n"),
}


def _read(path):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def _hand_made(text):
    return "\n".join(HAND_MADE_RULE if line.startswith(CONTENT_RULE) else line for line in text.split("\n"))


def texts(starter, kinds, values):
    """See the module docstring. The parts are the custom starter's, for a hub too: both kinds read `site/parts/`."""
    out = dict((rel, _read(src)) for src, rel in walk_template(starter) if rel in WHERE_ABSENT)
    out.update((rel, _read(src)) for src, rel in walk_template(os.path.join(kinds, "custom")) if rel.startswith(PARTS))
    out.update(OWN)
    out["CLAUDE.md"] = _hand_made(out["CLAUDE.md"])
    for key, value in (("@@NAME@@", values["name"]), ("@@SITE_TITLE@@", values["title"]), ("@@PUBLIC_REPO@@", values["public"]), ("@@OWNER@@", values["owner"])):
        out = dict((rel, text.replace(key, value)) for rel, text in out.items())
    return out


def site_json(values):
    """The site's settings, at the lowest schema that holds them. A domain Pages has today is the site's from the first publish on."""
    domain = values["domain"]
    return canonical.canonical_text({
        "schema": 2, "engine": "site-studio", "name": values["name"], "siteTitle": values["title"], "siteKind": values["kind"],
        "publicRepo": values["public"], "previewUrl": values["preview"], "domain": domain, "cutover": domain is not None, "publicEmails": [],
        "privateTerms": [], "redirects": {}, "budgets": {}})


def _missing_lines(wanted, have):
    held = set(line.strip() for line in have.splitlines())
    return [line for line in wanted.splitlines() if line.strip() and not line.startswith("#") and line.strip() not in held]


def _under(data, *keys):
    for key in keys:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def _missing_settings(wanted, have):
    want = json.loads(wanted)
    try:
        held = json.loads(have)
    except ValueError:
        held = None
    if not isinstance(held, dict):
        return ["(it is not a JSON object, so nothing in it could be compared) " + json.dumps(want)]
    out = []
    for group in ("extraKnownMarketplaces", "enabledPlugins"):
        out += ["%s: %s: %s" % (group, json.dumps(name), json.dumps(value)) for name, value in want[group].items() if _under(held, group, name) != value]
    asks = _under(held, "permissions", "ask")
    return out + ["permissions.ask: %s" % json.dumps(rule) for rule in want["permissions"]["ask"] if rule not in (asks if isinstance(asks, list) else [])]


def lacks(path, wanted, have):
    """See the module docstring."""
    return _missing_settings(wanted, have) if path.endswith(".json") else _missing_lines(wanted, have)
