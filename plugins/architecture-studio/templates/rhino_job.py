#! python3
# Runs inside Rhino 8, in its own Python. The folder below is this job's and is written in when the job is made.
# It reads the open model and writes only into this job's folder. It never saves, changes or closes the model.
import json
import os
import time
import traceback

import clr
import Rhino
import System

HERE = "@JOB_FOLDER@"
FLAT = 0.01


def read_job():
    with open(os.path.join(HERE, "job.json"), encoding="utf-8") as h:
        return json.load(h)


def swap(source, target):
    """os.replace, tried again for the moment OneDrive or a virus scanner holds the file."""
    for left in range(19, -1, -1):
        try:
            return os.replace(source, target)
        except PermissionError:
            if not left:
                raise
            time.sleep(0.25)


def answer(job, got):
    got.update(schema=1, job_id=job["job_id"], script_version=job["plugin_version"], complete=True)
    path = os.path.join(HERE, "result.json")
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(got, h)
    swap(path + ".tmp", path)


def spot(p, scale=1.0):
    return [p.X * scale, p.Y * scale, p.Z * scale]


def visible(doc):
    """The objects a person can see or has locked. Hidden ones are counted, not read."""
    want = Rhino.DocObjects.ObjectEnumeratorSettings()
    want.LockedObjects = True
    want.HiddenObjects = True
    seen, hidden = [], 0
    for o in doc.Objects.GetObjectList(want):
        if o.Attributes.Space == Rhino.DocObjects.ActiveSpace.PageSpace:
            continue  # it is on a layout sheet, not in the model
        if o.Visible and doc.Layers[o.Attributes.LayerIndex].IsVisible:
            seen.append(o)
        else:
            hidden += 1
    return seen, hidden


def part_of(curve, scale):
    """One simple piece as the rules read it, or None."""
    if curve.IsLinear(FLAT / scale):
        return [{"line": [spot(curve.PointAtStart, scale), spot(curve.PointAtEnd, scale)]}]
    ok, polyline = curve.TryGetPolyline()
    if ok:
        got = [spot(p, scale) for p in polyline]
        return [{"line": [a, b]} for a, b in zip(got, got[1:])]
    ok, circle = curve.TryGetCircle(FLAT / scale)
    if ok and curve.IsClosed:
        return [{"circle": [spot(circle.Center, scale), circle.Radius * scale]}]
    ok, arc = curve.TryGetArc(FLAT / scale)
    if ok:
        return [{"arc": [spot(arc.Center, scale), arc.Radius * scale, spot(arc.StartPoint, scale), spot(arc.MidPoint, scale),
                         spot(arc.EndPoint, scale)]}]
    return None


def parts_of(curve, scale):
    got = part_of(curve, scale)
    if got is not None:
        return got
    out = []
    pieces = curve.DuplicateSegments()
    for piece in pieces if pieces and len(pieces) > 1 else []:
        one = part_of(piece, scale)
        if one is None:
            return None
        out += one
    return out or None


def lines(doc, job):
    """Every line, arc, circle and polyline with its layer and where its color comes from; the rest counted by kind."""
    if str(doc.ModelUnitSystem) == "None":  # UnitSystem has no attribute of that name in Python: MEASURED
        return {"status": "refused", "why": "this model has no units. Set them in Rhino (type Units), then run this again."}
    scale = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Millimeters)
    seen, hidden = visible(doc)
    objects, other = [], {}
    for o in seen:
        parts = parts_of(o.Geometry, scale) if isinstance(o.Geometry, Rhino.Geometry.Curve) else None
        if parts is None:
            kind = str(o.ObjectType)
            other[kind] = other.get(kind, 0) + 1
            continue
        objects.append({"id": str(o.Id), "layer": doc.Layers[o.Attributes.LayerIndex].FullPath, "parts": parts,
                        "by_layer": o.Attributes.ColorSource == Rhino.DocObjects.ObjectColorSource.ColorFromLayer})
    path = os.path.join(job["staging"], "lines.json")
    with open(path, "w", encoding="utf-8") as h:
        json.dump({"objects": objects, "other": other, "hidden": hidden}, h)
    return {"status": "ok"}


def names(doc, job):
    pages = [v.PageName for v in doc.Views.GetPageViews()]
    layers = [x.FullPath for x in doc.Layers if not x.IsDeleted]
    views = [{"name": v.Name, "parallel": bool(v.Viewport.IsParallelProjection)} for v in doc.NamedViews]
    return {"status": "ok", "views": views, "layouts": pages, "layers": layers, "units": str(doc.ModelUnitSystem)}


def settings_for(doc, item):
    """What to capture: a layout at its own size, or a named view on a sheet at a scale, in the window that is open."""
    if item["kind"] == "layout":
        page = [v for v in doc.Views.GetPageViews() if v.PageName == item["name"]][0]
        return Rhino.Display.ViewCaptureSettings(page, float(item["dpi"]))
    view = [v for v in doc.Views.GetViewList(True, False)][0]
    wide, high = item["paper_mm"]
    size = System.Drawing.Size(int(round(wide / 25.4 * item["dpi"])), int(round(high / 25.4 * item["dpi"])))
    got = Rhino.Display.ViewCaptureSettings(view, size, float(item["dpi"]))
    if item.get("scale"):
        got.SetModelScaleToValue(1.0 / float(item["scale"]))  # 1:50 is 50 here: MEASURED, 0.5 drew at 2:1
    return got


def bitmap(want):
    """The image of these settings. Rhino's Python mixes up the two calls of this name (RH-85062), so on its TypeError the right one is named."""
    kind = Rhino.Display.ViewCapture
    try:
        return kind.CaptureToBitmap(want)
    except TypeError:
        takes = System.Array[System.Type]([clr.GetClrType(Rhino.Display.ViewCaptureSettings)])
        return clr.GetClrType(kind).GetMethod("CaptureToBitmap", takes).Invoke(None, System.Array[System.Object]([want]))


def capture(doc, job, item):
    path = os.path.join(job["staging"], item["id"] + "." + item["format"])
    port = None
    try:
        if item["kind"] == "view":
            port = [v for v in doc.Views.GetViewList(True, False)][0].ActiveViewport
            port.PushViewProjection()
            if not doc.NamedViews.Restore(doc.NamedViews.FindByName(item["name"]), port):
                raise ValueError("the view could not be shown")
        want = settings_for(doc, item)
        if item["format"] == "pdf":
            pdf = Rhino.FileIO.FilePdf.Create()
            pdf.AddPage(want)
            pdf.Write(path)
        else:
            bitmap(want).Save(path, System.Drawing.Imaging.ImageFormat.Png)
    finally:
        if port is not None:
            port.PopViewProjection()
            doc.Views.Redraw()
    return os.path.basename(path)


def views(doc, job):
    rows = []
    for item in job["items"]:
        try:
            name = capture(doc, job, item)
            rows.append({"id": item["id"], "status": "ok", "file": name, "bytes": os.path.getsize(os.path.join(job["staging"], name))})
        except Exception as e:
            rows.append({"id": item["id"], "status": "failed", "error": str(e) if type(e) is ValueError else type(e).__name__,
                         "detail": str(e)[:300]})
    return {"status": "ok" if all(r["status"] == "ok" for r in rows) else "partial", "items": rows}


def copy(doc, job):
    """A new model file from copied geometry, without the objects the check named."""
    out = Rhino.FileIO.File3dm()
    out.Settings.ModelUnitSystem = doc.ModelUnitSystem
    leave, layers, taken, kept, unable, refused, gone = set(job["leave_out"]), {}, set(), 0, 0, 0, 0
    for o in visible(doc)[0]:
        if str(o.Id) in leave:
            gone += 1
            continue
        if isinstance(o.Geometry, Rhino.Geometry.InstanceReferenceGeometry):
            unable += 1
            continue
        old = doc.Layers[o.Attributes.LayerIndex]
        if old.Index not in layers:
            name = old.Name if old.Name not in taken else old.FullPath.replace("::", " - ")
            taken.add(name)
            layers[old.Index] = out.AllLayers.AddLayer(name, old.Color)
        attributes = o.Attributes.Duplicate()
        attributes.LayerIndex = layers[old.Index]
        try:
            out.Objects.Add(o.Geometry.Duplicate(), attributes)
        except System.NotSupportedException:
            refused += 1
            continue
        kept += 1
    if gone != len(leave):
        return {"status": "refused", "why": "the model changed after the check, so no copy was written. Run the check again."}
    name = job["items"][0]["id"] + ".3dm"
    path = os.path.join(job["staging"], name)
    if not out.Write(path, 8):
        return {"status": "failed", "items": []}
    return {"status": "ok", "kept": kept, "not_copied": unable, "refused": refused,
            "items": [{"id": job["items"][0]["id"], "status": "ok", "file": name, "bytes": os.path.getsize(path)}]}


def same_model(doc, target):
    return (doc.Path or "") == target["path"] and (doc.Name or "") == target["title"]


def work(job):
    doc = Rhino.RhinoDoc.ActiveDoc
    before = bool(doc.Modified)
    if time.time() > job["expires"]:
        got = {"status": "refused", "why": "this job is too old to run. Run it again."}
    elif job["job"] != "names" and not same_model(doc, job["target"]):
        got = {"status": "refused", "why": "another model is open in that Rhino window now. Open the right one, then start again."}
    else:
        got = {"names": names, "lines": lines, "views": views, "copy": copy}[job["job"]](doc, job)
    got.update(app_version=str(Rhino.RhinoApp.Version), modified_before=before, modified_after=bool(doc.Modified),
               target={"path": doc.Path or "", "title": doc.Name or ""})
    return got


def main():
    job = read_job()
    if os.path.exists(os.path.join(HERE, "result.json")):
        return
    try:
        got = work(job)
    except Exception as e:
        where = " > ".join("%s %d" % (f.name, f.lineno) for f in traceback.extract_tb(e.__traceback__)[:8])
        got = {"status": "failed", "error": type(e).__name__ + ": " + str(e), "detail": "%s: %s: %s" % (where, type(e).__name__, str(e)[:400])}
    answer(job, got)


main()
