#!/usr/bin/env python3
"""repos.py -- create the dev and public repos, scaffold the starter site, make the first
publish, and protect the public repo's `main` (dev #835, design 6.2 steps 3 and 4; named change S8;
design amendment 1 sections A3 and A4.2, named changes AM1, AM4, AM6, AM9, AS4).
Python 3.9, standard library only.

    repos.py create        --owner O --name N [--dest DIR] [--person-name P] [--site-title T] [--kind K]
    repos.py create-public --owner O --name N
    repos.py scaffold      --dest DIR --owner O --name N [--person-name P] [--site-title T] [--kind K]
    repos.py existing-site [--dir DIR] [--repo O/N]
    repos.py first-publish [--repo DIR]
    repos.py protect       [--repo DIR] [--fix] [--classic]

`create` runs `gh repo create <O>/<N>-dev --private` and `gh repo create <O>/<N> --public`, scaffolds the dev repo from
`templates/starter/` into DIR (default `./<N>-dev`), makes ONE commit ("site-studio: starter site"), and pushes it. The starter is
synthesized: no real content, one placeholder page of each kind. `site/site.json` is written through siteconfig.py (the only writer),
never from a template, so its marker is the canonical one. The template folder names a dotfile with a `dot-` prefix (`dot-gitignore`,
`dot-claude/`) so the plugin's own repo does not act on it. `@@NAME@@ @@SITE_TITLE@@ @@PUBLIC_REPO@@ @@OWNER@@` are replaced in every
file.

`first-publish` is the ONE publish with no privacy review, because the content is the synthesized starter. It refuses unless ALL of: the dev repo
has exactly one commit and it is the scaffold commit, the tree is clean, HEAD is on origin/main, and the public repo has NO `main` yet (every later
publish is `deploy.py` with a review). It builds, runs the gates, stages and verifies the commit tree as `deploy.py` does, and runs guard (b) before
the push (`deploy.verify_public_target`: V1 the dev repo is not the public repo, V2 the public repo is what it should be and this login can push, V3
the URL git will push to is the pinned one, V4 the public `main` is still absent). Only then it pushes, through `deploy.push_main`, the one function
that pushes: a plain fast-forward or new-ref refspec, never a force, never a deletion. It re-reads the public repo, compares digests, and enables
Pages (`POST /repos/{o}/{r}/pages`, `build_type: legacy`, branch `main`, path `/`), then reads `builds/latest`. A gate that cannot run refuses: NOT
CHECKED is never a pass. The target is `deploy.public_target(cfg)` and nothing else; a null `publicRepo` refuses (AM9) before any clone or `gh` call.
The PUT that once set the custom domain and HTTPS was DROPPED (design amendment 1 A2.4): those are the person's, and `pages_check.py` names what is open.

NO CLI FLAG REDIRECTS A PUSH (AM1). `--remote-base` was removed from `create` and `first-publish`; `first_publish(..., public_url=None,
dev_origin=None)` and `create(..., remote_base=DEFAULT_BASE)` keep a keyword for tests only, `main()` never sets one, and test_repos.Cli asserts no
subparser accepts the flag. `create`'s own push is of the NEW private DEV repo to the origin it set one line before: never `publicRepo`.

`protect` (AM6, AS4; owner ruling (a) of 2026-11-13) puts the ruleset `rulesets.PROTECT_MAIN` on the public repo's `main`: no force-push, no
deletion, nothing else (never a pull-request or status-check rule: publish pushes straight to `main`). It reads the rulesets and writes only when the
ruleset is absent (POST) or differs and `--fix` was given (PUT). Exit codes: 0 in place or added; 3 differences, without `--fix`; 5 rulesets are
refused on this plan (`rulesets.plan_unavailable`; one line offering classic protection); 1 any other refusal. `--classic` applies
`rulesets.CLASSIC_MAIN` through `PUT branches/main/protection`, but only when no classic protection exists, because that PUT REPLACES the whole
protection. Whether admins are bound by either is UNDETERMINED (U7) until P-10. A null `publicRepo` refuses (AM9), and so does a cloud session.

SITE KINDS (dev #857). `--kind` is `portfolio` (the default), `hub` or `custom`; `templates/starter/` is the shared base, for a hub or custom site
without its `content/`, with `templates/kinds/<kind>/` laid over it. `site.json` is written through siteconfig.py with `siteKind`.

`existing-site` (dev #857, #854; 0.12.0 dev #913) is the check setup runs before it creates anything, and it only READS. Exit 0: nothing
found (no `site/site.json` in `--dir`, and, with `--repo O/N`, `GET repos/O/N/pages` and `GET repos/O/O.github.io/pages` both answered 404). Exit 4:
`site/site.json` is present. Exit 5 (`EXISTING_PAGES`): no site/site.json here, but a Pages GET answered 200; the line names the repo that ANSWERED as
O/R, which `adopt.py hand-made O/R` takes, and setup offers "replace that site with site-studio" (adopt) or "a separate new site" under another
name. Exit 3: NOT CHECKED (no `gh`, no network, 401, 403, 5xx or any other answer): never read as "nothing here". A 404 means no Pages site, OR no
such repository, OR a repository this login cannot see, so the message names exactly what was asked. Setup treats exits other than 0, 4 and 5 as NOT
CHECKED.

`create` is `_create_private`, `create_public` (also the verb `create-public`) and `_scaffold_push`, in that order (0.12.0, dev #843). On Windows it
skips `create_public`, prints the one refusal line and finishes the private half, which is not a public write (walker exceptions E1, E2).

The starter's CLAUDE.md carries the pointer line named change S8 requires (test_repos pins it word for word), and its .gitignore
carries `.claude/worktrees/` (S2)."""
import argparse
import collections
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from building import outcomes  # noqa: E402
from deploying import confirm, constants, gitrun, headcheck, prepare, pushing, staging, target  # noqa: E402
import rulesets  # noqa: E402
from configschema import canonical, configkeys, diagnostics, model  # noqa: E402
import platform_check  # noqa: E402
import _windows  # noqa: E402

PLUGIN = os.path.dirname(HERE)
STARTER = os.path.join(PLUGIN, "templates", "starter")
KINDS_DIR = os.path.join(PLUGIN, "templates", "kinds")
SCAFFOLD_SUBJECT = "site-studio: starter site"
DEFAULT_BASE = "https://github.com"
_OWNER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


class RepoError(Exception):
    """A refusal; the message is one line."""


def gh(args, input=None, timeout=120, gh_cmd="gh"):
    exe = shutil.which(gh_cmd) if os.sep not in gh_cmd else gh_cmd
    if not exe:
        raise RepoError("gh is not installed: run /site-studio:setup first")
    try:
        p = subprocess.run([exe] + list(args), input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout, env=dict(os.environ, GH_PROMPT_DISABLED="1"))
    except subprocess.TimeoutExpired:
        raise RepoError("gh %s timed out after %ds; check that gh works (gh auth status), then try again" % (args[0], timeout))
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def check_names(owner, name):
    if not _OWNER.match(owner or ""):
        raise RepoError("the owner must be a GitHub user or organization name")
    if not _NAME.match(name or "") or name.startswith(".") or name.endswith(".git"):
        raise RepoError("the site name must be letters, digits, '.', '_' or '-'")


def site_urls(owner, name):
    """(owner/name of the public repo, the address Pages will serve it at). A repo named
    <owner>.github.io is served at the root; any other repo at /<name>/ until a domain is set."""
    public = "%s/%s" % (owner, name)
    if name.lower() == ("%s.github.io" % owner).lower():
        return public, "https://%s" % name.lower()
    return public, "https://%s.github.io/%s" % (owner.lower(), name)


def _dest_name(rel):
    return "/".join("." + p[4:] if p.startswith("dot-") else p for p in rel.split("/"))


def _walk_template(root, skip_content=False):
    """(source path, destination-relative path) for every file under a template folder. A hub or
    custom site leaves the base's `content/` out: nothing builds it on those kinds."""
    for d, _dirs, files in os.walk(root):
        for f in files:
            src = os.path.join(d, f)
            rel = os.path.relpath(src, root).replace(os.sep, "/")
            if skip_content and rel.split("/")[0] == "content":
                continue
            yield src, _dest_name(rel)


def scaffold(dest, owner, name, person_name=None, site_title=None, kind="portfolio"):
    """Write the starter into `dest` (absent or empty). Returns the sorted relative paths written.
    `kind` is the site kind (siteconfig.SITE_KINDS); a hub or custom site gets the shared base
    without `content/`, with `templates/kinds/<kind>/` laid over it."""
    check_names(owner, name)
    if kind not in configkeys.SITE_KINDS:
        raise RepoError("the site kind must be one of %s" % ", ".join(configkeys.SITE_KINDS))
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        raise RepoError("%s already exists and is not empty; choose a folder that does not exist yet, or empty it" % dest)
    person_name = (person_name or owner).strip()
    site_title = (site_title or person_name).strip()
    public, preview = site_urls(owner, name)
    subs = {"@@NAME@@": person_name, "@@SITE_TITLE@@": site_title, "@@PUBLIC_REPO@@": public, "@@OWNER@@": owner}
    sources = dict((rel, src) for src, rel in _walk_template(STARTER, skip_content=(kind != "portfolio")))
    if kind != "portfolio":
        overlay = os.path.join(KINDS_DIR, kind)
        if not os.path.isdir(overlay):
            raise RepoError("the plugin carries no starter for a %s site (templates/kinds/%s is missing); reinstall the site-studio plugin" % (kind, kind))
        sources.update(dict((rel, src) for src, rel in _walk_template(overlay)))
    written = []
    for rel in sorted(sources):
        with open(sources[rel], "r", encoding="utf-8", newline="") as fh:
            text = fh.read()
        for k, v in subs.items():
            text = text.replace(k, v)
        out = os.path.join(dest, *rel.split("/"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        written.append(rel)
    raw = {"schema": 1, "engine": "site-studio", "name": person_name, "siteTitle": site_title, "publicRepo": public, "previewUrl": preview,
           "domain": None, "cutover": False, "publicEmails": [], "privateTerms": [], "redirects": {}, "budgets": {}}
    if kind == "portfolio":
        raw["work"] = {"label": "Projects", "description": "Selected projects by %s." % person_name}
        raw["resume"] = None
    else:
        raw["schema"] = 2
        raw["siteKind"] = kind
    canonical.write(os.path.join(dest, "site", "site.json"), raw)
    written.append("site/site.json")
    return sorted(written)


WHAT_CREATE_PUBLIC = "creating the public repo (repos.py create-public)"
WHAT_FIRST_PUBLISH = "the first publish (repos.py first-publish)"
WHAT_PROTECT = "changing the public repo's protection (repos.py protect --fix)"


def _gh_create(repo, visibility, gh_cmd, out, first=None):
    """`gh repo create <repo> --private|--public`; `first` names the repo made before this one when this one fails."""
    rc, _o, err = gh(["repo", "create", repo, "--" + visibility], gh_cmd=gh_cmd)
    if rc != 0:
        why = (err.strip().splitlines() or ["gh failed"])[-1]
        raise RepoError("%s was created, but %s was not: %s; create the missing repo on GitHub, or remove the first, then try again" % (first, repo, why)
                        if first else "could not create %s: %s; fix what gh reports, then run it again" % (repo, why))
    print("created %s (%s)" % (repo, visibility), file=out)


def _create_private(owner, name, gh_cmd="gh", out=None):
    """The private dev repo: the person's own working copy, never served, so not a public write and allowed on Windows (walker exception E1)."""
    _gh_create("%s/%s-dev" % (owner, name), "private", gh_cmd, out or sys.stdout)
    return "%s/%s-dev" % (owner, name)


def create_public(owner, name, gh_cmd="gh", out=None, dev_repo=None):
    """`gh repo create <owner>/<name> --public`, also the verb `create-public`. Its FIRST statement is the Windows publish refusal (dev #843)."""
    rc = _windows.publish_refusal_rc(WHAT_CREATE_PUBLIC)
    if rc is not None:
        return rc
    check_names(owner, name)
    _gh_create(site_urls(owner, name)[0], "public", gh_cmd, out or sys.stdout, first=dev_repo)
    return 0


def _scaffold_push(dest, written, dev_repo, remote_base=DEFAULT_BASE):
    """Commit the scaffold and push it to the PRIVATE dev repo's origin, set one line before; never `publicRepo`, so outside guard (b) (walker E2)."""
    gitrun._git(dest, "init", "-q", "-b", "main")
    gitrun._git(dest, "add", "--", *written)
    gitrun._git(dest, "commit", "-q", "-m", SCAFFOLD_SUBJECT)
    gitrun._git(dest, "remote", "add", "origin", "%s/%s.git" % (remote_base.rstrip("/"), dev_repo))
    gitrun._git(dest, "push", "-q", "-u", "origin", "main")


def create(owner, name, dest=None, person_name=None, site_title=None, remote_base=DEFAULT_BASE,
           gh_cmd="gh", out=None, kind="portfolio"):
    """The private repo, the public repo, the scaffold and its push, in that order; on Windows the public repo is skipped with the one line."""
    out = out or sys.stdout
    check_names(owner, name)
    if kind not in configkeys.SITE_KINDS:
        raise RepoError("the site kind must be one of %s" % ", ".join(configkeys.SITE_KINDS))
    dest = os.path.abspath(dest or "%s-dev" % name)
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        raise RepoError("%s already exists and is not empty; choose a folder that does not exist yet, or empty it" % dest)
    public_repo, preview = site_urls(owner, name)
    dev_repo = _create_private(owner, name, gh_cmd, out)
    skipped = _windows.publish_refusal_rc(WHAT_CREATE_PUBLIC)         # the one line on Windows, None elsewhere
    if skipped is None:
        create_public(owner, name, gh_cmd, out, dev_repo=dev_repo)
    written = scaffold(dest, owner, name, person_name, site_title, kind)
    _scaffold_push(dest, written, dev_repo, remote_base)
    print("scaffolded the starter into %s (%d files), committed and pushed" % (dest, len(written)), file=out)
    print(("the public repo %s was not created here: create it later, from macOS or Linux, with `repos.py create-public --owner %s --name %s`"
           % (public_repo, owner, name)) if skipped is not None else "the public site will be at %s" % preview, file=out)
    return dest


def first_publish(repo, public_url=None, gh_cmd="gh", hooks=None, interval=None, timeout=None,
                  sleep=time.sleep, now=time.time, out=None, dev_origin=None):
    """The starter, once, into an empty public repo. `public_url` and `dev_origin` are test-only seams, never CLI flags. The PUT that set the domain is DROPPED."""
    out = out or sys.stdout
    interval = constants.POLL_INTERVAL if interval is None else interval
    timeout = constants.POLL_TIMEOUT if timeout is None else timeout
    repo = gitrun._toplevel(repo)
    count = gitrun._git(repo, "rev-list", "--count", "HEAD").strip()
    subject = gitrun._git(repo, "log", "-1", "--format=%s", "HEAD").strip()
    if count != "1" or subject != SCAFFOLD_SUBJECT:
        raise RepoError("first-publish only publishes the untouched starter (one commit, \"%s\"); every later publish goes through /site-studio:publish and a review" % SCAFFOLD_SUBJECT)
    if gitrun._git(repo, "status", "--porcelain").strip():
        raise RepoError("the dev repo has uncommitted changes; first-publish publishes the starter as committed")
    cfg = model.load(os.path.join(repo, "site", "site.json"))
    # The one place the target is computed. A null publicRepo raises here, before any clone or gh call.
    _public, pinned, _ref = target.public_target(cfg)
    url = public_url or pinned
    heads = gitrun._git(repo, "ls-remote", "--heads", url, "main").strip()
    if heads:
        raise RepoError("%s already has a main branch; first-publish only fills an empty public repo" % cfg.publicRepo)
    repo, cfg, work, out_dir, result, _note = prepare.prepare(repo)
    try:
        st = staging.stage_and_verify(repo, out_dir, result, url, "First publish: starter site", work)
        if st.commit is None:
            raise RepoError("nothing to publish")
        target.verify_public_target(repo, cfg, st, public_url, dev_origin, gh_cmd)      # guard (b): V1-V4
        pushing.push_and_verify(st, url, result.digest, work, hooks or {}, out)           # -> push_main
    finally:
        shutil.rmtree(work, ignore_errors=True)
    body = json.dumps({"build_type": "legacy", "source": {"branch": "main", "path": "/"}}).encode("utf-8")
    rc, _o, err = gh(["api", "--method", "POST", "repos/%s/pages" % cfg.publicRepo, "--input", "-"], input=body, gh_cmd=gh_cmd)
    if rc != 0 and "409" not in err and "already" not in err.lower():
        raise RepoError("pushed, but Pages could not be enabled: %s; turn GitHub Pages on in the public repo's settings"
                        % (err.strip().splitlines() or ["gh failed"])[-1])
    verdict, last = confirm.poll_pages(cfg.publicRepo, st.commit, interval, timeout, sleep, now)
    if verdict == "published":
        print("published: Pages built %s; the site is at %s" % (st.commit[:12], cfg.site_url()), file=out)
        return constants.EXIT_OK
    if verdict == "errored":
        print("RED: the Pages build errored", file=out)
        return constants.EXIT_RED
    print("AMBER: pushed and verified; Pages has not finished building after %d minutes (last status: %s)"
          % (max(1, int(timeout // 60)), last or "unknown"), file=out)
    return constants.EXIT_AMBER


# ---------------------------------------------------------------- existing-site (dev #857, #854)

EXISTING_NONE, EXISTING_NOT_CHECKED, EXISTING_FOUND, EXISTING_PAGES = 0, 3, 4, 5


def existing_site(dir_, repo=None, gh_cmd="gh", out=None):
    """Is there already a site here? Read-only: `_api("GET", ...)` is its only caller of gh. 0 nothing found, 4 a local site/site.json, 5 a Pages
    site at the repo that answered (named O/R; `adopt.py hand-made` takes it), 3 NOT CHECKED (never read as "nothing here")."""
    out = out or sys.stdout
    local = os.path.join(dir_, "site", "site.json")
    if os.path.isfile(local):
        print("existing-site: a site exists: site/site.json is present in %s" % os.path.abspath(dir_), file=out)
        return EXISTING_FOUND
    if not repo:
        print("existing-site: no site/site.json in %s. The Pages check was not asked (no --repo)."
              % os.path.abspath(dir_), file=out)
        return EXISTING_NONE
    owner, _, name = repo.partition("/")
    try:
        check_names(owner, name)
    except RepoError as e:
        print("NOT CHECKED: %s" % e, file=out)
        return EXISTING_NOT_CHECKED
    names = ["%s/%s" % (owner, name)]
    user_site = "%s/%s.github.io" % (owner, owner)
    if user_site.lower() != names[0].lower():
        names.append(user_site)
    for n in names:
        try:
            r = _api("GET", "repos/%s/pages" % n, gh_cmd=gh_cmd)
        except RepoError as e:
            print("NOT CHECKED: could not ask GitHub about %s: %s" % (n, e), file=out)
            return EXISTING_NOT_CHECKED
        if r.status == 200:
            print("existing-site: a Pages site exists at %s and this folder has no site/site.json: GET repos/%s/pages answered 200 (%s serves GitHub Pages)" % (n, n, n), file=out)
            return EXISTING_PAGES
        if r.status != 404:
            print("NOT CHECKED: GET repos/%s/pages answered %s (%s); this is not a 'no site' answer" % (n, r.status, _one_line(r.message) or "no message"), file=out)
            return EXISTING_NOT_CHECKED
    print("existing-site: no site found under %s (GitHub answered 404 for each; a 404 also means no such repository, or one this login cannot see, so this "
          "is not proof that none exists)" % " or ".join(names), file=out)
    return EXISTING_NONE


# ---------------------------------------------------------------- protect (AM6, AS4)

PROTECT_OK, PROTECT_RED, PROTECT_DIFFERS, PROTECT_NO_PLAN = 0, 1, 3, 5
Resp = collections.namedtuple("Resp", "status data message")
_STATUS_LINE = re.compile(r"\AHTTP/\S+\s+(\d{3})")
_HTTP_IN_ERR = re.compile(r"\(HTTP (\d{3})\)")
_NOT_PROTECTED = re.compile(r"not protected", re.I)
_BOTH = frozenset({"force-push", "deletion"})

CLASSIC_MAIN = rulesets.CLASSIC_MAIN       # the classic fallback lives in rulesets.py (design amendment 1 A3.1), the one canonical copy


def _api(method, path, body=None, gh_cmd="gh"):
    """One `gh api` call; returns Resp(status, data, message). The flag that prints headers puts the status line on stdout (as pages_check does)."""
    argv = ["api", "--method", method, "-H", "Accept: application/vnd.github+json", "--include"]  # retired-terms: ok (a gh flag, not the gmail-multi registry)
    data_in = None
    if body is not None:
        argv += ["--input", "-"]
        data_in = json.dumps(body).encode("utf-8")
    argv.append(path)
    rc, out, err = gh(argv, input=data_in, gh_cmd=gh_cmd)
    status, text = None, out
    m = _STATUS_LINE.match(out.lstrip())
    if m:
        status = int(m.group(1))
        parts = re.split(r"\r?\n\r?\n", out.lstrip(), maxsplit=1)
        text = parts[1] if len(parts) > 1 else ""
    elif rc == 0:
        status = 200
    else:
        m = _HTTP_IN_ERR.search(err)
        if m:
            status = int(m.group(1))
        elif "gh auth login" in err or "not logged" in err.lower():
            raise RepoError("gh is not logged in: run /site-studio:setup first")
        else:
            raise RepoError("gh failed: %s; run `gh auth status` to check the login, then try again" % ((err.strip().splitlines() or ["no answer"])[-1]))
    try:
        data = json.loads(text) if text.strip() else None
    except ValueError:
        data = None
    message = data.get("message") if isinstance(data, dict) and isinstance(data.get("message"), str) else None
    if message is None and rc != 0 and err.strip():
        message = err.strip().splitlines()[-1]
    return Resp(status, data, message)


def _one_line(text):
    return " ".join(str(text or "").split())


def _plan_line(public_repo, message, classic_offered, out):
    """The ONE line printed when this plan refuses the protection (exit 5)."""
    said = _one_line(message) or "no message"
    if classic_offered:
        print("rulesets are not available for %s on this plan (GitHub says: %s). Classic branch protection can block force-push and deletion of main "
              "instead, and nothing else: `repos.py protect --classic` applies it. Without it, protection is not available on this plan; publish is "
              "unaffected." % (public_repo, said), file=out)
    else:
        print("main on %s: not available on this plan; publish is unaffected (GitHub says: %s)" % (public_repo, said), file=out)
    return PROTECT_NO_PLAN


def _refusal(r, what, public_repo, admin_line, out, classic_offered):
    """A refused read or write: plan limit (5), permissions (the admin line), or anything else (1)."""
    if rulesets.plan_unavailable(r.status, r.message):
        return _plan_line(public_repo, r.message, classic_offered, out)
    if r.status in (403, 404):
        print("could not %s: only an admin of %s can do this (GitHub says: %s). %s" % (what, public_repo, _one_line(r.message) or "HTTP %s" % r.status, admin_line), file=out)
        return PROTECT_RED
    print("could not %s: GitHub refused (HTTP %s: %s)" % (what, r.status, _one_line(r.message) or "no message"), file=out)
    return PROTECT_RED


ADMIN_RULESET = "Add it yourself in Settings, then Rules, then Rulesets: target main, restrict deletions, block force pushes, no bypass."
ADMIN_CLASSIC = "Add it yourself in Settings, then Branches: do not allow force pushes or deletions."


def protect(repo, fix=False, classic=False, gh_cmd="gh", out=None):
    """Put the ruleset (or, with `classic`, classic protection) on the public repo's `main`: 0 in place or added, 3 differences, 5 not on this plan, 1 refused."""
    out = out or sys.stdout
    if fix and classic:
        raise RepoError("--fix repairs the ruleset; --classic never replaces protection that exists. Use one or the other")
    headcheck.refuse_if_remote()
    repo = gitrun._toplevel(repo)
    cfg = model.load(os.path.join(repo, "site", "site.json"))
    public_repo = target.public_target(cfg)[0]      # a null publicRepo refuses here (AM9)
    base = "repos/%s" % public_repo

    def api(method, path, body=None):
        return _api(method, path, body, gh_cmd)

    if classic:
        return _protect_classic(public_repo, base, api, out)
    r = api("GET", base + "/rulesets?includes_parents=false&targets=branch")
    if r.status != 200:
        return _refusal(r, "read the rulesets", public_repo, ADMIN_RULESET, out, True)
    listing = r.data if isinstance(r.data, list) else []
    named = [x for x in listing if isinstance(x, dict) and x.get("name") == rulesets.RULESET_NAME]
    if len(named) >= 2:
        print("refused: %d rulesets on %s are named \"%s\" (ids %s). Keep one and remove the others in Settings, then Rules."
              % (len(named), public_repo, rulesets.RULESET_NAME, ", ".join(str(x.get("id")) for x in named)), file=out)
        return PROTECT_RED
    if not named:
        if _windows.publish_refusal_rc(WHAT_PROTECT): return PROTECT_RED       # a write: refused on Windows, as `--fix` is
        w = api("POST", base + "/rulesets", rulesets.canonical_payload())
        if w.status not in (200, 201):
            return _refusal(w, "add the ruleset", public_repo, ADMIN_RULESET, out, True)
        print("added the ruleset that protects main on %s" % public_repo, file=out)
        return PROTECT_OK
    rid = named[0].get("id")
    if not isinstance(rid, int) or isinstance(rid, bool):
        print("refused: the ruleset on %s has no readable id" % public_repo, file=out)
        return PROTECT_RED
    d = api("GET", "%s/rulesets/%d" % (base, rid))
    if d.status != 200:
        return _refusal(d, "read the ruleset", public_repo, ADMIN_RULESET, out, True)
    diffs = rulesets.differences(d.data)
    if not diffs:
        print("already in place: the ruleset that protects main on %s is as it should be" % public_repo, file=out)
        return PROTECT_OK
    for line in diffs:
        print("the site-studio ruleset on %s differs: %s" % (public_repo, line), file=out)
    if not fix:
        print("run repos.py protect --fix to restore it", file=out)
        return PROTECT_DIFFERS
    if _windows.publish_refusal_rc(WHAT_PROTECT): return PROTECT_RED
    w = api("PUT", "%s/rulesets/%d" % (base, rid), rulesets.canonical_payload())
    if w.status not in (200, 201):
        return _refusal(w, "restore the ruleset", public_repo, ADMIN_RULESET, out, True)
    print("restored the ruleset that protects main on %s" % public_repo, file=out)
    return PROTECT_OK


def _classic_summary(protection):
    blocked = rulesets.classic_blocks(protection)
    parts = ["force-push %s" % ("blocked" if "force-push" in blocked else "allowed"),
             "deletion %s" % ("blocked" if "deletion" in blocked else "allowed")]
    needs = rulesets.classic_refusing(protection)
    if needs:
        parts.append("requires " + ", ".join(needs))
    return "; ".join(parts)


def _protect_classic(public_repo, base, api, out):
    """`--classic` (the fallback for a plan without rulesets). A PUT to branches/main/protection REPLACES
    the whole protection, so it is sent only when none exists (or the existing one already says what
    this would say, which needs no write)."""
    path = base + "/branches/main/protection"
    r = api("GET", path)
    if r.status == 200 and isinstance(r.data, dict):
        if rulesets.classic_blocks(r.data) >= _BOTH and not rulesets.classic_refusing(r.data):
            print("already in place: classic branch protection on main of %s already blocks force-push and "
                  "deletion" % public_repo, file=out)
            return PROTECT_OK
        print("refused: main of %s already has classic branch protection (%s), and replacing it would "
              "discard it. Change it yourself in Settings, then Branches." % (public_repo, _classic_summary(r.data)),
              file=out)
        return PROTECT_RED
    if not (r.status == 404 and _NOT_PROTECTED.search(r.message or "")):
        return _refusal(r, "read the protection of main", public_repo, ADMIN_CLASSIC, out, False)
    if _windows.publish_refusal_rc(WHAT_PROTECT): return PROTECT_RED
    w = api("PUT", path, copy.deepcopy(CLASSIC_MAIN))
    if w.status not in (200, 201):
        return _refusal(w, "protect main", public_repo, ADMIN_CLASSIC, out, False)
    print("protected main on %s with classic branch protection: no force-push, no deletion" % public_repo,
          file=out)
    return PROTECT_OK


def build_parser():
    """The CLI. No option here names a URL, a remote or a target: nothing on the command line can
    redirect a push (AM1); test_repos.Cli pins the exact option set of every subcommand."""
    ap = argparse.ArgumentParser(prog="repos.py", allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd")
    sub.required = True
    for n in ("create", "scaffold"):
        p = sub.add_parser(n, allow_abbrev=False)
        p.add_argument("--owner", required=True)
        p.add_argument("--name", required=True)
        p.add_argument("--dest")
        p.add_argument("--person-name")
        p.add_argument("--site-title")
        p.add_argument("--kind", choices=configkeys.SITE_KINDS, default="portfolio")
    c = sub.add_parser("create-public", allow_abbrev=False)
    c.add_argument("--owner", required=True)
    c.add_argument("--name", required=True)
    e = sub.add_parser("existing-site", allow_abbrev=False)
    e.add_argument("--dir", default=".")
    e.add_argument("--repo")
    f = sub.add_parser("first-publish", allow_abbrev=False)
    f.add_argument("--repo", default=".")
    q = sub.add_parser("protect", allow_abbrev=False)
    q.add_argument("--repo", default=".")
    q.add_argument("--fix", action="store_true")
    q.add_argument("--classic", action="store_true")
    return ap


def main(argv=None, **kw):
    rc = platform_check.windows_refusal_rc("repos.py")
    if rc is not None:
        return rc
    args = build_parser().parse_args(argv)
    what = {"create-public": WHAT_CREATE_PUBLIC, "first-publish": WHAT_FIRST_PUBLISH}.get(args.cmd)       # a public write: refused on Windows, one line
    if args.cmd == "protect" and (args.fix or args.classic):
        what = WHAT_PROTECT
    rc = _windows.publish_refusal_rc(what) if what else None
    if rc is not None:
        return rc
    try:
        if args.cmd == "create":
            create(args.owner, args.name, args.dest, args.person_name, args.site_title, kind=args.kind)
        elif args.cmd == "create-public":
            return create_public(args.owner, args.name, **kw)
        elif args.cmd == "scaffold":
            dest = os.path.abspath(args.dest or "%s-dev" % args.name)
            files = scaffold(dest, args.owner, args.name, args.person_name, args.site_title, args.kind)
            print("scaffolded %d files into %s" % (len(files), dest))
        elif args.cmd == "existing-site":
            return existing_site(args.dir, args.repo, **kw)
        elif args.cmd == "protect":
            return protect(args.repo, args.fix, args.classic, **kw)
        elif args.cmd == "first-publish":
            return first_publish(args.repo, **kw)
        else:
            # A dispatch slip must never turn one subcommand into another (dev #857: the old `else` ran first-publish).
            raise RepoError("unknown subcommand %r" % (args.cmd,))
        return 0
    except (RepoError, gitrun.DeployError, diagnostics.SiteConfigError, outcomes.BuildError) as e:
        print("repos refused: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
