"""budgets.py -- the `performance` and `size` families of the site gate (design 4.3). A mixin of
`checker.Checker`.

  performance  the budgets of site.json (siteconfig.BUDGET_DEFAULTS): an image over sizeCopyOverKB
               that images.plan_copies says needs size copies but has none (a copy is found as the build finds one,
               `_sizecopies`, under the `sizeCopies` setting in force: 0.11.0, dev 1098); per page, the images
               it loads against firstViewMaxMB (non-lazy images and the first image) and
               pageImagesMaxMB (the images that are not lazy). An image costs the LOWER of its largest candidate up to
               1440 px wide (0.9.0's) and the candidate its `sizes` slot asks for (`imageweight.py`). OURS: an
               approximation, stated. Since 0.10.0 (schema 10 reading, but unconditional: only lower weights, never a
               heavier page; design-publish-preflight section 5.1, dev 1068) the lazy images of a page are counted apart,
               against `budgets.lazyImagesMaxMB` (default 20, never less than the effective pageImagesMaxMB), and a page
               over half of it prints a note.
  size         the published tree against treeMaxMB, and any single file near GitHub's limit.

  Dated note, 2026-11-20 (design-adopt-parity-2 section 4.7.2, owner decision 2 (i)): a CARRIED page (`site.json`
  `carried`, schema 6; `sitechecks/carriedpages.py`) is the person's page as their old site served it. `size` HOLDS it
  like any file (it is about the files, not their form), as does `performance`'s per-file rule (an image over the size
  budget with no size copies). `performance`'s per-page image weights are NOT applied to it: the page loads what the
  old site's page loaded, and refusing it now would change nothing for a visitor and block the person. `checker.run`
  prints the `carried:` note, so the skip is never a quiet pass. A tree without the key is judged as before.
"""

from configschema.configkeys import LAZY_IMAGES_MAX_MB_DEFAULT
import _sizecopies
from imaging import plan, sniff
import os
import re
from sitechecks import imageweight
from sitechecks.kinds import IMAGE_EXTS
from sitechecks.page import parse_srcset
from sitechecks.tree import classify


class BudgetChecks(object):
    """The `performance` and `size` families (a mixin of `Checker`)."""

    # -- performance and size ----------------------------------------------------------------
    def _img_cands(self, rel, im):
        """[(width, file)] of the files this <img> may load that are in the tree: its srcset candidates (width 0 without a `w`
        descriptor), then its src (the file's own width). `imageweight` costs them (0.9.0 costed the widest up to 1440 wide)."""
        cands = []
        for u, d in parse_srcset(im["srcset"]):
            m = re.match(r"^(\d+)w$", d)
            k, rest = classify(u, self.base)
            if k not in ("rel", "internal"):
                continue
            tgt, _f, pr = self.resolve(rel, rest if k == "internal" else u)
            if tgt and not pr and tgt in self.t.files:
                cands.append((int(m.group(1)) if m else 0, tgt))
        src = im["src"]
        if src:
            k, rest = classify(src, self.base)
            if k in ("rel", "internal"):
                tgt, _f, pr = self.resolve(rel, rest if k == "internal" else src)
                if tgt and not pr and tgt in self.t.files:
                    d = sniff.read_dimensions(self.t.read(tgt))
                    cands.append((d[0] if d else 0, tgt))
        return cands

    def performance(self):
        fam = "performance"
        b = self.cfg.effective_budgets()
        n = 0
        over_kb = b["sizeCopyOverKB"]
        schema = getattr(self.cfg, "schema", 1)
        for rel in sorted(self.t.files):
            if not rel.lower().endswith(IMAGE_EXTS) or re.search(r"-\d+w\.\w+$", rel):
                continue            # a lone `-NNNw` file is skipped as it always was (0.11.0 keeps it: the check only accepts more)
            if _sizecopies.is_copy(rel, self.t.files, self.cfg, schema):
                continue            # a size copy as the build reads one (`.wNNN` at schema 3, F4; any-format at schema 6) is not an original
            n += 1
            d = sniff.read_dimensions(self.t.read(rel))
            if not d:
                continue
            # the build's own finder (dev 1098): the namings and the extension rule of the `sizeCopies` setting in force
            has_copy = bool(_sizecopies.copies_of(rel, self.t.files, self.cfg, schema))
            if plan.plan_copies(d[0], self.t.files[rel], over_kb) and not has_copy:
                self.r.add(fam, rel, "%d KB is over the %s KB budget and the image has no size copies (looked for %s); import it again"
                           % (self.t.files[rel] // 1024, over_kb, _sizecopies.namings_text(os.path.splitext(rel)[1], self.cfg, schema)))
        first_cap = b["firstViewMaxMB"] * 1024 * 1024
        page_cap = b["pageImagesMaxMB"] * 1024 * 1024
        lazy_mb = self.lazy_limit_mb(b)
        lazy_cap = lazy_mb * 1024 * 1024
        for rel, p in sorted(self.pages.items()):
            if rel in self.carried:             # the page as the person wrote it (the dated note)
                continue
            n += 1
            images = [{"cands": self._img_cands(rel, im), "sizes": im["sizes"], "first": i == 0,
                       "lazy": (im["loading"] or "").lower() == "lazy"} for i, im in enumerate(p.imgs)]
            w = imageweight.weigh_page(images, self.t.files)
            if w["first"] > first_cap:
                self.r.add(fam, rel, "first-view images weigh %.2f MB at 2x, over the %s MB budget"
                           % (w["first"] / 1048576.0, b["firstViewMaxMB"]))
            if w["eager"] > page_cap:
                self.r.add(fam, rel, "images on the page weigh %.2f MB at 2x, over the %s MB budget"
                           % (w["eager"] / 1048576.0, b["pageImagesMaxMB"]))
            if w["lazy"] > lazy_cap:
                self.r.add(fam, rel, "lazy images on the page weigh %.2f MB at 2x, over the %s MB budget"
                           % (w["lazy"] / 1048576.0, lazy_mb))
            elif w["lazy"] > lazy_cap / 2:
                self.r.notes.append("performance: %s: lazy images weigh %.2f MB at 2x, over half of the %s MB lazy limit"
                                    % (rel, w["lazy"] / 1048576.0, lazy_mb))
        self.r.count(fam, n)

    @staticmethod
    def lazy_limit_mb(b):
        """The limit of a page's lazy images in MB (schema 10, O-6 a): `budgets.lazyImagesMaxMB`, default 20
        (`configkeys.LAZY_IMAGES_MAX_MB_DEFAULT`), and never less than the site's effective `pageImagesMaxMB`, so a site that raised
        that limit is not newly refused. `b` is `effective_budgets()`, which holds the key only when the site sets it (it is not a
        member of BUDGET_DEFAULTS)."""
        return max(b.get("lazyImagesMaxMB", LAZY_IMAGES_MAX_MB_DEFAULT), b["pageImagesMaxMB"])

    def size(self):
        fam = "size"
        total = sum(self.t.files.values())
        cap = self.cfg.effective_budgets()["treeMaxMB"] * 1024 * 1024
        self.r.count(fam, len(self.t.files))
        if total > cap:
            self.r.add(fam, ".", "the published tree is %.1f MB, over the %s MB budget (Pages allows 1 GB)"
                       % (total / 1048576.0, self.cfg.effective_budgets()["treeMaxMB"]))
        for rel, sz in sorted(self.t.files.items()):
            if sz >= 50 * 1024 * 1024:
                self.r.add(fam, rel, "file is %.0f MB; GitHub warns at 50 MB and refuses 100 MB" % (sz / 1048576.0))
