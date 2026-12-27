#!/usr/bin/env python3
"""problem.py -- print the problem report a draft makes, exactly as it would be filed, and file nothing (design-site-studio-opencode-versions
section 4, R2). Python 3.9, standard library only.

    problem.py --draft FILE [--repo R]

It reads the draft, git's names, this computer's user name and the text of the site in the current folder (or R), and refuses a report that
holds any of them (`reportcause/problemtext.py`: the four refusals). It calls no network. Its last line is the command that files exactly this
text, `adopt.py report --problem ... --file --digest D`, which the publish guard asks the person about. The printing is a script of its own so
that no guard reads it as a publish. `/site-studio:report` runs both.

Exit codes: 0 printed; 2 refused (the lines on stderr say what to change).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import platform_check  # noqa: E402
from adoption import problem_filing  # noqa: E402


def main(argv=None):
    rc = platform_check.windows_refusal_rc("problem.py")
    if rc is not None:
        return rc
    ap = argparse.ArgumentParser(prog="problem.py", allow_abbrev=False, description="Print a problem report as it would be filed. Files nothing.")
    ap.add_argument("--draft", required=True, metavar="FILE", help="the report: `title: ...`, then `## What happened` and, if they help, "
                                                                    "`## What I expected` and `## Command`")
    ap.add_argument("--repo", help="the site's folder, when it is not the current one")
    args = ap.parse_args(argv)
    return problem_filing.print_report(args.draft, args.repo or os.getcwd(), args.repo is not None)


if __name__ == "__main__":
    sys.exit(main())
