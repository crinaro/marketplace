#!/usr/bin/env python3
"""report_probe.py -- send the Windows probe's results to the plugin's own tracker, from closed tokens only (dev #843, design-site-studio-details-import-windows
8.3, R2-2, coordinator ruling W2 a.2). Python 3.9, standard library only.

    python3 report_probe.py w-1:fail:no-version w-2:pass:ok git-bash:not-checked:not-found ...

`windows_probe.py` prints this exact command at its end. Every token is `<row>:<result>:<reason>` with each part a member of the grammar's own
enumerations (`reportcause.grammar`: PROBE_ROWS, PROBE_RESULTS, PROBE_REASONS_BY_ROW). Anything else refuses the WHOLE report, exit 2, and nothing is
filed: no path, user name or free text can cross, so the redaction `windows_probe.py` also does is a defence in depth, not the guarantee. A
refused token is never echoed.

THE CONFIRMATION IS THIS SCRIPT'S OWN, NOT THE HOOK'S. It prints the repo, the title and the body, then asks `file this report? [y/N]` ONLY when
stdin and stdout are both a terminal. Otherwise it prints `not filed: ...` and exits 0, so a Bash-tool call, a pipe (`yes |`) or a scheduled run
never files. Filing is `report_issue.report(..., file=True)`, with only a `probe` cause.

ALLOWED ON WINDOWS (walker exception E3, tests/test_windows_publish_refusal.py): it writes to the plugin's own tracker, never the person's site,
and the person confirms at a terminal. `adopt.py report --file` stays refused there.

UNVERIFIED end to end: nothing here has filed a real issue.
"""
import argparse
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import platform_check  # noqa: E402
import report_issue  # noqa: E402
from reportcause.grammar import CauseError  # noqa: E402

PROMPT = "file this report? [y/N] "


def _is_tty(stream):
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def confirmed(stdin, stdout):
    """True only when both streams are a terminal and the person typed y or yes. Reads one line; anything else is no."""
    if not (_is_tty(stdin) and _is_tty(stdout)):
        return False
    stdout.write(PROMPT)
    stdout.flush()
    return stdin.readline().strip().lower() in ("y", "yes")


def main(argv=None, stdin=None, stdout=None, stderr=None, runner=None, engine=None):
    rc = platform_check.windows_refusal_rc("report_probe.py")
    if rc is not None:
        return rc
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    ap = argparse.ArgumentParser(prog="report_probe.py", allow_abbrev=False,
                                 description="Report the Windows probe's results (closed tokens only) to the plugin's tracker, after you say yes.")
    ap.add_argument("results", nargs="+", metavar="ROW:RESULT:REASON", help="the tokens windows_probe.py printed")
    args = ap.parse_args(argv)
    try:
        cause = report_issue.probe_cause(args.results)          # strict: CauseError on any token outside the grammar, nothing echoed
    except CauseError as e:
        stderr.write("refused: %s\nnothing was filed.\n" % e)
        return 2
    prov = {"version": report_issue.plugin_version(engine), "python": "%d.%d" % sys.version_info[:2]}
    repo = report_issue.tracker(engine)
    shown = report_issue.report([cause], prov, file=False, runner=runner, out=stdout, err=stderr, engine=engine)
    if shown["code"] != 0:
        return shown["code"]
    if not confirmed(stdin, stdout):
        if _is_tty(stdin) and _is_tty(stdout):
            stdout.write("not filed.\n")
        else:
            where = "https://github.com/%s/issues/new" % repo if repo else "the repository this plugin was installed from"
            stdout.write("not filed: run this command yourself in a terminal to file it, or paste the text above at %s\n" % where)
        return 0
    sink = io.StringIO()
    done = report_issue.report([cause], prov, file=True, runner=runner, out=sink, err=stderr, engine=engine)
    lines = sink.getvalue().splitlines()
    for i, line in enumerate(lines):                     # what `report` says it did: the `Filed ...` line and the issue URL after it
        if line.startswith("Filed "):
            stdout.write("\n".join(lines[i:i + 2]) + "\n")
        elif "(issue #" in line:
            stdout.write(line + "\n")
    return done["code"]


if __name__ == "__main__":
    sys.exit(main())
