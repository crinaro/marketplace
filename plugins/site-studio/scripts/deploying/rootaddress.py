"""deploying.rootaddress -- the addresses that work only once GitHub serves the site at its domain (design-site-studio-handmade-sites section 5,
dev 1274; the cause `publish/domain-not-set`, a person's, never filed).

`site.json` `cutover: true` says the site is served at the root of `domain`, and the build and the gate read a `/` link so. GitHub does it only
once the domain is saved under Settings, Pages. Until then Pages serves `<owner>.github.io/<repo>/`, where every `/` link breaks, and so does
every relative link to another site's path. An account's own site is at a root either way, so it is never asked.

STABLE SIGNATURES. `pages` is the decoded Pages settings (`addressguard.read_pages`), or None when nothing is served yet (Pages is off, or the
public repo is empty). `out_dir` and `files` are a built output folder and its paths.

  domain_not_saved(cfg, pages, out_dir, files) -> (refusal or None, [note]): the one question, for the dry run, confirm and `--preflight`. What
      counts towards the refusal: every address 0.18.0's gate refused; from schema 13 also a carried page's and one in a place the gate does not
      read. Below 13 those last are a note, because 0.18.0 published them. With `pages` None there is no refusal, only a note.
  check_domain_saved(...)     the same, raising the refusal; returns the notes (`staging.stage_and_verify` keeps them as `Staged.root_notes`).
"""

import os

from building import declared
from configschema.othersites import is_account_repo
from deploying.gitrun import DeployError
from sitechecks import linknotes


def _texts(out_dir, files):
    held = {}
    for rel in files:
        if rel.lower().endswith(declared.TEXT_EXTS):
            with open(os.path.join(out_dir, *rel.split("/")), "rb") as fh:
                held[rel] = fh.read()
    return declared.texts(held)


def _saved(cfg, pages):
    name = pages.get("cname") if pages else None
    return name.strip().lower() if isinstance(name, str) else ""


def domain_not_saved(cfg, pages, out_dir, files):
    """See the module docstring."""
    if cfg.cutover is not True or is_account_repo(cfg.publicRepo):
        return None, []
    saved = _saved(cfg, pages)
    if saved == cfg.domain.lower():
        return None, []
    links = linknotes.needs_root(_texts(out_dir, files), set(files), cfg)
    counted = [(l.page, l.url) for l in links if l.refused or cfg.schema >= 13]
    others = [(l.page, l.url) for l in links if not (l.refused or cfg.schema >= 13)]
    if pages is None:
        counted, others = [], counted + others
    owner, _sep, name = (cfg.publicRepo or "").partition("/")
    now = "GitHub %s, so it serves the site at %s.github.io/%s/, where they break" % (
        "has %s saved as the domain" % declared.shown(saved) if saved else "has no domain saved", owner, name)
    if pages is None:
        now = "nothing is served from %s yet" % cfg.publicRepo
    save = "save %s under Settings, Pages, Custom domain" % cfg.domain

    def said(found):
        return "%s only at the root of %s (%s)" % (declared.plural(len(found), "address works", "addresses work"), cfg.domain, declared.listed(found))
    notes = []
    if others:
        notes.append("%s: %s; %s" % (said(others), now, save))
    return ("%s: %s; %s, then run the dry run again" % (said(counted), now, save) if counted else None), notes


def check_domain_saved(cfg, pages, out_dir, files):
    """See the module docstring."""
    refusal, notes = domain_not_saved(cfg, pages, out_dir, files)
    if refusal:
        raise DeployError(refusal)
    return notes
