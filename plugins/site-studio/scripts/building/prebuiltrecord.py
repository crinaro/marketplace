"""prebuiltrecord: whether a generator's committed output is current (design-site-studio-handmade-sites section 8.2, dev 1274). The generator is never
started. After running it, the person runs `build.py prebuilt-record`, which writes `site/prebuilt.json`: a fingerprint of the output and one of what
it was made from. `configschema.prebuiltcheck` says what the record may hold and which files count; this module reads git and the disk.

    record_main(argv)                    `build.py prebuilt-record --repo DIR`: reads the working tree, writes the record; 0, or 1 when it refuses
    check(repo, cfg, files, drafts)      -> `Checked` for a build. A publish build reads HEAD, and refuses on `problems`; a preview (`drafts`) reads the
                                         working tree, and warns. `files` is the build's input, whose `site/prebuilt.json` is the record asked.
    Checked(problems, count, same_output)   `count` is the number of source files, None with "elsewhere" or when they could not be read.

A FINGERPRINT is the SHA-256 of `<path> NUL <git blob id> LF` per file, in the order of the UTF-8 bytes of the path, read in NFC: macOS may hand back
a name in another form than git holds. The ids are those git holds at HEAD or would store from the disk, so the two agree once the files are
committed as they stand.

WHAT THE COMMAND REFUSES, because the publish would hold something else than the disk does: an output file git ignores, one git would store with
other bytes (line ends, a content filter), one git tracks under another case, a link, a repository inside the folder, and a name that is never
published (`prebuilt.name_refusal`). A preview warns of the same.

PARTIAL: it proves that nothing listed changed since someone recorded it, not that the output came from those sources."""

import argparse
import hashlib
import json
import os
import tempfile
from collections import namedtuple

from building import gitfiles
from building.outcomes import BuildError
from building.prebuilt import name_refusal
from building.tokens import nfc
from configschema import model
from configschema.diagnostics import SiteConfigError, make_problem
from configschema.prebuiltcheck import (
    ELSEWHERE,
    FOLDER,
    RECORD_COMMAND,
    RECORD_PATH,
    RECORD_SCHEMA,
    Record,
    is_junk,
    is_prebuilt,
    output_files,
    output_path,
    read_record,
    source_files,
    sources_elsewhere,
    tree_problems,
)

Checked = namedtuple("Checked", "problems count same_output")
_Now = namedtuple("_Now", "record outputs count problems")        # what stands there: a Record (a None in it could not be worked out)

NAMED = 5
AGAIN = "run your generator, run `%s`, then commit %s, %s and the sources together" % (RECORD_COMMAND, FOLDER, RECORD_PATH)
SAME = ("what 'sources' names changed since the last record, and the output did not. If you did not run your generator in between, run it and record "
        "again. The record keeps this, and each publish says it")


def fingerprint(ids):
    """See the module docstring. `ids` is {path: blob id}."""
    h = hashlib.sha256()
    for path, sha in sorted((nfc(p).encode("utf-8", "surrogateescape"), i.encode("ascii")) for p, i in ids.items()):
        h.update(path + b"\0" + sha + b"\n")
    return h.hexdigest()


def _some(paths):
    """`a, b and 3 more`; a name of no known encoding is shown, not printed as it is."""
    paths = [p.encode("utf-8", "backslashreplace").decode("utf-8") for p in paths]
    return ", ".join(paths[:NAMED]) + (" and %d more" % (len(paths) - NAMED) if len(paths) > NAMED else "")


def _fault(said, paths, expected, fix):
    return make_problem(said % _some(paths), paths[0], "%d file(s)" % len(paths), expected, fix)


def _sources(cfg, known):
    """(the source files among the paths `known`, [Problem] of the entries that name none)."""
    chosen, missing = source_files(cfg.prebuilt["sources"], known)
    return chosen, [make_problem("site.json: 'prebuilt.sources' names %s, and git holds no such file" % entry, "site/site.json", entry,
                                 "a file or a folder git tracks or would track",
                                 "correct the name (a folder ends with /), or remove it from the list; a file git ignores does not count")
                    for entry in missing]


def _at_head(repo, cfg):
    ids = gitfiles.head_ids(repo)
    outputs = output_files(ids)
    output = fingerprint(dict((p, ids[p]) for p in outputs.values()))
    if sources_elsewhere(cfg):
        return _Now(Record(output, ELSEWHERE, False), outputs, None, [])
    chosen, problems = _sources(cfg, ids)
    return _Now(Record(output, fingerprint(dict((p, ids[p]) for p in chosen)), False), outputs, len(chosen), problems)


# ---------------------------------------------------------------- the working tree

def _walk(repo):
    """([repo path] of every file of the folder on disk, junk left out, [Problem] of the links and repositories in it)."""
    files, links, inner = [], [], []
    top = os.path.join(repo, *FOLDER.rstrip("/").split("/"))
    if os.path.islink(top):
        return [], [_fault("%s is a link; only plain files are published", [FOLDER], "a folder", "have your generator write into a real folder there")]
    keys = {top: FOLDER}            # the repo path of each folder, built with `/` on every machine
    for folder, dirs, names in os.walk(top):
        rel = keys[folder]
        if ".git" in dirs or ".git" in names:
            inner.append(rel)
            dirs[:] = [d for d in dirs if d != ".git"]
            names = [n for n in names if n != ".git"]
        keys.update((os.path.join(folder, d), rel + d + "/") for d in dirs)
        for name in dirs + names:
            if os.path.islink(os.path.join(folder, name)):
                links.append(rel + name)
        files.extend(rel + n for n in names if not is_junk(rel + n) and rel + n not in links)
    out = []
    if links:
        out.append(_fault("%s: a link; only plain files are published", sorted(links), "a plain file", "have your generator copy the file there"))
    if inner:
        out.append(_fault("%s: a git repository of its own, so this one would not hold its files", sorted(inner), "a plain folder",
                          "remove the .git in it"))
    return sorted(files), out


def _would_differ(repo, files):
    """(the ids of the bytes on disk, [Problem] of the files git would store with other bytes). A file with a content filter is refused unasked: to ask
    git would run the filter."""
    raw, said = gitfiles.raw_ids(repo, files), gitfiles.attributes(repo, files)
    through = [p for p in files if gitfiles.has_filter(said[p])]
    stored = gitfiles.stored_ids(repo, [p for p in files if p not in through])
    other = [p for p in files if p in stored and stored[p] != raw[p]]
    out = []
    for paths, what in ((through, "goes through the git filter '%s', which stores something else" % said[through[0]]["filter"] if through else ""),
                        (other, "would be stored by git with other bytes, such as other line ends")):
        if paths:
            off = ["-text"] + ["-" + a for a in ("filter", "ident", "working-tree-encoding") if any(said[p][a] not in ("unspecified", "unset") for p in paths)]
            out.append(_fault("%s " + what.replace("%", "%%"), paths, "the bytes your generator wrote",
                              "add this line to .gitattributes at the top of the repository, as its last: %s** %s" % (FOLDER, " ".join(off))))
    return raw, out


def _record_ignored(repo, known):
    if RECORD_PATH in known or not os.path.exists(os.path.join(repo, *RECORD_PATH.split("/"))):
        return []
    return [_fault("%s: git ignores the record, so a publish would lack it", [RECORD_PATH], "a file git tracks or would track",
                   "take the rule out of .gitignore, then record again")]


def _on_disk(repo, cfg):
    if os.path.realpath(gitfiles.top_folder(repo)) != os.path.realpath(repo):
        raise BuildError("%s is not the top folder of its git repository, and 'prebuilt.sources' is read from there" % repo,
                         fix="name the top folder of the repository")
    known = gitfiles.known_paths(repo)
    files, problems = _walk(repo)
    by_name = dict((nfc(p), p) for p in known)
    by_case = dict((nfc(p).casefold(), p) for p, tracked in known.items() if tracked)
    unknown = [p for p in files if nfc(p) not in by_name]
    cased = [p for p in unknown if nfc(p).casefold() in by_case]
    ignored = [p for p in unknown if p not in cased]
    if cased:
        problems.append(_fault("%s: git holds this file under a name in another case, " + by_case[nfc(cased[0]).casefold()].replace("%", "%%"), cased,
                               "one spelling", "run `git rm -r --cached %s`, then `git add %s`" % (FOLDER, FOLDER)))
    if ignored:
        problems.append(_fault("%s: git ignores this file, so a publish would lack it", ignored, "a file git tracks or would track",
                               "take the rule out of .gitignore (`git check-ignore -v <file>` names it), or commit the file with `git add -f`"))
    for path in files:
        refused = name_refusal(output_path(path))
        if refused:
            problems.append(make_problem("%s %s; it is never published" % (path, refused[0]), path, "refused by the build", "no such file", refused[1]))
    raw, differ = _would_differ(repo, files)
    problems += differ
    problems += _record_ignored(repo, known)
    output = fingerprint(raw)
    if sources_elsewhere(cfg):
        return _Now(Record(output, ELSEWHERE, False), files, None, problems)
    chosen, missing = _sources(cfg, known)
    ids, filtered = gitfiles.disk_ids(repo, chosen)
    if filtered:
        problems.append(_fault("%s goes through the git filter '" + filtered[0][1].replace("%", "%%") + "', which site-studio does not run, and it changed "
                               "since git last read it", [p for p, _f in filtered], "a file git has read", "run `git add` on it, then record again"))
    whole = not (missing or filtered)
    return _Now(Record(output, fingerprint(ids) if whole else None, False), files, len(chosen) if whole else None, problems + missing)


# ---------------------------------------------------------------- the build

def _stale(record, now):
    """[Problem] of what `record` says and `now`, what stands there, does not."""
    out = []
    if record.output != now.output:
        out.append(make_problem("%s is not the output %s records: a file there was changed, added, removed or not committed since" % (FOLDER, RECORD_PATH),
                                FOLDER, "another output", "the recorded output", AGAIN))
    if ELSEWHERE in (record.sources, now.sources) and record.sources != now.sources:
        out.append(make_problem("%s was written before 'prebuilt.sources' in site.json changed" % RECORD_PATH, RECORD_PATH, "a record of other sources",
                                "a record of what site.json names", AGAIN))
    elif now.sources is not None and record.sources != now.sources:
        out.append(make_problem("the sources changed after the output was made: run your generator, then record it", RECORD_PATH, "other sources",
                                "the recorded sources", AGAIN))
    return out


def check(repo, cfg, files, drafts):
    """See the module docstring."""
    try:
        now = (_on_disk if drafts else _at_head)(repo, cfg)
    except BuildError as e:
        if not drafts:
            raise
        return Checked([make_problem("NOT CHECKED: whether the output is current: %s" % e, FOLDER, "not read", "a comparison", e.fix)], None, False)
    problems = list(now.problems)
    try:
        record = read_record(files.get(RECORD_PATH))
    except SiteConfigError as e:
        return Checked(problems + e.problems, now.count, False)
    return Checked(problems + _stale(record, now.record), now.count, record.same_output)


# ---------------------------------------------------------------- the command

def _old_record(path):
    """The record the file holds, or None: a missing or broken one says nothing, and writing it anew is its fix."""
    try:
        with open(path, "rb") as fh:
            return read_record(fh.read())
    except (OSError, SiteConfigError):
        return None


def _renewed(old, now):
    """True when the sources changed and the output did not, since `old` or at an earlier renewal over this same output: recording twice must not
    make the sentence go away."""
    if old is None or old.output != now.output or ELSEWHERE in (old.sources, now.sources):
        return False
    return old.same_output or old.sources != now.sources


def _write(path, record):
    data = {"schema": RECORD_SCHEMA, "output": record.output, "sources": record.sources}
    if record.same_output:
        data["sameOutput"] = True
    fd, tmp = tempfile.mkstemp(prefix=".prebuilt.json.", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(data, indent=2) + "\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def record(repo):
    """Write the record of the working tree at `repo`; returns the lines to print. Refuses with a `BuildError` or a `SiteConfigError`."""
    repo = gitfiles.top_folder(repo)
    cfg = model.load(os.path.join(repo, "site", "site.json"))
    if not is_prebuilt(cfg):
        raise BuildError("site.json has no 'prebuilt', so there is no output to record",
                         fix="add \"prebuilt\": {\"sources\": [...]} to site/site.json when your pages come from a generator")
    now = _on_disk(repo, cfg)
    problems = tree_problems(cfg, list(gitfiles.known_paths(repo)) + now.outputs) + now.problems
    if problems:
        raise BuildError("; ".join(p.message for p in problems), fix="fix each problem listed, then record again", problems=problems)
    path = os.path.join(repo, *RECORD_PATH.split("/"))
    same = _renewed(_old_record(path), now.record)
    _write(path, now.record._replace(same_output=same))
    problems = _record_ignored(repo, gitfiles.known_paths(repo))        # asked again: the file may be new
    if problems:
        raise BuildError(problems[0].message, fix="take the rule out of .gitignore", problems=problems)
    made = "made elsewhere" if now.count is None else "made from %s (%d file%s)" % (", ".join(cfg.prebuilt["sources"]), now.count, "" if now.count == 1 else "s")
    return (["recorded in %s: %d file%s in %s, %s" % (RECORD_PATH, len(now.outputs), "" if len(now.outputs) == 1 else "s", FOLDER, made)]
            + (["warning: " + SAME] if same else []) + ["now commit %s, %s and the sources together" % (FOLDER, RECORD_PATH)])


def record_main(argv):
    """See the module docstring."""
    ap = argparse.ArgumentParser(prog="build.py prebuilt-record", allow_abbrev=False,
                                 description="Record the output your generator wrote into %s, and what it was made from." % FOLDER)
    ap.add_argument("--repo", default=".", help="the dev repo (default: the current folder)")
    args = ap.parse_args(argv)
    try:
        for line in record(os.path.abspath(args.repo)):
            print(line)
        return 0
    except (BuildError, SiteConfigError) as e:
        print("prebuilt-record refused:")
        for p in getattr(e, "problems", None) or ():
            print("  - %s" % p.line())
        if not getattr(e, "problems", None):
            print("  - %s -- fix: %s" % (e, e.fix))
        return 1
