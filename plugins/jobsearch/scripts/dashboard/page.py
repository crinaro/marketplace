"""The page frame (dashboard-redesign A, moved from generate_dashboard.py): the jump bar, the stylesheet and
`render`, which assembles the sections in the page's order."""
import html

from dashboard import messages_section, opportunities
from dashboard.actions_ui import COPY_NOTE, PICK_SCRIPT, SHARED_FALLBACK
from dashboard.markup import esc


JUMP_TARGETS = (("Opportunities", opportunities.SECTION), ("Messages", messages_section.SECTION))


def render_jump_bar(n_opportunities, n_messages):
    """The pinned jump bar (OWNER REQUEST 2026-10-13; two entries since jobsearch 0.97.0, dev 1139): `Opportunities (N)` and
    `Messages (N)`, each an in-page link to its section. Both sections are always on the page, so both entries always link. Each
    count is the section's WHOLE count; the heading it lands on says how many rows are open. Pinned by CSS `position: sticky` only
    (no script), and offset by the viewer's top safe area."""
    out = ['<nav class="jumpbar" aria-label="Jump to the two lists">']
    for (label, sid), n in zip(JUMP_TARGETS, (n_opportunities, n_messages)):
        out.append('<a class="jump" href="#%s">%s (%d)</a>' % (sid, label, n))
    out.append("</nav>")
    return "".join(out)


# ── The stylesheet. Tokens define the complete light palette on bare :root, redefine
# under prefers-color-scheme:dark (guarded against an explicit light choice), and again
# under [data-theme] so the viewer's toggle wins in both directions. Hoisted out of
# main() with the 2026-08-29 collapse so the one page's CSS has one home.
_CSS_ROUTER = """
  /* ── The page frame (the router and phase sections it held went with 0.71.0 and C7; their rules were pruned by
     dashboard-redesign D2, design §10.1) ── */
  /* OWNER REQUEST 2026-10-13: the pinned jump bar. Sticky, never a script; below the viewer's
     top safe area; every in-page target lands clear of it. */
  .jumpbar { position: sticky; top: env(safe-area-inset-top, 0px); z-index: 10;
             display: flex; gap: 8px; flex-wrap: wrap; background: var(--bg);
             margin: -20px -20px 12px; padding: 8px 20px;
             border-bottom: 1px solid var(--card-border); }
  .jumpbar .jump { font-weight: 700; font-size: 13px; text-decoration: none;
                   color: var(--rail-now); background: var(--card-bg);
                   border: 1px solid var(--card-border); border-radius: 999px;
                   padding: 4px 12px; }
  h2[id], section[id], [data-rec] {
    scroll-margin-top: calc(env(safe-area-inset-top, 0px) + 56px); }
  tr.ws-loud td, div.ws-loud .draft-title { color: var(--chip-action-fg); }
  .ws-more { margin-top: 6px; }
"""


CSS = """
  :root {
    color-scheme: light dark;
    --bg: #f7f7f5; --fg: #1a1a1a; --muted: #777; --muted2: #666; --th: #888;
    --card-bg: #fff; --card-border: #e4e2dd; --divider: #f0efeb;
    --focus-num-bg: #1a1a1a; --focus-num-fg: #fff;
    --chip-waiting-bg: #fef3cd; --chip-waiting-fg: #8a6d00;
    --chip-action-bg: #fde2e2; --chip-action-fg: #a12626;
    --rail-now: #2f5fd0;
    --chip-scheduled-bg: #d9f2e3; --chip-scheduled-fg: #1c7c46;
    --chip-queued-bg: #e6e6fa; --chip-queued-fg: #4b3f8f;
    --chip-closed-bg: #ececec; --chip-closed-fg: #666;
    --pill-bg: #f0efeb; --pill-fg: #1a1a1a; --pill-done-fg: #999;
    --note-bg: #eef4fb; --note-border: #d5e4f5; --note-fg: #2c5580;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #17181a; --fg: #ececeb; --muted: #9a9a97; --muted2: #a8a8a5; --th: #8e8e8b;
      --card-bg: #201f1f; --card-border: #34322f; --divider: #2b2a28;
      --focus-num-bg: #ececeb; --focus-num-fg: #17181a;
      --chip-waiting-bg: #3d3210; --chip-waiting-fg: #f0c750;
      --chip-action-bg: #3d1e1e; --chip-action-fg: #f0908f;
      --rail-now: #7aa2f7;
      --chip-scheduled-bg: #123526; --chip-scheduled-fg: #6fdba4;
      --chip-queued-bg: #2b2650; --chip-queued-fg: #c3b8f7;
      --chip-closed-bg: #2e2d2b; --chip-closed-fg: #9a9a97;
      --pill-bg: #2b2a28; --pill-fg: #ececeb; --pill-done-fg: #767674;
      --note-bg: #172433; --note-border: #253a52; --note-fg: #8fbaea;
    }
  }
  :root[data-theme="dark"] {
    --bg: #17181a; --fg: #ececeb; --muted: #9a9a97; --muted2: #a8a8a5; --th: #8e8e8b;
    --card-bg: #201f1f; --card-border: #34322f; --divider: #2b2a28;
    --focus-num-bg: #ececeb; --focus-num-fg: #17181a;
    --chip-waiting-bg: #3d3210; --chip-waiting-fg: #f0c750;
    --chip-action-bg: #3d1e1e; --chip-action-fg: #f0908f;
    --chip-scheduled-bg: #123526; --chip-scheduled-fg: #6fdba4;
      --chip-queued-bg: #2b2650; --chip-queued-fg: #c3b8f7;
    --chip-closed-bg: #2e2d2b; --chip-closed-fg: #9a9a97;
    --pill-bg: #2b2a28; --pill-fg: #ececeb; --pill-done-fg: #767674;
    --note-bg: #172433; --note-border: #253a52; --note-fg: #8fbaea;
  }
  :root[data-theme="light"] {
    --bg: #f7f7f5; --fg: #1a1a1a; --muted: #777; --muted2: #666; --th: #888;
    --card-bg: #fff; --card-border: #e4e2dd; --divider: #f0efeb;
    --focus-num-bg: #1a1a1a; --focus-num-fg: #fff;
    --chip-waiting-bg: #fef3cd; --chip-waiting-fg: #8a6d00;
    --chip-action-bg: #fde2e2; --chip-action-fg: #a12626;
    --chip-scheduled-bg: #d9f2e3; --chip-scheduled-fg: #1c7c46;
    --chip-queued-bg: #e6e6fa; --chip-queued-fg: #4b3f8f;
    --chip-closed-bg: #ececec; --chip-closed-fg: #666;
    --pill-bg: #f0efeb; --pill-fg: #1a1a1a; --pill-done-fg: #999;
    --note-bg: #eef4fb; --note-border: #d5e4f5; --note-fg: #2c5580;
  }
  * { box-sizing: border-box; margin: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--fg); padding: 20px; font-size: 14px; }
  h1 { font-size: 20px; margin-bottom: 2px; }
  .updated { color: var(--muted); font-size: 12px; margin-bottom: 18px; }
  h2 { font-size: 15px; margin: 22px 0 10px; }
  .card { background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 10px; padding: 14px 16px; margin-bottom: 10px; overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th { text-align: left; color: var(--th); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; padding: 6px 10px 6px 0; border-bottom: 1px solid var(--card-border); }
  td { padding: 8px 10px 8px 0; border-bottom: 1px solid var(--divider); vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  .chip { display: inline-block; padding: 2px 9px; border-radius: 20px; font-size: 11.5px; font-weight: 600; }
  .chip.waiting { background: var(--chip-waiting-bg); color: var(--chip-waiting-fg); }
  .chip.action { background: var(--chip-action-bg); color: var(--chip-action-fg); }
  .chip.scheduled { background: var(--chip-scheduled-bg); color: var(--chip-scheduled-fg); }
  /* Query or Citation C1 (design-query-or-citation.md sec 3.5) - WAITS_ON_SURFACE: neither
     owner nor other side, a third class beside action/waiting - queued for a session with a
     keychain. */
  .chip.queued { background: var(--chip-queued-bg); color: var(--chip-queued-fg); }
  .sub { color: var(--muted2); font-size: 12px; }
  .note { background: var(--note-bg); border: 1px solid var(--note-border); border-radius: 8px; padding: 10px 14px; font-size: 12.5px; color: var(--note-fg); margin-top: 16px; }
  .draft { padding: 10px 0; border-bottom: 1px solid var(--divider); }
  .draft:last-child { border-bottom: none; }
  .draft-title { font-weight: 600; }
  .draft-meta { color: var(--muted2); font-size: 12px; margin: 2px 0 8px; }
  /* ⭐ Draft structure — added 2026-08-03. The candidate: the markdown was far easier to read than the
     page. The old renderer merged every quoted line in an entry into one blob, so a two-recipient
     campaign became an undifferentiated wall. These give each level the separation the markdown
     already had, and make the SENDABLE TEXT visually distinct from the commentary about it. */
  .draft-h3 { font-weight: 650; font-size: 14px; margin: 16px 0 4px;
              padding-top: 12px; border-top: 2px solid var(--divider); }
  .draft-h4 { font-weight: 600; font-size: 12px; margin: 12px 0 4px;
              color: var(--muted2); text-transform: none; letter-spacing: .01em; }
  .draft-note { font-size: 12px; line-height: 1.55; color: var(--muted2); margin: 6px 0; }
  .draft-rule { border: 0; border-top: 1px dashed var(--divider); margin: 14px 0; }
  /* The message itself: its own card, so it is obvious what to copy and send. */
  .draft-quote { font-size: 13.5px; line-height: 1.62; background: var(--divider);
                 border-left: 3px solid var(--accent, #6b8afd); border-radius: 6px;
                 padding: 10px 14px; margin: 4px 0 10px; }
  .draft-quote p { margin: 0 0 .7em; }
  .draft-quote p:last-child { margin-bottom: 0; }
  .draft-meta > div { margin: 1px 0; }
  code.fileref { font-size: 12px; opacity: .85; }


  /* ── Opportunity rows ──────────────────────────────────────────────────────
     One role, one row (jobsearch 0.97.0: the card, its stage rail, next-step line and Detail went with it). */
  .opp { border-top: 1px solid var(--card-border); padding: 12px 2px 10px; }
  .opp:first-child { border-top: 0; }
  .opp-co { font-weight:450; opacity:.72; margin-left:8px; }
  /* The posting link is the single most-requested thing on this tab, so it is always in the
     same place and reachable without opening anything. Quiet until hovered or focused. */
  .opp-jd { margin-left:10px; font-size:11.5px; font-weight:600; letter-spacing:.02em;
            text-decoration:none; color:var(--rail-now); opacity:.85;
            border:1px solid var(--card-border); border-radius:5px; padding:1px 6px;
            white-space:nowrap; }
  .opp-jd:hover, .opp-jd:focus-visible { opacity:1; border-color:var(--rail-now); }
  .opp-jd-none { color:inherit; opacity:.4; font-weight:450; border-style:dashed; }
  /* dev #713: the triage lean (decide rows) and the "system is reading this" line (triaging). */
  .opp-lean { font-size:13px; margin-top:6px; }
  .opp-process { opacity:.8; font-style:italic; }
  .opp-read { color: var(--chip-action-fg); }
  .opp-copy { font-size:11.5px; opacity:.7; margin-left:4px; }
  /* dev #820: the process-state block. Owner request 2026-11-12 (C7): it now sits at the bottom, collapsed
     (`details.pstate`), and the page's top carries ONE `.palert` line only when the pipeline is not
     healthy, or when it could not be checked. */
  .palert { font-size:13px; font-weight:700; margin: 0 0 14px; padding:8px 12px; border-radius:10px;
            border:1px solid var(--card-border); background: var(--card-bg);
            color: var(--chip-action-fg); }
  .palert a { color: inherit; }
  details.pstate { margin: 26px 0 0; }
  details.pstate > summary { cursor:pointer; font-size:12.5px; opacity:.85; padding:4px 0; }
  .process { background: var(--card-bg); border: 1px solid var(--card-border); border-radius:10px;
             padding:8px 14px; margin: 4px 0 12px; }
  .process .pline { font-size:13px; padding:2px 0; white-space:pre-wrap; }
  .process .pline.pfail { font-weight:700; color: var(--chip-action-fg); }
  .process .pside { display:flex; gap:16px; flex-wrap:wrap; }
  .process .pside .pline { flex:1 1 280px; }
  .process .prun, .process .pdrill { font-size:12.5px; opacity:.85; }
  .process .pdrill li { margin: 2px 0; }
  .conservation { font-size:12px; margin-top:18px; opacity:.8; }
  .lean-sig { font-size:11.5px; margin-left:6px; border:1px solid var(--card-border);
              border-radius:4px; padding:1px 5px; white-space:nowrap; }

  /* dashboard-redesign D2 (design §4, §6.1): the tick-box actions. A group's ONE button sits above its rows; the read-only note shows
     on a narrow screen only (design §12's ship rule). */
  .draft-line, .role-line { padding: 5px 0; border-bottom: 1px solid var(--divider); font-size: 13px; }
  .dgroup { font-size: 13px; margin: 10px 0 2px; }
  .pick-bar { margin: 0 0 8px; }
  .pick { margin-right: 6px; vertical-align: middle; }
  .pick-go { font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; color: var(--rail-now);
             background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 6px; padding: 4px 12px; }
  .pick-shared { margin: 14px 0; }
  .pick-text { width: 100%; font: 12px ui-monospace, Menlo, monospace; color: var(--fg);
               background: var(--bg); border: 1px solid var(--card-border); border-radius: 6px; }
  .pick-ro { display: none; }
  @media (max-width: 620px) { .pick-ro { display: block; margin-top: 4px; } }

  /* ── A closed text fold (GitHub #94's knowledge style): a draft's or a cover letter's text since D2. ── */
  .kdoc { border-bottom: 1px solid var(--divider); padding: 8px 0; }
  .kdoc:last-child { border-bottom: none; }
  .kdoc > summary { cursor: pointer; list-style: none; }
  .kdoc > summary::-webkit-details-marker { display: none; }
  .kdoc > summary::before { content: "▸ "; opacity: .6; }
  .kdoc[open] > summary::before { content: "▾ "; }
  .kdoc-body { margin: 8px 0 4px 14px; padding-left: 12px;
               border-left: 2px solid var(--card-border); }
  /* dev #761 -- a flagged role: a stored comp removal 0.73.0 would not repeat. */
  .rsflag { border-bottom: 1px solid var(--divider); padding: 8px 0; }
  .rsflag:last-child { border-bottom: none; }
  .rsflag .rs-title { font-weight: 600; }
  .rsflag .rs-line { font-size: 13px; margin: 3px 0; }
  .rsflag .rs-act { font-size: 12.5px; margin: 3px 0; color: var(--muted2); }
""" + _CSS_ROUTER


# The page's ONE copy note (jobsearch 0.92.0, owner decision 1, review round 2 H6): what a tick and a button do, said once
# instead of under every heading. `actions_ui.COPY_NOTE` is its last sentence.
PAGE_NOTE = '<div class="sub copy-note">Buttons copy text. %s</div>' % COPY_NOTE


def render_applied_line(n):
    """The applied line (not a section): the count of applications with a live status, `data-count`, and where the rest is (design §3.6).
    It is a count and never a row, so no application is a primary row on the page."""
    return ('<div class="sub applied-line" data-count="%d">%d application%s out &mdash; see <code>/jobsearch:status</code></div>'
            % (n, n, "" if n == 1 else "s"))


def render(pd, parts):
    """The ONE page. Page order: jump bar, title, `Generated`, the ONE alert line (nothing when healthy), the applied line (one line,
    `parts["applied"]`), the copy note (`PAGE_NOTE`, once, when a button is on the page), the TWO sections (Opportunities to review,
    Messages to send: `parts["opportunities"]`, `parts["messages"]`), the "Not on this page" note, the collapsed process block, the
    conservation line (last). `parts` also holds `n_opportunities` and `n_messages` (the jump bar's counts), `alert`, `process` and
    `conservation`; `pd` the title, the clock and the run."""
    # The page's only sections are the two `data-section` elements (design §3.6): the coverage gate reads the top region as everything
    # before the first of them. The applied line and the copy note lead them, as plain lines.
    sections = "\n".join((parts["opportunities"], parts["messages"]))
    has_button = 'class="pick-go"' in sections
    lead = "\n".join(x for x in (parts["applied"], PAGE_NOTE if has_button else "") if x)
    jump_html = render_jump_bar(parts["n_opportunities"], parts["n_messages"])
    # The page's ONE generation time (owner request 2026-11-12, C7): the date and the minute and the machine-readable `data-generated` all
    # come from the ONE clock read `pd.now`, so the line a reader sees and the instant the gate recomputes the pipeline at cannot disagree.
    # `data-generating-run` is present only when a run was named, so the gate recomputes the alert with the same run excluded.
    _lc_now = pd.now
    _gen_attrs = 'data-generated="%s"' % esc(_lc_now.replace(microsecond=0).isoformat())
    if pd.run_id:
        _gen_attrs += ' data-generating-run="%s"' % esc(pd.run_id)
    _gen_text = "%s %d, %d, %s" % (_lc_now.strftime("%B"), _lc_now.day, _lc_now.year, _lc_now.strftime("%H:%M"))
    body_inner = "\n".join(x for x in (
        jump_html,
        '<h1>%s</h1>' % html.escape(pd.title),
        # ⭐ The generated-date line stays PROMINENT: for the dashboard-only reader it is the ONLY staleness signal there is.
        '<div class="updated" %s>Generated <strong>%s</strong> · the page of what needs a decision or a send today · '
        'generated by scripts/generate_dashboard.py</div>' % (_gen_attrs, esc(_gen_text)),
        parts["alert"],
        lead,
        sections,
        # The page's ONE shared text area and ONE script (design §6.1), right after the sections whose buttons they serve and only when
        # a button is on the page: the process block and the conservation line stay last, and a page with no button stays script-free.
        (SHARED_FALLBACK + "\n" + PICK_SCRIPT) if has_button else "",
        '<div class="sub" style="margin-top:26px">Not on this page: status and everything in flight (<code>/jobsearch:status</code>), '
        'the resume and public-profile reviews (<code>/jobsearch:review-resume</code>, <code>/jobsearch:review-linkedin</code>), '
        'the network and its numbers (<code>/jobsearch:status</code>), archives, sent and closed items, and knowledge bodies.</div>',
        parts["process"],
        parts["conservation"]) if x)
    return '<title>%s</title>\n<style>%s\n</style>\n%s' % (html.escape(pd.title), CSS, body_inner)
