"""The source view as text (`sources.py --text`, `record.py source list`): one block per source, then what the catalog offers to turn on, then every
`NOT CHECKED` the report carries. Moved unchanged out of `sources.py` by B4s (jobsearch 0.97.0, dev 1143); `sources.render_text` still names it.

PURE: it formats the dict `sources.report` returns and reads nothing else.

Capability module of `sources.py`. Python 3.9+, standard library only."""


def render_text(rep):
    L = []
    c = rep["counts"]
    L.append("SOURCES: %d in all · %d on · %d off" % (c["total"], c["on"], c["off"]))
    for r in rep["sources"]:
        L.append("  %s  [%s]  %s  (%s)" % (r["id"], r["kind"], r["state"].upper() if r["on"] or r["state"] == "off" else r["state"],
                                          r["origin"]))
        L.append("      label:    %s" % r["label"])
        L.append("      reached:  %s" % r["reached"])
        L.append("      coverage: %s" % r["coverage"])
        L.append("      schedule: %s" % r.get("schedule", "-"))
        if r.get("note"):
            L.append("      note:     %s" % r["note"])
    if not rep["sources"]:
        L.append("  none: this profile holds no source row yet")
    L.append("You could turn on:")
    if rep["turn_on"]:
        for t in rep["turn_on"]:
            L.append("  %s  [%s]  %s%s" % (t["id"], t["kind"], t["label"], ("  -  " + "; ".join(t["why"])) if t["why"] else ""))
            L.append("      %s" % (t.get("tip") or t["command"]))
    else:
        L.append("  nothing the catalog offers matches this profile")
    for nc in rep["not_checked"]:
        L.append("NOT CHECKED: %s" % nc)
    return "\n".join(L) + "\n"
