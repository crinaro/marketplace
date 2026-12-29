#!/usr/bin/env python3
"""setup.py -- see what works on this computer, and save the project's answers. Python 3.9, standard library only.

    setup.py look                 what is installed, what is open, and what is saved for this project; calls no program
    setup.py save --from FILE     save answers; FILE is JSON: course, course_words, units, sheet, bed, indesign (null takes one out)
    setup.py try-rhino            one harmless run in the open Rhino; the first can take several minutes
    setup.py try-indesign         one harmless call to the open InDesign
    setup.py revit                put the graph where Dynamo Player finds it

Exit codes: 0 done; 2 stopped, and the last line says what to do.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from boardwork import making  # noqa: E402
from desk import calling, command  # noqa: E402
from revitwork import graph  # noqa: E402
from rhinowork import asking  # noqa: E402

SAVED = ("course", "course_words", "units", "sheet", "bed", "indesign")
PROGRAMS = (("rhino", "Rhino", "Rhino.exe"), ("indesign", "InDesign", "InDesign.exe"), ("revit", "Revit", "Revit.exe"))
PLAYER = """In Revit, once:
  1. On the Manage tab, open Dynamo Player.
  2. Add this folder with its folder or plus button:
       %s
  3. If Revit asks whether to trust the folder, read it, and trust it if you agree.
  4. "%s" is now in the list. Press Run on it once, and wait until it finishes. This first press only wakes it up:
     Dynamo Player does not answer the first one after it is opened."""


def look(call):
    found = call.computer.installed()
    for key, name, exe in PROGRAMS:
        versions = ", ".join(str(v) for v in found.get(key) or [])
        call.say("%s: %s" % (name, "not found" if not versions else "%s installed, %s" % (versions, "open" if call.computer.running(exe) else "not open")))
    call.say("Revit graph: " + ("in place" if os.path.exists(os.path.join(graph.folder(call.computer), graph.NAME + ".dyn")) else "not set up"))
    for key in SAVED:
        call.say("%s: %s" % (key, call.settings.get(key, "not saved")))


def save(call):
    got = call.save(calling.request(call.args.request, SAVED))
    call.say("Saved: " + ", ".join("%s = %s" % (k, got[k]) for k in SAVED if k in got))


def try_rhino(call):
    got = asking.names(call.computer, call.root)
    call.say("Rhino answers: version %s, %d layers in the open model. Nothing was changed." % (got["app_version"], len(got["layers"])))


def try_indesign(call):
    got = making.hello(call.computer, call.root, making.year_of(call.settings))
    call.say("InDesign answers: version %s. Nothing was changed." % got["app_version"])


def revit(call):
    was = graph.put(call.computer)
    call.say({"new": "The graph is in place.", "updated": "The graph was brought up to date.", "same": "The graph is already up to date."}[was])
    call.say(PLAYER % (graph.folder(call.computer), graph.NAME))


VERBS = {"look": (look, ()), "save": (save, ("request",)), "try-rhino": (try_rhino, ()), "try-indesign": (try_indesign, ()), "revit": (revit, ())}

if __name__ == "__main__":
    sys.exit(command.main("setup.py", __doc__, VERBS, gate=False))
