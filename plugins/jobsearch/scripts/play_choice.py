#!/usr/bin/env python3
"""play_choice.py: the plan is chosen for the person (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.10; dev 1143).

A pursued role gets its approach from what is known about it, with no question to the person. `pursuits/choose_play.py` holds the closed decision table; this
entry point gathers the facts (each token through `plays.evaluate`, against the shipped `referral-first` pattern, 15.11 row 1.8) and `recording/play_choice_write.py`
writes. The person never chooses, adopts or confirms an approach, and an approach changes only when the person says so in a chat session (`--set`).

Usage:
    python3 play_choice.py --apply [--opp ID] [--today D] [--already-locked] [--json]   choose for every pursued role whose plan names no play (one role with --opp)
    python3 play_choice.py --set OPP PATTERN|manual --attended [--today D]               the person's word, run by the chat session; never by a scheduled run
    python3 play_choice.py --json [--opp ID]                                              read-only: what --apply would choose

`--apply` runs on the pursue decision (`record.py decide <role> pursue`, as a child) and at every daily run, under the run lock, before `plays.py --all`. It writes only for a
role that is pursued, live, not folded, and whose governing plan has `play_id` null: a role already on a play is never chosen for again, so a new fact never re-chooses and
the person's own word is never overwritten. `--set` is refused without `--attended` (PARTIAL: the flag is the caller's claim, as for `presence-*`; `by: person` records that a
session declared the person present, never who typed). `--today` is TEST-ONLY.

Exit 0: done or nothing to do. 1: a refusal, or a profile that cannot be read (NOT CHECKED). 2: usage.

Python 3.9+. Standard library only."""

import argparse
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root                                              # noqa: E402
from choosing.run import run                                                # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="choose for every pursued role whose plan names no play")
    ap.add_argument("--opp", metavar="ID", help="with --apply or --json: one role only")
    ap.add_argument("--set", nargs=2, metavar=("OPP", "VALUE"), help="the person's word: put one role on a shipped pattern or manual")
    ap.add_argument("--attended", action="store_true", help="--set: the chat session declares the person is present (PARTIAL: the caller's claim)")
    ap.add_argument("--json", dest="json_out", action="store_true")
    ap.add_argument("--today", default=None, help="TEST-ONLY: the date as YYYY-MM-DD; omitted, it is today. Never pass it in a real run.")
    ap.add_argument("--already-locked", action="store_true", help="the calling run holds the run lock")
    args = ap.parse_args(argv)
    if not (args.apply or args.set or args.json_out):
        ap.print_help()
        return 2
    return run(profile_root(), args, args.today or datetime.date.today().isoformat())


if __name__ == "__main__":
    sys.exit(main())
