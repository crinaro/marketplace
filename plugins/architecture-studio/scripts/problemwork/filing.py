"""Print a report, and file exactly what was printed, as a public issue."""
import os
import re
import subprocess
import tempfile

from problemwork import sources, text
from records.words import Stop

TRACKER = "crinaro/marketplace"
PAGE = "https://github.com/crinaro/marketplace/issues/new"
ISSUE = re.compile(r"https://github\.com/crinaro/marketplace/issues/\d+")


def made(root, wanted, names=None, facts=None):
    """(title, body, digest), or a Stop naming what must come out of the words first."""
    got = text.draft(wanted)
    if names is None:
        names = dict(sources.of_project(root), **sources.people(root))
    found = text.held(got, names, sources.ordinary())
    if found:
        raise Stop("request", "a report is public, so take these out and say it another way: %s." % "; ".join(found))
    title, body = text.build(got, sources.facts(root) if facts is None else facts)
    return title, body, text.digest(title, body)


def gh(title, path):
    """(exit code, output) of the one command that files. 127 when there is no `gh`."""
    try:
        p = subprocess.run(["gh", "issue", "create", "--repo", TRACKER, "--title", title, "--body-file", path], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    except subprocess.TimeoutExpired:
        return 124, ""
    except OSError:
        return 127, ""
    return p.returncode, p.stdout.decode("utf-8", "replace")


def file(title, body, digest, shown, send=gh):
    """The new issue's address. Only the text whose digest was shown is filed."""
    if digest != shown:
        raise Stop("plan", "the text to file is not the text that was shown. Run `show` again, and show it to the person again.")
    handle, path = tempfile.mkstemp(suffix=".md")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as h:
            h.write(body)
        code, out = send(title, path)
    finally:
        os.remove(path)
    if code == 124:
        raise Stop("no-answer", "GitHub did not answer, so it is not known whether the report was filed. Look at https://github.com/%s/issues "
                                "before trying again." % TRACKER)
    m = ISSUE.search(out)
    if code or not m:
        raise Stop("missing" if code == 127 else "failed", "NOT FILED: %s. The person can paste the text above at %s" % (
            "the GitHub tool `gh` was not found" if code == 127 else "`gh` could not file it (is it signed in? `gh auth login`)", PAGE))
    return m.group(0)
