"""The scan's fixed file list (claude-setup design r4 §1): F1 to F6, each with its root, its scope, its cap and what is taken.

`~/.claude.json` is read twice over one entry each, F2 for the user scope's servers and F3 for this project's local
servers; nothing else in it is used. The caps were measured for revision 3: that file grows with every project.
"""

import os

from readiness import gitwhere
from readiness.configscan import FileSpec
from readiness.refusal import Refusal

CAP = 1 << 20
ACCOUNT_CAP = 8 << 20
MOVED = "CLAUDE_CONFIG_DIR"


def table():
    """F1 to F6, in order."""
    return (
        FileSpec("F1", "home", (".claude", "settings.json"), "user", CAP, "settings"),
        FileSpec("F2", "home", (".claude.json",), "user", ACCOUNT_CAP, "account_servers"),
        FileSpec("F3", "home", (".claude.json",), "local", ACCOUNT_CAP, "account_project_servers"),
        FileSpec("F4", "project", (".mcp.json",), "project", CAP, "servers"),
        FileSpec("F5", "project", (".claude", "settings.json"), "project", CAP, "settings"),
        FileSpec("F6", "project", (".claude", "settings.local.json"), "local", CAP, "settings"),
    )


FILE_IDS = ("F1", "F2", "F3", "F4", "F5", "F6")
LOCAL_SETTINGS = "F6"


def elsewhere(project, home, system_name, budget):
    """`(LOCAL_SETTINGS,)` where the host keeps the local settings file of a repository somewhere other than this project
    folder, else `()`. Run once at start, never inside the scan's act (AI-SDLC security read 389, finding 2).

    Outside Windows a repository's local file is kept at its root, a linked copy's at the main checkout's, and a root that is
    the home folder keeps it in the project folder (the vendor's settings page, "Where Claude Code keeps the local file in a
    git repository", as fetched on 2026-12-06). Where that cannot be told, the root is taken to be elsewhere. Either way the
    project folder's own file is read, since the host still reads it (finding 3)."""
    if system_name == "windows":
        return ()
    try:
        if gitwhere.case(project, None, budget) == gitwhere.LINKED:
            return (LOCAL_SETTINGS,)
        found = gitwhere.nearest(project, budget)
    except Refusal:
        return (LOCAL_SETTINGS,)
    if found.state == "unreadable":
        return (LOCAL_SETTINGS,)
    if found.state != "found" or found.root == project:
        return ()
    if home is not None and os.path.realpath(found.root) == os.path.realpath(home):
        return ()
    return (LOCAL_SETTINGS,)
