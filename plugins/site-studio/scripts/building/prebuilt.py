"""prebuilt: the pages another generator made, built by publishing them (design-site-studio-handmade-sites section 8, dev 1274). Each file of
`site/prebuilt/` goes to its own path in the folder, byte for byte: nothing is decoded, expanded, stripped, added or re-encoded. Which files those
are is `configschema.prebuiltcheck`'s answer; whether they are current is `building.prebuiltrecord`'s.

    pages(files)               -> the output paths a menu, a redirect and the sitemap may name: every `.html` and `.htm` file, no other
    as_committed(cfg, files)   -> the output paths whose bytes are the committed ones, so no rule about line ends is asked of them; empty without the key
    home_problem(cfg, files)   -> the `Problem` of a hub or custom site that has no home page, or None: the one place that says where that page stands
    name_refusal(out)          -> (why, fix) when a file of that name is never published from the folder, or None. The record command asks it too.
    add_file(b, path)          -> publish the one file `path` (a repo path) of the builder `b`
    published(b, name)         -> True when the folder itself held the output file `name`, so the build does not write its own

`sitemap.xml` and `robots.txt` are the generator's when it wrote them. `CNAME` and `.nojekyll` say how GitHub serves the site, which `site.json`
decides, so one that differs from the build's is refused; a line end after the text is no difference. A name that begins `.git` is refused: git
would act on it in the public repository, and drop or rewrite the files beside it."""

import posixpath

from building.constants import HTML_EXTS
from building.outcomes import BuildError
from building.tokens import nfc
from configschema.diagnostics import make_problem
from configschema.prebuiltcheck import FOLDER, is_prebuilt, output_files, output_path, refused_suffix


def pages(files):
    """See the module docstring."""
    return set(nfc(out) for out in output_files(files) if out.lower().endswith(HTML_EXTS))


def as_committed(cfg, files):
    """See the module docstring."""
    return frozenset(nfc(out) for out in output_files(files)) if is_prebuilt(cfg) else frozenset()


def home_problem(cfg, files):
    """See the module docstring."""
    made = is_prebuilt(cfg)
    home = (FOLDER if made else "site/src/") + "index.html"
    if home in files:
        return None
    return make_problem("a %s site's home page is %s, and it is missing" % (cfg.siteKind, home), home, "missing", "a home page",
                        "have your generator write %s" % home if made else "add %s" % home)


def name_refusal(out):
    """See the module docstring."""
    if refused_suffix(out):
        return ("is a source map (%s), which holds the source files and often the maker's own folder names" % refused_suffix(out),
                "turn source maps off in your generator, then run it again")
    if any(part.lower().startswith(".git") for part in out.split("/")):
        return ("has a name git itself acts on, so it could change or drop the files published beside it",
                "git reads .gitattributes and .gitignore at the top of the repository, so write its rules there")
    return None


def _must_say(cfg, out):
    """The bytes the build itself writes at `out`, for the two files `site.json` decides; None for a CNAME the site has no use for."""
    if out == ".nojekyll":
        return b""
    return (cfg.domain + "\n").encode("utf-8") if cfg.cutover else None


def add_file(b, path):
    """See the module docstring."""
    out, data = output_path(path), b.files[path]
    refused = name_refusal(out)
    if refused:
        raise BuildError("%s %s; it is never published" % (path, refused[0]), path=path, fix="keep the file out of the folder: %s" % refused[1])
    if out in ("CNAME", ".nojekyll"):
        want = _must_say(b.cfg, out)
        if want is None:
            raise BuildError("%s names a domain, and site.json does not say the site is served from one ('cutover')" % path, path=path,
                             fix="remove the file, or set 'domain' and 'cutover' in site/site.json when the domain is ready")
        if data.rstrip(b"\n") != want.rstrip(b"\n"):
            raise BuildError("%s does not say what site.json does: it must hold %s" % (path, b.cfg.domain if out == "CNAME" else "nothing"),
                             path=path, fix="remove the file, and the build writes it")
    b.add(out, data, path)
    if out.lower().endswith(HTML_EXTS):
        b.pages[nfc(out)] = {"kind": "site", "source": path, "lastmod_src": path, "sitemap": posixpath.basename(out) != "404.html"}


def published(b, name):
    """See the module docstring."""
    return name in b.out and is_prebuilt(b.cfg) and b.owner[name.casefold()][1].startswith(FOLDER)
