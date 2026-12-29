"""Which page text is new in a site's dev repo, by git (dev 1269).

    changed(repo, since)     [(path, new text, [(old path, old text)])] for every Markdown and HTML source under `content/` and `site/src/` that differs from
                             the commit `since`, an untracked file included. Raises `NotRead` rather than answer from a part.

A new file's old texts are every page text deleted since: a page that was moved is not new. A reference's `text.md` is left out: it is raw
material that is never published.
"""
import os
import subprocess

from contentmodel.errors import ContentError
from contentmodel.frontmatter import decode_text

ROOTS = ("content", "site/src")
KINDS = (".md", ".html", ".htm")


class NotRead(Exception):
    """git or a file did not answer; the text says which."""


def _git(repo, *args):
    try:
        p = subprocess.run(["git", "-C", repo] + list(args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise NotRead("git did not run (%s): install git, or run this where git works" % type(e).__name__)
    if p.returncode:
        raise NotRead("git %s failed: %s. Run this from the site's dev repo and give --since a commit it holds" % (args[0], (p.stderr.decode("utf-8", "replace").strip().splitlines() or ["no message"])[-1]))
    return p.stdout


def _is_page(path):
    return path.lower().endswith(KINDS) and not (path.startswith("content/references/") and path.endswith("/text.md"))


def _names(raw):
    return [n for n in raw.decode("utf-8", "surrogateescape").split("\0") if n]


def _decode(raw, path):
    try:
        return decode_text(raw, path)
    except ContentError as e:
        raise NotRead(str(e))


def _at(repo, commit, path):
    return _decode(_git(repo, "show", "%s:./%s" % (commit, path)), path)


def _now(repo, path):
    try:
        with open(os.path.join(repo, *path.split("/")), "rb") as h:
            return _decode(h.read(), path)
    except OSError as e:
        raise NotRead("%s could not be read (%s): check the file and its permissions, then run this again" % (path, type(e).__name__))


def changed(repo, since):
    commit = _git(repo, "rev-parse", "--verify", "--end-of-options", since + "^{commit}").decode("ascii", "replace").strip()
    rows = _names(_git(repo, "diff", "--no-renames", "--relative", "--name-status", "-z", commit, "--", *ROOTS))
    states = [(state[0], path) for state, path in zip(rows[0::2], rows[1::2]) if _is_page(path)]
    new = [p for s, p in states if s == "A"]
    new += [p for p in _names(_git(repo, "ls-files", "--others", "--exclude-standard", "-z", "--", *ROOTS)) if _is_page(p)]
    gone = [(p, _at(repo, commit, p)) for s, p in states if s == "D"]
    out = [(p, _now(repo, p), [(p, _at(repo, commit, p))]) for s, p in states if s not in "AD"]
    return sorted(out + [(p, _now(repo, p), gone) for p in new])
