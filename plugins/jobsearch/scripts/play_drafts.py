#!/usr/bin/env python3
"""play_drafts.py: the next message of a pursued role's plan, drafted when its event happens (jobsearch 0.97.0 B7c2; design-jobsearch-0.97.0.md 15.2 to 15.5, 15.11; dev 1143).

The person never asks for a next message and never confirms one: a role whose plan has a message due gets it drafted into `outreach/drafts.md` by the daily run, and is told what
was drafted and why. This entry point only reads, and writes the one `play-draft` event of what was staged; `planning/` does the work.

Usage:
    python3 play_drafts.py --json [--owed ID,ID] [--cap N] [--only OPP:STEP] [--today D]   the sources the drafter is handed, the roles named instead, the states told
    python3 play_drafts.py --status [--json] [--today D]                                    one line per pursued role (`/jobsearch:status`); --json adds the commands, for the session only
    python3 play_drafts.py --record [--already-locked] [--today D]                          write the `play-draft` event of every staged entry, and the told-mark of every state
    python3 play_drafts.py --summary [--from T] [--to T] [--today D]                        the run summary's lines about plans (`run_summary.py` runs it as a child)

`--only OPP:STEP` is the hand-in (`/jobsearch:reply`): refused unless STEP is the role's computed next step. `--today` is TEST-ONLY.

Exit 0: done, or nothing to do. 1: a refusal. 2: a refused hand-in or usage. 3: the plan path could not be read (NOT CHECKED: replies and the recruiter batch still go).

Python 3.9+. Standard library only."""

import argparse
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root                                              # noqa: E402
from planning import cmds                                                    # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", dest="json_out", action="store_true")
    ap.add_argument("--status", action="store_true", help="one line per pursued role")
    ap.add_argument("--record", action="store_true", help="write the play-draft event of every staged entry")
    ap.add_argument("--summary", action="store_true", help="the run summary's lines about plans, for the window --from .. --to (what `run_summary.py` prints)")
    ap.add_argument("--from", dest="start_at", default="", help="--summary: the run's first instant (ISO)")
    ap.add_argument("--to", dest="as_of", default="9999", help="--summary: the run's last instant (ISO)")
    ap.add_argument("--owed", default="", help="--json: person ids owed a reply this run (their reply goes first)")
    ap.add_argument("--cap", type=int, default=10, help="--json: how many sources the dispatch has room for")
    ap.add_argument("--only", metavar="OPP:STEP", help="--json: the hand-in of one role's next step")
    ap.add_argument("--today", default=None, help="TEST-ONLY: the date as YYYY-MM-DD; omitted, it is today. Never pass it in a real run.")
    ap.add_argument("--already-locked", action="store_true", help="--record: the calling run holds the run lock")
    args = ap.parse_args(argv)
    args.owed = tuple(x for x in args.owed.split(",") if x)
    today = args.today or datetime.date.today().isoformat()
    if args.status:
        return cmds.cmd_status(profile_root(), args, today)
    if args.record:
        return cmds.cmd_record(profile_root(), args, today)
    if args.summary:
        return cmds.cmd_summary(profile_root(), args, today)
    if args.json_out:
        return cmds.cmd_json(profile_root(), args, today)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
