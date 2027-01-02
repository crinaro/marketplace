"""starting.template -- the plugin's starter folders (`templates/starter/`, `templates/kinds/<kind>/`), walked, and the address a new site is served at.

Shared by `repos.py create` and `scaffold` (moved out of `repos.py`, dev 1293) and by `starting.files`.
"""
import os


def site_urls(owner, name):
    """(owner/name of the public repo, the address Pages will serve it at). A repo named
    <owner>.github.io is served at the root; any other repo at /<name>/ until a domain is set."""
    public = "%s/%s" % (owner, name)
    if name.lower() == ("%s.github.io" % owner).lower():
        return public, "https://%s" % name.lower()
    return public, "https://%s.github.io/%s" % (owner.lower(), name)


def dest_name(rel):
    return "/".join("." + p[4:] if p.startswith("dot-") else p for p in rel.split("/"))


def walk_template(root, skip_content=False):
    """(source path, destination-relative path) for every file under a template folder. A hub or
    custom site leaves the base's `content/` out: nothing builds it on those kinds."""
    for d, _dirs, files in os.walk(root):
        for f in files:
            src = os.path.join(d, f)
            rel = os.path.relpath(src, root).replace(os.sep, "/")
            if skip_content and rel.split("/")[0] == "content":
                continue
            yield src, dest_name(rel)
