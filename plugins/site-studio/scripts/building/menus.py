"""menus: a menu of `site.json` `menus` printed on one page (design-site-studio-handmade-sites section 7, dev 1274). Which pages a menu is on, and
whether each page it names is built, are `configschema.menucheck`'s answers.

    check_pages(cfg, outputs)            refuses each menu item, and each `on` entry, that names none of the pages `outputs`
    html(b, name, base, out)             the items of the menu `name` on the page `out`: "" on a page it is not on. `base` is `item` for
                                         `{{menu:}}`, `link` for `{{menuLinks:}}`. No `<nav>` is printed: the person writes it, with its label
    named(cfg, name, form, refuse)       the menu `name`, or the refusal of `form`, the block or token that names it
    refuse_nav(cfg, token, refuse)       refuses `{{nav}}` and `{{navLinks}}` on a site that has menus

`refuse(message, fix)` makes the exception to raise. An item is printed through the look part `{{nav}}` prints it through (`navparts.part`), so
the page itself is `aria-current="page"` where the look says so, and the default look does. A page above this one is never the current one."""

from configschema.diagnostics import SiteConfigError
from configschema.menucheck import HOME, is_on, item_key, page_problems

from building import navparts
from building.tokens import rel_link

_MENU_FORM = {"nav": "menu", "navLinks": "menuLinks"}


def check_pages(cfg, outputs):
    """See the module docstring."""
    problems = page_problems(cfg.menus, outputs)
    if problems:
        raise SiteConfigError.of(problems)


def named(cfg, name, form, refuse):
    """See the module docstring."""
    if name in cfg.menus:
        return cfg.menus[name]
    have = ", ".join(cfg.menus)
    raise refuse("%s names no menu in site.json" % form,
                 fix="use one of: %s" % have if have else "add \"%s\" to 'menus' in site/site.json" % name)


def html(b, name, base, out):
    """See the module docstring."""
    menu = b.cfg.menus[name]
    if not is_on(menu, out):
        return ""
    pages, printed = b.page_key_to_out(), []
    for item in menu["items"]:
        key = item_key(item)
        if key is None:
            href, state = item["url"], ""
        else:
            key = "" if key == HOME else key
            href, state = rel_link(out, pages[key]), navparts.state(key, pages[key], out, False)
        printed.append(b.r("nav", navparts.part(b, base, state), {"url": href, "label": item["label"]}, "site/site.json"))
    return "".join(printed).replace("{{", "&#123;&#123;")          # a label's own braces are its text, never a token


def refuse_nav(cfg, token, refuse):
    """See the module docstring."""
    if cfg.menus:
        raise refuse("{{%s}} is not printed on a site that has 'menus'" % token,
                     fix="write %s instead, inside your own nav element" % " or ".join("{{%s:%s}}" % (_MENU_FORM[token], n) for n in cfg.menus))
