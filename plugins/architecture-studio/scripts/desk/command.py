"""What every job script shares: its arguments, the checks before any work, what it prints, and its exit code."""
import argparse
import os
import sys

from desk import calling, computer as real
from records import project
from records.words import Stop

OPTIONS = {"window": ("--window", False, "the id of a Rhino window"), "request": ("--from", True, "the request, a JSON file"),
           "plan": ("--plan", True, "the id a plan printed"), "job": ("--job", True, "the id of a job"),
           "digest": ("--digest", True, "the digest `show` printed")}


class Call:
    """One command: the computer, the project folder, its settings, and what is printed."""

    def __init__(self, name, args, computer, root, settings, out):
        self.name, self.args, self.computer, self.root, self.settings, self.out = name, args, computer, root, settings, out

    def say(self, line):
        print(line, file=self.out)

    def save(self, changes):
        """The project's settings with `changes` in them."""
        return project.save(self.root, changes)

    def plan(self, head, shown, plan_id):
        self.say(head)
        for line in shown:
            self.say(line)
        self.say("PLAN %s. Show the person this, and run it only on a yes: %s run --plan %s" % (plan_id, self.name, plan_id) if plan_id
                 else "There is nothing to run.")

    def done(self, places, got=None):
        for place in places:
            self.say("DONE " + place)
        if got and got.get("modified_before") is False and got.get("modified_after"):
            self.say("The program now marks its open file as changed. This job saved nothing in it; you can close it without saving.")


def answered(call):
    """(job, result) of a job whose wait had ended; a Stop while there is still no answer."""
    job = calling.held(call.root, call.args.job)
    got = calling.wait(call.root, job, 1)
    if not got:
        raise calling.late("The program", job)
    return job, got


def finish(call):
    """Take the answer of a job whose wait had ended."""
    job, got = answered(call)
    call.done(calling.finish(call.root, job, got, job.get("targets") or {}), got)


def main(name, about, verbs, argv=None, computer=None, root=None, out=None, gate=True, anywhere=False):
    """Run one verb. `verbs` is {name: (function, option names)}. With `gate`, the course's rule is asked first (design S7).
    `anywhere` is for the one command that drives no program."""
    if out is None:
        out = sys.stdout
        out.reconfigure(encoding="utf-8", errors="replace")     # Windows would otherwise stop at a name its old code page lacks
    ap = argparse.ArgumentParser(prog=name, description=about, allow_abbrev=False, formatter_class=argparse.RawDescriptionHelpFormatter)
    subs = ap.add_subparsers(dest="verb", required=True)
    for verb, (_, options) in verbs.items():
        sub = subs.add_parser(verb, allow_abbrev=False)
        for key in options:
            flag, needed, words = OPTIONS[key]
            sub.add_argument(flag, dest=key, required=needed, help=words)
    args = ap.parse_args(argv)
    computer = computer or real.Computer()
    root = root or calling.root_of(os.getcwd())
    try:
        if not anywhere:
            calling.windows_only(computer)
        settings = project.permitted(root) if gate else project.load(root)
        verbs[args.verb][0](Call(name, args, computer, root, settings, out))
    except Stop as stop:
        print("STOPPED (%s): %s" % (stop.code, stop), file=out)
        return 2
    return 0
