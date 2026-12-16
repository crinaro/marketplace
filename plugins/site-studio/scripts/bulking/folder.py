"""bulking/folder.py -- what `bulk.py` does with a folder: propose rows from its listing, and write one row into a site (0.12.0, dev #910 kind 1;
design-site-studio-details-import-windows section 4.1, I1). Python 3.9, standard library only. No browser is imported here.

    propose(root, portfolio, platform)   {"rows": [...], "ignored": n, ...}: a pure function of the folder's listing; writes nothing
    render(root, result)                 the numbered lines `bulk.py propose` prints
    add(root, row, portfolio, slug, ..., resizer, chrome)   write ONE row as content/<portfolio>/<slug>/, or leave nothing behind
    portfolio_needs(repo, portfolio)     {key: hint} the portfolio requires of every piece (so `add` can refuse before writing)
    clean_front(pairs)                   {key: value} from `--set KEY=VALUE` pairs
    BulkError                            a refusal the person can act on
    ChromeUnavailable                    a picture needs the resize step and the entry point could not give it (a BulkError)

A picture that needs the resize step (over 2000 px, rotated, over the size budget) is handed to `chrome(src, dest)`, which the ENTRY POINT passes in
(bulk.py runs resize.py for that one picture); with no `chrome` it is refused with ChromeUnavailable. `resizer`, when given, is used instead
(the tests give a fake one). The rules of what a proposal is are bulk.py's docstring.
"""
import collections
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata

from configschema import configkeys, diagnostics, model
from contentmodel import frontmatter
from contentmodel.keytables import RESERVED_PORTFOLIO_NAMES, SLUG_RE
from imaging import importer, plan, sips, sniff


IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif", ".tif", ".tiff")
PDF_EXT = ".pdf"
MAX_FILE = configkeys.VIDEO_FILE_MAX            # 50 MiB: Git's own warning line, and the limit a hosted video file already has (OURS)
GALLERY_OVER = 3                                # more pictures than this are suggested as a :::gallery
GALLERY_SCHEMA = 3                              # the schema that first reads a block
JUNK = ("thumbs.db", "desktop.ini", "ehthumbs.db")
COPY_STEM = re.compile(r"-\d+w$")               # the size-copy naming, which an import refuses
DEFAULT_PORTFOLIO = "work"


class BulkError(ValueError):
    """A refusal the person can act on; main prints it as `bulk refused: ...`."""


class ChromeUnavailable(BulkError):
    """A picture needs the resize step (Chrome) and it could not run: on Windows in 0.12.0, or Chrome would not start."""


class _NeedsChrome(Exception):
    """Raised by the stand-in resizer when `import_media` asks for pixels; `add` then hands that picture to `chrome`."""


def _needs_chrome(job):
    raise _NeedsChrome()


def _import_picture(src, media, resizer, chrome, platform):
    """`import_media` for one picture: no browser unless the picture needs pixels, and then `chrome(src, dest)` (an object with .path, .notes)."""
    if resizer is not None:
        return importer.import_media(src, os.path.join(media, ""), resizer, platform=platform)
    try:
        return importer.import_media(src, os.path.join(media, ""), _needs_chrome, platform=platform)
    except _NeedsChrome:
        if chrome is None:
            raise ChromeUnavailable("%s needs the resize step, which needs Chrome, and none is available here; add that picture by hand, "
                                    "or leave it out of the folder" % os.path.basename(src))
        return chrome(src, os.path.join(media, ""))


def _fold(name):
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")


def slugify(name, limit=60):
    s = re.sub(r"[^a-z0-9]+", "-", _fold(name).lower()).strip("-")[:limit].strip("-")
    return s or "piece"


def humanize(name):
    """A title proposed from a name: separators become spaces, and a name written wholly in lower case gets a capital on each word."""
    words = re.sub(r"[-_\s]+", " ", name).strip()
    return " ".join(w[:1].upper() + w[1:] for w in words.split(" ")) if words == words.lower() else words


def stem_key(stem):
    """The grouping key of a loose file: its stem, lower-cased, without the digits, spaces and `-_.()` that end it."""
    key = re.sub(r"[\s._()\-0-9]+$", "", stem).lower()
    return key or stem.lower()


def looks_like_a_name(stem):
    """True for two or three capitalised alphabetic words (`Jane Doe`, `Jane_Q_Doe`): a flag for privacy-guard to look at. A HEURISTIC:
    it misses a name written in lower case and flags a title written like one, which is why it flags and never refuses."""
    words = [w for w in re.split(r"[\s_\-.]+", stem) if w]
    return 2 <= len(words) <= 3 and all(re.match(r"^[A-Z][a-z]{1,}$", w) for w in words)


def _inside(root, path):
    root, real = os.path.realpath(root), os.path.realpath(path)
    return real == root or real.startswith(root + os.sep)


def _vet(root, path, rel, platform):
    """(kind, reason): the file's kind ("image" or "pdf") and None when it can be taken, else (None, why not)."""
    ext = os.path.splitext(rel)[1].lower()
    kind = "image" if ext in IMAGE_EXTS else "pdf" if ext == PDF_EXT else None
    if kind is None:
        return None, "is not an image or a PDF (only pictures and PDFs are brought in here); add it by hand if it belongs on the page"
    if os.path.islink(path) and not _inside(root, path):
        return None, "is a link that leaves the folder, and a link is never followed; copy the file itself into the folder"
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            head = fh.read(16)
    except OSError as e:
        return None, "cannot be read (%s); check that it can be opened, then ask again" % (e.strerror or e)
    if size > MAX_FILE:
        return None, ("is %.1f MiB, over the %d MiB a site file may be; shrink it, or host it elsewhere and link to it"
                      % (size / 1048576.0, MAX_FILE // 1048576))
    stem = os.path.splitext(os.path.basename(rel))[0]
    if kind == "pdf":
        return ("pdf", None) if head[:5] == b"%PDF-" else (None, "is not a PDF by its bytes; export it as a PDF again")
    fmt = sniff.detect_format(head)
    if fmt is None:
        return None, "is not an image this plugin imports (JPEG, PNG, WebP, GIF, or HEIC/TIFF on a Mac); convert it to one of those first"
    if fmt in ("heic", "tiff") and sips._find_sips(platform, None) is None:
        return None, "%s files can only be converted on a Mac (sips); convert it to JPEG or PNG first, or import it from a Mac" % fmt.upper()
    if COPY_STEM.search(plan.clean_stem(stem)):
        return None, "is named like a size copy (it ends -<width>w); rename it, then ask again"
    return "image", None


def _scan(root, platform):
    """(folders, loose, not_taken, ignored, nested): `folders` is {name: [(rel, kind)]}, `loose` [(rel, kind)], `not_taken` [(rel, why)]."""
    folders, loose, not_taken, nested = collections.OrderedDict(), [], [], []
    ignored = 0

    def junk(name):
        return name.startswith(".") or name.lower() in JUNK

    def take(rel, into):
        kind, why = _vet(root, os.path.join(root, rel), rel, platform)
        if kind:
            into.append((rel, kind))
        else:
            not_taken.append((rel, why))

    for name in sorted(os.listdir(root), key=lambda n: (n.casefold(), n)):
        path = os.path.join(root, name)
        if junk(name):
            ignored += 1
        elif os.path.isdir(path):
            if not _inside(root, path):
                not_taken.append((name + "/", "is a link that leaves the folder, and a link is never followed; copy the folder into this one"))
                continue
            held = folders.setdefault(name, [])
            for sub in sorted(os.listdir(path), key=lambda n: (n.casefold(), n)):
                rel = name + "/" + sub
                if junk(sub):
                    ignored += 1
                elif os.path.isdir(os.path.join(path, sub)):
                    nested.append(rel + "/")
                else:
                    take(rel, held)
        else:
            take(name, loose)
    return folders, loose, not_taken, ignored, nested


def _row(name, origin, files, portfolio, taken):
    base = _unique(slugify(name), taken)
    pictures = [r for r, k in files if k == "image"]
    pdfs = [r for r, k in files if k == "pdf"]
    names = [r for r, _k in files] + ([name] if origin == "folder" else [])
    return {"name": name, "origin": origin, "slug": base, "title": humanize(name), "portfolio": portfolio, "images": pictures, "pdfs": pdfs,
            "gallery": len(pictures) > GALLERY_OVER,
            "check_names": sorted(set(n for n in names if looks_like_a_name(os.path.splitext(os.path.basename(n))[0]))),
            }


def _unused_name(name, taken):
    """`name`, or `<stem>-2<ext>`, `-3` and so on when a file already written has it (compared in lower case: a disk may not tell `A.pdf` from `a.pdf`); the
    name returned is added to `taken`. Two source files that clean to one name (`Report (1).pdf` and `Report 1.pdf`) are two files, never one (dev 910)."""
    stem, ext = os.path.splitext(name)
    out, n = name, 2
    while out.casefold() in taken:
        out, n = "%s-%d%s" % (stem, n, ext), n + 1
    taken.add(out.casefold())
    return out


def _unique(slug, taken):
    out, n = slug, 2
    while out in taken:
        out, n = "%s-%d" % (slug, n), n + 1
    taken.add(out)
    return out


def propose(root, portfolio=DEFAULT_PORTFOLIO, platform=None):
    """{"rows": [row], "not_taken": [(rel, why)], "ignored": N, "nested": [rel]}: a pure function of the folder's listing. A row holds at least
    one file that can be taken; a group whose every file is refused appears only in `not_taken`."""
    platform = platform or sys.platform
    if not os.path.isdir(root):
        raise BulkError("%s is not a folder; give the folder that holds the pictures and PDFs, or unzip the export first" % root)
    folders, loose, not_taken, ignored, nested = _scan(root, platform)
    groups = collections.OrderedDict()
    for rel, kind in loose:
        groups.setdefault(stem_key(os.path.splitext(rel)[0]), []).append((rel, kind))
    pieces = [(n, "folder", f) for n, f in folders.items() if f] + [(k, "files", f) for k, f in groups.items()]
    pieces.sort(key=lambda p: (p[0].casefold(), p[1]))
    taken, rows = set(), []
    for name, origin, files in pieces:
        rows.append(_row(name, origin, files, portfolio, taken))
    for i, row in enumerate(rows, 1):
        row["row"] = i
    return {"rows": rows, "not_taken": not_taken, "ignored": ignored, "nested": nested}


def render(root, result):
    rows = result["rows"]
    out = ["bulk.py propose: %s: %d piece(s) proposed. A listing only: nothing was written." % (root, len(rows))]
    for r in rows:
        what = ["%d picture(s)%s" % (len(r["images"]), " (a :::gallery)" if r["gallery"] else "")] if r["images"] else []
        if r["pdfs"]:
            what.append("%d PDF(s) (a download)" % len(r["pdfs"]))
        out.append("  %d. %s  [%s]  portfolio %s (suggested)  slug %s  title %s"
                   % (r["row"], r["name"], "folder " + r["name"] + "/" if r["origin"] == "folder" else "loose files",
                      r["portfolio"], r["slug"], json.dumps(r["title"], ensure_ascii=False)))
        out.append("       " + ", ".join(what))
        for rel in r["images"] + r["pdfs"]:
            out.append("         - " + rel)
        for n in r["check_names"]:
            out.append("       CHECK with privacy-guard: %s looks like a person's name" % json.dumps(n, ensure_ascii=False))
        if r["pdfs"]:
            out.append("       PDFs are copied as they are: privacy-guard checks a PDF's author and properties")
    for rel, why in result["not_taken"]:
        out.append("  NOT TAKEN %s %s" % (rel, why))
    for rel in result["nested"]:
        out.append("  NOT READ %s: a folder inside a piece's folder is not read (one level only); move its files up, or ask for it as its own row" % rel)
    if result["ignored"]:
        out.append("  ignored %d hidden or system file(s)" % result["ignored"])
    if rows:
        out.append("Show each row to the person; for each yes: bulk.py add %s --row N --portfolio PORTFOLIO --slug SLUG [--title TITLE]" % root)
    else:
        out.append("Nothing here can be brought in: put pictures or PDFs in the folder (one sub-folder per piece), then ask again.")
    return out


def _site_schema(repo):
    """(schema, note): the site's schema, or None and the note saying it is unknown. Raises BulkError for a site.json a newer
    site-studio wrote."""
    path = os.path.join(repo, "site", "site.json")
    try:
        return model.load(path).schema, None
    except (OSError, diagnostics.SiteConfigError) as e:
        newer = diagnostics.newer_schema_refusal(e)
        if newer:          # a newer site-studio last wrote this site: writing an older shape into it is refused (dev 1185)
            raise BulkError("%s. Nothing was added: update site-studio where this session runs (Claude Code or OpenCode), then add the piece again" % newer)
        return None, "NOT CHECKED: the site's schema could not be read (%s), so the pictures are written as plain image lines" % e


def portfolio_needs(repo, portfolio):
    """{key: allowed values or ""} the build needs in a piece of `portfolio` besides its title: the keys it REQUIRES and the key it groups by (which
    must name one of the portfolio's groups). The settings are the portfolio page.md's own, over (for `work`) site.json's `work`. Empty when neither
    file can be read: the build then names what is missing."""
    settings = {}
    if portfolio == "work":
        try:
            settings = dict(model.load(os.path.join(repo, "site", "site.json")).work or {})
        except (OSError, diagnostics.SiteConfigError):
            settings = {}
    page = os.path.join(repo, "content", portfolio, "page.md")
    try:
        with open(page, "rb") as fh:
            meta, _body = frontmatter.parse_front_matter(frontmatter.decode_text(fh.read(), page), page)
    except (OSError, ValueError):
        meta = {}
    settings.update(dict((k, meta[k]) for k in ("required", "groupBy", "groups") if k in meta))
    needs = collections.OrderedDict((str(k), "") for k in settings.get("required") or [] if k not in ("title", "cover"))
    if settings.get("groupBy"):
        needs.setdefault(str(settings["groupBy"]), "one of " + ", ".join(str(g) for g in settings.get("groups") or []))
    return needs


def clean_front(pairs):
    """{key: value} from the person's `--set KEY=VALUE` pairs: a key a piece can hold, one line of text each. Raises BulkError."""
    out = collections.OrderedDict()
    for pair in pairs or []:
        key, eq, value = pair.partition("=")
        key, value = key.strip(), value.strip()
        if not eq or not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", key) or key in ("title", "cover") or not value or "\n" in value:
            raise BulkError("--set takes KEY=VALUE, one line, for a key other than title and cover (for example --set year=2025); got %r" % pair)
        out[key] = value
    return out


def _scalar(value):
    return value if re.match(r"^(-?\d+|true|false)$", value) else json.dumps(value, ensure_ascii=False)


def _front(title, cover, front):
    lines = ["---", "title: " + json.dumps(title, ensure_ascii=False)]
    if cover:
        lines.append("cover: " + cover)
    lines += ["%s: %s" % (k, _scalar(v)) for k, v in front.items()]
    return "\n".join(lines + ["---", ""])


def _body(media, pdfs, gallery):
    images = ["![](media/%s)" % m for m in media]
    body = [":::gallery"] + images + [":::"] if gallery else images
    links = ["[%s](media/%s)" % (humanize(os.path.splitext(p)[0]), p) for p in pdfs]
    return "\n\n".join(x for x in ("\n".join(body) if body else "", "\n".join(links)) if x) + "\n"


def add(root, row, portfolio, slug, title=None, repo=".", resizer=None, platform=None, log=print, front=None, chrome=None):
    """Write one proposed row as `content/<portfolio>/<slug>/` in `repo`. Returns {"dir", "media", "pdfs", "notes"}; raises BulkError (ChromeUnavailable among them) or ImageError, and in every case leaves nothing in the repo. `resizer` is what `import_media` calls; with none, a picture that needs pixels goes to `chrome(src, dest)`, and with no `chrome` that picture is refused."""
    result = propose(root, portfolio, platform)
    rows = result["rows"]
    if not 1 <= row <= len(rows):
        raise BulkError("there is no row %d: %s has %d proposed piece(s); run bulk.py propose again and choose a row it lists" % (row, root, len(rows)))
    chosen = rows[row - 1]
    if not SLUG_RE.match(slug or ""):
        raise BulkError("the slug %r is not a folder name a site can use; use lower-case letters, digits and hyphens, such as %s" % (slug, chosen["slug"]))
    if portfolio.startswith("_") or portfolio in RESERVED_PORTFOLIO_NAMES or not os.path.isdir(os.path.join(repo, "content", portfolio)):
        raise BulkError("content/%s/ is not a portfolio folder of this site; give a portfolio the site already has (one folder under content/ that "
                        "holds a page.md), because a new portfolio is made with the site's own steps first" % portfolio)
    dest = os.path.join(repo, "content", portfolio, slug)
    if os.path.exists(dest):
        raise BulkError("%s already exists and is not overwritten; choose another slug, or update that piece with the add-work skill" % dest)
    title = chosen["title"] if title is None else title
    if not isinstance(title, str) or not title.strip() or len(title.strip().splitlines()) != 1:
        raise BulkError("--title must be one line of text: say the piece's title in a few words, or leave --title off")
    title = title.strip()
    front = clean_front(["%s=%s" % kv for kv in (front or {}).items()])
    needs = portfolio_needs(repo, portfolio)
    missing = [k for k in needs if k not in front]
    if missing:
        raise BulkError("the %s portfolio needs %s in every piece, and none was given, so the build would refuse this one. Ask the person for %s, then "
                        "run it again with %s" % (portfolio, " and ".join(k + (" (" + needs[k] + ")" if needs[k] else "") for k in missing),
                                                  "it" if len(missing) == 1 else "each", " ".join("--set %s=<their answer>" % k for k in missing)))
    schema, note = _site_schema(repo)
    notes = [note] if note else []
    gallery = chosen["gallery"] and schema is not None and schema >= GALLERY_SCHEMA
    if chosen["gallery"] and not gallery:
        notes.append("the pictures are plain image lines, not a :::gallery: %s. A gallery needs the site at schema %d; the add-work skill says how to raise it"
                     % ("the site's schema is unknown" if schema is None else "this site is at schema %d" % schema, GALLERY_SCHEMA))
    stage = tempfile.mkdtemp(prefix="site-studio-bulk-")
    try:
        piece = os.path.join(stage, slug)
        media, originals = os.path.join(piece, "media"), os.path.join(piece, "originals")
        written, pdfs, pdf_names, original_names = [], [], set(), set()
        for rel in chosen["images"]:
            src = os.path.join(root, rel)
            got = _import_picture(src, media, resizer, chrome, platform)
            written.append(os.path.basename(got.path))
            notes += ["%s: %s" % (rel, n) for n in got.notes]
            os.makedirs(originals, exist_ok=True)
            shutil.copyfile(src, os.path.join(originals, _unused_name(os.path.basename(rel), original_names)))
        for rel in chosen["pdfs"]:
            os.makedirs(media, exist_ok=True)
            name = _unused_name(plan.clean_stem(rel) + ".pdf", pdf_names)
            shutil.copyfile(os.path.join(root, rel), os.path.join(media, name))
            pdfs.append(name)
        os.makedirs(piece, exist_ok=True)
        with open(os.path.join(piece, "index.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(_front(title, "media/" + written[0] if written else None, front) + "\n" + _body(written, pdfs, gallery))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.move(piece, dest)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    for n in notes:
        log(n)
    log("added row %d (%s) as %s: %d picture(s), %d PDF(s); give each picture its alt text, and preview before saving"
        % (row, chosen["name"], dest, len(written), len(pdfs)))
    return {"dir": dest, "media": written, "pdfs": pdfs, "notes": notes}
