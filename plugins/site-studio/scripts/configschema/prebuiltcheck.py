"""prebuiltcheck: a site whose pages another generator made (`site.json` `prebuilt`, schema 13): the checked key, the tree rule, and every answer
the build and the gate must share (design-site-studio-handmade-sites section 8, dev 1274). It reads no disk, runs no git and writes nothing.

STABLE SIGNATURES (a repo path is `site/prebuilt/about/index.html`; an output path is `about/index.html`; no path is NFC-normalised here):

  SiteConfig.prebuilt          -> {"sources": [repo path, ...]} or {"sources": "elsewhere"}; {} when the site has none.
  is_prebuilt(cfg)             -> True when the site's pages are the committed output of a generator.
  sources_elsewhere(cfg)       -> True when the generator lives in another repository, so nobody here can say whether the output is current.
  FOLDER, RECORD_PATH, ELSEWHERE   "site/prebuilt/", "site/prebuilt.json", "elsewhere".
  is_junk(path)                -> True for a file an operating system leaves in a folder (`.DS_Store`, `Thumbs.db`, `desktop.ini`, `._x`; any case).
                                  It is skipped everywhere: not published, not in a fingerprint. Any other odd name stays and is the gate's to refuse.
  output_path(repo_path)       -> the output path of a file of the folder; None for any other path and for junk.
  output_files(paths)          -> {output path: repo path} of the repo paths in the folder, junk left out, in sorted order.
                                  `menucheck.page_problems(menus, outputs)` takes its keys that end in `.html` or `.htm`, and no others: a menu names
                                  pages, and `index.html` is one only when the generator wrote it.
  refused_suffix(path)         -> the suffix (`.map`) of a kind of file never published from the folder, any case, or None.
  source_files(sources, paths) -> (files, missing): the paths of `paths` (every file git tracks or would track, repo paths) that the list `sources`
                                  names, sorted, each once, junk left out; and the entries of `sources` that name none. Never call it with "elsewhere".
  is_framework_mark(content)   -> True when an HTML comment is a mark a framework needs. `content` is what stands between `<!--` and `-->`, exactly.
  braces(text)                 -> (ours, others), each [(form, line)]: `ours` are this plugin's own forms with an argument (`{{link:work}}`,
                                  `{{#page:x}}`, `{{part:card ...}}`), which stay a finding; `others` are the page's text, counted and printed. Together
                                  they are every place the gate calls an unexpanded token on a hand-made page.
  Record, read_record(raw)     -> Record(output, sources, same_output), or `SiteConfigError` with a fix: below.
  tree_problems(cfg, files)    -> [Problem] (`treeschema.tree_schema_problems` asks it): the folder without the key, the key without the folder, and
                                  `site/src/` or `site/parts/` files beside the key. [] below schema 13, where 0.18.0 never read the folder.
  prebuilt_check(data, col)    -> the checked object; every fault goes to the collector `col`.

THE RECORD, `site/prebuilt.json`, written only by `build.py prebuilt-record` and committed with the output:

  {"schema": 1, "output": "<64 hex digits>", "sources": "<64 hex digits>" or "elsewhere", "sameOutput": true}

`output` is the fingerprint of `output_files`, `sources` that of `source_files`, each a SHA-256 in lower case over paths and git blob ids. `sources`
is "elsewhere" exactly when the key's is: a record that disagrees with the key on that is stale. `sameOutput` is there only when the record was
renewed after the sources changed and the output did not; it is `true` or absent, and never beside "elsewhere".
`read_record` takes the file's bytes (or text), or None when there is no such file, and refuses what it cannot read: it never guesses. The command
that writes the record must not stop on a broken old one, since writing it anew is the fix every refusal here names."""

import json
import re
import unicodedata
from collections import namedtuple

from configschema.configkeys import (
    GATE_JUNK_NAMES,
    LISTS_FOLDER,
    PARTS_FOLDER,
    PREBUILT_ELSEWHERE as ELSEWHERE,
    PREBUILT_FOLDER as FOLDER,
    PREBUILT_KEYS,
    PREBUILT_RECORD as RECORD_PATH,
)
from configschema.diagnostics import SiteConfigError, make_problem
from configschema.valuecheck import _bad, _kind, _shown, _str

HAND_FOLDER = "site/src/"
REFUSED_SUFFIXES = (".map",)            # a source map holds the source files, and often the maker's own folder names
FRAMEWORK_MARKS = ("", " ", "[", "[!", "]", "$", "/$", "$?", "$!")
NOT_BESIDE = ("text", "nav", "carried")     # keys nothing would read on such a site
RECORD_SCHEMA = 1
RECORD_KEYS = ("schema", "output", "sources", "sameOutput")
RECORD_COMMAND = "build.py prebuilt-record"
_RECORD_FIX = "run `%s`, which writes the whole file, then commit it" % RECORD_COMMAND

_PATTERN = re.compile(r"[*?\[\]{}]")
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")
_DRIVE = re.compile(r"[A-Za-z]:")
_FINGERPRINT = re.compile(r"[0-9a-f]{64}\Z")
_BRACES = re.compile(r"\{\{\s*[#/]?[A-Za-z]")            # `sitechecks.structure._UNEXPANDED`, held equal by the test of this module
_OURS = re.compile(r"\{\{\s*(?:#\s*(?:page|part|menu)|link|home|part|menuLinks|menu|value|text)\s*:\s*[^\s{}\"'=<>,]+"
                   r"(?=\s*\}\}|\s+[A-Za-z][A-Za-z0-9_-]*=\")")
_FORM_SHOWN = 60

Record = namedtuple("Record", "output sources same_output")


def _nfc(text):
    return unicodedata.normalize("NFC", text)


def is_prebuilt(cfg):
    """See the module docstring."""
    return bool(cfg.prebuilt)


def sources_elsewhere(cfg):
    """See the module docstring."""
    return is_prebuilt(cfg) and cfg.prebuilt["sources"] == ELSEWHERE


def is_junk(path):
    """See the module docstring."""
    name = path.rpartition("/")[2]
    return name.casefold() in [n.casefold() for n in GATE_JUNK_NAMES] or name.startswith("._")


def output_path(repo_path):
    """See the module docstring."""
    if not repo_path.startswith(FOLDER) or repo_path == FOLDER or is_junk(repo_path):
        return None
    return repo_path[len(FOLDER):]


def output_files(paths):
    """See the module docstring."""
    return dict((output_path(p), p) for p in sorted(paths) if output_path(p))


def refused_suffix(path):
    """See the module docstring."""
    return next((s for s in REFUSED_SUFFIXES if path.lower().endswith(s)), None)


def source_files(sources, paths):
    """See the module docstring."""
    if isinstance(sources, str):
        raise ValueError("source_files takes a list, and %r names no file here; ask sources_elsewhere(cfg) first" % sources)
    held = [(p, _nfc(p)) for p in paths if not is_junk(p)]
    found, missing = set(), []
    for entry in sources:
        want = _nfc(entry)
        here = [p for p, n in held if n == want or (want.endswith("/") and n.startswith(want))]
        found.update(here)
        if not here:
            missing.append(entry)
    return sorted(found), missing


def is_framework_mark(content):
    """See the module docstring."""
    return content in FRAMEWORK_MARKS


def braces(text):
    """See the module docstring."""
    ours, others = [], []
    line, counted = 1, 0
    for m in _BRACES.finditer(text):
        line, counted = line + text.count("\n", counted, m.start()), m.start()          # counted on from the last place: a page may be one long line
        form = text[m.start():m.start() + _FORM_SHOWN].split("\n")[0]
        close = form.find("}}")
        (ours if _OURS.match(text, m.start()) else others).append((form[:close + 2] if close >= 0 else form.rstrip(), line))
    return ours, others


# ---------------------------------------------------------------- the key

def _circular(entry):
    """Why a record over `entry` could never stay true, or None. Case is folded: on macOS and Windows `Site/` is `site/`."""
    segments = _nfc(entry).casefold().rstrip("/").split("/")
    if segments == ["site"]:
        return "the folder that holds the output and its record"
    if segments[:2] == FOLDER.rstrip("/").split("/"):
        return "the output itself"
    if segments[:2] == RECORD_PATH.split("/"):
        return "the record itself"
    if segments[0] == ".site-studio":
        return "a folder site-studio writes at each review and publish"
    if segments[0] == ".git":
        return "git's own folder, which changes at each commit"
    return None


def _source(value, where):
    """One entry of `sources`: a file, or a folder with a `/` at its end, written plainly from the top of the repository."""
    value = _str(value, where)
    body = value[:-1] if value.endswith("/") else value
    fix = "write it from the top of the repository, such as generator/ or package.json"
    if value.startswith("/") or _DRIVE.match(value):
        expected = "a path from the top of the repository, with no / at its start"
    elif "\\" in value or _CONTROL.search(value):
        expected = "a plain path, with / between its parts"
    elif _PATTERN.search(value):
        expected, fix = "a file or a folder, not a pattern", "name the folder that holds the files, with a / at its end"
    elif any(s in ("", ".", "..") for s in body.split("/")):
        expected = "a path with no empty part and no . or .."
    elif _circular(value):
        expected = "a file the generator reads, not %s" % _circular(value)
        fix = "name what your generator reads, such as generator/ or package.json"
    else:
        return value
    raise SiteConfigError("site.json: '%s' must be %s, got %s" % (where, expected, _shown(repr(value))), path=where, found=_shown(repr(value)),
                          expected=expected, fix=fix)


def _sources_check(raw, col):
    where = "prebuilt.sources"
    want = "a list of at least one path, or \"%s\"" % ELSEWHERE
    if raw == ELSEWHERE:
        return raw
    if not isinstance(raw, list) or not raw:
        found = "an empty list" if raw == [] else _shown(repr(raw)) if isinstance(raw, str) else _kind(raw)
        col.add("site.json: '%s' must be %s, got %s" % (where, want, found), where, found, want,
                "list what your generator reads, such as [\"generator/\", \"package.json\"], or write \"%s\" when it lives in another repository"
                % ELSEWHERE)
        return []
    out = []
    for i, value in enumerate(raw):
        at = "%s[%d]" % (where, i)
        ok, entry = col.run(_source, value, at)
        if not ok:
            continue
        if _nfc(entry) in [_nfc(e) for e in out]:
            col.add("site.json: '%s' lists %s twice" % (where, entry), at, entry, "each path once", "remove the repeated entry")
        else:
            out.append(entry)
    return out


def prebuilt_check(data, col):
    """See the module docstring. The key has no default to write away: `{}` lacks its `sources`."""
    raw = data["prebuilt"]
    if not isinstance(raw, dict):
        col.run(_bad, "prebuilt", "an object", raw)
        return {}
    for k in raw:
        if k not in PREBUILT_KEYS:
            col.add("site.json: unknown key 'prebuilt.%s'" % k, "prebuilt.%s" % k, "unknown key", "one of: " + ", ".join(PREBUILT_KEYS),
                    "remove 'prebuilt.%s'" % k)
    if "sources" not in raw:
        col.add("site.json: 'prebuilt.sources' is missing", "prebuilt.sources", "missing", "a value",
                "list what your generator reads, such as [\"generator/\"], or write \"%s\" when it lives in another repository" % ELSEWHERE)
        out = {}
    else:
        out = {"sources": _sources_check(raw["sources"], col)}
    if data.get("siteKind", "portfolio") == "portfolio":
        col.add("site.json: 'prebuilt' is for a hub or custom site; a portfolio site's pages are generated from content/", "prebuilt",
                "siteKind portfolio", "siteKind hub or custom", "set 'siteKind' to custom, or remove 'prebuilt'")
    for key in NOT_BESIDE:
        if data.get(key):
            col.add("site.json: '%s' and 'prebuilt' are both set, and nothing would read '%s': the generator's pages are published as they are"
                    % (key, key), key, "%s and prebuilt" % key, "one of the two", "remove '%s'" % key)
    return out


# ---------------------------------------------------------------- the tree

def tree_problems(cfg, files):
    """See the module docstring. `files` is {repo path: bytes} (or the paths alone), None when the caller holds no tree."""
    if files is None or cfg.schema < 13:
        return []
    made = output_files(files)
    if not is_prebuilt(cfg):
        if not made:
            return []
        fix = "move the folder out of site/, or remove it"
        if cfg.siteKind != "portfolio":
            fix = "add \"prebuilt\": {\"sources\": [...]} to site/site.json to publish it, or remove the folder"
        return [make_problem("%s holds files, and site.json has no 'prebuilt', so none of them would be published" % FOLDER, FOLDER,
                             "%d file(s), first %s" % (len(made), next(iter(made.values()))), "'prebuilt' in site.json, or no such folder", fix)]
    out = []
    if not made:
        out.append(make_problem("site.json sets 'prebuilt', and %s holds no file to publish" % FOLDER, FOLDER, "no file", "the generator's output",
                                "run your generator so that it writes into %s, run `%s`, and commit both (git must not ignore the folder); or "
                                "remove 'prebuilt'" % (FOLDER, RECORD_COMMAND)))
    for folder in (HAND_FOLDER, PARTS_FOLDER) + ((LISTS_FOLDER,) if cfg.schema >= 14 else ()):       # below 14 nobody reads site/lists/
        held = sorted(p for p in files if p.startswith(folder) and not is_junk(p))
        if held:
            out.append(make_problem("%s holds files, and site.json sets 'prebuilt', so none of them would be read" % folder, folder,
                                    "%d file(s), first %s" % (len(held), held[0]), "no file there beside 'prebuilt'",
                                    "remove %s, or have your generator write those pages; or remove 'prebuilt' to publish the pages you write" % folder))
    return out


# ---------------------------------------------------------------- the record

def _record_error(said, found, expected, fix):
    return SiteConfigError("%s %s" % (RECORD_PATH, said), path=RECORD_PATH, found=found, expected=expected, fix=fix)


def _once(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _record_error("holds the key %r twice" % k, "a repeated key", "each key once", fix=_RECORD_FIX)
        out[k] = v
    return out


def read_record(raw):
    """See the module docstring."""
    if raw is None:
        raise _record_error("is missing, so nothing says the output is current", "missing", "the record of the output",
                            fix=_RECORD_FIX)
    try:
        data = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw, object_pairs_hook=_once)
    except SiteConfigError:
        raise
    except (ValueError, RecursionError):            # UnicodeDecodeError is a ValueError
        raise _record_error("cannot be read as JSON", "a broken file", "one JSON object", fix=_RECORD_FIX)
    if not isinstance(data, dict):
        raise _record_error("must hold one JSON object", _kind(data), "one JSON object", fix=_RECORD_FIX)
    schema = data.get("schema")
    if type(schema) is int and schema > RECORD_SCHEMA:
        raise _record_error("was written by a newer site-studio (its schema is %d)" % schema, "schema %d" % schema, "schema %d" % RECORD_SCHEMA,
                            fix="update site-studio")
    if type(schema) is not int or schema != RECORD_SCHEMA:
        raise _record_error("must say \"schema\": %d" % RECORD_SCHEMA, repr(schema), "schema %d" % RECORD_SCHEMA, fix=_RECORD_FIX)
    for k in data:
        if k not in RECORD_KEYS:
            raise _record_error("holds the unknown key %r" % k, "unknown key", "one of: " + ", ".join(RECORD_KEYS), fix=_RECORD_FIX)
    for k in ("output", "sources"):
        value = data.get(k)
        if not (isinstance(value, str) and (_FINGERPRINT.match(value) or (k == "sources" and value == ELSEWHERE))):
            raise _record_error("holds no fingerprint in '%s'" % k, "missing" if k not in data else _kind(value), "64 hex digits",
                                fix=_RECORD_FIX)
    if "sameOutput" in data and (data["sameOutput"] is not True or data["sources"] == ELSEWHERE):
        raise _record_error("holds a 'sameOutput' the command never writes", repr(data["sameOutput"]),
                            "true beside a fingerprint of the sources, or no such key", fix=_RECORD_FIX)
    return Record(data["output"], data["sources"], "sameOutput" in data)
