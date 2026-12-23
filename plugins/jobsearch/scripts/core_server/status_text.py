"""The text `status` returns (docs/design-jobsearch-harness-neutral.md section 3.2, B1; dev 1237).

Pure: it formats what it is given and reads nothing. Order, which is the order of how much a person must act:
  1  one header line (engine version, harness, profile)
  2  every NOT READY line, once each, from the start-up jobs, the live machine checks and `jobsearch-browser`'s file
  3  start-up jobs still running, or a failed write of `core_status.json`
  4  one line per job: state and detail (a `not_checked` job is named as not checked, with its reason)
  5  `jobsearch-browser`'s sites: signed in or not, and when it last worked
  6  what is waiting (today's `/jobsearch:status` text, from `panel.py --text --full`), or why it is not shown

The words `NOT READY` and `NOT CHECKED` appear only for what they mean: a line starting `NOT READY` is a thing the person must fix, and nothing quiet ever reads as ok.

Capability module: standard library only. Python 3.9+."""


def not_ready_lines(doc, live_lines, browser_lines):
    out = []
    for line in list(live_lines) + list(browser_lines):
        if line.startswith("NOT READY") and line not in out:
            out.append(line)
    for name in doc.get("jobs", {}):
        for line in doc["jobs"][name].get("lines") or []:
            if line.startswith("NOT READY") and line not in out:
                out.append(line)
    return out


def build(doc, live_lines, browser, panel, write_error=None):
    """`doc` is an `Outcomes.snapshot()`; `browser` is `(state, detail, lines, sites)`; `panel` is `(text | None, why)`."""
    out = ["jobsearch-core %s on %s; profile: %s" % (doc.get("engine_version"), doc.get("harness"), doc.get("profile") or "none bound here")]
    ready = not_ready_lines(doc, live_lines, browser[2])
    out += ready if ready else ["Nothing is NOT READY in what was checked."]
    if not doc.get("finished"):
        waiting = [n for n in ("stamp", "journal_fired", "migrate", "drift_guard", "connectors", "node", "gmail_multi", "windows") if n not in doc.get("jobs", {})]
        out.append("Start-up is still running (%s): this answer may grow." % (", ".join(waiting) or "the last job"))
    if write_error:
        out.append("NOT CHECKED: core_status.json could not be written (%s); the session-start notice will say so" % write_error)
    for name, job in doc.get("jobs", {}).items():
        out.append("  %-14s %-11s %s" % (name, job["state"].upper().replace("_", " "), job["detail"]))
    sites = browser[3]
    if sites:
        out.append("jobsearch-browser sites:")
        for site in sorted(sites):
            info = sites[site] if isinstance(sites[site], dict) else {}
            out.append("  %-18s %s; last good use %s" % (site, "signed in" if info.get("signed_in") else "NOT signed in", info.get("last_good_use") or "never"))
    else:
        out.append("jobsearch-browser: %s" % browser[1])
    out.append("")
    out.append("What is waiting:")
    out.append(panel[0] if panel[0] is not None else "NOT CHECKED: %s" % panel[1])
    return "\n".join(out)
