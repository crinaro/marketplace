"""address.py -- the ONE reader of an address a built site writes (design-site-studio-handmade-sites sections 4 and 5, dev 1274): is it this
site's own page, another site's path, or something else? Every gate family, the build's media step and the publish checks read through it.

STABLE SIGNATURE:

  Address(cfg, base=None)          `cfg` is a `SiteConfig`. `base` is the site address own-host links are read against: `tree.site_base(cfg)`
                                   unless the caller holds a better one (a build's own `site_url`, a stand-in where site.json names none).
                                   Whether the site is at a ROOT is `cfg.served_at_root()`, never read from `base`.
  .read(from_rel, url)             -> (kind, rest). `from_rel` is the output path of the file that writes `url`.
  .entry(from_rel, url)            -> the `otherSites` entry `url` is under, or None. Not None exactly when `read` says `other`.
  .respelled(from_rel, url)        -> the entry `url` would be under if case did not count, or None (also None when it IS under one): the
                                   finding for such a link names it.
  .root  .base                     the two facts, read once.

THE KINDS are `tree.classify`'s (empty fragment mail tel special external internal protorel rootabs rel) and one more:

  other      the address is under a path `site.json` `otherSites` lists: another site's. Not followed, never a finding; `rest` is its FULL
             address, for the link report. Read so: the domain's full https address, at every stage; and, only at a root, a `/` address and
             a relative one that lands there. Not at a root those two stay what they were: a browser reads them elsewhere.
  internal   `rest` starts with `/` and is resolved from the site root (`refs.resolve`). AT A ROOT a `/` address is internal: an ordinary
             link that must resolve. On a CARRIED file a `/` address inside the site's current path is internal too, that path removed.
  rootabs    a `/` address that is not this site's: not at a root, or on a carried file outside the site's path or with no address to read
             it against (`carriedpages.read_address` says which of the two).
  protorel   another host, with no scheme. AT A ROOT this includes `/\\host/` and every other pair of leading slashes and backslashes, which
             a browser reads so. Elsewhere `/\\host/` stays `rootabs`; it is a finding either way.

NOT for share tags: `canonical`, `og:url`, `og:image` and `twitter:image` need a full address, so their families ask `tree.classify`, for
which a `/` address is still `rootabs`. A site that lists no `otherSites` and is not at a root is read exactly as 0.18.0 read it.

Imports `tree`, `carriedpages` and `configschema.othersites` only: neither `tree` nor `carriedpages` may import this module."""

import re

from configschema import othersites
from sitechecks import carriedpages
from sitechecks.tree import classify, site_base

OTHER = "other"
_TWO_SLASHES = re.compile(r"^[/\\]{2}")


class Address(object):
    """See the module docstring."""

    def __init__(self, cfg, base=None):
        self.base = site_base(cfg) if base is None else base.rstrip("/")
        self.root = cfg.served_at_root()
        self.entries = tuple(cfg.otherSites)
        self.carried = frozenset(cfg.carried)
        self.home = site_base(cfg) if self.root else None           # the origin a `/` address is on
        self.origins = tuple(o for o in ("https://" + cfg.domain if cfg.domain else None, self.home) if o)

    def read(self, from_rel, url):
        """See the module docstring."""
        kind, rest = classify(url, self.base)
        if self._another_host(kind, rest):
            return "protorel", rest
        entry, full = self._listed(from_rel, kind, rest)
        if entry:
            return OTHER, full
        if kind == "rootabs":
            if self.root:
                return "internal", rest
            if from_rel in self.carried:
                reading, inside = carriedpages.read_address(url, self.base)
                if reading == carriedpages.SITE:
                    return "internal", inside
        return kind, rest

    def entry(self, from_rel, url):
        """See the module docstring."""
        kind, rest = classify(url, self.base)
        return None if self._another_host(kind, rest) else self._listed(from_rel, kind, rest)[0]

    def respelled(self, from_rel, url):
        """See the module docstring."""
        kind, rest = classify(url, self.base)
        if self._another_host(kind, rest) or self._listed(from_rel, kind, rest)[0]:
            return None
        return self._listed(from_rel, kind, rest, othersites.owner_ignoring_case)[0]

    def _another_host(self, kind, rest):
        return self.root and kind in ("rel", "rootabs") and bool(_TWO_SLASHES.match(rest))

    def _listed(self, from_rel, kind, rest, owner=othersites.owner):
        """(the entry an address is under by `owner`, its full address), or (None, None)."""
        if not self.entries:
            return None, None
        origin = self.home
        if kind == "external":
            origin = next((o for o in self.origins if rest.startswith((o + "/", o + "\\"))), None)
            if origin is None:
                return None, None
            rest = rest[len(origin):]
        elif not self.root or kind not in ("internal", "rootabs", "rel"):
            return None, None
        read = othersites.browser_path(rest, from_rel)
        entry = owner(self.entries, read[0]) if read else None
        return (entry, origin + read[0] + read[1]) if entry else (None, None)
