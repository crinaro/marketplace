"""One way to run a job in Rhino or InDesign: write the job, start the script, wait for the result file, judge it, put the files in place."""
import json
import os
import re
import time

from records import jobs, placing, project, store
from records.words import Stop

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(os.path.dirname(HERE))
SETTLE = 5
BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
DEVICES = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.I)
LATE = ("%s has not answered yet. It may still be working, so nothing else was started. Look at it: if it shows a question, answer it. "
        "When it has finished, run `finish --job %s`.")


def file_name(text):
    """`text` as part of a Windows file name."""
    got = BAD.sub("-", text).strip(" .")[:80].strip(" .") or "untitled"
    return "_" + got if DEVICES.match(got) else got


def version():
    """This plugin's version, from its own package."""
    with open(os.path.join(PLUGIN, "package.json"), encoding="utf-8") as h:
        return json.load(h)["version"]


def template(name):
    with open(os.path.join(PLUGIN, "templates", name), encoding="utf-8") as h:
        return h.read()


def windows_only(computer):
    if not computer.windows():
        raise Stop("not-windows", "architecture-studio works on a Windows PC, with the design programs open on it. Nothing was run here.")


def script_for(root, job, name):
    """The template `name` with this job's folder written in, saved beside the job. JSON is a safe string in both languages."""
    folder = os.path.abspath(jobs.folder(root, job["job_id"]))
    kind = os.path.splitext(name)[1]
    path = os.path.join(folder, "run" + kind)
    with open(path, "w", encoding="utf-8-sig" if kind == ".jsx" else "utf-8", newline="\n") as h:
        h.write(template(name).replace('"@JOB_FOLDER@"', json.dumps(folder.replace("\\", "/"))))
    return path


def wait(root, job, seconds):
    """This job's result, once it is there; None when `seconds` pass without it."""
    path = jobs.folder(root, job["job_id"], "result.json")
    until = time.monotonic() + seconds
    while True:
        got = jobs.answer(path, job["job_id"])
        if got or time.monotonic() >= until:
            return got
        time.sleep(0.5)


def late(program, job):
    return Stop("no-answer", LATE % (program, job["job_id"]))


def in_rhino(computer, root, job, window, timeout):
    """Run a Rhino job; returns its result. `rhinocode` can end with 0 while Rhino is still working (MEASURED), so after a 0 the rest of
    `timeout` is waited out, and no answer by then is not a failure. Any other code is one."""
    start = time.monotonic()
    code = computer.rhino(script_for(root, job, "rhino_job.py"), window, timeout)
    got = wait(root, job, max(SETTLE, timeout - (time.monotonic() - start)) if code == 0 else SETTLE)
    if not got and code in (0, 124):
        raise late("Rhino", job)
    jobs.release(root, job)
    if not got:
        raise Stop("failed", "Rhino did not take the job. Nothing was moved into the project. Type StartScriptServer in Rhino, then run it again.")
    return got


def in_indesign(computer, root, job, year, timeout):
    said = computer.indesign(script_for(root, job, "board_job.jsx"), year, timeout)
    got = wait(root, job, SETTLE)
    if not got and said == "no-answer":
        raise late("InDesign", job)
    jobs.release(root, job)
    if got:
        return got
    if said == "blocked":
        raise Stop("blocked", "this computer does not let a script talk to InDesign. If it is a school computer, ask its IT to allow PowerShell "
                              "in full language mode. Nothing was changed.")
    raise Stop("no-answer", "InDesign %d did not run the job. Open that version, close any question it shows, then run this again." % year)


def held(root, job_id):
    """A job written earlier, read back for `finish`."""
    job = store.read(jobs.folder(root, job_id, "job.json"))
    if not job:
        raise Stop("plan", "there is no job with that id in this project. Copy the id from what `run` printed.")
    return job


def finish(root, job, got, targets, own=()):
    """Judge the result, then put each item's file at `targets[item id]`. Returns the places, relative to the project."""
    jobs.release(root, job)
    done = jobs.judge(job, got)
    return placing.place(root, job["job_id"], {targets[i]: path for i, path in done.items() if i in targets}, own)


def request(path, keys, needs=()):
    """The request file a skill wrote: only these keys, and all of `needs`."""
    got = store.read(path)
    if got is None:
        raise Stop("request", "the request file is not there. Write it, then run this again.")
    extra, lacking = sorted(set(got) - set(keys)), sorted(k for k in needs if got.get(k) in (None, "", [], {}))
    if extra or lacking:
        raise Stop("request", "the request file %s. Correct it, then run this again." % (
            "holds %s, which this job does not know" % ", ".join(extra) if extra else "lacks %s" % ", ".join(lacking)))
    return got


def root_of(folder):
    """The project folder: the nearest one at or above `folder` that this plugin already uses, else `folder`."""
    at = folder = os.path.abspath(folder)
    while not os.path.isdir(os.path.join(at, project.FOLDER)):
        if os.path.dirname(at) == at:
            return folder
        at = os.path.dirname(at)
    return at
