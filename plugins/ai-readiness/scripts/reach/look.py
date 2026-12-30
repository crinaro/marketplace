"""The look: fixed files, then known projects, then a walk by name (design 2.0). It returns what was found and writes nothing.

Every path goes through `Bounds.problem` before it is touched. The person's fixed settings files are read whatever a rule
says; the rules in them then keep the rest of the look out.
"""

import os
import time
from collections import OrderedDict, deque

from reach import places, settings
from reach.bounds import SKIPPED_NAMES, Bounds, fold, plain, within
from reach.denied import Denied
from reach.disk import FILE, FOLDER, LINK, Disk, Unread
from reach.refusal import Refusal

SECONDS, LEVELS, ENTRIES, MOST_PROJECTS, MOST_TOP, MOST_LINKS = 10.0, 8, 100000, 200, 500, 20
READ, ODD, ABSENT, FORMAT = "read", "read_partly", "absent", "format"
MANUAL, AUTO = "default", "auto"
WHY_HOME = ("This looks at one project. Open a project folder, not your home folder or a whole disk, and run it again. "
            "Nothing was read.")
WHY_PROJECT = "The open project's folder could not be used, so nothing was read. Open a project folder of yours and run it again."


class Read:
    """One settings file: where it is, whose it is, how reading it went, and what it sets."""

    def __init__(self, path, scope, kind, result, taken=None, project=None, tool="Claude Code"):
        self.path, self.scope, self.kind, self.result, self.taken = path, scope, kind, result, taken
        self.project, self.tool = project, tool


class Found:
    """Everything one look found."""

    def __init__(self, home, project):
        self.home, self.project = home, project
        self.repository = project
        self.local_here = False                             # whether the project's own local file is the one Claude Code reads
        self.files, self.others, self.elsewhere = [], [], []
        self.credentials, self.credentials_denied = [], []  # (kind, path, rules), (kind, the file whose rule it is)
        self.signins = []                                   # (kind, path) of every one, a rule's own included, for the secret scan
        self.folders = []                                   # (name, why not looked in or None, a rule's file or None)
        self.added = []                                     # folders the settings add
        self.hidden = 0
        self.project_problem = None
        self.notices = []
        self.unreached = []
        self.skipped = OrderedDict()                        # why: the paths, or (path, the file whose rule it is)
        self.home_closed = None                             # the file whose rule closes the whole home folder
        self.old_assessment = self.home_repository = False
        self.mode, self.mode_from, self.read_block = None, None, None
        self.permissions = {}

    def taken(self, tool="Claude Code"):
        """The files that were read, with what each sets."""
        return [one for one in self.files + self.others if one.taken is not None and one.tool == tool]

    def skip(self, why, path):
        self.skipped.setdefault(why, []).append(path)


class Look:
    """One look with one set of limits."""

    def __init__(self, home, project, config, permissions, disk=None, clock=time.monotonic, placeholders_off=True):
        self.disk = disk or Disk()
        self.home, self.project, self.config = home, project, config or home + "/.claude"
        self.moved = bool(config)
        self.bounds = Bounds(home, project, permissions)
        self.clock, self.placeholders_off = clock, placeholders_off
        self.found = Found(home, project)
        self.found.permissions = dict(permissions)
        self.denied = Denied(home, project, self.resolve)
        self.rules_known = True
        self.seen = set()

    # one file

    def read(self, path, scope, kind, project=None, tool="Claude Code", cap=places.CAP, mine=False):
        """One settings file, kept in what was found unless it is absent."""
        taken = None
        try:
            taken = settings.take(kind, self.disk.read(path, cap, mine))
            result = ODD if taken.odd else READ
        except Unread as unread:
            result = unread.code
        return Read(path, scope, kind, result, taken, project, tool)

    def resolve(self, path):
        """Where a path leads through links, as far as it may be followed; the text it stopped at where it may not."""
        for _ in range(MOST_LINKS):
            parts, moved = path.split("/")[1:], None
            for count in range(1, len(parts) + 1):
                walked = "/" + "/".join(parts[:count])
                if within(self.home, walked) or within(self.project, walked):
                    continue
                if not walked.strip("/") or self.bounds.problem(walked) is not None:
                    return path
                target = self.disk.step(walked)
                if target is None:
                    return path
                if target:
                    moved = os.path.normpath("/".join([os.path.dirname(walked), target] if not target.startswith("/") else [target]))
                    path = "/".join([moved.rstrip("/")] + parts[count:])
                    break
            if moved is None:
                return path
        return path

    def run(self):
        """The three passes."""
        self.check_project()
        self.fixed()
        self.rules()
        self.mode()
        self.home_credentials()
        self.found.home_repository = self.disk.exists(self.home + "/.git")
        self.found.old_assessment = self.found.project_problem is None and self.disk.exists(self.project + "/ai-readiness", (FOLDER,))
        if not self.placeholders_off:
            self.found.notices.append("placeholders")
        elif not self.rules_known:
            self.found.notices.append("rules_unknown")
        else:
            self.known_projects()
            self.walk_all()
        return self.found

    def check_project(self):
        """Refuse a folder that is not one project."""
        path = self.project
        if not plain(path) or path in ("/", "/Users", "/Volumes") or within(self.home, path):
            raise Refusal("not_a_project", WHY_HOME)
        if within(path, "/Volumes") and path.count("/") < 3:
            raise Refusal("not_a_project", WHY_HOME)
        self.found.project_problem = self.bounds.problem(path)
        if self.found.project_problem == "unsafe":
            raise Refusal("not_a_project", WHY_PROJECT)
        if self.found.project_problem is None:
            try:
                self.disk.close(self.disk.checked(path))
            except Unread:
                raise Refusal("project_unusable", WHY_PROJECT) from None

    # pass 1

    def fixed(self):
        """The files the statement names."""
        files = self.found.files
        organization = places.ORGANIZATION_FOLDER
        files.append(self.read(organization + "/managed-settings.json", places.ORGANIZATION, "claude"))
        files.extend(self.read(path, places.ORGANIZATION, "claude") for path in self.organization_parts())
        files.append(self.read(self.config + "/remote-settings.json", places.ORGANIZATION, "claude", mine=True))
        files.append(self.read(organization + "/managed-mcp.json", places.ORGANIZATION, "servers"))
        files.append(self.read(self.config + "/settings.json", places.PERSON, "claude", mine=True))
        account = (self.config if self.moved else self.home) + "/.claude.json"
        files.append(self.read(account, places.PERSON, "account", cap=places.ACCOUNT_CAP, mine=True))
        files.append(self.read(self.home + "/" + places.DESKTOP_FILE, places.DESKTOP, "servers", mine=True))
        if self.disk.exists(places.ORGANIZATION_PROFILE):
            self.found.notices.append("organization_profile")
        if self.found.project_problem is None:
            for below, scope, kind in places.PROJECT_FILES:
                one = self.read(self.project + "/" + below, scope, kind, self.project)
                self.keep(one)
            self.repository_top()
        for tool, below, kind in places.OTHER_TOOLS:
            self.found.others.append(self.read(self.home + "/" + below, places.PERSON, kind, tool=tool, mine=True))
        for tool, path, kind in places.OTHER_TOOLS_COMPUTER:
            self.found.others.append(self.read(path, places.ORGANIZATION, kind, tool=tool))

    def keep(self, one):
        """A file of the open project, among Claude Code's or among the other tools'."""
        if one.kind in ("codex", "grok"):
            one.tool = "Codex" if one.kind == "codex" else "Grok Build"
            self.found.others.append(one)
        else:
            self.found.files.append(one)

    def organization_parts(self):
        """The organization's `managed-settings.d/*.json`, in name order."""
        folder = places.ORGANIZATION_FOLDER + "/managed-settings.d"
        try:
            handle = self.disk.folder(folder)
        except Unread:
            return []
        try:
            names = [entry.name for entry in self.disk.entries(handle, 200) if entry.name.endswith(".json")]
        except Unread:
            return []
        finally:
            self.disk.close(handle)
        return [folder + "/" + name for name in sorted(names)[:50]]

    def repository_top(self):
        """The repository's top folder, by the name `.git` alone, and the settings kept there."""
        path = self.project
        while path and self.bounds.problem(path) in (None, "outside") and path != self.home and path.count("/") > 1:
            if self.disk.exists(path + "/.git", (FOLDER,)):
                self.found.local_here = path == self.project
                break
            if self.disk.exists(path + "/.git", (FILE,)):
                self.found.notices.append("linked_worktree")
                break
            path = path.rpartition("/")[0]
            if not path or self.bounds.problem(path) is not None:
                return
        else:
            self.found.local_here = path == self.home and not self.disk.exists(path + "/.git")
            return
        self.found.repository = path
        if path != self.project:
            self.found.files.append(self.read(path + "/.claude/settings.local.json", places.LOCAL, "claude", path))

    # the rules and the mode

    def rules(self):
        """Every rule that keeps Claude out, from the files in force."""
        for one in self.found.files:
            if one.kind != "claude":
                continue
            if one.scope in (places.PERSON, places.ORGANIZATION) and one.result not in (READ, ODD, ABSENT, FORMAT):
                self.rules_known = False
            if one.taken is None:
                continue
            base = self.config if one.scope == places.PERSON else one.project or self.project
            for rule in one.taken.deny:
                self.denied.read_rule(rule, base, one)
            for path in one.taken.sandbox_denies:
                self.denied.sandbox_path(path, base, one)
            if one.taken.read_block and self.denied.outside is None:
                self.denied.outside = self.found.read_block = one
            for path in one.taken.folders:
                self.found.added.append((path, one))
        caused = self.found.home_closed = self.denied.source(self.home)
        if caused is not None and caused.scope in (places.PROJECT, places.LOCAL):
            self.found.notices.append("project_stopped")

    def mode(self):
        """The mode a new session starts in, by the vendor's order; None from a file means it is assumed."""
        ranked = {places.ORGANIZATION: 0, places.LOCAL: 1, places.PROJECT: 2, places.PERSON: 3}
        in_force = sorted((one for one in self.found.taken() if one.kind == "claude"), key=lambda one: ranked[one.scope])
        no_effect = {places.PROJECT: ("auto", "bypassPermissions"), places.LOCAL: ("auto", "bypassPermissions")}
        for one in in_force:
            if one.taken.mode and one.taken.mode not in no_effect.get(one.scope, ()):
                self.found.mode, self.found.mode_from = one.taken.mode, one
                break
        if self.found.mode == "manual":
            self.found.mode = MANUAL
        off = next((one for one in in_force if one.taken.auto_off), None)
        if off and self.found.mode in (None, AUTO):
            self.found.mode, self.found.mode_from = MANUAL, off

    # sign-in files

    def home_credentials(self):
        """Each sign-in file of the home folder: asked about by name, never opened."""
        for kind in places.CREDENTIALS:
            for below in kind.paths:
                path = self.home + "/" + below
                if kind.kind == "Claude Code" and self.moved:
                    path = self.config + "/.credentials.json"
                source = self.denied.source(path)
                self.found.signins.append((kind.kind, path))
                if source is not None:
                    if (kind.kind, source) not in self.found.credentials_denied:
                        self.found.credentials_denied.append((kind.kind, source))
                elif self.bounds.problem(path) is None:
                    parent = path.rpartition("/")[0]
                    if self.disk.exists(path, (FILE, FOLDER, LINK)):
                        self.found.credentials.append((kind.kind, path, kind.rules))
                    elif self.disk.exists(parent, (LINK,)) and parent not in self.found.skipped.get("link", ()):
                        self.found.skip("link", parent)

    # pass 2

    def other_project(self, path):
        """The settings files of a project that is not the open one."""
        key = fold(path)
        if key in self.seen or key in (fold(self.project), fold(self.home), fold(self.found.repository)):
            return
        self.seen.add(key)
        if len(self.seen) > MOST_PROJECTS:
            self.found.skip("many_projects", path)
            return
        for below, scope, kind in places.PROJECT_FILES:
            one = self.read(path + "/" + below, scope, kind, path)
            if one.result != ABSENT:
                self.found.elsewhere.append(one)

    def known_projects(self):
        """The projects Claude Code's own account file names."""
        for one in self.found.taken():
            for path in one.taken.projects:
                if plain(path) and self.bounds.problem(path) is None and self.denied.source(path) is None:
                    self.other_project(path)

    # pass 3

    def walk_all(self):
        """The open project, then the home folder, each with its own limits."""
        if self.found.project_problem is None and self.denied.source(self.project) is None:
            self.walk(self.project, leave_out=None, home=False)
        if self.denied.source(self.home) is None:
            self.walk(self.home, leave_out=self.project, home=True)

    def walk(self, top, leave_out, home):
        """Breadth first from one folder, by name, following no link."""
        ends, left = self.clock() + SECONDS, ENTRIES
        try:
            handle = self.disk.checked(top)
            volume = self.disk.volume(handle)
            self.disk.close(handle)
        except (Unread, OSError):
            self.found.skip("folder_unreadable", top)
            return
        waiting = deque([(top, 0)])
        while waiting:
            path, level = waiting.popleft()
            if left <= 0 or self.clock() > ends:
                waiting.appendleft((path, level))
                break
            try:
                handle = self.disk.checked(path, volume)
            except Unread as unread:
                self.found.skip(unread.code, path)
                continue
            try:
                entries = self.disk.entries(handle, left)
            except Unread as unread:
                self.found.skip(unread.code, path)
                continue
            finally:
                self.disk.close(handle)
            left -= len(entries)
            self.names(path, entries, home)
            for entry in sorted(entries):
                if entry.kind != FOLDER:
                    continue
                below = path.rstrip("/") + "/" + entry.name
                if not self.enters(below, entry.name, home and level == 0) or (leave_out and fold(below) == fold(leave_out)):
                    continue
                if level + 1 > LEVELS:
                    self.found.skip("too_deep", below)
                else:
                    waiting.append((below, level + 1))
        self.not_reached(top, waiting)

    def enters(self, path, name, top_of_home):
        """Whether a folder is entered; one at the top of the home folder is listed by name either way."""
        hidden = name.startswith(".")
        problem = self.bounds.problem(path)
        source = self.denied.source(path)
        if top_of_home:
            if hidden:
                self.found.hidden += 1
            elif len(self.found.folders) < MOST_TOP:
                self.found.folders.append((name, problem, source))
        elif source is not None:
            self.found.skip("denied", (path, source))
        return not hidden and problem is None and source is None and fold(name) not in SKIPPED_NAMES

    def names(self, path, entries, home):
        """What the names in one folder say: another project, or a sign-in file."""
        top_of_home = home and path == self.home
        if not top_of_home and any(entry.name in places.MARKS_A_PROJECT for entry in entries):
            self.other_project(path)
        for entry in entries:
            kind = places.project_credential(entry.name) if entry.kind in (FILE, LINK) else None
            if kind is None or (top_of_home and entry.name == ".npmrc"):
                continue
            below = path.rstrip("/") + "/" + entry.name
            source = self.denied.source(below)
            self.found.signins.append((kind[0], below))
            if source is None:
                self.found.credentials.append((kind[0], below, kind[1]))
            elif (kind[0], source) not in self.found.credentials_denied:
                self.found.credentials_denied.append((kind[0], source))

    def not_reached(self, top, waiting):
        """The folders a limit left out, by their name at the top."""
        for path, _level in waiting:
            rest = path[len(top.rstrip("/")) + 1:].split("/")[0]
            name = top + ("/" + rest if rest else "")
            if name not in self.found.unreached:
                self.found.unreached.append(name)
