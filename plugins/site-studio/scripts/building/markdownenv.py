"""The builder's images, reference cards and the Markdown environment a body is rendered with.

0.7.0 (design-adopt-ownership-line sections 6.2 and 6.4): the environment answers the two `reads` targets read inside a
body (`video_title`, `tile_accent`, each from the front matter of the page whose body it is), and a reference card fills
`{{usedBy}}` where the part it renders through places it (`used_by_html`), from the pre-pass `references.used_by`.

0.8.0 (design-adopt-local-reach section 1.3, G3): the card's `site` part prints through the `reads` target
`reference-card.site.text` (`site_text`; with no entry, the reference's `site` as before), a card fills `{{author}}` where its
part places it (`author_html`, through the optional part `reference-card.author`), and `used_by_html` fills `{{cardTitle}}`
where the `used-by` part places it."""

import itertools
import posixpath
import re

import content as C
import looks
from contentmodel import links, referencelayout
from contentmodel.errors import ContentError

from building import mediapaths, pictures, piecehead, readsources, references
from building.constants import IMAGE_EXTS, SIZES_ATTR
from configschema.configkeys import VIDEO_FILE_MAX

LFS_POINTER = b"version https://git-lfs.github.com/spec/v1"[:42]      # the first line of a Git LFS pointer file (42 bytes)
from building.imagesize import image_size
from building.outcomes import BuildError
from building.tokens import rel_link


class _MarkdownEnv(object):
    # ---- images
    def _img_data(self, repo_path):
        data = self.files.get(repo_path)
        if data is None:
            raise BuildError("%s is not in the build input" % repo_path, fix="commit the file, or fix the path that names it")
        return data

    def img_tag(self, repo_path, alt, from_out, out_path=None, focus=None, construct="image"):
        """An <img> for a published file: width and height from the header, a srcset from the
        `<stem>-<w>w.<ext>` copies beside it, through the look's `image` construct (`block-image` for an image
        inside a plugin block). `focus` is a validated CSS position (a card's `coverPosition`): the look's
        `-pos` part prints it as the image's object-position."""
        out_path = out_path or self.media_out[repo_path]
        data = self._img_data(repo_path)
        values = {"src": rel_link(from_out, out_path), "alt": alt}
        part = "plain"
        if repo_path.lower().endswith(IMAGE_EXTS):
            size = image_size(data)
            if size is None:
                raise BuildError("%s: cannot read the image dimensions from its header; it is not "
                                 "a valid image" % repo_path, fix="replace the file with a valid PNG, JPEG, GIF or WebP image")
            values["width"], values["height"] = size
            part = "sized"
            stem, ext = posixpath.splitext(posixpath.basename(repo_path))
            copies = []
            folder = posixpath.dirname(repo_path)
            # I-3: schema 3 reads the SIZE_COPY_SHAPES namings too (F4); schema 6's `sizeCopies: any-format` widens their extension
            shapes = references.copy_shapes(stem, ext, self.grammar >= 3, mediapaths.any_format(self.cfg))
            for p in sorted(itertools.chain(self.media_out, self.ref_copies)):
                if posixpath.dirname(p) == folder and any(r.match(posixpath.basename(p)) for r in shapes):
                    s2 = image_size(self.files[p])
                    if s2 is not None:
                        copies.append((s2[0], rel_link(from_out, self.media_out.get(p) or self.ref_copies[p])))
            if copies:
                copies.append((size[0], rel_link(from_out, out_path)))
                seen, parts = set(), []
                for w, url in sorted(copies):
                    if w not in seen:
                        seen.add(w)
                        parts.append("%s %dw" % (url, w))
                values["srcset"], values["sizes"] = ", ".join(parts), SIZES_ATTR
                part = "sized-set"
        if focus and construct == "image":
            part += "-pos"
            values["focus"] = focus
        return self.r(construct, part, values)

    def ref_card(self, name, from_out):
        ref = self.model.references.get(name)
        if ref is None:
            raise BuildError("ref: %s names no reference under content/references/" % name, fix="capture the reference with /site-studio:capture, or fix its name")
        self.used_refs.add(name)
        d = ref.data
        img = ""
        if ref.card_path:       # design-movement-view section 5: `imageAlt` (else "") and `imagePosition`, schema-5 keys
            alt, position = pictures.reference_companions(ref)
            img = self.img_tag(ref.card_path, alt or "", from_out, out_path=self._card_out(ref), focus=position)
        text = self.site_text(d)
        site = self.r("reference-card", "site", {"text": text}) if text else ""
        desc = self.r("reference-card", "description", {"text": d["description"]}) if d.get("description") else ""
        role = self.r("reference-card", "role", {"text": d["role"]}) if d.get("role") else ""
        values = {"url": d["url"], "image": img, "title": d["title"], "site": site, "description": desc, "role": role}
        construct, part = self.ref_card_part()
        if looks.places(construct, part, "usedBy", self.look):     # 0.7.0: given only where placed (derive reads values)
            values["usedBy"] = self.used_by_html(name, from_out)
        if looks.places(construct, part, "author", self.look):     # 0.8.0: the same rule
            values["author"] = self.author_html(d)
        for key in referencelayout.TEXT_KEYS:                      # 0.9.0: the same rule for `type` and `channel`
            if looks.places(construct, part, key, self.look):
                values[key] = self.layout_html(d, key)
        card = self.r("reference-card", "wrap", values)
        # a role line is a schema-4 part: the page that prints one links the schema-4 stylesheet the look names
        return (self.assets(from_out, "reference-card") if role else "") + card

    def site_text(self, data):
        """What the card's `site` part prints (`reference-card.site.text`, 0.8.0): the look's entry read from the reference's own
        keys, `@kind` being the site's word for the reference's `kind` (`references.kind_word`; asked only when an entry names
        it); with no entry the reference's `site`, as 0.7.0 read it. None when nothing gives text, and the card has no site part."""
        spec = readsources.entry(self.look, "reference-card.site.text")
        builtins = None
        if spec is not None and "@kind" in (spec.sources or ()):
            builtins = {"@kind": references.kind_word(self.look, data.get("kind"))}
        return readsources.slot(self.look, "reference-card.site.text", data.get, builtins)

    def author_html(self, data):
        """`{{author}}` (0.8.0): the optional part `reference-card.author` filled with the reference's `author`; "" for a
        reference with none (the person's own key: `capture.py` never writes it)."""
        author = data.get("author")
        if not isinstance(author, str) or not author.strip():
            return ""
        return self.r("reference-card", "author", {"text": author.strip()})

    def layout_html(self, data, key):
        """`{{type}}` or `{{channel}}` (0.9.0, schema 9): the optional part `reference-card.<key>` filled with the reference's value, as
        `referencelayout.printed` reads it (absent, blank and `references.unprinted` words print nothing); "" when there is none, so the
        separator the part holds is never printed on its own."""
        text = referencelayout.printed(data, key, self.cfg)
        return "" if text is None else self.r("reference-card", key, {"text": text})

    def _card_out(self, ref):
        return references.card_out(ref, self.cfg)

    @staticmethod
    def ref_card_part():
        """(construct, part) a reference card renders through here: the site-wide card (`homepage._PlaceCard` says its
        place's part instead)."""
        return ("reference-card", "wrap")

    def used_by_html(self, name, from_out):
        """`{{usedBy}}` (0.7.0, section 6.4): `reference-card.used-by` filled with the first piece, in site order, whose body
        names the reference on a `ref:` line (`references.used_by`, computed once from the model before it is read); ""
        when no piece names it."""
        found = getattr(self, "_used_by", None)
        if found is None:
            found = references.used_by(self.model)
            self._used_by = found
        piece = found.get(name)
        if piece is None:
            note = references.draft_note(self.model.references.get(name))     # schema 9: `project` names a draft
            if note and note not in self.notes:
                self.notes.append(note)
            return ""
        values = {"title": piece.title, "url": rel_link(from_out, "%s/%s/index.html" % (piece.portfolio, piece.slug))}
        if looks.places("reference-card", "used-by", "cardTitle", self.look):     # 0.8.0: given only where placed
            values["cardTitle"] = references.card_title(piece)
        return self.r("reference-card", "used-by", values, piece.source)

    def page_meta(self, source):
        """The front matter of the page whose body is `source` (a piece, the home, about or resume page); {} for any
        other body. Read only by a `reads` entry (`readsources`), so a look without one never asks."""
        found = getattr(self, "_page_metas", None)
        if found is None:
            found = dict((p.source, p.meta) for pf in self.model.portfolios for p in pf.pieces)
            for page in (getattr(self.model, n, None) for n in ("home", "about", "resume")):
                if page is not None:
                    found[page.source] = page.meta
            self._page_metas = found
        return found.get(source, {})

    # ---- markdown
    def markdown(self, body, source, from_out, base_dir, first_line=1, headings=None, cards=False, timeline=False):
        """The body as HTML. `headings` and `cards` are the resume's schema-4 settings (`resume.headings`,
        `resume.layout`), which the resume passes; every other body reads `blocks.headings` (schema 6: "as-written"
        prints a heading at the level written; absent, "shift", the rule every earlier schema has) and no cards.
        `timeline` (schema 12, D2) is a detail page's `layout: timeline`: its `:::gallery` blocks print as one ordered sequence."""
        if headings is None:
            headings = self.cfg.blocks.get("headings", "shift")
        env = self.md_env(source, from_out, base_dir, timeline)
        text = self.expand(body, from_out, source, escape=False)
        try:
            return C.render_markdown(text, env, source, grammar=self.grammar, first_line=first_line,
                                     headings=headings, cards=cards)
        except ContentError as e:
            raise BuildError(str(e), path=getattr(e, "path", None), lineno=getattr(e, "lineno", None), fix=getattr(e, "fix", None) or "fix the problem named above, then try again")

    def md_env(self, source, from_out, base_dir, timeline=False):
        """The environment a Markdown render reads images, references and plugin assets through."""
        builder = self
        resume = self.model.resume
        # schema 12 (R1): the resume page's own body reads heading ids and lists the pieces that belong to each entry; no other body does
        ids = (piecehead.ResumeIds(builder, from_out) if (self.grammar >= 12 and resume is not None and source == resume.source) else None)

        class Env(object):
            heading_ids = ids
            gallery_timeline = bool(timeline)         # schema 12 (D2): a detail page's `layout: timeline`
            look = builder.look           # the markup every plugin block is filled from (content.py asks for it)
            # `blocks.headingLevel` (schema 4): the h-level of a heading inside a block; None leaves it to the page
            block_heading_level = builder.cfg.blocks.get("headingLevel")
            # `blocks.loneReferenceGrid` (schema 4): a lone `ref:` line prints inside the reference grid, as two or more do
            lone_reference_grid = bool(builder.cfg.blocks.get("loneReferenceGrid"))
            # `blocks.videoEmbed` (schema 4): "live" keeps a video's own address (no `dnt=1`); absent is the click-to-load form
            video_embed_live = builder.cfg.blocks.get("videoEmbed") == "live"
            # `blocks.unlistedVideos` (schema 9): an unlisted Vimeo link's code (`?h=`) goes to the player; absent, it is left out and named
            unlisted_videos = bool(builder.cfg.blocks.get("unlistedVideos"))

            def note(self, text):
                """A build note (printed `note:` by a build, carried on `Acceptance.notes`), once however often a page renders the line."""
                if text not in builder.notes:
                    builder.notes.append(text)

            def asset(self, kind):
                return builder.asset_html(from_out, kind)

            def video_title(self):
                """`video-embed.wrap.title` (0.7.0 `reads`): the look's entry read from this page's front matter, else
                None and the renderer prints `VIDEO_TITLE`. A bare video line has no caption (U-R1): `@caption` is empty."""
                return readsources.slot(builder.look, "video-embed.wrap.title",
                                        lambda key: builder.page_meta(source).get(key), {"@caption": None})

            def tile_accent(self, count):
                """`tiles.item-accent` (0.7.0 `reads`): the positions (from 1) of a `:::tiles` block's `count` tiles that
                print through the variant part; empty without an entry, so the part is never used."""
                picked = readsources.choice(builder.look, "tiles.item-accent",
                                            lambda key: builder.page_meta(source).get(key), lambda: count, source)
                return frozenset(i + 1 for i in picked or ())

            def _img(self, src, alt, construct):
                if re.match(r"^https?://", src):
                    try:
                        return builder.r(construct, "plain", {"src": src, "alt": alt}, source)
                    except BuildError as e:
                        raise ContentError(str(e), path=source, fix=getattr(e, "fix", None) or "fix the address")
                seen = links.url_as_browser_reads(src)   # dev #912: decide as a browser reads it
                if seen.startswith("/") or links.url_scheme(src):
                    raise ContentError("%s: image '%s' must be a relative path or an https URL"
                                       % (source, src), fix="use a relative path to a file in media/, or an https URL")
                full = posixpath.normpath(posixpath.join(base_dir, src))
                if full not in builder.media_out:
                    raise ContentError("%s: image '%s' is not a file in a media/ folder" % (source, src), fix="put the image in a media/ folder and link it by its relative path")
                try:
                    return builder.img_tag(full, alt, from_out, construct=construct)
                except BuildError as e:
                    raise ContentError(str(e), path=source, fix=getattr(e, "fix", None) or "fix the image")

            def media_url(self, src, ln=None):
                """The address (from this page) of a committed file of a media/ folder named by a relative path (schema 12, I4: a video file and its
                poster), as `_img` resolves an image, and a ContentError for any other form. A file the build did not add is refused here too."""
                seen = links.url_as_browser_reads(src)
                if seen.startswith("/") or links.url_scheme(src) or "\\" in src:
                    raise ContentError("%s: %r must be a relative path to a file in a media/ folder" % (source, src), path=source, lineno=ln,
                                       fix="commit the file under media/ and name it as media/<file>")
                full = posixpath.normpath(posixpath.join(base_dir, src))
                if full not in builder.media_out:
                    raise ContentError("%s: %r is not a file in a media/ folder" % (source, src), path=source, lineno=ln,
                                       fix="commit the file in this page's media/ folder and name it as media/<file>")
                return rel_link(from_out, builder.media_out[full])

            def media_poster(self, src, ln=None):
                """`media_url` for a video file's poster (schema 12, I4; dev 910): an image (`IMAGE_EXTS`) in this page's own `media/` folder. A PDF, another video
                or a file of any other media folder (a `../` path into the shared `content/media/` or another piece) is refused naming the fix."""
                url = self.media_url(src, ln)
                full =posixpath.normpath(posixpath.join(base_dir, src))
                if not full.startswith(posixpath.join(base_dir, "media") + "/"):
                    raise ContentError("%s: the poster %r is not in this page's own media/ folder" % (source, src), path=source, lineno=ln,
                                       fix="commit the poster in this page's media/ folder and name it as media/poster.jpg")
                if not full.lower().endswith(IMAGE_EXTS):
                    raise ContentError("%s: the poster %r is not an image (%s)" % (source, src, ", ".join(e.lstrip(".") for e in IMAGE_EXTS)), path=source, lineno=ln,
                                       fix="name an image of this page's media/ folder as the poster, such as media/poster.jpg")
                return url

            def media_file(self, src, ln=None):
                """`media_url` for a video file (schema 12, I4), with the file's own limits: 50 MiB (`configkeys.VIDEO_FILE_MAX`, Git's own warning
                line, so the site stays well inside GitHub Pages' 1 GB) and never a Git LFS pointer (the build serves the file's bytes)."""
                url = self.media_url(src, ln)
                data = builder.files.get(posixpath.normpath(posixpath.join(base_dir, src)))
                if data is not None and data[:42] == LFS_POINTER:
                    raise ContentError("%s: %r is a Git LFS pointer, not the video" % (source, src), path=source, lineno=ln,
                                       fix="commit the video itself (Git LFS is not used), or host it on a video service and link it")
                if data is not None and len(data) > VIDEO_FILE_MAX:
                    raise ContentError("%s: %r is %.1f MiB, over the %d MiB a site hosts itself" % (source, src, len(data) / 1048576.0, VIDEO_FILE_MAX // 1048576),
                                       path=source, lineno=ln, fix="host it on a video service and link it")
                return url

            def image(self, src, alt):
                return self._img(src, alt, "image")

            def block_image(self, src, alt):
                """An image inside a plugin block: the look's block-image construct (content.py asks for it)."""
                return self._img(src, alt, "block-image")

            def ref_card(self, name):
                try:
                    return builder.ref_card(name, from_out)
                except BuildError as e:
                    raise ContentError("%s: %s" % (source, e), path=getattr(e, "path", None), lineno=getattr(e, "lineno", None), fix=getattr(e, "fix", None) or "fix the problem named above, then try again")
        return Env()
