"""laterreasons: schema 13 and later, kept out of `treeschema.py` for its size (design-site-studio-handmade-sites sections 3 and 9, dev 1274).

  Reason                      the one shape of a schema reason (`treeschema` re-binds it)
  schema_13_reasons(cfg, files=None)      [Reason(..., "K")]: why the site needs schema 13 (a key of `site.json`, or a hand-made page that uses a
                                          part, a menu or site text); [] when it does not. A `site/parts/` no page uses, and a
                                          `site/prebuilt/` the site does not name, are no reason
  later_schema(cfg, files=None)           the lowest of these schemas that holds the site, or None (`treeschema.required_schema` asks first)
  later_tree_problems(cfg, files=None)    one Problem per reason a lower declared schema does not hold (`treeschema.tree_schema_problems`);
                                          from schema 13, what `prebuilt` and the tree disagree on (`prebuiltcheck.tree_problems`)
  needs_schema_13(where, have)            the refusal of a schema-13 key under a lower declared schema
  later_top_check(data, schema, col)      the checked values of the schema-13 top-level keys (`model._check` calls it once)

A key joins schema 13 in three places: `configkeys.V13_TOP_KEYS`, a row in `later_top_check`, and `SiteConfig` (attribute and `to_dict`). Every
row is a K reason: 0.18.0 refuses the key as unknown, so no tree it accepted holds one and raising a tree from 12 to 13 changes no output."""

from collections import namedtuple

from configschema.configkeys import V13_TOP_KEYS
from configschema.diagnostics import SiteConfigError, make_problem
from configschema.menucheck import menus_check
from configschema.othersites import other_sites_check
from configschema.prebuiltcheck import prebuilt_check, tree_problems
from configschema.sitetext import page_forms, text_check

Reason = namedtuple("Reason", "where what effect lineno kind")

_EFFECT_K13 = "site-studio 0.18 would refuse the key as unknown"
_EFFECT_FORM = "site-studio 0.18 would refuse the page"
_FIX_13 = "set \"schema\": 13 in site/site.json (a save by site-studio does this)"


def schema_13_reasons(cfg, files=None):
    """Every reason this site needs schema 13: each key of `V13_TOP_KEYS` it sets (a parsed config holds one only when it is not the
    default), and each hand-made page of `files` that holds one of the new forms (`sitetext.page_forms`)."""
    held = cfg.to_dict()
    out = [Reason("site/site.json", "sets %s" % k, _EFFECT_K13, None, "K") for k in V13_TOP_KEYS if k in held]
    return out + [Reason(path, "uses %s" % form, _EFFECT_FORM, lineno, "K") for path, form, lineno in page_forms(cfg, files)]


def later_schema(cfg, files=None):
    """See the module docstring."""
    return 13 if schema_13_reasons(cfg, files) else None


def later_tree_problems(cfg, files=None):
    """See the module docstring."""
    if cfg.schema >= 13:
        return tree_problems(cfg, files)
    out = []
    for r in schema_13_reasons(cfg, files):
        at = "%s:%d:" % (r.where, r.lineno) if r.lineno else r.where
        out.append(make_problem("%s %s, which needs \"schema\": 13 in site/site.json (run `build.py raise-schema --to 13`)" % (at, r.what),
                                r.where, "schema %d" % cfg.schema, "schema 13", _FIX_13, False, r.lineno))
    return out


def needs_schema_13(where, have):
    """See the module docstring."""
    return SiteConfigError("site.json: '%s' needs \"schema\": 13" % where, path=where, found="schema %d" % have, expected="schema 13",
                           fix=_FIX_13)


def later_top_check(data, schema, col):
    """{key: checked value} for each schema-13 top-level key of the decoded site.json `data` that is not its default. Every fault goes to
    `col`. Below 13 nothing is read here: `model._check` has already refused the key naming the schema."""
    out = {}
    if schema < 13:
        return out
    if "otherSites" in data:
        listed = other_sites_check(data, col)
        if listed:
            out["otherSites"] = listed
    for key, check in (("prebuilt", prebuilt_check), ("text", text_check), ("menus", menus_check)):
        if key in data:
            held = check(data, col)
            if held:
                out[key] = held
    return out
