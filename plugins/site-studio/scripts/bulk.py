#!/usr/bin/env python3
"""bulk.py -- many pieces at once, from a folder or a downloaded export (0.12.0, dev #910 kind 1; design-site-studio-details-import-windows
section 4.1, I1). Python 3.9, standard library only. NO browser is started to read or plan anything.

    python3 bulk.py propose DIR [--portfolio P] [--json]
    python3 bulk.py add DIR --row N --portfolio P --slug S [--title T] [--set KEY=VALUE ...] [--repo R]

PROPOSE is READ-ONLY and is a pure function of the folder's listing: it keeps no state between turns, so the same folder prints the same
numbered rows every time. A row is:
  * one piece per SUB-FOLDER of DIR (the pictures directly in it are the piece's pictures; a PDF in it is a download of the piece);
  * LOOSE files in DIR grouped by their shared stem prefix (`harbor-01.jpg`, `harbor-02.jpg` are the group `harbor`; digits, spaces and
    `-_.()` at the end of a name do not count). A PDF whose prefix is a group's (`harbor.pdf`) is that piece's download, else its own piece;
  * a `:::gallery` is suggested when a row holds more than three pictures (it needs a site at schema 3; below that the pictures are
    plain image lines, and the run says so).
A name that LOOKS like a person's (two or three capitalised words) is flagged for privacy-guard, never refused and never guessed at. A file
is NOT TAKEN, with the reason, when it is a link that leaves the folder, over 50 MiB (a site's own limit for a file it hosts), not an
image or PDF by its bytes, a HEIC or TIFF where there is no converter (a Mac has `sips`), or named like a size copy (`-<width>w`): the
same refusals `images.import_media` makes. Hidden files and system litter are ignored and counted. A folder inside a piece's folder is
not read (one level only) and is named.

ADD writes ONE row, `content/<portfolio>/<slug>/`, through the same import path the add-work skill uses (`imaging/importer.import_media`:
metadata stripped, location included; HEIC and TIFF converted on a Mac). It asks no question itself: the add-work skill confirms each
row with the person first. It writes the piece's pictures to `media/`, a copy of each original to `originals/` (git ignores it),
a PDF to `media/` and a link to it, and an `index.md` holding only `title` (the row's, or --title), `cover` (the first picture), each
`--set KEY=VALUE` the person gave, and the pictures: NO alt text, no caption and no date is written for the person, because none was given
(the skill asks for each). A key the portfolio REQUIRES or groups by (site.json `work`, or its page.md) must be given with --set:
without it the run refuses before writing, since the build would refuse the piece. Nothing is
left behind when any file fails: the piece is staged outside the repo and moved in only when every file was imported. An image that needs
the resize step (over 2000 px, rotated, or over the size budget) starts Chrome through resize.py for that image only; where Chrome
cannot start (Windows, in 0.12.0) that row is refused with the browser line and nothing is written. The work is in
bulking/folder.py; this file is the command line, and runs resize.py (a separate process) for the one picture that needs Chrome.

Exit: 0 done; 1 refused (the reason is printed, with what to do); 2 usage.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _windows  # noqa: E402
import platform_check  # noqa: E402
from bulking.folder import BulkError, ChromeUnavailable, DEFAULT_PORTFOLIO, add, clean_front, propose, render  # noqa: E402
from imaging import errors  # noqa: E402

RESIZE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resize.py")


def chrome_import(src, dest):
    """Import ONE picture that needs the resize step by running `resize.py import SRC DEST` (Chrome, one launch). Returns an object with .path and
    .notes; raises ChromeUnavailable when it cannot (Windows in 0.12.0, no Chrome, a refusal)."""
    if _windows.is_windows():
        raise ChromeUnavailable("%s needs the resize step, which needs Chrome, and Chrome does not start from here yet" % os.path.basename(src))
    done = subprocess.run([sys.executable, RESIZE, "import", src, dest], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    out = done.stdout.strip()
    got = re.match(r"imported (.*) \(\d+x\d+ ", out)
    if done.returncode != 0 or not got:
        raise ChromeUnavailable(out.splitlines()[0] if out else "the resize step did not run; run setup to find Chrome, then try again")
    return types.SimpleNamespace(path=got.group(1), notes=[])


def build_parser():
    ap = argparse.ArgumentParser(prog="bulk.py", allow_abbrev=False, description="Propose pieces from a folder, and add one proposal.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("propose", allow_abbrev=False, help="list the proposed pieces; writes nothing")
    p.add_argument("dir")
    p.add_argument("--portfolio", default=DEFAULT_PORTFOLIO, help="the portfolio proposed for each row (default: %s)" % DEFAULT_PORTFOLIO)
    p.add_argument("--json", action="store_true", help="print the proposals as JSON")
    a = sub.add_parser("add", allow_abbrev=False, help="write one proposed piece into the site")
    a.add_argument("dir")
    a.add_argument("--row", type=int, required=True, help="the row number propose printed")
    a.add_argument("--portfolio", required=True, help="the portfolio folder under content/")
    a.add_argument("--slug", required=True, help="the piece's folder name: lower-case letters, digits and hyphens")
    a.add_argument("--title", help="the piece's title (default: the row's proposed title)")
    a.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                   help="a front-matter key the person gave, such as year=2025; every key the portfolio requires must be given this way (repeat it)")
    a.add_argument("--repo", default=".", help="the dev repo (default: the current directory)")
    return ap


def main(argv=None):
    rc = platform_check.windows_refusal_rc("bulk.py")
    if rc is not None:
        return rc
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.cmd is None:
        ap.error("say what to do: bulk.py propose DIR, or bulk.py add DIR --row N --portfolio P --slug S")
    try:
        if args.cmd == "propose":
            result = propose(args.dir, args.portfolio)
            if args.json:
                print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
            else:
                print("\n".join(render(args.dir, result)))
            return 0 if result["rows"] else 1
        add(args.dir, args.row, args.portfolio, args.slug, args.title, os.path.abspath(args.repo), front=clean_front(args.set), chrome=chrome_import)
    except ChromeUnavailable as e:
        if _windows.is_windows():
            line = _windows.refusal_line("importing a picture that needs the resize step (bulk.py add)", "browser")
            _windows.mark_refused()
            print(line, file=sys.stderr)
        else:
            print("bulk refused: %s" % e)
        return 1
    except (BulkError, errors.ImageError, OSError) as e:
        print("bulk refused: %s" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
