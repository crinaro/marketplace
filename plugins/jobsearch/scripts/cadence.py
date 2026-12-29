#!/usr/bin/env python3
"""How often the search looks, and what a run may do: the two cadences (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.1 to 3.4; replaces the posture script).

Postures are gone. A profile carries a MESSAGE cadence (how often mail and LinkedIn messages are checked: one routine, one cron) and a per-board
SCHEDULE (every weekday, weekly on one day, Tuesday and Friday, or off). Reading messages from people and drafting replies is on in every setting.

    cadence.py                                       show both cadences, the board schedule and the recruiter batch settings
    cadence.py --cron                                the cron the routine implies (one routine: the daily run)
    cadence.py runs [on-demand|scheduled] [--dry-run]  run only when asked, or on a schedule (0.105.0); with no word, say which it is
    cadence.py --may board|linkedin|linkedin-messages [--attended|--scheduled] [--run ID] [--today D]
                                                     exit 0 yes, 1 no, 3 unreadable (the posture script's `--may` contract); an attended run lifts the schedule;
                                                     `--scheduled` (the run's `TRIGGER=scheduled` marker) is accepted and changes no answer
    cadence.py messages [--days every-weekday|every-day] [--hours 8,15] [--linkedin on|off] [--dry-run]
    cadence.py schedule <board> every-weekday|weekly|tue-fri|off [--on mon..fri] [--split on|off] [--dry-run]
    cadence.py schedule --list                       every board with its schedule, last reached poll and next slot; what is NOT SCHEDULED
    cadence.py weekly-task                           was "turn the retired weekly task off?" answered on this machine? (read-only)
    cadence.py drift --now <ISO time> [--scheduled] [--run ID]   one CADENCE DRIFT line, or nothing; always exit 0
    cadence.py recruiter-batch [--today D] [--json] [--now]      who the month's recruiter batch is (read-only; `dispatch_packet.py --drafts` drafts it, `recruiter_batch.py` records it)

The setters validate (`scheduling/_cadence_cfg.problems`, the validator `validate_data.py` runs), take the profile lock for milliseconds and write
`config.json` atomically. Only `/jobsearch:setup-routines` in the Code tab applies the cron; a setter says so. Python 3.9+, standard library only."""

import argparse
import datetime
import _dates
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _atomic
import _machine
from _localzone import local_zone as _local_zone
from _root import profile_root as _profile_root
from reach import follow_stop
from scheduling import _cadence_cfg as cfgmod, drift, recruiters, run_mode, slots, task_check

ROOT = _profile_root()
LAUNCHER = "~/.claude/jobsearch/run"
EFFECT = "takes effect when /jobsearch:setup-routines applies it in the Code tab"
RUNS_EFFECT = {"on-demand": "nothing expects a schedule now. This does not switch a scheduled task off: /jobsearch:cadence does that in the Code tab, with your yes. "
                            "Your message hours and board days are kept.\n   If another computer shares this profile, update jobsearch there too: "
                            "an older version reports this setting as an error until it is updated.",
               "scheduled": "your stored hours and board days apply again; /jobsearch:setup-routines in the Code tab creates or resumes the scheduled task"}
LINKEDIN_OFF_LINE = ("LINKEDIN MESSAGES NOT READ: off-by-setting (kept from your 0.96 setting) · cadence.py messages --linkedin on turns it on")


def _config():
    try:
        with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise ValueError("cannot read config.json (%s)" % e)


def _today(args):
    return args.today or datetime.date.today()


def _recs():
    return recruiters.read_rows(ROOT, "runs")


def _lock(*argv):
    """`runlock.py`, the way `recording/store_files` calls it (a subprocess): True when it exited 0."""
    return subprocess.run([sys.executable, "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "runlock.py")] + list(argv),
                          capture_output=True, text=True, encoding="utf-8").returncode == 0


def _channels():
    return recruiters.read_rows(ROOT, "channels")


def _change(args, mutate):
    """The setters' one sequence: plan on a copy, refuse loudly, and unless --dry-run take the lock, re-plan inside it and write atomically."""
    try:
        new, note = mutate(_config())
    except ValueError as e:
        print("REFUSED: nothing changed: %s" % e)
        return 1
    if args.dry_run:
        print("--dry-run: nothing written. Would set %s" % note)
        return 0
    if not _lock("--take", "cadence.py", "--wait", "10"):
        print("REFUSED: could not take the write lock")
        return 1
    try:
        new, note = mutate(_config())
        _atomic.write_json(os.path.join(ROOT, "config.json"), new)
    except (ValueError, OSError) as e:
        print("REFUSED: nothing changed: %s" % e)
        return 1
    finally:
        _lock("--release")
    print("OK: %s" % note)
    return 0


def _cmd_schedule(args):
    today = _today(args)
    if args.list:
        try:
            for line in slots.list_lines(_config(), _channels(), _recs(), today):
                print(line)
        except ValueError as e:
            print("NOT CHECKED: the schedule cannot be read (%s)" % e)
            return 3
        return 0
    if not args.board or not args.every:
        print("usage: cadence.py schedule <board> every-weekday|weekly|tue-fri|off [--on mon..fri] [--split on|off] [--dry-run]   |   schedule --list")
        return 1
    split = None if args.split is None else args.split == "on"

    def mutate(cfg):
        new, e = cfgmod.set_schedule(cfg, cfgmod.board_keys(_channels()), args.board, args.every, args.on, split)
        extra = " (--on defaulted to mon)" if args.every == "weekly" and args.on is None else ""
        return new, "cadence.boards.%s = %s%s" % (args.board, json.dumps(e), extra)
    return _change(args, mutate)


def _cmd_messages(args):
    hours = None
    if args.hours is not None:
        try:
            hours = [int(h) for h in args.hours.split(",") if h.strip()]
        except ValueError:
            print("REFUSED: nothing changed: --hours is a comma-separated list of whole hours, e.g. 8,15")
            return 1

    def mutate(cfg):
        new, m = cfgmod.set_messages(cfg, args.days, hours, args.linkedin)
        return new, "cadence.messages = %s\n   cron: %s\n   %s" % (json.dumps(m), drift.message_cron(m), EFFECT)
    return _change(args, mutate)


def _cmd_cron(args):
    try:
        m = cfgmod.messages(_config())
    except ValueError as e:
        print("NOT CHECKED: %s" % e)
        return 3
    print(drift.message_cron(m))
    return 0


def _mode_line(cfg):
    """`RUNS on demand` / `RUNS on a schedule`, as this install runs. `ValueError` when the setting cannot be read."""
    if run_mode.here(cfg) == run_mode.SCHEDULED:
        return "RUNS      on a schedule"
    return "RUNS      on demand: only when you ask (%s)" % run_mode.COMMAND


def _cmd_runs(args):
    if not args.mode:
        try:
            print(_mode_line(_config()))
        except ValueError as e:
            print("NOT CHECKED: %s" % e)
            return 3
        return 0

    def mutate(cfg):
        return run_mode.set_runs(cfg, args.mode), "cadence.runs = %s\n   %s" % (args.mode, RUNS_EFFECT[args.mode])
    return _change(args, mutate)


def _cmd_weekly_task(args):
    print("\n".join(task_check.weekly_lines(recruiters.read_rows(ROOT, "asks"), _machine.machine_id(ROOT, create=True), _today(args).isoformat())))
    return 0


def _cmd_may(args):
    today, what = _today(args), args.may
    try:
        cfg = _config()
        if what == "linkedin-messages":
            on = cfgmod.messages(cfg)["linkedin"] == "on"
            print("OK: LinkedIn messages are read" if on or args.attended else LINKEDIN_OFF_LINE)
            return 0 if on or args.attended else 1
        recs = _recs()
    except ValueError as e:
        print("NOT CHECKED: %s -- refusing %r." % (e, what))
        return 3
    if what == "linkedin":
        state, line = slots.linkedin_due(cfg, recs, today)
        res, lines = [state if state != "yes" else "open"], [line]
    else:
        sched = slots.board_schedule(cfg, recs, today)
        res, lines = [k["state"] for k in sched.values()], [k["line"] for k in sched.values()]
    if args.attended:
        print("OK: attended run; the schedule limits unattended work only (%s)" % "; ".join(lines))
        return 0
    print("\n".join(lines))
    if {"journal", "unreadable"} & set(res):
        return 3
    return 0 if {"open"} & set(res) else 1


def _cmd_drift(args):
    try:
        m = cfgmod.messages(_config())
        now = _dates.fromiso(args.now)
        if now.tzinfo is not None:
            now = now.astimezone(_local_zone()).replace(tzinfo=None)
        starts = [_dates.fromiso(str(r["at"])[:19]) for r in recruiters.read_rows(ROOT, "runs")
                  if r.get("event") == "start" and r.get("run_id") != args.run and r.get("at")]
        line = drift.drift(m, now, args.scheduled, starts)
    except (ValueError, TypeError) as e:
        print("NOT CHECKED: cadence drift (%s)" % e)
        return 0
    if line:
        print(line)
    return 0


def _cmd_recruiters(args):
    try:
        d = recruiters.decision_for(ROOT, _today(args), follow_stop.ordinary, now=args.now)
    except ValueError as e:
        print("NOT CHECKED: the recruiter batch (%s)" % e)
        return 3
    if args.json:
        print(json.dumps(dict(d, batch=[[i, lab, None if last is None else last.isoformat(), n] for i, lab, last, n in d["batch"]])))
        return 0
    print(d["line"])
    for cid, label, last, days in d["batch"]:
        print("  %s (%s): %s" % (label, cid, "never contacted" if last is None else "last contact %s (%d days ago)" % (last.isoformat(), days)))
    if d["state"] == "batch":
        flag = " --now" if args.now else ""
        print("draft them with `dispatch_packet.py --drafts%s`, then record the month with `recruiter_batch.py%s --drafted <channel ids>`" % (flag, flag))
    return 0


def _show():
    try:
        cfg = _config()
        m, rec, mode = cfgmod.messages(cfg), cfgmod.recruiters(cfg), _mode_line(cfg)
    except ValueError as e:
        print("NOT CHECKED: %s" % e)
        return 3
    print(mode)
    print("MESSAGES  %s%s" % (drift.cadence_words(m), "" if m["linkedin"] == "on" else "; LinkedIn messages off on scheduled runs"))
    print("  cron    %s" % drift.message_cron(m))
    print("BOARDS    (cadence.py schedule --list for each board)")
    print("RECRUITER BATCH  week %d of the month, gap %d weeks" % (rec["batch_week"], rec["gap_weeks"]))
    print("\nCheck one:  %s cadence.py --may board" % LAUNCHER)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="The two cadences: how often messages are read, which boards are polled on which days.")
    ap.add_argument("--cron", action="store_true", help="print the cron the cadence implies")
    ap.add_argument("--may", choices=("board", "linkedin", "linkedin-messages"), help="exit 0 yes, 1 no, 3 unreadable")
    ap.add_argument("--attended", action="store_true", help="an explicitly attended run: lifts the schedule, never inferred")
    ap.add_argument("--scheduled", action="store_true", help="the run was started by the scheduler (the `TRIGGER=scheduled` marker); --may answers the same")
    ap.add_argument("--run", metavar="ID")
    ap.add_argument("--today", type=datetime.date.fromisoformat, metavar="YYYY-MM-DD")
    sub = ap.add_subparsers(dest="verb")
    m = sub.add_parser("messages")
    m.add_argument("--days", choices=cfgmod.MESSAGE_DAYS)
    m.add_argument("--hours", metavar="8,15")
    m.add_argument("--linkedin", choices=("on", "off"))
    s = sub.add_parser("schedule")
    s.add_argument("board", nargs="?")
    s.add_argument("every", nargs="?", choices=cfgmod.EVERY)
    s.add_argument("--on", choices=cfgmod.ON_DAYS)
    s.add_argument("--split", choices=("on", "off"))
    s.add_argument("--list", action="store_true")
    s.add_argument("--today", type=datetime.date.fromisoformat, metavar="YYYY-MM-DD")
    u = sub.add_parser("runs")
    u.add_argument("mode", nargs="?", choices=cfgmod.RUNS)
    for p in (m, s, u):
        p.add_argument("--dry-run", action="store_true")
    sub.add_parser("weekly-task")
    d = sub.add_parser("drift")
    d.add_argument("--now", required=True, metavar="ISO")
    d.add_argument("--scheduled", action="store_true")
    d.add_argument("--run")
    r = sub.add_parser("recruiter-batch")
    r.add_argument("--today", type=datetime.date.fromisoformat, metavar="YYYY-MM-DD")
    r.add_argument("--json", action="store_true")
    r.add_argument("--now", action="store_true", help="ask for the batch outside its week")
    args = ap.parse_args(argv)
    verbs = {"messages": _cmd_messages, "schedule": _cmd_schedule, "runs": _cmd_runs, "weekly-task": _cmd_weekly_task, "drift": _cmd_drift, "recruiter-batch": _cmd_recruiters}
    if args.verb:
        return verbs[args.verb](args)
    if args.cron:
        return _cmd_cron(args)
    if args.may:
        return _cmd_may(args)
    return _show()


if __name__ == "__main__":
    sys.exit(main())
