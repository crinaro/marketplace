#!/usr/bin/env python3
"""rhino.py -- export views and check a drawing for the laser, in the Rhino window that is open. Python 3.9, standard library only.

    rhino.py names [--window ID]          the views, layouts, layers and units of the open model
    rhino.py plan-views --from FILE       what an export would write; FILE is JSON: views, layouts, scale, paper, format, dpi, folder, window
    rhino.py laser --from FILE            the laser check; FILE is JSON: cut_layers, bed, window
    rhino.py run --plan ID                carry out the plan that was shown
    rhino.py finish --job ID              take the answer of a job that was still working

The person's model is only read. Exit codes: 0 done; 2 stopped, and the last line says what to do.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from desk import calling, command  # noqa: E402
from rhinowork import asking  # noqa: E402


def names(call):
    got = asking.names(call.computer, call.root, call.args.window)
    call.say("Model: %s, units: %s, window: %s" % (got["target"]["title"] or "(not saved yet)", got["units"], got["window"]))
    call.say("Named views: " + (", ".join(v["name"] + ("" if v["parallel"] else " (perspective)") for v in got["views"]) or "none"))
    call.say("Layouts: " + (", ".join(got["layouts"]) or "none"))
    call.say("Layers: " + ", ".join(got["layers"]))


def plan_views(call):
    wanted = calling.request(call.args.request, asking.VIEW_KEYS)
    plan, shown = asking.plan_views(call.computer, call.root, wanted, call.settings)
    call.plan("This would export:", shown, plan)


def laser(call):
    wanted = calling.request(call.args.request, asking.LASER_KEYS, ("cut_layers",))
    plan, shown = asking.plan_laser(call.computer, call.root, wanted, call.settings)
    call.plan("Laser check. The model was not changed.", shown, plan)


def run(call):
    places, got = asking.run(call.computer, call.root, call.args.plan)
    call.done(places, got)
    if got.get("not_copied"):
        call.say("NOT COPIED: %d block instances. Explode them in the model first if the laser needs them." % got["not_copied"])
    if got.get("refused"):
        call.say("NOT COPIED: %d other objects of a kind Rhino cannot put in a new file, such as a light." % got["refused"])


VERBS = {"names": (names, ("window",)), "plan-views": (plan_views, ("request",)), "laser": (laser, ("request",)), "run": (run, ("plan",)),
         "finish": (command.finish, ("job",))}

if __name__ == "__main__":
    sys.exit(command.main("rhino.py", __doc__, VERBS))
