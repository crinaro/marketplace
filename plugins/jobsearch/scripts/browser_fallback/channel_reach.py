"""channel_reach: a due sourcing channel that no available agent or surface reaches (dev #1025 / public #272).

Capability module of `channels_due.py`, which prints the UNREACHABLE section of the channel review queue.

The board sweeper leaves a channel another agent owns (`channels_due.owner_elsewhere`, dev #830) to that agent, and the printed queue
keeps it DUE. One case means no agent will ever review it, so it stayed due forever and read as merely overdue:

  host-label   the row is claimed for the owning agent by its name alone (a user-made `linkedin-saved-jobs` row), and that agent
               sweeps only its own catalog entry (the LinkedIn runner reads the job search, never a saved-jobs list), so nobody reads it.

It is printed with the action that would reach it, and leaves DUE NOW. Pure: the caller passes the due rows and its own ownership answer.

jobsearch 0.103.0 (dev 1237): the second case, a `linkedin-runner` channel after passes run with the Browser pane hidden, is gone with the pane. A stored hidden-pane pass keeps no
channel out of DUE NOW (`hidden_passes`).
"""


def unreachable(channel, owned, recs):
    """`(why, action)` when no available agent or surface reaches this due `channel`, else None. `owned` is `(agent, rule)` from
    `channels_due.owner_elsewhere`, or None when the board sweeper may take the channel itself. `recs` (the journal) decides nothing since 0.103.0."""
    if not owned:
        return None
    agent, rule = owned
    cid = channel.get("id")
    if rule == "host-label":
        return ("owned by %s by its name, but %s sweeps only its own catalog entry and the board sweeper leaves it to %s, "
                "so no agent reads it" % (agent, agent, agent),
                "open it yourself, then `channels_due.py --stamp %s`; or link the row to a catalog entry "
                "(`channel_catalog_entry`) or retire it" % cid)
    return None


def split(due, recs, owned):
    """`(reachable, unreachable)` over `due` (`[(channel, why)]`): `unreachable` is `[(channel, why, action)]`. `owned` is
    `channels_due.owned_elsewhere_of(...)`, `{channel_id: {"agent", "rule"}}` over board-admissible channels only, so a recruiter
    row whose id happens to start `linkedin-` is never read as owned."""
    keep, out = [], []
    for c, why in due:
        o = (owned or {}).get(c.get("id"))
        got = unreachable(c, (o["agent"], o["rule"]) if o else None, recs)
        if got:
            out.append((c, got[0], got[1]))
        else:
            keep.append((c, why))
    return keep, out


def lines(unreach):
    """The printed UNREACHABLE section (empty when nothing is unreachable)."""
    if not unreach:
        return []
    out = ["\nUNREACHABLE — due, but no available agent or surface reaches it; it stays due until you act:"]
    for c, why, action in unreach:
        out.append("  ✖ %-24s [%s] %s" % (str(c.get("label") or c.get("id"))[:24], c.get("access", "?"), why))
        out.append("      reach it: %s" % action)
    return out
