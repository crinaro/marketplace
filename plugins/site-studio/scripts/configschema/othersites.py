"""othersites: the paths of the site's domain that belong to other sites (`site.json` `otherSites`, schema 13;
design-site-studio-handmade-sites sections 4 and 5, dev 1274). One matching rule, for the build, the gate and the preview.

STABLE SIGNATURES (other modules call exactly these; `entries` is `SiteConfig.otherSites`, a list such as `["/catalog/"]`):

  owner(entries, address, from_rel=None)   -> the entry the LINK `address` is under, or None. `address` is a path from the root of the
      domain (`/catalog/x?a=1#b`); with `from_rel` (the output path of the page that writes it) it may be relative. An address with a
      scheme or a host is never under an entry here: the caller removes the site's own origin first (`sitechecks/address.py` does).
  owner_ignoring_case(entries, address, from_rel=None) -> the entry a link would be under if case did not count, or None: ask it only when
      `owner` says None, to name the listed spelling. It never makes a link pass.
  owner_of_output(entries, out)            -> the entry the OUTPUT PATH `out` (`catalog/index.html`, as written on disk, never
      percent-decoded) is at or under, ignoring case, or None. The build refuses such an output.
  browser_path(address, from_rel=None)     -> (path, tail) of `address` as a browser resolves it, `path` from the root with its segments
      still percent-encoded and `tail` its query and fragment; None when it names another host, has a scheme, or has no path.
  served_at_root(cutover, preview_url, public_repo) -> the one definition of "this site is served at the root of its host";
      callers use `SiteConfig.served_at_root()`.
  is_account_repo(public_repo)             -> True when `owner/name` is the account's own site, `<owner>/<owner>.github.io`.
  other_sites_check(data, col)             -> the checked list; every fault goes to the collector `col`.

THE RULE for a link (design section 4): read it as a browser does (trimmed, tabs and newlines dropped, `\\` as `/`, `.` and `..` resolved
with their `%2e` forms), split on `/`, percent-decode each segment, NFC, then compare WHOLE segments, case exact. An address with a segment
that decodes to something holding `/` or `\\` is under no entry: a server may read it as another path than the browser showed.
Standard library only; imports nothing from `contentmodel` or `sitechecks` (both import this package)."""

import re
import unicodedata
from urllib.parse import quote, unquote, urlsplit

from configschema.valuecheck import _bad, _shown

RESERVED = "site-studio"            # the folder the plugin's own files are published in
_EDGE = re.compile(r"^[\x00-\x20]+|[\x00-\x20]+$")
_TAB_NL = re.compile(r"[\t\n\r]")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_ONE_DOT = (".", "%2e")
_TWO_DOTS = ("..", ".%2e", "%2e.", "%2e%2e")
_NOT_PLAIN = re.compile(r"[%?#\\*\[\]{}\s\x00-\x1f\x7f]")


def browser_path(address, from_rel=None):
    """See the module docstring."""
    text = _TAB_NL.sub("", _EDGE.sub("", address))
    if _SCHEME.match(text):
        return None
    cut = re.search(r"[?#]", text)
    path, tail = (text[:cut.start()], text[cut.start():]) if cut else (text, "")
    path = path.replace("\\", "/")
    if not path or path.startswith("//"):
        return None
    if not path.startswith("/"):
        if from_rel is None:
            return None
        folder = from_rel.rpartition("/")[0]
        path = "/" + (quote(folder) + "/" if folder else "") + path
    segments = path.split("/")[1:]
    out = []
    for i, seg in enumerate(segments):
        last = i == len(segments) - 1
        if seg.lower() in _TWO_DOTS:
            out = out[:-1]
        elif seg.lower() not in _ONE_DOT:
            out.append(seg)
            continue
        if last:                    # `/a/..` and `/a/.` name a folder, as `/` and `/a/` do
            out.append("")
    return "/" + "/".join(out), tail


def _entry_segments(entry):
    return unicodedata.normalize("NFC", entry).strip("/").split("/")


def _under(entries, segments, fold):
    """The entry whose segments `segments` starts with, or None."""
    want = [s.casefold() for s in segments] if fold else segments
    for entry in entries:
        have = _entry_segments(entry)
        if fold:
            have = [s.casefold() for s in have]
        if want[:len(have)] == have:
            return entry
    return None


def _link_owner(entries, address, from_rel, fold):
    if not entries:
        return None
    read = browser_path(address, from_rel)
    if read is None:
        return None
    segments = [unicodedata.normalize("NFC", unquote(s)) for s in read[0].split("/")[1:]]
    if any("/" in s or "\\" in s for s in segments):
        return None
    return _under(entries, segments, fold)


def owner(entries, address, from_rel=None):
    """See the module docstring."""
    return _link_owner(entries, address, from_rel, False)


def owner_ignoring_case(entries, address, from_rel=None):
    """See the module docstring."""
    return _link_owner(entries, address, from_rel, True)


def owner_of_output(entries, out):
    """See the module docstring."""
    return _under(entries or (), unicodedata.normalize("NFC", out).split("/"), True)


def is_account_repo(public_repo):
    """See the module docstring."""
    account, _sep, name = (public_repo or "").lower().partition("/")
    return bool(account) and name == account + ".github.io"


def served_at_root(cutover, preview_url, public_repo):
    """True when the site is served at the root of its host (design section 5): `cutover` is true, or it is the account's own site, whose
    `previewUrl` has no path and names the host `<owner>.github.io` of the `<owner>/<owner>.github.io` in `publicRepo` (GitHub gives the
    short address only to that repository). Anything else, a missing address included, is not: read from the config, never from the
    address a build uses, because `accept` and `preview` use stand-in addresses that look like roots."""
    if cutover is True:
        return True
    if not isinstance(preview_url, str) or not isinstance(public_repo, str) or not is_account_repo(public_repo):
        return False
    try:
        u = urlsplit(preview_url)
    except ValueError:
        return False
    return (u.scheme == "https" and u.path in ("", "/") and not u.query and not u.fragment
            and u.netloc.lower() == public_repo.lower().partition("/")[2])


def _entry_fault(entry):
    """What is wrong with the text of one entry, as (expected, fix), or None."""
    if not entry.startswith("/") or not entry.endswith("/"):
        return "a path that starts and ends with /", "write it from the root of the domain, such as /catalog/"
    if entry == "/":
        return "a path below the root, not / alone", "name the folder the other site is in, such as /catalog/"
    if _NOT_PLAIN.search(entry):
        return "a plain path, with no %, ?, #, \\, space or pattern", "write the folder's name as it is, such as /catalog/"
    segments = entry.strip("/").split("/")
    if "" in segments or "." in segments or ".." in segments or entry.startswith("//") or entry.endswith("//"):
        return "a path with no empty part and no . or ..", "write the whole path plainly, such as /tools/map/"
    if segments[0].casefold() == RESERVED:
        return "a path outside /%s/" % RESERVED, "remove it: this site's own files are published in that folder"
    return None


def other_sites_check(data, col):
    """`otherSites` (schema 13) of the decoded site.json `data`: a list of paths that belong to other sites, each written plainly, none
    repeated and none inside another. It needs `domain`, or a site already at the root of its host: without either, that root is not this
    site's to describe. `[]` is the default and is written away."""
    raw = data["otherSites"]
    if not isinstance(raw, list):
        col.run(_bad, "otherSites", "a list of paths", raw)
        return []
    out = []
    for i, value in enumerate(raw):
        at = "otherSites[%d]" % i
        if not isinstance(value, str):
            col.run(_bad, at, "a path", value)
            continue
        fault = _entry_fault(value)
        if fault:
            col.add("site.json: '%s' must be %s, got %s" % (at, fault[0], _shown(repr(value))), at, _shown(repr(value)), fault[0], fault[1])
            continue
        entry = unicodedata.normalize("NFC", value)
        inside = owner(out, quote(entry)) or next((e for e in out if owner([entry], quote(e))), None)
        if entry in out:
            col.add("site.json: 'otherSites' lists %s twice" % entry, at, entry, "each path once", "remove the repeated entry")
        elif inside:
            col.add("site.json: 'otherSites' lists %s and %s, and one is inside the other" % (inside, entry), at, entry,
                    "paths that are not inside each other", "keep the outer one: it covers everything under it")
        else:
            out.append(entry)
    if raw and data.get("domain") is None and not served_at_root(data.get("cutover"), data.get("previewUrl"), data.get("publicRepo")):
        col.add("site.json: 'otherSites' needs 'domain': this site is not served at the root of its address, so the paths there are "
                "not its own to describe", "otherSites", "no domain", "a domain, or the account's own <owner>.github.io site",
                "set 'domain', or remove 'otherSites'")
    return out
