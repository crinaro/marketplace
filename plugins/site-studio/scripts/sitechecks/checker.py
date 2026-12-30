"""checker.py -- `Checker`, one check run over a built tree, and `check_tree`, its one-call form.

`Checker` inherits the thirteen families from the mixins (`structure`, `linking`, `domain`,
`contentchecks`, `budgets`, `pagemeta`, `privacy`), and holds the parsed pages, the reference
resolver and `run`, which calls the families in order and then fails any family that examined
nothing (a green run is never an empty one). `not_read_pdfs` is the seam review_record.py's
coverage packet reads. Since 0.6.0 it also holds the carried set (`carried`, `held_pages`:
`sitechecks/carriedpages.py`, design-adopt-parity-2 section 4.7.2), and `run` prints the `carried:`
note when the tree holds a carried page. Since 0.10.0 it also holds `pieces` (`_piece_pages`: the pages that are a piece's, read from
`content/<portfolio>/<slug>/index.md` in the repo it is given; design-publish-preflight section 4, dev 1068).

Since 0.19.0 (design-site-studio-handmade-sites, dev 1274) it holds `address`, the one reader of an address, and the families that look at a held
page's links and pictures read through `read` and `lands_on`. A PAGE CANNOT EXCUSE ITSELF: from schema 13 `redirects` holds only the pages
`refs.stub_target` calls a stub; below it any meta refresh still excuses a page, as in 0.18.0, and the build prints the pages that would not be.
A site that sets `menus` is held to them by `navmenus`. `run` adds a note naming the files of each page that has findings and is put together from
parts (`builtfrom`).

A site whose pages a GENERATOR made (`prebuilt`, schema 13; the same design, section 8.3) is held by every family as a hand-made one. This class
holds the three things that differ in reading it: its pages are parsed with their comments ended as a browser ends them (`page.parse_page`), a page
the person keeps out of search has its source in `site/prebuilt/`, and a missing head tag is the generator's to write, so the finding says so.
"""

import os
from configschema import frontmatter, model, prebuiltcheck
from urllib.parse import urlsplit
from sitechecks import builtfrom, carriedpages, refs as refs_mod
from sitechecks.address import Address
from sitechecks.budgets import BudgetChecks
from sitechecks.contentchecks import ContentChecks
from sitechecks.domain import DomainChecks
from sitechecks.linking import LinkChecks
from sitechecks.navmenus import NavMenuChecks
from sitechecks.page import parse_page, search_out
from sitechecks.pagemeta import PageMetaChecks
from sitechecks.privacy import PrivacyChecks
from sitechecks.report import FAMILIES, Report
from sitechecks.structure import StructureChecks
from sitechecks.tree import Tree, classify


GENERATOR_WRITES = ": the generator must write it, because site-studio adds nothing to a generator's page"


class Checker(StructureChecks, LinkChecks, DomainChecks, ContentChecks, BudgetChecks, PageMetaChecks,
              NavMenuChecks, PrivacyChecks):
    """One check run over a built tree: the thirteen families live in the mixins above; this class holds the
    parsed pages, the reference resolver and `run`."""

    def __init__(self, tree, cfg, repo=None):
        self.t = tree
        self.cfg = cfg
        self.repo = repo
        self.r = Report()
        self.address = Address(cfg)
        self.base = self.address.base
        self.prebuilt = prebuiltcheck.is_prebuilt(cfg)
        self.pages = {}
        for rel in sorted(tree.files):
            if rel.lower().endswith((".html", ".htm")):
                self.pages[rel] = parse_page(rel, tree.text(rel), self.prebuilt)
        self.redirects = set(r for r, p in self.pages.items() if self._is_redirect(r, p))
        self.content_pages = [r for r in sorted(self.pages) if r not in self.redirects]
        # schema 6: the files `site.json` `carried` names, served as adopted. Each family module's dated note says what
        # it holds them to; `held_pages` are the content pages held to the plugin's own page form.
        self.carried = carriedpages.carried_in(cfg, tree.files)
        self.held_pages = [r for r in self.content_pages if r not in self.carried]
        # `site.json` `sitemap: "indexable"` (schema 10; design-publish-preflight section 7, dev 1068): the content pages the build leaves out of
        # the sitemap because a `robots` meta holds noindex or none (`page.search_out`, the build's own function). Empty without the key.
        self.left_out = set(r for r in self.content_pages if getattr(cfg, "sitemap", None) == "indexable"
                            and search_out(self.pages[r]) == "noindex")
        # the content pages the sitemap leaves out: those, and from schema 13 a page that reloads itself, which the build leaves out as a refresh
        self.unlisted = self.left_out | set(r for r in self.content_pages if getattr(cfg, "sitemap", None) == "indexable"
                                            and search_out(self.pages[r]) == "refresh")
        self.pieces = self._piece_pages()
        self.refs_by_page = {}
        self.referenced = set()
        self.flagged = set()      # files `structure` already refused: not reported again as orphans

    # -- helpers ----------------------------------------------------------------------------
    def _is_redirect(self, rel, p):
        """True when the page `rel` is held to no page rule because it sends its visitor on (the module docstring)."""
        if refs_mod.at_strict_schema(self.cfg):
            return refs_mod.stub_target(rel, p.fed, self.t.files, self.address) is not None
        return any(m.get("http-equiv", "").lower() == "refresh" for m in p.metas)

    def _on_purpose(self, rel):
        """`contentchecks`' answer; the source of a generator's page is its committed file."""
        if not self.prebuilt:
            return super(Checker, self)._on_purpose(rel)
        return rel in self.left_out and bool(self.repo) and os.path.isfile(os.path.join(self.repo, *(prebuiltcheck.FOLDER + rel).split("/")))

    def _generators_head(self):
        """Say on each finding about a tag a head lacks that the generator must write it: the build adds nothing to its pages."""
        for f in self.r.findings:
            if f.family == "head" and f.message.startswith(("no ", "empty ")):
                f.message += GENERATOR_WRITES

    def _piece_pages(self):
        """{page: the piece's own title} for the pages that are a PIECE's (design-publish-preflight section 4, T1; dev 1068): the page is
        `<portfolio>/<slug>/index.html`, `content/<portfolio>/<slug>/index.md` exists in the repo the gate is given with a front matter
        `title`, and the page's `<title>` begins with that title (the parsed `<title>` is already unescaped, so the compare is of the
        text the build escaped). A title is the person's words, so two pieces may share one and a piece may be called "Untitled"
        (`contentchecks.unfinished`, `pagemeta.head`). Read from the SOURCE, never from the page's markup, because the gate cannot
        tell a generated page from a hand-written one: with no repo, on a `hub` or `custom` site (whose `site/src` is built as written,
        so no `content/` page is generated), or for a page whose source says nothing, NOTHING is exempt (a missing fact reads as a
        refusal, never as a pass)."""
        if not self.repo or getattr(self.cfg, "siteKind", "portfolio") != "portfolio":
            return {}
        out = {}
        for rel in self.held_pages:
            parts = rel.split("/")
            if len(parts) != 3 or parts[2] != "index.html":
                continue
            try:
                with open(os.path.join(self.repo, "content", parts[0], parts[1], "index.md"), "r", encoding="utf-8",
                          errors="replace") as fh:
                    pairs = frontmatter.front_matter_pairs(fh.read())
            except OSError:
                continue
            title = dict((k, v) for k, v, _n in pairs).get("title")
            if title and title.strip() and self.pages[rel].title.strip().startswith(title.strip()):
                out[rel] = title.strip()
        return out

    def site_path(self):
        if not self.base:
            return ""
        return urlsplit(self.base).path.rstrip("/")

    def resolve(self, from_rel, url):
        """(target_rel or None, fragment, problem). `url` is relative or site-internal. Since 0.11.0 this is `refs.resolve`, which the build's
        media step reads too (design-site-studio-adopt-friction 2.1)."""
        return refs_mod.resolve(self.t.files, from_rel, url)

    def read(self, rel, url):
        """(kind, rest) of an address on the page `rel`, for the families that ask where a page's links lead and what its pictures weigh:
        `address.read`, except that off a root a carried page's `/` address stays `rootabs`, as these families always read it."""
        k, rest = self.address.read(rel, url)
        if k == "internal" and not self.address.root and rel in self.carried:
            return classify(url, self.base)
        return k, rest

    def lands_on(self, rel, url):
        """The output path the address `url` on the page `rel` names, or None: another site's, no address of a file, or one that names none."""
        k, rest = self.read(rel, url)
        if k not in ("rel", "internal"):
            return None
        target, _frag, problem = self.resolve(rel, rest if k == "internal" else url)
        return None if problem else target

    def collect_refs(self):
        """Every reference in every page and stylesheet: (from_rel, kind, url). The readers are
        `carriedpages.page_refs` and `css_refs`, which the build's reading of a carried page shares."""
        refs = []
        for rel, p in self.pages.items():
            refs.extend(carriedpages.page_refs(rel, p))
        for rel in sorted(self.t.files):
            if rel.lower().endswith(".css"):
                refs.extend(carriedpages.css_refs(rel, self.t.text(rel)))
        return refs

    # -- run ---------------------------------------------------------------------------------
    def run(self):
        self.structure()
        self.links()      # fills all_refs and the referenced set before reachable/basepath
        self.comments()
        self.reachable()
        self.domain()
        self.media()
        self.unfinished()
        self.performance()
        self.head()
        if self.prebuilt:
            self._generators_head()
        self.nav()
        self.basepath()
        self.size()
        self.privacy()
        carried_pages = sum(1 for rel in self.carried if carriedpages.is_page(rel))
        if carried_pages:           # the families that skip a carried page say so, never a quiet pass
            self.r.notes.append(carriedpages.carried_note(carried_pages))
        if self.pages:
            for fam in FAMILIES:
                if self.r.checked.get(fam, 0) == 0 and fam not in ("media",):
                    self.r.add("structure", ".", "the %s family examined nothing" % fam)
        seen = set()
        unique = []
        for f in sorted(self.r.findings, key=lambda f: f.sort_key()):
            key = (f.family, f.path, f.message)
            if key not in seen:
                seen.add(key)
                unique.append(f)
        self.r.findings = unique
        self.r.notes.extend(builtfrom.notes([f.path for f in unique if f.path in self.pages], self.cfg, self.repo))
        self.r.not_read.sort(key=lambda f: f.path)
        return self.r


def check_tree(out_dir, cfg, repo=None):
    return Checker(Tree(out_dir), cfg, repo).run()


def not_read_pdfs(out_dir, repo):
    """The built PDFs the privacy family could NOT read (design 7.1), as sorted relative paths.
    The seam review_record.py's coverage packet reads (dev #835): every path listed here must be
    in the privacy agent's coverage, because no pattern looked inside it."""
    repo = os.path.abspath(repo)
    cfg = model.load(os.path.join(repo, "site", "site.json"))
    rep = check_tree(out_dir, cfg, repo)
    return sorted({f.path for f in rep.not_read})
