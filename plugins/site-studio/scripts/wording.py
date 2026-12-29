#!/usr/bin/env python3
"""wording.py -- wording suggestions on page text that is new (dev 1269). Python 3.9, standard library only.

    wording.py [--since COMMIT] [--repo R]

Reads every Markdown and HTML page source under `content/` and `site/src/` that differs from COMMIT (default HEAD: what is not committed
yet), and lists wording to look at: dashes and semicolons, exclamation points, worn-out words, and for the resume source, bullets with no
number or an "I". Only what is new is named: a suggestion the earlier text already held is left out, a moved page included.

SUGGESTIONS ONLY. It changes no file, no check and no publish read it, and it exits 0 however many it lists. `BRAND.md` and the person win.
Exit 2 with one line when git or a page could not be read: then nothing was checked, and it says so. The lists are English; a page in
another script is named as NOT CHECKED.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import platform_check  # noqa: E402
from wordnotes import newtext, notes  # noqa: E402

SHOWN = 30


def resume_source(repo):
    """The resume source as `site/site.json` names it; the default when it names none or cannot be read."""
    try:
        with open(os.path.join(repo, "site", "site.json"), encoding="utf-8") as h:
            path = json.load(h)["resume"]["path"]
        return path if isinstance(path, str) else "content/resume/resume.md"
    except (OSError, ValueError, KeyError, TypeError):
        return "content/resume/resume.md"


def main(argv=None):
    rc = platform_check.windows_refusal_rc("wording.py")
    if rc is not None:
        return rc
    ap = argparse.ArgumentParser(prog="wording.py", description="Wording suggestions on page text that is new. Changes nothing.")
    ap.add_argument("--since", default="HEAD", help="the commit before the new text was written (default: HEAD)")
    ap.add_argument("--repo", default=".", help="the site's dev repo (default: here)")
    args = ap.parse_args(argv)
    try:
        pages = newtext.changed(args.repo, args.since)
    except newtext.NotRead as e:
        print("wording: NOT CHECKED: %s" % e)
        return 2
    resume, lines, skipped = resume_source(args.repo), [], []
    for path, new, old in pages:
        if notes.other_script(new, path):
            skipped.append(path)
            continue
        is_resume = path == resume
        before = [f for p, text in old for f in notes.suggestions(text, p, is_resume)]
        lines += ["%s:%d  %s" % (path, f[0], notes.say(f)) for f in notes.fresh(notes.suggestions(new, path, is_resume), before)]
    for line in lines[:SHOWN]:
        print(line)
    if len(lines) > SHOWN:
        print("... and %d more" % (len(lines) - SHOWN))
    for path in skipped:
        print("%s  NOT CHECKED: the lists are English" % path)
    print("wording: %d suggestion(s) on the new text of %d page(s). Suggestions only: BRAND.md and the person decide." % (len(lines), len(pages) - len(skipped)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
