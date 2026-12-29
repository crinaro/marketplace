// Runs inside InDesign. The folder below is this job's and is written in when the job is made.
// It makes a new document, or changes a copy of a board this plugin made. It never touches another document that is open.
(function () {
  var HERE = "@JOB_FOLDER@";
  var oldLevel, oldUnit, oldRange, oldPage, doc = null;

  // A File path may be read as a web address, where % starts a code. Only then is it written as one.
  function at(path) { return File(path.indexOf("%") < 0 ? path : encodeURI(path)); }
  function text(path) {
    var f = at(path), got;
    f.encoding = "UTF-8";
    if (!f.open("r")) { throw new Error("job file"); }
    got = f.read(); f.close();
    return got;
  }
  // The job file is written by this plugin, on this computer, a moment earlier. ExtendScript has no JSON of its own.
  var job = eval("(" + text(HERE + "/job.json").replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029") + ")");

  function quoted(s) {
    return '"' + String(s).replace(/[\\"]/g, "\\$&").replace(/[\u0000-\u001f\u007f-\uffff]/g, function (c) {
      return "\\u" + ("0000" + c.charCodeAt(0).toString(16)).slice(-4);
    }) + '"';
  }
  function json(v) {
    var out = [], k;
    if (v === null || v === undefined) { return "null"; }
    if (typeof v === "string") { return quoted(v); }
    if (typeof v !== "object") { return String(v); }
    if (v instanceof Array) {
      for (k = 0; k < v.length; k++) { out.push(json(v[k])); }
      return "[" + out.join(",") + "]";
    }
    for (k in v) { if (v.hasOwnProperty(k)) { out.push(quoted(k) + ":" + json(v[k])); } }
    return "{" + out.join(",") + "}";
  }
  function answer(got) {
    var f = at(HERE + "/result.json.tmp");
    got.schema = 1; got.job_id = job.job_id; got.script_version = job.plugin_version; got.app_version = String(app.version); got.complete = true;
    f.encoding = "UTF-8"; f.lineFeed = "Unix";
    f.open("w"); f.write(json(got)); f.close();
    f.rename("result.json");
  }
  function refuse(why) { return { status: "refused", why: why, items: [] }; }

  function style(name, size) {
    var s = doc.paragraphStyles.itemByName(name);
    if (!s.isValid) { s = doc.paragraphStyles.add({ name: name }); }
    s.pointSize = size;
    return s;
  }
  function words(page, box, said, how) {
    var frame = page.textFrames.add({ geometricBounds: box });
    frame.contents = said;
    frame.parentStory.paragraphs.everyItem().appliedParagraphStyle = how;
  }
  function make() {
    var page, i, one, frame, title, caption, form = job.form;
    doc = app.documents.add(false);
    doc.documentPreferences.facingPages = false;
    doc.documentPreferences.pageWidth = form.page[0];
    doc.documentPreferences.pageHeight = form.page[1];
    page = doc.pages[0];
    page.marginPreferences.properties = { top: form.margin, bottom: form.margin, left: form.margin, right: form.margin };
    doc.insertLabel("architecture-studio", job.label);
    title = style("Board title", form.title_size);
    caption = style("Board caption", form.caption_size);
    words(page, form.title, job.title, title);
    for (i = 0; i < job.images.length; i++) {
      one = job.images[i];
      frame = page.rectangles.add({ geometricBounds: one.image, strokeWeight: 0 });
      frame.place(at(one.path));
      frame.fit(FitOptions.PROPORTIONALLY);
      frame.fit(FitOptions.CENTER_CONTENT);
      if (one.text) { words(page, one.caption, one.text, caption); }
    }
    doc.save(at(job.staging.replace(/\\/g, "/") + "/document.indd"));
    return null;
  }
  function open() {
    var i;
    for (i = 0; i < app.documents.length; i++) {
      if (app.documents[i].saved && app.documents[i].fullName.fsName === at(job.original).fsName) {
        return refuse("this board is open in InDesign. Save and close it there, then run this again.");
      }
    }
    doc = app.open(at(job.copy), false);
    if (doc.extractLabel("architecture-studio") !== job.label) {
      return refuse("that document is not the one this plugin made, so it was not changed.");
    }
    for (i = 0; i < doc.links.length; i++) {
      if (doc.links[i].status === LinkStatus.LINK_OUT_OF_DATE) { doc.links[i].update(); }
    }
    doc.save();
    return null;
  }
  function look() {
    var i, link, low = [], ppi, missing = [];
    for (i = 0; i < doc.links.length; i++) {
      link = doc.links[i];
      if (link.status === LinkStatus.LINK_MISSING || link.status === LinkStatus.LINK_INACCESSIBLE) { missing.push(link.name); continue; }
      try { ppi = link.parent.effectivePpi; } catch (e) { ppi = null; }
      if (ppi && Math.min(ppi[0], ppi[1]) < job.small) { low.push({ name: link.name, dots: Math.round(Math.min(ppi[0], ppi[1])) }); }
    }
    return { low: low, missing: missing };
  }
  function pdf(name, preset) {
    var use = app.pdfExportPresets.itemByName(preset);
    if (!use.isValid) { throw new Error("PDF preset " + preset); }
    doc.exportFile(ExportFormat.PDF_TYPE, at(job.staging.replace(/\\/g, "/") + "/" + name), false, use);
  }
  function row(id, name) {
    var f = at(job.staging.replace(/\\/g, "/") + "/" + name);
    return f.exists ? { id: id, status: "ok", file: name, bytes: f.length } : { id: id, status: "failed" };
  }
  function work() {
    var major = parseInt(String(app.version).split(".")[0], 10), stop, seen;
    if (new Date().getTime() / 1000 > job.expires) { return refuse("this job is too old to run. Run it again."); }
    if (major !== job.major) {
      return refuse("InDesign " + (major + 2005) + " answered, not " + job.year + ". Close it, open InDesign " + job.year + ", then run this again.");
    }
    if (job.job === "board-hello") { return { status: "ok", items: [] }; }
    stop = job.job === "board" ? make() : open();
    if (stop) { return stop; }
    seen = look();
    if (seen.missing.length) { return refuse("these images are missing: " + seen.missing.join(", ") + ". No PDF was made. Put them back, then run this again."); }
    app.pdfExportPreferences.pageRange = PageRange.ALL_PAGES;
    pdf("print.pdf", "[High Quality Print]");
    pdf("email.pdf", "[Smallest File Size]");
    doc.close(SaveOptions.NO); doc = null;
    return { status: "ok", low: seen.low, items: [row("document", "document.indd"), row("print", "print.pdf"), row("email", "email.pdf")] };
  }

  var got;
  if (at(HERE + "/result.json").exists) { return; }
  oldLevel = app.scriptPreferences.userInteractionLevel;
  oldUnit = app.scriptPreferences.measurementUnit;
  oldRange = app.pdfExportPreferences.pageRange;
  oldPage = app.pdfPlacePreferences.pageNumber;
  try {
    app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
    app.scriptPreferences.measurementUnit = MeasurementUnits.POINTS;
    app.pdfPlacePreferences.pageNumber = 1;
    got = work();
  } catch (e) { got = { status: "failed", error: String(e), items: [] }; }
  try { if (doc) { doc.close(SaveOptions.NO); } } catch (e2) { got.close_error = String(e2); }
  try { app.pdfExportPreferences.pageRange = oldRange; } catch (e3) { got.put_back_error = String(e3); }
  try { app.pdfPlacePreferences.pageNumber = oldPage; } catch (e4) { got.put_back_error = String(e4); }
  app.scriptPreferences.measurementUnit = oldUnit;
  app.scriptPreferences.userInteractionLevel = oldLevel;
  answer(got);
}());
