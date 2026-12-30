"""Reading the commit's blobs or the working tree: every input of a build comes through here (git plumbing, no
clock beyond the commit dates).

Since 0.19.0 also the blob ids a generator's record is made of (`prebuiltrecord`, dev 1274). An id says what git holds, or would hold, for a file:

    head_ids(repo)              {path: id} of the whole commit at HEAD
    disk_ids(repo, paths)       {path: id} git would store for `paths` of the working tree, and [(path, filter)] it cannot say without running a filter
    raw_ids(repo, paths)        {path: id} of the files' own bytes, no setting or attribute asked
    stored_ids(repo, paths)     {path: id} of the bytes git would store for them as new files. Never give it a file with a `filter`: git would run it
    top_folder(repo)            the top folder of the repository
    known_paths(repo)           {path: tracked or not} of every file on disk that git tracks or would track: what it ignores is not there
    attributes(repo, paths)     {path: {attribute: value}} of `ATTRIBUTES`, the ones that change what git stores

`repo` is the top folder of the repository. A folder that is a repository of its own (a submodule) is one path that ends in `/`, and its id is the
commit it stands at. NOTHING OF THE PERSON'S PROJECT RUNS: every call is made with no hook and no file-system monitor, and where git might call a
content filter its command is emptied, so a file one would rewrite is named instead."""

import os
import posixpath
import subprocess
import time

from building.constants import JUNK_NAMES
from building.outcomes import BuildError


# ---------------------------------------------------------------- git access

QUIET = ("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false")       # a monitor is a program of the person's that `ls-files` would start
ATTRIBUTES = ("filter", "ident", "text", "working-tree-encoding")


def _git(repo, args, data=None, settings=()):
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith("GIT_"))
    env["LC_ALL"] = "C"
    try:
        p = subprocess.run(["git", "-C", repo] + list(QUIET + tuple(settings)) + list(args), input=data, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        raise BuildError("git cannot be run: %s" % e, fix="install git and make sure it is on your PATH")
    if p.returncode != 0:
        raise BuildError("git %s failed: %s" % (args[0], p.stderr.decode("utf-8", "replace").strip()), fix="run git in the dev repo yourself, fix what it reports, then build again")
    return p.stdout


def _is_shallow(repo):
    return _git(repo, ["rev-parse", "--is-shallow-repository"]).strip() == b"true"


def _decode_path(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise BuildError("a path under site/ or content/ is not valid UTF-8: %r" % raw, fix="rename the file with a UTF-8 name, or remove it from site/ and content/")


def _is_junk(path):
    return posixpath.basename(path) in JUNK_NAMES


def _commit_files(repo):
    """{path: bytes} for site/ and content/ at HEAD, from the commit's blobs."""
    try:
        out = _git(repo, ["ls-tree", "-r", "-z", "HEAD", "--", "site", "content"])
    except BuildError as e:
        raise BuildError("cannot read HEAD (%s)" % e, fix="make at least one commit in the dev repo, then build again")
    entries = []
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, _, rawpath = rec.partition(b"\t")
        mode, typ, sha = meta.decode("ascii").split()
        path = _decode_path(rawpath)
        if typ != "blob" or mode == "120000":
            raise BuildError("%s is a symlink or submodule; the build reads regular files only" % path, fix="replace the symlink or submodule with the real file or folder")
        if not _is_junk(path):
            entries.append((path, sha))
    files = {}
    if entries:
        shas = "".join("%s\n" % s for _p, s in entries).encode("ascii")
        blob = _git(repo, ["cat-file", "--batch"], data=shas)
        pos = 0
        for path, sha in entries:
            nl = blob.index(b"\n", pos)
            head = blob[pos:nl].decode("ascii").split()
            if len(head) != 3 or head[1] != "blob":
                raise BuildError("git cat-file could not read %s" % path, fix="run `git fsck` in the dev repo, then build again")
            size = int(head[2])
            files[path] = blob[nl + 1:nl + 1 + size]
            pos = nl + 1 + size + 1
    return files


def _disk_files(repo):
    """{path: bytes} for tracked and untracked-but-not-ignored files under site/ and content/."""
    out = _git(repo, ["ls-files", "-z", "--cached", "--others", "--exclude-standard",
                      "--", "site", "content"])
    files = {}
    for raw in out.split(b"\0"):
        if not raw:
            continue
        path = _decode_path(raw)
        full = os.path.join(repo, path)
        if _is_junk(path) or not os.path.isfile(full):
            continue
        if os.path.islink(full):
            raise BuildError("%s is a symlink; the build reads regular files only" % path, fix="replace the symlink with the real file")
        with open(full, "rb") as fh:
            files[path] = fh.read()
    return files


def _last_commit_epoch(repo, paths):
    out = _git(repo, ["log", "-1", "--format=%ct", "HEAD", "--"] + list(paths), ).strip()
    return int(out) if out else None


def _utc_date(epoch):
    return time.strftime("%Y-%m-%d", time.gmtime(epoch))


# ---------------------------------------------------------------- blob ids (dev 1274)

def _names(raw):
    """The paths of a NUL list; one that is not UTF-8 keeps its bytes, since a source may be named anything."""
    return [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]


def _raw(text):
    return text.encode("utf-8", "surrogateescape")


def head_ids(repo):
    """See the module docstring."""
    out = {}
    for rec in _names(_git(repo, ["ls-tree", "-r", "-z", "HEAD"])):
        meta, _tab, path = rec.partition("\t")
        _mode, kind, sha = meta.split()
        out[path + "/" if kind == "commit" else path] = sha
    return out


def _index(repo):
    """{path: id} of what git tracks, a submodule's path with its `/`."""
    out = {}
    for rec in _names(_git(repo, ["ls-files", "-s", "-z"])):
        meta, _tab, path = rec.partition("\t")
        mode, sha, _stage = meta.split()
        out[path + "/" if mode == "160000" else path] = sha
    return out


def _full(repo, path):
    return os.path.join(repo, *path.rstrip("/").split("/"))


def known_paths(repo):
    """See the module docstring."""
    out = dict((p, True) for p in _index(repo) if os.path.lexists(_full(repo, p)))
    for path in _names(_git(repo, ["ls-files", "-z", "--others", "--exclude-standard"])):
        out.setdefault(path, False)
    return out


def attributes(repo, paths):
    """See the module docstring."""
    out = {}
    if paths:
        said = _names(_git(repo, ["check-attr", "-z", "--stdin"] + list(ATTRIBUTES), data=b"".join(_raw(p) + b"\0" for p in paths)))
        for path, name, value in zip(said[0::3], said[1::3], said[2::3]):
            out.setdefault(path, {})[name] = value
    return out


def _quoted(path):
    """A line of `hash-object --stdin-paths`: the path, or git's C form of one that a line cannot hold as it is."""
    raw = _raw(path)
    if raw.startswith(b'"') or any(c < 32 for c in raw):
        raw = b'"' + b"".join(b"\\%03o" % c if c < 32 or c in b'"\\' else bytes((c,)) for c in raw) + b'"'
    return raw + b"\n"


def _hashed(repo, paths, *options):
    paths = list(paths)
    if not paths:
        return {}
    said = _git(repo, ["hash-object"] + list(options) + ["--stdin-paths"], data=b"".join(_quoted(p) for p in paths), settings=("-c", "core.safecrlf=false"))
    return dict(zip(paths, said.decode("ascii").split()))


def raw_ids(repo, paths):
    """See the module docstring."""
    return _hashed(repo, paths, "--no-filters")


def stored_ids(repo, paths):
    """See the module docstring."""
    return _hashed(repo, paths)


def top_folder(repo):
    """See the module docstring."""
    return os.path.normpath(os.fsdecode(_git(repo, ["rev-parse", "--show-toplevel"]).rstrip(b"\r\n")))


def has_filter(said):
    """True when the attributes `said` of one file name a content filter."""
    return said["filter"] not in ("unspecified", "unset", "set")


def _changed(repo):
    """The tracked paths whose file is not what git holds, compared as git compares them, but with every content filter emptied: a file one would
    rewrite counts as changed unless git knows by its date that it is not."""
    off = ["-c", "core.safecrlf=false", "-c", "diff.autoRefreshIndex=true"]
    # every configured filter, so none can start; `config` exits 1 when there is none, and `--list` does not
    for key in sorted(set(k.rpartition(".")[0] for k in _names(_git(repo, ["config", "--list", "--name-only", "-z"])) if k.lower().startswith("filter."))):
        if "=" in key or "\n" in key:
            raise BuildError("the git filter %r cannot be switched off for one command, so the files cannot be compared" % key[len("filter."):],
                             fix="rename that filter in your git settings")
        off += ["-c", key + ".clean=", "-c", key + ".process=", "-c", key + ".required=false"]
    return set(_names(_git(repo, ["--no-optional-locks", "diff", "--name-only", "-z", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-relative",
                                  "--ignore-submodules=all"], settings=off)))


def disk_ids(repo, paths):
    """See the module docstring. A tracked file that has not changed has the id git holds: `hash-object` alone would name another for a file that
    was committed with CRLF line ends before `core.autocrlf` was set, though git leaves such a file as it is."""
    out, left, filtered = {}, [], []
    held, changed = _index(repo), _changed(repo)
    for path in paths:
        full = _full(repo, path)
        if path.endswith("/"):
            # a submodule that was never fetched is an empty folder, where git would answer for the repository around it
            there = os.path.lexists(os.path.join(full, ".git"))
            out[path] = _git(full, ["rev-parse", "HEAD"]).decode("ascii").strip() if there else held.get(path, "")
        elif path in held and path not in changed:
            out[path] = held[path]
        elif os.path.islink(full):
            out[path] = _git(repo, ["hash-object", "--no-filters", "--stdin"], data=os.fsencode(os.readlink(full))).decode("ascii").strip()
        else:
            left.append(path)
    said = attributes(repo, left)
    for path in list(left):
        if has_filter(said[path]):
            filtered.append((path, said[path]["filter"]))
            left.remove(path)
    out.update(_hashed(repo, left))
    return out, filtered
