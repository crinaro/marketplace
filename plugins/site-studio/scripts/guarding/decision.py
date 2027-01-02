"""guarding.decision -- what the guard decides for one payload: the command read, the target resolved, the mode checked.

`decide` returns `(decision, reason, matched)` for every case but two: a `deploy.py --confirm` with a full digest and a `deploy.py --checks` return a
`ConfirmAsk`, and the entry point asks `guarding.confirmask` for the words (so the review rows and the config parser are
imported only on that path).
"""

import os
import re
import subprocess
import sys
from collections import namedtuple
from guarding.lexing import strip_heredocs
from guarding.matching import (
    REPOS_VERBS,
    _is_confirm_token,
    _mentions_apply,
    _mentions_deploy,
    _mentions_report,
    command_text,
    mentions_repos_verb,
    merged,
    not_alone,
    problem_not_alone,
    readings,
)
from guarding.targeting import _apply_target, _public_repo_of, resolve_target
from guarding.texts import (
    APPLY_ASK,
    APPLY_ASK_NO_REPO,
    APPLY_DENY_NO_ASK,
    APPLY_REMOTE_POLICY,
    ASK_MODES,
    CHECKS_ALONE,
    CHECKS_DENY_NO_ASK,
    CHECKS_NO_FOLDER,
    CHECKS_REMOTE_POLICY,
    DENY_NO_ASK,
    KINDS,
    NOT_ASKED_MODES,
    PROBLEM_ALONE,
    PROBLEM_ASK,
    PROBLEM_DENY_NO_ASK,
    PROBLEM_NO_DIGEST,
    PROBLEM_NOT_READ,
    PROBLEM_OTHER_DIGEST,
    PROBLEM_REMOTE_POLICY,
    PROBLEM_TITLE,
    RANK,
    RELEASED_SHOWN,
    REMOTE_POLICY,
    REPOS_ASK,
    REPOS_DENY_NO_ASK,
    REPOS_REMOTE_POLICY,
    REPORT_ASK,
    REPORT_DENY_NO_ASK,
    REPORT_REMOTE_POLICY,
    SHOWN_LINES,
    SUGGESTION_ASK,
    SUGGESTION_DENY_NO_ASK,
    SUGGESTION_NOT_SHOWN,
    SUGGESTION_OTHER_DIGEST,
    SUGGESTION_REMOTE_POLICY,
    SUGGESTION_SHOWN,
)


ConfirmAsk = namedtuple("ConfirmAsk", "repo digest msg matches matched")
ADOPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "adopt.py")
PROBLEM = os.path.join(os.path.dirname(ADOPT), "problem.py")
SHOW_TIMEOUT = 6              # seconds: inside the guard's own budget (publish_guard.py, 10 s by default)


def _option(tokens, name):
    """The value of `--name V` or `--name=V` in `tokens`, or None."""
    for i, t in enumerate(tokens):
        if t.startswith(name + "="):
            return t[len(name) + 1:]
        if t == name and i + 1 < len(tokens):
            return tokens[i + 1]
    return None


def _dry_print(argv, **kw):
    """(the title and the body's lines, the digest) of a script's dry print, which writes nothing, or (None, why). Its own process, so the
    guard imports none of that code; bounded by SHOW_TIMEOUT."""
    try:
        p = subprocess.run([sys.executable, "-X", "utf8"] + argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=SHOW_TIMEOUT, **kw)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return None, "it did not run: %s" % type(e).__name__
    lines = p.stdout.decode("utf-8", "replace").split("\n")
    at = next((k for k, line in enumerate(lines) if line.startswith("title:  ")), None)
    last = next((line for line in reversed(lines) if line.startswith("to file exactly this: ")), "")
    if p.returncode != 0 or at is None or " --digest " not in last:
        why = (p.stderr.decode("utf-8", "replace").strip() or p.stdout.decode("utf-8", "replace").strip()).split("\n")[-1]
        return None, (why[:160] or "exit status %d" % p.returncode)
    return [lines[at][len("title:  "):]] + lines[at + 1:], last.rsplit(" ", 1)[-1]


def show_suggestion(repo, sid):
    """(the first SHOWN_LINES body lines, the digest the dry print gives) of `adopt.py report --suggestion ID` run on `repo`, or (None, why)."""
    lines, got = _dry_print([ADOPT, "--repo", repo, "report", "--suggestion", sid])
    return (None if lines is None else lines[1:1 + SHOWN_LINES]), got


def show_problem(cwd, tokens):
    """(the title, the digest) `problem.py` gives this command's draft now, or (None, why). CLAUDECODE is set because the verb will run in
    Claude Code's shell, which sets it, and the text names the app; a hook's own environment may not."""
    named = [(n, _option(tokens, n)) for n in ("--draft", "--repo")]
    argv = [PROBLEM] + ["%s=%s" % (n, os.path.expandvars(os.path.expanduser(v))) for n, v in named if v]
    lines, got = _dry_print(argv, cwd=cwd or None, env=dict(os.environ, CLAUDECODE="1"))
    return (None if lines is None else lines[0]), got


def problem_reason(cwd, tokens):
    """The ask for `adopt.py report --problem ... --digest D`: the title and digest as the draft gives them now, or that it could not be read."""
    digest = _option(tokens, "--digest")
    title, got = show_problem(cwd, tokens)
    if title is None:
        return PROBLEM_ASK % (PROBLEM_NOT_READ % got, digest)
    return PROBLEM_ASK % (PROBLEM_TITLE % title, digest) + ("" if got == digest else PROBLEM_OTHER_DIGEST % got)


def suggestion_reason(repo, tokens):
    """The ask for `adopt.py report --suggestion ID --file --digest D` (round 2, M4): the fixed text, the digest, and the body's
    first SHOWN_LINES lines as the dry print gives them now."""
    sid, digest = _option(tokens, "--suggestion") or "ID", _option(tokens, "--digest") or "(none given)"
    reason = SUGGESTION_ASK % sid
    lines, got = show_suggestion(repo, sid)
    if lines is None:
        return reason + SUGGESTION_NOT_SHOWN % (digest, got)
    reason += SUGGESTION_SHOWN % (digest, "\n".join(lines))
    if got != digest:
        reason += SUGGESTION_OTHER_DIGEST % got
    return reason


def _digest_and_message(tokens):
    val = None
    rest = []
    for i, t in enumerate(tokens):
        if t.startswith("--confirm="):
            val, rest = t[len("--confirm="):], tokens[i + 1:]
        elif _is_confirm_token(t) and i + 1 < len(tokens):
            val, rest = tokens[i + 1], tokens[i + 2:]
        if val is not None:
            break
    msg = None
    for t in rest:
        if not t.startswith("-"):
            msg = t
            break
    return val, msg


def grant(kind, tokens):
    """`(kind, subject)`: exactly which publish a permit is for (`guarding.permit`), as the verb itself names it."""
    if kind == "confirm":
        return kind, _digest_and_message(tokens)[0] or ""
    if kind == "suggestion":
        return "report", ""                   # one verb, `adopt.py report --file`; adopt.py checks the suggestion's own digest
    if kind == "problem":
        return "report", _option(tokens, "--digest") or ""      # the yes is for the one text with this digest
    if kind == "create-public":
        return kind, "%s/%s" % (_option(tokens, "--owner"), _option(tokens, "--name"))
    return kind, ""


def _is_hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s)


def _names(seen):
    """The commands the early gate found in `seen` (heredoc bodies already removed): kinds in KINDS."""
    return [k for k, hit in (("confirm", _mentions_deploy(seen)), ("report", _mentions_report(seen)),
                             ("apply", _mentions_apply(seen))) if hit] + [v for v in REPOS_VERBS if mentions_repos_verb(seen, v)]


def _said(kinds, field):
    return " and ".join(KINDS[k][field] for k in kinds)


def _refusal_by_mode(payload, env, kind):
    """(decision, reason) when the environment or the permission mode forbids asking, else None."""
    if env.get("CLAUDE_CODE_REMOTE") == "true":
        return "deny", {"confirm": REMOTE_POLICY, "report": REPORT_REMOTE_POLICY, "apply": APPLY_REMOTE_POLICY,
                        "suggestion": SUGGESTION_REMOTE_POLICY, "problem": PROBLEM_REMOTE_POLICY, "checks": CHECKS_REMOTE_POLICY}.get(kind, REPOS_REMOTE_POLICY)
    mode = payload.get("permission_mode")
    if mode in NOT_ASKED_MODES:
        return "deny", {"confirm": DENY_NO_ASK, "report": REPORT_DENY_NO_ASK, "apply": APPLY_DENY_NO_ASK,
                        "suggestion": SUGGESTION_DENY_NO_ASK, "problem": PROBLEM_DENY_NO_ASK, "checks": CHECKS_DENY_NO_ASK}.get(kind, REPOS_DENY_NO_ASK)
    if mode not in ASK_MODES:
        shown = "no permission_mode in the hook payload" if mode is None else \
            "permission mode %r is not one the publish prompt has been verified in" % (mode,)
        return "deny", "%s asks you every time, and %s. %s" % (KINDS[kind]["who"], shown, KINDS[kind]["unknown"])
    return None


def _problem_refusal(ways, matches):
    """Why a command that files a problem report is not one to ask about, or None."""
    if problem_not_alone(ways):
        return PROBLEM_ALONE
    for kind, _cwd, tokens in matches:
        once = all(sum(t == n or t.startswith(n + "=") for t in tokens) == 1 for n in ("--draft", "--digest"))
        if kind == "problem" and not (once and re.match(r"[0-9a-f]{12}\Z", _option(tokens, "--digest") or "")):
            return PROBLEM_NO_DIGEST
    return None


def decide(payload, env, ctx=None):
    """Returns (decision, reason, matched): decision is 'ask', 'deny' or None; matched is a short
    label for the decision log. Raises on anything it cannot read (the caller fails closed). `ctx`,
    when given, says what the caller's error message needs: `names` (the commands the early gate
    found, so a command that could not be lexed is named), and once a command has matched, `publish`
    = True and `fix` (what to run after fixing the fault), so a blocked publish and a blocked command
    that only names deploy.py are told apart."""
    if not isinstance(payload, dict):
        raise ValueError("the hook payload is not a JSON object")
    text = command_text(payload)
    kinds = _names(strip_heredocs(text))        # a body that only mentions a command is not a publish
    if not kinds:
        return None, "", "none"
    if ctx is not None:
        ctx["names"] = kinds
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) and payload.get("cwd") else None
    ways = readings(text, cwd, payload.get("tool_name"))
    matches = merged(ways)
    if not matches:
        return None, "", "none"
    if ctx is not None:
        ctx["publish"], ctx["fix"] = True, KINDS[matches[0][0]]["run"]
        ctx["grants"] = [grant(k, tokens) for k, _cwd, tokens in matches]
    why = _problem_refusal(ways, matches)
    if why:
        return "deny", why, "problem"
    repo, unresolved, chosen, kind, own_checks = None, False, None, None, False
    for mkind, mcwd, tokens in matches:
        r, status = (mcwd or cwd or ".", "repo") if mkind == "problem" else resolve_target(mcwd, tokens)      # it needs no site: it asks in any folder
        if mkind == "apply" and status == "other":
            r, status = _apply_target(mcwd, tokens), "repo"     # adopt makes a folder a site-studio repo: it still asks
        if mkind == "create-public":
            r, status = mcwd or ".", "repo"                     # it makes a repo on GitHub: no folder of the person's is its target
        own_checks = own_checks or (mkind == "checks" and status != "other")
        if status == "repo" and (repo is None or RANK[mkind] > RANK[kind]):
            repo, chosen, kind = r, tokens, mkind      # a deploy confirm outranks an apply, an apply a report
        elif status == "unresolved" and not unresolved:
            unresolved, ukind = True, mkind
    if repo is None and not unresolved:
        return None, "", "none"
    if repo is None:
        kind = ukind
    if ctx is not None:
        ctx["publish"], ctx["fix"] = True, KINDS[kind]["run"]
    matched = kind if repo else "unresolved"

    denied = _refusal_by_mode(payload, env, kind)
    if denied:
        return denied[0], denied[1], matched
    if own_checks and not_alone(ways, "checks"):
        return "deny", CHECKS_ALONE, matched
    if kind == "checks" and repo is None:
        return "deny", CHECKS_NO_FOLDER, matched
    if kind == "problem":
        return "ask", problem_reason(repo, chosen), matched
    if repo is None:
        return "ask", ("Run %s? site-studio could not tell which folder it acts on (the command changes "
                       "directory in a way it cannot follow). Check the target before you allow this."
                       % KINDS[kind]["cmd"]), matched
    if kind == "checks":
        return ConfirmAsk(repo, None, None, matches, matched)      # the entry point asks `confirmask`, which reads the recorded commands
    if kind in REPOS_VERBS:
        named = grant(kind, chosen)[1] or _public_repo_of(repo) or "the public repo named in site/site.json"
        return "ask", REPOS_ASK[kind] % named, matched
    if kind == "report":
        return "ask", REPORT_ASK, matched
    if kind == "suggestion":
        return "ask", suggestion_reason(repo, chosen), matched
    if kind == "apply":
        reason = APPLY_ASK % (_public_repo_of(repo) or APPLY_ASK_NO_REPO)
        if any(m[0] in ("report", "suggestion") for m in matches):
            reason += " The same command also files site-studio adopt reports."
        return "ask", reason, matched

    digest, msg = _digest_and_message(chosen)
    if not _is_hex64(digest):
        return "deny", ("deploy.py --confirm needs the full 64-character digest printed by "
                        "`deploy.py --dry-run`; run that first and pass its confirm line."), matched
    return ConfirmAsk(repo, digest, msg, matches, matched)
