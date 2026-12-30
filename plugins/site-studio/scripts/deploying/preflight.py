"""deploying.preflight -- `deploy.py --preflight OUT`: the dry run's refusal set, read-only, against a build someone else made
(R3N-9, R3N-13). Prints each row as it is answered, one JSON line each (`{"v": 1, "row": {...}}`), then ONE JSON object of causes, and
exits 1 when any BLOCKS. A reader that has to stop waiting (adopt's 180 s) keeps the rows already printed; only the rest are NOT CHECKED
(dev 1068, design 1.2). A gate cause carries its `findings` (`[{family, path, message}]`), so the reader lists them and not only their
families; `preflight` stays version 1 with that member added (its only reader is this plugin). Every git call runs without hooks or a
file-system monitor (`quiet_git`), in a clone of depth one: the guard reads main's paths and tree, and V4's ancestry test answers on one
commit of history (`test_deploy_preflight`, dev 1068 U-6). The last row asks what the index of that clone would hold if the build were
staged (`staging.staged_mismatch`): no commit is made, so no signature and no identity; when it holds, `{"v": 1, "ran": "staging"}` is printed, so a
check that passed is told apart from one that was never asked.
"""
import addresses
import github_url
import json
import os
import shutil
import sys
import tempfile
from configschema import diagnostics, model
from deploying.gates import _gate_findings
from deploying.addressguard import check_pages_source, read_pages
from deploying.clone import clone_public, public_paths
from deploying.constants import EXIT_OK, EXIT_RED
from deploying.gitrun import DeployError, NotChecked, _git, _toplevel, quiet_git
from deploying.rootaddress import domain_not_saved
from deploying.staging import staged_mismatch
from deploying.target import check_not_dev_repo, check_public_repo, check_push_url, public_target


def read_left_out(path):
    """`(left_out, why)` for `--left-out FILE`: the build's `left_out_media`, one JSON object {output path: repo path} (0.11.0: media no page
    uses, withheld), and None for `why`; or None and the sentence that says the file is not that. Strict: a stale or hand-written file never reads
    as an empty list, and the caller (`deploy.py`) makes it a usage error naming the file."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError) as e:
        return None, ("--left-out %s cannot be read (%s); it is the JSON object {output path: repo path} the build's left_out_media holds: leave the "
                      "flag out, or write the file again from a build" % (path, e.__class__.__name__))
    if not isinstance(d, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in d.items()):
        return None, ("--left-out %s must hold one JSON object whose keys and values are text ({output path: repo path}): leave the flag out, or "
                      "write the file again from a build" % path)
    return d, None


def run_preflight(out_dir, repo, tree=None, public_url=None, dev_origin=None, gh="gh", out=None, left_out=None):
    """The dry run's refusal set, read-only, against a build someone else made (module docstring, PREFLIGHT).
    Never raises for a cause: every refusal and every unanswered read becomes a row of the printed object. `left_out` is the build's
    `left_out_media` ({output path: repo path}, from `--left-out`): an address the public site serves that the build lacks only because
    no page uses the file is then the `publish/release` cause (a release the person approves), not `publish/address`; without it every
    dropped path is `publish/address`, as in 0.10.0."""
    with quiet_git():
        return _run_preflight(out_dir, repo, tree, public_url, dev_origin, gh, out or sys.stdout, left_out)


def _run_preflight(out_dir, repo, tree, public_url, dev_origin, gh, out, left_out=None):
    repo = _toplevel(repo)
    tree = os.path.abspath(tree or repo)
    out_dir = os.path.abspath(out_dir)
    if not os.path.isdir(out_dir):
        raise DeployError("%s is not a built output folder; build the site, then pass its folder" % out_dir)
    causes = []

    def cause(name, state, detail, findings=None):
        row = {"cause": name, "state": state, "detail": detail}
        if findings is not None:
            row["findings"] = findings
        causes.append(row)
        print(json.dumps({"v": 1, "row": row}, sort_keys=True), file=out)
        out.flush()
    try:
        cfg = model.load(os.path.join(tree, "site", "site.json"))
    except (diagnostics.SiteConfigError, OSError) as e:
        raise DeployError("cannot read site/site.json in %s: %s; point --tree at the folder that holds it" % (tree, e))
    build_paths = []
    for dirpath, _dirs, names in os.walk(out_dir):
        for name in names:
            build_paths.append(os.path.relpath(os.path.join(dirpath, name), out_dir).replace(os.sep, "/"))
    build_paths.sort()
    # the gates, offline, on the output as built
    found, why = _gate_findings(out_dir, tree)
    if why:
        cause("env/gates", "not-checked", "NOT CHECKED: %s, so the publish gates did not run" % why)
    for fam in sorted(set(f["family"] for f in found)):
        cause("publish/gate/%s" % fam, "blocks", "the %s gate has findings on this build; run check_site.py on it" % fam,
              [f for f in found if f["family"] == fam])
    # the publish target: no publicRepo, V1, V2, V3
    try:
        public_repo, pinned, _ref = public_target(cfg)
    except DeployError as e:
        cause("env/public-target", "blocks", str(e))
        return _print_preflight(causes, out)
    url = public_url or pinned
    dev_slug = None
    try:
        check_not_dev_repo(repo, public_repo, dev_origin)
        dev_slug = github_url.slug(dev_origin if dev_origin is not None else _git(repo, "remote", "get-url", "origin").strip())
    except github_url.GithubUrlError:
        pass
    except NotChecked as e:
        cause("env/public-target", "not-checked", "NOT CHECKED: %s" % e)
    except DeployError as e:
        cause("env/public-target", "blocks", str(e))
    try:
        check_public_repo(public_repo, gh)
    except NotChecked as e:
        cause("env/public-target", "not-checked", "NOT CHECKED: %s" % e)
    except DeployError as e:
        cause("env/public-target", "blocks", str(e))
    # which tree Pages serves: the public repo's, then the dev repo's own (a dev repo that serves Pages blocks)
    pages_readable, seen = True, []
    try:
        check_pages_source(public_repo, gh, seen)
    except NotChecked as e:
        pages_readable = False
        cause("env/pages-source", "not-checked", "NOT CHECKED: %s" % e)
    except DeployError as e:
        cause("publish/pages-workflow", "blocks", str(e))
    if dev_slug:
        try:
            if read_pages(dev_slug, gh) is not None:
                cause("publish/serves-dev-repo", "blocks", "the dev repo %s serves a Pages site itself, so the old "
                      "setup publishes from the repo that holds your source; move the source to a new private repo "
                      "and keep only the published site in %s, then run adopt again" % (dev_slug, public_repo))
        except NotChecked as e:
            if pages_readable:
                cause("env/pages-source", "not-checked", "NOT CHECKED: the dev repo's own Pages was not read (%s)" % e)
    # the address guard, against a fresh clone of the public repo
    work = tempfile.mkdtemp(prefix="ss-preflight-")
    try:
        clone = os.path.join(work, "public")
        try:
            had_head = clone_public(url, clone, depth=1)
        except DeployError as e:
            cause("env/public-target", "not-checked", "NOT CHECKED: the public repo was not cloned (%s)" % e)
            return _print_preflight(causes, out)
        try:
            check_push_url(clone, url)
        except DeployError as e:
            cause("env/public-target", "blocks", str(e))
        if had_head:
            try:
                record = addresses.read_record_file(tree)
            except addresses.AddressError as e:
                cause("publish/address", "blocks", str(e))
            else:
                again = addresses.reserved(build_paths, record)       # 0.12.0 (dev 1107): the guard's first question, a release the build serves again
                if again:
                    cause("publish/reserve", "blocks", addresses.reserve_text(again, record))
                other, unused = addresses.split_dropped(addresses.dropped(public_paths(clone), build_paths, record), left_out)
                if other:
                    cause("publish/address", "blocks", addresses.refusal(other, sorted(cfg.redirects)))
                if unused:
                    cause("publish/release", "blocks", addresses.release_text(unused, left_out, adopt=True))      # `--left-out` is adopt's: it never runs `deploy.py drop`
            refusal, _notes = domain_not_saved(cfg, seen[0], out_dir, build_paths) if seen else (None, [])       # dev 1274: asked with the settings read above
            if refusal:
                cause("publish/domain-not-set", "blocks", refusal)
        try:
            mismatch = staged_mismatch(clone, out_dir, build_paths, had_head, getattr(cfg, "siteKind", "portfolio"), work)
        except (DeployError, OSError) as e:
            cause("publish/staging", "not-checked", "NOT CHECKED: the staged tree was not read from the clone (%s)" % e)
        else:
            if mismatch:
                cause("publish/staging", "blocks", mismatch)
            else:                      # a check that passes is no row; the reader is told it ran, so it never reads "no row" as "not asked"
                print(json.dumps({"v": 1, "ran": "staging"}), file=out)
                out.flush()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return _print_preflight(causes, out)


def _print_preflight(causes, out):
    print(json.dumps({"v": 1, "causes": causes}, sort_keys=True), file=out)
    return EXIT_RED if any(c["state"] == "blocks" for c in causes) else EXIT_OK
