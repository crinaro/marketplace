"""plan_text: the "awaiting a reply" list as text, over the rows `reachouts.waiting` returns (jobsearch 0.97.0, dev 1133 c).

Reads only what it is handed: no store, no config, no clock. Information only: a line names who, since when and how many days; it is
never a draft, a link to open or a thing owed. (Before 0.97.0 this file also rendered the weekly reach-out plan and the 3B7 actions;
both left with the budget and the timetable.)

Capability module of `reachouts.py`. Python 3.9+, standard library only."""


def render_waiting(rows):
    """One line per person awaiting a reply, oldest first; a plain sentence when nobody is."""
    if not rows:
        return "AWAITING A REPLY: nobody"
    out = ["AWAITING A REPLY: %d %s" % (len(rows), "person" if len(rows) == 1 else "people")]
    for r in rows:
        out.append("  %s (%s) at %s -- your %s of %s, %d day%s ago; nothing to draft"
                   % (r["person_id"], r["person_name"] or "no name", r["company_name"] or r["company_id"] or "no company",
                      r["touch_type"], r["since"], r["days"], "" if r["days"] == 1 else "s"))
    return "\n".join(out)
