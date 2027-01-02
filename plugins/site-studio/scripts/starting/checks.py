"""starting.checks -- every reason `repos.py start-here` cannot start, all of them at once, before anything is written (design-site-studio-full-site 4.3).

It only reads: git in the folder, GitHub through `pagesaudit.ghget._get` (GET and nothing else), and one shallow clone of the public repository into a
scratch folder that is removed. A question GitHub did not answer is a reason, never a pass.

  here(folder, origin=None)            -> Here(top, slug, reasons): the folder as a git checkout. `top` is None when it is none, `slug` is the repository's
                                          owner/name or None. `origin` is a test seam for the address of `origin`, never a CLI option
  places(top, paths)                   -> reasons: `site/` or `content/` exists, or a path it would write is ignored, or cannot be made
  github(slug, public, get, url=None)  -> Hub(domain, reasons): both repositories and the public one's Pages. `url` is a test seam, as above
  publishers(top, public)              -> the workflow files that look able to push or deploy
"""
import os
import re
import shutil
import tempfile
from collections import namedtuple

import github_url
from adoption import engine, handmade
from deploying.clone import public_paths
from deploying.gitrun import DeployError, _git
from pagesaudit import pagesitems
from pagesaudit.values import GhError

Here = namedtuple("Here", "top slug reasons")
Hub = namedtuple("Hub", "domain reasons")
SHOWN = 5                      # names a reason lists before "and N more"
WORKFLOWS = ".github/workflows"
_ABLE = re.compile(r"\bgit\b[^\n]*\bpush\b|deploy|publish|gh-pages|write-all|\bgh\s+(?:api|release)\b", re.I)


def _listed(names):
    return ", ".join(names[:SHOWN]) + (" and %d more" % (len(names) - SHOWN) if len(names) > SHOWN else "")


def _ask_git(top, *args, **kw):
    """One git question; the answer's exit code is the caller's to read. Raises DeployError only when git did not run or did not finish."""
    return _git(top, *args, check=False, full=True, **kw)


def _said(answer):
    return answer.stdout.decode("utf-8", "replace").strip()


def here(folder, origin=None):
    """See the module docstring."""
    reasons = []
    if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
        reasons.append("this is a cloud session, and a site is started and published on your own computer; open the repository there")
    r = _ask_git(folder, "rev-parse", "--show-toplevel")
    if r.returncode != 0 or not _said(r):
        return Here(None, None, reasons + ["this folder is not a git checkout; open your private repository's folder and run this there"])
    top = os.path.realpath(_said(r))
    if _said(_ask_git(top, "rev-parse", "--is-shallow-repository")) == "true":
        reasons.append("this is a shallow checkout, and a build needs the whole history; run `git fetch --unshallow`")
    if _ask_git(top, "symbolic-ref", "-q", "HEAD").returncode != 0:
        reasons.append("no branch is checked out (a detached HEAD), so the commit would belong to none; switch to a branch")
    status = _ask_git(top, "status", "--porcelain", "--untracked-files=all")
    changed = [line[3:] for line in status.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if status.returncode != 0:
        reasons.append("git could not say whether anything here is uncommitted; run `git status` and fix what it reports")
    elif changed:
        reasons.append("there are uncommitted changes (%s); commit them or put them aside" % _listed(changed))
    if any(_ask_git(top, "var", who).returncode != 0 for who in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT")):
        reasons.append("git does not know who you are, so it cannot commit; set your name and email with `git config --global user.name` and `user.email`")
    slug = None
    url = origin if origin is not None else _said(_ask_git(top, "remote", "get-url", "origin"))
    try:
        slug = github_url.slug(url)
    except github_url.GithubUrlError as e:
        reasons.append("`origin` is not an address the publish can read (%s); set it with `git remote set-url origin https://github.com/<owner>/<name>.git`" % e)
    if url:
        main = _ask_git(top, "ls-remote", "--exit-code", "--heads", "origin", "refs/heads/main", timeout=120)
        if main.returncode == 2:
            reasons.append("`origin` has no branch named main, and a publish reads main; push one first")
        elif main.returncode != 0:
            reasons.append("`origin` did not answer, so nobody knows whether it has a main branch; check that `git fetch origin` works")
    return Here(top, slug, reasons)


def _blocked(top, path):
    """The folder on the way to `path` that is a file or a link, or None."""
    parts = path.split("/")[:-1]
    for i in range(1, len(parts) + 1):
        full = os.path.join(top, *parts[:i])
        if os.path.islink(full) or (os.path.lexists(full) and not os.path.isdir(full)):
            return "/".join(parts[:i])
    return None


def places(top, paths):
    """See the module docstring. `paths` are the files that would be written, so none of them exists."""
    taken = [name for name in ("site", "content") if os.path.lexists(os.path.join(top, name))]
    reasons = ["%s/ exists already, and a site is never started over one; move it, or type /site-studio:adopt when it is a site" % name for name in taken]
    free = [p for p in paths if p.split("/")[0] not in taken]
    for folder in sorted(set(b for b in (_blocked(top, p) for p in free) if b)):
        reasons.append("%s is a file or a link, and a folder of that name is needed; rename it" % folder)
    free = [p for p in free if not _blocked(top, p)]
    r = _ask_git(top, "check-ignore", "--no-index", "-z", "--stdin", input=b"".join(p.encode("utf-8") + b"\0" for p in free))
    ignored = [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]
    if ignored:
        reasons.append("git ignores %s, so a commit would leave it out; change the ignore rule (`git check-ignore -v <path>` names it)" % _listed(ignored))
    elif r.returncode not in (0, 1):
        reasons.append("git could not say whether it ignores the new files; run `git status` and fix what it reports")
    return reasons


def _unanswered(what, r):
    return "GitHub did not say %s (it answered %s: %s); run `gh auth status`, then try again" % (what, r.status, " ".join(str(r.message or "no message").split()))


def _private(slug, public, get):
    """The reasons about the repository this folder is a checkout of."""
    reasons = []
    r = get("repos/%s" % slug)
    full = r.data.get("full_name") if r.status == 200 and isinstance(r.data, dict) else None
    if public.lower() in (slug.lower(), str(full or "").lower()):
        return ["this is %s itself, the repository the site would be published to; run this in the separate private one" % public]
    if full is None:
        reasons.append(_unanswered("whether %s is private" % slug, r))
    elif r.data.get("visibility") not in ("private", "internal"):
        reasons.append("%s is public, so your drafts and notes would be too; make it private in its GitHub settings, or use a private one" % slug)
    r = get("repos/%s/pages" % slug)
    if r.status == 200:
        reasons.append("%s serves a GitHub Pages site itself; turn Pages off in its settings, so only %s serves the site" % (slug, public))
    elif r.status != 404:
        reasons.append(_unanswered("whether %s serves Pages" % slug, r))
    return reasons


def _rendered(public, config, url):
    """The reason GitHub turns files of the public repository into pages, or None: `adoption.handmade.domain` says which, for a repository with no `.nojekyll`."""
    tmp = tempfile.mkdtemp(prefix="site-studio-start-")
    try:
        clone = os.path.join(tmp, "public")
        r = _ask_git(tmp, "clone", "-q", "--depth", "1", "--branch", "main", "--no-tags", url or "https://github.com/%s.git" % public, clone)
        if r.returncode != 0:
            return "the files of %s could not be read, so nobody knows which addresses it serves; check that `git ls-remote https://github.com/%s.git` works" % (public, public)
        paths = public_paths(clone)

        def read(path):
            full = os.path.join(clone, *path.split("/"))
            if os.path.islink(full) or not os.path.isfile(full):
                return b""
            with open(full, "rb") as fh:
                return fh.read()
        refusals = handmade.domain(public, config, paths, read).refusals
        made = [p for p in paths if any(line.startswith(p + " ") for line in refusals)]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not refusals:
        return None
    return ("GitHub turns files of %s into pages (%s), because it has no .nojekyll file, and those addresses could not be protected; put an HTML page at each "
            "address you want to keep, add an empty .nojekyll there, and run this again" % (public, _listed(made)))


def _public(public, get, url):
    """`(domain or None, reasons)` for the repository the site publishes to."""
    r = get("repos/%s" % public)
    if r.status == 404:
        return None, ["%s does not exist, or this GitHub login cannot see it; check the name, or sign in with `gh auth login`" % public]
    if r.status != 200 or not isinstance(r.data, dict) or not isinstance(r.data.get("full_name"), str):
        return None, [_unanswered("what %s is" % public, r)]
    reasons, perms = [], r.data.get("permissions")
    if r.data["full_name"].lower() != public.lower():
        reasons.append("%s is now named %s; run this again with that name" % (public, r.data["full_name"]))
    if r.data.get("visibility") != "public":
        reasons.append("%s is not public, so a publish there would show nobody a site; make it public, or name the public one" % public)
    if r.data.get("archived") is not False:
        reasons.append("%s is archived, so nothing can be pushed to it; unarchive it in its GitHub settings" % public)
    if not isinstance(perms, dict) or perms.get("push") is not True:
        reasons.append("this GitHub login cannot push to %s; sign in as someone who can (`gh auth login`), or ask its owner for write access" % public)
    r = get("repos/%s/pages" % public)
    if r.status == 404:
        return None, reasons + ["GitHub Pages is off for %s, so it serves no site; turn it on there, from main at the root, or use `repos.py create` for a new site" % public]
    if r.status != 200 or not isinstance(r.data, dict):
        return None, reasons + [_unanswered("how %s serves Pages" % public, r)]
    source = pagesitems.pages_source(r.data)
    if source is not None:
        return None, reasons + ["%s: %s" % (public, source.line)]
    rendered = _rendered(public, {"build_type": r.data.get("build_type"), "branch": "main", "path": "/"}, url)
    cname = r.data.get("cname")
    return (cname.strip().lower() or None if isinstance(cname, str) else None), reasons + ([rendered] if rendered else [])


def github(slug, public, get, url=None):
    """See the module docstring. When GitHub cannot be asked at all, that is said once, in place of every answer it would have given."""
    reasons = []
    try:
        if slug:
            reasons += _private(slug, public, get)
        domain, more = _public(public, get, url)
        return Hub(domain, reasons + more)
    except (GhError, DeployError) as e:
        return Hub(None, reasons + ["GitHub could not be asked about the two repositories: %s" % e])


def publishers(top, public):
    """See the module docstring. Broad on purpose: a workflow named here in error costs a look, one left out could publish over the new site."""
    folder, found = os.path.join(top, *WORKFLOWS.split("/")), []
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if name.endswith((".yml", ".yaml")):
            with open(os.path.join(folder, name), "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if _ABLE.search(text) or engine.workflow_facts(text, public)["publishing"]:
                found.append("%s/%s" % (WORKFLOWS, name))
    return found
