"""adoption.handmade -- adopt takes a hand-made GitHub Pages repo (H1, dev 913; design-site-studio-details-import-windows 5.1).

Part of the `adoption` package behind the entry point `adopt.py`. A person whose site is plain files on GitHub Pages has no `site/site.json` and no
builder, so `check`, `inventory` and the old-builder parity cannot read it. `adopt.py hand-made O/N` runs in the private dev repo (new, or one that holds other work but no `site/site.json` and no `site/src/`) and does four things:

  1  reads the Pages configuration, `GET repos/O/N/pages` (`pagesaudit.ghget._get`, GET-only);
  2  refuses every case it cannot reproduce (`domain`), each line naming the file, the reason and the remedy;
  3  fetches the public repo's `main` read-only and records its commit;
  4  copies the files a visitor is served into `site/src/`, commits that, and writes the plan at schema 8 with a `basis`. It writes no `site.json`, pushes nothing,
     and the person's own hand pushes stay the publisher until `apply`.
The verbs after it, for a repo whose plan has a `basis`: `parity` (`served.compare` against the live site), `check` (the plugin's publish checks over the converted files)
and `apply` (the conversion commit, refused while the served parity is not green; it publishes nothing). `adopt.py` dispatches to them; `verbs.py` is not asked.

THE REFERENCE IS WHAT A VISITOR IS SERVED, NOT THE FILES (r1-m2). A custom-kind build expands `{{...}}` tokens, the gates may withhold a file, the plugin adds
`.nojekyll`, `sitemap.xml` and `robots.txt`, and Jekyll changes what the old site served. `adoption.served` therefore fetches the live site URL by URL and compares it
with a build of the copy; the copy is never printed as EQUAL.

THE DOMAIN. The plugin always publishes `.nojekyll`, so it serves files as they are. A repo is accepted only when that is how it is served today:
  - Pages `build_type` is `workflow`, or the source is not `main` at `/`: refused, with why and what to do (the publish pushes `main`).
  - A `.nojekyll` at the root: no Jekyll rule applies, every file is copied but `.nojekyll` itself (the build writes its own), and the measurement decides the rest.
  - No `.nojekyll` (DOCUMENTED: GitHub's "About GitHub Pages and Jekyll" page lists the plugins that are always on, Jekyll's default configuration lists `exclude`
    and `markdown_ext`; read 2026-12-01 by the design's author, not fetched again here): refused are a Markdown file whose stem is not a meta name or that has front
    matter, a README with no `index.html` in its folder (INFERRED from jekyll-readme-index), any file whose first line is `---`, any `.coffee`, `.scss` or `.sass`
    file, and any `_config.*`. NOT refused and left out of the copy, each named, are the files Jekyll never served (`never_served`). A meta-named Markdown file with no
    front matter in a folder that has an `index.html` is copied and measured: the parity fetches it raw and its rendered address expecting 404.
"""

import os
import posixpath
import re
import shutil
import subprocess
import tempfile
from collections import namedtuple

import addresses
from building import running
from configschema import canonical
from pagesaudit import ghget
from pagesaudit.values import GhError

from adoption import plan as planmod, publishchecks, release, served
from adoption.base import PLAN_REL, Refused, git, gitt
from adoption.tree import Tree

MARKDOWN_EXTS = ("md", "markdown", "mkdown", "mkdn", "mkd")             # Jekyll's default `markdown_ext`
# The names jekyll-optional-front-matter leaves alone (README, LICENSE, CONTRIBUTING, CODE_OF_CONDUCT), matched EXACTLY, case included: a spelling outside the list
# (`readme.md`) is refused, the safe side. Source: the plugin's README at https://github.com/benbalter/jekyll-optional-front-matter, as READ by the design's round-2 reviewer
# on 2026-12-01 (design Revision 2, r2-s5); pinned by `tests/adoption/test_handmade.py`.
META_NAMES = ("README", "LICENSE", "CONTRIBUTING", "CODE_OF_CONDUCT")
COMPILED_EXTS = ("coffee", "scss", "sass")
NEVER_SERVED_WHY = "GitHub Pages never served it"
VENDOR_DEFAULTS = ("vendor/bundle/", "vendor/cache/", "vendor/gems/", "vendor/ruby/")
_FRONT = re.compile(rb"\A(?:\xef\xbb\xbf)?---[ \t]*\r?\n")
Domain = namedtuple("Domain", "refusals copy left_out")


def never_served(path):
    """True for a file Jekyll never builds (no `.nojekyll`): a name or a folder starting `_`, `.` or `#` (`.htaccess` is in the default `include`, so it is served), a
    name ending `~`, `Gemfile`, `Gemfile.lock`, `node_modules/` and the four `vendor/` defaults."""
    parts = path.split("/")
    if path in ("Gemfile", "Gemfile.lock") or parts[0] == "node_modules" or path.startswith(VENDOR_DEFAULTS):
        return True
    return any(seg.startswith(("_", "#")) or seg.endswith("~") or (seg.startswith(".") and seg != ".htaccess") for seg in parts)


def _source_refusal(public, config):
    """The one line that refuses a Pages source the plugin cannot take over, or None."""
    if config.get("build_type") == "workflow":
        return ("%s publishes Pages from a workflow, so what visitors are served is that workflow's output and not the files in main; keep the workflow publishing, "
                "use `adopt.py preview` to see the plugin's build of the site, and hand publishing over only once you have your own copy of what the workflow makes" % public)
    if (config.get("branch"), config.get("path")) != ("main", "/"):
        return ("%s publishes Pages from %s:%s; 0.12.0 adopts only a site published from main at the root, because site-studio publishes by pushing main. Keep publishing "
                "it by hand for now, or move your site to main at the root yourself and run this again" % (public, config.get("branch"), config.get("path")))
    return None


def domain(public, config, paths, read):
    """`Domain(refusals, copy, left_out)` for the files `paths` of the public repo's main under the Pages configuration `config` (`read_pages`'s dict); `read(path)` is the
    file's bytes. `refusals` is a list of lines (each names the file, the reason and the remedy; empty means the repo can be taken), `copy` the sorted paths to copy and
    `left_out` the sorted paths Jekyll never served. A refusal of the source is the only line when it is made."""
    why = _source_refusal(public, config)
    if why:
        return Domain([why], [], [])
    paths = sorted(paths)
    if ".nojekyll" in paths:
        return Domain([], [p for p in paths if p != ".nojekyll"], [])
    indexed = set(posixpath.dirname(p) for p in paths if posixpath.basename(p) == "index.html")
    refusals, copy, left = [], [], []
    for p in paths:
        base = posixpath.basename(p)
        stem, ext = (base.rsplit(".", 1) + [""])[:2] if "." in base else (base, "")
        ext, folder = ext.lower(), posixpath.dirname(p)
        if base.startswith("_config."):
            refusals.append("%s configures Jekyll, which site-studio cannot reproduce; keep publishing the site by hand" % p)
        elif never_served(p):
            left.append(p)
        elif ext in COMPILED_EXTS:
            refusals.append("%s is compiled by Jekyll today; commit the compiled .js or .css that your pages use, remove the source from main, push, and run adopt.py hand-made again" % p)
        elif ext in MARKDOWN_EXTS and (stem not in META_NAMES or _FRONT.match(read(p) or b"")):
            refusals.append("%s is served today as a rendered page at %s.html; site-studio publishes files as they are, so a visitor would lose that page. Turn it into an HTML "
                            "page in your repo (or delete it if no visitor needs it), push, and run adopt.py hand-made again" % (p, p.rsplit(".", 1)[0]))
        elif ext in MARKDOWN_EXTS and stem == "README" and folder not in indexed:
            refusals.append("%s is served today as the index page of %s; add an index.html there holding what you want served, push, and run adopt.py hand-made again"
                            % (p, (folder + "/") if folder else "the site"))
        elif _FRONT.match(read(p) or b""):
            refusals.append("%s starts with front matter (---), so Jekyll renders it; remove the front matter if the page does not need Jekyll, push, and run adopt.py "
                            "hand-made again, or keep publishing the site by hand" % p)
        else:
            copy.append(p)
    return Domain(refusals, copy, left)


def read_pages(public, get=None):
    """`{build_type, branch, path, html_url}` from `GET repos/O/N/pages`. Raises Refused for an answer that is not a Pages site."""
    try:
        r = (get or ghget._get)("repos/%s/pages" % public)
    except (GhError, ValueError) as e:
        raise Refused("could not ask GitHub about %s: %s; run `gh auth status`, then try again" % (public, e))
    if r.status != 200 or not isinstance(r.data, dict):
        raise Refused("GET repos/%s/pages answered %s (%s), so there is no Pages site to take; check the name against what `repos.py existing-site` printed"
                      % (public, r.status, " ".join(str(r.message or "no message").split())))
    src = r.data.get("source") if isinstance(r.data.get("source"), dict) else {}
    return {"build_type": r.data.get("build_type"), "branch": src.get("branch"), "path": src.get("path"), "html_url": r.data.get("html_url")}


def fetch_main(public, url=None):
    """`(commit, {path: bytes})` of the public repo's `main`, read-only: a shallow clone into a scratch folder that is removed, never a write to GitHub."""
    tmp = tempfile.mkdtemp(prefix="site-studio-handmade-")
    try:
        git(tmp, "clone", "--quiet", "--depth", "1", "--branch", "main", "--no-tags", url or "https://github.com/%s.git" % public, "clone", timeout=300)
        root, files = os.path.join(tmp, "clone"), {}
        for d, dirs, names in os.walk(root):
            dirs[:] = [x for x in dirs if x != ".git"]
            for n in names:
                full = os.path.join(d, n)
                if os.path.islink(full):
                    raise Refused("%s is a symbolic link, which Pages serves as the file it points to; replace it with the file itself, push, and run adopt.py hand-made again"
                                  % os.path.relpath(full, root).replace(os.sep, "/"))
                with open(full, "rb") as fh:
                    files[os.path.relpath(full, root).replace(os.sep, "/")] = fh.read()
        return gitt(root, "rev-parse", "HEAD"), files
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def site_json_text(basis):
    """The `site/site.json` of the converted site: a custom site that names the public repo (the lowest schema that holds it). Its name and title are the repo's."""
    public = basis["public"]
    raw = {"schema": 2, "engine": "site-studio", "name": public.split("/")[1], "siteTitle": public.split("/")[1], "publicRepo": public,
           "previewUrl": basis["pagesUrl"].rstrip("/"), "domain": None, "cutover": False, "publicEmails": [], "privateTerms": [], "redirects": {}, "budgets": {},
           "siteKind": "custom"}
    return canonical.canonical_text(raw)


def is_hand_made(plan):
    return bool(plan and (plan.get("basis") or {}).get("kind") == "hand-made")


def converted_files(tree, plan):
    """`{path: bytes}` of the converted site, as the build reads it: the copy under `site/src/` at the plan's base and the `site.json` the plan's basis implies."""
    files = dict((p, tree.read(p)) for p in tree.paths() if p.startswith("site/src/"))
    files["site/site.json"] = site_json_text(plan["basis"]).encode("utf-8")
    return files


def run(repo, public, get=None, fetch=None, out=print):
    """`adopt.py hand-made O/N`: the four steps above. Returns None (done) after committing the copy and writing the plan; raises Refused naming what to do."""
    if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
        raise Refused("adopt runs on your own computer, not in a cloud session; open the repo there")
    if not planmod._PUBLIC.match(public or ""):
        raise Refused("the public repo is named owner/name, exactly as `repos.py existing-site` printed it; run `adopt.py hand-made OWNER/NAME` with that name")
    if os.path.exists(os.path.join(repo, "site", "site.json")):
        raise Refused("this repo already has site/site.json, so it is a site-studio site (or an old builder's repo): use `adopt.py check`, or run hand-made in a private repo that holds no site")
    if os.path.exists(os.path.join(repo, "site", "src")):
        raise Refused("this repo already holds a copy (site/src/): run hand-made in a private repo with no site/src/, so the copy and its plan always belong together")
    if git(repo, "rev-parse", "--is-inside-work-tree", check=False).returncode != 0:
        raise Refused("%s is not a git checkout; run adopt from your private dev repo's folder, or pass it with --repo" % repo)
    if git(repo, "status", "--porcelain", "--untracked-files=all").strip():
        raise Refused("the repo has uncommitted changes; commit or discard them first")
    config = read_pages(public, get)
    commit, files = (fetch or fetch_main)(public)
    got = domain(public, config, list(files), lambda p: files[p])      # the whole file: `_FRONT` reads a BOM, trailing blanks and CRLF, more than any short head holds (dev 913)
    if got.refusals:
        raise Refused("%s cannot be adopted as it is (%d reason%s):\n  - %s\nChange the live site so none of these holds, then run `adopt.py hand-made %s` again"
                      % (public, len(got.refusals), "" if len(got.refusals) == 1 else "s", "\n  - ".join(got.refusals), public))
    for p in got.copy:
        full = os.path.join(repo, "site", "src", *p.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(files[p])
    if got.copy:
        listed = b"\0".join(("site/src/" + p).encode("utf-8") for p in got.copy)
        git(repo, "add", "--pathspec-from-file=-", "--pathspec-file-nul", input=listed)
        git(repo, "commit", "-q", "-m", "site-studio: copy of %s at %s (adopt hand-made)" % (public, commit[:7]), "--pathspec-from-file=-", "--pathspec-file-nul",
            input=listed)       # only the copy: whatever else the person has staged stays staged, in no commit (dev 913)
    basis = {"kind": "hand-made", "public": public, "commit": commit, "pagesUrl": config["html_url"] or "https://%s.github.io/%s" % tuple(public.split("/"))}
    if got.left_out:
        basis["notCopied"] = got.left_out
    plan = planmod.empty_plan(gitt(repo, "rev-parse", "HEAD"))
    plan["basis"] = basis
    planmod.save_plan(repo, plan)
    out("adopt hand-made: copied %d file%s of %s at %s into site/src/ (committed here, pushed nowhere; your own hand pushes stay the publisher)"
        % (len(got.copy), "" if len(got.copy) == 1 else "s", public, commit[:7]))
    for p in got.left_out:
        out("not copied: %s (%s)" % (p, NEVER_SERVED_WHY))
    out("plan: %s (schema 8). Next: `adopt.py preview`, then `adopt.py parity`" % PLAN_REL)


# ---- the verbs that follow `hand-made`: parity, check, apply (design 5.1, the ladder of 5.2) --------------------------------------------------------------------


def _plan(repo):
    plan = planmod.load_plan(repo)
    if not is_hand_made(plan):
        raise Refused("this repo has no hand-made plan; run `adopt.py hand-made O/N` first")
    return plan


def _built(repo, plan):
    """`(files, built)`: the converted files of the repo's last commit and the plugin's build of them, refused when the build has a problem."""
    files = converted_files(Tree(repo, "HEAD"), plan)
    built = running.accept(files)
    if built.problems:
        raise Refused("the plugin's build of the copy has %d problem%s, first: %s; fix it in site/src/, commit, and run this again"
                      % (len(built.problems), "" if len(built.problems) == 1 else "s", " ".join(str(built.problems[0]).split())))
    return files, built


def parity(repo, out=print, get=None, fetch=None):
    """`adopt.py parity` for a hand-made site: the plugin's build of the copy against what the live site serves (`served.compare`), after `served.latest_build` has tied the
    live site to the commit the copy was read from. Returns 0 only for `SAME WITH ADDITIONS`; 1 for DIFFERENT and for NOT CHECKED (an unasked address is never a pass)."""
    plan = _plan(repo)
    b = plan["basis"]
    why = served.latest_build(get or ghget._get, b["public"], b["commit"])
    if why:
        out("served parity: %s: %s" % (served.NOT_CHECKED_V, why))
        return 1
    files, built = _built(repo, plan)
    copied = sorted(p[len("site/src/"):] for p in files if p.startswith("site/src/"))
    rows = served.compare(built.output, copied, b.get("notCopied", []), b["pagesUrl"], fetch)
    for line in served.lines(rows):
        out(line)
    return 0 if served.verdict(rows) == served.SAME_PLUS else 1


def check(repo, out=print):
    """`adopt.py check` for a hand-made site: the plugin's own publish checks over the converted files (nothing is written, the network is not asked)."""
    plan = _plan(repo)
    files = converted_files(Tree(repo, "HEAD"), plan)
    work = tempfile.mkdtemp(prefix="site-studio-handmade-check-")
    try:
        res = publishchecks.offline(files, None, work)
        lines = publishchecks.block_lines(res)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    out(("adopt check: %s can be converted, but the publish would refuse it: %d finding(s)" % (plan["basis"]["public"], len(res.findings)))
        if res.blocks else "adopt ok: %s can be converted" % plan["basis"]["public"])
    for line in lines:
        out(line)
    return 1 if res.blocks else 0


def apply(repo, date, dry_run, out=print, get=None, fetch=None):
    """`adopt.py apply` for a hand-made site: the conversion commit, refused while the served parity is not `SAME WITH ADDITIONS`. It commits `site/site.json` and the record
    of the addresses no visitor could reach (`release.record_files`) to the repo's current branch, which `hand-made` found clean, and publishes NOTHING: the person's own
    hand pushes stay the publisher until `/site-studio:deploy` (which asks first) takes over. `--dry-run` lists the commit and writes nothing."""
    plan = _plan(repo)
    quiet = []
    if parity(repo, quiet.append, get, fetch) != 0:
        raise Refused("apply is refused while your live site and the plugin's build differ or could not be compared:\n  %s" % "\n  ".join(quiet))
    files, built = _built(repo, plan)
    tree = Tree(repo, "HEAD")
    write = dict(files, **release.record_files(tree, files, plan, produced=built.output))
    paths = sorted(p for p in write if p == "site/site.json" or p == addresses.RECORD_REL)
    if dry_run:
        out("adopt dry run (hand-made): would commit %s; nothing was written or published" % ", ".join(paths))
        return
    for p in paths:
        full = os.path.join(repo, *p.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(write[p])
    listed = b"\0".join(p.encode("utf-8") for p in paths)
    git(repo, "add", "--pathspec-from-file=-", "--pathspec-file-nul", input=listed)
    git(repo, "commit", "-q", "-m", "site-studio: adopt %s as a site-studio site (%s)" % (plan["basis"]["public"], date), "--pathspec-from-file=-", "--pathspec-file-nul",
        input=listed)       # only these two files: whatever else the person has staged stays staged, in no commit (dev 913)
    out("adopt completed (hand-made): committed %s to this repo; nothing was published, and your own hand pushes to %s stay the publisher until you run /site-studio:deploy"
        % (", ".join(paths), plan["basis"]["public"]))


def dispatch(repo, args):
    """The hand-made flow's share of `adopt.py`'s verbs: `hand-made O/N`, and `check`, `parity` and `apply` on a repo whose plan has a hand-made basis. Returns the exit code, or
    None when the verb is not this flow's (an old-builder repo goes on to `verbs.py` and `apply.py` as before)."""
    if args.cmd == "hand-made":
        run(repo, args.public)
        return 0
    if args.cmd not in ("check", "parity", "apply") or not is_hand_made(planmod.load_plan(repo)):
        return None
    if args.cmd == "check":
        return check(repo)
    if args.cmd == "apply":
        apply(repo, args.date, args.dry_run)
        return 0
    if args.accept:
        raise Refused("a hand-made site has nothing to accept: its parity is measured against your live site; run `adopt.py parity` to see whether it is the same")
    return parity(repo)
