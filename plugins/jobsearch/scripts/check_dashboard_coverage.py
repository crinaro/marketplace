#!/usr/bin/env python3
"""Does the published page ACCOUNT FOR every record — and render nothing its window excludes?

⭐ THE TWO-SIDED COVERAGE CONTRACT (dev/audit 2026-09-02, Class C; two sections since jobsearch 0.97.0, dev 1139)
-------------------------------------------------------------------------------------------------------------------
The page is exactly TWO sections, `<section data-section="opportunities">` and `<section data-section="messages">`, with a
two-entry jump bar. COVERAGE: every record in the row-backed stores is, on the generated page, exactly one of
  * RENDERED    — a row in one of the two sections carries `data-rec="<kind>:<id>"`;
  * REMAINDER   — trimmed by a section's cap into a "+K more" line whose K counts it
                  (`data-more="<set>:<K>"`), so the reader knows it exists and where;
  * TERMINAL    — it has ENDED (a terminal opportunity status, a resolved ask, a commitment
                  whose date has passed, a sent, closed or moot staged message) and the page says so
                  by omission;
  * COUNTED     — (0.97.0) a live application: it is in the applied line's count (`data-count`), never a row. The count
                  is held to the store (`check_applied_line`);
  * ELSEWHERE:<home> — (jobsearch 0.71.0, dev #750; the OFF-PAGE class of 0.97.0) the page does not render it BY DESIGN: a
                  live role that waits or is in progress, a channel, a commitment, a call prep, an ask. Its named home is
                  `panel` (scripts/panel.py's `elsewhere` object, `/jobsearch:status`) or a review pane. A record
                  ledgered ELSEWHERE is only honest if its home really carries it, so this check runs
                  `panel.py --json --sections elsewhere` (and reads `presence_set.py --json` for a review home) against
                  the SAME profile and REFUSES an ELSEWHERE record whose id its named home does not carry. That refusal
                  is P3's "reachable" test: nothing a reader relied on the page for is silently dropped.
Anything in none of those is a record the page LOST — silently, which is the shape of the
defect this closes: a renderer's private "closed" set dropped every backlog row (most of
the pipeline on the profile measured) with nothing on the page or in any count to say so.

SCOPE: nothing renders that the window or the design excludes. A terminal opportunity must not appear as a row; a third
`data-section` is refused (`THIRD SECTION`, and an `<h2>` outside the two sections is the same gap, so a list cannot hide
by leaving the attribute off); a `data-rec` of an OFF-PAGE KIND (`OFF_PAGE_KINDS`: company, channel, commitment, call prep,
ask, application, play, warm path) is refused (`OFF-PAGE KIND RENDERED`), each kind naming where it is visible instead;
and a row outside the two sections is refused. A page with no `data-section` at all was made by an older version: that is
the one REGENERATE gap (`TWO SECTIONS MISSING`), which a regeneration clears.

The per-section filter chips (public #48 stage 1) and their checks (DIMENSION COMPLETE, COUNT AGREES, DEFAULT,
TRIMMED BEHIND A FILTER, UNREACHABLE UNDER FILTER, ROUTER DISAGREES) are RETIRED with the chips (dashboard-redesign D2,
D-6). So are the Today list's checks (TODAY OVER CAP, TODAY ROW FOLDED, LEDGER PREDATES TODAY: Today is not a section,
0.97.0), the reference rows (`data-ref`, REFERENCED, LINKED to a reference: a record has ONE primary row and nothing
refers to it), the warm-path line and the Network list's checks (NETWORK NOTE, the `net:` rows): those lists left the page.

⭐ ONE PRIMARY ROW PER RECORD (dev #496 / public #48, dev #540 / public #132; design-one-dashboard-surface.md r3 §2):
  * EXACTLY ONCE — no `data-rec` key occurs twice. (`_REC_RE` counts primary rows as a LIST.) A `data-ref` is refused
                  outright (`REFERENCE ROW`): the page has no reference rows.
  * LINKED      — every primary's `id` is the one derived from its key (computed here independently of the renderer, on
                  purpose); no `id` occurs twice (a draft title is not unique — the key carries an ordinal,
                  your_move.entry_keys).
  * ANCHOR      — every `href="#x"` resolves to an `id="x"` on the page, and every
                  `<label for="x">` to an `id="x"`. The base case shipped
                  `#phase-outreach-approvals` with no section behind it.
  * SCRIPT      — the page carries at most ONE script, the allowlisted copy-as-prompt one
                  (OWNER REQUEST 2026-10-13), which copies text already on the page: attribute
                  values, joined by newlines (design-dashboard-redesign §6.1); it touches no network,
                  storage or navigation and builds no markup. Any other script, inline handler or
                  `javascript:` URL is a gap (`coverage_checks/script.py`).

## The folds, the tick boxes and the jump bar (dashboard-redesign E; design §4, §6.1; 0.97.0 §3.6)

Pure page checks in the package `coverage_checks/`, each `(page, ledger, expected) -> (gaps, line)`: `FOLD OVER CAP` (a
level-2 fold holding more than 20 rows) in `folds.py`; `TICK BOX IS A ROW` and `BUTTON WITHOUT A HEAD` in `picks.py`. Each is
an ENGINE gap (`coordinator.ENGINE_GAPS`): a regeneration cannot clear it. Here: `THIRD SECTION`, `SECTION MISSING`, `ROW
OUTSIDE THE SECTIONS`, `OFF-PAGE KIND RENDERED` and `JUMP BAR` (the sections, in `check_sections`), and `APPLIED LINE` (the
count, `check_applied_line`) are engine gaps too.

## Verify the artifact, not the plan (CLAUDE.md trap 6)

`generate_dashboard.py` writes a ledger beside the artifact (`views/dashboard_coverage.json`)
saying where it placed each record and what each list counted past its fold. That ledger is a
CLAIM. This check reads the STORES for what exists, the LEDGER for what the renderer
believes it did, and the HTML for what is actually on the page — and fails on any
disagreement among the three. It prints `covered N of M` and refuses to be green when that
does not add up (check_engine_purity's "scanned N of M", copied on purpose).

⚠️ Deliberately SEPARATE from check_dashboard_fresh.py, which is about bytes and stamps —
whether the page is behind its sources or the published view behind the repo. Membership is
a different question with a different remedy, and one check must not grow a second meaning.

## The top does not grow (owner request 0.84.0 C7; dev #834, M5)

`TOP REGION GREW` fires when anything other than the jump bar, the title, the `Generated` line, at most one
`data-pipeline-alert` element, the applied line and the one copy note precedes the first section. Network status, the upgrade
notice and every summary are in `/jobsearch:status` or the run summary, and none is ever added to the top. Plant: render a
summary line above the first section (`TOP REGION GREW`).

## Absence reads as itself

No artifact and no ledger: nothing has been generated yet → `NOT CHECKED`, exit 0 (a new
profile is not nagged). An artifact with NO ledger: generated by a renderer that keeps
none → FAIL, regenerate. A ledger whose window does not name today's
date is still checked against its OWN generation day — staleness is check_dashboard_fresh's
dimension.

Usage:
    python3 scripts/check_dashboard_coverage.py            # exit 1 on any gap
    python3 scripts/check_dashboard_coverage.py --verbose  # list every placement

Python 3.9+. Standard library only.
"""

import argparse
from html.parser import HTMLParser
import collections
import datetime
import hashlib
import html as _html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root                                      # noqa: E402
import _tree                                                        # noqa: E402
import channels_due as _cd                                          # noqa: E402
import knowledge as _kn                                             # noqa: E402
import precondition as _pre                                         # noqa: E402
from coverage_checks.folds import check_folds                       # noqa: E402
from coverage_checks.picks import check_picks                       # noqa: E402
from coverage_checks.script import check_scripts                    # noqa: E402
from dashboard.markup import THEIRS_SITES                           # noqa: E402
import validate_data as _vd                                         # noqa: E402
from _entry_status import is_closed as _is_closed                   # noqa: E402

LEDGER_NAME = "dashboard_coverage.json"
HERE = os.path.dirname(os.path.abspath(__file__))

# Where each record kind lives when its disposition is `elsewhere:panel`: the key of the home's
# `elsewhere` object that must list its id. A kind not in this table CANNOT be ledgered elsewhere.
PANEL_LISTS = {"opp": "in_flight", "ask": "asks", "commit": "week", "chan": "channels_due",
               "prep": "kb_index"}
ELSEWHERE_HOMES = ("panel", "review-resume", "review-linkedin")
# The two sections (design §3.6), in the page's order, and the kinds a row may be (0.97.0, dev 1139). A `data-rec` of any other
# kind is refused: an OFF-PAGE kind says where the reader finds it instead (`/jobsearch:status` is the status pane, whose `panel`
# home is what an `elsewhere` record is held to below).
SECTIONS = ("opportunities", "messages")
ON_PAGE_KINDS = ("opp", "draft", "cover", "person")
# The item kinds (`data-kind`) each section may carry (`dashboard/opportunities.KINDS`, `dashboard/messages_section.KINDS`; a test holds the two equal). `next` (0.97.0 B7c3, dev 1143) and `new-contact` (B14, dev #1143 (Q4)) are MESSAGES items only.
ITEM_KINDS = {"opportunities": ("sibling", "ready", "your-read", "reconsider", "criteria-not-checked", "repeat"), "messages": ("reply", "new-contact", "next", "recruiter-batch", "letter")}
_KIND_RE = re.compile(r'\sdata-kind="([^"]*)"')
OFF_PAGE_KINDS = {"company": "/jobsearch:status", "chan": "/jobsearch:status", "commit": "/jobsearch:status",
                  "prep": "/jobsearch:status", "ask": "/jobsearch:status", "app": "the applied line's count",
                  "play": "/jobsearch:status", "warm": "/jobsearch:status"}
_REC_RE = re.compile(r'data-rec="([^"]+)"')
# `_ID_RE` finds every id on the page; `_HREF_RE` every in-page link.
_ID_RE = re.compile(r'\sid="([^"]+)"')
_HREF_RE = re.compile(r'\shref="#([^"]+)"')
_LABEL_FOR_RE = re.compile(r'<label for="([^"]+)"')
_MORE_RE = re.compile(r'data-more="([^"]+):(\d+)"')
# A row's opening tag, and its data attributes.
_ROW_RE = re.compile(r'<(\w+)\b([^>]*?)\sdata-(rec|ref)="([^"]+)"([^>]*)>')
_DATA_ATTR_RE = re.compile(r'\sdata-([a-z][a-z0-9-]*)="([^"]*)"')
# dev #820 / public #175 (design 2.4, N14): the process-state block and the conservation line. The page
# renders `lifecycle.process_report`'s own lines; this check recomputes the report from the stores at the
# page's own generation time and holds the page to it.
# Owner request 2026-11-12 (C7), which SUPERSEDES N14's "never collapsed" for the dashboard: the block is
# COLLAPSED at the bottom in `<details id="pipeline-details">` (told apart from the inner drill
# `<details class="pdrill" open>` by that id), the page's ONE generation time is the `data-generated` on the
# `.updated` line (read page-wide), and the top carries ONE `data-pipeline-alert` line only when
# `lifecycle.pipeline_alerts` is non-empty (or PIPELINE NOT CHECKED).
_PROCESS_SECTION_RE = re.compile(r'<section class="process" id="process-state">(.*?)</section>', re.S)
_PLINE_RE = re.compile(r'<div class="pline[^"]*">(.*?)</div>', re.S)
_PRUN_RE = re.compile(r'<div class="prun">(.*?)</div>', re.S)
_PGEN_RE = re.compile(r'data-generated="([^"]+)"')
_GEN_RUN_RE = re.compile(r'data-generating-run="([^"]*)"')
_CONS_RE = re.compile(r'<div class="conservation" data-conservation="1">(.*?)</div>', re.S)
_PDETAILS_OPEN_RE = re.compile(r'<details\b([^>]*\bid="pipeline-details"[^>]*)>')
_DETAILS_TAG_RE = re.compile(r'<details\b|</details>')
_UPDATED_RE = re.compile(r'<div class="updated"')
_SECTION_OPEN_RE = re.compile(r'<section\b[^>]*\sdata-section="([^"]*)"[^>]*>')
_H2_OPEN_RE = re.compile(r'<h2\b')
_JUMP_RE = re.compile(r'<nav class="jumpbar"[^>]*>(.*?)</nav>', re.S)
_JUMP_HREF_RE = re.compile(r'<a\b[^>]*\shref="#([^"]*)"')
_APPLIED_RE = re.compile(r'<div class="sub applied-line" data-count="([^"]*)"')
_ALERT_ATTR_RE = re.compile(r'data-pipeline-alert="([^"]*)"')
_ALERT_EL_RE = re.compile(r'<div class="palert[^"]*" data-pipeline-alert="[^"]*">(.*?)</div>', re.S)
_SCRIPT_BLOCK_RE = re.compile(r'<script\b.*?</script>', re.S | re.I)
_ALERT_GLYPH = "⚠ "
_ALERT_TAIL = " — details"


def _jsonl(root, name):
    path = os.path.join(root, "data", name)
    rows = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    except OSError:
        pass
    return rows


def expected_records(root, today=None):
    """{key: record-ish dict} for every record the contract covers. Preps carry their
    date under 'date' (None when undated). Staged messages come through precondition's
    one reader (state per entry); channels through channels_due's one classifier — the
    owning modules, never a second derivation here."""
    today = today or datetime.date.today()
    exp = {}
    for o in _jsonl(root, "opportunities.jsonl"):
        if o.get("id"):
            exp["opp:%s" % o["id"]] = {"kind": "opp", "status": o.get("status")}
    for a in _jsonl(root, "asks.jsonl"):
        if a.get("id"):
            exp["ask:%s" % a["id"]] = {"kind": "ask", "resolved": bool(a.get("resolved_on"))}
    for c in _jsonl(root, "commitments.jsonl"):
        if c.get("id"):
            exp["commit:%s" % c["id"]] = {"kind": "commit", "date": str(c.get("date") or "")}
    d = _tree.path(root, "call_preps")
    if os.path.isdir(d):
        sub = os.path.relpath(d, root)
        for name in sorted(os.listdir(d)):
            if name.endswith(".md") and name.lower() not in _kn.KB_EXEMPT:
                rel = "%s/%s" % (sub, name)
                exp["prep:%s" % rel] = {"kind": "prep", "date": _kn.prep_date(name)}
    drafts_rel, covers_rel = _tree.rel("drafts"), _tree.rel("cover_letters")
    import your_move as _ymod0
    rows = _pre.report(root)
    # design r3 D5 - the key of a staged entry is unique: your_move.entry_keys (the title, or
    # `<title>#n` for the nth entry of one title in one file), the SAME function the renderer
    # calls, so two same-titled drafts are two expected records and a renderer that collapses
    # them is UNPLACED here, not silently clean.
    for fname, kind in ((drafts_rel, "draft"), (covers_rel, "cover")):
        file_rows = [r for r in rows if r.get("file") == fname]
        for r, key in zip(file_rows, _ymod0.entry_keys(kind, [r.get("title") for r in file_rows])):
            if r.get("title"):
                exp[key] = {"kind": kind, "state": r.get("state")}
    for c, state, _detail in _cd.review_rows(_jsonl(root, "channels.jsonl"), today):
        if c.get("id"):
            exp["chan:%s" % c["id"]] = {"kind": "chan", "review": state}
    # jobsearch 0.97.0 (dev 1139, design §3.8): a person who wrote to you and is owed a reply, with no open staged reply addressed to
    # them (`**To:** contact:<id>`), is a primary row of the Messages section (`person:<id>`); when a draft answers them the draft's
    # own key is the row. `your_move.messages_block` is the ONE reader the renderer calls, so a person it lists is EXPECTED here (a
    # row the page forgot is UNPLACED). Not in a try: a derivation that crashes must fail the gate loudly, never shrink the expected set.
    answered = _answered_contacts(_file_entries(root, drafts_rel, "draft"), exp)
    for key, body in _file_entries(root, covers_rel, "cover"):
        if key in exp:
            exp[key]["closed"] = _is_closed("\n".join(ln.strip() for ln in body.splitlines() if ln.strip().startswith("**")))
    for row in _ymod0.messages_block(root, today.isoformat())["rows"]:
        if row["person_id"] not in answered:
            exp.setdefault("person:%s" % row["person_id"], {"kind": "person"})
    return exp


_ENTRY_RE = re.compile(r"^##\s+(.+?)$(.*?)(?=^##\s|\Z)", re.M | re.S)
_TO_RE = re.compile(r"^\s*\*\*To:\*\*\s*contact:(\S+)", re.M | re.I)
_SOURCE_RE = re.compile(r"^\s*\*\*Source:\*\*\s*(\S+)", re.M | re.I)


def _file_entries(root, rel, kind):
    """`[(key, body)]` for the `## ` entries of one staged file, keyed by `your_move.entry_keys` (the renderer's own keys), read from the
    file itself and never from the renderer's pairing. A file that cannot be read has no entries: its records are still expected, from
    `precondition.report`, so nothing is hidden by it."""
    try:
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            entries = _ENTRY_RE.findall(fh.read())
    except OSError:
        return []
    import your_move as _ymod
    return list(zip(_ymod.entry_keys(kind, [t.strip() for t, _b in entries]), [b for _t, b in entries]))


def _answered_contacts(entries, exp):
    """The contact ids an OPEN staged reply is addressed to: an entry that is not terminal, not a recruiter-batch draft and carries
    `**To:** contact:<id>`."""
    out = set()
    for key, body in entries:
        meta = exp.get(key)
        src = _SOURCE_RE.search(body)
        if meta is None or meta.get("state") in _pre.TERMINAL or (src and src.group(1).startswith("recruiter-batch:")):
            continue
        to = _TO_RE.search(body)
        if to:
            out.add(to.group(1))
    return out


def load_home(root, home, today):
    """(doc, problem): the JSON a named home publishes, from the owning script run against `root`
    (a subprocess, so a module-level root can never disagree with the profile being checked). An
    unreadable home is a PROBLEM, never an empty carry."""
    import subprocess
    if home == "panel":
        argv = [sys.executable, "-X", "utf8", os.path.join(HERE, "panel.py"), "--json", "--full",
                "--sections", "elsewhere", "--today", today.isoformat()]
    elif home in ("review-resume", "review-linkedin"):
        argv = [sys.executable, "-X", "utf8", os.path.join(HERE, "presence_set.py"), "--json", "--surface",
                "print" if home == "review-resume" else "public-profile"]
    else:
        return None, "unknown home %r (known: %s)" % (home, ", ".join(ELSEWHERE_HOMES))
    env = dict(os.environ, CLAUDESEARCH_ROOT=root)
    try:
        r = subprocess.run(argv, cwd=root, env=env, capture_output=True, text=True, timeout=180, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "%s could not be run (%s)" % (os.path.basename(argv[1]), e)
    try:
        doc = json.loads(r.stdout)
    except ValueError:
        return None, "%s printed something that is not JSON (exit %d): %s" % (
            os.path.basename(argv[1]), r.returncode, (r.stdout + r.stderr).strip()[:160])
    if r.returncode != 0 or (isinstance(doc, dict) and "error" in doc):
        return None, "%s exited %d: %s" % (os.path.basename(argv[1]), r.returncode,
                                           json.dumps(doc)[:160])
    return doc, None


def home_carries(home, doc, key):
    """True when the home's JSON lists the record `key`. The id is whatever follows the first colon."""
    kind, _sep, rid = key.partition(":")
    if home == "panel":
        section = (doc.get("elsewhere") or {})
        if isinstance(section, dict) and "error" in section:
            return False
        lst = PANEL_LISTS.get(kind)
        return bool(lst) and any(str(r.get("id")) == rid for r in (section.get(lst) or []))
    return kind == "variant" and any(str(v.get("id")) == rid for v in (doc.get("variants") or []))


def _is_terminal(meta, terminal, today):
    k = meta["kind"]
    if k == "opp":
        return meta.get("status") in terminal
    if k == "ask":
        return bool(meta.get("resolved"))
    if k == "commit":
        return _vd.is_date(meta.get("date")) and meta["date"] < today.isoformat()
    if k in ("draft", "cover"):
        return meta.get("state") in _pre.TERMINAL or bool(meta.get("closed"))     # a letter's own Status line closes it (dev 1139 b)
    return False        # preps and channels never end by omission


def rec_id(key):
    """The id a primary row for `key` must carry - the first 12 hex digits of sha1(key),
    computed HERE independently of generate_dashboard.rec_id on purpose: a renderer that
    drifted from its own checker is the defect LINKED exists to catch."""
    return "rec-" + hashlib.sha1(str(key).encode("utf-8")).hexdigest()[:12]


_ID_ATTR_RE = re.compile(r'\sid="([^"]*)"')


def _plain(fragment):
    return _html.unescape(re.sub(r"<[^>]+>", "", fragment))


def _outer_details_end(page, start):
    """Index just past the `</details>` that closes the `<details>` opened at `start`, counting nested
    `<details>` (the drill list is one), or None when it never closes."""
    depth = 0
    for m in _DETAILS_TAG_RE.finditer(page, start):
        depth += 1 if m.group(0).startswith("<details") else -1
        if depth == 0:
            return m.end()
    return None


def _process_position_gaps(page, sec_start):
    """The C7 position gaps: the process block is the page's collapsed bottom block. The outer
    `<details id="pipeline-details">` must exist, carry no `open`, contain the process section, follow the
    `.updated` line and both sections, and precede the conservation line when there is one; with no
    conservation line (the report could not be computed) nothing but a script may follow it."""
    why = []
    dm = _PDETAILS_OPEN_RE.search(page)
    if not dm:
        return ["PROCESS BLOCK NOT COLLAPSED — the process section is not inside "
                "`<details id=\"pipeline-details\">`, so it is open on the page (owner request 2026-11-12: "
                "the block is collapsed at the bottom)"]
    if re.search(r'(?:^|\s)open(?:\s|=|$)', dm.group(1)):
        why.append("the outer `<details>` carries `open`")
    end = _outer_details_end(page, dm.start())
    if end is None:
        why.append("the outer `<details>` never closes")
    elif not dm.start() < sec_start < end:
        why.append("the process section is not inside it")
    upd = _UPDATED_RE.search(page)
    if upd and dm.start() < upd.start():
        why.append("it precedes the `Generated` line")
    last_row = max([m.start() for m in re.finditer(r'data-rec="', page)]
                   + [e for _s, e in section_spans(page).values()] + [-1])
    if dm.start() < last_row:
        why.append("it sits above a section, not after the two sections")
    if end is not None:
        cons = _CONS_RE.search(page)
        tail = page[end:cons.start()] if cons else page[end:]
        tail = _SCRIPT_BLOCK_RE.sub("", tail).strip()
        if cons and cons.start() < dm.start():
            why.append("the conservation line precedes it")
        elif tail:
            why.append("%s follows it" % ("something other than the conservation line" if cons
                                          else "something (the page has no conservation line, so it "
                                               "must be last)"))
    if not why:
        return []
    return ["PROCESS BLOCK NOT COLLAPSED — %s (the block is a closed `<details>` after the lists and "
            "before the conservation line, owner request 2026-11-12)" % "; ".join(why)]


def _alert_gaps(page, rep, not_checked):
    """The C7 alert gaps. With a computed `rep`: `lifecycle.pipeline_alerts(rep)` non-empty needs exactly
    one `data-pipeline-alert` whose text is `⚠ ` + `alert_line(rep)` + ` — details`, and empty needs none.
    With `not_checked` (no report could be computed and the page says so) the one alert must say
    PIPELINE NOT CHECKED. Either way one alert, between the `Generated` line and the first list."""
    import lifecycle as _lifecycle
    gaps = []
    marks = list(_ALERT_ATTR_RE.finditer(page))
    els = _ALERT_EL_RE.findall(page)
    if not_checked:
        if not marks:
            gaps.append("PIPELINE ALERT MISSING — the page says PIPELINE NOT CHECKED in its block but not at "
                        "the top, where a reader would see it")
        elif not any("PIPELINE NOT CHECKED" in _plain(e) for e in els):
            gaps.append("PIPELINE ALERT DISAGREES — the top line does not say PIPELINE NOT CHECKED")
    else:
        want = _lifecycle.alert_line(rep)
        if want is not None and not marks:
            gaps.append("PIPELINE ALERT MISSING — the pipeline is not healthy (%s) but the page's top has "
                        "no `data-pipeline-alert` line" % want)
        elif want is None and marks:
            gaps.append("PIPELINE ALERT UNEXPECTED — the pipeline is healthy and the page's top still "
                        "carries an alert (a healthy page shows nothing there)")
        elif want is not None and els:
            text = _plain(els[0])
            if text.startswith(_ALERT_GLYPH):
                text = text[len(_ALERT_GLYPH):]
            if text.endswith(_ALERT_TAIL):
                text = text[:-len(_ALERT_TAIL)]
            if text != want:
                gaps.append("PIPELINE ALERT DISAGREES — the page's alert reads %r; alert_line says %r"
                            % (text, want))
    if len(marks) > 1:
        gaps.append("PIPELINE ALERT MISPLACED — the page carries %d alert lines; exactly one, at the top"
                    % len(marks))
    elif marks:
        at = marks[0].start()
        upd, first = _UPDATED_RE.search(page), _SECTION_OPEN_RE.search(page)
        dm = _PDETAILS_OPEN_RE.search(page)
        if (upd and at < upd.start()) or (first and at > first.start()) or (dm and at > dm.start()):
            gaps.append("PIPELINE ALERT MISPLACED — the alert must sit between the `Generated` line and the "
                        "first section, above the collapsed process block")
    return gaps


# ⭐ dev #834 (M5) — THE TOP REGION IS THE OWNER'S, AND IT DOES NOT GROW. Owner request 0.84.0 C7: between
# the jump bar and the sections the page shows the title, the `Generated` line and nothing else when healthy,
# or ONE pipeline alert; since 0.97.0 (design §3.6) also the applied line (one count) and the page's one copy note.
# The region is everything before the first section (`<section data-section=...>`, or, on a page with no sections,
# the "Not on this page" note or the process block); once the jump bar, the `<title>` and `<style>` the artifact
# begins with, the `<h1>`, the `.updated` line, the applied line, the copy note and at most one alert element are
# taken out, it must be empty.
_TOP_END_RE = re.compile(r'<section\b[^>]*\sdata-section=|<div class="sub" style="margin-top:26px"|<details class="pstate"')
_TOP_ALLOWED = (
    re.compile(r"<title>.*?</title>", re.S), re.compile(r"<style>.*?</style>", re.S),
    re.compile(r'<nav class="jumpbar".*?</nav>', re.S), re.compile(r"<h1>.*?</h1>", re.S),
    re.compile(r'<div class="updated"[^>]*>.*?</div>', re.S),
    re.compile(r'<div class="sub applied-line"[^>]*>.*?</div>', re.S), re.compile(r'<div class="sub copy-note">.*?</div>', re.S),
)


def check_top_region(page):
    """(gaps, summary): `TOP REGION GREW` when anything other than the jump bar, the title, the `Generated`
    line, one `data-pipeline-alert` element, the applied line and the copy note precedes the sections (dev #834, M5)."""
    end = _TOP_END_RE.search(page)
    region = page[:end.start()] if end else page
    for rx in _TOP_ALLOWED:
        region = rx.sub("", region)
    region = _ALERT_EL_RE.sub("", region, count=1)
    extra = _plain(region).strip()
    if not extra and not region.strip():
        return [], "top region: jump bar, title, Generated line, at most one alert, the applied line"
    shown = (extra or region.strip())[:90]
    return (["TOP REGION GREW — %r sits between the jump bar and the sections. The owner's 0.84.0 C7 request: "
             "only the jump bar, the title, the `Generated` line, one pipeline alert, the applied line and the copy "
             "note are allowed there; a summary lives in /jobsearch:status, never above the sections" % shown],
            "top region: GREW")


# ─────────────────────────────────────────────────────────────────────────────
# jobsearch 0.97.0 (dev 1139; design §3.6): THE TWO SECTIONS. Exactly `<section data-section="opportunities">` then
# `<section data-section="messages">`, a jump bar of two entries, every row inside one of them, and the applied line a
# count held to the store.
# ─────────────────────────────────────────────────────────────────────────────
def _section_end(page, m):
    """Index just past the `</section>` that closes the `<section>` whose opening tag is the match `m` (nested sections counted), or the
    end of the page when it never closes."""
    depth = 1
    for t in re.finditer(r"<section\b|</section>", page[m.end():]):
        depth += 1 if t.group() != "</section>" else -1
        if depth == 0:
            return m.end() + t.end()
    return len(page)


def _sections(page):
    """[(name, start, end)] for every `<section data-section=NAME>` on the page, in page order."""
    return [(m.group(1), m.start(), _section_end(page, m)) for m in _SECTION_OPEN_RE.finditer(page)]


def section_spans(page):
    """{name: (start, end)}: the span of the first section of each name."""
    out = {}
    for name, a, b in _sections(page):
        out.setdefault(name, (a, b))
    return out


def check_sections(page):
    """(gaps, line): the two sections (module docstring). `TWO SECTIONS MISSING` is the one REGENERATE gap (an older page); the rest
    are engine gaps: `THIRD SECTION` (a section other than the two, one twice, or an `<h2>` outside both: a list cannot hide by
    leaving the attribute off), `SECTION MISSING`, `ROW OUTSIDE THE SECTIONS` (a row outside both, or an item whose `data-kind` is not in its section's `ITEM_KINDS`: `next` in Opportunities),
    `OFF-PAGE KIND RENDERED`, `REFERENCE ROW` and `JUMP BAR`."""
    found = _sections(page)
    if not found:
        return (["TWO SECTIONS MISSING — the page has no `<section data-section=...>`: it was generated by a renderer older than the "
                 "two-section page (0.97.0). Regenerate the dashboard and re-check"], "sections: NONE")
    gaps, names = [], [n for n, _a, _b in found]
    for name in sorted(set(names)):
        if name not in SECTIONS:
            gaps.append("THIRD SECTION — `data-section=%r` is not one of the two sections (%s); the page has exactly two (design §3.6)"
                        % (name, ", ".join(SECTIONS)))
    for name in SECTIONS:
        if names.count(name) > 1:
            gaps.append("THIRD SECTION — `data-section=%r` occurs %d times; each of the two sections is on the page once" % (name, names.count(name)))
        elif name not in names:
            gaps.append("SECTION MISSING — the page has no `data-section=%r`; both sections are always on the page, with one sentence when empty" % name)
    if [n for n in names if n in SECTIONS] != [n for n in SECTIONS if n in names]:
        gaps.append("SECTION MISSING — the sections are out of order (%s); the page's order is %s" % (", ".join(names), ", ".join(SECTIONS)))
    inside = lambda pos: any(a <= pos < b for _n, a, b in found)                   # noqa: E731
    for m in _H2_OPEN_RE.finditer(page):
        if not inside(m.start()):
            gaps.append("THIRD SECTION — an `<h2>` sits outside both sections (at %d); a list is a section, and the page has two" % m.start())
    for m in _ROW_RE.finditer(page):
        kind, key = m.group(3), _html.unescape(m.group(4))
        if kind == "ref":
            gaps.append("REFERENCE ROW — data-ref=%r: the page has no reference rows; a record has ONE primary row and nothing refers to it" % key)
        elif not inside(m.start()):
            gaps.append("ROW OUTSIDE THE SECTIONS — %s is a primary row outside both sections" % key)
        elif key.partition(":")[0] not in ON_PAGE_KINDS:
            gaps.append("OFF-PAGE KIND RENDERED — %s: the page's rows are of kind %s, and a `%s` is not one; it is visible in %s"
                        % (key, "/".join(ON_PAGE_KINDS), key.partition(":")[0],
                           OFF_PAGE_KINDS.get(key.partition(":")[0], "no surface (an unknown kind)")))
    for m in _KIND_RE.finditer(page):
        home = next((n for n, a, b in found if a <= m.start() < b and n in ITEM_KINDS), None)
        if home and m.group(1) not in ITEM_KINDS[home]:
            gaps.append("ROW OUTSIDE THE SECTIONS — an item of kind %r sits in the %s section, whose kinds are %s" % (m.group(1), home, "/".join(ITEM_KINDS[home])))
    nav = _JUMP_RE.search(page)
    jumps = _JUMP_HREF_RE.findall(nav.group(1)) if nav else []
    ids = [_html.unescape(i) for i in _ID_RE.findall(page)]
    if jumps != list(SECTIONS):
        gaps.append("JUMP BAR — the jump bar links %s; it has exactly two entries, one for each section (%s)"
                    % (jumps or "nothing", ", ".join("#" + n for n in SECTIONS)))
    elif any(n not in ids for n in SECTIONS):
        gaps.append("JUMP BAR — an entry names a section id the page does not carry")
    return gaps, "sections: %s, %d row(s), jump bar %d entr%s" % (" + ".join(names), len(_REC_RE.findall(page)), len(jumps),
                                                                  "y" if len(jumps) == 1 else "ies")


def check_applied_line(page, root):
    """(gaps, line): the applied line is `COUNTED`: its `data-count` is the number of applications with a live status
    (`applications.live`, read from the store), and it is one count line, never a row (`app:` is an OFF-PAGE kind)."""
    import applications as _apps
    want = len(_apps.live(_jsonl(root, "applications.jsonl")))
    counts = _APPLIED_RE.findall(page)
    if len(counts) != 1:
        return (["APPLIED LINE — the page carries %d applied line(s); it carries exactly one (`<div class=\"sub applied-line\" "
                 "data-count=...>`), a count of the %d application(s) with a live status" % (len(counts), want)],
                "applied: %d line(s)" % len(counts))
    if counts[0] != str(want):
        return (["APPLIED LINE — the page counts %s application(s) out; the store has %d with a live status" % (counts[0], want)],
                "applied: %s, store %d" % (counts[0], want))
    return [], "applied: %d application(s) counted, none a row" % want


# ─────────────────────────────────────────────────────────────────────────────
# jobsearch 0.88.0 (dev #915, #902; design 7.2, 8): THREE NEW GATES.
#
#   NO CLI          the candidate-facing page renders no command. Only ENGINE-AUTHORED markup is scanned: every
#                   element carrying `data-theirs` (the closed `dashboard_actions.THEIRS_SITES`, set by the
#                   renderer around the candidate's own words) is removed with its subtree, as is every
#                   <script>/<style> body, and in a copy-as-prompt textarea every line that is quoted candidate
#                   text (`> `) or one of the draft block's two data lines (`Draft key:`, `Title:`). A `data-theirs`
#                   element holding a button, a textarea, a `data-rec`/`data-ref` row or a `data-action` is its own
#                   GAP (`THEIRS WRAPS ENGINE MARKUP`): the exclusion cannot become a hiding place.
#                   It reports `scanned N engine-authored chars, excluded M data-theirs spans` and cannot pass on
#                   N == 0 (NOT CHECKED, exit 2): a page it read nothing of is not a clean page.
#   SUBJECT TWICE   a subject (`data-subject`) on primary rows in BOTH sections, or on two rows that are not drafts (two
#                   owed replies with no draft for one person). Several drafts to one person are ONE appearance (a list of
#                   messages). It proves rendered == derived, never derived == correct.
#   PURSUE COUNT    the page's Opportunities count equals `process_report`'s ready count minus the ready roles
#                   docs/design-stage-honesty.md 3.2 enumerates (a reply owed, ended/withdrawn), plus its your-read count,
#                   its criteria-not-checked count and the re-screen flags (0.97.0, design §3.6). A ready role in any OTHER
#                   non-`new` cell is its own GAP. The expected side reads the RAW `pursuit_state` cell, never
#                   `pursuit_with_stage`, so a regression in that function moves only the page side.
#
# EXIT CODES: 0 clean (and 0 for "no page yet", whose last line is `NOT CHECKED`), 1 a GAP, 2 a gate that could not
# look (its last line `NOT CHECKED: <check> (<why>)`). `NOT_CHECKED` collects those reasons during `check()`.
# ─────────────────────────────────────────────────────────────────────────────
NOT_CHECKED = []
NO_CLI_PATTERNS = (re.compile(r"\brecord\.py\b"), re.compile(r"\bpython3\b"),
                   re.compile(r"~/\.claude/jobsearch/run"), re.compile(r"\b[a-z_]+\.py\s+--?[a-z]"))
DATA_LINE_PREFIXES = ("> ", "Draft key: ", "Title: ")
# attributes whose value is a record key or a link, which may carry the candidate's own title (`draft:<title>`)
_KEY_ATTRS = frozenset({"data-rec", "data-ref", "data-subject", "data-cap-key", "id", "href", "for", "name",
                        "data-more", "data-full", "data-theirs"})
# 2026-11-19 (dashboard-redesign D2, design §6.1): a tick box (`class="pick"`) and a group button (`class="pick-go"`)
# carry a record key (`data-pick`), the Python-written record line with the reader's label (`data-line`), the block's
# head and tail (`data-head`, `data-tail`) and the reader's label (`aria-label`): keys and the candidate's own words,
# never engine prose. Skipped on those two elements only; visible text and every other attribute are still scanned.
_PICK_ATTRS = {"pick": ("data-pick", "data-line", "aria-label"), "pick-go": ("data-head", "data-tail")}
_VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())


class _Scrub(HTMLParser):
    """Collects the engine-authored text and attribute values of a page, with `data-theirs` subtrees removed."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.skip_at, self.engine = [], None, []
        self.theirs_spans, self.wraps, self.unknown_sites = 0, [], []
        self.in_textarea = False

    def _push(self, tag):
        if tag not in _VOID_TAGS:
            self.stack.append(tag)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        inside = self.skip_at is not None
        if "data-theirs" in a and any(k in a for k in ("data-rec", "data-ref", "data-action")):
            self.wraps.append("<%s data-theirs> is itself a record row or an action" % tag)
        if inside:
            if tag in ("button", "textarea") or any(k in a for k in ("data-rec", "data-ref", "data-action")):
                self.wraps.append("<%s> inside data-theirs" % tag)
            self._push(tag)
            return
        skip = _PICK_ATTRS.get(a.get("class"), ())
        for k, v in attrs:
            if k not in _KEY_ATTRS and k not in skip and v:
                self.engine.append(v)
        if "data-theirs" in a:
            if a["data-theirs"] not in THEIRS_SITES:
                self.unknown_sites.append(a["data-theirs"])
            self.theirs_spans += 1
            self._push(tag)
            if tag not in _VOID_TAGS:
                self.skip_at = len(self.stack)
            return
        self._push(tag)
        if tag == "textarea":
            self.in_textarea = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID_TAGS and self.stack and self.stack[-1] == tag:
            self.stack.pop()
            if self.skip_at is not None and len(self.stack) < self.skip_at:
                self.skip_at = None

    def handle_endtag(self, tag):
        if tag in _VOID_TAGS or tag not in self.stack:
            return
        while self.stack:
            if self.stack.pop() == tag:
                break
        if self.skip_at is not None and len(self.stack) < self.skip_at:
            self.skip_at = None
        if tag == "textarea":
            self.in_textarea = False

    def handle_data(self, data):
        if self.skip_at is not None or (self.stack and self.stack[-1] in ("script", "style")):
            return
        if self.in_textarea:
            data = "\n".join(ln for ln in data.split("\n") if not ln.startswith(DATA_LINE_PREFIXES))
        self.engine.append(data)


def check_no_cli(page):
    """(gaps, line): NO CLI over the engine-authored part of `page` (see the banner above)."""
    sc = _Scrub()
    try:
        sc.feed(page)
        sc.close()
    except Exception as e:                                       # noqa: BLE001 - said, never a pass
        NOT_CHECKED.append("no CLI (the page could not be parsed: %s: %s)" % (type(e).__name__, str(e)[:80]))
        return [], "no CLI: NOT CHECKED"
    gaps = []
    for site in sc.unknown_sites:
        gaps.append("THEIRS SITE UNKNOWN -- data-theirs=%r is not one of dashboard_actions.THEIRS_SITES" % site)
    for w in sc.wraps:
        gaps.append("THEIRS WRAPS ENGINE MARKUP -- %s: the exclusion may wrap the candidate's words, never a button, "
                    "a record row or an action" % w)
    text = "\n".join(sc.engine)
    n = len(text.strip())
    if n == 0:
        NOT_CHECKED.append("no CLI (0 engine-authored characters were scanned)")
        return gaps, "no CLI: NOT CHECKED (0 engine-authored chars)"
    for pat in NO_CLI_PATTERNS:
        for m in pat.finditer(text):
            ctx = text[max(0, m.start() - 30):m.end() + 40].replace("\n", " ")
            gaps.append("NO CLI -- the page shows a command: ...%s... (engine-authored text: reword it in plain "
                        "words, or wrap the candidate's own text in data-theirs)" % ctx)
            break
    return gaps, ("no CLI: scanned %d engine-authored chars, excluded %d data-theirs spans" % (n, sc.theirs_spans))


def check_subject_twice(page):
    """(gaps, line): SUBJECT TWICE. A subject on primary rows in BOTH sections, or on two rows that are not drafts (two owed
    replies with no draft for one person), is a GAP. Several draft rows for one subject count once: a person may have two drafts
    staged, and a recruiter batch is a list of them."""
    spans = _sections(page)
    seen = {}
    for m in _ROW_RE.finditer(page):
        if m.group(3) != "rec":
            continue
        attrs = dict(_DATA_ATTR_RE.findall(m.group(2) + " " + m.group(5)))
        subj = attrs.get("subject")
        where = [n for n, a, b in spans if a <= m.start() < b]
        if subj and where:
            seen.setdefault(_html.unescape(subj), []).append((where[0], "sendability" in attrs))
    gaps = []
    for subj, rows in sorted(seen.items()):
        sections = sorted(set(w for w, _d in rows))
        bare = [w for w, is_draft in rows if not is_draft]
        if len(sections) > 1 or len(bare) > 1:
            gaps.append("SUBJECT TWICE -- %s is a primary row %d time(s) across %s; a subject has ONE primary row "
                        "on the page" % (subj, len(rows), ", ".join(sections)))
    return gaps, "subjects: %d on primary rows, %d twice" % (len(seen), len(gaps))


_PURSUE_RE = re.compile(r'<section\b[^>]*\sdata-section="opportunities"[^>]*><h2>.*?</h2><h3 class="dgroup" data-group="pursue">[^<]*<span class="tcount">(\d+)</span>')   # 0.100.0 (dev 1173): the pursue-or-pass group's count


def _lifecycle_facts(root, now):
    """`(data, process_report, ctx, your_move, title matcher)` at `now`: PURSUE COUNT reads it (0.92.0, §E)."""
    import lifecycle as _lifecycle
    import your_move as _ym
    data, cfg = _lifecycle.load_data(root), _ym._root_cfg(root)
    return (data, _lifecycle.process_report(data, now), _ym.lifecycle_context(data["opportunities"], now, data), _ym,
            lambda t: _ym._profile.title_matches(t, cfg))


def check_pursue_count(page, root):
    """(gaps, line): PURSUE COUNT (dev #902). See the banner above for the rule."""
    m_gen = _PGEN_RE.search(page)
    try:
        now = datetime.datetime.fromisoformat(_html.unescape(m_gen.group(1)))
    except (AttributeError, ValueError):
        NOT_CHECKED.append("pursue count (the page carries no readable generation time)")
        return [], "pursue count: NOT CHECKED"
    m = _PURSUE_RE.search(page)
    if not m:
        NOT_CHECKED.append("pursue count (no Opportunities section heading on the page)")
        return [], "pursue count: NOT CHECKED"
    shown = int(m.group(1))
    try:
        import profile as _profile
        data, rep, ctx, _ym, _matches = _lifecycle_facts(root, now)
        ready = [o for o in data["opportunities"] if ctx.stage_of_opp(o).name == "ready" and o.get("id") not in ctx.repeats]      # public 361: a repeat is in neither count
        cells = {}
        for o in ready:
            p = _ym.pursuit_state(root, o, o.get("_applications") or [])      # RAW: never pursuit_with_stage
            cells[o.get("id")] = (p.get("state"), p.get("cell"), p.get("ended_because"))
        flags = len(_profile.comp_rescreen_flags(_jsonl(root, "opportunities.jsonl"), _profile.load())["flags"])
    except Exception as e:                                       # noqa: BLE001 - said, never a pass
        NOT_CHECKED.append("pursue count (%s: %s)" % (type(e).__name__, str(e)[:100]))
        return [], "pursue count: NOT CHECKED"
    gaps, exempt = [], 0
    for oid, (state, cell, because) in sorted(cells.items()):
        if state == "new":
            continue
        if cell == "reply-owed" or (state == "ended" and because == "withdrawn"):
            exempt += 1                    # docs/design-stage-honesty.md 3.2: the enumerated cells
        else:
            gaps.append("PURSUE COUNT -- ready role %s sits in pursuit cell %r/%r, which design-stage-honesty 3.2 does "
                        "not enumerate" % (oid, state, cell))
    expected = rep.ready - exempt + rep.your_read + rep.criteria_not_checked + flags
    if shown != expected:
        gaps.append("PURSUE COUNT -- the page shows %d; process_report's ready count (%d) minus the 3.2 exceptions (%d), plus its your-read "
                    "(%d), criteria-not-checked (%d) and the re-screen flags (%d), is %d"
                    % (shown, rep.ready, exempt, rep.your_read, rep.criteria_not_checked, flags, expected))
    return gaps, "pursue count: page %d, process_report ready %d less %d enumerated, your read %d, criteria not checked %d, flags %d" % (
        shown, rep.ready, exempt, rep.your_read, rep.criteria_not_checked, flags)


def check_process_block(page, root):
    """(gaps, summary) for the process-state block (dev #820 / public #175, N14, TOT; owner request
    2026-11-12, C7). The page must carry the block, COLLAPSED at the bottom (`_process_position_gaps`),
    and its lines must be EXACTLY `lifecycle.process_report(...).block_lines` (without the conservation
    line), its open-run lines `run_lines`, and its last line the `conservation_line`, recomputed here from
    the stores at the page's own generation time (the one `data-generated`, read page-wide; two are
    `GENERATION TIME AMBIGUOUS`). The top carries the one alert line exactly when
    `lifecycle.pipeline_alerts` says the pipeline is not healthy (`_alert_gaps`), recomputed with the run
    the page names in `data-generating-run` left out, as the page did. A page that drops the block, words a
    count differently, or prints a conservation line that does not add up is a gap, never a pass; a
    lifecycle that cannot be read is said (`NOT CHECKED`), and the page must then say `PIPELINE NOT
    CHECKED` in the block and at the top."""
    m = _PROCESS_SECTION_RE.search(page)
    if not m:
        return (["PROCESS BLOCK MISSING — the page has no `process-state` section, so a role a run did "
                 "not finish, a role waiting for intake and what no pass looked at are not on it "
                 "(design 2.4: the block is never absent)"],
                "process: block MISSING")
    sec = m.group(1)
    gens = _PGEN_RE.findall(page)
    if not gens:
        return (["PROCESS BLOCK HAS NO GENERATION TIME — a stale render must read as stale (N14)"],
                "process: no generation time")
    gaps = []
    if len(gens) > 1:
        gaps.append("GENERATION TIME AMBIGUOUS — the page carries %d `data-generated` times; it has ONE, on "
                    "the `Generated` line, and the pipeline is recomputed at that instant" % len(gens))
    try:
        now = datetime.datetime.fromisoformat(_html.unescape(gens[0]))
    except ValueError:
        return (gaps + ["PROCESS BLOCK GENERATION TIME UNREADABLE — %r" % gens[0]],
                "process: generation time unreadable")
    gaps += _process_position_gaps(page, m.start())
    run_m = _GEN_RUN_RE.search(page)
    try:
        import lifecycle as _lifecycle
        rep = _lifecycle.process_report(_lifecycle.load_data(root), now,
                                        generating_run=_html.unescape(run_m.group(1)) if run_m else None)
    except Exception as e:                                      # noqa: BLE001 - said, never a pass
        if "PIPELINE NOT CHECKED" in sec:
            gaps += _alert_gaps(page, None, True)
            return gaps, "process: NOT CHECKED here (%s: %s); the page says so too" % (
                type(e).__name__, str(e)[:100])
        return (gaps + ["PROCESS BLOCK NOT VERIFIABLE — the role lifecycle cannot be read here (%s: %s) and "
                        "the page does not say PIPELINE NOT CHECKED" % (type(e).__name__, str(e)[:100])],
                "process: NOT CHECKED")
    if "PIPELINE NOT CHECKED" in sec:
        gaps.append("PROCESS BLOCK SAYS NOT CHECKED — the page claims the lifecycle could not be read, "
                    "but it reads here; regenerate")
    else:
        gaps += _alert_gaps(page, rep, False)
        page_lines = [_plain(x) for x in _PLINE_RE.findall(sec)]
        want = list(rep.block_lines[:-1])
        if page_lines != want:
            extra = [x for x in page_lines if x not in want]
            missing = [x for x in want if x not in page_lines]
            gaps.append("PROCESS BLOCK DISAGREES — the page's lines differ from process_report's "
                        "block_lines (page only: %s; report only: %s)"
                        % (extra[:2] or "none", missing[:2] or "none"))
        runs = [_plain(x) for x in _PRUN_RE.findall(sec)]
        if runs != list(rep.run_lines):
            gaps.append("OPEN RUNS DISAGREE — the page says %s; the journal says %s"
                        % (runs or "nothing", list(rep.run_lines)))
        cons = _CONS_RE.search(page)
        if not cons:
            gaps.append("CONSERVATION LINE MISSING — the page does not print `ROLES N = ...`, so a role "
                        "could leave the count unseen")
        elif _plain(cons.group(1)) != rep.conservation_line:
            gaps.append("CONSERVATION LINE DISAGREES — the page prints %r; process_report says %r"
                        % (_plain(cons.group(1)), rep.conservation_line))
    return gaps, "process: %d failure(s), %d waiting, %d ready, %d your read (conservation %s)" % (
        rep.failure, rep.waiting, rep.ready, rep.your_read, "MISMATCH" if rep.mismatch else "agrees")


def check_links(page):
    """(gaps, summary) for the page-wide contract of design r3 §2: EXACTLY ONCE, LINKED, ANCHOR
    and unique ids. All four are gaps; none depends on the ledger (verify the artifact). A `data-ref` is
    `check_sections`' gap (REFERENCE ROW): the page has no reference rows to link."""
    gaps = []
    rec_list = [_html.unescape(m) for m in _REC_RE.findall(page)]
    for k, n in sorted(collections.Counter(rec_list).items()):
        if n > 1:
            gaps.append("EXACTLY ONCE — %s renders as %d primary rows (`data-rec`); a record has "
                        "ONE primary row on the page (design r3 §2)" % (k, n))
    ids = [_html.unescape(i) for i in _ID_RE.findall(page)]
    id_set = set(ids)
    for i, n in sorted(collections.Counter(ids).items()):
        if n > 1:
            gaps.append("DUPLICATE ID — id=%r occurs %d times; an id must be unique in the "
                        "document, and a collision here makes a link land on the wrong "
                        "row" % (i, n))
    for m in _HREF_RE.finditer(page):
        target = _html.unescape(m.group(1))
        if target not in id_set:
            gaps.append("ANCHOR — href=\"#%s\" resolves to no id on the page (a link to "
                        "nothing; design r3 N)" % target)
    for m in _LABEL_FOR_RE.finditer(page):
        target = _html.unescape(m.group(1))
        if target not in id_set:
            gaps.append("LABEL TARGET UNRESOLVED — <label for=%r> names no id on the page; a "
                        "label can only activate a control that exists" % target)
    n_ids = 0
    for m in _ROW_RE.finditer(page):
        kind, key = m.group(3), _html.unescape(m.group(4))
        if kind == "rec":
            have = _ID_ATTR_RE.search(" " + m.group(2) + " " + m.group(5))
            want = rec_id(key)
            n_ids += 1
            if not have:
                gaps.append("LINKED — primary row %s carries no id (expected id=%r)" % (key, want))
            elif _html.unescape(have.group(1)) != want:
                gaps.append("LINKED — primary row %s has id=%r; its key hashes to %r"
                            % (key, have.group(1), want))
    return gaps, "links: %d primary id(s) · %d in-page id(s) checked" % (n_ids, len(id_set))


def check(root, verbose=False):
    """(gaps, summary_lines, advisories). Empty gaps means the contract holds; advisories
    are measurements that do not fail the check (EXACTLY ONCE, until stage 2)."""
    del NOT_CHECKED[:]
    html_path = _tree.path(root, "dashboard_artifact")
    ledger_path = os.path.join(root, "views", LEDGER_NAME)
    have_html, have_ledger = os.path.isfile(html_path), os.path.isfile(ledger_path)
    if not have_html and not have_ledger:
        return None, ["NOT CHECKED — no generated dashboard yet (views/dashboard_artifact.html "
                      "absent); run generate_dashboard.py first"], []
    if have_html and not have_ledger:
        return ["ARTIFACT WITHOUT A LEDGER — views/%s is missing, so the page was generated "
                "by a renderer that keeps no coverage record; regenerate with the current "
                "generate_dashboard.py" % LEDGER_NAME], [], []
    try:
        with open(ledger_path, encoding="utf-8") as fh:
            ledger = json.load(fh)
        records = ledger["records"]
        remainders = ledger.get("remainders") or {}
        window = ledger.get("window") or {}
        today = datetime.date.fromisoformat(window["today"])
        terminal = set(ledger.get("terminal_statuses") or [])
    except (OSError, ValueError, KeyError, TypeError) as e:
        return ["LEDGER UNREADABLE — views/%s: %s (an unreadable ledger is a gap, never a "
                "pass)" % (LEDGER_NAME, e)], [], []
    if terminal != set(_vd.TERMINAL_OPP_STATUSES):
        return ["LEDGER VOCABULARY DRIFT — the ledger's terminal set %s is not validate_data's "
                "%s; the page was generated by a renderer with a different vocabulary"
                % (sorted(terminal), sorted(_vd.TERMINAL_OPP_STATUSES))], [], []
    try:
        with open(html_path, encoding="utf-8") as fh:
            page = fh.read()
    except OSError as e:
        return ["ARTIFACT UNREADABLE — %s" % e], [], []

    # ⭐ A LIST, never a set: the count of each key is the EXACTLY ONCE measurement
    # (check_links turns it into a gap).
    rec_list = [_html.unescape(m) for m in _REC_RE.findall(page)]
    on_page = set(rec_list)
    more_on_page = {}
    for set_name, k in _MORE_RE.findall(page):
        more_on_page[_html.unescape(set_name)] = int(k)

    exp = expected_records(root, today)
    gaps, placements = [], []
    counts = {"rendered": 0, "remainder": 0, "terminal": 0, "elsewhere": 0}
    elsewhere_keys = []
    remainder_members = {}
    for key, meta in sorted(exp.items()):
        entry = records.get(key)
        if not entry:
            gaps.append("UNPLACED — %s is in the store but the page neither rendered it, "
                        "counted it in a remainder, nor marked it terminal" % key)
            continue
        disp, where = entry.get("disposition"), entry.get("where")
        placements.append("%-10s %-24s %s" % (disp, where, key))
        if disp == "rendered":
            counts["rendered"] += 1
            if key not in on_page:
                gaps.append("CLAIMED RENDERED, NOT ON PAGE — %s (ledger says %s)" % (key, where))
        elif disp == "remainder":
            counts["remainder"] += 1
            remainder_members.setdefault(where, []).append(key)
        elif disp == "terminal":
            counts["terminal"] += 1
            if not _is_terminal(meta, terminal, today):
                gaps.append("CLAIMED TERMINAL, NOT TERMINAL — %s (%s) has not ended, so "
                            "omitting it hides a live record" % (key, json.dumps(meta)))
        elif disp == "elsewhere":
            counts["elsewhere"] += 1
            if _is_terminal(meta, terminal, today):
                gaps.append("ELSEWHERE, BUT TERMINAL — %s has ended; it is omitted, not relocated"
                            % key)
            elsewhere_keys.append((key, where))
        else:
            gaps.append("UNKNOWN DISPOSITION — %s: %r" % (key, disp))
    # ELSEWHERE reachability: each named home must really carry the record.
    homes = {}
    for key, home in elsewhere_keys:
        if home not in homes:
            homes[home] = load_home(root, home, today)
        doc, problem = homes[home]
        if problem:
            gaps.append("ELSEWHERE HOME UNREADABLE — %s is ledgered elsewhere:%s but %s"
                        % (key, home, problem))
        elif not home_carries(home, doc, key):
            gaps.append("ELSEWHERE, NOT AT HOME — %s is ledgered elsewhere:%s but %s's own JSON does "
                        "not carry it: the page dropped it and no other surface took it"
                        % (key, home, home))
    # A set's K counts everything it trimmed; a record trimmed here but rendered in another
    # set is RENDERED (the strongest placement wins), so K may exceed the records whose final
    # placement is this remainder — never the reverse. The page's K must equal the ledger's.
    for set_name, members in sorted(remainder_members.items()):
        k_ledger = remainders.get(set_name)
        if k_ledger is None or k_ledger < len(members):
            gaps.append("REMAINDER MISCOUNT — set %s: ledger says +%s more but %d record(s) "
                        "rest on that count" % (set_name, k_ledger, len(members)))
    # Every "+K more" the ledger recorded must be on the page with the same K, and vice
    # versa — whichever side disagrees, the reader is being told a wrong count.
    for set_name in sorted(set(remainders) | set(more_on_page)):
        k_ledger, k_page = remainders.get(set_name), more_on_page.get(set_name)
        if k_page is None:
            gaps.append("REMAINDER NOT ON PAGE — set %s trims %s record(s) but the page has "
                        "no '+K more' line for it" % (set_name, k_ledger))
        elif k_page != k_ledger:
            gaps.append("REMAINDER MISCOUNT ON PAGE — set %s shows +%d more but the ledger "
                        "trimmed %s" % (set_name, k_page, k_ledger))
    # SCOPE — nothing the window or the design excludes (a row of an off-page kind is `check_sections`' gap).
    for key in sorted(on_page):
        meta = exp.get(key)
        if meta is None:
            gaps.append("RENDERED, NOT A RECORD — %s is on the page but no such record exists "
                        "(stale render, or a row derived from nothing)" % key)
            continue
        if meta["kind"] == "opp" and meta.get("status") in terminal:
            gaps.append("TERMINAL ROLE RENDERED — %s (status %r) is on the page"
                        % (key, meta.get("status")))
        if meta["kind"] in ("draft", "cover") and _is_terminal(meta, terminal, today):
            gaps.append("TERMINAL MESSAGE RENDERED — %s (state %r%s) is on the page"
                        % (key, meta.get("state"), ", its own Status line closes it" if meta.get("closed") else ""))
    l_gaps, l_line = check_links(page)
    gaps.extend(l_gaps)
    s_gaps, _s_line = check_scripts(page, ledger, exp)
    gaps.extend(s_gaps)
    # dashboard-redesign E (design §4, §6.1): the page checks of `coverage_checks/`, each pure.
    f_line = pk_line = "folds, picks: NOT CHECKED"
    try:
        (f_gaps, f_line), (pk_gaps, pk_line) = check_folds(page, ledger, exp), check_picks(page, ledger, exp)
        gaps.extend(f_gaps + pk_gaps)
    except Exception as e:                                       # noqa: BLE001 - said, never a pass
        NOT_CHECKED.append("folds, picks (the page could not be walked: %s: %s)" % (type(e).__name__, e))
    x_lines = [l_line]               # the page checks below, in their order; each line is printed in that order
    for fn, args in ((check_sections, (page,)), (check_applied_line, (page, root)), (check_process_block, (page, root)),
                     (check_top_region, (page,)), (check_no_cli, (page,)), (check_subject_twice, (page,)),
                     (check_pursue_count, (page, root))):
        x_gaps, x_line = fn(*args)
        gaps.extend(x_gaps)
        x_lines.append(x_line)
    n_exp = len(exp)
    n_placed = n_exp - sum(1 for g in gaps if g.startswith("UNPLACED"))
    lines = ["covered %d of %d record(s) — %d rendered · %d in counted remainders · %d terminal · %d elsewhere (generated %s)"
             % (n_placed, n_exp, counts["rendered"], counts["remainder"], counts["terminal"], counts["elsewhere"], today.isoformat())]
    lines.extend(x_lines + [f_line, pk_line])
    if verbose:
        lines.extend("  " + p for p in placements)
    # EXACTLY ONCE is a GAP since design r3 (check_links); nothing is advisory any more. The
    # third return value is kept so a caller unpacking three values keeps working.
    return gaps, lines, []


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    root = profile_root()
    gaps, lines, advisories = check(root, verbose=args.verbose)
    print("Dashboard coverage — stores vs ledger vs views/dashboard_artifact.html")
    for l in lines:
        print("  " + l)
    if gaps is None:
        return 0
    for a in advisories:
        print("  - " + a)
    if not gaps and NOT_CHECKED:
        for why in NOT_CHECKED:
            print("  - NOT CHECKED: %s" % why)
        print("NOT CHECKED: %s" % NOT_CHECKED[-1])
        return 2
    if not gaps:
        print("  CLEAN — every record is rendered, counted, or terminal; nothing renders "
              "outside its window; every record has ONE primary row and every "
              "link resolves")
        return 0
    print("\n" + "=" * 72)
    print("%d GAP(S)" % len(gaps))
    print("=" * 72)
    for g in gaps:
        print("  - " + g)
    for why in NOT_CHECKED:
        print("  - NOT CHECKED: %s" % why)
    print("\n  Remedy: regenerate (generate_dashboard.py) and re-check; a gap that survives a "
          "regeneration is a renderer defect — report it, never hand-edit the page.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
