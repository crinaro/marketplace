#!/usr/bin/env python3
"""report.py -- report a problem with architecture-studio itself, as a public issue. Python 3.9, standard library only.

    report.py show --from FILE                  print the exact text, and file nothing; FILE is JSON: title, what, expected, job, code
    report.py file --from FILE --digest D       file the text that was shown; the app asks the person first

Exit codes: 0 done; 2 stopped, and the last line says what to do.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from desk import calling, command  # noqa: E402
from problemwork import asked, filing, text  # noqa: E402


def show(call):
    title, body, digest = filing.made(call.root, calling.request(call.args.request, text.KEYS))
    for line in (title, "", body, "----", "Nothing was sent. To file exactly this text: report.py file --from %s --digest %s" % (call.args.request, digest)):
        call.say(line)


def file(call):
    asked.check()
    title, body, digest = filing.made(call.root, calling.request(call.args.request, text.KEYS))
    call.say("FILED " + filing.file(title, body, digest, call.args.digest))


VERBS = {"show": (show, ("request",)), "file": (file, ("request", "digest"))}

if __name__ == "__main__":
    sys.exit(command.main("report.py", __doc__, VERBS, gate=False, anywhere=True))
