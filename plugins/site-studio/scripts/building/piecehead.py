"""piecehead: a piece's dated roles under schema 6's `pieceRoles` (design-adopt-parity-2 section 4.4), the one reading
both the piece page and the roles view print.

    roles(piece)                  [(title, dates or None)] of the piece's `role`, in the order written
    current_entries(piece, look)  the indices of the entries the piece marks current (in the order picked), () when it is
                                  not `current: true`
    current_entry(piece, look)    the first of them, or None
    card_entry(piece, look)       the entry a roles card shows: the current one, else the first
    roles_slot(builder, piece, out)  the gated `piece.wrap` `roles` slot

Schema 12 (design-site-studio-details-import-windows sections 3.1, 3.2 and 3.4; dev 886, 878) adds the pieces of a piece page that belong to its
detail pages and its resume entry, each "" for a piece that has none (so a schema-11 page is what it was):

    visible_details(piece)           the detail pages the piece's list and links show: the non-draft ones, in order
    details_list_html(builder, piece, out)   `piece-details.wrap`: each detail a link with its title and summary
    first_detail_html(builder, piece, out)   `piece-details.first`: the link to the first detail, under its title
    piece_resume_html(builder, piece, out)   `piece-resume.wrap`: "Part of <entry>", linked to the entry's anchor on the resume page
    ResumeIds                        what the resume page's renderer asks (`content._Renderer.entry`): the ids a piece's `resume:` names and the
                                     `resume-pieces` markup of one entry

Which entry is current is data, never a reading of the order: under `current: true` it is the one `currentRole` names
(a position from 1), else the first (probe P-R was answered `default`: "the first"). Without `pieceRoles` nothing here
is read: `role` is what it was in 0.5.x and `currentRole` is a free key, so no tree 0.5.x accepted changes. A malformed
entry and a `currentRole` beyond the list were refused when the content was read (`contentmodel/pagefiles.py`), so a
`ValueError` here is a fault that is still turned into a refusal naming the piece, never a traceback.

0.7.0 (design-adopt-ownership-line section 6.2): which entries are current is read through the effective look's
`reads` `piece-roles.item-current` (`building/readsources.py`), still only under `current: true` (0.6.0's gate). With no
entry the chain is 0.6.0's, `currentRole` then the first. `look` defaults to None, which reads that chain: the roles
view's card (`views._dated_rows`) calls `card_entry` without one, so it does not read an entry yet."""

from configschema.configkeys import RESUME_LABEL_DEFAULTS
from contentmodel import details as detailmodel, keytables, pagefiles
from contentmodel.errors import ContentError

import looks

from building import readsources
from building.tokens import rel_link


def on(builder, piece):
    """True when the piece's OWN portfolio holds `pieceRoles`."""
    return "pieceRoles" in keytables.active_triggers(builder.model.portfolio(piece.portfolio).settings)


def roles(piece):
    """[(title, dates or None)] of the piece's `role` (a list, or one line read as one entry); [] when it has none."""
    value = piece.meta.get("role")
    if value is None:
        return []
    try:
        return pagefiles.role_entries(value)
    except ValueError as e:
        raise ContentError("%s: front matter 'role' must be a list of roles, each Title (dates): %s" % (piece.source, e),
                           path=piece.source, fix="write each role as Title (dates), or remove pieceRoles")


def current_entries(piece, look=None):
    """The indices (from 0, in the order picked) of the entries the piece marks current under `current: true`: those
    the look's `reads` `piece-roles.item-current` picks, else `currentRole` minus one (absent, the first); () when the
    piece is not `current: true`. A position the entry reads outside the list is refused, naming the piece."""
    if piece.meta.get("current") is not True:
        return ()
    return readsources.choice(look, "piece-roles.item-current", piece.meta.get, lambda: len(roles(piece)), piece.source)


def current_entry(piece, look=None):
    """The index (from 0) of the first entry the piece marks current (`current_entries`); None when it is not
    `current: true`."""
    cur = current_entries(piece, look)
    return cur[0] if cur else None


def card_entry(piece, look=None):
    """The index of the entry a roles card shows for the piece: its current entry, else the first."""
    cur = current_entry(piece, look)
    return 0 if cur is None else cur


def roles_slot(builder, piece, out):
    """The gated `piece.wrap` `roles` slot: `piece-roles.wrap` holding each entry in the order written, through `item`
    (`item-current` for the current entry) and its `period` part when the entry has dates, with the link to
    `schema-6.css`. "" without the trigger of the piece's own portfolio, or for a piece with no `role`."""
    if not on(builder, piece):
        return ""
    entries = roles(piece)
    if not entries:
        return ""
    cur = current_entries(piece, builder.look)
    items = []
    for i, (title, dates) in enumerate(entries):
        period = builder.r("piece-roles", "period", {"text": dates}, piece.source) if dates else ""
        items.append(builder.r("piece-roles", "item-current" if i in cur else "item",
                               {"title": title, "period": period}, piece.source))
    markup = builder.assets(out, "piece-roles") + builder.r("piece-roles", "wrap", {"items": "".join(items)},
                                                            piece.source)
    return looks.gate("piece", "wrap", "roles", keytables.active_triggers(
        builder.model.portfolio(piece.portfolio).settings), markup)


# ---------------------------------------------------------------- schema 12: details and the resume entry

RESUME_OUT = "resume/index.html"


def visible_details(piece):
    """The detail pages the piece's list, its first-detail link and the details' own previous and next show: the non-draft ones, in order. A draft detail
    is built in a preview (it has its page) and is in no list: `draft: true` leaves it out of the piece's list (design section 3.1)."""
    return [d for d in getattr(piece, "details", None) or () if not d.draft]


def details_list_html(builder, piece, out):
    """`piece-details.wrap` over the piece's visible details, each `item` a link to the detail with its title and, when it has one, its `summary` through
    the `summary` part; "" for a piece with none (zero bytes, not an empty list)."""
    shown = visible_details(piece)
    if builder.grammar < 12 or not shown:
        return ""
    items = []
    for d in shown:
        summary = builder.r("piece-details", "summary", {"text": d.summary}, d.source) if d.summary else ""
        items.append(builder.r("piece-details", "item", {"url": rel_link(out, d.out), "title": d.title, "summary": summary}, d.source))
    return builder.r("piece-details", "wrap", {"items": "".join(items)}, piece.source)


def first_detail_html(builder, piece, out):
    """`piece-details.first`: the link to the piece's first visible detail, labelled with that detail's title; "" for a piece with none."""
    shown = visible_details(piece)
    if builder.grammar < 12 or not shown:
        return ""
    return builder.r("piece-details", "first", {"url": rel_link(out, shown[0].out), "title": shown[0].title}, shown[0].source)


def entry_id(entry):
    """The id a resume entry answers to: its explicit `{#id}`, else its derived slug."""
    return entry.explicit or entry.derived


def resume_label(builder, key):
    """`resume.piecesLabel` or `resume.pieceLabel` (schema 12): the person's word, else the default word (`RESUME_LABEL_DEFAULTS`)."""
    return (builder.cfg.resume or {}).get(key, RESUME_LABEL_DEFAULTS[key])


def piece_resume_html(builder, piece, out):
    """`piece-resume.wrap`: the label (`resume.pieceLabel`, "Part of"), then a link to the entry the piece's `resume:` names, at its anchor on the resume
    page, with the entry's heading text; "" for a piece with no `resume:` (and below schema 12)."""
    entry = getattr(piece, "resume_entry", None)
    if builder.grammar < 12 or entry is None:
        return ""
    return builder.r("piece-resume", "wrap", {"label": resume_label(builder, "pieceLabel"), "url": "%s#%s" % (rel_link(out, RESUME_OUT), entry_id(entry)),
                                              "title": detailmodel.plain_text(entry.text)}, piece.source)


class ResumeIds(object):
    """What the resume page's Markdown renderer asks the build (`content._Renderer.entry`, schema 12 R1): which heading ids to print, and the
    `resume-pieces` markup that follows an entry. Built from the model's pieces and their resolved `resume_entry`, so it holds exactly what
    `content._check_resume_links` accepted.

    wanted          the derived slugs a piece's `resume:` names, for a heading with no `{#id}` of its own (an explicit id is printed whatever names it, and an
                    id some heading writes explicitly is never also a derived one: `details.resolve` reads the explicit one first)
    pieces_html(id) `resume-pieces.wrap` over the pieces that name `id`, in portfolio then piece order, or "" for none"""

    def __init__(self, builder, from_out):
        self.builder, self.from_out = builder, from_out
        self.by_id = {}
        for pf in builder.model.portfolios:
            for piece in pf.pieces:
                entry = getattr(piece, "resume_entry", None)
                if entry is not None:
                    self.by_id.setdefault(entry_id(entry), []).append(piece)
        explicit = set(e.explicit for e in getattr(builder.model, "resume_entries", ()) if e.explicit)
        self.wanted = frozenset(i for i in self.by_id if i not in explicit)
        self._done = {}

    def pieces_html(self, ident):
        found = self.by_id.get(ident)
        if not found:
            return ""
        if ident not in self._done:
            b, source = self.builder, self.builder.model.resume.source
            items = [b.r("resume-pieces", "item", {"url": rel_link(self.from_out, "%s/%s/index.html" % (p.portfolio, p.slug)), "title": p.title,
                                                  "sep": ", " if i < len(found) - 1 else ""}, source) for i, p in enumerate(found)]
            self._done[ident] = b.r("resume-pieces", "wrap", {"label": resume_label(b, "piecesLabel"), "items": "".join(items)}, source)
        return self._done[ident]
