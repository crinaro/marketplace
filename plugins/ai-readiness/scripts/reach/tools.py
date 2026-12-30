"""The seven tools. `about` gives the statement for `look` or `scan`; `plan` gives the one for `apply`, and `apply` the one for `undo`;
`feedback` lays out a message.

`look`, `scan`, `apply` and `undo` each take one argument, a statement of ours, so what the person reads in the prompt is
our text, and each statement works once. What goes back to the conversation is counts and fixed sentences: never a name found
on disk, a folder, or how many sign-in files. The one exception is `plan`: it names the things the person picked by number.
"""

import re

from reach import report, secretreport, settingsfile
from reach.bounds import Bounds, plain
from reach.fixes import CALL_CHARACTERS, NO_CHECK, Fixes
from reach.look import WHY_PROJECT, Look
from reach.refusal import Refusal
from reach.reportfolder import SECRETS, SECRETS_SHOWN, SHOWN, ReportFolder
from reach.rpc import ToolSpec
from reach.secretscan import Scan
from reach.shownname import BAD_CHARACTER, private_kind

NEEDED = (2, 1, 331)
HOST = "claude-code"
MOST_CONNECTORS, CONNECTOR_CHARACTERS, MOST_NUMBERS = 100, 60, 50
TITLE_CHARACTERS, TEXT_CHARACTERS = 120, 4000
TRACKER = "https://github.com/crinaro/marketplace/issues"
STATEMENT = (
    "Look at what the AI tools on the computer Claude Code runs on can reach. It opens settings files only (Claude's, this project's, your organization's, "
    "Codex's, Grok Build's), even if a rule covers them. It lists folders in your home folder, and in Desktop, Documents and Downloads if "
    "your Mac already allows that. It checks whether sign-in files exist and never opens one. Names go only into " + SHOWN + ", which "
    "replaces the last report and which any program you run can read. Counts and %s reach this chat, so the AI provider. Rules set "
    "elsewhere are not seen. On an employer's or school's computer their rules decide if you may run this, and their security software may "
    "notice it.")
SCAN_STATEMENT = (
    "Search files on the computer Claude Code runs on for saved secrets, inside this helper only: no network, nothing changed, at most a minute. It opens "
    "these even if a rule of yours covers them: shell start files and histories, the settings files the check read, the sign-in and .env files it "
    "found, and Claude's saved conversations, newest first. The kind of secret, the file, and the line or date, never the value, go only into "
    + SECRETS_SHOWN + ", which replaces the last one and which any program you run can read. Counts reach this chat, so the AI provider. On an "
    "employer's or school's computer their rules decide if you may run this, and their security software may notice it.")
NOT_A_MAC = "This works on a Mac so far. Nothing was read."
OLD_HOST = "This needs Claude Code %s or later, because earlier ones may not ask you first. Nothing was read." % ("%d.%d.%d" % NEEDED)
OTHER_HOST = "This runs only inside Claude Code, which asks you before it looks. Nothing was read."
CHILD = "This was started from inside a session's own shell, not by the app. Nothing was read."
NO_PLAN = "Call `plan` first and pass back its statement exactly as it is. Nothing was changed."
NOTHING_TO_UNDO = "There is no change of this session to undo, or the statement is not the one `apply` returned. Nothing was changed."
NO_LOOK = "The scan uses the list a check makes. Run /ai-readiness:check first, in this session. Nothing was read."
CONFIG = "CLAUDE_CONFIG_DIR names a settings folder this may not look in, so it changes nothing. Use the steps by hand in the report."
NO_STATEMENT = "Call `about` first and pass back its statement exactly as it is. Nothing was read."
PRIVATE = "This text holds what looks like %s. Take it out or say it in other words, then try again. Nothing was sent."

OBJECT = {"type": "object", "additionalProperties": False}


def specs():
    """The tools, as the host lists them. The four that read files or change a setting make the host ask the person."""
    said = dict(OBJECT, properties={"statement": {"type": "string"}}, required=["statement"])
    numbers = {"type": "array", "items": {"type": "integer"}, "maxItems": MOST_NUMBERS}
    return [
        ToolSpec("about", "What the look will do, as a statement for the person to approve. Reads nothing. Pass the display names of the claude.ai "
                 "connectors this session has; leave `connectors` out only when they cannot be listed. `task` \"secrets\" gives the statement for `scan`.",
                 dict(OBJECT, properties={"connectors": {"type": "array", "items": {"type": "string"}, "maxItems": MOST_CONNECTORS},
                                          "task": {"type": "string", "enum": ["check", "secrets"]}}), False),
        ToolSpec("look", "Look at what the AI tools on this Mac can reach and write a private report. The person is asked every time. Pass the "
                 "statement `about` returned, unchanged.",
                 said, True),
        ToolSpec("scan", "Search a fixed list of files on this Mac for saved secrets, with no network, and write a private report without any value. "
                 "The person is asked every time. Pass the statement `about` returned for task \"secrets\", unchanged.", said, True),
        ToolSpec("plan", "What the clean-up would change for these numbers of the last report, as a statement for the person to approve. Changes "
                 "nothing. `here` holds the numbers of plugins to keep in this project only.",
                 dict(OBJECT, properties={"numbers": numbers, "here": numbers}, required=["numbers"]), False),
        ToolSpec("apply", "Make the changes `plan` named in the person's own Claude Code settings. The person is asked every time. Pass its statement, "
                 "unchanged.", said, True),
        ToolSpec("undo", "Put back the settings files the last `apply` of this session changed. The person is asked every time. Pass the statement "
                 "`apply` returned, unchanged.", said, True),
        ToolSpec("feedback", "Lay out a problem or a suggestion about this plugin for the person to send. Sends nothing.",
                 dict(OBJECT, properties={"kind": {"type": "string", "enum": ["problem", "suggestion"]}, "title": {"type": "string"},
                                          "text": {"type": "string"}}, required=["kind", "title", "text"]), False),
    ]


def _release(version):
    """A host's version as numbers, or None."""
    found = re.match(r"(\d{1,6})\.(\d{1,6})\.(\d{1,6})(?![\d.])", version) if isinstance(version, str) else None
    return tuple(int(part) for part in found.groups()) if found else None


class Tools:
    """The tools of one session. `facts` is what the helper learned at its start."""

    def __init__(self, facts, now, token, realpath, look=Look):
        self.facts, self.now, self.token, self.realpath, self.make_look = facts, now, token, realpath, look
        self.client = dict
        self.connectors, self.statement, self.scan_statement = None, None, None
        self.last = None                                      # what the last look found, and where the settings folder is
        self.fixes = self.planned = self.undoable = None

    def call(self, name, arguments, _meta):
        """One call, its arguments checked against what the tool takes."""
        spec = next(one for one in specs() if one.name == name)
        if set(arguments) - set(spec.schema["properties"]) or set(spec.schema.get("required", ())) - set(arguments):
            raise Refusal("arguments_not_taken")
        return getattr(self, name)(**arguments)

    # about

    def about(self, connectors=None, task="check"):
        self.supported()
        if task == "secrets":
            if self.last is None:
                raise Refusal("no_check", NO_LOOK)
            self.scan_statement = SCAN_STATEMENT
            return "Nothing has been read. Call `scan` with this as `statement`, unchanged:\n" + SCAN_STATEMENT
        if task != "check":
            raise Refusal("arguments_not_taken")
        if connectors is not None:
            if not isinstance(connectors, list) or len(connectors) > MOST_CONNECTORS:
                raise Refusal("connectors_too_many", "Pass at most %d connector names. Nothing was read." % MOST_CONNECTORS)
            for place, name in enumerate(connectors, 1):
                if not isinstance(name, str) or not name.strip() or len(name) > CONNECTOR_CHARACTERS or BAD_CHARACTER.search(name):
                    raise Refusal("connector_name", "Connector name number %d is empty, over %d characters, or holds a hidden character. Send the "
                                  "list without it and tell the person one was left out. Nothing was read." % (place, CONNECTOR_CHARACTERS))
        self.connectors = connectors
        self.statement = STATEMENT % ("no connector names" if not connectors else "1 connector name" if len(connectors) == 1
                                      else "%d connector names" % len(connectors))
        return ("Nothing has been read. ai-readiness %s.\nCall `look` with this as `statement`, unchanged:\n%s"
                % (self.facts["version"], self.statement))

    def supported(self):
        """Refuse a system this has no lists for."""
        if self.facts["system"] != "darwin":
            raise Refusal("not_a_mac", NOT_A_MAC)

    def asked(self):
        """Refuse a host that may not ask the person before it runs a tool."""
        self.supported()
        client = self.client()
        if self.facts["environment"].get("CLAUDE_CODE_CHILD_SESSION"):
            raise Refusal("child_session", CHILD)
        if client.get("name") != HOST:
            raise Refusal("other_host", OTHER_HOST)
        release = _release(client.get("version"))
        if release is None or release < NEEDED:
            raise Refusal("old_host", OLD_HOST)

    # look

    def look(self, statement):
        self.asked()
        if self.statement is None or statement != self.statement:
            raise Refusal("no_statement", NO_STATEMENT)
        self.statement = None
        home, project, config, notice = self.places()
        folder = ReportFolder(home, self.token)
        folder.check()
        found = self.make_look(home, project, config, self.facts["permissions"],
                               placeholders_off=self.facts["placeholders_off"]).run()
        if notice:
            found.notices.append(notice)
        self.last, self.fixes, self.planned = (found, None if notice else config or home + "/.claude"), Fixes(found), None
        folder.write(report.make(found, self.connectors, self.facts["version"], self.now(), self.fixes))
        lines = ["The report is written: " + SHOWN + " (it replaced any earlier one)."]
        if folder.corrected:
            lines.append("Its folder was readable by others; it is private now.")
        lines += ["Found, as counts:"] + ["- " + line for line in report.counts(found, self.connectors)]
        if self.fixes.items:
            lines.append("The report numbers what /ai-readiness:clean-up can change in this session.")
        lines.append("Sign-in files, folders and every name are in the report only. Do not open it unless the person asks; if they do, say first "
                     "that its names would go to the AI provider.")
        return "\n".join(lines)

    def places(self):
        """The home folder, the project and a moved settings folder, each with its links followed only where that is allowed."""
        environment = self.facts["environment"]
        home, project = environment.get("HOME", ""), environment.get("CLAUDE_PROJECT_DIR", "")
        if not plain(home) or home == "/":
            raise Refusal("no_home", "The home folder is not known. Nothing was read.")
        home = self.realpath(home)
        project = project.rstrip("/") or project
        if not plain(project):
            raise Refusal("no_project", WHY_PROJECT)
        bounds = Bounds(home, project, self.facts["permissions"])
        if bounds.problem(project) is None:
            project = self.realpath(project)
        config, notice = environment.get("CLAUDE_CONFIG_DIR", "").rstrip("/") or None, None
        if config is not None:
            if plain(config) and bounds.problem(config) is None:
                config = self.realpath(config)
            if not plain(config) or bounds.problem(config) is not None:
                config, notice = None, "config_moved"
        return home, project, config, notice

    # scan

    def scan(self, statement):
        self.asked()
        if self.last is None:
            raise Refusal("no_check", NO_LOOK)
        if self.scan_statement is None or statement != self.scan_statement:
            raise Refusal("no_statement", NO_STATEMENT)
        self.scan_statement = None
        found, config = self.last
        folder = ReportFolder(found.home, self.token)
        folder.check()
        result = Scan(found, config, self.token(32)).run()
        folder.write(secretreport.make(result, found.home, self.facts["version"], self.now()), SECRETS)
        return "\n".join(["The report is written: " + SECRETS_SHOWN + " (it replaced any earlier one).", "Found, as counts:"]
                         + ["- " + line for line in secretreport.counts(result)]
                         + ["Kinds, files and lines are in the report only. Do not open it, or any file it names, unless the person asks; if they do, say "
                            "first that what is read goes to the AI provider."])

    # clean up

    def plan(self, numbers, here=None):
        self.asked()
        self.planned = None
        if self.fixes is None:
            raise Refusal("no_check", NO_CHECK)
        if self.last[1] is None:
            raise Refusal("config_moved", CONFIG)
        self.planned = self.fixes.plan(numbers, [] if here is None else here, settingsfile.read)
        return "Nothing has been changed. Call `apply` with this as `statement`, unchanged:\n" + self.planned.statement

    def apply(self, statement):
        self.asked()
        planned, self.planned = self.planned, None
        if planned is None or statement != planned.statement:
            raise Refusal("no_plan", NO_PLAN)
        made = settingsfile.make(planned.steps, self.token)
        self.undoable = (planned.undo, settingsfile.back(planned.steps), made)
        return "\n".join(["Changed, exactly as the statement said. A session already open may keep a plugin's or server's tools until it is restarted.",
                          "To undo it in this session, before anything is restarted, call `undo` with this as `statement`, unchanged:", planned.undo,
                          "Later, by hand:"] + ["- " + line for line in planned.done])

    def undo(self, statement):
        self.asked()
        if self.undoable is None or statement != self.undoable[0]:
            raise Refusal("nothing_to_undo", NOTHING_TO_UNDO)
        (_said, steps, made), self.undoable = self.undoable, None
        settingsfile.make(steps, self.token, made)
        return "Put back, byte for byte. The settings are as they were before the last clean-up."

    # feedback

    def feedback(self, kind, title, text):
        if kind not in ("problem", "suggestion"):
            raise Refusal("feedback_kind", "Say whether it is a problem or a suggestion.")
        for value, limit in ((title, TITLE_CHARACTERS), (text, TEXT_CHARACTERS)):
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise Refusal("feedback_length", "Give a title of at most %d characters and a text of at most %d." % (TITLE_CHARACTERS, TEXT_CHARACTERS))
            private = private_kind(value)
            if private:
                raise Refusal("feedback_private", PRIVATE % private)
        return ("Nothing has been sent. Show the person this whole message:\n\nTitle: ai-readiness %s: %s\n\n%s\n\nai-readiness %s, macOS %s\n\n"
                "They send it themselves, either way:\n- as an issue at %s (public, and it stays)\n- as an email to %s\n"
                "Ask them first to look for the name of a client, an employer or a person, which this cannot recognise."
                % (kind, title.strip(), text.strip(), self.facts["version"], self.facts["macos"], TRACKER, self.facts["email"]))
