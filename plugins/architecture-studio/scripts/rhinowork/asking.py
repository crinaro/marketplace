"""The Rhino jobs: which window, what the model holds, exporting views, and the laser check with its cleaned copy."""
import ntpath
import os
import re

from desk import calling
from laserwork import rules, telling
from records import jobs, plans, project, store
from records.words import Stop

FIRST_RUN = 420
RUN = 300
VIEW_KEYS = ("window", "views", "layouts", "scale", "paper", "format", "dpi", "folder")
LASER_KEYS = ("window", "cut_layers", "bed")
SCALE = re.compile(r"^1\s*:\s*(\d+(?:\.\d+)?)$")


def window_of(computer, wanted=None):
    """The id of the Rhino window to use. Several, and none chosen: a Stop that lists them."""
    open_ones = computer.rhino_windows()
    if not open_ones:
        raise Stop("not-open", "no Rhino window answers. Open the model in Rhino, type StartScriptServer in its command line, then run this again.")
    if wanted is None and len(open_ones) == 1:
        return open_ones[0]["id"]
    if wanted in [w["id"] for w in open_ones]:
        return wanted
    raise Stop("request", "choose a Rhino window and give its id as `window`:\n%s" % "\n".join(
        "  %s  %s" % (w["id"], w["title"] or "(a model not saved yet)") for w in open_ones))


def names(computer, root, window=None, timeout=FIRST_RUN):
    """What the open model holds: views, layouts, layers and units, with the window and the model they came from."""
    window = window_of(computer, window)
    job = jobs.start(root, "names", {}, [], calling.version())
    got = calling.in_rhino(computer, root, job, window, timeout)
    jobs.judge(job, got)
    return dict(got, window=window)


def scale_of(text):
    m = SCALE.match(text.strip()) if isinstance(text, str) else None
    if not m or not float(m.group(1)):
        raise Stop("request", "a scale is written like 1:50, not %r. Correct it." % (text,))
    return 1.0 / float(m.group(1))


def plan_views(computer, root, wanted, settings):
    """(plan id, the lines to show) for exporting named views and layouts."""
    held = names(computer, root, wanted.get("window"))
    known, items = {v["name"]: v for v in held["views"]}, []
    kind, dpi = wanted.get("format") or "pdf", wanted.get("dpi") or 300
    if kind not in ("pdf", "png") or not isinstance(dpi, int) or not 72 <= dpi <= 600:
        raise Stop("request", "`format` is pdf or png, and `dpi` a whole number from 72 to 600. Correct it.")
    paper = project.size_mm(wanted.get("paper") or settings.get("sheet") or "11x17in")
    for name in wanted.get("views") or []:
        if name not in known:
            raise Stop("request", "the model has no named view %r. It has: %s. Choose one of them." % (name, ", ".join(known) or "none"))
        if known[name]["parallel"] and not wanted.get("scale"):
            raise Stop("request", "%s is drawn flat, so it needs a `scale`, like 1:50. Add it." % name)
        items.append({"kind": "view", "name": name, "paper_mm": list(paper), "scale": scale_of(wanted["scale"]) if known[name]["parallel"] else None})
    for name in wanted.get("layouts") or []:
        if name not in held["layouts"]:
            raise Stop("request", "the model has no layout %r. It has: %s. Choose one of them." % (name, ", ".join(held["layouts"]) or "none"))
        items.append({"kind": "layout", "name": name})
    if not items:
        raise Stop("request", "name at least one view or layout. Add it.")
    folder, targets, shown = wanted.get("folder") or "exports", {}, []
    for n, item in enumerate(items):
        item.update(id="item-%03d" % (n + 1), format=kind, dpi=dpi)
        targets[item["id"]] = "%s/%s.%s" % (folder, calling.file_name(item["name"]), kind)
        how = "at %s" % wanted["scale"] if item.get("scale") else "as it is set up" if item["kind"] == "layout" else "to fit, with no scale"
        shown.append("  %s (%s), %s -> %s" % (item["name"], item["kind"], how, targets[item["id"]]))
    if len(set(t.lower() for t in targets.values())) != len(targets):
        raise Stop("request", "two of them would get the same file name. Export them one at a time, into different folders.")
    body = {"window": held["window"], "target": held["target"], "items": items, "targets": targets}
    return plans.make(root, "views", body), shown


def plan_laser(computer, root, wanted, settings):
    """(plan id or None, the lines to show): the laser check, and a plan for the cleaned copy when it would leave something out."""
    held = names(computer, root, wanted.get("window"))
    missing = [x for x in wanted["cut_layers"] if x not in held["layers"]]
    if missing:
        raise Stop("request", "the model has no layer %s. It has: %s. Choose from those." % (", ".join(missing), ", ".join(held["layers"])))
    bed = wanted.get("bed") or settings.get("bed")
    job = jobs.start(root, "lines", held["target"], [], calling.version())
    jobs.judge(job, calling.in_rhino(computer, root, job, held["window"], RUN))
    read = store.read(os.path.join(job["staging"], "lines.json"))
    if read is None:
        raise Stop("failed", "Rhino left no list of lines. Nothing was changed. Run the check again.")
    if sum(len(o["parts"]) for o in read["objects"]) > rules.MOST:
        raise Stop("refused", "the model holds more than %d line pieces, too many to check. Hide what is not for the laser, then run it again." % rules.MOST)
    got = rules.check(read["objects"], set(wanted["cut_layers"]), project.size_mm(bed) if bed else None)
    shown = telling.lines(got, read, bed)
    if not got["leave_out"]:
        return None, shown
    title = os.path.splitext(held["target"]["title"] or ntpath.basename(held["target"]["path"]) or "model")[0]
    body = {"window": held["window"], "target": held["target"], "leave_out": got["leave_out"], "items": [{"id": "item-001", "name": "the cleaned copy"}],
            "targets": {"item-001": "laser/%s cleaned.3dm" % calling.file_name(title)}}
    return plans.make(root, "copy", body), shown


def run(computer, root, plan_id):
    """Carry out a plan. Returns (places, the result)."""
    kind, body = plans.take(root, plan_id, ("views", "copy"))
    job = jobs.start(root, kind, body["target"], body["items"], calling.version(),
                     {"leave_out": body.get("leave_out", []), "targets": body["targets"]})
    got = calling.in_rhino(computer, root, job, body["window"], RUN)
    places = calling.finish(root, job, got, body["targets"])
    plans.used(root, plan_id)
    return places, got
