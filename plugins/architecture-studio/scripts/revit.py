#!/usr/bin/env python3
"""revit.py -- export sheets and views from the Revit project that is open, through Dynamo Player. Python 3.9, standard library only.

    revit.py list                 first: ask Revit for its sheets and views (the person presses Run)
    revit.py plan --from FILE     what an export would write; FILE is JSON: sheets (numbers), views (names), folder, format, pixels
    revit.py run --plan ID        second: hand over the export (the person presses Run)
    revit.py finish --job ID      after each press: take Revit's answer
    revit.py cancel --job ID      take back a job nobody pressed Run for

The project is only read. Exit codes: 0 done; 2 stopped, and the last line says what to do.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from desk import calling, command  # noqa: E402
from revitwork import presses  # noqa: E402


def ask(call):
    call.say(presses.ask(call.computer, call.root))


def plan(call):
    plan_id, shown = presses.plan(call.root, calling.request(call.args.request, presses.KEYS))
    call.plan("This would export:", shown, plan_id)


def run(call):
    call.say(presses.run(call.computer, call.root, call.args.plan))


def finish(call):
    places, got = presses.finish(call.computer, call.root, call.args.job)
    if "listing" in got:
        call.say("Project: %s" % got["target"]["title"])
        for row in sorted(got["listing"], key=lambda r: (r["kind"], r["number"], r["name"])):
            call.say("  %s  %s  %s" % (row["kind"], row["number"], row["name"]))
    call.done(places, got)


def cancel(call):
    presses.cancel(call.computer, call.root, call.args.job)
    call.say("Taken back. Revit will do nothing if Run is pressed now.")


VERBS = {"list": (ask, ()), "plan": (plan, ("request",)), "run": (run, ("plan",)), "finish": (finish, ("job",)),
         "cancel": (cancel, ("job",))}

if __name__ == "__main__":
    sys.exit(command.main("revit.py", __doc__, VERBS))
