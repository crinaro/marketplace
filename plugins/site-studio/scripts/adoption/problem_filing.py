"""adoption.problem_filing -- a problem report in the person's own words: prepared, printed and filed (design-site-studio-opencode-versions
section 4). `problems.py` beside it is something else: what the plugin's build refuses in a tree adopt would write.

Part of the `adoption` package because filing is `adopt.py report --problem`, the one command every publish guard already asks about.
It needs no site, no adopted repository and no git identity, and writes nothing into the person's folder.

    prepare(draft, repo)       the text that would be filed, its digest, and what the four refusals (`reportcause.problemtext`) found
    print_report(draft, repo)  what `problem.py` prints: the text whole, then the command that files exactly it. Files nothing
    cmd_report_problem(...)    `adopt.py report --problem --draft FILE --file --digest D`

EXIT CODES. 0 printed, filed, or already on the tracker (named, nothing filed); 1 not filed: the text and the address to paste it at are
printed; 2 refused: the draft, or the text now, is not one to file.
"""
import os
import re
import shlex
import sys
from collections import namedtuple

import _windows
import report_issue
from adoption.base import Refused
from reportcause import problemtext
from reportcause.suggestion import digest_of

ADOPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "adopt.py")
CLOUD = "site-studio files reports only from a session on your own computer; open one there and type /site-studio:report"
PRINT_FIRST = "run problem.py --draft FILE first: it prints exactly what would be filed, and the command that files it"
OTHER_TEXT = ("the text to file is not the text that was shown (the draft, site-studio, the folder or the Python that runs it changed); "
              "run problem.py again and read it")

Prepared = namedtuple("Prepared", "title body digest findings sources")


def prepare(draft_path, repo, env=None, engine=None, git=problemtext.run_git, user=None):
    """The Prepared report of one draft; raises `problemtext.DraftError` for a draft that is not one."""
    draft = problemtext.read_draft(draft_path)
    sources = problemtext.read_sources(repo, git, user)
    title, body = problemtext.build(draft, report_issue.plugin_version(engine), sources.schema, "%d.%d.%d" % sys.version_info[:3],
                                problemtext.system_name(), problemtext.app_name(os.environ if env is None else env))
    return Prepared(title, body, digest_of(title, body), problemtext.findings(draft, title, body, sources, report_issue.scan), sources)


def _quoted(path):
    return '"%s"' % path.replace(chr(92), "/") if _windows.is_windows() else shlex.quote(path)


def _refused(got, err):
    err.write("Nothing was filed. The report holds something that may be yours; this list is shown only here:\n\n")
    for layer, why, found in got.findings:
        err.write("   %-8s %s\n            found: %r\n" % (layer, why, found))
    err.write("\nrefused: %d thing(s) to take out of the draft; change it, then run problem.py again\n" % len(got.findings))
    return 2


def print_report(draft_path, repo, repo_given=False, out=None, err=None, **kw):
    """What `problem.py` does. Returns the exit code."""
    out, err = out or sys.stdout, err or sys.stderr
    if not os.path.isdir(repo):
        err.write("refused: %s is not a folder; check --repo\n" % repo)
        return 2
    try:
        got = prepare(draft_path, repo, **kw)
    except problemtext.DraftError as e:
        err.write("refused: %s\n" % e)
        return 2
    if got.findings:
        return _refused(got, err)
    tracker = report_issue.tracker(kw.get("engine"))
    out.write("NOTHING FILED. This is all of what would be filed, as a public issue anyone can read:\n\nrepo:   %s\ntitle:  %s\n\n%s\n"
              % (tracker or "unknown", got.title, got.body))
    out.write("compared with: %s\n" % "; ".join(got.sources.compared or ["nothing"]))
    if got.sources.absent:
        out.write("not there to compare with: %s\n" % "; ".join(got.sources.absent))
    out.write("A name written in lower case, or one that stands nowhere in these, is not found: read the text before you say yes.\n\n")
    out.write("to file exactly this: python3 -X utf8 %s%s report --problem --draft %s --file --digest %s\n"
              % (_quoted(ADOPT), " --repo %s" % _quoted(os.path.abspath(repo)) if repo_given else "",
                 _quoted(os.path.abspath(draft_path)), got.digest))
    return 0


def cmd_report_problem(repo, args, runner=None, out=None, err=None, env=None, **kw):
    """`adopt.py report --problem --draft FILE --file --digest D`. Returns the exit code; raises Refused for a call that is not that."""
    out, err, env = out or sys.stdout, err or sys.stderr, os.environ if env is None else env
    if args.suggestion is not None or args.decline:
        raise Refused("--problem goes with neither --suggestion nor --decline; give --draft FILE --file --digest D only")
    if not args.file:
        raise Refused("adopt.py report --problem only files; " + PRINT_FIRST)
    if len(args.draft or ()) != 1 or not args.digest:
        raise Refused("report --problem --file needs one --draft FILE and the --digest that was shown; " + PRINT_FIRST)
    if env.get("CLAUDE_CODE_REMOTE") == "true":
        raise Refused(CLOUD)
    if not os.path.isdir(repo):
        raise Refused("%s is not a folder; check --repo" % repo)
    try:
        got = prepare(args.draft[0], repo, env=env, **kw)
    except problemtext.DraftError as e:
        raise Refused(str(e))
    if got.digest != args.digest:
        err.write("Nothing was filed: %s\n" % OTHER_TEXT)
        return 2
    if got.findings:
        return _refused(got, err)
    return _file(got, report_issue.tracker(kw.get("engine")), report_issue.plugin_version(kw.get("engine")), runner, out, err)


def _search(title):
    """The title's words as a plain search: GitHub reads punctuation, a leading minus and upper-case AND, OR, NOT as operators."""
    return " ".join(re.findall(r"[^\W_]+", title.lower())[:12]) + " in:title"


def _by_hand(got, tracker, why, err):
    where = "https://github.com/%s/issues/new" % tracker if tracker else "the repository this plugin was installed from"
    err.write("NOT FILED: %s. To file it yourself, open %s and paste this:\n\n%s\n\n%s\n" % (why, where, got.title, got.body))
    return 1


def _file(got, tracker, version, runner, out, err):
    """One look at the tracker for the same title, then one issue. Nothing is recorded anywhere else."""
    if not tracker:
        return _by_hand(got, tracker, "this plugin's manifest names no tracker", err)
    found = report_issue.dedupe(got.title[len(problemtext.TITLE_PREFIX):], tracker, version, runner, title_prefix=problemtext.TITLE_PREFIX,
                                refile=False, search=_search(got.title))
    if found.issue:
        out.write("Already reported: https://github.com/%s/issues/%d has this title (%s). Nothing was filed.\n" % (tracker, found.issue, found.note))
        return 0
    if found.state != "new":
        return _by_hand(got, tracker, "the tracker could not be checked for the same report (%s)" % found.note, err)
    rc, stdout, why = report_issue.run_gh(["issue", "create", "--repo", tracker, "--title", got.title, "--body", got.body], runner)
    if rc != 0:
        return _by_hand(got, tracker, why or "gh did not file it", err)
    out.write("Filed: %s\n" % (stdout or "").strip())
    return 0
