"""declared.py -- what a site says about itself, and what no check reads, as the lines every build prints (design-site-studio-handmade-sites
sections 3, 4, 5 and 7, dev 1274). A gate note is not enough: `deploying.gates.run_gates` drops all output of a gate that passes.

STABLE SIGNATURES:

  lines(cfg, output, made=None)   -> [line]: the list a build keeps as `BuildResult.declared`. `output` is {output path: bytes}, `made` the
      `prebuiltrecord.Checked` of a site another generator made. [] when there is nothing to say. Two groups, each under its own heading: what `site.json` and the pages declare (`_declares`; a later key adds its rows there), and
      what the build saw that nobody checks (`_not_checked`). Every declared row is printed, however many there are; a list of addresses in the
      second group, and a menu's list of pages, is capped.
  show(result, out=None)     the ONE function that prints them: `build.py`, `preview.py`, the dry run and confirm all call it.
  shown(text)          -> text from the site made safe to print on one line (no line end, so a page can never print a line of ours).
  texts(output)        -> {output path: str} of the outputs that hold addresses (`TEXT_EXTS`), as `sitechecks.linknotes` takes them.
  plural(n, one, many=None), listed([(page, url)])     the two phrases these lines and the publish refusal share.

Which page is a stub is the gate's own answer (`sitechecks.refs.stub_target`), so a printed line and a finding never disagree.
It refuses nothing and changes no output: a build's bytes are the same with and without these lines."""

import re
import sys
from urllib.parse import quote, urljoin, urlsplit

from _mediaplace import address as place_of
from configschema import checkskey, menucheck, othersites, prebuiltcheck
from configschema.publishmedia import source_entries
from contentmodel.links import url_as_browser_reads
from sitechecks import generated, linknotes, refs
from sitechecks.address import Address

TEXT_EXTS = (".html", ".htm", ".css", ".js", ".mjs")
PAGE_EXTS = (".html", ".htm")
LIST_CAP = 10
SHOWN = 120
_UNSAFE = re.compile("[\x00-\x20\x7f-\xa0\u2028\u2029]+")
_NO_ADDRESS = "https://site.invalid"        # stands in for the address of a site that has none yet, so a relative one can be resolved


def shown(text, most=SHOWN):
    """See the module docstring."""
    flat = _UNSAFE.sub(" ", text).strip()
    return flat if len(flat) <= most else flat[:most] + "..."


def texts(output):
    """See the module docstring."""
    return dict((p, output[p].decode("utf-8", "replace")) for p in output if p.lower().endswith(TEXT_EXTS))


def plural(n, one, many=None):
    """`1 link`, `2 links`; `many` is the plural where adding an s is wrong."""
    return "%d %s" % (n, one if n == 1 else many or one + "s")


def listed(found, cap=LIST_CAP):
    """`/a/ (index.html), /b/ (x/index.html) and 3 more` of [(page, url)]."""
    text = ", ".join("%s (%s)" % (shown(url), shown(page)) for page, url in found[:cap])
    return text + (" and %d more" % (len(found) - cap) if len(found) > cap else "")


def _leads_to(rel, url, address):
    """The address `url` of the stub page `rel` for the printed line: a path from the site's root, or the full address of another site."""
    root = (address.base or _NO_ADDRESS).rstrip("/")
    try:
        full = urljoin(root + "/" + quote(rel), url_as_browser_reads(url))
        to, home = urlsplit(full), urlsplit(root)
    except ValueError:
        return url
    if to.netloc.lower() != home.netloc.lower() or not (to.path + "/").startswith(home.path + "/"):
        return full
    return to.path[len(home.path):] or "/"


def _other_sites(cfg, held):
    """Section 4: each listed path, how many links go there and the first page that holds one, and who serves it."""
    out = []
    uses = linknotes.other_links(held, cfg)
    for use in uses:
        if not use.links:
            out.append("otherSites: %s belongs to another site: no link uses it" % use.entry)
            continue
        out.append("otherSites: %s belongs to another site: %s, first on %s. NOT CHECKED: whether it answers"
                   % (use.entry, plural(use.links, "link"), shown(use.page)))
    if uses and not othersites.is_account_repo(cfg.publicRepo):
        owner = (cfg.publicRepo or "").partition("/")[0] or "<owner>"
        out.append("NOT CHECKED: GitHub serves other repositories under a domain only from %s.github.io. Check that something else serves %s there."
                   % (owner, ", ".join(u.entry for u in uses)))
    return out


def _pages(held):
    return [rel for rel in sorted(held) if rel.lower().endswith(PAGE_EXTS)]


def _menu_rows(cfg, pages):
    """Section 7: each menu, how many links it holds and the pages of `pages` it is on. `"all"` says so; a list of pages is capped."""
    out = []
    for name, menu in cfg.menus.items():
        on = sorted(menucheck.page_key(rel) + ("/" if rel.endswith("/index.html") else "") for rel in pages if menucheck.is_on(menu, rel))
        where = "every page (%d)" % len(on) if menu["on"] == menucheck.MENU_ON_ALL else plural(len(on), "page")
        if on and menu["on"] != menucheck.MENU_ON_ALL:
            where += ": " + ", ".join(shown(p) for p in on[:LIST_CAP]) + (" and %d more" % (len(on) - LIST_CAP) if len(on) > LIST_CAP else "")
        out.append("menu %s: %s, on %s" % (name, plural(len(menu["items"]), "link"), where))
    return out


def _check_rows(cfg):
    """design-site-studio-full-site section 4.2: each command of the site's own, whole. Printing one never runs it."""
    return ["check: %s runs %s when you publish, for at most %s. It is your own code, run on this computer with your login"
            % (shown(c["name"]), checkskey.shown(c), plural(checkskey.minutes(c), "minute")) for c in cfg.checks]


def _kept_rows(cfg, held, files):
    """The same design, section 4.1: each listed file of `site/src/` that nothing of the site names."""
    listed = source_entries(cfg)
    used = refs.referenced(held, files, cfg) if listed else ()
    return ["publishMedia: anyone can open %s, though no page links to it" % shown(place_of(p, cfg)) for p in listed if place_of(p, cfg) not in used]


def _prebuilt_rows(cfg, made):
    """Section 8.2: what the output was made from, as `site.json` says it, and what the record cannot prove. `made` counts the files."""
    if not prebuiltcheck.is_prebuilt(cfg):
        return []
    if prebuiltcheck.sources_elsewhere(cfg):
        return ["prebuilt: made elsewhere, in a repository this one does not hold. NOT CHECKED: whether this output is current"]
    count = " (%s)" % plural(made.count, "file") if made is not None and made.count is not None else ""
    out = ["prebuilt: made from %s%s. NOT CHECKED: anything else the generator reads, and that this output came from them"
           % (", ".join(shown(s) for s in cfg.prebuilt["sources"]), count)]
    if made is not None and made.same_output:
        out.append("prebuilt: recorded again after the sources changed, with the same output. If your generator was not run in between, this output is old")
    return out


def _declares(cfg, held, files, made):
    """What `site.json` and the pages say about themselves. From schema 13 a page is excused from the page rules only as a stub. A menu is
    counted on the pages held to it: no stub, and no carried page, whose bytes are the person's own."""
    out = _other_sites(cfg, held) + _prebuilt_rows(cfg, made) + _check_rows(cfg) + _kept_rows(cfg, held, files)
    if refs.at_strict_schema(cfg):
        address = Address(cfg)
        stubs = [(rel, refs.stub_target(rel, held[rel], files, address)) for rel in _pages(held)]
        out.extend(_menu_rows(cfg, [rel for rel, to in stubs if to is None and rel not in address.carried]))
        for rel, to in stubs:
            if to is not None:
                out.append("stub: %s sends visitors to %s and is not held to the page rules" % (shown(rel), shown(_leads_to(rel, to, address))))
    return out


def _braces(cfg, held):
    """Section 8.3: on a generator's pages, how many double braces are the page's own text, and the first, since a place the generator should have
    filled looks the same. This plugin's own forms are not counted: they are the gate's to refuse."""
    if not prebuiltcheck.is_prebuilt(cfg):
        return []
    found = [(rel, form, line) for rel in _pages(held) for form, line in prebuiltcheck.braces(held[rel])[1]]
    if not found:
        return []
    rel, form, line = found[0]
    return ["%s published as text, first %s (%s:%d): is one a place your generator should have filled?"
            % (plural(len(found), "double brace is", "double braces are"), shown(form), shown(rel), line)]


def _not_checked(cfg, held, files):
    """What nothing refuses: the addresses of section 5's last row that name nothing here, the braces of a generator's pages, and, below schema 13,
    each page a refresh excuses today and would not from 13."""
    out = _braces(cfg, held)
    nothing = linknotes.names_nothing(held, files, cfg)
    if nothing:
        out.append("%s nothing on this site, in places no check reads: %s"
                   % (plural(len(nothing), "address names", "addresses name"), listed(nothing)))
    if not refs.at_strict_schema(cfg):
        address = Address(cfg)
        for rel in _pages(held):
            if refs.has_refresh(held[rel]) and refs.stub_target(rel, held[rel], files, address) is None:
                out.append("%s has a refresh that is not a plain redirect: the page rules do not hold it now, and from schema 13 they do" % shown(rel))
    return out


def _generated(cfg, output):
    """What the gate lets through on a generator's files alone, and why somebody should look (`sitechecks.generated`)."""
    if not prebuiltcheck.is_prebuilt(cfg):
        return []
    read = dict((p, output[p].decode("utf-8", "replace")) for p in output if p.lower().endswith(TEXT_EXTS + refs.NAMED_EXTS + (".svg",)))
    return [shown(row, 1000) for row in generated.rows(cfg, read, set(output))]


def lines(cfg, output, made=None):
    """See the module docstring."""
    held = texts(output)
    out = []
    for heading, rows in (("site.json declares:", _declares(cfg, held, set(output), made)),
                          ("not checked, so look at it yourself:", _not_checked(cfg, held, set(output)) + _generated(cfg, output))):
        if rows:
            out.append(heading)
            out.extend("  " + r for r in rows)
    return out


def show(result, out=None):
    """See the module docstring."""
    for line in getattr(result, "declared", None) or ():
        print(line, file=out or sys.stdout)
