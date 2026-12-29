# Runs inside Revit, in Dynamo's Python. The folder below holds this graph; it is written in when the graph is made.
# It lists sheets and views, or exports them. It calls nothing that saves, deletes or changes the project.
import json
import os
import time

import clr

clr.AddReference("RevitServices")
clr.AddReference("RevitAPI")
import Autodesk.Revit.DB as DB
from RevitServices.Persistence import DocumentManager
from System.Collections.Generic import List

HERE = "@JOB_FOLDER@"
JOB, RESULT = os.path.join(HERE, "job.json"), os.path.join(HERE, "result.json")


def read(path):
    try:
        with open(path, encoding="utf-8") as h:
            return json.load(h)
    except (IOError, OSError, ValueError):
        return {}


def swap(source, target):
    """os.replace, tried again for the moment OneDrive or a virus scanner holds the file."""
    for left in range(19, -1, -1):
        try:
            return os.replace(source, target)
        except PermissionError:
            if not left:
                raise
            time.sleep(0.25)


def listing(doc):
    rows = []
    for s in DB.FilteredElementCollector(doc).OfClass(DB.ViewSheet):
        if not s.IsPlaceholder and not s.IsTemplate:
            rows.append({"id": str(s.UniqueId), "kind": "sheet", "number": str(s.SheetNumber), "name": str(s.Name)})
    for v in DB.FilteredElementCollector(doc).OfClass(DB.View):
        if not v.IsTemplate and v.CanBePrinted and not isinstance(v, DB.ViewSheet):
            rows.append({"id": str(v.UniqueId), "kind": "view", "number": str(v.ViewType), "name": str(v.Name)})
    return {"status": "ok", "listing": rows}


def export(doc, item, staging):
    """One export into a folder of its own, because Revit renames images: the file is the one thing in it."""
    place = os.path.join(staging, item["id"])
    os.makedirs(place)
    view = doc.GetElement(item["revit_id"])
    if view is None:
        raise ValueError("not in this project")
    one = List[DB.ElementId]()
    one.Add(view.Id)
    if item["format"] == "pdf":
        want = DB.PDFExportOptions()
        want.Combine = True
        want.FileName = item["id"]
        if not doc.Export(place, one, want):
            raise ValueError("Revit made no PDF")
    else:
        want = DB.ImageExportOptions()
        want.ExportRange = DB.ExportRange.SetOfViews
        want.SetViewsAndSheets(one)
        want.FilePath = os.path.join(place, item["id"])
        want.HLRandWFViewsFileType = DB.ImageFileType.PNG
        want.ShadowViewsFileType = DB.ImageFileType.PNG
        want.ZoomType = DB.ZoomFitType.FitToPage
        want.PixelSize = int(item["pixels"])
        doc.ExportImage(want)
    made = os.listdir(place)
    if len(made) != 1:
        raise ValueError("%d files" % len(made))
    name = item["id"] + "." + item["format"]
    swap(os.path.join(place, made[0]), os.path.join(staging, name))
    try:
        os.rmdir(place)
    except OSError:
        pass  # OneDrive can hold the empty folder (MEASURED); the file is already out of it
    return {"id": item["id"], "status": "ok", "file": name, "bytes": os.path.getsize(os.path.join(staging, name))}


def work(job, got):
    doc = DocumentManager.Instance.CurrentDBDocument
    got["app_version"] = str(doc.Application.VersionNumber) + " build " + str(doc.Application.VersionBuild)
    got["target"] = {"path": str(doc.CreationGUID), "title": str(doc.Title)}
    got["modified_before"] = bool(doc.IsModified)
    if job["job"] == "revit-list":
        got.update(listing(doc))
    elif job["target"]["path"] != got["target"]["path"]:
        got.update(status="refused", why="another project is open in Revit now. Open the right one, then start again.")
    else:
        rows = []
        for item in job["items"]:
            try:
                rows.append(export(doc, item, job["staging"]))
            except Exception as e:
                rows.append({"id": item["id"], "status": "failed", "error": str(e) if type(e) is ValueError else type(e).__name__,
                             "detail": str(e)[:300]})
        got.update(items=rows, status="ok" if all(r["status"] == "ok" for r in rows) else "partial")
    got["modified_after"] = bool(doc.IsModified)


def main():
    job = read(JOB)
    if not job:
        return "There is no job. Go back to the conversation."
    if read(RESULT).get("job_id") == job["job_id"]:
        return "This job is already done. Go back to the conversation."
    got = {"schema": 1, "job_id": job["job_id"], "script_version": job["plugin_version"]}
    if time.time() > job["expires"]:
        got.update(status="refused", why="this job is too old to run. Start again.")
    else:
        try:
            work(job, got)
        except Exception as e:
            got.update(status="failed", error=type(e).__name__ + ": " + str(e))
    got["complete"] = True
    with open(RESULT + ".tmp", "w", encoding="utf-8") as h:
        json.dump(got, h)
    swap(RESULT + ".tmp", RESULT)
    return "Done. Go back to the conversation." if got["status"] == "ok" else "It did not work. Go back to the conversation."


OUT = main()
