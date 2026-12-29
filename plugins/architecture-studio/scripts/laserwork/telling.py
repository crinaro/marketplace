"""The laser check in words a person can act on."""
from records.project import MM

SAYS = (
    ("duplicate", "%d drawn on top of another line, so the laser would cut twice. The cleaned copy leaves them out."),
    ("too_short", "%d shorter than 0.01 mm. The cleaned copy leaves them out."),
    ("overlap", "%d partly on top of another line, or on a line of another layer. For you to fix."),
    ("open", "%d on the cut layers with an end that meets nothing, so the piece may not come free. For you to check."),
    ("not_flat", "%d not flat on the ground plane. For you to fix (Rhino: ProjectToCPlane)."),
    ("by_hand", "%d with a color set by hand, not taken from the layer. Laser software often goes by color. For you to check."),
)


def size(mm):
    return "%.1f x %.1f mm (%.2f x %.2f in)" % (mm[0], mm[1], mm[0] / MM["in"], mm[1] / MM["in"])


def lines(got, read, bed):
    """The report. `read` is what Rhino listed: the objects checked, the other kinds counted, the hidden ones counted."""
    out = ["Checked %d lines, arcs, circles and polylines." % len(read["objects"])]
    out += ["  " + words % len(got[rule]) for rule, words in SAYS if got[rule]]
    if got["size"] is None:
        out.append("  Nothing to cut was found on the cut layers. Check their names.")
    elif bed:
        out.append("  The cut layers measure %s; %s." % (size(got["size"]), "too big for the %s bed" % bed if got["too_big"] else "they fit the %s bed" % bed))
    else:
        out.append("  The cut layers measure %s. NOT CHECKED against a laser bed: no bed size is saved." % size(got["size"]))
    if not any(got[rule] for rule, _ in SAYS) and got["size"] and not got["too_big"]:
        out.append("  None of the faults this check knows were found.")
    if read["other"]:
        out.append("  NOT CHECKED: %s." % ", ".join("%d %s" % (n, kind) for kind, n in sorted(read["other"].items())))
    if read["hidden"]:
        out.append("  NOT CHECKED: %d hidden." % read["hidden"])
    return out
