"""deploying.drop -- `deploy.py drop <path>... --reason TEXT`: release published addresses on purpose (design section 8 A1).
It records them in `.site-studio/addresses.json`, writes `site.json` at the schema that then needs, commits those two
paths and publishes nothing. `deploy.py drop --undo <path>...` (`run_undo`, 0.12.0, dev 1107) ends a release the build now serves again.
"""
import addresses
import sys
from building import gitfiles, outcomes, running
from configschema import diagnostics, model
from deploying.addressguard import live_domain_text, read_pages
from deploying.constants import EXIT_OK, EXIT_RED
from deploying.gitrun import DeployError, _git, _toplevel


def record(files, cfg, paths, reason, before, verify=True, undo=()):
    """`(record_text, site_json_text)` for releasing `paths` on top of the record `before`, or `(None, None)` when every path is released
    already: the middle of `run_drop`, which writes nothing, and the one function `adoption.release.record_files` calls, so the record `adopt.py
    apply` commits and the one the publish checks read are the same bytes (design-site-studio-adopt-friction 4.1). It is `addresses.merge`, then
    `addresses.site_json_text` (the schema the tree then needs), then, when `verify`, the build of the tree with both (a tree the build would
    refuse once the record exists raises `DeployError`). `files` is the tree {path: bytes}, `cfg` its parsed `site/site.json`. `adopt` passes
    `verify=False`: it builds the converted tree itself, with the record in it, in the checks that follow. `undo` (0.12.0, dev 1107) is the paths
    whose earlier release ENDS in the same record (`addresses.merge(undo=)`), for a caller that releases and ends in one write."""
    after = addresses.merge(before, dropped=[(p, reason) for p in sorted(set(paths))], undo=sorted(set(undo)))
    if after == before:
        return None, None
    text = addresses.dump(after)
    site_json = addresses.site_json_text(cfg, files, text)
    if verify:
        tree = dict(files)
        tree["site/site.json"] = site_json.encode("utf-8")
        tree[addresses.RECORD_REL] = text.encode("utf-8")
        acc = running.accept(dict((k, v) for k, v in tree.items() if k.startswith(("site/", "content/"))))
        if acc.problems:
            raise DeployError("the site would not build once the address record exists (%s); fix that first, "
                              "then run drop again" % acc.problems[0].line())
    return text, site_json


def run_drop(repo, paths, reason, out=None, gh="gh"):
    """`deploy.py drop <path>... --reason TEXT` (design section 8 A1). Records each path as released in
    `.site-studio/addresses.json`, writes `site.json` at the schema that then needs (4: the guard reason, so every
    0.3.x install refuses the tree), and COMMITS those two paths and nothing else. It publishes nothing and asks
    nothing: the next dry run lists the released addresses and the publish ask names them. It refuses, writing
    nothing, on a dirty `site/`, `content/` or `.site-studio/`, a tree below schema 3 or holding a part name schema
    4 fixes (the raise-schema pre-write check, R2-3), a path that is not an output path, and a tree the build would
    refuse once the record exists. A cloud session is NOT refused (R2-6): this is a content edit. `CNAME` alone asks GitHub first (one GET): it is
    refused while Pages has a domain saved, and when the question is not answered (dev 1293)."""
    out = out or sys.stdout
    reason = (reason or "").strip()
    if not reason or "\n" in reason:
        raise DeployError("--reason needs one line saying why the address is released (a visitor or a search "
                          "result may still use it)")
    try:
        repo = _toplevel(repo)
        for path in paths:
            addresses.check_path(path, "the path")
        addresses.require_clean(repo)
        files = gitfiles._disk_files(repo)
        raw = files.get("site/site.json")
        if raw is None:
            raise DeployError("site/site.json is not in this folder; run this inside the dev repo")
        cfg = model.parse_text(raw.decode("utf-8", "replace"))
        live = live_domain_text(paths, read_pages(cfg.publicRepo, gh)) if "CNAME" in paths and cfg.publicRepo else None
        if live:
            raise addresses.AddressError(live)
        addresses.check_prewrite(cfg, files)
        before = addresses.read_record_file(repo)
        text, site_json = record(files, cfg, paths, reason, before)
        if text is None:
            print("nothing to record: %s already released" % ", ".join(sorted(set(paths))), file=out)
            return EXIT_OK
    except (addresses.AddressError, outcomes.BuildError, diagnostics.SiteConfigError) as e:
        raise DeployError(str(e))
    addresses.write_text(repo, addresses.RECORD_REL, text)
    addresses.write_text(repo, "site/site.json", site_json)
    new = sorted(set(paths) - set(d["path"] for d in before["dropped"]))
    _git(repo, "add", "--", addresses.RECORD_REL, "site/site.json")
    _git(repo, "commit", "-q", "-m", "site-studio: release %d published address%s" % (
        len(new), "" if len(new) == 1 else "es"), "--", addresses.RECORD_REL, "site/site.json")
    print("released %d published address%s, committed (%s and site/site.json):"
          % (len(new), "" if len(new) == 1 else "es", addresses.RECORD_REL), file=out)
    for path in new:
        print("  ! %s (%s)" % (path, reason), file=out)
    print("nothing is published yet. Push this commit to the main branch (a pull request merge), run the dry run, "
          "which lists these addresses, then confirm.", file=out)
    return EXIT_OK


def run_undo(repo, paths, out=None):
    """`deploy.py drop --undo <path>...` (0.12.0, dev 1107): END the release of each path. A release stands for one withdrawal, so when the build
    serves a released address again (a page names it, or `publishMedia` lists it) the publish stops with a `ReserveAsk` until the entry is gone
    from `.site-studio/addresses.json`; this removes it, and COMMITS that one path and nothing else. `site/site.json` is not rewritten: removing an
    entry never lowers the schema the record needs, and the record file stays (it may now list nothing). Refuses, writing nothing, on a dirty
    `site/`, `content/` or `.site-studio/`, a path that is not an output path, and a path the record does not hold (`addresses.merge` says which).
    Like `run_drop` it publishes nothing and asks nothing: the next dry run no longer stops on those paths. A refusal is PRINTED here, as `deploy.py`
    prints `run_drop`'s (`drop refused: ...`), and returns `EXIT_RED`: this command is not on the publish path `adopt.py apply` runs, so it raises
    nothing that `adoption.publishfixes.STOPS` would have to count."""
    out = out or sys.stdout
    ended = sorted(set(paths))
    try:
        repo = _toplevel(repo)
        for path in ended:
            addresses.check_path(path, "the path")
        addresses.require_clean(repo)
        text = addresses.dump(addresses.merge(addresses.read_record_file(repo), undo=ended))
    except addresses.AddressError as e:
        print("drop refused: %s" % e, file=out)
        return EXIT_RED
    addresses.write_text(repo, addresses.RECORD_REL, text)
    _git(repo, "add", "--", addresses.RECORD_REL)
    _git(repo, "commit", "-q", "-m", "site-studio: end the release of %d published address%s" % (
        len(ended), "" if len(ended) == 1 else "es"), "--", addresses.RECORD_REL)
    print("ended the release of %d published address%s, committed (%s):"
          % (len(ended), "" if len(ended) == 1 else "es", addresses.RECORD_REL), file=out)
    for path in ended:
        print("  ! %s" % path, file=out)
    print("nothing is published yet. Push this commit to the main branch (a pull request merge), run the dry run, then confirm.", file=out)
    return EXIT_OK
