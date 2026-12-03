"""lookgrammar/constructs.py -- the look grammar's closed tables, as data (design-template-fidelity R5, #909).
Python 3.9, standard library only. Imports nothing.

Moved out of `looks.py` unchanged by `split_module.py` (design-movement-view section 10 step 1), so the
renderer and validator there can grow without the tables. `looks` re-exports every name below; the tables
are the same objects whichever module a caller reads them from.

    SLOT_KINDS          the eight slot kinds (`looks.py`'s docstring says what each one accepts)
    ASSET_KINDS         the plugin output files a look's `assets` may keep linked
    CONSTRUCTS          construct id -> {"first": release, "parts": part -> slot name -> slot kind}
    PART_FIRST          a part added to a construct that already existed, with its release
    PLACE_PARTS         a per-place part that renders what a site-wide construct's part renders, in one place:
                        {(place construct, part): (site-wide construct, part)}; it takes that part's slots
    SLOT_FIRST          a GATED slot added to a part that already existed (rule L3a), with its release and the
                        schema-N trigger without which the build fills it with ""
    OPEN_SLOT_FIRST     an UNGATED slot added to a part that already existed, with its release: always filled, so no
                        default-look part holds it (design-movement-view step G, O4a `fullTitle`)
    OPTIONAL_PARTS      parts the default look has no entry for: rendered only where the site's own look writes one, else
                        the place renders as it did before the part existed (step G, O2 and O3)
    TEXT_ONLY_PARTS     parts that are literal text only: no slot, no element (step G, O2 `steps-view.role-sep`)
    ALLOWED_ELEMENTS, VOID_ELEMENTS, IFRAME_PARTS, VIDEO_PARTS, ELEMENT_REFUSALS
                        the element allowlist and the refusals that get a line of their own
    GLOBAL_ATTRS, ELEMENT_ATTRS, NAMED_REFUSED_ATTRS, STYLE_FORM, URL_ATTRS, SCRIPT_READ_ATTRS, CLOSED_VALUES
                        the attribute allowlist, its named refusals and the closed attribute values

The slot-kind constants live here, not in `looks`, because the construct table is written in them and
`looks` imports this module: defining them there would make an import cycle.

Every table is a literal, so importing this module runs no code (segmentation rule G3). In `looks.py` the
construct table was built by calling `_c(first, **parts)`, which spells a hyphenated part name with an
underscore, and ALLOWED_ELEMENTS by splitting one string; the move wrote out the values those built (checked
equal, in order, to the tables `looks.py` built before the move). A part name here is written with its hyphen.
`_c` stays, unchanged, for the tests that plant a row with it; the table itself no longer calls it.
"""


TEXT, HTML, URL, SRCSET, POSITION, INT, EMBED, CONTACT = (
    "text", "html", "url", "srcset", "position", "int", "embed", "contact")
SLOT_KINDS = (TEXT, HTML, URL, SRCSET, POSITION, INT, EMBED, CONTACT)

# The plugin's own output files a look's `assets` may keep linked (R5.2). `css` and `js` are 0.3.1's
# `site-studio/blocks.css` and `site-studio/video.js`; `schema-4` is 0.4.0's `site-studio/schema-4.css`; `schema-5` is
# 0.5.0's `site-studio/schema-5.css`, linked only by the five 0.5.0 constructs (design-movement-view section 4.2);
# `schema-6` is 0.6.0's `site-studio/schema-6.css`, linked only by the two 0.6.0 constructs (design-adopt-parity-2 4.8).
ASSET_KINDS = ("css", "js", "schema-4", "schema-5", "schema-6")


# --------------------------------------------------------------------------------- the construct table
# Written from the code at the `site-studio--v0.3.1` tag (every markup site it has) and from the design's
# sections 3 and 8 (every construct 0.4.0 adds). `first` is the release that introduced the construct;
# PART_FIRST names a part added later to a construct that already existed. A construct a look omits renders
# with the default look's entry. Not expressible, stated: first/last/odd/even classes and any wrapper that
# depends on a value the plugin does not expose as a slot (derive reports such a construct `unmapped`).

def _c(first, **parts):
    # keyword names cannot hold a hyphen, so a part named `item-current` is spelled `item_current` here
    return {"first": first, "parts": dict((k.replace("_", "-"), v) for k, v in parts.items())}


# The slots of the site-wide `image` construct's largest part, which a per-place picture part (`steps-view.image`,
# `home-showcase.image`; step G, O3) takes: the build fills those the picture has, and an attribute holding a slot the
# picture has none for is left out, as the site-wide construct's smaller parts leave it out.
PLACE_IMAGE_SLOTS = {"src": URL, "alt": TEXT, "width": INT, "height": INT, "srcset": SRCSET, "sizes": TEXT,
                     "focus": POSITION}
# The slots of `reference-card.wrap`, which the 0.6.0 place parts `feed.item` and `home-samples.item` take (PLACE_PARTS):
# one object, so a place part can never hold a slot the site-wide part lacks, nor lack one it has.
# 0.7.0 adds the open slot `usedBy` (design-adopt-ownership-line section 6.4): the `used-by` part, filled with the first piece
# that names the reference, so the three parts sharing this table gain it together (three `OPEN_SLOT_FIRST` rows).
# 0.8.0 adds the open slot `author` (design-adopt-local-reach section 1.3): the optional part `reference-card.author`, filled
# with the reference's own `author`, so the same three parts gain it together (three more rows).
# 0.9.0 adds the open slots `type` and `channel` (design-reference-layout section 1.4): the optional parts `reference-card.type` and
# `reference-card.channel`, filled with the reference's own `type` and `channel`, so the same three parts gain them together (six rows).
REFERENCE_CARD_SLOTS = {"url": URL, "image": HTML, "title": TEXT, "site": HTML, "description": HTML, "role": HTML,
                        "usedBy": HTML, "author": HTML, "type": HTML, "channel": HTML}

CONSTRUCTS = {
    # ---- 0.3.1: every construct its code builds (content.py `_Renderer`, build.py `_Builder`)
    "tagline": {"first": "0.3.1", "parts": {"wrap": {"text": TEXT}}},
    "tiles": {"first": "0.3.1", "parts": {"wrap": {"items": HTML, "label": TEXT, "count": INT},
        "item": {"figure": TEXT, "text": TEXT, "n": INT},
        "item-accent": {"figure": TEXT, "text": TEXT, "n": INT}}},       # 0.7.0: the slots of `item` (section 6.3)
    "quote": {"first": "0.3.1", "parts": {"wrap": {"body": HTML, "by": HTML}, "by": {"who": HTML}}},
    "gallery": {"first": "0.3.1", "parts": {"wrap": {"items": HTML, "count": INT},
        "wrap-labelled": {"items": HTML, "count": INT, "label": TEXT}, "item": {"image": HTML, "caption": HTML},
        "caption": {"text": TEXT}}},
    "videos": {"first": "0.3.1", "parts": {"wrap": {"items": HTML},
        "wrap-labelled": {"items": HTML, "label": TEXT},
        "item-poster": {"url": URL, "embed": EMBED, "image": HTML, "title": TEXT, "kind": TEXT},
        "item": {"url": URL, "embed": EMBED, "title": TEXT, "host": TEXT, "kind": TEXT},
        # 0.12.0 (schema 12, dev 874): a row naming a committed video FILE; the `<video>` element is allowed only in these two parts (`VIDEO_PARTS`)
        "item-file": {"src": URL, "title": TEXT}, "item-file-poster": {"src": URL, "poster": URL, "title": TEXT}}},
    "carousel": {"first": "0.3.1", "parts": {"wrap": {"items": HTML, "label": TEXT}, "item": {"body": HTML}}},
    "video-embed": {"first": "0.3.1", "parts": {"wrap": {"embed": EMBED, "title": TEXT}}},
    "figure": {"first": "0.3.1", "parts": {"wrap": {"image": HTML, "caption": HTML}, "caption": {"text": TEXT}}},
    "image": {"first": "0.3.1", "parts": {"plain": {"src": URL, "alt": TEXT},
        "sized": {"src": URL, "alt": TEXT, "width": INT, "height": INT},
        "sized-set": {"src": URL, "alt": TEXT, "width": INT, "height": INT, "srcset": SRCSET, "sizes": TEXT},
        "plain-pos": {"src": URL, "alt": TEXT, "focus": POSITION},
        "sized-pos": {"src": URL, "alt": TEXT, "width": INT, "height": INT, "focus": POSITION},
        "sized-set-pos": {"src": URL, "alt": TEXT, "width": INT, "height": INT, "srcset": SRCSET, "sizes": TEXT,
            "focus": POSITION}}},
    "block-image": {"first": "0.3.1", "parts": {"plain": {"src": URL, "alt": TEXT},
        "sized": {"src": URL, "alt": TEXT, "width": INT, "height": INT},
        "sized-set": {"src": URL, "alt": TEXT, "width": INT, "height": INT, "srcset": SRCSET, "sizes": TEXT}}},
    "reference-card": {"first": "0.3.1", "parts": {
        "wrap": REFERENCE_CARD_SLOTS, "used-by": {"title": TEXT, "url": URL, "cardTitle": TEXT},
        "site": {"text": TEXT}, "description": {"text": TEXT}, "role": {"text": TEXT},
        # 0.8.0 (design-adopt-local-reach section 1.3): the author part, and the three text-only words `@kind` prints
        "author": {"text": TEXT}, "kind-page": {}, "kind-article": {}, "kind-video": {},
        # 0.9.0 (design-reference-layout section 1.4): the type and channel parts, each a text of its own
        "type": {"text": TEXT}, "channel": {"text": TEXT}}},
    "reference-grid": {"first": "0.3.1", "parts": {"wrap": {"items": HTML}}},
    "card": {"first": "0.3.1", "parts": {
        "wrap": {"url": URL, "image": HTML, "title": TEXT, "teaser": HTML, "meta": HTML, "number": HTML,
            "kicker": HTML, "fullTitle": TEXT, "position": HTML},
        "teaser": {"text": TEXT}, "meta": {"text": TEXT}, "number": {"n": INT, "text": TEXT},
        # 0.10.0 (design-publish-preflight section 5.2): the card's own picture part, a per-place part (`PLACE_PARTS`)
        "image": PLACE_IMAGE_SLOTS}},
    "cards": {"first": "0.3.1", "parts": {"wrap": {"items": HTML, "group": TEXT}}},
    "group": {"first": "0.3.1", "parts": {"wrap": {"title": TEXT, "cards": HTML, "count": HTML, "group": TEXT}}},
    "portfolio": {"first": "0.3.1", "parts": {
        "wrap": {"title": TEXT, "tagline": HTML, "intro": HTML, "cards": HTML, "slug": TEXT}}},
    "piece": {"first": "0.3.1", "parts": {
        "wrap": {"title": TEXT, "meta": HTML, "body": HTML, "back": HTML, "slug": TEXT, "portfolio": TEXT,
            "group": TEXT, "link": HTML, "teaser": HTML, "roles": HTML, "details": HTML, "resumeEntry": HTML},
        # 0.12.0 (design-site-studio-details-import-windows section 3.2, D2): a portfolio's `pieceView` ("hero", "single") prints the piece through
        # one of these, with a plugin default each. They hold every slot `wrap` does, and each gives the piece's first picture (`image`) and the
        # detail list (`details`) or the link to the first detail (`firstDetail`).
        "hero": {"title": TEXT, "meta": HTML, "body": HTML, "back": HTML, "slug": TEXT, "portfolio": TEXT, "group": TEXT, "link": HTML,
            "teaser": HTML, "roles": HTML, "image": HTML, "details": HTML, "resumeEntry": HTML},
        "single": {"title": TEXT, "meta": HTML, "body": HTML, "back": HTML, "slug": TEXT, "portfolio": TEXT, "group": TEXT, "link": HTML,
            "teaser": HTML, "roles": HTML, "image": HTML, "firstDetail": HTML, "resumeEntry": HTML}}},
    "meta-list": {"first": "0.3.1", "parts": {"wrap": {"items": HTML}, "item": {"name": TEXT, "value": TEXT}}},
    # `nav.item` and `nav.link` take a `contact` url (0.6.0): a `nav.extra` item (schema 6) may be a mailto: address and
    # renders through them; every built-in item is a relative link, which a contact slot prints as a url slot does
    "nav": {"first": "0.3.1", "parts": {"wrap": {"items": HTML}, "item": {"url": CONTACT, "label": TEXT},
        "item-current": {"url": URL, "label": TEXT}, "link": {"url": CONTACT, "label": TEXT},
        "link-current": {"url": URL, "label": TEXT}, "brand": {"url": URL, "label": TEXT},
        "brand-current": {"url": URL, "label": TEXT}, "item-section": {"url": URL, "label": TEXT},
        "link-section": {"url": URL, "label": TEXT}}},
    "contact": {"first": "0.3.1", "parts": {"wrap": {"items": HTML}, "heading": {},
        "item-mail": {"label": TEXT, "href": CONTACT, "text": TEXT},
        "item-link": {"label": TEXT, "url": URL, "text": TEXT}, "item-text": {"label": TEXT, "text": TEXT}}},
    "photo": {"first": "0.3.1", "parts": {"wrap": {"image": HTML}}},
    "endorsement": {"first": "0.3.1", "parts": {"wrap": {"quote": TEXT, "by": HTML}, "by": {"who": TEXT}}},
    "feed": {"first": "0.3.1", "parts": {"wrap": {"grid": HTML}, "item": REFERENCE_CARD_SLOTS}},
    "home": {"first": "0.3.1", "parts": {"wrap": {"title": TEXT, "body": HTML, "eyebrow": HTML, "role": HTML},
        "intro": {"photo": HTML, "intro": HTML, "endorsement": HTML}, "featured": {"cards": HTML},
        "eyebrow": {"text": TEXT}, "role": {"text": TEXT}}},
    "about": {"first": "0.3.1", "parts": {
        "wrap": {"title": TEXT, "photo": HTML, "intro": HTML, "endorsement": HTML, "contact": HTML}}},
    "resume": {"first": "0.3.1", "parts": {
        "wrap": {"title": TEXT, "download": HTML, "body": HTML, "contact": HTML, "links": HTML},
        "download": {"url": URL}}},
    # ---- 0.4.0: constructs new in this release (their default entries and code arrive with steps 1.3 to 1.5)
    "quotes": {"first": "0.4.0", "parts": {"wrap": {"items": HTML, "label": TEXT, "count": INT},
        "item": {"body": HTML, "by": HTML}, "by": {"who": HTML}}},
    "gallery-video": {"first": "0.4.0", "parts": {
        "item": {"url": URL, "embed": EMBED, "image": HTML, "title": TEXT, "caption": HTML},
        "caption": {"text": TEXT, "url": URL, "embed": EMBED, "title": TEXT}}},
    "back-link": {"first": "0.4.0", "parts": {"wrap": {"url": URL, "label": TEXT}}},
    "resume-role": {"first": "0.4.0", "parts": {"wrap": {"role": HTML, "org": HTML, "body": HTML},
        "wrap-bare": {"role": HTML, "body": HTML},
        "anchor": {"id": TEXT}}},          # 0.12.0 (schema 12, R1): the empty anchor a card's `{#id}` writes before it
    "roles-view": {"first": "0.4.0", "parts": {"wrap": {"items": HTML},
        "item": {"heading": HTML, "url": URL, "titles": TEXT, "period": TEXT, "previously": HTML, "employer": TEXT,
            "image": HTML, "kicker": HTML, "teaser": HTML, "meta": HTML},     # 0.8.0: teaser and meta (open slots)
        "item-current": {"heading": HTML, "url": URL, "titles": TEXT, "period": TEXT, "previously": HTML,
            "employer": TEXT, "image": HTML, "kicker": HTML, "teaser": HTML, "meta": HTML}, "heading": {"employer": TEXT}, "heading-multi": {"count": INT, "employer": TEXT},
        "previously": {"items": HTML}, "previously-item": {"url": URL, "title": TEXT, "period": TEXT}}},
    "showcase-view": {"first": "0.4.0", "parts": {"wrap": {"items": HTML, "label": TEXT},
        "item": {"url": URL, "image": HTML, "role": HTML, "title": TEXT, "kicker": HTML, "fullTitle": TEXT},
        "role": {"text": TEXT}}},
    "map-view": {"first": "0.4.0", "parts": {"wrap": {"map": HTML, "list": HTML}, "list": {"items": HTML},
        "list-item": {"url": URL, "title": TEXT}}},
    "home-showcase": {"first": "0.4.0", "parts": {"wrap": {"items": HTML},
        "item": {"url": URL, "image": HTML, "role": HTML, "title": TEXT, "kicker": HTML, "fullTitle": TEXT},
        "role": {"text": TEXT}, "image": PLACE_IMAGE_SLOTS}},
    "home-samples": {"first": "0.4.0", "parts": {"wrap": {"items": HTML}, "item": REFERENCE_CARD_SLOTS}},
    "home-links": {"first": "0.4.0", "parts": {"wrap": {"items": HTML}, "item": {"url": URL, "label": TEXT}}},
    # ---- 0.5.0 (design-movement-view section 4.2): new plugin markup lives in new constructs only, each linking
    # `schema-5.css` by its own `assets` entry. A value printed inside an existing part reaches it through a gated slot
    # (SLOT_FIRST below), filled with the new construct's markup by the call site that links that construct's asset.
    "steps-view": {"first": "0.5.0", "parts": {"wrap": {"items": HTML, "label": TEXT, "count": INT},
        "item": {"url": URL, "image": HTML, "number": HTML, "kicker": HTML, "title": TEXT, "role": HTML,
            "fullTitle": TEXT},
        "number": {"n": INT}, "role": {"text": TEXT}, "role-sep": {}, "image": PLACE_IMAGE_SLOTS}},
    "kicker": {"first": "0.5.0", "parts": {"wrap": {"text": TEXT}}},
    "card-picture": {"first": "0.5.0", "parts": {"wrap": {"image": HTML}}},
    "piece-link": {"first": "0.5.0", "parts": {"wrap": {"url": URL, "label": TEXT}}},
    "piece-teaser": {"first": "0.5.0", "parts": {"wrap": {"text": TEXT}}},
    # ---- 0.6.0 (design-adopt-parity-2 section 4.8), under 0.5.0's rule: the two new constructs each link
    # `schema-6.css` by their own `assets` entry, and reach an existing part through a gated slot (`group.wrap` `count`,
    # `piece.wrap` `roles`), filled only under that row's schema-6 trigger.
    "group-count": {"first": "0.6.0", "parts": {"wrap": {"n": INT, "unit": TEXT}}},
    "piece-roles": {"first": "0.6.0", "parts": {"wrap": {"items": HTML},
        "item": {"title": TEXT, "period": HTML}, "item-current": {"title": TEXT, "period": HTML},
        "period": {"text": TEXT}}},
    # ---- 0.12.0 (design-site-studio-details-import-windows sections 3.1 to 3.4; dev 886, 878): detail pages, the piece views, the timeline and the
    # resume link. Each is a construct of its own, with a plugin default and NO `assets` entry (plugin markup only; the classes are `ss-` prefixed and
    # a look styles them). A piece with no detail and no `resume:` prints none of them, so no tree 0.11.0 accepted changes a byte.
    "piece-details": {"first": "0.12.0", "parts": {"wrap": {"items": HTML},
        "item": {"url": URL, "title": TEXT, "summary": HTML}, "summary": {"text": TEXT},
        "first": {"url": URL, "title": TEXT}}},
    "detail": {"first": "0.12.0", "parts": {
        "wrap": {"title": TEXT, "summary": HTML, "body": HTML, "back": HTML, "nav": HTML, "slug": TEXT, "piece": TEXT, "portfolio": TEXT},
        "summary": {"text": TEXT}, "nav": {"prev": HTML, "next": HTML},
        "prev": {"url": URL, "title": TEXT}, "next": {"url": URL, "title": TEXT}}},
    "timeline": {"first": "0.12.0", "parts": {"wrap": {"items": HTML, "count": INT}, "item": {"image": HTML, "caption": HTML},
        "caption": {"text": TEXT}}},
    "piece-resume": {"first": "0.12.0", "parts": {"wrap": {"label": TEXT, "url": URL, "title": TEXT}}},
    "resume-pieces": {"first": "0.12.0", "parts": {"wrap": {"label": TEXT, "items": HTML},
        "item": {"url": URL, "title": TEXT, "sep": TEXT}}},
}

# A part added to a construct that already existed, with the release that added it. Anything not named
# here was born with its construct.
PART_FIRST = {
    ("reference-card", "role"): "0.4.0",
    ("card", "number"): "0.4.0",
    ("nav", "link"): "0.4.0", ("nav", "link-current"): "0.4.0",
    ("home", "eyebrow"): "0.4.0", ("home", "role"): "0.4.0",
    ("home-showcase", "image"): "0.5.0",
    ("nav", "brand"): "0.6.0", ("nav", "brand-current"): "0.6.0",
    ("nav", "item-section"): "0.6.0", ("nav", "link-section"): "0.6.0",
    ("feed", "item"): "0.6.0", ("home-samples", "item"): "0.6.0",
    # 0.7.0 (design-adopt-ownership-line sections 6.3 and 6.4): a variant tile a `reads` choice picks, and the part that
    # fills `{{usedBy}}`. Both optional: no default entry, so no tree's bytes move.
    ("tiles", "item-accent"): "0.7.0", ("reference-card", "used-by"): "0.7.0",
    # 0.8.0 (design-adopt-local-reach section 1.3): the author part and the three words `@kind` prints. All optional: no
    # default entry, so no tree's bytes move.
    ("reference-card", "author"): "0.8.0", ("reference-card", "kind-page"): "0.8.0",
    ("reference-card", "kind-article"): "0.8.0", ("reference-card", "kind-video"): "0.8.0",
    # 0.9.0 (design-reference-layout section 1.4): the type and channel parts. Both optional: no default entry, so no tree's bytes move.
    ("reference-card", "type"): "0.9.0", ("reference-card", "channel"): "0.9.0",
    # 0.10.0 (design-publish-preflight section 5.2, dev 1068): the card's own picture part. Optional: no default entry, so no tree's bytes move.
    ("card", "image"): "0.10.0",
    # 0.12.0 (design-site-studio-details-import-windows section 3.2): the two piece views. Each has a default entry, used only under a portfolio's
    # `pieceView` (schema 12), so no tree's bytes move.
    ("piece", "hero"): "0.12.0", ("piece", "single"): "0.12.0",
    # 0.12.0 (dev 874, R1): a committed video file's two markups, and a resume role card's id anchor. Each has a default entry, used only at schema 12.
    ("videos", "item-file"): "0.12.0", ("videos", "item-file-poster"): "0.12.0", ("resume-role", "anchor"): "0.12.0",
}

# A place part (design-adopt-parity-2 section 4.8; it generalises 0.5.0's `lookfiles/renderlog.py` `PLACE_PICTURES`):
# {(place construct, part): (site-wide construct, part)}. The place part has exactly the site-wide part's slots and is an
# `OPTIONAL_PARTS` part: where a site's look writes it, what the site-wide part renders in that place renders through
# it; where it does not, the place renders through the site-wide part as before. Read by the build (which part to render
# through), by derive (which reading to try when the site-wide one is unmapped or ambiguous) and by `looks.needs` (a slot
# of a place part needs what the same slot of the site-wide part needs).
PLACE_PARTS = {
    ("steps-view", "image"): ("image", "sized-set-pos"),
    ("home-showcase", "image"): ("image", "sized-set-pos"),
    ("feed", "item"): ("reference-card", "wrap"),
    ("home-samples", "item"): ("reference-card", "wrap"),
    # 0.10.0 (design-publish-preflight section 5.2): `card.image`, the picture of a grid, featured or home card, with its own `sizes`.
    # Derive does NOT read it (`lookfiles.places.DERIVED_PLACES`): a derived look is what it was.
    ("card", "image"): ("image", "sized-set-pos"),
}

# Rule L3a (design-movement-view section 4.3; OURS, amends 0.4.0 L3): a slot added to a part that already existed,
# {(construct, part, slot): (release, trigger)}. The slot is GATED: the build fills it with "" unless the piece's own
# portfolio holds the schema-N trigger named here (`keytables.active_triggers`), so a default-look part may gain the
# placeholder and no tree an earlier release accepted changes by a byte. `DefaultLookFrozen` removes only these
# placeholders, and only while their release is newer than the compared tag; that test holds the entries as a literal.
SLOT_FIRST = {
    ("card", "wrap", "kicker"): ("0.5.0", "cardKicker"),
    ("roles-view", "item", "image"): ("0.5.0", "cardImage"),
    ("roles-view", "item", "kicker"): ("0.5.0", "cardKicker"),
    ("roles-view", "item-current", "image"): ("0.5.0", "cardImage"),
    ("roles-view", "item-current", "kicker"): ("0.5.0", "cardKicker"),
    ("piece", "wrap", "link"): ("0.5.0", "pieceLink"),
    ("piece", "wrap", "teaser"): ("0.5.0", "pieceTeaser"),
    ("showcase-view", "item", "kicker"): ("0.5.0", "cardKicker"),
    ("home-showcase", "item", "kicker"): ("0.5.0", "cardKicker"),
    ("group", "wrap", "count"): ("0.6.0", "groupCount"),
    ("piece", "wrap", "roles"): ("0.6.0", "pieceRoles"),
}

# Step G (O4a; coordinator 2026-11-19): an UNGATED slot added to a part that already existed, {(construct, part, slot):
# release}. The build always fills it (`fullTitle`: the piece's own `title`, never `shortTitle`), so a default-look part
# may NEVER hold it: every tree's output would change. `looks.needs` reads it as it reads SLOT_FIRST; `DefaultLookFrozen`
# holds it as a second literal beside the gated one and refuses it in any default part. `steps-view.item` holds
# `fullTitle` too, born with its 0.5.0 construct, so it is not a row here (as `steps-view`'s new parts are not PART_FIRST).
OPEN_SLOT_FIRST = {
    ("card", "wrap", "fullTitle"): "0.5.0",
    ("showcase-view", "item", "fullTitle"): "0.5.0",
    ("home-showcase", "item", "fullTitle"): "0.5.0",
    # 0.6.0 (design-adopt-parity-2 section 4.8): the group's own value (for a class such as `t-grid-{{group}}`; empty
    # outside a group), and the bare video line's title (its caption when it has one, else `Video`: the default look
    # keeps its literal `title="Video"`, so its bytes do not move).
    ("cards", "wrap", "group"): "0.6.0",
    ("group", "wrap", "group"): "0.6.0",
    ("video-embed", "wrap", "title"): "0.6.0",
    # 0.7.0 (design-adopt-ownership-line section 5, owner decision 2): the card's number led by its running position on
    # the page, across groups, and the whole joined number string in ONE copy of `card.number`. No default part holds
    # either, so no tree's bytes move.
    ("card", "wrap", "position"): "0.7.0",
    ("card", "number", "text"): "0.7.0",
    # 0.7.0 (section 6.4): `usedBy`, in the three parts that share `REFERENCE_CARD_SLOTS`
    ("reference-card", "wrap", "usedBy"): "0.7.0",
    ("feed", "item", "usedBy"): "0.7.0",
    ("home-samples", "item", "usedBy"): "0.7.0",
    # 0.8.0 (design-adopt-local-reach sections 1.2 and 1.3): a roles card's `teaser` and `meta`, the reference card's `author`
    # in the three parts that share `REFERENCE_CARD_SLOTS`, and the using piece's card title in the `used-by` part. No default
    # part holds any of them, so no tree's bytes move.
    ("roles-view", "item", "teaser"): "0.8.0",
    ("roles-view", "item", "meta"): "0.8.0",
    ("roles-view", "item-current", "teaser"): "0.8.0",
    ("roles-view", "item-current", "meta"): "0.8.0",
    ("reference-card", "wrap", "author"): "0.8.0",
    ("feed", "item", "author"): "0.8.0",
    ("home-samples", "item", "author"): "0.8.0",
    ("reference-card", "used-by", "cardTitle"): "0.8.0",
    # 0.9.0 (design-reference-layout section 1.4): the reference's `type` and `channel`, in the three parts that share
    # `REFERENCE_CARD_SLOTS`. No default part holds either, so no tree's bytes move.
    ("reference-card", "wrap", "type"): "0.9.0",
    ("feed", "item", "type"): "0.9.0",
    ("home-samples", "item", "type"): "0.9.0",
    ("reference-card", "wrap", "channel"): "0.9.0",
    ("feed", "item", "channel"): "0.9.0",
    ("home-samples", "item", "channel"): "0.9.0",
    # 0.12.0 (design-site-studio-details-import-windows sections 3.1 and 3.4): `piece.wrap`'s detail list and the resume entry the piece belongs to. No
    # default part holds either (an unplaced one is inserted by the build, only for a piece that has one), so no tree's bytes move.
    ("piece", "wrap", "details"): "0.12.0",
    ("piece", "wrap", "resumeEntry"): "0.12.0",
}

# A top-level key of a look file, with the release that added it (design-adopt-ownership-line section 2.1): 0.6.0 refuses
# an unknown top-level key, so the KEY needs 0.7.0 whatever it holds, `{}` included (step 0, U-B1, TESTED). `named` is
# read by the grammar from step 6b; until then `looks.parse` refuses it as unknown, and this row still says what it needs.
TOP_KEY_FIRST = {"reads": "0.7.0", "named": "0.7.0"}

# Step G (O2, O3): parts the default look has NO entry for. A site's own look may write one; where it does not, the
# place renders exactly as before the part existed (the separator " / ", the site-wide `image` construct).
# 0.6.0 adds the four nav parts of design-adopt-parity-2 section 4.5 and the two reference-card place parts (4.8).
# `tiles.item-first` is NOT built: probe P-A was answered `default` (the group file), so the set-apart tile is an ACCEPT.
OPTIONAL_PARTS = frozenset((("steps-view", "role-sep"), ("steps-view", "image"), ("home-showcase", "image"),
                            ("nav", "brand"), ("nav", "brand-current"), ("nav", "item-section"),
                            ("nav", "link-section"), ("feed", "item"), ("home-samples", "item"),
                            ("tiles", "item-accent"), ("reference-card", "used-by"), ("reference-card", "author"),
                            ("reference-card", "kind-page"), ("reference-card", "kind-article"),
                            ("reference-card", "kind-video"), ("reference-card", "type"),
                            ("reference-card", "channel"), ("card", "image")))
# Parts that are literal text and nothing else (no slot: the table gives none; no element: `looks.check_part`).
TEXT_ONLY_PARTS = frozenset((("steps-view", "role-sep"), ("reference-card", "kind-page"),
                             ("reference-card", "kind-article"), ("reference-card", "kind-video")))
# The slots of PLACE_IMAGE_SLOTS a picture may have no value for, so the build may leave them unfilled (`img_tag` fills
# width and height only for a file with a pixel size, srcset and sizes only with size copies, focus only with a
# position; src and alt always). Each must be the whole value of its own attribute (`lookgrammar/optionalparts.py`).
PLACE_IMAGE_MAY_BE_EMPTY = ("width", "height", "srcset", "sizes", "focus")
# The two private-use characters a part's slot stands as while its markup is checked (`looks._replace_slots`), here so
# `lookgrammar/optionalparts.py` reads the same ones `looks` writes.
SENT_OPEN, SENT_CLOSE = "", ""


# ----------------------------------------------------------------------------- the element and attribute lists
# ALLOWED_ELEMENTS: flow and phrasing elements, plus `img picture source time`. `iframe` is allowed only in
# the (construct, part) pairs of IFRAME_PARTS. Everything else is refused; the ones below get their own line.
ALLOWED_ELEMENTS = frozenset((
    "a", "abbr", "article", "aside", "b", "blockquote", "br", "cite", "code", "dd", "div", "dl", "dt", "em",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "i", "li", "nav",
    "ol", "p", "q", "section", "small", "span", "strong", "sub", "sup", "table", "tbody", "td", "th", "thead",
    "tr", "ul", "img", "picture", "source", "time",
))
VOID_ELEMENTS = frozenset(("br", "hr", "img", "source"))
# `videos.item` is where a look MAY place a live player (design decision 34); `video-embed.wrap` is 0.3.1's
# bare video line, which has been a live embed since 0.2.0 and so is frozen as one (the default look carries it).
IFRAME_PARTS = frozenset((("videos", "item"), ("videos", "item-poster"), ("video-embed", "wrap")))
# `<video>` is a look element only where the plugin writes a committed video file (schema 12, dev 874): a look restyles that markup, and nowhere else may carry one.
VIDEO_PARTS = frozenset((("videos", "item-file"), ("videos", "item-file-poster")))

ELEMENT_REFUSALS = {
    "script": "a look is markup, never code",
    "style": "a look carries no stylesheet text; name a stylesheet file in `stylesheets` instead",
    "link": "a look may not load a file; name a stylesheet in `stylesheets` instead",
    "meta": "a look renders part of a page, never its head",
    "base": "a look may not change how every link on the page resolves",
    "form": "a look is not a form",
    "input": "a look is not a form",
    "button": "a look is not a form",
    "textarea": "a look is not a form",
    "select": "a look is not a form",
    "object": "a look may not embed a plugin object",
    "embed": "a look may not embed a plugin object",
    "svg": "a look's own SVG is a decoration only, read by the decoration rules (the map's SVG arrives through an `html` slot)",
    "math": "a look may not carry MathML",
    "video": "a video element is allowed only in `videos.item-file` and `videos.item-file-poster`; elsewhere it links a video through the `videos` construct",
    "audio": "a look may not load media",
    "template": "a look may not carry an inert document fragment",
    "iframe": "an iframe is allowed only in `videos.item` and `video-embed.wrap`",
}

GLOBAL_ATTRS = frozenset(("class", "id", "lang", "dir", "title", "hidden", "role", "tabindex"))
ELEMENT_ATTRS = {
    "a": frozenset(("href", "rel", "target", "hreflang")),
    "img": frozenset(("src", "srcset", "sizes", "alt", "width", "height", "loading", "decoding", "style")),
    "source": frozenset(("srcset", "sizes", "media", "type")),
    "time": frozenset(("datetime",)),
    "ol": frozenset(("start", "reversed")),
    "li": frozenset(("value",)),
    "td": frozenset(("colspan", "rowspan")),
    "th": frozenset(("colspan", "rowspan")),
    "blockquote": frozenset(("cite",)),
    "q": frozenset(("cite",)),
    "iframe": frozenset(("src", "title", "loading", "allow", "allowfullscreen", "referrerpolicy")),
    "video": frozenset(("controls", "preload", "src", "poster")),
}
# the (element, attribute) pairs the 0.3.1 code writes that are NOT look markup: kept here so the inventory
# test can print and reason about each (R5N-7). `link`/`script` are the plugin-asset tags `asset_html` writes,
# `meta`/`link`/`html` the page head and redirect page `emit_page` and `build_index_redirect` write.
NAMED_REFUSED_ATTRS = {
    "srcdoc": "an inline document would run as a page of its own",
    "poster": "a poster loads a file; a video facade's image is an `img` made by the plugin",
    "ping": "a ping sends a request to a third party on click",
    "formaction": "a look is not a form",
    "action": "a look is not a form",
    "background": "a background attribute loads a file",
    "xlink:href": "a look may not carry SVG links",
    "style": "`style` is refused except the one exact form `style=\"object-position: {{focus}}\"` on `img`",
}
STYLE_FORM = "object-position: {{focus}}"

# URL-bearing attributes: only a slot of the named kinds, alone, or a relative literal (rule 4). The plugin's
# own scripts read `data-embed`; every attribute a shipped script reads is URL-bearing with an exact slot
# form (R5N-5), derived by a test from the script text so a new one fails there until it is listed here.
URL_ATTRS = {"href": (URL, CONTACT), "src": (URL, EMBED), "srcset": (SRCSET,), "cite": (URL,),
             "data-embed": (EMBED,), "poster": (URL,)}
SCRIPT_READ_ATTRS = {"data-embed": "embed"}

# Attribute VALUES that carry letters are a closed set per attribute (R5N-9). A literal outside its set is
# refused in every look; a `text` slot is never accepted where a closed set applies (the plugin chooses).
_ROLES = ("region", "group", "img", "list", "listitem", "navigation", "presentation", "none", "figure",
          "article", "banner", "contentinfo", "main", "complementary", "heading", "link", "separator",
          "term", "definition", "note")
CLOSED_VALUES = {
    "rel": ("noopener", "noreferrer", "nofollow", "external", "author", "me"),
    "loading": ("lazy", "eager"),
    "preload": ("metadata", "none"),
    "decoding": ("async", "sync", "auto"),
    "target": ("_blank", "_self"),
    "dir": ("ltr", "rtl", "auto"),
    "type": ("image/avif", "image/webp", "image/jpeg", "image/png", "image/gif"),
    "role": _ROLES,
    "referrerpolicy": ("no-referrer", "no-referrer-when-downgrade", "origin", "origin-when-cross-origin",
                       "same-origin", "strict-origin", "strict-origin-when-cross-origin"),
    "allow": ("fullscreen", "picture-in-picture", "encrypted-media", "autoplay", "clipboard-write"),
}
