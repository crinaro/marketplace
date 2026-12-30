"""What the report numbers, and the three changes a number stands for (part 2 design 2.1, 2.2).

A plugin turned off, an MCP server blocked, a sign-in file closed to Claude's file tools. No other change exists here, and
nothing here can allow anything: no mode, no allow rule, no hook, no server, no address. The numbers belong to one look.
"""

import json
import re
from collections import namedtuple

from reach import places, rpc
from reach.denied import Denied
from reach.refusal import Refusal
from reach.settingsfile import CAP, Step
from reach.shownname import shown, shown_path

PLUGIN, SERVER, FILE = "plugin", "server", "file"
READABLE = ("read", "read_partly", "absent")
OWN = "ai-readiness"
CALL_CHARACTERS = 900

Fix = namedtuple("Fix", "kind name rules others")  # others: how many projects looked at turn a plugin on themselves
Plan = namedtuple("Plan", "statement steps undo done")

NO_CHECK = "The numbers belong to a check in this session, and there is none. Run /ai-readiness:check first. Nothing was changed."
NO_NUMBER = "One of these is not a number in the last report. Nothing was changed."
NOT_A_PLUGIN = "Only a plugin can be kept in this project. Nothing was changed."
NOT_HERE = ("A plugin cannot be kept in this project from here, because Claude Code reads the project's own settings from another folder, or that folder "
            "cannot be told. Nothing was changed. By hand: turn the plugin off for you, then on for the project, in Customize, Plugins or /plugin.")
OFF_HERE = "This project already turns that plugin off, so keeping it here would turn it on. Nothing was changed."
TOO_MANY = "That is more than one prompt can show. Pick fewer at a time. Nothing was changed."
MALFORMED = ("A settings file is not in the form expected (strict JSON, no key twice), so nothing was changed. Use the steps by hand in the report.")
GONE = "The settings changed since the check. Nothing was changed. Run /ai-readiness:check again."


def _exact(name):
    """Whether a name reads in the prompt exactly as it is written in the file."""
    return shown(name) == name


class Fixes:
    """The numbered things of one look."""

    def __init__(self, found):
        self.found, self.items = found, []
        self.person = next((one for one in found.files if one.kind == "claude" and one.scope == places.PERSON), None)
        if self.person is not None and self.person.result in READABLE and "config_moved" not in found.notices:
            self._plugins()
            self._servers()
            self._files()

    def number(self, kind, key):
        """The number of a thing, or None: a plugin's or server's name, or a sign-in kind's rules."""
        for place, one in enumerate(self.items, 1):
            if one.kind == kind and key == (one.rules if kind == FILE else one.name):
                return place
        return None

    def _settings(self):
        return [one for one in self.found.taken() + [one for one in self.found.elsewhere if one.taken] if one.kind == "claude"]

    def _plugins(self):
        settings = self._settings()
        decided = {name for one in settings if one.scope == places.ORGANIZATION for name in set(one.taken.plugins) | one.taken.plugins_off}
        for name in self.person.taken.plugins if self.person.taken else ():
            if name in decided or not _exact(name) or name.split("@")[0] == OWN:
                continue
            others = {one.project for one in settings if one.project and name in one.taken.plugins}
            self.items.append(Fix(PLUGIN, name, (), len(others)))

    def _servers(self):
        blocked = {name for one in self._settings() for name in one.taken.servers_denied}
        for one in self.found.taken():
            if one.kind == "account" and one.scope == places.PERSON:
                for name, _transport, off in one.taken.servers:
                    if not off and name not in blocked and _exact(name):
                        self.items.append(Fix(SERVER, name, (), 0))

    def _files(self):
        grouped = {}
        for kind, path, rules in self.found.credentials:
            grouped.setdefault((kind, rules), []).append(path)
        for (kind, rules), paths in grouped.items():
            held = Denied(self.found.home, self.found.project)
            for rule in rules:
                held.read_rule(rule, self.person.path.rpartition("/")[0], "ours")
            if all(held.source(path) for path in paths):
                self.items.append(Fix(FILE, kind, rules, 0))

    # what a pick means

    def picked(self, numbers, here):
        """The things picked, as `(fix, keep it in this project)`."""
        for given in (numbers, here):
            if not isinstance(given, list) or any(isinstance(one, bool) or not isinstance(one, int) or not 1 <= one <= len(self.items) for one in given):
                raise Refusal("no_such_number", NO_NUMBER)
        wanted = sorted(set(numbers) | set(here))
        if not wanted:
            raise Refusal("no_such_number", NO_NUMBER)
        picks = [(self.items[number - 1], number in here) for number in wanted]
        for one, kept in picks:
            if not kept:
                continue
            if one.kind != PLUGIN:
                raise Refusal("not_a_plugin", NOT_A_PLUGIN)
            if not self.found.local_here or self.found.project_problem or shown_path(self.local(), self.found.home) != self.short(self.local()):
                raise Refusal("not_here", NOT_HERE)
            if any(one.name in read.taken.plugins_off for read in self._settings() if read.project == self.found.project):
                raise Refusal("off_here", OFF_HERE)
        return picks

    def local(self):
        return self.found.project + "/.claude/settings.local.json"

    def short(self, path):
        home = self.found.home
        return "~" + path[len(home):] if path.startswith(home + "/") else path

    def plan(self, numbers, here, read):
        """The statement for these numbers and the steps it stands for. `read` gives a settings file's bytes, or None."""
        picks = self.picked(numbers, here)
        kept = [one.name for one, keep in picks if keep]
        steps = []
        if kept:
            before = read(self.local())
            steps.append(Step(self.local(), before, changed(before, lambda settings: _turn(settings, kept, True))))
        before = read(self.person.path)
        steps.append(Step(self.person.path, before, changed(before, lambda settings: _person(settings, picks))))
        files = " and ".join(self.short(step.path) for step in steps)
        statement = "Change Claude Code settings on the computer Claude Code runs on. %s Files written: %s. Nothing else changes." % (
            " ".join(self.said(picks)), files)
        undo = "Put back %s as before the last clean-up, only if nothing has changed there since. This gives back the access it took away." % files
        if any(len(json.dumps({"statement": one}, separators=(",", ":"))) > CALL_CHARACTERS for one in (statement, undo)):
            raise Refusal("too_many", TOO_MANY)
        new_local = bool(kept) and steps[0].before is None
        return Plan(statement, [step for step in steps if step.before != step.after], undo, self.ways_back(picks, new_local))

    @staticmethod
    def said(picks):
        """What the picks do, in words the person approves."""
        lines = []
        for keep, words in ((False, "Turn off, except in a project that turns it on itself: %s."),
                            (True, "Turn off everywhere but in this project and in one that turns it on itself: %s.")):
            names = ["plugin %s%s" % (one.name, " (on in %d looked at)" % one.others if one.others else "")
                     for one, kept in picks if one.kind == PLUGIN and kept == keep]
            if names:
                lines.append(words % ", ".join(names))
        names = [one.name for one, _ in picks if one.kind == SERVER]
        if names:
            lines.append("Block in every project, until undone, every MCP server named: %s." % ", ".join(names))
        rules = ["%s (%s%s)" % (one.name, ", ".join(one.rules), ", every such file on this computer" if one.rules[0].startswith("Read(//") else "")
                 for one, _ in picks if one.kind == FILE]
        if rules:
            lines.append("Keep Claude's file tools out of these sign-in files (a script can still read them): %s." % "; ".join(rules))
        return lines

    def ways_back(self, picks, new_local):
        """How each change is taken back by hand, in any later session."""
        person, kinds = self.short(self.person.path), {one.kind for one, _ in picks}
        lines = []
        if PLUGIN in kinds:
            lines.append("A plugin: turn it on in Customize, Plugins, or with /plugin.")
        if SERVER in kinds:
            lines.append("A server: remove its entry under \"deniedMcpServers\" in %s. Its own entry was not touched." % person)
        if FILE in kinds:
            lines.append("A sign-in file: remove its rule under \"deny\" in %s, or with /permissions." % person)
        if new_local:
            lines.append("If this project is a git repository, check that git ignores .claude/settings.local.json; it is yours alone.")
        return lines


# the settings, changed


def _held(settings, key, kind):
    """A copy of a part of the settings, put in its place; absent is empty, and another type is refused."""
    value = settings.get(key)
    if value is not None and not isinstance(value, kind):
        raise Refusal("settings_malformed", MALFORMED)
    settings[key] = kind(value or ())
    return settings[key]


def _turn(settings, names, on):
    held = _held(settings, "enabledPlugins", dict)
    for name in names:
        held[name] = on


def _add(held, wanted):
    """What a list does not hold yet, at its end; that nothing is missing means the file moved on since the check."""
    missing = [one for one in wanted if one not in held]
    if not missing:
        raise Refusal("settings_changed", GONE)
    held.extend(missing)


def _person(settings, picks):
    """The person's own file with every pick in it."""
    plugins = [one.name for one, _ in picks if one.kind == PLUGIN]
    if plugins:
        held = settings.get("enabledPlugins")
        if not isinstance(held, dict) or not all(held.get(name) for name in plugins):
            raise Refusal("settings_changed", GONE)
        _turn(settings, plugins, False)
    servers = [{"serverName": one.name} for one, _ in picks if one.kind == SERVER]
    if servers:
        held = _held(settings, "deniedMcpServers", list)
        _add(held, servers)
    rules = [rule for one, _ in picks if one.kind == FILE for rule in one.rules]
    if rules:
        held = _held(_held(settings, "permissions", dict), "deny", list)
        _add(held, rules)


def changed(before, change):
    """The bytes of a settings file after a change: the same keys in the same order, with the file's own indentation."""
    try:
        text = "{}\n" if before is None else before.decode("utf-8")
        settings = rpc.parse(text.encode("utf-8"), CAP)
        if not isinstance(settings, dict):
            raise Refusal("not_json")
    except (Refusal, ValueError):
        raise Refusal("settings_malformed", MALFORMED) from None
    change(settings)
    indent = re.search(r"\n([ \t]{1,8})\"", text)
    try:
        after = json.dumps(settings, ensure_ascii=False, indent=indent.group(1) if indent else 2, allow_nan=False)
        after = (after + ("\n" if text.endswith("\n") else "")).encode("utf-8")
        if rpc.parse(after, CAP) != settings:
            raise ValueError("not the same")
    except (Refusal, ValueError):
        raise Refusal("settings_malformed", MALFORMED) from None
    return after
