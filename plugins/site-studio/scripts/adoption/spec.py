"""adoption.spec -- the capability spec (`spec/capabilities.json`) and the table of conversion classes.

Part of the `adoption` package behind the entry point `adopt.py`.
"""

import json
import os
import re

from adoption.base import PLUGIN

SPEC_PATH = os.path.join(PLUGIN, "spec", "capabilities.json")
# The classes of conversion `converted_site_files` makes (design-site-fidelity section 5.0.1). GENERAL follows
# from site-studio's own model, whatever the site came from; TEMPLATE follows from the conventions of the
# template site-studio replaces and is offered as mechanical only when `template_fingerprint` holds. P1 runs
# each class alone, so a class is named here, once.
CONVERSION_CLASSES = (
    ("normalise", "GENERAL", "site.json values: a clone URL as owner/name, a previewUrl without its slash"),
    ("redirectKeys", "GENERAL", "site.json redirect keys and targets without their trailing slash (the same URLs are served)"),
    ("labels", "GENERAL", "[key, label] pairs in site.json as a labels map"),
    ("redirects", "GENERAL", "meta-refresh pages as site.json redirects"),
    ("redirectBoiler", "GENERAL", "meta-refresh pages with head boilerplate as site.json redirects (drops the boilerplate)"),
    ("layout", "GENERAL", "content folders with no page.md, moved to _<name> or given a page.md"),
    ("tokens", "GENERAL", "the template's local tokens as the build's own tokens"),
    ("viewKeys", "GENERAL", "a portfolio's `view` the plugin does not model (such as roles) removed, so its index is the plugin's grid"),
    ("navTokens", "GENERAL", "the nav token inside the person's own <nav> wrapper as the links-only token {{navLinks}}"),
    ("personName", "GENERAL", "site.json `name`, when it is a domain or repository name, as the name on the resume"),
    ("resumePdfName", "GENERAL", "the resume PDF renamed to the name the old builder published it under"),
    ("archive", "GENERAL", "files nothing builds or reads, moved under archive/ (design 8 FA)"),
    ("draft", "GENERAL", "a piece the old builder did not publish, marked draft: true"),
    ("pieces", "TEMPLATE", "piece files named work.md renamed index.md"),
    ("pageFiles", "TEMPLATE", "home.md and about.md renamed index.md in their folders"),
    ("viewNames", "TEMPLATE", "a portfolio's `view: movement` (the template's numbered steps) as `view: steps`, the plugin's own"),
    ("pieceKeys", "TEMPLATE", "piece front-matter keys the template names differently (tilePhoto, summary) as the build's own (cover, teaser)"),
    ("blocks", "TEMPLATE", "the template's tile:, quote, video: and image lines as the plugin's block containers"),
    ("references", "TEMPLATE", "a reference's template keys (myRole, captured_from) as the plugin's (role, fetched)"),
    ("homeKeys", "TEMPLATE", "the home page's template keys (headline, intro, stats, quote, linkedin ...) as the plugin's"),
    ("resumeHeader", "TEMPLATE", "the resume's name, headline and linkedin as title, tagline and links"),
    ("resumeFields", "TEMPLATE", "other resume front-matter fields as body paragraphs"),
)
# A conversion that is `you decide` BY ITS NATURE (design-site-fidelity sections 5.5 and 5.6): it changes what a
# visitor reads, so it is never `apply fixes this`, whatever parity says. `adopt.py convert <class>` is the
# one-command default the person may choose; without it apply leaves the page as written. Parity builds the tree
# apply WILL make (`check_only`), so a chosen class is measured and the difference is named in its row. `viewKeys`
# (a portfolio `view` the plugin does not model, such as the template's roles index) is one: the build refuses the
# key, the site stays on the person's builder, and choosing it measures what the plugin's grid would change.
OPT_IN_CLASSES = ("redirectBoiler", "resumeFields", "viewKeys")
# A class that is `apply fixes this` only on a MEASURED P2 (design-movement-view 6.2): never because there is no local build to
# measure against (`NOT APPLICABLE`), which `decide_conversions` otherwise lets through. `viewNames` changes a portfolio's index.
MEASURED_ONLY_CLASSES = ("viewNames",)
# The head elements a meta-refresh page may carry and still be a redirect (design-site-fidelity section 5.6): the
# plugin's own redirect page drops them, so converting is `you decide`.
HEAD_BOILERPLATE_LINKS = ("icon", "shortcut icon", "apple-touch-icon", "mask-icon", "manifest", "stylesheet")
HEAD_BOILERPLATE_METAS = ("theme-color", "color-scheme")

# A conversion P1 holds back because the person's builder cannot read the new form is a LOCAL step in their repo (dev 1086, design 9.1): `check` and
# `parity` name the builder file, the key, the old and the new form, and that the builder's output must stay the same (which P1 then measures). Every
# class of CONVERSION_CLASSES is in exactly one of the two tables: a class added to neither is red (`test_held_conversion_local.EveryClassHasAForm`).
# LOCAL_FORMS = {class: (key, old form, new form, where the person writes the new form)}: a key a builder reads in two forms.
LOCAL_FORMS = {
    "labels": ("work.meta", "[key, label] pairs", "plain keys + work.labels.meta", "site/site.json"),
    "viewNames": ("view", "the word movement", "the word steps", "each portfolio's content/<portfolio>/page.md"),
}
# NO_LOCAL_FORM = {class: why no local step is offered}: there is no one key a builder reads in an old and a new form, or the change is the person's call.
NO_LOCAL_FORM = {
    "normalise": "only the spelling of a value changes (a clone URL, a previewUrl's slash); no key takes a new form",
    "redirectKeys": "the same keys, spelled without the trailing slash; no key takes a new form",
    "redirects": "a meta-refresh page becomes a site.json entry, so the page the builder copied goes away rather than being read in a new form",
    "redirectBoiler": "the redirect page's head boilerplate is dropped, which is the person's call (`you decide` by its nature), not a form to learn",
    "layout": "folders move or gain a page.md: `adopt.py folder` decides each, so no single key changes",
    "tokens": "the template's local tokens are rewritten in the page templates, which no builder key holds",
    "viewKeys": "a view the plugin does not model is removed, which is the person's call (`you decide` by its nature), not a form to learn",
    "navTokens": "a token inside the person's own <nav> wrapper is rewritten in the page templates, which no builder key holds",
    "personName": "a value in site.json becomes the name on the resume; the key is the same",
    "resumePdfName": "a file is renamed to the name the old builder published it under; no key takes a new form",
    "archive": "files nothing builds or reads move under archive/; the builder reads none of them",
    "draft": "a piece the old builder did not publish is marked draft: true, which the old builder never read",
    "pieces": "the template's piece file name is changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new one",
    "pageFiles": "the template's page file names are changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new ones",
    "pieceKeys": "the template's piece front-matter keys are changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new ones",
    "blocks": "the template's block lines are changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new ones",
    "references": "the template's reference keys are changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new ones",
    "homeKeys": "the template's home keys are changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new ones",
    "resumeHeader": "the template's resume header keys are changed at takeover, when site-studio becomes the publisher (`takeover_class`), so the kept builder is not asked to read the new ones",
    "resumeFields": "other resume front-matter fields become body paragraphs, which is the person's call (`you decide` by its nature), not a form to learn",
}
_SCRIPT = re.compile(r"(?:file://)?([^\s'\"`()<>;,]+\.(?:mjs|cjs|js))(?![A-Za-z0-9_])")


def _inside(repo, path):
    """`path` as a repo-relative posix path when it resolves inside `repo` (real paths: `commonpath([realpath(repo), realpath(path)]) ==
    realpath(repo)`, so a sibling folder that shares the repo's name as a prefix is outside, and a repo reached through a symlink is not), else None."""
    root = os.path.realpath(repo)
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(root, path))
    try:
        if os.path.commonpath([root, full]) != root:
            return None
    except ValueError:                                  # another drive
        return None
    rel = os.path.relpath(full, root)
    return None if rel == "." or rel == ".." or rel.startswith(".." + os.sep) else rel.replace(os.sep, "/")


def builder_in_repo(fail, repo):
    """The builder file `fail` (P1's failure line) names, repo-relative, only when it resolves inside `repo` (design 9.1, dev 1086): a path of the person's
    machine never enters a row `check`, `parity` and `report --file` print. A file under node_modules is a dependency, not the builder. None when none does."""
    for m in _SCRIPT.finditer(fail or ""):
        rel = _inside(repo, m.group(1)) if repo else None
        if rel and "node_modules" not in rel.split("/"):
            return rel
    return None


def local_step_line(cls, builder=None):
    """The one line that says a held conversion is a LOCAL step (design 9.1): `builder` is the repo-relative builder file, or None when the failure line
    names none inside the repo and the caller has no entry to give."""
    key, old, new, where = LOCAL_FORMS[cls]
    return ("LOCAL STEP, in your repo (not a plugin fault): your builder%s reads %s as %s and fails on %s. Make it read the new form too, write the new "
            "form yourself in %s, and keep its output the same: `adopt.py parity` measures that (P1), and then nothing is left to convert for %s."
            % ((" (%s)" % builder) if builder else "", key, old, new, where, cls))


class Spec(object):
    def __init__(self, data):
        self.data = data
        th = data["thresholds"]
        self.match = th["match"]
        self.gap = th["ambiguousGap"]
        self.residual_max = th["residualMax"]
        self.caps = data["capabilities"]
        self._rx = {}

    def rx(self, pattern):
        r = self._rx.get(pattern)
        if r is None:
            r = self._rx[pattern] = re.compile(pattern, re.I | re.M)
        return r


def load_spec(path=None):
    with open(path or SPEC_PATH, "r", encoding="utf-8") as fh:
        return Spec(json.load(fh))


def _sig_found(spec, sig, text, base):
    target = base if sig.get("name") else text
    for p in sig["any"]:
        if spec.rx(p).search(target):
            return True
    return False


def _applicable(cap, kind, base):
    if kind not in cap["kinds"]:
        return False
    files = cap.get("files")
    if files and not any(re.search(f, base, re.I) for f in files):
        return False
    return True


def score_capability(spec, cap, text, base):
    total = sum(s["weight"] for s in cap["signals"])
    got = 0
    found = []
    for s in cap["signals"]:
        if _sig_found(spec, s, text, base):
            got += s["weight"]
            found.append(s["id"])
    return (got / float(total) if total else 0.0), found
