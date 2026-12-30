"""The one answer to "may this path be touched", given before any call on it (design 2.0, 2.6).

It works on the text of the path and on what macOS already said about this program's permissions. Letter case and Unicode
form are ignored, because `documents` and `Documents` are one folder on a Mac. It never touches the disk.
"""

import unicodedata

from reach import mac

WITH_OWN_PERMISSION = ("Desktop", "Documents", "Downloads")
WITH_FULL_ACCESS = ("Movies", "Music", "Pictures", "Public")
NEVER_ENTERED = ("Library", ".Trash")
SKIPPED_NAMES = ("node_modules", ".git", ".trash")

WOULD_ASK, NOT_ALLOWED, CANNOT_TELL, APP_DATA, OUTSIDE, UNSAFE = (
    "would_ask", "not_allowed", "cannot_tell", "app_data", "outside", "unsafe")


def fold(text):
    """The form two names are compared in."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold())


def within(path, folder):
    """Whether a path is a folder or lies below it."""
    path, folder = fold(path), fold(folder)
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def plain(path):
    """Whether a path is absolute text with no part that steps back, repeats a slash or hides an end."""
    if not isinstance(path, str) or not path.startswith("/") or len(path) > 1024 or "\0" in path:
        return False
    return path == "/" or all(part not in ("", ".", "..") for part in path[1:].split("/"))


class Bounds:
    """The home folder, the open project, and what macOS said about this program."""

    def __init__(self, home, project, permissions):
        self.home, self.project, self.permissions = home, project, permissions

    def allowed(self, *names):
        """Whether macOS said every one of these is already allowed."""
        return all(self.permissions.get(name) == mac.ALLOWED for name in names)

    def home_folder_problem(self, name):
        """Why a folder at the top of the home folder may not be entered, or None."""
        known = {fold(one): one for one in WITH_OWN_PERMISSION + WITH_FULL_ACCESS + NEVER_ENTERED}.get(fold(name))
        if known is None:
            return None
        if known in NEVER_ENTERED:
            return APP_DATA
        if self.allowed("all_files"):
            return None
        if known in WITH_FULL_ACCESS:
            return CANNOT_TELL
        answer = self.permissions.get(known)
        return {mac.ALLOWED: None, mac.DENIED: NOT_ALLOWED, mac.UNDECIDED: WOULD_ASK}.get(answer, CANNOT_TELL)

    def problem(self, path):
        """Why a path may not be touched, or None. The organization's fixed files are asked for by name, not through here."""
        if not plain(path):
            return UNSAFE
        if within(path, "/Volumes"):
            if not self.project or not within(path, self.project):
                return OUTSIDE
            return None if self.allowed("removable", "network") else WOULD_ASK
        if within(path, self.home):
            rest = path[len(self.home.rstrip("/")) + 1:]
            return self.home_folder_problem(rest.split("/")[0]) if rest else None
        if self.project and within(path, self.project):
            return None
        return OUTSIDE
