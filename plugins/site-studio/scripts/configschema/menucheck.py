"""menucheck: `site.json` `menus` (schema 13): the checked object, and the ONE rule of which menus a page is on, for the build and the gate
(design-site-studio-handmade-sites section 7, dev 1274).

STABLE SIGNATURES (`menus` is `SiteConfig.menus`; an output path is `guide/faq/index.html`):

  SiteConfig.menus             -> {name: {"on": "all" or [page key], "items": [{"label", "page"} or {"label", "url"}]}} in the file's order, `{}` when
                                  the site has none. `url` is a full `https:` or `mailto:` address.
  menus_on(menus, out_path)    -> [name] of the menus the page at `out_path` is on, in the file's order; [] when it is on none.
  is_on(menu, out_path)        -> True when the one menu object is on that page.
  page_key(out_path)           -> the key of an output page: `guide` for `guide/index.html`, `home` for `index.html`, else the file (`404.html`).
  item_key(item)               -> the page key an item names, as `page_key` writes it; None for a `url` item.
  page_problems(menus, outputs) -> [Problem]: each item that names no page of `outputs`, and each `on` entry that no page of `outputs` is at or
                                  under. The caller gives the built pages; the config check cannot know them.
  menus_check(data, col)       -> the checked object; every fault goes to the collector `col`.

`on`: `guide` is that one page; `guide/` is that page and every page under it, whether or not `guide` itself is a page. `"all"` is every page,
the 404 page included. Case is exact, and both sides are read in NFC."""

import re
import unicodedata

from configschema.configkeys import MENU_ITEM_KEYS, MENU_KEYS, MENU_ON_ALL
from configschema.diagnostics import SiteConfigError, make_problem
from configschema.sectioncheck import _nav_extra_url
from configschema.sitetext import named, only_hand_made, plain_line
from configschema.valuecheck import _bad, _str

HOME = "home"
_NOT_A_KEY = re.compile(r"[{}\s\\?#*\x00-\x1f\x7f]")


def _nfc(text):
    return unicodedata.normalize("NFC", text)


def page_key(out_path):
    """See the module docstring."""
    out_path = _nfc(out_path)
    if out_path == "index.html":
        return HOME
    return out_path[:-len("/index.html")] if out_path.endswith("/index.html") else out_path


def item_key(item):
    """See the module docstring."""
    return _nfc(item["page"]).strip("/") if "page" in item else None


def _holds(entry, key):
    entry = _nfc(entry)
    return key == entry.rstrip("/") or (entry.endswith("/") and key.startswith(entry))


def is_on(menu, out_path):
    """See the module docstring."""
    key = page_key(out_path)
    return menu["on"] == MENU_ON_ALL or any(_holds(entry, key) for entry in menu["on"])


def menus_on(menus, out_path):
    """See the module docstring."""
    return [name for name in menus if is_on(menus[name], out_path)]


def page_problems(menus, outputs):
    """See the module docstring."""
    keys = set(page_key(o) for o in outputs)
    out = []

    def add(where, value):
        out.append(make_problem("site.json: '%s' names '%s', which is no page of this site" % (where, value), where, value, "a page that is built",
                                "fix the name, or add the page"))
    for name, menu in menus.items():
        for i, entry in enumerate(() if menu["on"] == MENU_ON_ALL else menu["on"]):
            if not any(_holds(entry, key) for key in keys):
                add("menus.%s.on[%d]" % (name, i), entry)
        for i, item in enumerate(menu["items"]):
            if "page" in item and item_key(item) not in keys:
                add("menus.%s.items[%d].page" % (name, i), item["page"])
    return out


def _key_text(value, where):
    """A page key as `{{link:}}` takes one: no space, no pattern, no leading `/`, no empty, `.` or `..` segment. One `/` may end it."""
    value = _str(value, where)
    segments = value[:-1].split("/") if value.endswith("/") else value.split("/")
    if _NOT_A_KEY.search(value) or any(s in ("", ".", "..") for s in segments):
        raise SiteConfigError("site.json: '%s' must be a page's name, got %r" % (where, value), path=where, found=repr(value),
                              expected="a page's name, as {{link:}} takes it",
                              fix="write it from the top of the site with no leading /, such as guide/install, or home")
    return value


def _on_check(raw, where, col):
    """`on`: "all", or a list of page keys, each once."""
    if raw == MENU_ON_ALL:
        return raw
    if not isinstance(raw, list) or not raw:
        col.add("site.json: '%s' must be \"all\" or a list of at least one page" % where, where, "an empty list" if raw == [] else repr(raw),
                "\"all\", or a list of pages", "write \"all\", or a list such as [\"guide/\"]")
        return []
    out = []
    for i, value in enumerate(raw):
        at = "%s[%d]" % (where, i)
        ok, entry = col.run(_key_text, value, at)
        if not ok:
            continue
        if entry == HOME + "/":
            col.add("site.json: '%s' is 'home/', and every page is under the home page" % at, at, "home/", "home, or \"all\"",
                    "write \"home\" for that one page, or set '%s' to \"all\"" % where)
        elif _nfc(entry) in [_nfc(e) for e in out]:
            col.add("site.json: '%s' lists %s twice" % (where, entry), at, entry, "each page once", "remove the repeated entry")
        else:
            out.append(entry)
    return out


def _item_check(raw, where, col):
    """One item, or None: a label, and exactly one of `page` and `url`."""
    if not isinstance(raw, dict):
        col.run(_bad, where, "an object", raw)
        return None
    good = True
    for k in raw:
        if k not in MENU_ITEM_KEYS:
            good = False
            col.add("site.json: unknown key '%s.%s'" % (where, k), "%s.%s" % (where, k), "unknown key", "one of: " + ", ".join(MENU_ITEM_KEYS),
                    "remove '%s.%s'" % (where, k))
    item = {}
    ok, item["label"] = col.run(plain_line, raw.get("label"), where + ".label")
    good = good and ok
    held = [k for k in ("page", "url") if k in raw]
    if len(held) != 1:
        col.add("site.json: '%s' needs exactly one of 'page' and 'url'" % where, where, "both" if held else "neither", "one of 'page' and 'url'",
                "write 'page' for a page of this site, or 'url' for an address outside it")
        return None
    ok, item[held[0]] = col.run(_key_text if held[0] == "page" else _nav_extra_url, raw[held[0]], "%s.%s" % (where, held[0]))
    return item if ok and good else None


def _items_check(raw, where, col):
    """`items`: at least one, and a page in one menu once."""
    if not isinstance(raw, list) or not raw:
        col.add("site.json: '%s' must be a list of at least one item" % where, where, "an empty list" if raw == [] else "not a list",
                "a list of {\"label\", \"page\"} or {\"label\", \"url\"} items", "add an item, or remove the menu")
        return []
    out, seen = [], set()
    for i, value in enumerate(raw):
        at = "%s[%d]" % (where, i)
        item = _item_check(value, at, col)
        if item is None:
            continue
        key = item_key(item)
        if key is not None and key in seen:
            col.add("site.json: '%s' lists the page %s twice" % (where, key), at, key, "a page in one menu once", "remove one of the two items")
            continue
        seen.add(key)
        out.append(item)
    return out


def menus_check(data, col):
    """See the module docstring."""
    out = {}
    for name, raw in named(data["menus"], "menus", col):
        where = "menus.%s" % name
        if not isinstance(raw, dict):
            col.run(_bad, where, "an object", raw)
            continue
        for k in raw:
            if k not in MENU_KEYS:
                col.add("site.json: unknown key '%s.%s'" % (where, k), "%s.%s" % (where, k), "unknown key", "one of: " + ", ".join(MENU_KEYS),
                        "remove '%s.%s'" % (where, k))
        menu = {}
        for k, check in (("on", _on_check), ("items", _items_check)):
            if k in raw:
                menu[k] = check(raw[k], "%s.%s" % (where, k), col)
            else:
                col.add("site.json: '%s.%s' is missing" % (where, k), "%s.%s" % (where, k), "missing", "a value",
                        "add '%s' to the menu: the pages it is on, or its links" % k)
        if len(menu) == len(MENU_KEYS):
            out[name] = menu
    if data["menus"]:
        only_hand_made(data, "menus", col)
        if "nav" in data:
            col.add("site.json: 'nav' and 'menus' are both set, and a site has one or the other", "menus", "nav and menus", "one of the two",
                    "remove 'nav', and put its links in a menu")
    return out
