#!/usr/bin/env python3
"""Where is the USER'S profile? (Not: where is the engine?)

⭐ THE DISTINCTION THIS MODULE EXISTS TO ENFORCE (2026-08-05)
------------------------------------------------------------
Every script used to derive its root as `dirname(dirname(abspath(__file__)))` — the directory
above `scripts/`. That is correct only when the engine and the data live in the same tree, which
was true exactly once: the original single-user installation.

**As a PLUGIN they are never the same tree.** The engine installs under `${CLAUDE_PLUGIN_ROOT}`
somewhere in Claude's plugin directory; the user's resume, config and pipeline live in whatever
directory they run from. Deriving the data root from `__file__` points every script at the
PLUGIN, which contains no data.

That failure is not loud. On 2026-08-05 a symlinked install did exactly this and
`generate_dashboard.py` regenerated the dashboard with ZERO opportunities and overwrote the real
one — exit 0, valid HTML, no data. **A wrong root produces empty results, not errors.**

Resolution order:
  1. `CLAUDESEARCH_ROOT`  — explicit; also what lets an AGENCY point the engine at one candidate's
     profile out of many, and what the test suite uses for isolation.
  2. the current working directory, walking UP to find a profile marker.
  3. ⭐ the REMEMBERED profile (`~/.claude/jobsearch/profile_root`) — but ONLY when this copy is
     an INSTALLED one (`is_installed_engine(engine_root())`). A maintainer-checkout copy skips
     this step outright and falls to (4) — see `profile_root()`'s own docstring, dev #259.
  4. the CWD, returned as an `UnboundRoot` (dev #618): a READER fails visibly on a missing file,
     a WRITER must check `is_unbound()` and refuse — nothing identified a profile here.

⭐⭐ WHY (3) EXISTS — AN MCP SERVER HAS NEITHER OF THE FIRST TWO (2026-08-05).
A long-lived MCP server is spawned by the Claude runtime, not from a shell: it inherits no
`CLAUDESEARCH_ROOT` and no guarantee about its working directory. `mail_client.py` therefore
resolved a non-profile directory, found no `user.json`, and served ZERO mailboxes for the life of
the process — and a mailbox-blind search returns the same empty result as a genuinely empty
mailbox. It reported "no new mail" while the deterministic per-call sweeps, which DO start from a
shell in the profile, reached both accounts fine.

The pointer is maintained automatically: any resolution that finds a genuine profile records it.
So a single normal run from the profile directory repairs it for every process that cannot see one.

⚠️ **dev #87 — A LOUD DOWNSTREAM MESSAGE IS THE LAST LINE OF DEFENCE, NOT THE DESIGN.**
`profile_root()`'s own fallback — "return the CWD rather than guessing" a few lines below — means
it CAN legitimately land on the engine's own root: a maintenance session with no
`CLAUDESEARCH_ROOT`, no profile anywhere above the CWD, and nothing remembered has nothing better
to offer than CWD, and CWD is sometimes this very engine checkout. That happened for real (a
read-only `check_engine_purity.py` run) and was harmless only because that particular caller
handles a missing `user.json` by printing a loud `NOT CHECKED` and exiting 0 — the SAME shape as
#81, where a write-capable caller trusted the identical class of resolution (the checked-in test
fixture, not the engine root, but the same "wrong-but-plausible directory" mistake) and it was
caught only because the write itself was noticed.

**The general rule: this module resolves; it does not decide whether the resolution is safe to
act on.** Every caller decides that for itself, and a caller that only reads can survive a wrong
answer by reporting it loudly (`check_engine_purity.py`'s pattern); a caller that WRITES cannot —
it must refuse outright, using a predicate like `is_engine_root()` or `is_tracked_fixture()`
below, before it ever opens a file for writing. Do not assume a downstream message makes a wrong
resolution safe just because it did, once, somewhere else in the codebase.

A "profile" is a directory containing `config.json` or `data/`. Walking up means you can run from
a subdirectory, the way git does.
"""

import os
import sys

MARKERS = ("config.json", "data")

# Written whenever a real profile is resolved; read when nothing else can identify one.
POINTER = os.path.join(os.path.expanduser("~"), ".claude", "jobsearch", "profile_root")
# ⭐ The ENGINE's own location — LEGACY, informational only since the launcher's
# TEMPLATE_GENERATION 3 (dev #167, closing #249). Nothing resolves through this file any more:
# `~/.claude/jobsearch/run` resolves the newest COMPLETE installed version itself (with
# `engine_root.override` — written only by an explicit install_launcher.py run — as the one
# deliberate exception), then repairs this file after resolution for anything that still opens
# it. This module used to write it AT IMPORT, which made every import of every engine script a
# pointer writer, and every copy not carrying the newest write-guard a live poisoning route —
# the guard stack that grew here (ephemeral rejection, checkout-vs-install ranking, version
# recency) was three patches on that one symptom, and gen 3 removed the symptom instead: the
# import-time write is gone, and `run --where` is the supported way to read the engine path.
ENGINE_POINTER = os.path.join(os.path.expanduser("~"), ".claude", "jobsearch", "engine_root")


# ⭐⭐ A TEST FIXTURE AND A TEMP DIRECTORY LOOK EXACTLY LIKE A PROFILE — and must never be
# recorded as one. Both have `config.json` and `data/`, which is the whole test for a profile.
#
# Observed 2026-08-06: running the suite left the remembered pointer aimed at
# `tests/fixtures/profile`. The next 46 tests skipped, which is the LOUD symptom — the quiet one
# is far worse. **An MCP server has no cwd and no env; the pointer is all it has.** With the
# pointer aimed at a fixture, a real run resolves a store containing synthesized rows and reports
# it as the user's pipeline. That is the same shape as the engine-pointer bug fixed in 0.2.1:
# a durable pointer must never be allowed to name something disposable.
_FIXTURE_MARKERS = (
    os.sep + "tests" + os.sep + "fixtures" + os.sep,
    os.sep + "fixtures" + os.sep,
)
_TEMP_MARKERS = (
    os.sep + "Temp" + os.sep,
    os.sep + "tmp" + os.sep,
)
_NOT_A_REAL_PROFILE = _FIXTURE_MARKERS + _TEMP_MARKERS


def is_tracked_fixture(path):
    """Is this path (or does it sit inside) a GENERATED, checked-in test fixture?

    ⭐ dev #81 — narrower than `is_disposable_profile` ON PURPOSE. A `tempfile.mkdtemp()` scratch
    profile is a legitimate, safe target for a self-heal WRITE — that is exactly how the test
    suite exercises `install_rulebook.py`'s own writer, and those directories are meant to be
    written into and thrown away. The checked-in fixture under `tests/fixtures/` is different in
    kind: it is TRACKED, generated by `make_fixture.py`, and read by dozens of tests as a stand-in
    for a real profile. A write into it is exactly the drift this predicate exists to catch —
    `install_rulebook.py`'s self-heal wrote a stray ~38KB CLAUDE.md there when profile resolution
    (deliberately, for READS — see `_FIXTURE`/`USING_FIXTURE` in test_checks.py) pointed
    `CLAUDESEARCH_ROOT` straight at it and a write-capable call ran against the same pointer with
    no write-side guard at all.
    """
    p = os.path.realpath(path or "")
    if not p.endswith(os.sep):
        p += os.sep
    return any(marker in p for marker in _FIXTURE_MARKERS)


def is_disposable_profile(path):
    """Would recording this path aim the pointer at a fixture or a temp tree?

    Conservative: a false negative only preserves today's behaviour, while a false positive would
    refuse to remember a legitimate profile and leave an MCP server with nothing to resolve.

    ⚠️ ASK THE PLATFORM WHERE TEMP IS — a hardcoded list is not enough, and this was caught the
    same day the check was written. macOS puts temp under
    `/var/folders/<hash>/T/`, which contains neither `/tmp/` nor `/Temp/`, so a literal-marker
    check waved it straight through and a test run left the pointer aimed at a temp directory
    that no longer existed. `tempfile.gettempdir()` is the authoritative answer on every platform;
    the literal markers stay as a backstop for paths that are temp-shaped but not the default.

    ⚠️ Includes temp directories, which `is_tracked_fixture` deliberately does NOT — see that
    function's docstring for why the two must stay separate rather than merged into one check.
    """
    import tempfile
    p = os.path.realpath(path or "")
    if not p.endswith(os.sep):
        p += os.sep
    try:
        tmp = os.path.realpath(tempfile.gettempdir())
        if not tmp.endswith(os.sep):
            tmp += os.sep
        if p.startswith(tmp):
            return True
    except Exception:
        pass
    return is_tracked_fixture(path) or any(marker in p for marker in _TEMP_MARKERS)


# ⭐⭐ dev #394 — trap 10 wave one, PREVENTION half. `profile_root()`'s dev #259 fix closed the
# READ side: a maintainer checkout never CONSULTS the remembered pointer. It left this function,
# the WRITE side, ungated — and a checkout with `CLAUDESEARCH_ROOT` set explicitly (the one
# sanctioned way to point at real data, e.g. `env CLAUDESEARCH_ROOT=<tmp> python3 migrate.py
# --check` from a worktree) still WROTE that path into the OWNER'S REAL
# `~/.claude/jobsearch/profile_root` — observed for real: it rewrote the pointer to name a
# worktree's own `scripts/` directory, and a concurrent dispatch's `check_no_home_mutation.py`
# run then watched the WRONG profile because of it (dev #313's false HOME-MUTATION flag).
# Printed once per process, not silent, so a run that declines is not silently different from
# one that succeeded — the same "loud, not silent" discipline `_diag.py` states for itself.
_DECLINED_REMEMBER_ONCE = False


def _remember(path):
    """Record a resolved profile. Best-effort and silent: never break a run over a cache.

    ⭐⭐ dev #394 — a no-op, unconditionally, when the running copy is not an installed engine.
    The remembered pointer exists for exactly one documented reason (dev #87): a real MCP
    server has neither `CLAUDESEARCH_ROOT` nor a meaningful cwd, and the pointer is all it has.
    A maintainer CHECKOUT is never that caller — this repo's own rulebook is explicit that the
    owner's real job search never runs from here — so it has no business RECORDING anything on
    the owner's machine either, the write-side twin of `profile_root()`'s dev #259 read-side gate.
    """
    global _DECLINED_REMEMBER_ONCE
    try:
        if not is_installed_engine(engine_root()):
            if not _DECLINED_REMEMBER_ONCE:
                _DECLINED_REMEMBER_ONCE = True
                print("jobsearch: maintainer checkout — not remembering %s" % path,
                      file=sys.stderr)
            return
        if not looks_like_profile(path):
            return
        if is_disposable_profile(path):
            return
        if os.path.exists(POINTER):
            with open(POINTER, encoding="utf-8") as fh:
                if fh.read().strip() == path:
                    return                      # unchanged; avoid rewriting on every import
        os.makedirs(os.path.dirname(POINTER), exist_ok=True)
        with open(POINTER, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(path)
    except OSError:
        pass


def remembered_profile():
    """The last profile a run resolved, if it still looks like one."""
    try:
        with open(POINTER, encoding="utf-8") as fh:
            path = fh.read().strip()
        return path if path and looks_like_profile(path) else None
    except OSError:
        return None


def looks_like_profile(path):
    return any(os.path.exists(os.path.join(path, m)) for m in MARKERS)


# ⭐ dev #151 — PER-PROFILE STATE BELONGS WITH THE PROFILE; only what is needed to FIND a
# profile belongs under $HOME. The diagnostics log and the drift markers used to live in
# `~/.claude/jobsearch/` keyed by session, so two profiles on one machine interleaved in one
# file with no way to tell them apart — which made guard_status()'s own question ("has THIS
# install had an inert guard for two days?") unanswerable the moment a second profile existed.
STATE_DIRNAME = ".jobsearch"
_HOME_STATE = os.path.join(os.path.expanduser("~"), ".claude", "jobsearch")


# ⭐⭐ dev #394 — where a MAINTAINER CHECKOUT's own machine-level diagnostics land when nothing
# legitimate names the real machine and no explicit override is set. `_HOME_STATE` above (the
# real machine's `~/.claude/jobsearch`) is legitimate ONLY for an installed copy: a real MCP
# server genuinely has no other place to put machine-level events when no profile resolves at all
# (dev #151's own reasoning). A checkout has nothing legitimate to say about the owner's machine
# in that same situation, so it gets a scratch directory instead — fixed under `TMPDIR` so it is
# disposable by construction, the same reasoning `is_disposable_profile` already applies to a
# resolved profile, applied here to where a checkout's OWN machine-level writes go.
#
# ⭐ DELIBERATELY NOT WIRED INTO `state_root()` ITSELF. An earlier version of this fix redirected
# `state_root()`'s own `_HOME_STATE` fallback whenever the running copy is a checkout — which is
# the architecturally cleaner place for it, since every caller (`_diag.py`, `drift_guard.py`,
# `migrate.py`'s drift marker) would inherit the gate for free. It was reverted before landing:
# `state_root()`'s $HOME fallback is also the regression suite's own standard isolation idiom —
# `TestStateHomeMigration.test_state_root_prefers_the_profile_and_falls_back_to_home` and
# `TestDriftGuardRulebookRefreshFlagOwnership` both deliberately redirect `HOME` to a throwaway
# directory and then assert the fallback lands exactly there, run from THIS checkout — gating on
# `is_installed_engine(engine_root())` would have redirected those runs to the checkout scratch
# dir instead and broken both, for a scenario (`HOME` already redirected by the caller) that is
# not the incident this fix is for. `_diag.py`'s `_default_log()`/`_default_machine_log()` apply
# this same helper themselves instead, narrowly, only when `state_root()` actually returned
# `_HOME_STATE` unchanged — see that module's own docstring for the reasoning and for
# `drift_guard.py`'s write site, which is NOT gated by this fix (stated, not silently dropped).
def checkout_scratch_dir(*parts):
    import tempfile
    return os.path.join(tempfile.gettempdir(), "jobsearch-checkout-diag", *parts)


def state_root(start=None):
    """Where per-profile engine STATE lives: `<profile>/.jobsearch` when a genuine profile is
    resolvable, else the machine-global `~/.claude/jobsearch` fallback.

    Resolution uses the FULL `profile_root()` chain — env, cwd walk, remembered pointer —
    deliberately: state placement is not the binding question (`binding.py` owns that). A
    PreToolUse hook in a scheduled run has neither env nor a profile cwd, and its guard_status
    events still belong with the profile the pointer names, or `doctor` cannot see them.

    A disposable resolution (test fixture, temp tree) must never grow a state directory —
    `is_disposable_profile` already encodes that judgement — so those fall back to $HOME, which
    the test suite redirects. Events from a context with NO resolvable profile also land in the
    $HOME fallback: they are machine state, not any profile's.

    ⚠️ This fallback is $HOME-obedient regardless of checkout-vs-installed — see
    `checkout_scratch_dir()`'s own comment just above for why that is deliberate here, and where
    the dev #394 checkout gate for THIS fallback actually lives instead (`_diag.py`, narrowly)."""
    root = profile_root(start)
    # ⭐ dev #618 — an UNBOUND root is never a state destination, whatever its contents look like:
    # a stray `data/` another writer left behind must not turn the cwd into a state directory.
    if is_unbound(root):
        return _HOME_STATE
    if looks_like_profile(root) and not is_disposable_profile(root):
        return os.path.join(root, STATE_DIRNAME)
    return _HOME_STATE


# design-script-first.md §8.2 (public #111) — where the CURRENT session's Claude Code
# transcript path was stashed, so `journal.py --fold-dispatches` can find it later. Since 0.103.0
# (B7b) NOTHING WRITES IT: its writer was the click guard's SessionStart selftest, which
# retired with that guard. A fold with no stash and no `--transcript` says `no transcript on this
# surface` and writes nothing (never a false zero). Lives under `state_root()` so it is per-profile
# (dev #151) and, for a real profile, never committed (`.jobsearch/` is gitignored — see
# `_diag.py`'s own docstring). One definition, imported by both writer and reader, rather than
# hand-duplicated (the same "one definition" rule `check_ledger_reads.py` follows for
# `brief.LEDGER_READERS`).
TRANSCRIPT_STASH_NAME = "transcript_path"


def transcript_stash_path(start=None):
    return os.path.join(state_root(start), TRANSCRIPT_STASH_NAME)


# ⭐⭐ dev #618 — NO PROFILE IS BOUND, SAID IN THE TYPE, NOT IN A COMMENT.
#
# A SessionStart hook started in a directory that is not a profile (an engine checkout, a
# scratch repo, `~/Documents`) resolved `profile_root()` to that directory — the last-resort CWD
# fallback below — and wrote `data/runs.jsonl` there (`journal.py --fired`, the FIRST hook of the
# session). `data/` is one of this module's two profile markers, so from that instant the
# directory looked like a profile: the next hooks, running in parallel, resolved it as one and
# wrote `.jobsearch/diagnostics.log`, `.jobsearch/transcript_path` and `.jobsearch/drift/<session>/`
# beside it. Every engine session left the primary checkout dirty, which refuses a release
# (`publish.py`), reads to a dispatch as "this tree is claimed", and stopped the daily ingest.
# The content was bookkeeping; the DESTINATION was the defect (the fourth instance in two days of
# "a writer resolving its destination from where it happens to be running").
#
# Why a `str` subclass and not `None`: ~120 call sites treat `profile_root()` as a path. Most only
# read (a missing file fails visibly, the property dev #87 relies on) and one — `init_profile.py`
# — legitimately scaffolds a NEW profile at the working directory. Returning `None` would break
# all of them in one change; returning the bare cwd (the old behaviour) is the bug. The subclass
# changes nothing for a reader and gives a writer one question to ask: `is_unbound(root)`.
# `os.path.join(root, ...)` returns a plain `str`, so the marker does not leak into derived paths.
class UnboundRoot(str):
    """The directory a resolution fell back to when NOTHING identified a profile.

    Compares and joins like the cwd string it carries, so a read-only caller is untouched.
    A caller that WRITES must check `is_unbound()` and refuse (dev #618)."""
    bound = False


def is_unbound(root):
    """True when `root` came from `profile_root()`'s last-resort fallback: no
    `CLAUDESEARCH_ROOT`, no profile marker at or above the working directory, and no remembered
    profile for an installed copy. A writer must never create files under such a root."""
    return isinstance(root, UnboundRoot)


_SAID_UNBOUND = set()


def say_unbound_once(who, where=None):
    """⭐ dev #618 — a hook that refuses to write because nothing is bound says so, ONCE per
    process, on stderr, and the caller still exits 0 (a hook never fails a session). Silence
    would be trap 1's shape: "refused" and "never ran" leaving identical evidence.

    ⚠️ Stated limit, from the hooks reference: stderr from a hook that exits 0 reaches the debug
    log, not the transcript. The channel is a controller decision (group file F-C3), not this
    function's; changing it means changing this one line."""
    if who in _SAID_UNBOUND:
        return
    _SAID_UNBOUND.add(who)
    try:
        print("jobsearch: %s: no job-search profile is bound to %s (no CLAUDESEARCH_ROOT, no "
              "profile at or above it) — writing nothing here."
              % (who, where or os.getcwd()), file=sys.stderr)
    except Exception:                                   # noqa: BLE001 — never fail a hook
        pass


def profile_root(start=None):
    """The USER's profile directory. Never the engine's.

    ⭐⭐ dev #618 — when nothing identifies a profile this returns an `UnboundRoot` (a `str`
    carrying the cwd, for readers), never a bare string a writer could mistake for a profile.
    See the comment block above `UnboundRoot` for the incident and for why it is not `None`.

    ⭐⭐ dev #259 — THE REMEMBERED-POINTER FALLBACK IS MAINTAINER-CHECKOUT SAFE BY CONSTRUCTION.
    Two maintenance dispatches on 2026-09-09, each explicitly warned in its own brief, each ran a
    shipped script directly from this engine CHECKOUT with no `CLAUDESEARCH_ROOT` set and no
    profile above the cwd — and each landed on this function's third resolution step (the
    remembered pointer, `~/.claude/jobsearch/profile_root`), which happened to name the owner's
    real profile from an unrelated earlier session. One printed aggregate counts from it; the
    other printed profile content outright. Both reported it honestly, which is the only reason
    it is known — a constraint two careful, explicitly-warned agents violated in one day is not a
    working constraint, and the fix belongs here, not in a dispatch brief nobody rereads mid-task.

    The remembered-pointer step exists for exactly one documented reason (dev #87, the module
    docstring above): an MCP server has neither `CLAUDESEARCH_ROOT` nor a meaningful cwd, and the
    pointer is all it has. A real MCP server's `_root.py` is always the module physically
    installed under `~/.claude/plugins/cache/...` — `is_installed_engine(engine_root())` is
    exactly the predicate that already recognises that, structurally, for the pointer-repair
    logic elsewhere in this file. **A maintainer running a shipped script directly from an engine
    CHECKOUT is never that caller** — this repo's own rulebook is explicit that the owner's real
    job search never runs from here at all. So: when nothing above the cwd is a profile and this
    copy is NOT an installed one, the remembered pointer is never consulted — resolution falls
    straight through to the SAME last-resort CWD return this function already had (below): a
    caller that needs data fails visibly on a missing file, exactly the dev #87 property this
    module already relies on for read-only callers. This requires nothing from the caller to get
    right; forgetting `CLAUDESEARCH_ROOT` now degrades to "no profile found" instead of
    escalating to someone else's real one.

    ⚠️ **Deliberately NOT substituted with the tracked fixture.** An earlier version of this fix
    landed a maintainer-checkout resolution on `tests/fixtures/profile` instead of the cwd —
    which silently defeats `check_engine_purity.py --require-profile`: that script treats an
    EMPTY `_profile_terms()` as "no profile reachable, NOT CHECKED, refuse" (correct, loud), but
    the fixture's `user.json` produces non-empty (synthetic) terms, so the gate would report
    CHECKED against fixture-only tokens that can never appear in engine source — a vacuous CLEAN,
    exactly the "missing thing reads as an empty thing and gets reported as fact" trap this
    marketplace's own rulebook names. Fixed before landing, not shipped and then patched.

    ⭐ dev #411 — the rationale above still holds; the mechanism that keeps it honest changed.
    `--require-profile` and `--real-profile` are both retired (exit 2, naming dev #411) on every
    script that carried them (`check_engine_purity.py`, `publish.py`, `run_shipped.py`) — there
    is no longer a flag that threads a real profile through to this gate from a checkout at all.
    The fixture is still not substituted for a missing profile, and the reason is now simpler:
    the TERM half of purity (does an engine file carry this user's data) no longer runs from a
    checkout under any path. It runs once per install, on the user's own machine, at
    SessionStart (`check_engine_purity.hook_step()`, the last envelope of `migrate.py --hook`)
    against that machine's own real profile — never against a path this repo names. From a
    checkout, `check_engine_purity.py --structure-only` (file coverage only, no terms, never
    prints CLEAN) is what `publish.py`'s preflight and CI run instead. The one supported way to
    name a real profile at all is still `CLAUDESEARCH_ROOT` set explicitly (the first branch
    below, untouched) — for a maintainer who needs the resolution chain itself, not the retired
    purity flags. `scripts/run_shipped.py` remains the sanctioned wrapper for an ad hoc shipped-
    script run from this checkout; it pins the tracked fixture and a scratch `HOME` by default
    and has no opt-in to a real profile any more.

    Nothing about the INSTALLED-copy path changes: `is_installed_engine(engine_root())` is True
    for any script physically running from the plugin cache, so a real MCP server's fallback is
    untouched — this is proven by `TestProfileBinding.test_mcp_pointer_fallback_is_untouched` in
    `test_checks.py`, which builds an actually-installed-shaped copy to exercise it.
    """
    env = os.environ.get("CLAUDESEARCH_ROOT")
    if env:
        root = os.path.abspath(env)
        _remember(root)
        return root
    cur = os.path.abspath(start or os.getcwd())
    while True:
        if looks_like_profile(cur):
            _remember(cur)
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            # Nothing above the CWD is a profile. An INSTALLED copy still gets the remembered
            # pointer — the ONLY thing an MCP server has to go on (dev #87, unchanged). A
            # maintainer CHECKOUT does not: the remembered pointer names someone else's business
            # (dev #259 above), so it is skipped entirely and this falls straight to the same
            # last-resort CWD return below.
            if is_installed_engine(engine_root()):
                been_here = remembered_profile()
                if been_here:
                    return been_here
            # Still nothing. ⭐⭐ dev #618 — say so EXPLICITLY. The value stays the CWD so a
            # READER still fails visibly on a missing file (and `init_profile.py` can still
            # scaffold a first profile where the user stands), but it is an `UnboundRoot`, which
            # every WRITER must refuse — a bare string here was indistinguishable from a real
            # profile, and a hook that wrote through it created `data/` in an arbitrary directory,
            # which then made that directory look like a profile to every later hook.
            return UnboundRoot(os.path.abspath(start or os.getcwd()))
        cur = parent


# ⭐⭐ EPHEMERAL ENGINE LOCATIONS — the desktop app materialises a plugin PER SESSION.
#
# Observed 2026-08-05 on the desktop, which is how most people will run this: `engine_root` had
# been overwritten with
#
#   ~/Library/Application Support/Claude/local-agent-mode-sessions/<session-id>/…/rpm/plugin_<id>
#
# That path is real and works — for the life of that session. At the time, the launcher read
# this pointer on EVERY call, so once the session was gone every scheduled run failed at its
# first script call. **The failure lands hours later, in an unattended run, far from the session
# that caused it**, which is the worst shape a bug can have here.
#
# The cause was `_remember_engine` recording whatever copy happened to run last (removed with
# dev #167 — see the block above `engine_root()`). The predicate remains load-bearing on the one
# deliberate write left: `install_launcher.record_deliberate_override()` refuses an ephemeral
# engine, because a pointer meant to outlive sessions must never point INTO one.
_EPHEMERAL_MARKERS = (
    os.sep + "local-agent-mode-sessions" + os.sep,
    os.sep + "rpm" + os.sep + "plugin_",
    os.sep + "Temp" + os.sep,
    os.sep + "tmp" + os.sep,
)


def is_ephemeral_engine(path):
    """Would recording this path leave a pointer that dies with a session?

    Conservative on purpose: a false NEGATIVE leaves today's behaviour, while a false POSITIVE
    would refuse to record a legitimate engine and strand a user with no pointer at all.

    ⚠️ ASK THE PLATFORM WHERE TEMP IS — the same lesson `is_disposable_profile` above already
    carries, applied to one of the pair only until dev #167: macOS puts temp under
    `/var/folders/<hash>/T/`, which contains neither `/tmp/` nor `/Temp/`, so a literal-marker
    check waved a maintainer tool's temp-dir engine copy straight through — and the gen-2
    launcher, seeing an out-of-cache path with a scripts/ dir, honored it.
    `tempfile.gettempdir()` is the authoritative answer on every platform; the literal markers
    stay as a backstop for paths that are temp-shaped but not the default.
    """
    import tempfile
    p = os.path.realpath(path or "")
    if not p.endswith(os.sep):
        p += os.sep
    try:
        tmp = os.path.realpath(tempfile.gettempdir())
        if not tmp.endswith(os.sep):
            tmp += os.sep
        if p.startswith(tmp):
            return True
    except Exception:
        pass
    return any(marker in p for marker in _EPHEMERAL_MARKERS)


# ⭐⭐ dev #199 — CACHE_ROOT is the fixed half; the marketplace segment directly under it is NOT.
#
# `is_installed_engine()` used to test a path against `INSTALL_CACHE`, which hardcoded the
# marketplace's own NAME ("careers-plugins"). That name is not this plugin's identity — the
# marketplace rename to `crinaro/marketplace` was approved — and the moment it landed, a
# literal-name test would return False for a genuinely INSTALLED copy. So the test is
# STRUCTURAL — `~/.claude/plugins/cache/<any one marketplace segment>/jobsearch/...` — never
# the marketplace's literal name. `jobsearch` genuinely IS fixed: it is this file's own
# identity, the same literal already hardcoded throughout this module (`POINTER`,
# `ENGINE_POINTER`, `STATE_DIRNAME`). The marketplace segment is read structurally and never
# compared against a value, so a rename cannot break this file at all.
#
# The callers that still depend on this predicate: `drift_guard.py` (announcing a
# non-installed engine), `migrate.py`'s trampoline (never second-guessing a deliberate
# checkout), and `install_launcher.record_deliberate_override()` (an explicit run from the
# installed copy clears the checkout override rather than setting one).
#
# `INSTALL_CACHE` is kept — nothing in this module reads it any more, but `is_installed_engine`'s
# own tests, and anyone reading this file, still want the concrete default path spelled out.
CACHE_ROOT = os.path.join(os.path.expanduser("~"), ".claude", "plugins", "cache")
_INSTALLED_PLUGIN_NAME = "jobsearch"  # this engine's own identity — fixed, unlike the marketplace
INSTALL_CACHE = os.path.join(CACHE_ROOT, "crinaro-marketplace", _INSTALLED_PLUGIN_NAME)


def _is_claude_install(path):
    """A Claude Code install: `~/.claude/plugins/cache/<one marketplace segment>/jobsearch/...` (the body `is_installed_engine` had until P2)."""
    p = os.path.realpath(path or "")
    if not p:
        return False
    root = os.path.realpath(CACHE_ROOT)
    if not (p == root or p.startswith(root + os.sep)):
        return False
    rest = p[len(root):].lstrip(os.sep).split(os.sep)
    return len(rest) >= 2 and rest[1] == _INSTALLED_PLUGIN_NAME


# ⭐⭐ P2 (jobsearch 0.103.0, finding 2643) — A SECOND KIND OF INSTALL: the OpenCode package.
#
# OpenCode installs a plugin package under `<cache>/opencode/npm/git-<name>-<hash>/<timestamp>/node_modules/<package>/`, `<cache>` being
# `$XDG_CACHE_HOME` when that is set to an absolute path, else `~/.cache` (TESTED on macOS with OpenCode 2.5.1: the folder on this machine
# is `~/.cache/opencode/npm/git-<name>-<hash>/<timestamp>/node_modules/<package>`; design docs/design-opencode-gmail-jobsearch.md 5.3 item 2 wrote
# the middle segment `git-src-*`, a scratch repository's name, so the test is structural: `git-` and anything). Still a path test, never a
# content test: a checkout and an install hold the same files. Linux's and Windows's cache layouts are NOT known (the Desktop app's service
# path is another): a root in neither layout is a CHECKOUT, never a Claude install and never an OpenCode one, which is the safe side of
# the dev #411 boundary (a checkout never reads or writes the owner's real machine state).
OPENCODE_PACKAGE = "jobsearch-opencode"   # plugins/jobsearch/package.json `name`: the folder under node_modules


def opencode_cache_roots():
    """The `opencode` cache folders a package can sit under, read from the environment at call time (a test sets `HOME` and `XDG_CACHE_HOME`)."""
    roots = []
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg and os.path.isabs(xdg):
        roots.append(os.path.join(xdg, "opencode"))
    roots.append(os.path.join(os.path.expanduser("~"), ".cache", "opencode"))
    return roots


def is_opencode_install(path):
    """Is this the jobsearch package OpenCode installed (S7), as opposed to a checkout or a Claude Code install?"""
    p = os.path.realpath(path or "")
    if not p:
        return False
    for cache in opencode_cache_roots():
        root = os.path.realpath(cache)
        if not p.startswith(root + os.sep):
            continue
        rest = p[len(root):].lstrip(os.sep).split(os.sep)
        if len(rest) >= 5 and rest[0] == "npm" and rest[1].startswith("git-") and rest[3] == "node_modules" and rest[4] == OPENCODE_PACKAGE:
            return True
    return False


def install_class(path):
    """`claude` (a Claude Code install), `opencode` (the OpenCode package) or `checkout` (anything else: a working tree, a scratch copy)."""
    if _is_claude_install(path):
        return "claude"
    return "opencode" if is_opencode_install(path) else "checkout"


def is_installed_engine(path):
    """Is this a marketplace-installed copy rather than a working tree?

    Deliberately a path test and not a content test: a checkout and an installed copy hold the same files, so nothing INSIDE them can tell
    the two apart. Where it sits is the only signal.

    ⭐⭐ dev #199 — STRUCTURAL: `~/.claude/plugins/cache/<anything>/jobsearch/...`. The marketplace segment (`rest[0]`) is read and ignored,
    never matched against a literal — see the comment above `CACHE_ROOT` for why a name-pinned test was the bug.
    ⭐ P2 — also true for the OpenCode package (`is_opencode_install`). A caller that must act differently on the two asks `install_class`.
    """
    return install_class(path) != "checkout"


# ⭐⭐ dev #167 (closing #249) — THE IMPORT-TIME POINTER WRITE IS GONE, AND SO IS ITS GUARD
# STACK. `_remember_engine(_ENGINE_AT_IMPORT)` used to run at the bottom of this module, which
# made every import of every engine script a writer of `ENGINE_POINTER`. Three generations of
# guards accumulated on that one write — ephemeral-session rejection, installed-outranks-
# checkout, version recency — and each closed one observed poisoning route while every engine
# copy NOT carrying the newest guard remained a live one (a stale session's copy, by
# construction, never carries it). The launcher meanwhile stopped trusting the file at all:
# since TEMPLATE_GENERATION 3 it resolves the newest complete installed version itself, honours
# only the explicit `engine_root.override` (written by `install_launcher.py` alone, as a
# deliberate act), and repairs `ENGINE_POINTER` after resolution for legacy readers. A guarded
# write protecting a file nothing resolves through is complexity without a customer, so the
# write and its guards were removed together rather than patched a fourth time.
def engine_root():
    """Where the ENGINE physically lives — for schemas, prompts and templates that ship with it.

    ⭐ realpath, NOT abspath — the OPPOSITE of profile_root, deliberately.
    A development install may reach the engine through a symlink (`scripts -> ../engine/scripts`).
    `abspath` would then answer with the SYMLINK's directory, i.e. the user's profile, and every
    engine-structure lookup would search the wrong tree. The engine is where the FILE IS, so we
    resolve. The profile is where the USER IS, so we never resolve. Getting these backwards is
    the whole class of bug this module exists to prevent."""
    return os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def is_engine_root(path):
    """Would this resolution land ON the engine's own root — never a real profile.

    dev #87. `profile_root()`'s fallback path can legitimately answer with the CWD when nothing
    above it looks like a profile and nothing is remembered, and the CWD is sometimes this very
    engine checkout (a maintenance session, a CI runner, a bare clone with no profile at all).
    That landing is not itself a bug — `profile_root()` has nothing better to offer — but a
    WRITE-capable caller must never treat it as a place safe to write into. A read-only caller
    (`check_engine_purity.py`) already survives the identical landing by finding no `user.json`
    and printing a loud `NOT CHECKED`; this predicate is for the callers where the correct
    response is to refuse outright, matching `is_tracked_fixture`'s role for the sibling case
    (dev #81 — a write landing in the checked-in test fixture instead of the engine root).

    ⭐ Compares by `realpath` on BOTH sides, matching `engine_root()`'s own resolution rather than
    `profile_root()`'s `abspath` — so a symlinked engine checkout is still recognised as itself.
    Do NOT blur this with `is_tracked_fixture`: the engine's own root and a checked-in test
    fixture are two different dangerous landings with two different remedies (refuse because
    writing here corrupts the engine's own working tree, vs. refuse because the fixture is
    generated and any drift is silent). Keeping them as separate predicates keeps each refusal
    message honest about which mistake it is refusing.
    """
    p = os.path.realpath(path or "")
    return bool(p) and p == os.path.realpath(engine_root())


def profile_or_fixture(start=None):
    """The user's profile, or the test fixture when there is none.

    ⭐ CI runs from a bare engine checkout with no profile at all. A gate that cannot execute
    proves nothing, so the gates fall back to `tests/fixtures/profile` — synthetic, containing no
    real person, employer, address or figure. Locally this always returns the real profile, so the
    gates keep testing real data where it exists."""
    import os as _o
    r = profile_root(start)
    if _o.path.exists(_o.path.join(r, "config.json")):
        return r
    fx = _o.path.join(engine_root(), "tests", "fixtures", "profile")
    return fx if _o.path.exists(_o.path.join(fx, "config.json")) else r
