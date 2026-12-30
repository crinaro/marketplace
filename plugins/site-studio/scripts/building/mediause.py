"""mediause: the build publishes only the media a page uses (design-site-studio-adopt-friction section 2, dev 1101; site-studio 0.11.0).

A build adds every media file exactly as it always did (`siteparts.build_media`, at its place in `running._accept`, so the page base's
collisions, `owner` and the redirect checks meet the 0.10.0 sequence), and THEN, once every page, stylesheet and carried page is written,
`_MediaUse.withhold_media` takes out each media file that nothing uses. "Used" is the site gate's own definition, one function the gate
also calls (`sitechecks.refs.referenced`, with its `exempt` and `kept_copy`), so the build and the gate cannot disagree: a file this step
publishes is one the `reachable` family accepts, and a file it withholds is one `reachable` would have refused.

What is judged: the `media_out` files (a piece's, the home's, the about page's, the shared `content/media/`, each at the address `mediaPaths`
gives it) and, for a reference a page used, its card and the card's size copies (`references/<name>/`; the card itself since 0.12.0, dev 1108: a look
that omits the image on every surface leaves a used reference's card named by no page, and it is withheld like any unused file, with the usual
release ask when the public site served it). A file is kept when

  - a page, stylesheet, carried page or kept svg references it (`refs.referenced`, the build's own `site_url` as the base);
  - it is exempt from `reachable` without a reference (`refs.exempt`: a root file, an icon, a font licence beside a font that is itself kept);
  - it is a size copy of a used original under `images.sizes` (`refs.kept_copy`);
  - `site.json` `publishMedia` (schema 11) lists it, or lists the original it is a size copy of (`refs.listed_outputs`, the function the
    gate's `reachable` exempts them by).

A `/` ADDRESS AT A ROOT (0.19.0, dev 1274; design-site-studio-handmade-sites section 5): `refs.referenced` counts it in every place the gate checks,
and in the others (`<video poster="/...">`) from schema 13 only, so a site that changes nothing publishes the same files. Nothing here decides it.

Every page, stylesheet and other output is byte-identical to 0.10.0's: a withheld file was never read by a page (`img_tag` reads the INPUT
files), so only the output SET changes, by exactly `left_out_media` ({output path: repo path}). Each withheld file is a build WARNING, one per
folder, printed by build, preview and the deploy dry run (`warning_line`); never a refusal. A file the public site already serves that this
step stops publishing is a release the person approves (`deploy.py drop`) or keeps with `publishMedia`; that is M3, `adoption/release.py`.
"""

import posixpath

from configschema import diagnostics
from building.references import size_copies
from building.tokens import nfc
from sitechecks import refs
from sitechecks.kinds import is_font_licence

LEFT_OUT = "media no page uses"        # the closed `found` code of the warning (adopt drops it by this code, never by its words)
KEEP_FIX = 'to publish any of them anyway, add its repo path to "publishMedia" in site/site.json and set "schema": 11'
TEXT_EXTS = (".html", ".htm", ".css") + refs.NAMED_EXTS      # the pages and stylesheets, and the outputs read for file names (refs: MAYBE USED)


def folder_of(repo_path):
    """The media folder a repo path sits in, with its trailing slash: everything up to and including the last-but-one `/media/` segment's
    folder (`content/work/t-harbour/media/` for `content/work/t-harbour/media/sub/a.jpg`)."""
    head, sep, _rest = repo_path.partition("/media/")
    return head + sep if sep else posixpath.dirname(repo_path) + "/"


def left_out_warnings(left_out, fix=KEEP_FIX):
    """One warning (`make_problem`, `found == LEFT_OUT`) per media folder that has a withheld file, in folder order, each naming every
    file in full: the count equals the list. `left_out` is `{output path: repo path}`; `fix` is the way to keep one (inside adopt it is `adopt.py setting publishMedia`)."""
    folders = {}
    for repo in left_out.values():
        folders.setdefault(folder_of(repo), []).append(repo[len(folder_of(repo)):])
    out = []
    for folder in sorted(folders):
        names = sorted(folders[folder])
        out.append(diagnostics.make_problem(
            "%d file(s) in %s are not used by any page and are not published: %s" % (len(names), folder, ", ".join(names)),
            folder, LEFT_OUT, "a page that uses it", fix))
    return out


class _MediaUse(object):
    """The withhold step of `_Builder`."""

    def media_candidates(self):
        """{output path: repo path} of every media file this build added and may withhold: the `media_out` files and, for each used reference, its
        card itself (0.12.0, dev 1108: a look can omit the image on every surface, so a used reference's card may be named by no page, and 0.11.0
        published it anyway) and its card's size copies (R2-m11 of the design: `references/<name>/media/` is the same class)."""
        cands = dict((out, repo) for repo, out in self.media_out.items() if out in self.out)
        for name in sorted(self.used_refs):
            ref = self.model.references[name]
            if ref.card_path:
                card = nfc(self._card_out(ref))
                if card in self.out:
                    cands[card] = ref.card_path
                for repo, out in size_copies(ref, self.files, self.cfg).items():
                    if nfc(out) in self.out:
                        cands[nfc(out)] = repo
        return cands

    def withhold_media(self):
        """Take out of the output every media file nothing uses; return `{output path: repo path}` of what it took out (`left_out_media`).
        The owner entry goes with each (`provenance.used` reads it), keyed on the NFC output path as `_PageBase.add` keys it."""
        cands = self.media_candidates()
        self.left_out_media = {}
        if not cands:
            return self.left_out_media
        files = set(self.out)
        base = self.site_url.rstrip("/")
        listed = refs.listed_outputs(self.cfg, files)       # `publishMedia` and the size copies of each, by the gate's own function
        texts = dict((p, self.out[p].decode("utf-8", "replace")) for p in self.out
                     if p.lower().endswith(TEXT_EXTS) or (p.lower().endswith(".svg") and p not in cands))
        svg_cands = [p for p in sorted(cands) if p.lower().endswith(".svg")]
        while True:
            used = refs.referenced(texts, files, self.cfg, base)
            kept = set(out for out, repo in cands.items()
                       if out in used or out in listed or refs.kept_copy(out, used, self.cfg)
                       or refs.exempt(out, files, self.cfg, frozenset()))     # no font folder yet: a licence waits for the fonts that stay
            fresh = [p for p in svg_cands if p in kept and p not in texts]     # a kept svg's own references count: the next round reads them
            if not fresh:
                break
            for p in fresh:
                texts[p] = self.out[p].decode("utf-8", "replace")
        staying = (files - set(cands)) | kept
        fonts = refs.font_dirs(staying)
        for out in cands:
            if out not in kept and is_font_licence(posixpath.basename(out)) and refs.exempt(out, staying, self.cfg, fonts):
                kept.add(out)       # a licence travels with a font that is itself published
        for out, repo in sorted(cands.items()):
            if out not in kept:
                del self.out[out]
                self.owner.pop(out.casefold(), None)
                self.left_out_media[out] = repo
        return self.left_out_media
