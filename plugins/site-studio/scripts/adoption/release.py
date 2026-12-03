"""adoption.release -- an address never ends silently: what adopt does with the files the converted build no longer publishes
(design-site-studio-adopt-friction 4.2, dev 1101, the owner invariant; site-studio 0.11.0). Part of the `adoption` package behind the entry point `adopt.py`.

THE CASE. An old builder that copied every media file served addresses (`media/t-harbour/t-spare-01.jpg`) that no page of the converted site uses, and since
0.11.0 the plugin's build publishes only the media a page uses (`building.mediause`: `left_out_media`, `{output path: repo path}`). Those addresses end when the
converted site is published, so each one is a RELEASE the person approves at the publish ask (`deploy.py drop`'s record, `addresses.released`), or one they keep
(`adopt.py setting publishMedia`, `settings11`). Nothing here asks a person to run a command.

THE SET (`measure`, computed by `adopt.py parity`, stored as the plan's `parity["release"]`, plan schema 7): every address the old build served, the plugin's build
does not (it was withheld), and the plugin's build withheld because no page uses the file. Nothing stored by 0.10.0 is read, and a plan measured by another
site-studio is stale (`parity.stale_parity`): the set is measured again.

  an old page links the file    a `file` ACCEPT row: a page a visitor loads visibly changes, so parity says DIFFERENT and the person accepts it (`accepts.py`); its
                                `what` gains "(released at apply unless kept)" (`mark`), and it is in the set
  no old page links it          is SUBTRACTED from the old build before the verdict (`measure`'s `local`): its only difference is an address no page reaches, which
                                the release block says instead, so a site whose only differences are such files is EQUAL (R2-m2) and `apply` is not refused for parity

THE RECORD (`record_files`). `apply` writes the released addresses into `.site-studio/addresses.json` and `site/site.json` (at the schema the record needs, 4 or
above) with `deploying.drop.record`, the function `deploy.py drop` uses, over the BASIS record; `wouldwrite.snapshot` calls the same function, so the files the
publish checks read and the files `apply` commits are the same bytes (`wouldwrite.unlisted` compares them). A file the person keeps (`publishMedia`) is not in it.
Raising the converted tree to schema 4 changes no page: the conversion writes the lowest schema that holds the tree, which already counts every line that reads
differently from schema 3 (`interpretation_reasons`), and the one schema-4 refusal that remains (a `:::part` named for a home key) refuses here, naming the part.

0.12.0 (dev 1107, dev 913; design-site-studio-details-import-windows 2.1 and 5.1) adds two things to the record, and nothing to its shape:
  A1  a release stands for one withdrawal. `record_files(..., produced=)` takes the output paths the converted build makes, and a `dropped` entry of the basis
      record that the build serves again is pruned (`addresses.merge(undo=)`), so `apply` never commits a stale entry. A basis with no `schema` carries no record
      (INFERRED from the input domain, `adoption.base`), so for the adopt the record is empty and this prunes nothing; the rule is here so a record that does exist
      is never committed stale. The callers that pass no `produced` are unchanged.
  H1  a hand-made basis (plan schema 8, `adoption.handmade`) records each file Jekyll never served (`plan["basis"]["notCopied"]`) as `dropped` with `NEVER_SERVED_WHY`, so
      the address guard does not ask about a path no visitor could reach. A path that is a private file (`addresses.private_path`) is never published, so it is not recorded.
"""

from collections import namedtuple

import addresses
from configschema import model, partblocks

from adoption import accepts
from adoption.base import Refused
from adoption.parity import current_parity

REASON = "not used by any page of the converted site (site-studio 0.11.0 publishes only the media pages use)"
NEVER_SERVED_WHY = "never served: GitHub Pages' Jekyll excluded it"
LIST_CAP = 12
WHAT_TAIL = " (released at apply unless kept)"
Measured = namedtuple("Measured", "local rows")


def measure(local, left_out_media, plugin_files, site_path=None):
    """`Measured(local, rows)`: `rows` is the release set, `[{"path": output path, "source": repo path}]` sorted by path, for every address of `left_out_media` (the plugin
    build's withheld media, `{output path: repo path}`) that the old build `local` served and the plugin build `plugin_files` does not; `local` is the old build less the rows
    no old page links (`accepts.linking_pages`, the one reading of "links"), which is what P2 compares, so such a row is no difference. A row an old page links stays in
    `local`: parity says DIFFERENT for it and the person accepts it."""
    rows, away = [], set()
    for out, repo in sorted((left_out_media or {}).items()):
        if out in local and out not in plugin_files:
            rows.append({"path": out, "source": repo})
            if not accepts.linking_pages(local, out, site_path):
                away.add(out)
    return Measured(dict((p, b) for p, b in local.items() if p not in away) if away else local, rows)


def mark(rows, release):
    """`rows` (`accepts.open_rows`' output) with the `what` of each `file` row that is in the release set told so: a page links it, so the person accepts the change, and
    `apply` releases the address unless it is kept. The row shape is unchanged."""
    held = set(r["path"] for r in release or ())
    return [dict(r, what=r["what"] + WHAT_TAIL) if r["kind"] == "file" and r["path"] in held and not r["what"].endswith(WHAT_TAIL) else r for r in rows]


RELEASED_WHY = ("released at the publish ask: no page of the converted site uses it, so the build no longer publishes it; it stays where it is as source "
                "(`adopt.py setting publishMedia <repo path>` keeps it published)")


def relabel(accounting, rows):
    """The file accounting (`accounting.account`'s result, `{"dispositions": {path: [disposition, why]}, "counts": {...}}`) ran BEFORE the plugin's publish build, and it
    judges "the old builder used the file and the plugin's build cannot hold it" as `no-landing`, which blocks `apply`. A file in the release set is exactly that, on purpose
    and approved at the publish ask (the owner invariant: nothing ends silently), so it becomes `kept` (it stays where it is, as source). Only a path the accounting names
    by the same repo path: a conversion that moves the folder leaves the old name `no-landing`, which blocks and says so, never a quiet pass. Changes `accounting` in place."""
    got = (accounting or {}).get("dispositions") if isinstance(accounting, dict) else None
    if not got:
        return
    for r in rows or ():
        if (got.get(r["source"]) or ("",))[0] == "no-landing":
            got[r["source"]] = ["kept", RELEASED_WHY]
    if isinstance(accounting.get("counts"), dict):
        for d in accounting["counts"]:
            accounting["counts"][d] = sum(1 for v in got.values() if v[0] == d)


def block_lines(parity):
    """The block `parity` and `check` print for the release set of a parity result or a stored parity, whatever its verdict: each address with its repo file, and the way
    to keep one. [] when there is none."""
    rows = (parity or {}).get("release") or []
    if not rows:
        return []
    out = ["released at the publish ask (no page of the converted site uses these, and your old builder published them; approving the publish approves each one):"]
    out += ["  ! %s  (%s)" % (r["path"], r["source"]) for r in rows[:LIST_CAP]]
    if len(rows) > LIST_CAP:
        out.append("  ... and %d more (the plan keeps them all)" % (len(rows) - LIST_CAP))
    out.append("to keep one: adopt.py setting publishMedia %s   (several: separate the repo paths with commas; the list adds, `--clear` forgets it)" % rows[0]["source"])
    return out


def kept(plan):
    """{repo path} the person keeps published (`adopt.py setting publishMedia`)."""
    return set((((plan.get("settings") or {}).get("publishMedia") or {}).get("value")) or ())


def rows_for(plan):
    """The release set `apply` records: the plan's stored `release` (None when parity is stale: `current_parity`) less the files kept with `publishMedia`."""
    parity = current_parity(plan.get("parity")) or {}
    held = kept(plan)
    return [r for r in parity.get("release") or () if r["source"] not in held]


def never_served(plan):
    """[output path] a hand-made basis (plan schema 8) holds that Jekyll never served and the copy left out, less the private files, which no build publishes."""
    return [p for p in ((plan.get("basis") or {}).get("notCopied") or ()) if not addresses.private_path(p)]


def record_files(tree, files, plan, produced=()):
    """`{path: bytes}` of the two files the release changes in the converted tree `files` ({path: bytes}): `.site-studio/addresses.json` (the BASIS record `tree` holds plus
    one row per address `rows_for(plan)` names, and one per `never_served(plan)`, less the entries of the basis record that `produced` (the output paths the converted build
    makes) serves again) and `site/site.json` (written at the schema that record needs). `{}` when there is nothing to record. The one function `wouldwrite.snapshot` and
    `apply.stage` both call. Raises Refused for a tree whose record cannot be written, naming why and the ways out."""
    rows = rows_for(plan)
    drops = [(r["path"], REASON) for r in rows] + [(p, NEVER_SERVED_WHY) for p in never_served(plan)]
    try:
        before = addresses.parse(tree.read(addresses.RECORD_REL).decode("utf-8")) if tree.exists(addresses.RECORD_REL) else addresses.empty()
    except addresses.AddressError as e:
        raise Refused(str(e))
    again = set(produced or ())
    ending = sorted(d["path"] for d in before["dropped"] if d["path"] in again)
    if not drops and not ending:
        return {}
    raw = files.get("site/site.json")
    if raw is None:
        raise Refused("the converted tree has no site/site.json, so the released addresses cannot be recorded; run `adopt.py check`")
    try:
        probs = partblocks.part_collision_problems(files)
        if probs and drops:
            raise Refused("%d address(es) are released and recording them needs site.json at schema 4, where %s; rename that part, or keep the files with "
                          "`adopt.py setting publishMedia <repo path>`" % (len(drops), probs[0].line()))
        after = addresses.merge(before, dropped=drops, undo=ending)
        if after == before:
            return {}
        text = addresses.dump(after)
        site_json = addresses.site_json_text(model.parse_text(raw.decode("utf-8")), files, text)
    except addresses.AddressError as e:
        raise Refused(str(e))
    return {addresses.RECORD_REL: text.encode("utf-8"), "site/site.json": site_json.encode("utf-8")}


def change_lines(released, plan):
    """The lines `apply` adds to the commit message and the change list when `record_files` returned something (`released`): how many addresses the record now releases, and
    the way to keep one; and, for a hand-made basis, how many it records as never served. [] when there is nothing to record."""
    if not released:
        return []
    out, n, m = [], len(rows_for(plan)), len(never_served(plan))
    if n:
        out.append("%s: %d published address%s released, because no page of the converted site uses the file (the publish ask lists each one; to keep one: `adopt.py setting "
                   "publishMedia <repo path>`)" % (addresses.RECORD_REL, n, "" if n == 1 else "es"))
    if m:
        out.append("%s: %d address%s recorded as never served (GitHub Pages' Jekyll excluded them, so no visitor could reach them and the publish asks about none)"
                   % (addresses.RECORD_REL, m, "" if m == 1 else "es"))
    return out
