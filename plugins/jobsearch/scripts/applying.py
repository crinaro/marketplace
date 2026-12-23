#!/usr/bin/env python3
"""The application working view — what a person works FROM during an application session.

⭐ WHY THIS IS A GENERATED VIEW AND NOT A WORKSHEET (public #27 / dev #233)
---------------------------------------------------------------------------
The dashboard answers "what is true right now"; an application session asks "what am I doing
for the next two hours" — different artifacts, and only the first existed. The evidence for
this one is that it was already being written BY HAND: a per-session worksheet listing, per
role, the posting link, req id, resume variant and the pre-computed answers to the questions
every form asks, filed in a directory meant for interview prep because no better home existed.

The hand-written worksheet is evidence that a VIEW was missing — not that hand-editing is the
right interface. The same session showed what hand-maintained working documents do: the
instruction naming which resume variant to send lived in a free-text field, was written
before the variant decision, and was never rewritten — so the single most time-critical
application was the one missing it. So (D5): records generate this view; nothing here is
authored. ⭐ READ-ONLY BY CONSTRUCTION — regenerate after every recorded change, never edit.
The write path is the session recording data (record.py); the view is where you look.

⭐ THE VIEW IS THE CANDIDATE'S CURRENT TO-DO LIST (jobsearch 0.100.0, dev 1172 / public 350;
`pursuits/to_apply.py`). It lists only the roles still to submit, queued to apply (`queue()`)
or with an application started and not submitted, and for each: title, company, posting link,
the resume variant to send (from the RECORD, never a free-text field), the cover-letter status
and the ONE current next step. It no longer prints the role's note history, the form-answer
precedents under every role, or the follow-up bookkeeping: history stays in the stores, the
precedents are on demand (`--answers [<role id>]`: same employer first, a conflict flagged when
two applications to one employer answered one question differently), and the follow-ups owed
(trigger.py's own rows, addressed to the engine) are in the run summary. Sequences: `trigger.py
--sequences`.

⚠️ The variant named here is still a markdown file, not the document itself — since public #64
(0.50.0), `variant_out.py` renders a declared variant into a real `.docx`/Drive document, gated
by `resume_variants.report()`'s own FAIL_STATES (refuses on `unplaced`/`private-on-public`
before rendering anything). The printed-resume gap (dev #234) is closed for that render path;
what remains open is confirming that the rendered file is actually what gets attached — the
view's caution now points at rendering with `variant_out.py` and confirming that IS what was
sent, rather than stating the gap as unclosed.

Usage:
    python3 applying.py              # write <profile>/views/applying.md
    python3 applying.py --stdout     # print instead of writing
    python3 applying.py --answers [<role id>]   # the form answers given before (that employer first)

Python 3.9+. Standard library only.
"""

import argparse
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root
import trigger
import validate_data as _vd
import applications as _apps
import your_move as _ym
from pursuits import to_apply as _todo

# Out-of-funnel statuses never queue — the ONE terminal set, validate_data's (build item 1:
# a per-file closed set is how two files came to disagree about backlog).
CLOSED_STATUS = _vd.TERMINAL_OPP_STATUSES

# ⭐ COVERAGE — is a live role covered by an application, by a person, or by nothing?
# The three buckets the dashboard's applications tables split across since 2026-07-22,
# then the opportunity list's filter, and now (public #48, stage 1) a declared filter
# DIMENSION whose vocabulary must have an owner outside the renderer. Only `nothing` is
# a gap: applied and in-play-through-a-person are both covered. Precedence is the
# original one — an application beats a person, a person beats nothing — so the counts
# match what the buckets always reported.
COVERAGE = ("applied", "person", "nothing")


def coverage(o, involvements=()):
    """The one COVERAGE value for an opportunity record. `involvements` is the GLOBAL
    `involvements.jsonl` rows (ADR-031 B1 — `opportunities.contacts[]` is retired and
    promoted there); a person "covers" a role by having an involvement anchored to it, not by
    a nested array on the record any more. Optional, defaulting to `()`, so a caller that
    genuinely has no involvements list yet degrades to "outreach or nothing" rather than
    crashing — the same shape every other optional-context parameter in this engine takes.

    ⭐ ADR-031 B2: `o["_applications"]` — the caller's own join against the top-level
    `applications` store (`applications.enrich_opportunities`), never a nested array.
    ⭐ ADR-031 B3: `o["_touches"]` — the same join against the top-level `touches` store
    (`touches.enrich_opportunities`), never a nested array."""
    if o.get("_applications"):
        return "applied"
    oid = o.get("id")
    has_person = bool(o.get("_touches")) or any(
        i.get("opp_id") == oid for i in involvements)
    if has_person:
        return "person"
    return "nothing"


def queue(opps):
    """The roles queued to apply — THE one definition, shared with the router row in
    generate_dashboard.py (dev #233): a second copy of this filter would disagree with
    this one later.

    ⭐ ADR-031 B4 — was `play_stage == 'needs-application'` (a hand-set cursor, retired,
    design §19). The store already proves this: no submitted application on the record IS
    "needs-application" (`your_move.has_submitted_application`, the same floor
    `plays.next_step()`'s own `apply` step reads).

    jobsearch 0.100.0 (dev 1173): the filter itself lives in `pursuits.to_apply.queue`, which the
    dashboard's "Ready to apply" group reads too; this name delegates, so the two cannot disagree."""
    return _todo.queue(opps, CLOSED_STATUS, _ym.has_submitted_application)


def answer_precedents(opps, companies_by_id):
    """question_key -> list of {company_id, answer, when, opp_id} — every captured form
    answer in the profile, newest first. The join public #27 part E asked for: precedent
    becomes a query instead of re-deriving the rule from scratch per form."""
    out = {}
    for opp in opps:
        for ap in opp.get("_applications") or []:
            for ans in ap.get("form_answers") or []:
                qk = ans.get("question_key")
                if not qk:
                    continue
                out.setdefault(qk, []).append({
                    "company_id": opp.get("company_id"),
                    "company": (companies_by_id.get(opp.get("company_id")) or {}).get(
                        "name") or opp.get("company_id"),
                    "answer": ans.get("answer"),
                    "when": ans.get("answered_on") or ap.get("date") or "",
                    "opp_id": opp.get("id")})
    for rows in out.values():
        rows.sort(key=lambda r: r["when"], reverse=True)
    return out


def roles_to_apply(opps):
    """The roles the view lists, in order: the queue (`queue()`), then live roles whose application is started and not submitted.
    The dashboard's "Ready to apply" group reads the same `pursuits.to_apply.roles` (dev 1173)."""
    return _todo.roles(opps, CLOSED_STATUS, _ym.has_submitted_application)


def _load(root):
    opps = trigger.load_jsonl(root, "opportunities.jsonl")
    _apps.enrich_opportunities(root, opps)     # ADR-031 B2 — o["_applications"], never nested
    companies_by_id = {c.get("id"): c for c in trigger.load_jsonl(root, "companies.jsonl")}
    return opps, companies_by_id


def render(root, today=None):
    """The to-do view (dev 1172): only the roles still to submit, six facts each (`pursuits.to_apply`)."""
    today = today or date.today().isoformat()
    opps, companies_by_id = _load(root)
    letters, _errs, _present = _apps.load_cover_letters(root)
    its = _todo.items(roles_to_apply(opps), companies_by_id, letters, today)
    return "\n".join(_todo.render(its, today))


def answers(root, role_id=None):
    """`--answers`: the form answers given before, for one role's employer (same employer first) or, with no role, the latest of each."""
    opps, companies_by_id = _load(root)
    company_id = None
    if role_id:
        o = next((o for o in opps if o.get("id") == role_id), None)
        if o is None:
            return None
        company_id = o.get("company_id")
    head = "Form answers given before%s:" % (" (for %s)" % role_id if role_id else "")
    return "\n".join([head] + _todo.precedent_lines(answer_precedents(opps, companies_by_id), company_id))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stdout", action="store_true")
    ap.add_argument("--answers", nargs="?", const="", default=None, metavar="ROLE_ID",
                    help="print the form answers given before (that role's employer first), not the view")
    args = ap.parse_args()
    root = profile_root()
    if args.answers is not None:
        text = answers(root, args.answers or None)
        if text is None:
            print("no role %r in opportunities.jsonl" % args.answers, file=sys.stderr)
            return 2
        print(text)
        return 0
    md = render(root)
    if args.stdout:
        print(md)
        return 0
    outdir = os.path.join(root, "views")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "applying.md")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
    print("wrote %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
