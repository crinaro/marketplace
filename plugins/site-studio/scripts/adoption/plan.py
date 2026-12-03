"""adoption.plan -- the plan file (`.site-studio/adopt-plan.json`): a strict parser, carrying a decision across a moved basis.

Part of the `adoption` package behind the entry point `adopt.py`. Documentation that was in `adopt.py`'s docstring about this module's code:

THE PLAN (`.site-studio/adopt-plan.json`, a strict parser) holds only the person's decisions: per
file, remove or keep; which residual units are person data or kept behaviour; whether the facts
were reviewed; the paper size; the parity result. `apply` re-classifies from the tree, so a plan
cannot assert a class. Order inside `apply`: DATA FILES FIRST, CONFIG SECOND, REMOVALS LAST, and
it refuses (changing nothing) while any file proposed for removal has no decision, any removal's
facts are unreviewed, any residual unit is undispositioned or marked keep, a builder's parity is
not EQUAL or ACCEPTED, or a hook would be left naming a file that is not in the new tree.
"""

import hashlib
import json
import os
import re

from configschema import configkeys  # noqa: E402

from adoption.base import FACT_KINDS, FOLDER_CHOICES, PLAN_REL, PlanError, Refused, UNIT_DISPOSITIONS, gitt
from adoption.spec import OPT_IN_CLASSES
from adoption.tree import Tree
from adoption.tokens import detect_resume
from adoption.parity import parity_basis, stale_parity

PLAN_SCHEMA = 1                    # what an empty plan, and a plan with nothing that needs 2, is written at
PLAN_SCHEMA_MAX = 8                # schema 2 adds `settings`, `files[path].disposition` and the verdict MARKUP-ONLY; 3 the parity's
#                                    `plugin`, `open` and `shots` (design-adopt-parity-2 3.2), and a setting 0.5.x has no name for
PARITY_V3 = ("plugin", "open", "shots")
# Plan schema 4 (design-adopt-ownership-line 2.7): the measured rows of the person's look entries, named `look.<construct>` and
# `reads.<target>`, which 0.6.0 has no name for; 0.6.0 refuses the plan at schema 4 ("update site-studio").
PERSON_ROWS = ("look.", "reads.")
# Plan schema 5 (design-reference-layout 4.3): a `keep` on a file that is not a workflow, which 0.8.0 would read as a plain `kept` and
# hide a loss with, and the two settings 0.9.0 writes (`blocks.unlistedVideos`, `referenceLayout`); 0.8.0 refuses the plan at schema 5.
V9_SETTINGS = ("blocks.unlistedVideos", "referenceLayout")
# Plan schema 6 (design-publish-preflight section 8, dev 1068): a unit disposition `covered` ("the plugin covers this; drop it", S6; and `files[path].covered`,
# the same answer for a whole PARTIAL script: `confirm --covered`),
# `resumeProof` (the person's "this PDF is right", S5) and the settings 0.10.0 writes (`images.sizes`, `sitemap`, `blankMeta.<portfolio>`);
# 0.9.0 refuses the plan at schema 6 ("update site-studio"). The constant, the reading of `settings` at 6 and the two tables below are S0's;
# `covered` is `base.UNIT_DISPOSITIONS`' fourth member; `resumeProof` is S5's: `{"asIs": <the resume PDF's sha256>, "source": <the converted resume source's sha256>}`
# (review R2: the vouch is for this PDF against this resume), written by `adopt.py proof --as-is`, void when EITHER changes (`resumeproof.vouched_sha`, read by `prove`,
# which says so; `carry_plan` clears it when the PDF is another file). 0.9.0 meets a plan of schema 6 with "update site-studio ... or delete .site-studio/adopt-plan.json"
# (no settings) or "unknown key 'settings'; edit or delete ..." (with them): so a plan is written at 6 ONLY where `lowest_schema` finds a 0.10.0 record in it.
V10_SETTINGS = ("images.sizes", "sitemap")
V10_SETTING_PREFIX = "blankMeta."
# Plan schema 7 (design-site-studio-adopt-friction 10.4, dev 1101): the setting 0.11.0 writes (`publishMedia`, the media files the person keeps published
# though no page uses them) and the parity member `release` (the addresses the old builder served that the converted build no longer makes, because no
# page uses the file: `adoption.release`, a list of {path (the output path), source (its repo path)}). 0.10.0 reads a schema-6 plan holding `publishMedia`
# WITHOUT refusing it (TESTED against the tag: a half-read), so a plan holding either is written at 7, which 0.10.0 refuses ("schema 7 is not
# understood ... update site-studio", or "unknown key 'settings'"); a plan with neither stays at the schema it had.
V11_SETTINGS = ("publishMedia",)
# Plan schema 8 (design-site-studio-details-import-windows 5.1, dev 913, 0.12.0): the key `basis`, present only when the site adopted is a hand-made GitHub Pages repo
# (`adoption.handmade`): {"kind": "hand-made", "public": "O/N", "commit": the public main's 40-hex commit, "pagesUrl": the https address Pages serves, "notCopied":
# [the files Jekyll never served, left out of the copy; optional, sorted]}. 0.11.0 refuses the plan at schema 8 with its own "schema 8 is not understood" line.
BASIS_KEYS, BASIS_REQUIRED = ("kind", "public", "commit", "pagesUrl", "notCopied"), ("kind", "public", "commit", "pagesUrl")
_PUBLIC = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/[A-Za-z0-9_.-]{1,100}$")
PARITY_V7 = ("release",)
_WORKFLOW = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")      # `accounting.is_workflow`'s (that module imports this one; a test says they agree)
PERSON_VALUE_KEYS = ("file", "sha256", "pages", "yours", "derived", "status")
PERSON_FILES = ("site/looks/local.json", "site/looks/derived.json")
PERSON_STATUSES = ("mapped", "ambiguous", "unmapped", "none")
OPEN_KINDS = ("page", "file", "unlinked")       # `adoption.accepts.OPEN_KINDS`, in their sort order
SHOTS_NONE = ("chrome-not-found",)              # `adoption.shots.NONE_CODES`: a closed set, never a browser's message (R2-S3)
# The settings 0.5.x has no name for (`adoption.settings.V6_SETTING_ORDER`, by family; a literal here because `settings` imports this
# module, and `test_plan.PlanSchema3` asserts the two agree): a plan holding one is written at schema 3, which 0.5.x refuses
V6_SETTING_FAMILIES = ("featuredView", "nav.extra", "titleSeparator", "groupCount", "pieceRoles", "blocks.headings", "mediaPaths",
                       "sizeCopies", "carried")
_PNG = re.compile(r"^[A-Za-z0-9._-]+-(?:desktop|phone)-(?:light|dark)\.png$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_VERSION = re.compile(r"^[0-9]+(?:\.[0-9]+)*[0-9A-Za-z.+-]*$")
SETTING_HOWS = ("measured", "chosen", "not measured")
FILE_DISPOSITIONS = ("archive", "draft", "keep", "engine")      # the person's choice for a file (design 8 FA rule 4)
PLAN_VERDICTS = ("EQUAL", "DIFFERENT", "UNVERIFIED", "ACCEPTED", "NOT APPLICABLE")


def is_v10_setting(name):
    """True for a setting only 0.10.0 writes (`V10_SETTINGS`, and `blankMeta.<portfolio>`): the plan that holds one is schema 6."""
    return isinstance(name, str) and (name in V10_SETTINGS or name.startswith(V10_SETTING_PREFIX))


def empty_plan(base):
    return {"schema": PLAN_SCHEMA, "base": base, "files": {}, "facts": [], "paper": None, "parity": None,
            "folders": {}, "siteKind": None, "convert": [], "settings": {}}


def parse_plan(text):
    try:
        d = json.loads(text)
    except ValueError as e:
        raise PlanError("adopt plan is not valid JSON: %s; edit or delete .site-studio/adopt-plan.json (deleted, it starts "
                        "again), then run `adopt.py check`" % e)
    if not isinstance(d, dict):
        raise PlanError("adopt plan: the top level must be an object")
    two = d.get("schema") in (2, 3, 4, 5, 6, 7, 8) and not isinstance(d.get("schema"), bool)
    # an empty `settings` is what an in-memory plan carries (save_plan does not write it at schema 1); a schema-1 file
    # that holds a setting is refused as an unknown key, as an older install refuses it
    allowed = ("schema", "base", "files", "facts", "paper", "parity", "folders", "siteKind", "convert", "resumeProof", "basis") + (
        ("settings",) if two or d.get("settings") == {} else ())
    for k in d:
        if k not in allowed:
            raise PlanError("adopt plan: unknown key '%s'; edit or delete .site-studio/adopt-plan.json (deleted, it starts "
                            "again), then run `adopt.py check`" % k)
    for k in allowed:
        if k not in d and k not in ("folders", "siteKind", "convert", "settings", "resumeProof", "basis"):
            raise PlanError("adopt plan: '%s' is missing; edit or delete .site-studio/adopt-plan.json (deleted, it starts "
                            "again), then run `adopt.py check`" % k)
    d.setdefault("folders", {})
    d.setdefault("settings", {})
    d.setdefault("siteKind", None)
    d.setdefault("convert", [])
    if not isinstance(d["convert"], list) or any(c not in OPT_IN_CLASSES for c in d["convert"]):
        raise PlanError("adopt plan: 'convert' must be a list of conversions you may choose (%s)"
                        % ", ".join(OPT_IN_CLASSES))
    if d["siteKind"] not in (None,) + configkeys.SITE_KINDS:
        raise PlanError("adopt plan: 'siteKind' must be null or one of %s" % ", ".join(configkeys.SITE_KINDS))
    if not isinstance(d["folders"], dict):
        raise PlanError("adopt plan: 'folders' must be an object")
    for name, choice in d["folders"].items():
        if not re.match(r"^[^/\s]+$", name) or choice not in FOLDER_CHOICES:
            raise PlanError("adopt plan: folders[%r] must name one folder under content/ and be %s"
                            % (name, " or ".join("'%s'" % c for c in FOLDER_CHOICES)))
    if isinstance(d["schema"], bool) or d["schema"] not in range(1, PLAN_SCHEMA_MAX + 1):
        raise PlanError("adopt plan: schema %r is not understood (this adopt reads 1 to %d); update site-studio if the "
                        "plan came from a newer one, or delete .site-studio/adopt-plan.json and run `adopt.py check`"
                        % (d["schema"], PLAN_SCHEMA_MAX))
    if "basis" in d:
        _basis(d["basis"], d["schema"])
    if "resumeProof" in d:
        row = d["resumeProof"]
        if d["schema"] < 6:
            raise PlanError("adopt plan: 'resumeProof' needs plan schema 6 (this plan says %r); delete .site-studio/adopt-plan.json and run "
                            "`adopt.py proof --as-is` again" % d["schema"])
        if not (isinstance(row, dict) and set(row) == {"asIs", "source"} and all(isinstance(row[k], str) and _SHA.match(row[k]) for k in row)):
            raise PlanError("adopt plan: 'resumeProof' must be {\"asIs\": the resume PDF's sha256, \"source\": the converted resume source's sha256}; edit "
                            ".site-studio/adopt-plan.json to remove it, then run `adopt.py proof --as-is` again")
    if not isinstance(d["settings"], dict):
        raise PlanError("adopt plan: 'settings' must be an object")
    for name, row in d["settings"].items():
        person = isinstance(name, str) and name.startswith(PERSON_ROWS)
        if (not isinstance(row, dict) or set(row) != {"value", "how", "reason"} or row["how"] not in SETTING_HOWS
                or not isinstance(row["reason"], str)
                or not re.match(r"^(?:look|reads)\.[A-Za-z][A-Za-z0-9._-]*$" if person else r"^[A-Za-z][A-Za-z0-9.]*$", str(name))
                or (name in V11_SETTINGS and not _repo_paths(row["value"]))):
            raise PlanError("adopt plan: settings[%r] must hold exactly value, how (%s) and reason (text)%s"
                            % (name, ", ".join(SETTING_HOWS), "; its value is a sorted list of repo paths, each once" if name in V11_SETTINGS else ""))
        if person:
            _person_row(name, row, d["schema"])
        if name in V9_SETTINGS and d["schema"] < 5:
            raise PlanError("adopt plan: settings[%r] needs plan schema 5 (this plan says %r); delete .site-studio/adopt-plan.json and run "
                            "`adopt.py parity` to measure again" % (name, d["schema"]))
        need = 7 if name in V11_SETTINGS else 6 if is_v10_setting(name) else 0      # one refusal for both, so `publishfixes.STOPS`' walk counts what it counted
        if need and d["schema"] < need:
            raise PlanError("adopt plan: settings[%r] needs plan schema %d (this plan says %r); delete .site-studio/adopt-plan.json and run "
                            "`adopt.py parity` to measure again" % (name, need, d["schema"]))
    if not isinstance(d["base"], str) or not re.match(r"^[0-9a-f]{40}$", d["base"]):
        raise PlanError("adopt plan: 'base' must be a 40-hex commit")
    if not isinstance(d["files"], dict):
        raise PlanError("adopt plan: 'files' must be an object")
    for path, f in d["files"].items():
        if not isinstance(f, dict):
            raise PlanError("adopt plan: files[%r] must be an object" % path)
        for k in f:
            if k not in ("removal", "as", "reviewed", "units") + (("disposition",) if two else ()) + (("covered",) if d["schema"] >= 6 else ()):
                raise PlanError("adopt plan: unknown key files[%r].%s; edit or delete .site-studio/adopt-plan.json (deleted, it "
                                "starts again), then run `adopt.py check`" % (path, k))
        if f.get("removal") not in (None, "confirm", "keep"):
            raise PlanError("adopt plan: files[%r].removal must be null, 'confirm' or 'keep'" % path)
        if f.get("disposition", "archive") not in FILE_DISPOSITIONS:
            raise PlanError("adopt plan: files[%r].disposition must be one of %s" % (path, ", ".join(FILE_DISPOSITIONS)))
        if not isinstance(f.get("reviewed", False), bool):
            raise PlanError("adopt plan: files[%r].reviewed must be true or false" % path)
        if f.get("covered", True) is not True:
            raise PlanError("adopt plan: files[%r].covered must be true when it is there" % path)
        if not isinstance(f.get("units", {}), dict):
            raise PlanError("adopt plan: files[%r].units must be an object" % path)
        for uid, u in f.get("units", {}).items():
            if not isinstance(u, dict) or u.get("disposition") not in UNIT_DISPOSITIONS:
                raise PlanError("adopt plan: files[%r].units[%r].disposition must be 'person-data', 'keep', 'rule' or 'covered'"
                                % (path, uid))
            if u["disposition"] == "covered" and d["schema"] < 6:
                raise PlanError("adopt plan: files[%r].units[%r] 'covered' needs plan schema 6 (this plan says %r); delete "
                                ".site-studio/adopt-plan.json and run `adopt.py inventory` again" % (path, uid, d["schema"]))
            if u["disposition"] == "person-data" and u.get("kind") not in FACT_KINDS:
                raise PlanError("adopt plan: files[%r].units[%r].kind must be one of %s"
                                % (path, uid, ", ".join(FACT_KINDS)))
    if not isinstance(d["facts"], list):
        raise PlanError("adopt plan: 'facts' must be a list")
    for fa in d["facts"]:
        if (not isinstance(fa, dict) or fa.get("kind") not in FACT_KINDS or not isinstance(fa.get("text"), str)
                or not fa["text"].strip() or not isinstance(fa.get("source"), str)):
            raise PlanError("adopt plan: every fact needs a source, a kind (%s) and text" % ", ".join(FACT_KINDS))
    if d["paper"] not in (None, "Letter", "A4"):
        raise PlanError("adopt plan: 'paper' must be null, \"Letter\" or \"A4\"")
    if d["parity"] is not None:
        if not isinstance(d["parity"], dict) or d["parity"].get("verdict") not in PLAN_VERDICTS + (
                ("MARKUP-ONLY",) if two else ()):
            raise PlanError("adopt plan: 'parity.verdict' is not a known verdict; delete .site-studio/adopt-plan.json and run "
                            "`adopt.py parity` to measure again")
        _parity_v3(d["parity"], d["schema"])
    return d


def _basis(b, schema):
    """Plan schema 8's `basis` (a hand-made site), strict: exactly the keys of `BASIS_KEYS`, `notCopied` optional and a sorted list of repo paths, each once."""
    again = "; delete .site-studio/adopt-plan.json and run `adopt.py hand-made O/N` again"
    if schema < 8:
        raise PlanError("adopt plan: 'basis' needs plan schema 8 (this plan says %r)%s" % (schema, again))
    if not (isinstance(b, dict) and set(BASIS_REQUIRED) <= set(b) <= set(BASIS_KEYS) and b["kind"] == "hand-made"
            and isinstance(b["public"], str) and _PUBLIC.match(b["public"]) and isinstance(b["commit"], str) and re.match(r"^[0-9a-f]{40}$", b["commit"])
            and isinstance(b["pagesUrl"], str) and re.match(r"^https://[^\s/]+(/\S*)?$", b["pagesUrl"]) and ("notCopied" not in b or _repo_paths(b["notCopied"]))):
        raise PlanError("adopt plan: 'basis' must be {\"kind\": \"hand-made\", \"public\": O/N, \"commit\": 40 hex, \"pagesUrl\": an https address, and optionally "
                        "\"notCopied\": a sorted list of repo paths}%s" % again)


def _repo_path(v):
    """True for a path that stays inside the repo: text, relative, `/`-separated, with no empty, `.` or `..` segment and no backslash."""
    return (isinstance(v, str) and bool(v) and "\\" not in v and not v.startswith("/")
            and all(seg not in ("", ".", "..") for seg in v.split("/")))


def _repo_paths(v):
    """True for a sorted list of repo paths, each once (`publishMedia`'s value)."""
    return isinstance(v, list) and all(_repo_path(p) for p in v) and v == sorted(set(v))


def _whole(v, none_ok=True):
    return (v is None and none_ok) or (isinstance(v, int) and not isinstance(v, bool) and v >= 0)


def _person_row(name, row, schema):
    """Plan schema 4's rows of the person's look entries (design-adopt-ownership-line 2.7), strict: the value holds exactly `file`
    (one of the two look files), `sha256` (64 hex), `pages`, `yours` and `derived` (whole numbers; `yours` and `derived` may be
    null) and `status` (derive's: mapped, ambiguous, unmapped, none). `how` is `measured` or `not measured`. Refused below 4."""
    again = "; delete .site-studio/adopt-plan.json and run `adopt.py parity` to measure again"
    if schema < 4:
        raise PlanError("adopt plan: settings[%r] needs plan schema 4 (this plan says %r)%s" % (name, schema, again))
    v = row["value"]
    if (not isinstance(v, dict) or set(v) != set(PERSON_VALUE_KEYS) or v["file"] not in PERSON_FILES
            or not (isinstance(v["sha256"], str) and _SHA.match(v["sha256"])) or not _whole(v["pages"], False)
            or not _whole(v["yours"]) or not _whole(v["derived"]) or v["status"] not in PERSON_STATUSES
            or row["how"] not in ("measured", "not measured")):
        raise PlanError("adopt plan: settings[%r].value must hold exactly file (%s), sha256, pages, yours and derived (whole "
                        "numbers, yours and derived may be null) and status (%s)%s"
                        % (name, " or ".join(PERSON_FILES), ", ".join(PERSON_STATUSES), again))


# Plan schema 3's `open` and schema 7's `release`: (member, its keys, a row's check, its sort key, its form, what it sorts by). A `release` row names an
# output path the old build served and a repo path, each inside the repo (never a path of the person's machine).
_PARITY_LISTS = (
    ("open", ("kind", "path", "what"), lambda r: r["kind"] in OPEN_KINDS and isinstance(r["path"], str) and bool(r["path"]) and isinstance(r["what"], str),
     lambda r: (OPEN_KINDS.index(r["kind"]), r["path"]), "{kind (KINDS), path, what}", "kind, then path"),
    ("release", ("path", "source"), lambda r: _repo_path(r["path"]) and _repo_path(r["source"]), lambda r: r["path"],
     "{path (an output path), source (its repo path)}, each inside the repo", "path"),
)


def _parity_v3(parity, schema):
    """Plan schema 3's members of `parity` (design-adopt-parity-2 3.2), strict: `plugin` (the version that measured), `open` (the
    ACCEPT candidates, `adoption.accepts`) and `shots` (the pictures' names and hashes, `adoption.shots`); and schema 7's `release` (the addresses
    the converted build no longer makes because no page uses the file, `adoption.release`). Each is refused below its schema, as 0.5.x refuses the
    whole plan at schema 3. No path of the person's machine and no browser text is accepted."""
    again = "; delete .site-studio/adopt-plan.json and run `adopt.py parity` to measure again"
    held = [(k, 7 if k in PARITY_V7 else 3) for k in PARITY_V3 + PARITY_V7 if k in parity]
    early = [(k, need) for k, need in held if schema < need]
    if early:
        raise PlanError("adopt plan: parity.%s needs plan schema %d or later (this plan says %r)%s" % (early[0][0], early[0][1], schema, again))
    if "plugin" in parity and not (isinstance(parity["plugin"], str) and _VERSION.match(parity["plugin"])):
        raise PlanError("adopt plan: parity.plugin must be a site-studio version%s" % again)
    for member, keys, ok, order, form, by in _PARITY_LISTS:      # one pair of refusals for both lists, so the walk of `publishfixes.STOPS` counts what it counted
        if member not in parity:
            continue
        rows = parity[member]
        if not isinstance(rows, list) or not all(isinstance(r, dict) and sorted(r) == sorted(keys) and ok(r) for r in rows):
            raise PlanError("adopt plan: parity.%s must be a list of %s%s" % (member, form.replace("KINDS", ", ".join(OPEN_KINDS)), again))
        if rows != sorted(rows, key=order):
            raise PlanError("adopt plan: parity.%s must be sorted by %s%s" % (member, by, again))
    if "shots" in parity:
        s = parity["shots"]
        if isinstance(s, dict) and set(s) == {"none"}:
            if s["none"] not in SHOTS_NONE:
                raise PlanError("adopt plan: parity.shots.none must be one of %s%s" % (", ".join(SHOTS_NONE), again))
            return
        if not (isinstance(s, dict) and set(s) == {"pages"} and isinstance(s["pages"], dict) and all(
                isinstance(p, str) and isinstance(e, dict) and e and set(e) <= {"old", "new"} and all(
                    isinstance(m, dict) and all(isinstance(n, str) and _PNG.match(n) and isinstance(h, str) and _SHA.match(h)
                                                for n, h in m.items()) for m in e.values())
                for p, e in s["pages"].items())):
            raise PlanError("adopt plan: parity.shots must be {\"none\": a reason code} or {\"pages\": {page: {old, new: {png name: "
                            "sha256}}}}%s" % again)


def plan_path(repo):
    return os.path.join(repo, PLAN_REL)


def load_plan(repo, stale=False):
    """The plan, or None. A stored parity another site-studio measured (`parity.stale_parity`, design-adopt-parity-2 7.5) is
    DROPPED here, so a reader of `plan["parity"]` (`apply` reads it directly) meets none and says `waits on parity`, unless
    `stale` is asked for: `_plan_for` asks, so `check`, `inventory` and `parity` can name the version that measured it."""
    try:
        with open(plan_path(repo), "r", encoding="utf-8") as fh:
            plan = parse_plan(fh.read())
    except OSError:
        return None
    if not stale and stale_parity(plan["parity"]):
        plan["parity"] = None
    return plan


def lowest_schema(plan):
    """The lowest plan schema that holds `plan` (design 3.5: schema 2 is written only when something needs it, so an older
    install reads every plan that has nothing a schema-1 plan cannot hold). Schema 3 when the parity holds a member of
    `PARITY_V3` (every parity this site-studio measures names its `plugin`) or a setting is one 0.5.x has no name for; schema 4 for a
    row of the person's look entries; schema 5 for a `keep` on a file that is not a workflow, or a `V9_SETTINGS` row; schema 6 for a
    setting only 0.10.0 writes (`is_v10_setting`), a `resumeProof`, or a `covered` answer (a unit's or a whole file's); schema 7 for a `publishMedia`
    setting or a parity `release` (0.11.0: `V11_SETTINGS`, `PARITY_V7`); schema 8 for a hand-made `basis` (0.12.0)."""
    parity = plan.get("parity") or {}
    if plan.get("basis"):
        return 8                  # a hand-made basis (0.12.0): 0.11.0 refuses the plan ("schema 8 is not understood")
    if any(k in parity for k in PARITY_V7) or any(n in V11_SETTINGS for n in plan.get("settings") or {}):
        return 7                  # 0.10.0 half-reads `publishMedia` at schema 6 (TESTED), so only schema 7 makes it refuse the plan
    if plan.get("resumeProof") or any(is_v10_setting(n) for n in plan.get("settings") or {}) or any(
            f.get("covered") or any(u.get("disposition") == "covered" for u in (f.get("units") or {}).values())
            for f in plan["files"].values()):
        return 6
    if any(n in V9_SETTINGS for n in plan.get("settings") or {}) or any(
            f.get("disposition") == "keep" and not _WORKFLOW.match(p) for p, f in plan["files"].items()):
        return 5
    if any(n.startswith(PERSON_ROWS) for n in plan.get("settings") or {}):
        return 4
    if any(k in parity for k in PARITY_V3) or any(
            n in V6_SETTING_FAMILIES or n.split(".", 1)[0] in V6_SETTING_FAMILIES for n in plan.get("settings") or {}):
        return 3
    needs = (bool(plan.get("settings")) or any("disposition" in f for f in plan["files"].values())
             or parity.get("verdict") == "MARKUP-ONLY")
    return 2 if needs else PLAN_SCHEMA


def save_plan(repo, plan):
    plan = dict(plan)
    plan["schema"] = lowest_schema(plan)
    if not plan.get("settings"):
        plan.pop("settings", None)
    if not plan.get("resumeProof"):
        plan.pop("resumeProof", None)
    if not plan.get("basis"):
        plan.pop("basis", None)
    parse_plan(json.dumps(plan))
    p = plan_path(repo)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(plan, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, p)


def carry_plan(repo, old, base):
    """(the plan for `base`, [what was cleared, each by name]) when the parity basis moved since `old` was made (dev
    #887, D2). A decision is KEPT when the path it is about exists on the new basis and its bytes are the same as on
    the old one (a file's removal, review and unit decisions; a fact, by the file it came from; a folder's
    `source`/`portfolio`, by every file under it; the paper size, by the resume PDF it was asked about). What is
    about the whole repo and no path (`convert`, `siteKind`) is kept. Everything else is CLEARED and returned by
    name for the caller to print: the parity result always (it measured another tree), and a decision about a path
    that changed or is gone. The old basis commit not being in this repo means nothing can be compared, so every
    decision is cleared and said to be. The stored shape is the same: only values move between the same keys."""
    new = empty_plan(base)
    new["convert"], new["siteKind"] = list(old.get("convert") or []), old.get("siteKind")
    if old.get("basis"):
        new["basis"] = old["basis"]           # what a hand-made site was read from is about the repo, not a path
    cleared = []
    # a setting the person CHOSE is about the whole repo and no path, so it is kept like `convert`; a measured one (or one
    # that was not measured) described the tree on the old basis, so it is cleared with the parity result and named (R4 row 19)
    for name, row in sorted((old.get("settings") or {}).items()):
        if row["how"] == "chosen":
            new["settings"][name] = row
        else:
            cleared.append("the %s setting %s (%s on %s; run `adopt.py parity` again)"
                           % (row["how"], name, row["how"], old["base"][:7]))
    try:
        was = Tree(repo, old["base"]).entries
    except Refused:
        was = None
    now = Tree(repo, base).entries

    def same(path):
        return was is not None and path in now and was.get(path) == now[path]

    def same_under(prefix):
        a = dict((p, e) for p, e in (was or {}).items() if p.startswith(prefix))
        b = dict((p, e) for p, e in now.items() if p.startswith(prefix))
        return was is not None and bool(b) and a == b
    for path, d in sorted(old["files"].items()):
        what = [w for w, on in (("removal %s" % d.get("removal"), d.get("removal")), ("--as %s" % d.get("as"), d.get("as")),
                                ("reviewed", d.get("reviewed")), ("covered by the plugin", d.get("covered")), ("%d unit decision(s)" % len(d.get("units") or {}),
                                                                 d.get("units")),
                                ("disposition %s" % d.get("disposition"), d.get("disposition"))) if on]
        if not what:
            continue
        if same(path):
            new["files"][path] = d
        else:
            cleared.append("%s (%s)" % (path, ", ".join(what)))
    for fa in old["facts"]:
        if same(fa["source"]):
            new["facts"].append(fa)
        else:
            cleared.append("the %s fact from %s" % (fa["kind"], fa["source"]))
    for name, choice in sorted(old["folders"].items()):
        if same_under("content/%s/" % name):
            new["folders"][name] = choice
        else:
            cleared.append("content/%s -> %s" % (name, choice))
    if old["paper"] is not None:
        pdf = detect_resume(Tree(repo, base))["pdf"]
        if pdf and same(pdf):
            new["paper"] = old["paper"]
        else:
            cleared.append("the paper size %s (the resume PDF changed or is gone)" % old["paper"])
    if old.get("resumeProof"):                      # `--as-is` was for one PDF against one resume: it travels only while both are those same files
        tree = Tree(repo, base)
        found = detect_resume(tree)
        pdf = found["pdf"]
        if not (pdf and tree.exists(pdf) and hashlib.sha256(tree.read(pdf)).hexdigest() == old["resumeProof"]["asIs"]):
            cleared.append("your `adopt.py proof --as-is` (the resume PDF changed or is gone)")
        elif not same(found["md"]):                 # the person vouched against an older resume (review R2); `prove` binds the converted source's hash as well
            cleared.append("your `adopt.py proof --as-is` (the resume changed since you vouched for this PDF against it)")
        else:
            new["resumeProof"] = old["resumeProof"]
    if old["parity"] is not None:
        cleared.append("the parity result %s (measured on %s; run `adopt.py parity` again)"
                       % (old["parity"].get("verdict"), old["base"][:7]))
    if was is None and cleared:
        cleared.append("(the old basis %s is not in this repo, so nothing could be compared)" % old["base"][:7])
    return new, cleared


def cleared_line(old_base, base, cleared):
    return ("%d decision(s) cleared because the basis moved (%s -> %s): %s"
            % (len([c for c in cleared if not c.startswith("(")]), old_base[:7], base[:7], "; ".join(cleared)))


def _plan_for(repo, base, say=None):
    """The plan for `base`. A plan made for another basis is CARRIED (`carry_plan`), not dropped, and `say` (when
    given) is called with the one line naming every decision that was cleared."""
    plan = load_plan(repo, stale=True)
    if plan is None:
        return empty_plan(base)
    if plan["base"] != base:
        old_base = plan["base"]
        plan, cleared = carry_plan(repo, plan, base)
        if cleared and say:
            say(cleared_line(old_base, base, cleared))
    return plan


def _need_plan(repo, base):
    plan = _plan_for(repo, base)
    return plan


def _current_base(repo):
    """The parity basis as of the last fetch (the plan commands make no network call): HEAD when it is a
    fast-forward of origin/main as last fetched, else origin/main. A commit made after the inventory
    changes it, which is the point: the plan was made for another tree."""
    if not gitt(repo, "rev-parse", "--verify", "-q", "refs/remotes/origin/main", check=False):
        raise Refused("origin/main does not resolve; run `adopt.py inventory` first")
    return parity_basis(repo).sha


def _set(repo, path, fn):
    tree = None
    plan = _plan_for(repo, _current_base(repo), print)
    entry = plan["files"].get(path)
    if entry is None:
        raise Refused("%s is not in the plan; run `adopt.py inventory` first" % path)
    fn(plan, entry, tree)
    save_plan(repo, plan)
