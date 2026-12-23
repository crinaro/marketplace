"""adoption.previewing -- rung 1 of the ladder: `adopt.py preview` shows the converted site without changing anything of the person's (G1, dev 1013;
design-site-studio-details-import-windows 5.2).

Part of the `adoption` package behind the entry point `adopt.py`. The ladder is preview, looks, checks, and publishing last: the person keeps editing the files they
have, and their own builder or their own hand pushes stay the publisher on every rung but the last, because nothing is converted until `apply`.

WHAT IT DOES. `converted(repo)` gives the converted site as `{path: bytes}`: for a hand-made basis the copy under `site/src/` plus the `site/site.json` the basis implies
(`handmade.converted_files`), for any other repo the files `apply` would commit (`wouldwrite.snapshot`, the tree the publish checks read). `serve` writes those into a
scratch folder OUTSIDE the repo, makes it a throw-away git repo there, and runs `preview.py --repo <scratch>` as a subprocess (an entry point is never imported:
segmentation G5), copying its lines. It reads the repo's last commit, never the working tree, so what is shown is what `apply` would convert, and it writes nothing
inside the repo: not a file, not a ref, not an object (`tests/test_adoption_gradual.py` measures all three).

NOT A PUBLISH. The page is served on 127.0.0.1 by `preview.py` and the scratch folder is removed when it ends. Nothing here starts a browser, `gh` or a push.
"""
import os
import shutil
import subprocess
import sys
import tempfile

from adoption import handmade, wouldwrite
from adoption.base import PLUGIN, Refused, git
from adoption.parity import preconditions
from adoption.plan import _plan_for, load_plan
from adoption.tree import Tree

PREVIEW = os.path.join(PLUGIN, "scripts", "preview.py")
IDENTITY = {"GIT_AUTHOR_NAME": "site-studio preview", "GIT_AUTHOR_EMAIL": "preview@example.invalid",
            "GIT_COMMITTER_NAME": "site-studio preview", "GIT_COMMITTER_EMAIL": "preview@example.invalid"}


def converted(repo, out=print):
    """`{path: bytes}`: the converted site this repo's last commit would become. Reads only."""
    plan = load_plan(repo)
    if handmade.is_hand_made(plan):
        return handmade.converted_files(Tree(repo, "HEAD"), plan)
    basis, tree, data = preconditions(repo)
    for line in basis.up_front():
        out(line)
    return wouldwrite.snapshot(wouldwrite.conversion(tree, data, _plan_for(repo, basis.sha, out), mode="check")).files


def scratch_repo(files):
    """A scratch folder holding `files` as one commit of a throw-away git repo, outside any repo of the person's. The caller removes it."""
    root = tempfile.mkdtemp(prefix="site-studio-adopt-preview-")
    try:
        for path, blob in sorted(files.items()):
            full = os.path.join(root, *path.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as fh:
                fh.write(blob)
        git(root, "init", "-q")
        git(root, "add", ".", env=IDENTITY)
        git(root, "commit", "-q", "-m", "preview", env=IDENTITY)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return root


def serve(repo, seconds=0, port=0, out=print):
    """Serve the converted site: print what `preview.py` prints (its first line is the address) until it ends. Returns its exit code (0 done, 1 refused)."""
    files = converted(repo, out)
    if not any(p.startswith("site/") for p in files):
        raise Refused("there is nothing converted to show yet; run `adopt.py hand-made O/N` for a hand-made site, or `adopt.py inventory` for one with an old builder")
    root = scratch_repo(files)
    try:
        cmd = [sys.executable, "-X", "utf8", "-B", PREVIEW, "--repo", root, "--port", str(port)] + (["--seconds", str(seconds)] if seconds else [])
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        try:
            for line in proc.stdout:
                out(line.rstrip("\n").replace(root, "<scratch>"))
                sys.stdout.flush()
            return proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            return proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.stdout.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)
