"""starting.start -- `repos.py start-here`: start a hand-made site in the private repository this folder is (design-site-studio-full-site 4.3, dev 1293).

It checks everything first (`starting.checks`) and refuses with every reason at once, having written nothing. Then it writes its own files, each created and
never opened over an existing one, and commits those and no other. It pushes nothing, writes nothing on GitHub and writes no page. When the commit fails, its
files are taken away again.
"""
import os
import sys

from configschema.diagnostics import SiteConfigError
from deploying.gitrun import DeployError, _git
from pagesaudit import ghget
from starting import checks, files

SUBJECT = "site-studio: start a hand-made site"


class StartError(Exception):
    """A refusal: every reason, one to a line. Nothing was written."""


def _undo(top, written, folders):
    """Take away the files this run made, and the folders it made for them."""
    if written:
        _git(top, "rm", "-q", "--cached", "--ignore-unmatch", "--", *written, check=False, full=True)
    for rel in written:
        os.remove(os.path.join(top, *rel.split("/")))
    for folder in reversed(folders):
        os.rmdir(folder)


def _write(top, texts):
    """Create each file, commit them and nothing else. Mode `x`: a file that appeared since the checks is a failure, never overwritten."""
    written, folders = [], []
    try:
        for rel in sorted(texts):
            parts = rel.split("/")
            for i in range(1, len(parts)):
                folder = os.path.join(top, *parts[:i])
                if not os.path.isdir(folder):
                    os.mkdir(folder)
                    folders.append(folder)
            with open(os.path.join(top, *parts), "x", encoding="utf-8", newline="\n") as fh:
                written.append(rel)
                fh.write(texts[rel])
        _git(top, "add", "--", *written)
        _git(top, "commit", "-q", "-m", SUBJECT, "--", *written)
    except (OSError, DeployError) as e:
        _undo(top, written, folders)
        raise StartError("the new files could not be committed, so they were taken away again: %s; fix that, then run start-here again" % e)


def _report(top, public, domain, texts, merged, out):
    def say(line):
        print(line, file=out)
    say("started a site in %s that publishes to %s, and committed %d files: %s" % (top, public, len(texts), ", ".join(sorted(texts))))
    say("nothing was pushed, and nothing on GitHub was changed")
    say("the site's domain is %s, as GitHub Pages has it today" % domain if domain else "the site has no domain of its own, because GitHub Pages has none for it today")
    for rel, missing in merged:
        say("%s was there already and was not changed. It lacks:" % rel)
        for line in missing:
            say("  + %s" % line)
    able = checks.publishers(top, public)
    for rel in able:
        say("turn this off before the first publish: %s looks able to push or deploy" % rel)
    if not able:
        say("no workflow in this repository looks able to push or deploy")
    say("NOT CHECKED: anything that publishes the site from another computer or another repository. Turn that off too before the first publish")
    say("no page was written. The first publish is refused until site/src/index.html exists, and while a file %s serves today is neither built nor released" % public)
    say("site/parts/layout.html names css/site.css and js/site.js: write them in site/src/, or take those two lines out")


def run(folder, public, preview, kind, name, title, starter, kinds, get=None, origin=None, public_url=None, out=None):
    """See the module docstring. `public` is owner/name and `preview` the address Pages gives it. `get`, `origin` and `public_url` are test seams."""
    here = checks.here(folder, origin)
    hub = checks.github(here.slug, public, get or ghget._get, public_url)
    owner = public.split("/")[0]
    name = (name or owner).strip()
    values = {"public": public, "owner": owner, "preview": preview, "kind": kind, "name": name, "title": (title or name).strip(), "domain": hub.domain}
    reasons = here.reasons + hub.reasons
    texts, merged = files.texts(starter, kinds, values), []
    try:
        texts[files.SITE_JSON] = files.site_json(values)
    except SiteConfigError as e:
        reasons.append("the settings of the site would not be valid: %s" % e)
    if here.top:
        for rel in files.WHERE_ABSENT:
            full = os.path.join(here.top, *rel.split("/"))
            if os.path.lexists(full):
                wanted = texts.pop(rel)
                if rel in files.MERGED and os.path.isfile(full):
                    with open(full, "r", encoding="utf-8", errors="replace") as fh:
                        missing = files.lacks(rel, wanted, fh.read())
                    merged += [(rel, missing)] if missing else []
        reasons += checks.places(here.top, sorted(texts))
    if reasons:
        raise StartError("a site cannot be started here yet (%d reason%s). Nothing was written:\n  - %s\nFix each one, then run start-here again"
                         % (len(reasons), "" if len(reasons) == 1 else "s", "\n  - ".join(reasons)))
    _write(here.top, texts)
    _report(here.top, public, hub.domain, texts, merged, out or sys.stdout)
