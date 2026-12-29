"""A job inside a program: what is asked, what came back, and the one test of done (design 3.1).

A job has a random id used once and a new, empty `out` folder. It is done only when the result file holds that id, `complete`, every item
`ok`, and every named file is in `out`, whole, with the size stated. An exit code proves nothing, and a wait that ends is not a job that ended.
"""
import os
import re
import time
import uuid

from records import filekind, project, store
from records.words import Stop

SCHEMA = 1
LIFE = 1800
ID = re.compile(r"^[0-9a-f]{32}$")
STATUS = ("ok", "partial", "refused", "failed")


def folder(root, job_id, *parts):
    if not ID.match(str(job_id)):
        raise Stop("plan", "that is not the id of a job. Copy it from the plan.")
    return project.path(root, "jobs", job_id, *parts)


def _place(root, kind):
    """One waiting job per program, so a Revit export nobody pressed Run for does not hold up Rhino."""
    program = "revit" if kind.startswith("revit") else "indesign" if kind.startswith("board") else "rhino"
    return project.path(root, "waiting-%s.json" % program)


def waiting(root, kind, now=None):
    """The job this kind's program may still be working on, or None."""
    got = store.read(_place(root, kind))
    if not got or got.get("expires", 0) <= (time.time() if now is None else now):
        return None
    return got


def start(root, kind, target, items, version, extra=None, life=LIFE, now=None):
    """Write a new job and hold the place for it; refuses while another may still be running."""
    now = time.time() if now is None else now
    held = waiting(root, kind, now)
    if held:
        raise Stop("busy", "an earlier %s job may still be running in the program. Look there. When it has finished, run `finish`; if it "
                           "never does, this clears by itself in %d minutes." % (held["job"], (held["expires"] - now) // 60 + 1))
    job_id = uuid.uuid4().hex
    out = folder(root, job_id, "out")
    os.makedirs(out)
    job = {"schema": SCHEMA, "job_id": job_id, "created": now, "expires": now + life, "job": kind, "target": target, "items": items,
           "staging": os.path.abspath(out), "plugin_version": version}
    job.update(extra or {})
    store.write(folder(root, job_id, "job.json"), job)
    store.write(_place(root, kind), {"job_id": job_id, "job": kind, "expires": now + life})
    return job


def release(root, job):
    """The program has answered, or never started: its next job may run."""
    place = _place(root, job["job"])
    if (store.read(place) or {}).get("job_id") == job["job_id"]:
        os.remove(place)


def answer(path, job_id):
    """The result in `path` when it is this job's and complete, else None (not there, cut short, or another job's)."""
    try:
        got = store.read(path)
    except Stop:
        return None
    if not got or got.get("job_id") != job_id or got.get("complete") is not True:
        return None
    return got


def judge(job, got):
    """{item id: absolute path} of a finished job, or a Stop naming the first thing that is not as it must be."""
    if got.get("status") not in STATUS or got.get("schema") != SCHEMA:
        raise Stop("failed", "the program's answer is not one this version reads. Nothing was moved. Run the job again.")
    if got["status"] == "refused":
        raise Stop("refused", str(got.get("why") or "the program refused the job. Nothing was changed. Read what it shows, then run it again."))
    rows = {i.get("id"): i for i in got.get("items") or [] if isinstance(i, dict)}
    done, bad = {}, []
    for item in job["items"]:
        row = rows.get(item["id"]) or {}
        name = row.get("file")
        if row.get("status") != "ok":
            bad.append("%s (%s)" % (item["name"], str(row.get("error") or "no reason given")[:80]))
            continue
        if name is None:
            continue
        path = os.path.join(job["staging"], str(name))
        if os.path.basename(str(name)) != name or not filekind.whole(path) or os.path.getsize(path) != row.get("bytes"):
            bad.append("%s (its file is not whole)" % item["name"])
            continue
        done[item["id"]] = path
    if bad or got["status"] != "ok":
        raise Stop("failed", "not finished: %s. Nothing was moved into the project. Run the job again; if it fails twice, use "
                             "/architecture-studio:report." % (", ".join(bad) or "the whole job (%s)" % str(got.get("error") or got["status"]).split(":")[0][:80]))
    return done
