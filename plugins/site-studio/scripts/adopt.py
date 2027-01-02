#!/usr/bin/env python3
#!/usr/bin/env python3
"""adopt.py -- convert a dev repo that carries its own copy of this plugin's tools (dev #835,
design 6.4; named changes S2, S8, S9, S10 (round 1), M9, M13). Python 3.9, standard library only.

    adopt.py [--repo R] check [--online] [--all]
    adopt.py [--repo R] inventory [--json]
    adopt.py [--repo R] confirm PATH [--keep | --covered] [--as CAPABILITY]
    adopt.py [--repo R] unit PATH UNIT_ID {person-data|keep|rule|covered} [--kind context|voice|rule] [--name SLUG]
    adopt.py [--repo R] unit PATH --rest covered
    adopt.py [--repo R] fact PATH --kind context|voice|rule --text TEXT [--name SLUG]
    adopt.py [--repo R] reviewed PATH
    adopt.py [--repo R] paper {Letter|A4}
    adopt.py [--repo R] folder NAME {source|portfolio} | --clear
    adopt.py [--repo R] convert {redirectBoiler|resumeFields} [--keep]
    adopt.py [--repo R] kind {portfolio|hub|custom}
    adopt.py [--repo R] file PATH {archive|draft|keep|engine} | --clear
    adopt.py [--repo R] setting NAME VALUE | --clear
    adopt.py [--repo R] proof [--as-is | --print]
    adopt.py [--repo R] parity [--accept] [--keep DIR] [--json]
    adopt.py [--repo R] remeasure [--accept]
    adopt.py [--repo R] apply [--date YYYY-MM-DD] [--dry-run]
    adopt.py [--repo R] hand-made OWNER/NAME
    adopt.py [--repo R] preview [--seconds N] [--port N]
    adopt.py [--repo R] report [--file | --decline]
    adopt.py [--repo R] report --suggestion ID [--file --digest D | --decline]
    adopt.py [--repo R] report --problem --draft FILE --file --digest D      (any folder; problem.py prints it first)
    adopt.py [--repo R] suggest [--offer ID]

WHAT IT IS FOR. The person's dev repo may hold local copies of what the plugin now does (agents,
commands, scripts, a builder). A project agent with the same name outranks a plugin agent, and a
similar one under another name competes for routing, so the copies must go -- but the person's own
content, decisions and facts must not. `inventory` classifies each local file by WHAT IT DOES
(`spec/capabilities.json`: signals, weights, thresholds), `apply` runs the whole adoption in ONE
process (owner rulings 26 and 27) and ends COMPLETED or BLOCKED, never in between:
  1 check, conversions, file accounting and parity;   2 the publish preconditions (`deploy.py --preflight`);
  3 site-studio's publish through `deploy.py` (it asks the person first: `publish_guard.py` treats `apply` as a publish);
  4 wait for Pages to report that publish built;      5 archive the old builder, verify, commit, push to the dev repo's main.
A run that stops leaves the dev repo's main unchanged and the old builder as the publisher; the conversion is on the branch
`site-studio/adopt-<date>`, made with git plumbing, so the person's own checkout, index and branch never move. `apply --dry-run`
writes, publishes and pushes nothing.

THE LADDER (G1, dev 1013) AND A HAND-MADE SITE (H1, dev 913). Publishing is the last rung: `preview` (the converted site on 127.0.0.1, from a scratch folder; the repo is not
written), then `setting` and `parity`, then `check`, then `apply`. `hand-made OWNER/NAME` is the way in for a GitHub Pages repo with no builder: it copies what a visitor is served
into this new repo's `site/src/` (`adoption/handmade.py`), pushes nothing, and `parity` then compares the plugin's build with the LIVE site, address by address. On Windows
`apply` and `report --file` need proof that the person was asked (0.16.0; `guarding/permit.py`), else one refusal line and exit 1; the rest runs there.

THE PUBLIC REPO IS TOUCHED ONLY BY STEP 3, AND ONLY THROUGH `deploy.py`. `adopt.py` never imports it (an entry point): `apply` runs
it as a subprocess (`adoption/publish.py`). Steps 1 and 2 read the public repo (one clone, `gh` GETs) and write nothing to it.

THE PUBLISH LIST (dev 1068). `check`, `inventory`, `parity`, `apply --dry-run` and `apply` ask the same publish checks of the ONE converted tree
(`adoption/wouldwrite.py`: what `apply` commits under site/ and content/) and print the same list, grouped by who can fix each finding (adopt, the site, you,
the plugin) with its fix (`adoption/publishchecks.py`, `publishfixes.py`). After a `parity`, `check` exits 1 with "can be converted, but the publish would
refuse it: N finding(s)" when the list is not empty; before one the list is for the plugin's default look and changes no exit code. `check --online` also asks
the public repo, its Pages settings, its published addresses and the staged tree (reads only), and prints what `apply` can still stop on; `--all` lists
every page of every finding. A check that could not run is a `not checked` row, never a pass.

THE RESUME PROOF (dev 1068, design 2; `adoption/resumeproof.py`). A converted site's resume PDF has no sidecar proving it against the resume page, and the build
refuses a PDF without one. Where the plugin's reader finds the bound's share (95%) of the resume page's words in the EXISTING PDF, `apply` writes the real sidecar
in its one commit and the PDF never changes. `proof` prints where it stands; `proof --as-is` is the person's word for a PDF the reader cannot vouch for (the
privacy review then opens it); `proof --print` prints a new PDF with Chrome.

EXIT CODES (every verb). 0 done: `apply` COMPLETED (its first line says `adopt completed`), or a dry run, or any other verb that did
what was asked. 1 refused: the line says what to do. 2 usage, or `report` found a report it would not file. 3 needs an
answer (`NeedsAnswer`: a decision only the person can make). 4 `apply` BLOCKED: the run ended at a step and the old builder is
still the publisher (its first line says `adopt blocked at step N of 5`, and from step 3 on a `cause:` line names the stop's
cause id, `ss-adopt/apply/<stop>` or `ss-adopt/env/...`, `report_issue.py`). A caller tells a completed apply from a blocked one
by the code alone; the first line says why.

THE MODULES. This file is the entry point: the argument grammar, one dispatch, printing and the exit code. The
logic is in the `adoption` package next to it (`adoption/<module>.py`; each module's docstring carries the part of
this file's former documentation that is about its code):
base (shared constants, exceptions, git) - spec - units - classify - tree - tokens - redirects - convert -
features - parity - problems - measure - plan - apply (steps 1 and 2) - finish and publish (steps 3 to 5) - report -
verbs (one function per verb but `apply`, loaded when a verb runs, never for `--help`).
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from guarding import permit  # noqa: E402
import platform_check  # noqa: E402
from configschema import configkeys  # noqa: E402
from adoption.base import FACT_KINDS, FOLDER_CHOICES, UNIT_DISPOSITIONS, NeedsAnswer, PlanError, Refused  # noqa: E402
from adoption.spec import OPT_IN_CLASSES  # noqa: E402


EXIT_APPLY_BLOCKED = 4           # `apply` ended blocked (never 3: that is NeedsAnswer, a question to the person)


def _build_parser():
    """The argument grammar: every verb and its flags (what `--help` prints comes from here)."""
    ap = argparse.ArgumentParser(prog="adopt.py", allow_abbrev=False)
    ap.add_argument("--repo", default=os.getcwd())
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("check")
    s.add_argument("--online", action="store_true", help="also ask the public repo, its Pages settings and its published addresses (reads, through gh and the network; changes nothing)")
    s.add_argument("--all", action="store_true", help="list every page of every finding (the default lists five and says how many more)")
    s = sub.add_parser("inventory")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("confirm")
    s.add_argument("path")
    s.add_argument("--keep", action="store_true")
    s.add_argument("--as", dest="as_cap")
    s.add_argument("--covered", action="store_true", help="for a PARTIAL script: the plugin covers what it adds, so it is removed with the rest (the same answer as "
                                                           "`unit ... covered`, for the whole file); never for a local builder, which needs parity")
    s = sub.add_parser("unit")
    s.add_argument("path")
    s.add_argument("unit_id", nargs="?")
    s.add_argument("disposition", choices=UNIT_DISPOSITIONS, nargs="?")
    s.add_argument("--kind", choices=FACT_KINDS)
    s.add_argument("--name")
    s.add_argument("--rest", choices=("covered",), help="`--rest covered`: answer every unit of the file not answered yet, printing each one's first line first "
                                                         "(an option with a value, so Python 3.9's argparse reads it as 3.12's does)")
    s = sub.add_parser("fact")
    s.add_argument("path")
    s.add_argument("--kind", choices=FACT_KINDS, required=True)
    s.add_argument("--text", required=True)
    s.add_argument("--name")
    s = sub.add_parser("reviewed")
    s.add_argument("path")
    s = sub.add_parser("paper")
    s.add_argument("size", choices=("Letter", "A4"))
    s = sub.add_parser("folder")
    s.add_argument("name")
    s.add_argument("choice", choices=FOLDER_CHOICES, nargs="?")
    s.add_argument("--clear", action="store_true", help="forget the decision about this folder: the next parity measures it again")
    s = sub.add_parser("convert")
    s.add_argument("conversion", choices=OPT_IN_CLASSES)
    s.add_argument("--keep", action="store_true")
    s = sub.add_parser("kind")
    s.add_argument("site_kind", choices=configkeys.SITE_KINDS)
    shots = "with --accept: the pictures `--keep` made, DIR/shots (accepting needs them)"
    s = sub.add_parser("parity")
    s.add_argument("--accept", action="store_true")
    s.add_argument("--keep", metavar="DIR")
    s.add_argument("--shots", metavar="DIR", help=shots)
    s.add_argument("--json", action="store_true", help="print one JSON document: every cause, each problem with its fix")
    s = sub.add_parser("report", allow_abbrev=False)    # the guard reads `--f` to `--file`: no abbreviation may mean another flag
    s.add_argument("--file", action="store_true", help="file the pending reports on the tracker (a publish: the guard asks)")
    s.add_argument("--decline", action="store_true", help="record every pending cause as declined")
    s.add_argument("--suggestion", action="append", metavar="ID", help="one look suggestion adopt.py suggest printed: print it, "
                                                                       "or with --file --digest file it, or with --decline record no")
    s.add_argument("--problem", action="store_true", help="file one problem report in the person's own words (any folder; problem.py --draft FILE prints it first)")
    s.add_argument("--draft", action="append", metavar="FILE", help="with --problem: the report's draft")
    s.add_argument("--digest", metavar="D", help="with --suggestion or --problem, and --file: the 12 hex the print showed")
    s = sub.add_parser("suggest", allow_abbrev=False)
    s.add_argument("--offer", action="append", metavar="ID", help="record the person's yes to one ask line")
    s = sub.add_parser("file", allow_abbrev=False)
    s.add_argument("path")
    s.add_argument("disposition", choices=("archive", "draft", "keep", "engine"), nargs="?")
    s.add_argument("--clear", action="store_true", help="forget your choice for the file (or for every file below the folder): the "
                                                        "next parity measures it again")
    s = sub.add_parser("setting", allow_abbrev=False)
    s.add_argument("name", help="a measured setting: look, featuredFrom, sort.<portfolio>, nav.home, resume.headings, cardLabels, "
                                "cardNumber, backLink, view.<portfolio>, and (0.10.0) images.sizes, sitemap or blankMeta.<portfolio>")
    s.add_argument("value", nargs="?", help="what you choose for it (a chosen value is kept and never measured)")
    s.add_argument("--clear", action="store_true", help="forget the chosen value: the next parity measures it again")
    s = sub.add_parser("proof", allow_abbrev=False)
    s.add_argument("--as-is", action="store_true", help="you say this resume PDF is right, for one the plugin's reader finds too little in or cannot read: apply writes its proof "
                                                         "and the commit says you vouched; the privacy review must open the PDF; a new PDF voids it")
    s.add_argument("--print", dest="print_", action="store_true", help="print a new resume PDF from the converted resume page with Chrome and copy only the PDF to its "
                                                                       "path (needs this checkout's HEAD to be the basis, a parity, and resume.paper answered)")
    s = sub.add_parser("remeasure")
    s.add_argument("--accept", action="store_true")
    s.add_argument("--keep", metavar="DIR", help="leave the two builds and the pictures of each page that differs in DIR")
    s.add_argument("--shots", metavar="DIR", help=shots)
    s = sub.add_parser("apply", allow_abbrev=False)     # the guard reads `--dry-run` literally: no abbreviation may mean it
    s.add_argument("--date", default=time.strftime("%Y-%m-%d"))
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("hand-made", allow_abbrev=False)
    s.add_argument("public", metavar="OWNER/NAME", help="the public repo of a hand-made GitHub Pages site (`repos.py existing-site` printed it)")
    s = sub.add_parser("preview", allow_abbrev=False)
    s.add_argument("--seconds", type=float, default=0, help="stop after this many seconds (default: until interrupted)")
    s.add_argument("--port", type=int, default=0, help="a port on 127.0.0.1 (default: any free port)")
    return ap


def _unit_args(ap, args):
    """`unit PATH UNIT_ID DISPOSITION`, or `unit PATH --rest covered`: two shapes, one usage error (dev 1068)."""
    if args.rest:
        if args.disposition is not None or args.unit_id is not None:
            ap.error("unit PATH --rest covered takes no unit id and no other answer: answer one unit with its id and its disposition")
        args.unit_id = None
        args.disposition = "covered"
    elif args.unit_id is None or args.disposition is None:
        ap.error("unit takes PATH UNIT_ID DISPOSITION (%s), or PATH --rest covered" % ", ".join(UNIT_DISPOSITIONS))


# The public writes (dev 1112): (verb, flag, wanted value, the refusal line's `what`). On Windows and in OpenCode each needs proof that the person was asked (guarding/permit.py).
WINDOWS_ASKED = (("apply", "dry_run", False, "adopting the site (adopt.py apply)"),
                 ("report", "file", True, "filing a report (adopt.py report --file)"))


def _windows_rc(args):
    """1 after printing the one refusal line when this verb is a public write nobody was asked about on Windows, else None."""
    for verb, flag, wanted, what in WINDOWS_ASKED:
        if args.cmd == verb and bool(getattr(args, flag)) == wanted:
            return permit.refusal_rc(what, verb, (args.digest or "") if getattr(args, "problem", False) else "")   # a problem report's yes is for its one text
    return None


def main(argv=None, hooks=None):
    """`hooks` is the tests' seam for `apply` (`deploy`, `gh`, `dev_slug`: adoption/publish.py); the command line has none."""
    rc = platform_check.windows_refusal_rc("adopt.py")
    if rc is not None:
        return rc
    ap = _build_parser()
    args = ap.parse_args(argv)
    if args.cmd == "unit":
        _unit_args(ap, args)
    rc = _windows_rc(args)
    if rc is not None:
        return rc
    repo = os.path.abspath(args.repo)
    try:
        if args.cmd == "apply":
            from adoption import applyrefusals
            applyrefusals.refuse_own_checks(repo)
        if args.cmd is None:
            ap.print_usage()
            return 2
        if args.cmd == "preview":
            from adoption import previewing
            return previewing.serve(repo, args.seconds, args.port)
        if args.cmd in ("hand-made", "check", "parity", "apply"):
            from adoption import handmade
            rc = handmade.dispatch(repo, args)
            if rc is not None:
                return rc
        if args.cmd == "apply":
            from adoption.apply import do_apply
            text, _tip, outcome = do_apply(repo, args.date, args.dry_run, hooks)
            print(text)
            if outcome == "blocked":
                return EXIT_APPLY_BLOCKED
        else:
            from adoption import verbs
            rc = verbs.VERBS[args.cmd](repo, args)
            if rc is not None:
                return rc
    except NeedsAnswer as e:
        print("adopt needs an answer: %s" % e)
        return 3
    except Refused as e:
        print("adopt refused: %s" % e)
        return 1
    except PlanError as e:
        print("adopt refused: %s" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
