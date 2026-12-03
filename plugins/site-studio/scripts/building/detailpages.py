"""detailpages: the detail pages of a piece, the piece views, and the `portfolioAttribute` hook (schema 12; design-site-studio-details-import-windows
sections 3.1 to 3.3; dev 886).

    build_details(builder, piece)             emit `<portfolio>/<piece>/<detail>/index.html` for each detail of the piece (`piece.details`, set by
                                              `content.load_content` at schema 12: [] below), through the `detail` construct
    piece_part(builder, pf, piece, out, body) (part, extra slot values, body, tail): which `piece` part prints the piece (`wrap`, or the portfolio's
                                              `pieceView`: `hero`, `single`), the slots the schema-12 pieces fill, and where a slot the look does not
                                              place goes (`details`: after the first picture block of the body; `firstDetail`: after the body;
                                              `resumeEntry`: the end of the part), so the person's look never has to know the slots to show them
    with_portfolio(builder, html, portfolio, where)   `portfolioAttribute: true`: `data-portfolio="<folder>"` on the one root element of a part's output

The HTML helpers read what the build itself wrote (balanced, quoted, no raw-text elements), so a small tag scanner is enough; one that finds the markup
unbalanced says so (a `None`), and the callers then do the safe thing named in each docstring. Everything here is inert at schema 11: no `details`, no
`resume`, no `pieceView`, no `portfolioAttribute` means no byte of a page changes."""

import re

import looks

from configschema.configkeys import PORTFOLIO_ATTRIBUTE
from building import pictures, piecehead
from building.outcomes import BuildError
from building.tokens import rel_link
from contentmodel import grammar
from contentmodel.links import esc

# ---------------------------------------------------------------- a small tag scanner

_TAG = re.compile(r"<!--.*?-->|<(/?)([A-Za-z][A-Za-z0-9-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)
_VOID = frozenset(("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"))


def top_level(html):
    """[(start, end, name)] of the elements at the top of `html`, in order; None when the tags do not balance."""
    out, stack = [], []
    for m in _TAG.finditer(html):
        if m.group(0).startswith("<!--"):
            continue
        name, rest = m.group(2).lower(), m.group(3)
        if m.group(1):
            if not stack or stack[-1][0] != name:
                return None
            _n, start = stack.pop()
            if not stack:
                out.append((start, m.end(), name))
        elif name in _VOID or rest.rstrip().endswith("/"):
            if not stack:
                out.append((m.start(), m.end(), name))
        else:
            stack.append((name, m.start()))
    return None if stack else out


def single_root(html):
    """(start, end, name) of the one element `html` consists of, or None: no element, several, text beside it, or tags that do not balance."""
    spans = top_level(html)
    if not spans or len(spans) != 1:
        return None
    start, end, _name = spans[0]
    return spans[0] if not html[:start].strip() and not html[end:].strip() else None


def after_first_picture(body):
    """The offset in `body` just after the top-level block that holds its first `<img`: where a list of details goes. 0 for a body with no picture (the
    list leads it); the end of the body when its tags do not balance."""
    m = re.search(r"<img\b", body)
    if m is None:
        return 0
    spans = top_level(body)
    if spans is None:
        return len(body)
    for start, end, _name in spans:
        if start <= m.start() < end:
            return end
    return 0


def inside_end(html, add):
    """`html` with `add` just before the closing tag of its one root element (the end of the part); `add` after it when the part has no single root."""
    root = single_root(html)
    if root is None:
        return html + add
    at = html.rfind("</", root[0], root[1])
    return html[:at] + add + html[at:]


def with_portfolio(builder, html, portfolio, where):
    """`html` with `data-portfolio="<portfolio>"` on its one root element. A part whose output has no single root element is a build finding naming the
    part (design section 3.3): the attribute could not say which element it describes."""
    root = single_root(html)
    if root is None:
        raise BuildError("%s: the %s part of the look has no single root element, and \"portfolioAttribute\" needs one to hold data-portfolio"
                         % (builder.look.where, where), path=builder.look.where,
                         fix="make the %s part one element that holds the rest of the part, or remove portfolioAttribute from site/site.json" % where)
    at = _TAG.match(html, root[0]).end() - 1            # the `>` of the root's opening tag (before a `/` that closes it)
    at -= 1 if html[at - 1] == "/" else 0
    return '%s %s="%s"%s' % (html[:at].rstrip(), PORTFOLIO_ATTRIBUTE, esc(portfolio), html[at:])


# ---------------------------------------------------------------- the piece's own page (D2)

def piece_part(builder, pf, piece, out, body):
    """(part, values, body, tail) for `piece.<part>`: the part the portfolio's `pieceView` names (`hero`, `single`; absent, `wrap`), the values of the
    slots schema 12 adds, the body (a list of details folded into it when the part does not place `{{details}}`), and `tail`, markup to put at the end
    of the part's one root element (the resume entry, when the part does not place `{{resumeEntry}}`). All "" and the body as given for a piece with no
    detail and no `resume:`, whatever the look places."""
    if builder.grammar < 12:
        return "wrap", {}, body, ""
    view = pf.settings.get("pieceView")
    part = view if view in ("hero", "single") else "wrap"
    values = {"resumeEntry": piecehead.piece_resume_html(builder, piece, out)}     # each part below has exactly the slots it is given a value for
    tail = ""
    if part == "single":
        values["firstDetail"] = piecehead.first_detail_html(builder, piece, out)
        if values["firstDetail"] and not looks.places("piece", part, "firstDetail", builder.look):
            body, values["firstDetail"] = body + values["firstDetail"], ""
    else:
        values["details"] = piecehead.details_list_html(builder, piece, out)
        if values["details"] and not looks.places("piece", part, "details", builder.look):
            at = after_first_picture(body)
            body, values["details"] = body[:at] + values["details"] + body[at:], ""
    if part != "wrap":
        found = pictures.resolve(builder, piece, ("cover",), False)       # the existing picture rule: the piece's `cover`, its position, no alt
        values["image"] = found.html(builder, out) if found else ""
    if values["resumeEntry"] and not looks.places("piece", part, "resumeEntry", builder.look):
        tail, values["resumeEntry"] = values["resumeEntry"], ""
    return part, values, body, tail


# ---------------------------------------------------------------- the detail pages (D1)

def _nav(builder, d, shown, out):
    """The `detail.nav` slot: the previous and next of the piece's visible details, each only where there is one; "" for a detail that is alone, a draft
    that is in no list, or both ends at once."""
    if d not in shown:
        return ""
    i = shown.index(d)
    prev = (builder.r("detail", "prev", {"url": rel_link(out, shown[i - 1].out), "title": shown[i - 1].title}, d.source) if i > 0 else "")
    nxt = (builder.r("detail", "next", {"url": rel_link(out, shown[i + 1].out), "title": shown[i + 1].title}, d.source) if i + 1 < len(shown) else "")
    return builder.r("detail", "nav", {"prev": prev, "next": nxt}, d.source) if (prev or nxt) else ""


def build_details(builder, pf, piece):
    """Emit the detail pages of `piece`: each its title, summary, body (Markdown and blocks as a piece's; `layout: timeline` prints a `:::gallery` as one
    ordered sequence), a back link to the piece and the previous and next visible detail. A draft detail is built (a preview shows it, a publish never
    loads it) and is in no list. Each page's `<title>` is the detail's, then the site's."""
    if builder.grammar < 12:
        return
    shown = piecehead.visible_details(piece)
    piece_out = "%s/%s/index.html" % (piece.portfolio, piece.slug)
    for d in getattr(piece, "details", None) or ():
        out = d.out
        body = builder.markdown(d.body, d.source, out, d.folder, d.first_line, timeline=(d.layout == "timeline"))
        back = (builder.assets(out, "back-link")
                + builder.r("back-link", "wrap", {"url": rel_link(out, piece_out), "label": piece.title}, d.source))
        summary = builder.r("detail", "summary", {"text": d.summary}, d.source) if d.summary else ""
        desc = d.summary or grammar.plain_excerpt(d.body, grammar=builder.grammar) or "%s: %s" % (d.title, piece.title)
        html = builder.r("detail", "wrap", {"title": d.title, "summary": summary, "body": body, "back": back, "nav": _nav(builder, d, shown, out),
                                            "slug": d.slug, "piece": piece.slug, "portfolio": pf.slug}, d.source)
        if builder.cfg.portfolioAttribute:
            html = with_portfolio(builder, html, pf.slug, "detail.wrap")
        builder.emit_page(out, "detail", d.source, builder.full_title(d.title), d.title, desc, html, og_type="article", lastmod_src=d.folder)
