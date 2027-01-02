"""guarding.matching -- which subcommands are a publish: `deploy.py` with `--confirm`, `adopt.py report --file` (with `--suggestion`:
the kind `suggestion`, 0.7.0; with `--problem`: the kind `problem`, a report in the person's own words), `adopt.py apply` (no
`--dry-run`), each abbreviation-tolerant (the conservative direction), recursing into quoted strings that hold a name
(`sh -c '...'`). Also the hooks.json early-gate patterns in Python (`_mentions_*`) and the `cd`/`pushd` the target follows.

ON WINDOWS ONLY (0.16.0, dev #1112; `read`): a backslash is read as a path separator too, PowerShell's own names for `cd` move the
folder, and `repos.py create-public` and `first-publish` are publishes. macOS and Linux read exactly what they read before.
"""
import os
import re

import _windows
from guarding import winpaths
from guarding.lexing import split_subcommands


MAX_DEPTH = 4


def _is_deploy_token(tok):
    return os.path.basename(tok).lower() == "deploy.py"


def _is_confirm_token(tok):
    return tok == "--confirm" or tok.startswith("--confirm=") or (
        len(tok) >= 4 and tok.startswith("--co") and "--confirm".startswith(tok))


def _has_confirm(tokens):
    return any(_is_confirm_token(t) for t in tokens)


def _has_checks(tokens):
    """Exactly `--checks`: deploy.py takes no abbreviation, and `--check` is a common flag of other projects' own deploy.py."""
    return any(t == "--checks" or t.startswith("--checks=") for t in tokens)


def _mentions_deploy(text):
    return "deploy.py" in text.lower()


def _is_adopt_token(tok):
    return os.path.basename(tok).lower() == "adopt.py"


def _is_file_token(tok):
    """`--file`, `--file=<x>` or an abbreviation of it from `--f` up (the `report` subparser refuses one: matching it
    here is the conservative direction)."""
    return tok.startswith("--file=") or (len(tok) >= 3 and tok.startswith("--f") and "--file".startswith(tok))


def _has_report_file(tokens):
    """`adopt.py ... report ... --file`, in that order: the one adopt call that files issues."""
    i = next((k for k, t in enumerate(tokens) if _is_adopt_token(t)), None)
    if i is None:
        return False
    j = next((k for k in range(i + 1, len(tokens)) if tokens[k].lower() == "report"), None)
    return j is not None and any(_is_file_token(t) for t in tokens[j + 1:])


def _report_kind(tokens):
    """Which report an `adopt.py ... report ... --file` files: `problem` with `--problem`, `suggestion` (ONE look suggestion, 0.7.0,
    design-adopt-ownership-line 13.5) with `--suggestion`, else `report`. Exact, as the `report` subparser takes them
    (allow_abbrev=False): an abbreviation is still a report, and asks as one."""
    i = next(k for k, t in enumerate(tokens) if _is_adopt_token(t))
    after = tokens[next(k for k in range(i + 1, len(tokens)) if tokens[k].lower() == "report") + 1:]
    if "--problem" in after:
        return "problem"
    return "suggestion" if any(t == "--suggestion" or t.startswith("--suggestion=") for t in after) else "report"


def _mentions_report(text):
    """The hooks.json pattern in Python: `adopt.py`, then `report` somewhere after it, in any case."""
    low = text.lower()
    i = low.find("adopt.py")
    return i >= 0 and "report" in low[i + len("adopt.py"):]


def _has_apply(tokens):
    """`adopt.py ... apply ...` with no exact `--dry-run` after it: the one adopt call that publishes and retires."""
    i = next((k for k, t in enumerate(tokens) if _is_adopt_token(t)), None)
    if i is None:
        return False
    j = next((k for k in range(i + 1, len(tokens)) if tokens[k].lower() == "apply"), None)
    return j is not None and "--dry-run" not in tokens[j + 1:]


def _mentions_apply(text):
    """The hooks.json pattern in Python: `adopt.py`, then `apply` somewhere after it, in any case."""
    low = text.lower()
    i = low.find("adopt.py")
    return i >= 0 and "apply" in low[i + len("adopt.py"):]


REPOS_VERBS = ("create-public", "first-publish")


def _repos_verb(tokens):
    """`create-public` or `first-publish` after a `repos.py` token, else None. Asked for on Windows only: elsewhere the starter's own ask
    rules cover `first-publish`, and nothing changes there."""
    i = next((k for k, t in enumerate(tokens) if os.path.basename(t).lower() == "repos.py"), None)
    return next((t for t in tokens[i + 1:] if t in REPOS_VERBS), None) if i is not None else None


def mentions_repos_verb(text, verb):
    """The hooks.json pattern in Python: `repos.py` in any case, then the verb somewhere after it. Never true off Windows."""
    if not _windows.is_windows():
        return False
    i = text.lower().find("repos.py")
    return i >= 0 and verb in text[i + len("repos.py"):]


def _mentions_a_publish(text):
    return (_mentions_deploy(text) or _mentions_report(text) or _mentions_apply(text)
            or any(mentions_repos_verb(text, v) for v in REPOS_VERBS))


def _cd_target(tokens, cwd):
    """The directory after a `cd` / `pushd` subcommand, or None when it cannot be resolved."""
    args = [t for t in tokens[1:] if not (t.startswith("-") and t != "-")]
    if not args:
        return os.path.expanduser("~")
    t = args[0]
    if t == "-":
        return None
    t = os.path.expandvars(os.path.expanduser(t))
    if "$" in t or "`" in t:
        return None
    if _windows.is_windows():
        return winpaths.joined(cwd, t)
    if cwd is None:
        return os.path.abspath(t) if os.path.isabs(t) else None
    return os.path.abspath(os.path.join(cwd, t))


def scan(cmd, cwd, depth=0):
    """Every deploy.py-with-confirm and adopt.py-report-with-file subcommand in `cmd`, as (kind, cwd at that
    point, tokens), kind 'confirm' or 'report'. `cwd` is None when unresolvable. Recurses into quoted strings
    that hold either name (sh -c '...'). `deploy.py --checks`, which runs the site's own code, is the kind 'checks' (dev 1293)."""
    found = []
    windows = _windows.is_windows()
    for tokens in split_subcommands(cmd):
        head = os.path.basename(tokens[0]) if tokens else ""
        if head in ("cd", "pushd") or (windows and head.lower() in winpaths.CD):
            cwd = _cd_target(tokens, cwd)
            continue
        if windows and head.lower() in winpaths.UNKNOWN_CD:
            cwd = None
            continue
        if windows and _repos_verb(tokens):
            found.append((_repos_verb(tokens), cwd, tokens))
            continue
        if any(_is_deploy_token(t) for t in tokens) and _has_confirm(tokens):
            found.append(("confirm", cwd, tokens))
            continue
        if any(_is_deploy_token(t) for t in tokens) and _has_checks(tokens):
            found.append(("checks", cwd, tokens))
            continue
        if _has_report_file(tokens):
            found.append((_report_kind(tokens), cwd, tokens))
            if found[-1][0] != "problem":          # a problem report is filed alone, so a publish inside one of its words is looked for too
                continue
        elif _has_apply(tokens):
            found.append(("apply", cwd, tokens))
            continue
        if depth < MAX_DEPTH:
            for t in tokens:
                if (" " in t or "\n" in t or ";" in t or "&" in t) and _mentions_a_publish(t):
                    found.extend(scan(t, cwd, depth + 1))
    return found


def readings(text, cwd, tool_name=None):
    """What `scan` finds in a tool's command, one list per way of reading it. On Windows the text is read a second time with each backslash as `/`, the way PowerShell and
    a quoted path in Git Bash mean it, and both readings count: asking once too often is the safe direction. The PowerShell tool has
    only that reading, because there a backslash is never an escape. A second reading that cannot be split adds nothing: the first could."""
    if not _windows.is_windows():
        return [scan(text, cwd)]
    cwd = winpaths.joined(None, cwd) if cwd else None
    slashed = text.replace(chr(92), "/")
    if tool_name == "PowerShell":
        return [scan(slashed, cwd)]
    out = [scan(text, cwd)]
    if slashed != text:
        try:
            out.append(scan(slashed, cwd))
        except ValueError:
            pass
    return out


def merged(read_ways):
    """Every match of `readings`, each once."""
    found = list(read_ways[0])
    for more in read_ways[1:]:
        found += [m for m in more if m not in found]
    return found


def read(text, cwd, tool_name=None):
    """Every publish in a tool's command (`readings`, merged)."""
    return merged(readings(text, cwd, tool_name))


def not_alone(read_ways, kind):
    """True when a command that holds a `kind` holds anything else the guard asks about. Counted within one reading: on Windows
    the same command is read twice, and a backslash path gives the second reading other words."""
    kinds = [m[0] for m in merged(read_ways)]
    return kind in kinds and (any(k != kind for k in kinds) or any(len(r) > 1 for r in read_ways))


def problem_not_alone(read_ways):
    """A problem report is filed by a command of its own."""
    return not_alone(read_ways, "problem")


_PS_CONTINUE = re.compile(r"`[ \t]*\r?\n")
_PS_ESCAPE = re.compile(r"`(.?)", re.DOTALL)


def powershell_text(text):
    """`text` with PowerShell's backtick escapes taken out (0.12.0, dev 1113): a backtick before a character is that character (`--con`firm` is
    `--confirm`), and a backtick ending a line continues the command on the next. The text the lexer sees is then the one PowerShell runs. Over-reading
    is the conservative direction (a backtick is literal inside single quotes: removing it can only make a name match, never hide one). The forms this
    does NOT read are listed in `publish_guard.py` (RESIDUAL)."""
    return _PS_ESCAPE.sub(r"\1", _PS_CONTINUE.sub(" ", text))


def command_text(payload):
    """The text to scan: tool_input.command when there is one, else every string in tool_input
    (Monitor and terminal-panel tools carry the command under other keys). For the PowerShell tool the backtick escapes are
    taken out first (`powershell_text`)."""
    ti = payload.get("tool_input")
    if isinstance(ti, dict) and isinstance(ti.get("command"), str):
        return powershell_text(ti["command"]) if payload.get("tool_name") == "PowerShell" else ti["command"]
    parts = []

    def walk(v):
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(ti)
    return "\n".join(parts)
