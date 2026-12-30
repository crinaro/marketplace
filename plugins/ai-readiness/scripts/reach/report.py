"""The report: one HTML page with no script, no link and nothing loaded (design 4).

Everything found is a name shown by `shownname` or a value from a fixed list, and every piece of text is escaped here.
"""

import html
from collections import Counter, OrderedDict

from reach import advice, places, settings
from reach.bounds import within
from reach.shownname import shown, shown_path

MARK = "<!-- ai-readiness report, made by the ai-readiness plugin: replaced on each run -->"
STYLE = """
body{font:16px/1.5 -apple-system,system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1d1d1f;background:#fff}
h1{font-size:1.6rem;margin:0 0 .3rem}h2{font-size:1.2rem;margin:2rem 0 .4rem;padding-top:.8rem;border-top:1px solid #d2d2d7}
h3{font-size:1rem;margin:1.2rem 0 .2rem}p,ul,ol,table{margin:.4rem 0}ul,ol{padding-left:1.3rem}li{margin:.15rem 0;overflow-wrap:anywhere}
.note{background:#fff4ce;border-left:4px solid #b88600;padding:.6rem .8rem}.do{background:#f2f6fc;border-left:4px solid #2f6db5;padding:.5rem .8rem}
.quiet{color:#5a5a5f;font-size:.9rem}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:.25rem .5rem;border-bottom:1px solid #e5e5ea;vertical-align:top}
.fix{background:#2f6db5;color:#fff;border-radius:.3rem;padding:0 .35rem;font-size:.85em;white-space:nowrap}
code{font-family:ui-monospace,Menlo,monospace;font-size:.88em}
@media (prefers-color-scheme:dark){body{color:#f2f2f4;background:#1c1c1e}h2{border-color:#48484a}.note{background:#4a3b00}.do{background:#1f3047}.quiet{color:#aeaeb2}td,th{border-color:#3a3a3c}}
@media print{body{font-size:11px;margin:0;max-width:none}h2{margin-top:1rem}}
"""
NAMED = 20
PERSONS = places.SCOPE_WORDS[places.PERSON]
POLICY = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"


def text(value):
    """Any text as HTML text."""
    return html.escape(str(value), quote=True)


def wrap(mark, title, parts):
    """A whole page of ours: no script, no link, nothing loaded."""
    return ("<!DOCTYPE html>\n%s\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta http-equiv=\"Content-Security-Policy\" content=\"%s\">"
            "<meta name=\"viewport\" content=\"width=device-width\"><title>%s</title><style>%s</style></head>"
            "<body>\n%s\n</body></html>\n" % (mark, text(POLICY), text(title), STYLE, "\n".join(parts)))


def bullets(lines):
    """Lines already made into HTML, as a list."""
    return "<ul>%s</ul>" % "".join("<li>%s</li>" % line for line in lines)


class Page:
    """One report being made."""

    def __init__(self, found, connectors, version, made_at, fixes=None):
        self.found, self.connectors, self.version, self.made_at, self.fixes = found, connectors, version, made_at, fixes
        self.parts = []

    def number(self, kind, key):
        """The number the clean-up knows a thing by, as a mark after it, or nothing."""
        found = self.fixes.number(kind, key) if self.fixes else None
        return "" if found is None else ' <span class="fix">clean-up %d</span>' % found

    def where(self, path):
        return "<code>%s</code>" % text(shown_path(path, self.found.home))

    def add(self, *pieces):
        self.parts.extend(pieces)

    def change(self, kind):
        """What a kind allows, the one change, and what it leaves."""
        one = advice.ADVICE[kind]
        self.add('<div class="do"><p><strong>One change.</strong> In the desktop app: %s</p><p>In the terminal: %s</p>'
                 '<p class="quiet">Takes effect in a new session. It does not cover: %s</p></div>'
                 % (text(one.desktop), text(one.terminal), text(one.leaves)))

    def block(self, title, kind, lines, none):
        """A heading, what it means, what was found, and the change; or that nothing was found."""
        self.add("<h3>%s</h3>" % text(title))
        if not lines:
            self.add("<p>%s</p>" % text(none))
            return
        self.add("<p>%s</p>" % text(advice.ADVICE[kind].allows), bullets(lines))
        self.change(kind)

    def claude_files(self):
        return [one for one in self.found.taken() if one.kind in ("claude", "servers", "account")]

    def scope(self, one):
        return "%s, %s" % (text(places.SCOPE_WORDS[one.scope]), self.where(one.path))

    # the parts

    def head(self):
        found = self.found
        self.add("<h1>What the AI tools on this Mac can reach</h1>",
                 '<p class="quiet">Made %s, with the project %s open. ai-readiness %s.</p>'
                 % (text(self.made_at), self.where(found.project), text(self.version)))
        for name in found.notices:
            self.add('<p class="note">%s</p>' % text(advice.NOTICES[name]))
        if found.project_problem:
            self.add('<p class="note">The open project is in a folder your Mac protects. %s Move the project, or open another one, to '
                     "have it looked at.</p>" % text(advice.PROBLEMS.get(found.project_problem, advice.PROBLEMS["cannot_tell"])))
        self.add("<p>This shows possible risk, not a verdict. A setting in a file is not proof that a thing is on. To see what is on now: "
                 "<code>/status</code> in a terminal, or Customize and the mode selector in the desktop app.</p>",
                 "<p>If an employer, school or team set something up, ask them before you remove it. A settings file with a mistake in it stops "
                 "applying, your own deny rules included, so change one thing at a time and keep a copy.</p>",
                 '<p class="quiet">If this session has Worktree on, Claude itself works in a temporary copy of the project.</p>')
        if self.fixes and self.fixes.items:
            self.add('<div class="do"><p><strong>What this can change for you.</strong> Each thing marked <span class="fix">clean-up</span> below has a '
                     "number. In the same session, type for example <code>/ai-readiness:clean-up 1 3</code>, or <code>1 here</code> to keep a plugin "
                     "in this project only. You see the exact changes and are asked before anything happens. The names of the things you pick go into "
                     "the chat, so to the AI provider.</p><p>Everything else has its steps by hand: connectors, hooks, saved rules, the mode and the "
                     "sandbox. Plugins synced from your claude.ai account are not listed here; see Customize, Plugins.</p></div>")

    def acts(self):
        self.add("<h2>1. What can act or read without asking you</h2>")
        found = self.found
        mode = found.mode
        if mode is None:
            self.add("<p><strong>Mode: assumed to be Auto.</strong> No settings file sets one. A session in the terminal or in VS Code then starts in "
                     "Auto. The vendor does not say what the desktop app starts in, so look at its mode selector.</p>")
        else:
            self.add("<p><strong>Mode a new session starts in: %s</strong>, set in %s.</p>"
                     % (text(advice.MODE_WORDS[mode]), self.scope(found.mode_from)))
        if mode in (None, "auto", "bypassPermissions", "acceptEdits"):
            self.add("<p>%s</p>" % text(advice.ADVICE["mode"].allows))
            self.change("mode")
        hooks, allow, off = [], [], None
        for one in self.claude_files():
            for (event, matcher), count in sorted(one.taken.hooks.items()):
                hooks.append("%s hook%s on %s, for %s (%s)" % (count, "" if count == 1 else "s", text(event), text(matcher), self.scope(one)))
            for tool, count in sorted(one.taken.allow.items()):
                allow.append("%s rule%s for %s (%s)" % (count, "" if count == 1 else "s", text(tool), self.scope(one)))
            off = off or (one if one.taken.hooks_off else None)
        if off:
            hooks = [line + " <strong>turned off</strong> in " + self.where(off.path) for line in hooks]
        self.block("Hooks", "hook", hooks, "No hook was found in the files this looked at.")
        self.block("Saved allow rules", "allow", allow, "No saved allow rule was found in the files this looked at.")
        self.folders()

    def folders(self):
        found = self.found
        elsewhere = advice.ELSEWHERE[found.mode or "auto"]
        self.add("<h3>Folders</h3>")
        if found.read_block:
            self.add("<p>A setting stops Claude's file tools from reading outside the project (%s). Commands, MCP servers and hooks are not limited "
                     "in the same way.</p>" % self.scope(found.read_block))
        ruled = [(name, source) for name, _why, source in found.folders if source is not None]
        closed = OrderedDict()
        for name, why, source in found.folders:
            if why and source is None:
                closed.setdefault(why, []).append(name)
        free = [name for name, why, source in found.folders if source is None and why is None]
        inside = [self.where(found.project) + " (the open project)"]
        inside += ["%s, added by %s" % (self.added(path), self.where(one.path)) for path, one in found.added]
        self.add("<p><strong>Claude reads these without asking:</strong></p>", bullets(inside))
        if free:
            self.add("<p><strong>Your home folder. In this mode Claude %s here:</strong></p>" % text(elsewhere),
                     "<p>%s</p>" % ", ".join("<code>%s</code>" % text(shown(name)) for name in free))
        if ruled:
            self.add("<p><strong>A rule keeps Claude's file tools out:</strong></p>",
                     bullets("<code>%s</code>, by %s" % (text(shown(name)), self.where(source.path)) for name, source in ruled))
        for why, names in closed.items():
            self.add("<p><strong>%s</strong> %s</p>" % (text(advice.PROBLEMS[why]),
                                                      ", ".join("<code>%s</code>" % text(shown(name)) for name in names)))
        if found.home_closed and not found.read_block:
            self.add("<p>A rule in %s keeps Claude's file tools out of your whole home folder, so this did not list it.</p>"
                     % self.where(found.home_closed.path))
        elif not ruled and not found.read_block:
            self.add("<p>No rule was found that keeps Claude out of any of these folders.</p>")
        if found.hidden:
            self.add('<p class="quiet">Also %d folder%s whose name starts with a dot, such as settings folders.</p>'
                     % (found.hidden, "" if found.hidden == 1 else "s"))
        self.add("<p><strong>A program Claude starts can read all of these,</strong> whatever the mode: a hook, an MCP server on this Mac, or a "
                 "command while the sandbox is off. %s</p>" % self.sandbox())
        if not found.read_block and elsewhere == advice.NO_ASK:
            self.change("outside")
        already = [name for name in ("Desktop", "Documents", "Downloads") if found.permissions.get(name) == "allowed"
                   or found.permissions.get("all_files") == "allowed"]
        if already:
            self.add("<h3>What your Mac already allows</h3>", "<p>%s</p>" % text(advice.ADVICE["mac"].allows),
                     "<p>%s</p>" % ", ".join("<code>%s</code>" % name for name in already))
            if found.permissions.get("all_files") == "allowed":
                self.add("<p>This app has <strong>Full Disk Access</strong>, which opens nearly everything on this Mac.</p>")
            self.change("mac")
        self.modes()

    def added(self, path):
        """A folder a settings file adds, which may be written in any form."""
        if path.startswith(("/", "~/")):
            return self.where(self.found.home + path[1:] if path[0] == "~" else path)
        if path.startswith(("./", "../")):
            return "<code>%s</code>" % text("/".join(shown(part) if part.strip(".") else part for part in path.split("/")))
        return "<code>%s</code>" % text(shown(path))

    def sandbox(self):
        for one in self.claude_files():
            if one.taken.sandbox is not None:
                return "The sandbox is set %s in %s." % ("on" if one.taken.sandbox else "off", self.where(one.path))
        return "No file turns the sandbox on."

    def modes(self):
        rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td class=\"quiet\">%s</td></tr>"
                       % (text(advice.MODE_WORDS[mode]), text(inside), text(outside), text(source))
                       for mode, inside, outside, source in advice.MODES)
        self.add("<p>If you change the mode, this changes for Claude's file tools:</p>",
                 "<table><tr><th>Mode</th><th>In the project</th><th>Elsewhere in your files</th><th>From</th></tr>%s</table>" % rows)

    def sends(self):
        self.add("<h2>2. What can send information off this Mac</h2>")
        found = self.found
        lines, plugins, routes = [], Counter(), []
        files = self.claude_files()
        shared_off, own_off, connectors_off, blocked = set(), set(), None, set()
        for one in files:
            shared_off |= one.taken.servers_off
            blocked |= one.taken.servers_denied
            connectors_off = connectors_off or (one if one.taken.connectors_off else None)
            for path, entry in one.taken.projects.items():
                if within(path, found.project) and within(found.project, path):
                    shared_off |= entry.servers_off
                    own_off |= entry.own_off
        for one in files:
            entries = [(server, self.scope(one)) for server in one.taken.servers]
            for path, entry in one.taken.projects.items():
                here = within(path, found.project) and within(found.project, path)
                entries += [(server, ("this project's, only yours, " if here else "for the project %s, " % self.where(path))
                             + self.where(one.path)) for server in entry.servers]
            for (name, transport, off), where in entries:
                state = " <strong>turned off</strong>" if off else ""
                if not off and name in (shared_off if one.path.endswith("/.mcp.json") else own_off):
                    state = " <strong>turned off here</strong>, may be on in other projects"
                state = state or (" <strong>blocked</strong>" if name in blocked and one.scope != places.DESKTOP else "")
                number = "" if state or not where.startswith(PERSONS) else self.number("server", name)
                lines.append("<strong>%s</strong>, %s (%s)%s%s" % (text(shown(name)), text(transport), where, state, number))
            for name in one.taken.plugins:
                plugins[(name, self.scope(one))] += 1
            routes += ["%s (%s)" % (text(route), self.scope(one)) for route in one.taken.routes]
        self.block("MCP servers", "server", sorted(lines), "No MCP server was found in the files this looked at.")
        if self.connectors is None:
            self.block("Connectors", "connector", [], "This session sent no list of connectors. Look at Customize, Connectors in the app.")
        else:
            self.block("Connectors, as this session listed them", "connector", ["<strong>%s</strong>" % text(shown(name)) for name in self.connectors],
                       "This session listed no connector.")
            self.add('<p class="quiet">Claude wrote this list, and nothing here can check it. The full list is in the app under Customize, '
                     "Connectors.</p>")
        if connectors_off:
            self.add("<p>A setting turns them off in %s. In the desktop app that works only from an organization's settings.</p>"
                     % self.where(connectors_off.path))
        self.block("Plugins", "plugin", ["<strong>%s</strong> (%s)%s" % (text(shown(name)), where, self.number("plugin", name) if where.startswith(PERSONS) else "")
                    for name, where in sorted(plugins)],
                   "No plugin was found turned on in the files this looked at.")
        self.block("Where prompts go", "route", routes, "No other address, proxy or provider for the model was found.")

    def signins(self):
        self.add("<h2>3. Sign-in files an AI tool could read</h2>",
                 "<p>This checked only whether each file is there. None was opened. To search them for secrets on this Mac, without any of it reaching Claude, type "
                 "<code>/ai-readiness:secrets</code> in the same session, and do it before you add rules here.</p>")
        found = self.found
        grouped = OrderedDict()
        for kind, path, rules in found.credentials:
            grouped.setdefault((kind, rules), []).append(path)
        if grouped:
            self.add("<p>%s</p>" % text(advice.ADVICE["credential"].allows))
            rows = ""
            for (kind, rules), paths in grouped.items():
                shown_ones = "<br>".join(self.where(path) for path in paths[:25])
                more = "<br>and %d more" % (len(paths) - 25) if len(paths) > 25 else ""
                rows += "<tr><td>%s</td><td>%s%s</td><td>%s%s</td></tr>" % (
                    text(kind), shown_ones, more, "<br>".join("<code>%s</code>" % text(rule) for rule in rules), self.number("file", rules))
            self.add("<table><tr><th>May hold a sign-in for</th><th>Where</th><th>Rule to add</th></tr>%s</table>" % rows)
            self.change("credential")
        else:
            self.add("<p>No file of these kinds was found under its usual name where this looked.</p>")
        self.add("<h3>How far each protection goes, weakest first</h3>",
                 "<ol>%s</ol>" % "".join("<li><strong>%s</strong> %s</li>" % (text(lead), text(rest)) for lead, rest in advice.PROTECTIONS))
        for kind, source in found.credentials_denied:
            self.add("<p>%s: not looked at, because of the rule in %s. Programs Claude starts can still read it.</p>"
                     % (text(kind), self.where(source.path)))
        self.add('<p class="quiet">That is not proof there is no other: one under another name, in the Keychain, in an environment variable or in a '
                 "moved folder (%s) was not looked at.</p>" % text(", ".join(places.MOVED_BY)))

    def other_tools(self):
        self.add("<h2>4. Other AI tools</h2>")
        tools = OrderedDict()
        for one in self.found.others:
            if one.result != "absent":
                tools.setdefault(one.tool, []).append(one)
        for tool, files in tools.items():
            lines = []
            for one in files:
                if one.taken is None:
                    lines.append("%s: %s" % (self.where(one.path), text(advice.RESULTS[one.result])))
                    continue
                said = ["%s: %s" % (text(words), text(value)) for words, value in one.taken.settings]
                said += ["MCP server <strong>%s</strong>, %s%s" % (text(shown(name)), text(transport), " (turned off)" if off else "")
                         for name, transport, off in one.taken.servers]
                said += ["plugin <strong>%s</strong>" % text(shown(name)) for name in one.taken.plugins]
                said += ["%d hook%s on %s" % (count, "" if count == 1 else "s", text(event)) for (event, _), count in one.taken.hooks.items()]
                said += [text(route) for route in one.taken.routes]
                lines.append("%s: %s" % (self.where(one.path), "; ".join(said) or "nothing this looks for"))
            self.add("<h3>%s</h3>" % text(tool), bullets(lines))
        if not tools:
            self.add("<p>No settings file for Codex or Grok Build was found here. Other AI tools were not looked for.</p>")
            return
        if any(tool.startswith("Grok") for tool in tools):
            self.add("<p>Grok Build's sandbox is off unless a setting turns it on. It also loads MCP servers from Claude's files unless told not to, so a server in part 2 may be live there too.</p>")
        self.add("<p>How far these tools read outside a project is not stated by their vendors.</p>")
        self.change("other")

    def other_projects(self):
        found = self.found
        if not found.elsewhere:
            return
        self.add("<h2>5. Settings in other projects</h2>",
                 "<p>Not in force now. This is what each file asks for if you open a session there.</p>")
        groups = OrderedDict()
        for one in found.elsewhere:
            groups.setdefault(self.summary(one), []).append(one.path)
        lines = []
        for said, paths in groups.items():
            first = ", ".join(self.where(path) for path in paths[:3])
            lines.append("%s: %s%s" % (said, first, " and %d more" % (len(paths) - 3) if len(paths) > 3 else ""))
        self.add(bullets(lines))

    def summary(self, one):
        """What one other project's file asks for, in a few words."""
        if one.taken is None:
            return text(advice.RESULTS[one.result])
        taken, said = one.taken, []
        if taken.mode and taken.mode not in ("auto", "bypassPermissions"):
            said.append("mode %s" % text(advice.MODE_WORDS.get(taken.mode, "Manual")))
        hooks, rules = sum(taken.hooks.values()), sum(taken.allow.values())
        said += ["%d hook%s" % (hooks, "" if hooks == 1 else "s")] if hooks else []
        said += ["%d allow rule%s" % (rules, "" if rules == 1 else "s")] if rules else []
        said += ["MCP server <strong>%s</strong>" % text(shown(name)) for name, _transport, _off in taken.servers]
        said += ["%d plugin%s" % (len(taken.plugins), "" if len(taken.plugins) == 1 else "s")] if taken.plugins else []
        said += [text(route) for route in taken.routes] + ["%s: %s" % (text(words), text(value)) for words, value in taken.settings]
        return "; ".join(said) or "nothing this looks for"

    def not_looked(self):
        found = self.found
        self.add("<h2>6. What was not looked at</h2>", bullets(text(line) for line in advice.NOT_LOOKED))
        lines = ["%s: %s" % (self.where(path), "not reached in the time or size this allows itself") for path in found.unreached]
        for why, paths in found.skipped.items():
            named = [] if why == "other_owner" else [
                "%s (rule in %s)" % (self.where(path[0]), self.where(path[1].path)) if why == "denied" else self.where(path)
                for path in paths[:NAMED]]
            more = " and %d more" % (len(paths) - NAMED) if named and len(paths) > NAMED else ""
            lines.append("%d folder%s, %s%s%s" % (len(paths), "" if len(paths) == 1 else "s", text(advice.SKIPPED.get(why, "not read")),
                                                 ": " if named else "", ", ".join(named) + more))
        if lines:
            self.add("<p>And in this look:</p>", bullets(lines))
        files = "".join("<tr><td>%s</td><td>%s</td></tr>" % (self.where(one.path), text(advice.RESULTS[one.result]))
                        for one in found.files + found.others)
        self.add("<h3>Settings files looked for</h3>", "<table>%s</table>" % files)

    def close(self):
        self.add("<h2>7. If privacy is a concern: a separate environment</h2>",
                 "<p>Settings limit what Claude does. A separate environment limits what it can reach at all. The idea, not a build:</p>",
                 "<ol>%s</ol>" % "".join("<li><strong>%s</strong> %s</li>" % (text(lead), text(rest)) for lead, rest in advice.ENVIRONMENT),
                 "<p>%s</p>" % text(advice.ENVIRONMENT_LEAVES),
                 "<h2>8. This report is itself a list of ways in</h2>",
                 "<p>It is in <code>~/ai-readiness-report</code>, and the next run replaces it. Any AI tool or program you run can read it. If you ask "
                 "Claude to read it, every name in it goes to the AI provider. Do not share it or keep it in a synced folder. To delete it, move that "
                 "folder to the Trash and empty it.</p>",
                 "<p>Your home folder is itself a repository. A file beside the report keeps it out of that repository.</p>"
                 if self.found.home_repository else "",
                 "<p>Something wrong or missing here? Type <code>/ai-readiness:feedback</code>.</p>")

    def html(self):
        """The whole page."""
        for part in (self.head, self.acts, self.sends, self.signins, self.other_tools, self.other_projects, self.not_looked, self.close):
            part()
        return wrap(MARK, "What the AI tools on this Mac can reach", self.parts)


def make(found, connectors, version, made_at, fixes=None):
    """The report as text; `fixes` numbers what the clean-up can change."""
    return Page(found, connectors, version, made_at, fixes).html()


def counts(found, connectors):
    """What the conversation is told: how many of each kind, by scope, and never a name or a folder."""
    lines = Counter()
    for one in found.taken():
        scope = places.SCOPE_WORDS[one.scope]
        for words, count in (("hooks", sum(one.taken.hooks.values())), ("saved allow rules", sum(one.taken.allow.values())),
                             ("MCP servers", len(one.taken.servers)), ("plugins", len(one.taken.plugins)),
                             ("other routes to the model", len(one.taken.routes))):
            if count:
                lines[(words, scope)] += count
        inside = sum(len(entry.servers) for entry in one.taken.projects.values())
        if inside:
            lines[("MCP servers", "kept for single projects")] += inside
    said = ["%s (%s): %d" % (words, scope, count) for (words, scope), count in sorted(lines.items())]
    said.append("connectors: %s" % ("no list was sent" if connectors is None else len(connectors)))
    tools = sorted({one.tool for one in found.others if one.result != "absent"})
    said.append("other AI tools with settings here: %s" % (", ".join(tools) or "none found"))
    said.append("mode a new session starts in: %s" % (advice.MODE_WORDS[found.mode] if found.mode else "not set in any file"))
    skipped = Counter({advice.SKIPPED.get(why, "not read"): len(paths) for why, paths in found.skipped.items()})
    for _name, why, source in found.folders:
        if source is not None:
            skipped[advice.SKIPPED["denied"]] += 1
        elif why:
            skipped[advice.PROBLEMS[why].rstrip(".")] += 1
    if found.unreached:
        skipped["not reached in the time or size this allows itself"] += len(found.unreached)
    said += ["folders skipped (%s): %d" % (why, count) for why, count in sorted(skipped.items())] or ["folders skipped: 0"]
    if found.old_assessment:
        said.append("this project holds an ai-readiness folder from an earlier version. This did not open it. It lists weak points, so tell the "
                    "person it is worth deleting: /ai-readiness:delete-assessment")
    return said
