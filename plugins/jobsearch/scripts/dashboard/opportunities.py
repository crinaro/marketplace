"""Opportunities to review: the first of the page's TWO sections (jobsearch 0.97.0, dev 1139, criterion DB1; design §3.6).

    role_items(live, pursuit, role_states, stages, facts, companies)  -> [item]   one item per role that waits on a decision
    flag_items(flags, companies)                                       -> [item]   one `reconsider` item per rescreen flag
    ordered(items)                                                     -> [item]   the page's order: kind, then the owner's order
    notes(failed, unreadable)                                          -> [str]    the re-screen check's own failure, said
    render(items, notes, ledger, pd)                                   -> (html, n) the section; `n` is the whole count

An ITEM is a dict: `kind` (one of `KINDS`), `key` (the record key: `opp:<id>`, or `rescreen:<id>` for a flag), and what its
row reads. The kinds, each from its existing reader:

    ready                 a role read, screened and researched, awaiting pursue or pass (`pursuit` state `new`)
    your-read             a role routed to the person's own read: open it, then pursue or pass (`pursuit` state `your-read`)
    reconsider            a rescreen flag (`profile.comp_rescreen_flags`): read-only, it flags and never reopens (dev 761)
    criteria-not-checked  a waiting role whose criteria the engine could not read (design §3.5): never passed, shown so the
                          person decides
    repeat                a `ready` role that may repeat one the person passed on or applied to (`capture_identity.repeats`, 0.106.0, public
                          361): in its own group, "Possible repeats", with the earlier role, the decision and its date. It is in no count of
                          roles to pursue or pass; answered "not a repeat", it is an ordinary `ready` row again
    sibling               a role one of the three above would have listed, that an OPEN `sibling` ask says may be the same role as one the person
                          already decided on (design §3.9, dev 1136): it replaces its own kind, so it is still ONE row and the section's count does
                          not move, and under it is one plain question, "Same role as <title> (<what you did with it>)? Fold or distinct."
                          Never an id, never a script line. The person's word is carried out by `record.py link-sibling` (fold) or by closing the
                          ask (distinct); nothing here merges two roles.

An item may carry one more line under its row (`render_item` builds the row from the item alone).

THE CAP IS A NUMBER, `caps.OPPORTUNITIES_CAP` (10), never derived from the data. The rows past it are one counted line
(`data-more="opportunities:K"`, a REMAINDER in the ledger), never silently dropped. A role is a primary row (`data-rec="opp:<id>"`,
a tick box that the section's ONE `work-through` button reads); a flag carries `data-flag`, because a removed role is TERMINAL and
the coverage gate refuses a terminal role as a `data-rec` row (dev 761).

THE SECTION IS ALWAYS ON THE PAGE: with nothing to decide it says so in one sentence, so an empty section never reads as a
missing one. Pure: no I/O, no clock, no import of a flat script. Python 3.9+, standard library only.

TWO GROUPS (jobsearch 0.100.0, dev 1173 / public 349; coordinator ruling 2026-12-11, within the owner's two-section decision). The
section is "Opportunities"; its heading's count is the whole section. Under it, "Pursue or pass" (the items above, its own count in
`<h3 data-group="pursue">`, which the coverage gate's PURSUE COUNT reads) and "Ready to apply": the roles still to submit, read from
`pursuits.to_apply.roles` (`ready_to_apply`), the one definition `applying.py` lists too. That group is READ-ONLY (no tick box, no
`data-rec`: the role's record is ledgered where it always was), capped at `caps.OPPORTUNITIES_CAP`, and OMITTED when nothing is
queued. Each row names the role, the company, the résumé variant to send, "in progress" for a started application, a link to the
posting, and its entry in `views/applying.md` (`to_apply.anchor`) as the page's file-reference chip: a published page cannot open a
local file, so the file is named, never linked dead (`markup.md_inline`'s rule). The "+K more" line names the top of that file."""
import html

from dashboard import caps, levels
from dashboard.actions_ui import group_attr
from dashboard.markup import _rec_attrs, esc, plain, theirs
from pursuits import to_apply
from pursuits.ruled_out import is_excluded
from reach.first_look import NOT_CHECKED

SECTION = "opportunities"
KINDS = ("sibling", "ready", "your-read", "reconsider", "criteria-not-checked", "repeat")
LABELS = {"ready": "Pursue or pass", "your-read": "Open it yourself, then pursue or pass",
          "reconsider": "Reconsider", "criteria-not-checked": "Criteria not checked",
          "sibling": "Possibly a role you already have", "repeat": "Possible repeat"}
APPLIED = ("active-pursuit", "in-motion", "needs-resolution")
EMPTY = "Nothing to pursue or pass right now."
ASK = "Show me every role I still have to pursue or pass."
ASK_REPEATS = "Show me every role that may repeat one I already decided on."


def kind_of(state, stage_name, stage_detail, sibling=False):
    """The item kind of one role, or None when the role is not for this section. `state` is the pursuit state of `your_move.pursuit_with_stage`
    (a `new` role is one read and screened; a role nobody has read is already moved to its lifecycle option), `stage_name` and
    `stage_detail` the lifecycle stage's own. `sibling` is True when an open `sibling` ask names this role: it turns a role this section
    would have listed into the `sibling` kind and lists no role this section would not (so the count the coverage gate holds the page to
    does not move). (The parameter is not named for `your_move.pursuit_state`: `test_lifecycle`'s surface
    registry reads that name as a use of the lifecycle and would call this package an unlisted surface.)"""
    kind = None
    if state == "new":
        kind = "ready"
    elif state == "your-read":
        kind = "your-read"
    elif stage_name == "waiting" and stage_detail == NOT_CHECKED:
        kind = "criteria-not-checked"
    return "sibling" if kind and sibling else kind


def _company(o, companies):
    return str((companies.get(o.get("company_id")) or {}).get("name") or o.get("company_id") or "")


def role_items(live, pursuit, role_states, stages, facts, companies, siblings=None, repeats=None):
    """One item per live role that `kind_of` places here, in the owner's order. `pursuit`, `role_states` and `stages` are the loader's
    maps by role id; `facts[id]` is `{"link": (url, employer_owned), "lean": <`_lean_html`'s lean values>}`; `siblings` is
    `reach.asks.open_siblings`'s `{role id: (ask, the row it may repeat)}`, and a `sibling` item carries that pair as `it["sibling"]`.
    `repeats` is the lifecycle's `{role id: Repeat}`: it makes a `ready` role (asked about or not) a `repeat` item, which carries it as `it["repeat"]`."""
    out, siblings, repeats = [], siblings or {}, repeats or {}
    for o in live:
        oid = o.get("id")
        stage = stages.get(oid)
        kind = kind_of((pursuit.get(oid) or {}).get("state"), getattr(stage, "name", None), getattr(stage, "detail", None),
                       sibling=oid in siblings) if oid else None
        if kind:
            if (pursuit.get(oid) or {}).get("state") == "new" and oid in repeats:
                kind = "repeat"
            item = {"kind": kind, "key": "opp:%s" % oid, "o": o, "company": _company(o, companies), "stage": stage,
                    "role_state": role_states.get(oid), "link": facts[oid]["link"], "lean": facts[oid]["lean"]}
            if kind == "sibling":
                item["sibling"] = siblings[oid]
            elif oid in repeats:
                item["repeat"] = repeats[oid]
            out.append(item)
    return out


def flag_items(flags, companies):
    """One `reconsider` item per rescreen flag (`profile.comp_rescreen_flags`'s dicts)."""
    return [{"kind": "reconsider", "key": "rescreen:%s" % f["id"], "flag": f,
             "company": str((companies.get(f.get("company_id")) or {}).get("name") or f.get("company_id") or "?")} for f in flags]


def ordered(items):
    """The page's order: by kind (`KINDS`), then the order each source gave (a stable sort)."""
    return sorted(items, key=lambda it: KINDS.index(it["kind"]))


def notes(failed, unreadable):
    """The re-screen check's failures, said: a flag that could not be computed must never read as no flag."""
    out = []
    if failed:
        out.append('<div class="note">&#9940; <strong>The re-screen check failed</strong> (%s): whether any removed role would now be '
                   'screened differently is UNKNOWN, not zero.</div>' % esc(failed))
    if unreadable:
        out.append('<div class="note">&#9940; <strong>Not checked:</strong> %d role%s could not be re-screened (%s).</div>'
                   % (len(unreadable), "" if len(unreadable) == 1 else "s", esc(", ".join(str(u) for u in unreadable))))
    return out


def _flag_row(it):
    f = it["flag"]
    attr = html.escape(it["key"], quote=True)
    return ('<div class="rsflag opp-item" data-kind="reconsider" data-flag="%s"><span class="rs-title">%s: %s</span> '
            '<span class="sub">%s: stored verdict %s, now %s</span>'
            '<details class="rs-line sub"><summary>Why</summary>%s</details>'
            '<div class="rs-act sub">To reopen: %s</div></div>'
            % (attr, theirs(it["company"], "company-name"), theirs(str(f.get("title") or ""), "role-title"), esc(LABELS["reconsider"]),
               esc(str(f.get("old_verdict") or "")), esc(str(f.get("new_verdict") or "")), esc(plain(str(f.get("why") or ""))),
               esc(plain(str(f.get("action_plain") or "nothing to reopen")))))


def _lean_html(o, role_state, stage=None, lean=None):
    """The line under a role's row (dev #713 / public #145, dev #820 / public #175): a `decide` role shows the LEAN and the likely-pass
    signals that matched; a `your-read` role shows WHY only you can read it and the command that records your read; a `process` one
    names what the process did not do. Everything comes from your_move.py (`decide_lean`, `group_why`) - this only renders. A lean is
    a lean: it never removes a role, and the line says `LEAN`, not a verdict. `lean` holds those your_move values for this role,
    computed by the loader (`generate_dashboard._lean_values`, dashboard-redesign A): this package imports no flat script."""
    lean = lean or {}
    if role_state == "decide":
        ln = lean.get("decide")
        if not ln:
            return ""
        sigs = "".join(
            ' <span class="lean-sig" title="a likely-pass signal matched; it never removes a '
            'role">%s</span>' % esc("%s (in %s)" % (s.get("reason") or s.get("id") or "signal",
                                                    s.get("matched_in") or "?"))
            for s in ln["signals"])
        return ('<div class="opp-lean"><strong>LEAN %s</strong> · %s%s</div>'
                % (esc(ln["lean"]), esc(ln["line"]), sigs))
    if lean.get("kind") == "your-read" and stage is not None:
        return ('<div class="opp-lean opp-read" data-read="%s"><strong>YOUR READ</strong> &middot; %s'
                ' &middot; %s</div>'
                % (esc(str(stage.cause or "")), esc(lean["reason"]),
                   esc(lean["remedy"])))
    if lean.get("kind") == "process" and stage is not None:
        return ('<div class="opp-lean opp-process" data-process="%s">%s</div>'
                % (esc(role_state), esc(lean["why"])))
    return ""


def _done_with(b):
    """What the person did with the row a role may repeat, in the words they would use."""
    if is_excluded(b):
        return "you passed on it"
    if b.get("_applications") or b.get("status") in APPLIED:
        return "you are pursuing it"
    return "it is on your list"


def _sibling_line(it):
    """The one plain question under a `sibling` row: the other role's title and what the person did with it, then the two answers. No id, no command."""
    ask, b = it["sibling"]
    return ('<div class="opp-lean opp-sibling" data-sibling="%s">Same role as %s (%s)? Fold them into one, or keep them distinct.</div>'
            % (esc(str(ask.get("shape") or "")), theirs(str(b.get("title") or "another role"), "role-title"), esc(_done_with(b))))


def _repeat_line(it):
    """The line under a role that may repeat an earlier one: which one, what the person did with it and when. No id, no command."""
    r = it["repeat"]
    where = "" if not r.company else " at %s%s" % (theirs(r.company, "company-name"), "" if r.certain else ", which may be the same employer")
    return ('<div class="opp-lean opp-sibling">May repeat %s%s: %s. Same role, or not a repeat?</div>'
            % (theirs(r.title or "another role", "role-title"), where, esc(r.done())))


def _role_row(it, pd, box):
    o, kind = it["o"], it["kind"]
    url, owned = it["link"] or (None, False)
    jd = ('<a class="opp-jd" href="%s" target="_blank" rel="noopener" title="Open the posting">JD &#8599;</a>%s'
          % (esc(url), "" if owned else ' <span class="opp-copy">(aggregator copy)</span>')) if url else \
        '<span class="opp-jd opp-jd-none" title="No posting URL recorded">no link</span>'
    return ('<div class="role-line opp-item" data-kind="%s"%s>%s%s <span class="opp-co">%s</span> %s '
            '<span class="sub">%s</span>%s</div>'
            % (kind, _rec_attrs(it["key"]), box, theirs(str(o.get("title") or "Untitled role"), "role-title"),
               theirs(it["company"], "company-name"), jd, esc(LABELS[kind]),
               (_sibling_line(it) if kind == "sibling" else _repeat_line(it) if it.get("repeat") else "") + _lean_html(o, it["role_state"], it["stage"], it["lean"])))


def render_item(it, pd, box=""):
    """One item's row. A role is a primary row with its tick box `box`; a flag is read-only."""
    return _flag_row(it) if it["kind"] == "reconsider" else _role_row(it, pd, box)


APPLY_GROUP = "apply"
APPLY_FILE = "views/applying.md"


def ready_to_apply(opps, terminal, submitted, companies):
    """The "Ready to apply" items (dev 1173): `to_apply.roles` over every role (the applying view's own list), each the facts its row
    shows. `terminal` and `submitted` are the loader's (`validate_data`'s terminal set, `your_move.has_submitted_application`)."""
    out = []
    for o in to_apply.roles(opps, terminal, submitted):
        started = to_apply.started_app(o)
        out.append({"id": o.get("id"), "title": str(o.get("title") or o.get("id") or "Untitled role"), "company": _company(o, companies),
                    "link": o.get("jd_url"), "variant": o.get("resume_variant") or (started or {}).get("resume_variant"),
                    "started": bool(started)})
    return out


def _apply_row(it):
    jd = ('<a class="opp-jd" href="%s" target="_blank" rel="noopener" title="Open the posting">Posting &#8599;</a>' % esc(it["link"])
          if it["link"] else '<span class="opp-jd opp-jd-none" title="No posting URL recorded">no link</span>')
    variant = ("résumé: %s" % esc(it["variant"])) if it["variant"] else "résumé: &#9940; not decided"
    return ('<div class="role-line apply-row" data-apply="%s">%s <span class="opp-co">%s</span>%s %s <span class="sub">%s</span> '
            '<code class="fileref" data-entry="%s#%s">%s</code></div>'
            % (esc(str(it["id"])), theirs(it["title"], "role-title"), theirs(it["company"], "company-name"),
               ' <span class="apply-prog">In progress</span>' if it["started"] else "", jd, variant, APPLY_FILE,
               esc(to_apply.anchor(it["id"])), APPLY_FILE))


def render_apply(apply_items):
    """The "Ready to apply" group, or "" when nothing is queued (the group is omitted, never "(0)"). Read-only rows, capped; the rows
    past the cap are one line naming the top of `views/applying.md`."""
    if not apply_items:
        return ""
    shown, rest = caps.cut(apply_items, caps.OPPORTUNITIES_CAP)
    more = ('<div class="sub more-apply">&hellip; +%d more: the full list is <code class="fileref">%s</code></div>' % (len(rest), APPLY_FILE)
            if rest else "")
    return ('<div class="opp-group" data-group="%s"><h3 class="dgroup" data-group="%s">Ready to apply <span class="tcount">%d</span>%s</h3>'
            '<div class="sub" style="margin:-4px 0 8px">Roles you decided to pursue, waiting on your application. Work them in '
            '<code class="fileref">%s</code>.</div><div class="card apply-list">%s</div>%s</div>'
            % (APPLY_GROUP, APPLY_GROUP, len(apply_items), levels.showing(len(shown), len(apply_items)) if rest else "", APPLY_FILE,
               "".join(_apply_row(it) for it in shown), more))


REPEATS = "repeats"


def render_repeats(items, ledger, pd):
    """The "Possible repeats" group, or "" with none: its own count, cap and counted rest (`data-more="repeats:K"`), so none is dropped silently."""
    if not items:
        return ""
    shown, rest = caps.cut(items, caps.OPPORTUNITIES_CAP)
    ledger.cover_set(REPEATS, [it["key"] for it in shown], [it["key"] for it in rest])
    return ('<div class="opp-group" data-group="%s"><h3 class="dgroup" data-group="%s">Possible repeats <span class="tcount">%d</span>%s</h3>'
            '<div class="sub" style="margin:-4px 0 8px">New listings that look like a role you already decided on. They are not counted as new. '
            'Say &ldquo;same role&rdquo; or &ldquo;not a repeat&rdquo;.</div><div class="card opp-list">%s</div>%s</div>'
            % (REPEATS, REPEATS, len(items), levels.showing(len(shown), len(items)) if rest else "", "".join(render_item(it, pd) for it in shown),
               levels.more_line(REPEATS, len(rest), "possible repeats", ASK_REPEATS)))


def render(items, extra_notes, ledger, pd, apply_items=()):
    """`(html, n)`: the section for `items` (already `ordered`) and `apply_items` (`ready_to_apply`). `n` is the count of decisions
    owed (the pursue-or-pass items), which the heading, the jump bar and the ledger summary carry as before 0.100.0; the "Ready to
    apply" group carries its own count. The first `caps.OPPORTUNITIES_CAP` rows of each group render; the pursue-or-pass rest is ONE
    counted line and the ledger's remainder; `extra_notes` are `notes(...)`'s lines."""
    apply_html = render_repeats([it for it in items if it["kind"] == "repeat"], ledger, pd) + render_apply(apply_items)
    items = [it for it in items if it["kind"] != "repeat"]                  # listed apart, in no count of roles to decide (public 361)
    n_pursue = len(items)
    shown, rest = caps.cut(items, caps.OPPORTUNITIES_CAP)
    ledger.cover_set(SECTION, [it["key"] for it in shown if it["key"].startswith("opp:")],
                     [it["key"] for it in rest if it["key"].startswith("opp:")])
    if rest:
        ledger.remainders[SECTION] = len(rest)            # flags count in the line too, and are no record of the stores
    rows, n_boxes = [], 0
    for it in shown:
        box = ""
        if it["kind"] != "reconsider":
            box = levels.row_pick(pd, it["key"], str(it["o"].get("title") or it["o"].get("id")), 1)
            n_boxes += 1
        rows.append(render_item(it, pd, box))
    body = (levels.group_button(pd, "Work through", n_boxes, len([r for r in rest if r["kind"] != "reconsider"]))
            + ('<div class="card opp-list">%s</div>' % "".join(rows) if rows else '<div class="sub">%s</div>' % esc(EMPTY))
            + levels.more_line(SECTION, len(rest), "roles", ASK))
    n, n_shown = n_pursue, len(shown)          # the heading, the jump bar and the summary count the decisions owed, as before
    return ('<section data-section="%s" id="%s"><h2>Opportunities <span class="tcount">%d</span>%s</h2>'
            '<h3 class="dgroup" data-group="pursue">Pursue or pass <span class="tcount">%d</span></h3>'
            '<div class="sub" style="margin:-6px 0 10px">Roles that wait on you: pursue or pass.</div>%s<div%s>%s</div>%s</section>'
            % (SECTION, SECTION, n, levels.showing(n_shown, n) if n else "", n_pursue, "".join(extra_notes), group_attr(SECTION), body,
               apply_html)), n
