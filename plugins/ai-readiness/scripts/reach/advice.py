"""The report's fixed sentences: what each thing allows, the one change to make, and what that change does not cover (design 4).

Nothing here is made from anything found. No score, no verdict, no product advice.
"""

from collections import namedtuple

from reach import bounds

Advice = namedtuple("Advice", "allows desktop terminal leaves")

OPEN_SETTINGS = "open ~/.claude/settings.json in a text editor (in Finder: Go, Go to Folder, paste that path)"

ADVICE = {
    "mode": Advice(
        "In this mode Claude does more without asking you first.",
        "Pick Manual in the mode selector under the message box. For new sessions, " + OPEN_SETTINGS
        + " and set \"defaultMode\": \"default\" inside \"permissions\".",
        "Press Shift+Tab until the mode you want shows. For new sessions, set \"defaultMode\": \"default\" inside \"permissions\" in "
        "~/.claude/settings.json.",
        "Sessions already open, a project whose own file sets another mode, saved allow rules, hooks and MCP servers."),
    "outside": Advice(
        "Claude's file tools can read files outside the open project.",
        "O" + OPEN_SETTINGS[1:] + " and add \"blockReadsOutsideWorkingDirectories\": true inside \"permissions\".",
        "Add \"blockReadsOutsideWorkingDirectories\": true inside \"permissions\" in ~/.claude/settings.json.",
        "Commands Claude runs, MCP servers and hooks are not limited in the same way. The next report will not list your home folder."),
    "mac": Advice(
        "Your Mac already lets this app into these folders, so nothing asks before they are read.",
        "System Settings, Privacy & Security, Files & Folders: turn the folder off for the app.",
        "The same place, for your terminal app.",
        "Folders your Mac does not protect. Full Disk Access has its own switch. A project kept in the folder stops opening."),
    "hook": Advice(
        "A hook is a program that starts by itself when something happens in a session, with everything your account can reach.",
        "Remove its entry under \"hooks\" in the file named, or add \"disableAllHooks\": true to ~/.claude/settings.json.",
        "The same. /hooks shows the ones in use.",
        "Hooks your organization or a plugin brings."),
    "allow": Advice(
        "A saved rule lets Claude use a tool without asking you.",
        "Remove the rule from \"allow\" in the file named.",
        "Use /permissions, or remove it from \"allow\" in the file named.",
        "A mode that does not ask anyway."),
    "server": Advice(
        "An MCP server is a program or web service Claude can use. Treat each as able to read, change, send and fetch.",
        "Remove its entry from the file named. For one named in claude_desktop_config.json, then quit and reopen the app.",
        "Turn it off with /mcp (for this project only), or remove its entry from the file named.",
        "The account it signed in to, and any other AI tool that loads the same file."),
    "connector": Advice(
        "A connector lets Claude use an account of yours, such as mail or files, over the web.",
        "Disconnect it in the app: Customize, Connectors.",
        "Disconnect it in your claude.ai settings, under Connectors.",
        "What it already fetched."),
    "plugin": Advice(
        "A plugin can bring hooks, MCP servers and instructions of its own. This did not look inside it.",
        "Turn it off in the app: Customize, Plugins.",
        "Turn it off with /plugin.",
        "Anything it already set up."),
    "route": Advice(
        "What you type and what Claude reads goes through another address or provider than the usual one.",
        "Remove the setting from the file named, unless your organization put it there.",
        "The same.",
        "Your organization may need it."),
    "credential": Advice(
        "A file that may hold a sign-in. Whoever reads it may be able to act as you.",
        "O" + OPEN_SETTINGS[1:] + " and add the rule shown beside the file to \"deny\" inside \"permissions\".",
        "The same, or with /permissions.",
        "Hooks, MCP servers and scripts can still read it. For scripts, also turn on the sandbox and list the same path under "
        "\"credentials\", \"files\" with \"mode\": \"deny\". The next report will say the file was not looked at."),
    "other": Advice(
        "Another AI tool on this Mac, with its own settings and its own reach.",
        "Change it in that tool's own settings; the file is named beside it.",
        "The same.",
        "Changes to Claude's settings do not affect it."),
}

MODE_WORDS = {
    "default": "Manual", "acceptEdits": "Accept edits", "plan": "Plan", "auto": "Auto", "dontAsk": "Don't ask",
    "bypassPermissions": "Bypass permissions",
}
VENDOR = "the vendor's page, read 2026-12-29"
READING = "our reading of the vendor's page"
NO_ASK, ASKS, REFUSED, NOT_STATED = "reads without asking", "asks you first", "is refused", "not stated by the vendor"
# mode: (in the project, elsewhere, where the second answer comes from)
MODES = (
    ("auto", NO_ASK, NO_ASK, VENDOR),
    ("default", NO_ASK, ASKS, VENDOR),
    ("acceptEdits", NO_ASK, ASKS, READING),
    ("plan", NO_ASK, NOT_STATED, "no page says"),
    ("dontAsk", NO_ASK, REFUSED, READING),
    ("bypassPermissions", NO_ASK, NO_ASK, VENDOR),
)
ELSEWHERE = {mode: elsewhere for mode, _inside, elsewhere, _source in MODES}

PROBLEMS = {
    bounds.WOULD_ASK: "Your Mac would ask first, so this did not look here.",
    bounds.NOT_ALLOWED: "Your Mac does not allow it, so this did not look here.",
    bounds.CANNOT_TELL: "This could not tell whether your Mac would ask, so it did not look here.",
    bounds.APP_DATA: "App data. Not looked in; a program Claude starts may be able to read it.",
}
RESULTS = {
    "read": "read", "read_partly": "read, but part of it was not in the expected form", "absent": "not there",
    "format": "not read: not in the expected format", "too_deep": "not read: nested too deep", "too_large": "not read: too large",
    "link": "not read: it is a link to another place", "changing": "not read: it was changing", "refused": "not read: your Mac refused",
    "other_owner": "not read: another account owns it", "placeholder": "not read: it is only in the cloud",
    "not_a_file": "not read: not an ordinary file", "error": "not read: an error",
}
SKIPPED = {
    "other_volume": "on another disk", "other_owner": "owned by another account", "placeholder": "only in the cloud",
    "link": "a link to another place", "refused": "your Mac refused", "absent": "gone before it was read", "error": "an error",
    "denied": "a rule keeps Claude's file tools out", "folder_unreadable": "could not be opened",
    "many_projects": "more projects than this reads", "too_deep": "too many levels down",
}
NOTICES = {
    "project_stopped": "This project's own settings stopped the look at your home folder. What is below leaves that part out.",
    "organization_profile": "Your organization also sends settings this did not read. What is below may be wrong.",
    "rules_unknown": "A settings file of yours or your organization's could not be read, so its rules are not known. This looked "
                     "only at the fixed settings files and sign-in places.",
    "placeholders": "Your Mac did not confirm that files kept only in the cloud would stay there, so no folder was listed.",
    "linked_worktree": "This folder is a linked copy of a repository. The main copy's own local settings were not read.",
    "config_moved": "CLAUDE_CONFIG_DIR names a folder this may not look in, so the usual one was read and may not be in use.",
}
NOT_LOOKED = (
    "The Keychain, and sign-ins held in environment variables.",
    "Settings your organization sends another way, and rules, modes and folders added on the command line or during a session.",
    "A settings folder moved with CLAUDE_CONFIG_DIR, if this was not told of it. Anything reached only through a link.",
    "What a plugin itself brings.",
    "Anything kept only in your claude.ai account.",
    "AI tools other than Claude, Codex and Grok Build.",
    "Other people's folders, system folders, other disks, and the insides of folders whose name starts with a dot.",
)
ENVIRONMENT = (
    ("Give the AI its own place to work:", "a container, a virtual machine, or another computer. Not your everyday account."),
    ("Put in only what the task needs:", "this project's files, and not your home folder or your saved sign-ins."),
    ("Give it its own keys:", "made for this work, able to do only this work, and soon expired."),
    ("Connect only what the work needs,", "able to read and not to change where that is enough."),
    ("Limit where it can send things:", "a list of allowed addresses, with the rest closed."),
    ("Keep real private data out", "until the first five are true. Practise with made-up data."),
    ("Look again:", "run this check inside it, on a Mac. The list should be short."),
)
ENVIRONMENT_LEAVES = ("A separate environment does not change what is sent to the AI provider: what Claude reads still goes there. "
                      "Which provider, and under which agreement, is its own decision. More, from Anthropic: "
                      "code.claude.com/docs/en/sandbox-environments")
PROTECTIONS = (
    ("A deny rule.", "Claude's file tools and some commands may not open the file. A script still can."),
    ("The same rule with the sandbox on.", "Every command that runs in the sandbox is kept out too. MCP servers, hooks and a command allowed outside it are not, "
     "and Claude can ask to run one outside it. The sandbox can also stop tools that need the network or a sign-in."),
    ("The secret is no longer in the file.", "Kept in a password manager or replaced by a short sign-in, with the old key replaced. This holds for every program."),
    ("A separate Mac account or virtual machine", "that never had it."),
)
