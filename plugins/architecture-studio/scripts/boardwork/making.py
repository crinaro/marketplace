"""Presentation boards: a folder of images becomes an InDesign document and two PDFs, and is updated later without losing the person's edits.

A board the job made carries a label inside the file, and `.architecture-studio/boards/<name>.json` records the same label. An update works on
nothing else (design 4.2). It changes a copy in the job's own folder; the copy takes the document's place only when every step worked, and
the document before it is kept in `.architecture-studio/previous/`.
"""
import os
import shutil
import uuid

from boardwork import layout
from desk import calling
from records import filekind, jobs, placing, plans, project, store
from records.words import Stop

KEYS = ("name", "folder", "sheet", "layout", "title", "captions", "order")
SMALL = 150
RUN = 600
FILES = (("document", "indd", ""), ("print", "pdf", " print"), ("email", "pdf", " email"))


def images(root, folder):
    """The images in `folder`, by name, as paths relative to it. Links and folders inside are not followed."""
    place = placing.inside(root, folder)
    if not os.path.isdir(place):
        raise Stop("request", "there is no folder %s in this project. Put the images there, or name another." % folder)
    return [n for n in sorted(os.listdir(place), key=str.lower)
            if os.path.splitext(n)[1].lower() in filekind.IMAGES and os.path.isfile(os.path.join(place, n)) and not os.path.islink(os.path.join(place, n))]


def record(root, name):
    return project.path(root, "boards", name + ".json")


def targets(name):
    return {key: "boards/%s%s.%s" % (name, tail, kind) for key, kind, tail in FILES}


def year_of(settings):
    if not settings.get("indesign"):
        raise Stop("settings", "ask which InDesign version the person and their team use, and save it with /architecture-studio:setup first.")
    return settings["indesign"]


def _name(text):
    from_text = calling.file_name(str(text))
    if from_text != text:
        raise Stop("request", "a board's name is also its file name, so it cannot hold %r. Try %r." % (text, from_text))
    return text


def _ordered(found, order):
    """`order` first, as given, then the rest by name."""
    unknown = [n for n in order if n not in found]
    if unknown:
        raise Stop("request", "`order` names %s, which the folder does not hold. Correct it." % ", ".join(unknown))
    return list(order) + [n for n in found if n not in order]


def plan_make(root, wanted, settings):
    """(plan id, the lines to show) for a new board."""
    name, year = _name(wanted["name"]), year_of(settings)
    if store.read(record(root, name)):
        raise Stop("request", "this project already has a board %s. Use `plan-update` for it, or choose another name." % name)
    found = _ordered(images(root, wanted["folder"]), wanted.get("order") or [])
    if not found:
        raise Stop("request", "%s holds no images this job places (%s). Add some." % (wanted["folder"], ", ".join(filekind.IMAGES)))
    captions = wanted.get("captions") or {}
    unknown = sorted(set(captions) - set(found))
    if unknown:
        raise Stop("request", "`captions` names %s, which the folder does not hold. Correct it." % ", ".join(unknown))
    sheet = wanted.get("sheet") or settings.get("sheet")
    if not sheet:
        raise Stop("request", "no sheet size is saved. Give `sheet`, like 24x36in.")
    kind = wanted.get("layout") or "grid"
    form = layout.arrange(kind, len(found), *project.size_mm(sheet))
    shown, rows = ["  %s, %s layout, %d images, in InDesign %d" % (sheet, kind, len(found), year)], []
    for n, cell in zip(found, form["cells"]):
        dots = layout.dots_per_inch(filekind.pixels(os.path.join(root, wanted["folder"], n)), cell["image"])
        note = "" if dots is None or dots >= SMALL else "  LOW RESOLUTION: %d dots per inch at this size" % dots
        shown.append("  %s%s" % (n, note))
        rows.append(dict(cell, file=n, text=captions.get(n, "")))
    shown += ["  -> " + t for t in targets(name).values()]
    body = {"name": name, "folder": wanted["folder"], "title": wanted.get("title") or name, "form": form, "images": rows, "year": year}
    return plans.make(root, "board", body), shown


def _board(root, name):
    got = store.read(record(root, _name(name)))
    if not got:
        raise Stop("request", "this project has no board %s that this plugin made. Check the name." % name)
    return got


def plan_update(root, wanted, settings):
    """(plan id or None, the lines to show): which placed images changed, which are new, which are gone."""
    board = _board(root, wanted["name"])
    if year_of(settings) < board["year"]:
        raise Stop("refused", "this board was last saved in InDesign %d, and an older version cannot open it. Set that version with "
                              "/architecture-studio:setup." % board["year"])
    if not os.path.isfile(os.path.join(root, *targets(wanted["name"])["document"].split("/"))):
        raise Stop("missing", "boards/%s.indd is not there. Put it back where it was, then run this again." % wanted["name"])
    found, shown, changed = images(root, board["folder"]), [], []
    for n, digest in sorted(board["images"].items()):
        if n not in found:
            shown.append("  MISSING: %s. It is not removed from the board." % n)
        elif placing.digest(os.path.join(root, board["folder"], n)) != digest:
            changed.append(n)
            shown.append("  changed: %s" % n)
    shown += ["  new, not placed: %s" % n for n in found if n not in board["images"]]
    if any(n not in found for n in board["images"]):
        shown.append("  Put the missing images back before you update: a PDF with a missing image is not made.")
        return None, shown
    shown.append("  %s in InDesign %d, then both PDFs again. Your own edits to the layout stay." % (
        "%d images refreshed" % len(changed) if changed else "No image changed. The PDFs would be made again from the document as it is", settings["indesign"]))
    return plans.make(root, "board-update", {"name": wanted["name"], "year": settings["indesign"]}), shown


def _digests(root, folder, names):
    return {n: placing.digest(os.path.join(root, folder, n)) for n in names}


def _job(root, kind, body, extra):
    items = [{"id": key, "name": words} for key, words in (("document", "the document"), ("print", "the print PDF"), ("email", "the small PDF"))]
    keep = {"targets": targets(body["name"]), "own": [targets(body["name"])["document"]] if kind == "board-update" else [], "board": body["name"],
            "major": body["year"] - 2005, "year": body["year"], "small": SMALL}
    keep.update(extra)
    return jobs.start(root, kind, {}, items, calling.version(), keep)


def run(computer, root, plan_id):
    """Carry out a plan; returns (places, the result)."""
    kind, body = plans.take(root, plan_id, ("board", "board-update"))
    if not computer.running("InDesign.exe"):
        raise Stop("not-open", "InDesign is not open. Open InDesign %d, then run this again." % body["year"])
    if kind == "board":
        folder, names = body["folder"], [i["file"] for i in body["images"]]
        rows = [dict(i, path=_slashes(os.path.join(root, folder, i["file"]))) for i in body["images"]]
        extra = {"label": uuid.uuid4().hex, "form": body["form"], "title": body["title"], "images": rows, "folder": folder}
    else:
        board = _board(root, body["name"])
        folder, names = board["folder"], sorted(board["images"])
        extra = {"label": board["label"], "folder": folder}
    job = _job(root, kind, body, dict(extra, hashes=_digests(root, folder, names)))
    if kind == "board-update":
        document = os.path.abspath(os.path.join(root, *targets(body["name"])["document"].split("/")))
        copy = os.path.join(job["staging"], "document.indd")
        shutil.copyfile(document, copy)
        job.update(original=_slashes(document), copy=_slashes(copy), copied=placing.digest(copy))
        store.write(jobs.folder(root, job["job_id"], "job.json"), job)
    got = calling.in_indesign(computer, root, job, body["year"], RUN)
    places = settle(root, job, got)
    plans.used(root, plan_id)
    return places, got


def hello(computer, root, year):
    """One harmless call: does the chosen InDesign answer?"""
    if not computer.running("InDesign.exe"):
        raise Stop("not-open", "InDesign is not open. Open InDesign %d, then run this again." % year)
    job = jobs.start(root, "board-hello", {}, [], calling.version(), {"major": year - 2005, "year": year})
    got = calling.in_indesign(computer, root, job, year, 120)
    jobs.judge(job, got)
    return got


def settle(root, job, got):
    """Put a finished board in place and write its record. The person may have edited the document since the copy was taken: then stop."""
    if job["job"] == "board-update":
        path = os.path.join(root, *job["targets"]["document"].split("/"))
        now, last = placing.digest(path), os.path.join(job["staging"], "document.indd")
        if now != job["copied"] and not (os.path.isfile(last) and now == placing.digest(last)):
            raise Stop("changed", "%s was changed while the update ran, so nothing was replaced. Close it, then plan the update again."
                       % job["targets"]["document"])
    places = calling.finish(root, job, got, job["targets"], job["own"])
    store.write(record(root, job["board"]), {"schema": 1, "label": job["label"], "folder": job["folder"], "year": job["year"], "images": job["hashes"]})
    return places


def _slashes(path):
    return os.path.abspath(path).replace("\\", "/")
