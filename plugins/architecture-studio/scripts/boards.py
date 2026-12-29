#!/usr/bin/env python3
"""boards.py -- make a presentation board in InDesign from a folder of images, and update one it made. Python 3.9, standard library only.

    boards.py plan --from FILE           a new board; FILE is JSON: name, folder, sheet, layout, title, captions, order
    boards.py plan-update --from FILE    an update of a board this plugin made; FILE is JSON: name
    boards.py run --plan ID              carry out the plan that was shown
    boards.py finish --job ID            take the answer of a job that was still working

Exit codes: 0 done; 2 stopped, and the last line says what to do.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from boardwork import making  # noqa: E402
from desk import calling, command  # noqa: E402


def plan(call):
    plan_id, shown = making.plan_make(call.root, calling.request(call.args.request, making.KEYS, ("name", "folder")), call.settings)
    call.plan("This would make a new board:", shown, plan_id)


def plan_update(call):
    plan_id, shown = making.plan_update(call.root, calling.request(call.args.request, ("name",), ("name",)), call.settings)
    call.plan("Update:", shown, plan_id)


def told(call, places, got):
    call.done(places, got)
    for one in got.get("low") or []:
        call.say("LOW RESOLUTION: %s prints at %d dots per inch at this size." % (one["name"], one["dots"]))


def run(call):
    told(call, *making.run(call.computer, call.root, call.args.plan))


def finish(call):
    job, got = command.answered(call)
    told(call, making.settle(call.root, job, got), got)


VERBS = {"plan": (plan, ("request",)), "plan-update": (plan_update, ("request",)), "run": (run, ("plan",)), "finish": (finish, ("job",))}

if __name__ == "__main__":
    sys.exit(command.main("boards.py", __doc__, VERBS))
