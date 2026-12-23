#!/usr/bin/env python3
"""recruiter_batch.py: record the month's recruiter batch, after it was drafted (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.4 and 4.2; RB1, dev 1143 decision 4).

    recruiter_batch.py [--drafted ID,ID] [--now] [--today D]

The batch is DECIDED by `cadence.py recruiter-batch` (read-only: who is past the gap, and whether this month's batch is due, done or missed), DRAFTED by `dispatch_packet.py
--drafts` (one `outreach-drafter` dispatch for the month's recruiters) and RECORDED here: one `recruiter-batch` journal event naming the channels that were drafted. The
event is what makes the batch once a month, whatever the message cadence, and what stops the missed-week line from printing for a batch that ran.

  --drafted ID,ID   the recruiter channel ids the drafter drafted (every one must be in this month's batch)
  --now             the batch was asked for outside its week (`dispatch_packet.py --drafts --now`); the event says `late`
  (no --drafted)    records an EMPTY batch, allowed only when nobody was past the gap: otherwise the month would read as missed

It refuses, writing nothing, when a month already holds its event, when the batch is not due, when an id is not in the batch, when the batch lists recruiters and none was
drafted (the month stays due, and the next run says so), and on a profile without the 0.97.0 pin. The decision is made again under the profile lock, so two runs cannot both
write a month's event. EXIT 0 written · 1 refused · 3 NOT CHECKED (a store or the config cannot be read).

This is its own script, not a verb of `cadence.py`, because `cadence.py` cannot import the journal writer without joining the largest import cycle (G6). Python 3.9+,
standard library only."""

import argparse
import datetime
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root as _profile_root
from reach import follow_stop
from recording import recruiter_event
from scheduling import recruiters

ROOT = _profile_root()


def _lock(*argv):
    """`runlock.py`, the way `cadence.py` calls it (a subprocess): True when it exited 0."""
    return subprocess.run([sys.executable, "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "runlock.py")] + list(argv),
                          capture_output=True, text=True, encoding="utf-8").returncode == 0


def record(drafted, today, now):
    """Write the month's event for `drafted` (a list of channel ids). Returns the exit code, after printing one line."""
    if not _lock("--take", "recruiter_batch.py", "--wait", "10"):
        print("REFUSED: could not take the write lock. Nothing was written.")
        return 1
    try:
        d = recruiters.decision_for(ROOT, today, follow_stop.ordinary, now=now)
        why = recruiters.record_refusal(d, drafted)
        if why:
            print(why)
            return 1
        row = recruiter_event.record(ROOT, recruiter_event.event_row(d, drafted, datetime.datetime.now().replace(microsecond=0).isoformat()))
    except recruiter_event.JournalError as e:           # a ValueError too: asked first
        print("REFUSED: %s" % e)
        return 1
    except ValueError as e:
        print("NOT CHECKED: the recruiter batch (%s). Nothing was written." % e)
        return 3
    finally:
        _lock("--release")
    print("OK: recruiter-batch event for %s: %d drafted%s" % (row["month"], len(drafted), " (late: outside its week)" if row["late"] else ""))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Record the month's recruiter batch once it was drafted.")
    ap.add_argument("--drafted", metavar="ID,ID", help="the recruiter channel ids that were drafted (none: record an empty batch)")
    ap.add_argument("--now", action="store_true", help="the batch ran outside its week")
    ap.add_argument("--today", type=datetime.date.fromisoformat, metavar="YYYY-MM-DD")
    args = ap.parse_args(argv)
    drafted = [i.strip() for i in (args.drafted or "").split(",") if i.strip()]
    return record(drafted, args.today or datetime.date.today(), args.now)


if __name__ == "__main__":
    sys.exit(main())
