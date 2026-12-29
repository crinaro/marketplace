"""The two presses of Run (design 4.4). Nothing outside Revit can ask it anything, so each job is written down, the person presses Run in
Dynamo Player, and the answer is looked for when they say it is done."""
import os

from desk import calling
from records import jobs, plans, project, store
from records.words import Stop
from revitwork import graph

KEYS = ("sheets", "views", "folder", "format", "pixels")
PRESS = """In Revit, with your project open:
  1. On the Manage tab, open Dynamo Player.
  2. Press Run on "%s", and wait until it finishes. If you have only just opened Dynamo Player, press Run
     a second time: the first press after opening it only wakes it up. An extra press does no harm.
  3. Come back here and say it is done.
Then run: revit.py finish --job %s"""


def _listed(root):
    return project.path(root, "revit.json")


def hand_over(computer, root, job):
    """Put the job beside the graph. A job of another project that Revit has not answered yet is not written over."""
    here = graph.folder(computer)
    if not os.path.exists(os.path.join(here, graph.NAME + ".dyn")):
        jobs.release(root, job)
        raise Stop("settings", "Revit is not set up yet. Run /architecture-studio:setup and do its Revit part once.")
    graph.put(computer)
    last = store.read(os.path.join(here, "job.json")) or {}
    if last.get("expires", 0) > job["created"] and not jobs.answer(os.path.join(here, "result.json"), last.get("job_id")) and \
            last.get("staging") and os.path.isdir(last["staging"]):
        jobs.release(root, job)
        raise Stop("busy", "a Revit job from another project is still waiting for Run. Finish it there, or wait half an hour, then try again.")
    store.write(os.path.join(here, "job.json"), job)
    return PRESS % (graph.NAME, job["job_id"])


def ask(computer, root):
    """The first press: list the project's sheets and views."""
    return hand_over(computer, root, jobs.start(root, "revit-list", {}, [], calling.version()))


def plan(root, wanted):
    """(plan id, the lines to show) for exporting sheets by number and views by name."""
    held = store.read(_listed(root))
    if not held:
        raise Stop("request", "the list of sheets is not here yet. Run `revit.py list` first.")
    kind, pixels = wanted.get("format") or "pdf", wanted.get("pixels") or 3000
    if kind not in ("pdf", "png") or not isinstance(pixels, int) or not 500 <= pixels <= 15000:
        raise Stop("request", "`format` is pdf or png, and `pixels` a whole number from 500 to 15000. Correct it.")
    items, targets, shown, folder = [], {}, [], wanted.get("folder") or "exports"
    for want, group, key in (("sheets", "sheet", "number"), ("views", "view", "name")):
        for text in wanted.get(want) or []:
            rows = [r for r in held["listing"] if r["kind"] == group and r[key] == text]
            if len(rows) != 1:
                raise Stop("request", "%s %r is in the project %d times. Choose from the list `revit.py list` gave%s." % (
                    group, text, len(rows), "; two views with one name must be renamed in Revit first" if rows else ""))
            row, item_id = rows[0], "item-%03d" % (len(items) + 1)
            name = "%s %s" % (row["number"], row["name"]) if group == "sheet" else row["name"]
            items.append({"id": item_id, "name": name, "revit_id": row["id"], "format": kind, "pixels": pixels})
            targets[item_id] = "%s/%s.%s" % (folder, calling.file_name(name), kind)
            shown.append("  %s -> %s" % (name, targets[item_id]))
    if not items:
        raise Stop("request", "name at least one sheet or view. Add it.")
    if len(set(t.lower() for t in targets.values())) != len(targets):
        raise Stop("request", "two of them would get the same file name. Export them one at a time, into different folders.")
    return plans.make(root, "revit", {"target": held["target"], "items": items, "targets": targets}), shown


def run(computer, root, plan_id):
    """The second press: write the export job."""
    _, body = plans.take(root, plan_id, ("revit",))
    job = jobs.start(root, "revit-export", body["target"], body["items"], calling.version(), {"targets": body["targets"]})
    words = hand_over(computer, root, job)
    plans.used(root, plan_id)
    return words


def finish(computer, root, job_id):
    """(places, result) once Revit has answered. The list is kept for the plan; exports go into the project."""
    job = calling.held(root, job_id)
    got = jobs.answer(os.path.join(graph.folder(computer), "result.json"), job_id) or jobs.answer(jobs.folder(root, job_id, "result.json"), job_id)
    if not got:
        raise Stop("no-answer", "Revit has not answered yet. Press Run on \"%s\" in Dynamo Player once more, wait until it finishes, then run this again."
                   % graph.NAME)
    store.write(jobs.folder(root, job_id, "result.json"), got)
    places = calling.finish(root, job, got, job.get("targets") or {})
    if job["job"] == "revit-list":
        store.write(_listed(root), {"schema": 1, "target": got["target"], "listing": got["listing"]})
    return places, got


def cancel(computer, root, job_id):
    """Take back a job Revit has not answered, so another can be asked for."""
    job, place = calling.held(root, job_id), os.path.join(graph.folder(computer), "job.json")
    if (store.read(place) or {}).get("job_id") == job_id:
        os.remove(place)
    jobs.release(root, job)
