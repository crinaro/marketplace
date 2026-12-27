"""The voice notes on resume bullets, for `/jobsearch:review-resume` (jobsearch 0.104.0; dev 1260; design section 3, V2).

    lines(variants, rules)      `variants` is [{"id", "bullets": [text]}]; the lines `resume_report.py` prints under its bullet counts

Notes only: the bullets are the candidate's own record, so nothing here refuses one, and `presence/claims.md` is never rewritten. A bullet printed on two
variants is listed once, under the first. At most `SHOWN` bullets a variant, and the rest are counted, never dropped in silence.

Standard library and `voice`. Python 3.9+."""

from voice import wording as C
from voice import wordlists as R

HEAD = "  wording notes (advice only; nothing here changes a bullet):"
NONE = "  wording notes: none"
SHOWN = 6
BULLET_CHARS = 60


def _short(bullet):
    text = " ".join(str(bullet).split())
    return text if len(text) <= BULLET_CHARS else text[:BULLET_CHARS].rsplit(" ", 1)[0] + "..."


def lines(variants, rules):
    out, seen = [], set()
    for v in variants:
        found = []
        for b in v["bullets"]:
            if b in seen:
                continue
            seen.add(b)
            notes = [R.say(f) for f in C.findings(b, C.BULLET, None, rules)]
            if notes:
                found.append("      %s: %s" % (_short(b), " · ".join(notes)))
        if found:
            out.append("    %s" % v["id"])
            out += found[:SHOWN] + (["      and %d more bullets with a note" % (len(found) - SHOWN)] if len(found) > SHOWN else [])
    return [HEAD] + out if out else [NONE]
