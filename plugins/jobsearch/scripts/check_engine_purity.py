#!/usr/bin/env python3
"""
ENGINE vs DATA — does a reusable file still carry one person's data?

WHY THIS EXISTS
---------------
The candidate, 2026-08-03: *"I'm going through the markdowns for the process and agents and too many
still have my data. Can we clean them up and make sure there is a clear separation between the
system and the data (context)?"*

`check_profile_leakage.py` already guards ONE value type: comp figures. A full audit found **394
personal-data markers across all 18 engine files** — names, employers, target companies, cities,
mailboxes, and named individuals. The worst were not the names. They were **rules with one
person's resume baked into them**, e.g. an agent spec naming one specific employer to lead with and three
others as "niche, a stranger won't recognize them." That is a GENERIC rule (lead with the
employer a stranger recognizes) wearing one person's resume. Ship the engine to someone else and
it confidently gives wrong instructions.

## ⭐ THE TAXONOMY — and why NOT everything gets scrubbed

Blanket-stripping names would destroy the thing that makes this repo work: rules that carry the
incident that produced them. So files are classified, and only two classes must be pure.

    ENGINE   must be PORTABLE — zero personal data. A different candidate could use these
             unchanged.  agents/*.md · skills/*/SKILL.md · scripts/*.py
             · scripts/<package>/*.py (every package, derived) · docs/*.md · RULEBOOK.md   (see ENGINE_FAMILIES — the authoritative list)

    PROFILE  IS the personal data, by design.  user.json · config.json · resume.md
             · projects.md · strategy.md · network.md · data/*

    RECORD   the history OF THIS SEARCH. Inherently about this person, never meant to be
             portable, and genericizing it would delete the evidence a rule rests on.
             docs/incident_archive.md · log.md · focus.md · kb/*.md

    MANUAL   RULEBOOK.md — the rulebook (installed into the profile as its CLAUDE.md).
             Rules are engine; the values they operate on are not.
             It may NAME a pointer (`config.json.positioning`) but must not restate a value.

**The test for ENGINE, stated once:** could another candidate use this file unchanged? If a
sentence would be WRONG for them, the fact belongs in `config.json`/`user.json` and the file
should point at it.

Usage:
    python3 scripts/check_engine_purity.py            # exit 1 if an ENGINE file carries data
    python3 scripts/check_engine_purity.py --verbose  # show every hit with its line
    python3 scripts/check_engine_purity.py --all      # audit every class, advisory

Python 3.9+. Standard library only.
"""

import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time

import os, sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import (engine_root as _engine_root, profile_root as _profile_root,
                    is_tracked_fixture as _is_tracked_fixture,
                    is_installed_engine as _is_installed_engine,
                    looks_like_profile as _looks_like_profile); import _script_files   # S4a: the one definition of "every shipped script"
from purity import ordinary_words as _ow   # dev #1029: a single-token company name that is an ordinary word

# ⭐⭐ TWO ROOTS, AND CONFLATING THEM IS TRAP #2 IN THE MARKETPLACE RULEBOOK.
#
# The FILES to scan are ENGINE — they live with this script, wherever the plugin is installed.
# The TERMS to scan for are PROFILE — they live in the user's own data directory. These are
# never the same directory, and a checker that reads one when it means the other does not
# raise: it scans an empty set and certifies the result.
#
# ⚠️ THAT IS EXACTLY WHAT THIS FILE DID until 2026-08-09. Both globs resolved under
# `profile_root()`, and they were written before the plugin split moved engine files out of the
# profile entirely. Locally the pointer resolved a real profile, so the ENGINE list came out as
# ONE file — the profile's own CLAUDE.md — and the gate printed
#
#     CLEAN. Every agent spec and run prompt is portable.
#
# having scanned zero agent specs and zero run prompts. In CI, with no profile on the host, it
# read zero terms and exited 0 with a different message. Two vacuity modes, both green, for
# days. This is the marketplace's signature failure — a missing thing reading as an empty thing
# and getting reported as fact — committed by the very gate written to prevent it.
ENGINE_ROOT = _engine_root()
ROOT = _profile_root()

# ⭐ ADRs ARE ENGINE — corrected 2026-08-03. They were first classed RECORD ("the history of
# this search"), which the candidate challenged: *"Are you sure adrs are search decisions or
# architecture? I would have assumed architectural."* That was right, and the name says so —
# Architecture Decision Record. Reading them settled it: ADR-001 separates datasets from
# documents, ADR-002 defines the sourcing schema, ADR-003 stress-tests that schema, ADR-004 sets
# the markdown-vs-JSON rule. Every one decides how the ENGINE is built; not one decides anything
# about a job search. They must therefore be portable like any other spec.
#
# ⭐ THE FAMILIES ARE NAMED, NOT INLINED — so a family that resolves to nothing is VISIBLE.
# The old list was one flat concatenation, which is why `tasks/*.md` could stop existing (it
# became `skills/`) without anything noticing. Each family is now checked for emptiness by
# TestEngineIsPortable.test_every_engine_family_actually_matches_files.
ENGINE_FAMILIES = (
    ("agents", os.path.join(ENGINE_ROOT, "agents", "*.md")),
    ("skills", os.path.join(ENGINE_ROOT, "skills", "*", "SKILL.md")),
    # 0.102.0 (dev 1232, JS102-2): the 14 `commands/*.md` are now `skills/<name>/SKILL.md`, so the `skills` family
    # above already scans them and `commands/` holds nothing. A `commands` family would now match ZERO files, and a
    # family that matches nothing is a failure here, so it is gone rather than left to read as green.
    # ⭐ scripts/*.py was in the docstring taxonomy from day one and was never in the glob. It
    # is where the data actually accumulated — docstrings carry the incident that produced each
    # rule, and those incidents name real people, employers and cities.
    ("scripts", os.path.join(ENGINE_ROOT, "scripts", "*.py")),
    # ⭐ THE WHOLE docs/ TREE, not just the ADRs — widened 2026-08-09. `schema.md`,
    # `architecture.md` and `deployment.md` describe the ENGINE and ship with it, and a real
    # employer name survived in schema.md precisely because only `adr-*.md` was globbed. The
    # profile's own `incident_archive.md` is RECORD and lives in the PROFILE, not here.
    ("docs", os.path.join(ENGINE_ROOT, "docs", "*.md")),
) + tuple((_p, os.path.join(ENGINE_ROOT, "scripts", _p, "*.py")) for _p in _script_files.packages(os.path.join(ENGINE_ROOT, "scripts")))   # ⭐ S4a (finding 1113): every package beside the scripts is a family, DERIVED through `_script_files` (S3 named `recording` by hand; `migrations/`, `dashboard/`, `validation/` stayed outside), so the empty-family guard covers it

FAMILY_FILES = (sorted(set(sum((glob.glob(pat) for _n, pat in ENGINE_FAMILIES), [])) | set(_script_files.paths(os.path.join(ENGINE_ROOT, "scripts"), top=False)))   # + the nested modules a non-recursive family glob cannot reach
          # ⭐ THE RULEBOOK IS IN THE GATE — added 2026-08-04 (then named CLAUDE.md; it is now
          # RULEBOOK.md, the template installed as the profile's CLAUDE.md). The candidate: *"we should be able to
          # copy the claude.md from one person to another and it works (yes the config items will
          # need to change) but other than that, it should work."* It is the file most needing to be
          # portable, and it was the one file NOT being checked, which made "portable" an
          # aspiration rather than a property. It is MANUAL class: rules are engine, values are
          # not, so it may name a pointer but must never restate a value.
          + [os.path.join(ENGINE_ROOT, "RULEBOOK.md")])


# ⭐⭐ COVERAGE IS ENUMERATED, NOT GLOBBED — GitHub #45.
#
# The five families above are a good taxonomy and a terrible file list. They matched **101 of
# the engine's 129 tracked files**, and this gate printed
#
#     CLEAN. Every agent spec and run prompt is portable.
#
# having never opened the other 28 — among them `scripts/*.sh` (the scripts family globs
# `*.py`), `tasks/`, `ci-setup/`, and the whole of `tests/fixtures/`, which is where a KEY
# naming the owner still sits. Three real leaks were found there by a scan written by hand in
# a scratch file, because the gate could not see them.
#
# So the file list now comes from the repository itself: **every tracked file is scanned unless
# it cannot be read as text**, and the count of each is reported. A family that matches nothing
# is still an error — that guard catches a rename — but the families no longer DECIDE what gets
# read. This is the same correction #38 made to term extraction, applied to file selection: stop
# asking a hand-written pattern what exists, and ask the thing that knows.
def _tracked_engine_files():
    """Every tracked file under the engine, from git; a walk when it is an installed copy.

    An installed plugin is a COPY and not a checkout, so `git ls-files` fails there and the
    walk is the real path in production. Both must agree on what they return, which is why
    neither filters by extension."""
    try:
        out = subprocess.run(["git", "-C", ENGINE_ROOT, "ls-files"],
                             capture_output=True, text=True, timeout=60, encoding="utf-8")
        if out.returncode == 0 and out.stdout.strip():
            return sorted(os.path.join(ENGINE_ROOT, p)
                          for p in out.stdout.split("\n") if p.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    found = []
    for dirpath, dirnames, filenames in os.walk(ENGINE_ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__")]
        found += [os.path.join(dirpath, f) for f in filenames if not f.endswith(".pyc")]
    return sorted(found)


# ⚠️ A KNOWN EXCEPTION MUST NAME AN ISSUE, AND A STALE ONE IS AN ERROR.
#
# The alternative — quietly excluding a path — is how a gate acquires permanent blind spots.
# Each entry is reported on every run, and an entry that no longer matches anything FAILS the
# gate, so an exception cannot outlive the defect it documents.
# The steady state is empty. The first entry — a fixture KEY naming the owner (#46) — was
# removed the moment its migration shipped and the fixture was regenerated, because the
# staleness check FAILED the gate until it was. That is the mechanism working: a suppression
# cannot quietly outlive the defect it documents.
#
# #222 — `scripts/mailboxes.py` carries a small IMAP provider table (PROVIDER_HELP), one row
# per mail host this plugin walks a user through app-password setup for. One row's provider
# name is a generic mail-provider entry, not personal data — it only trips this gate because
# this owner's own profile separately lists the same company among employers encountered, so a
# legitimate provider-table string collides with a profile-derived search term.
#
# Scoped to the exact table-entry LINE via its distinctive URL fragment, deliberately NOT the
# provider's own display name and NOT the file:
#   - matching here is `term in line`, so naming only the provider (or the file) would also
#     suppress any OTHER line that named the same company for an unrelated, real reason — not
#     narrow enough.
#   - repeating the provider's display name verbatim in this comment, or in the exception's own
#     term string, puts that name back into THIS file's text — and this gate scans its own
#     source too, so the very next `--require-profile` run would flag the exception line itself
#     as a fresh leak. The identifier-matcher fix (see `scan()` above) hit the same trap over an
#     owner's name and solved it the same way: describe the collision without repeating the
#     colliding word. The term below is drawn from the row's URL, never its name.
KNOWN_EXCEPTIONS = (
    ("scripts/mailboxes.py", ', "https://login.', 222,
     "one row of the IMAP provider table (PROVIDER_HELP) — a generic mail-provider entry, not "
     "personal data; collides only because this owner's profile separately names the same "
     "company as an employer encountered"),
    # ⭐⭐ dev #225 — THE FOUR JOB-BOARD ENTRIES THAT USED TO LIVE HERE ARE GONE, NOT HIDDEN.
    #
    # `scripts/watch.py`'s alert-digest query, `scripts/alert_sweep.py`'s docstring, and
    # `scripts/migrate.py`'s `LEGACY_ALERT_SENDERS` table (two hits) used to need a manual
    # exception each, because all four collided with the SAME generic, six-entry, install-wide
    # job-board vocabulary (indeed / linkedin / dice / careerbuilder / ladders / ziprecruiter)
    # that ships unchanged to every installation. `_profile_terms()` now derives that exact list
    # directly from `migrate.py`'s own `LEGACY_ALERT_SENDERS` dict — the same source of truth
    # these four collisions already pointed at — and excludes it from `encountered()` the same
    # way a profile's own declared platforms already were (see the `platforms` block above). The
    # four terms simply never fire any more; they are removed here rather than kept as inert
    # rows, because an exception that can never fire again is exactly what the staleness check
    # two sections below exists to catch and force out.
    #
    # ⭐ dev #225, another hit of the same class, 2026-09-04. Step 3's JD-verification advice
    # names two real, generic staffing agencies as an example of "wrapper posting, not the
    # actual employer" — the sentence is unchanged-for-any-candidate advice, not this owner's
    # search history. Collides only because the profile's `encountered` list separately names
    # one of the two agencies as a company met during outreach. Per the block above, the term
    # is context AROUND the colliding name, never the name itself — this file is scripts/*.py
    # and gets scanned too, so spelling the agency name here would be tomorrow's fresh hit.
    ("agents/opportunity-researcher.md", "a staffing agency (Ledgent, ", 225,
     "a generic staffing-agency example in the JD-verification step (two real, well-known "
     "agencies illustrating the wrapper-vs-employer point, not this owner's search); "
     "collides only because this owner's profile separately names one of them as an "
     "employer encountered"),
    # ⭐⭐ dev #342, 2026-09-12 — 26 ENTRIES OF DEV #225's CLASS RETIRED HERE, NOT HIDDEN.
    #
    # The eighth block (six sites, one ordinary release/attribute-swap word) and the ninth block
    # (nineteen sites: seven more of that same word matched as a bound method name, plus twelve
    # for a second, unrelated relationship-noun word) used to need a manually-scoped tuple each,
    # the same treadmill issue #342 names. All 26 — plus the earlier `generate_dashboard.py`
    # entry, the first hit of the class — are now retired structurally by `_shape_exempt()`
    # above: every one of them was a bare-lowercase, unjoined, single-token occurrence, exactly
    # the shape a proper noun never takes. An entry that can never fire again is exactly what the
    # staleness check two sections below exists to force out.
)


def known_exception_for(rel, line, table=KNOWN_EXCEPTIONS):
    """Pure. The ONE suppression predicate: an exception applies to a hit only when it names
    that exact FILE **and** its term occurs on that exact LINE. Returns the matching entry, or
    None.

    ⭐ dev #222 — THE NARROWNESS IS THE WHOLE POINT, AND IT WAS UNTESTABLE UNTIL NOW. #222's
    false positive (a generic mail-provider row in `scripts/mailboxes.py` colliding with a
    profile-derived employer term) had to be suppressed without enabling the far worse failure
    its own report names: "exempting <the name> everywhere would blind the gate to a real leak
    of the same string elsewhere." That is a property of THIS predicate — file-scoped AND
    line-scoped — and it lived as four inline lines inside `main()`, reachable only by running a
    full scan against a real profile, which is precisely the thing no test here may do. Lifting
    it out changes no behaviour and makes the property assertable offline; `main()` now calls
    this instead of re-deriving it. Case: `TestKnownExceptionsAreLineScopedNotFileScoped`.
    """
    needle = (line or "").lower()
    return next((e for e in table if e[0] == rel and e[1].lower() in needle), None)


# Every tracked engine file. The families above remain a taxonomy and an emptiness guard; this
# is what actually gets read.
ENGINE = _tracked_engine_files()

RECORD = {"docs/incident_archive.md", "log.md", "focus.md", "handoff.md"}


# ⭐⭐ AN ORDINARY ENGLISH WORD MUST NOT BECOME A SEARCH TERM ON ITS OWN — dev #144.
#
# `check_engine_purity.py --require-profile` went red on every run on this machine, and every
# hit was a false positive: `encountered()` extracted a single common word from the live profile
# (a name/company head that happens to spell an ordinary word), and `scan()`'s case-insensitive,
# identifier-aware match then fired on that SAME word wherever it occurred in ordinary engine
# prose — "trigger that reconnect ahead of time", "ahead of any possible click", "doc-ahead-of-
# code gap", "one minor ahead of the engine". None of those sentences mention the profile; the
# collision is purely lexical.
#
# The existing guards (length floor, capitalisation, platform/placeholder exclusion — see
# `encountered()` below and `test_the_contact_extractor_keeps_the_same_guards`) were never meant
# to catch this. They ask "is this shaped like a name/company", and an ordinary word capitalised
# at the head of a JSON string ("Ahead Solutions, Inc" -> head "Ahead") is shaped exactly like
# one. The class of bug is real terms that are ALSO real words — no length/case/identifier rule
# distinguishes them, because the term genuinely came from the profile and genuinely matches
# prose that has nothing to do with it.
#
# ⚠️ NO DICTIONARY PACKAGE IS AVAILABLE (Python 3.9+, stdlib only), so "is this a real word" has
# to be something shipped or something structural. A full dictionary (tens of thousands of
# entries) was considered and rejected: it is unauditable by a human reviewer, it would need its
# own update/licensing story, and it still would not tell you which words are common ENOUGH to
# collide with ordinary prose — "defenestrate" is a real word and would almost never fire.
#
# Chosen instead: a small, hand-curated, fully auditable list of CLOSED-CLASS / high-frequency
# English words (prepositions, conjunctions, common adverbs and pronouns — the vocabulary of
# ordinary sentences, not of names). It is deliberately NOT a general dictionary and deliberately
# short enough to read start to finish in a code review. Person names, company names and place
# names are essentially never drawn from this closed class, so filtering it costs almost nothing
# in real coverage while removing exactly the collision class dev #144 hit. Applied ONLY to a
# SINGLE TOKEN matching a term exactly (case-insensitive) — a multi-word term ("Ahead Logistics
# Group") is never filtered here, because two ordinary words combining into one specific phrase
# is not something prose does by accident.
# ⚠️ Three masculine object/possessive pronouns are deliberately absent from this list —
# `check_gendered_language.py` gates every shipped file at zero for exactly that pronoun family,
# and this list ships. Their feminine counterparts are outside that gate's scope and stay in.
STOPWORDS = frozenset("""
about above across after again against ahead all almost alone along already also although always
among amount another any anyone anything anywhere around away back because become becomes before
behind being below beside besides between beyond both cannot certain come could deep did does
done down during each either else enough especially even ever every everyone everything
everywhere except far few first for from further get gets give given go going gone had has have
having here hers herself how however if inside instead into itself just keep
kept kind know known large last late later least less likely long look looking made make many
maybe might more most much must myself near nearby need never next no none nor not nothing now
nowhere off often once one only onto other others otherwise out outside over own past perhaps
put quite rather really same second seem seems seen several shall should since some somehow
someone something sometime sometimes somewhat somewhere soon still such take than that their
them themselves then thence there thereafter thereby therefore therein thereupon these they
thing things think this those though through throughout thus together too took toward towards
under underneath unless until upon used using various very was way ways were what whatever when
whence whenever where whereas whereby wherein whereupon wherever whether which while whither who
whoever whole whom whose why will with within without would yet you your yours yourself
yourselves
""".split())


def _is_ordinary_word(term):
    """True only for a SINGLE-TOKEN term that is exactly (case-insensitively) a STOPWORDS entry.

    ⭐ ONE implementation, called from every source that adds a term — the same discipline as
    `encountered()` two definitions below: re-typing this check per source is how it drifts.
    """
    term = str(term or "").strip()
    return bool(term) and " " not in term and term.lower() in STOPWORDS


def _profile_terms(root=None):
    """The names to look for come FROM the profile — never hard-coded here, or this script
    becomes the very thing it is checking for. `root` lets a caller (hook_step()) point this at
    an arbitrary profile dir rather than the module-level ROOT (dev #411)."""
    root = root or ROOT
    terms = {}
    try:
        with open(os.path.join(root, "user.json"), encoding="utf-8") as fh:
            u = json.load(fh)
        ident = u.get("identity", {})
        for k in ("full_name", "name", "preferred_reference"):
            if ident.get(k):
                for part in re.split(r"\s+", str(ident[k])):
                    part = part.strip(".,")
                    # dev #411 T1 — a single-token name part under 4 characters is dropped.
                    # `Max` fired 272 times and `Los`/`De` (particles of a multi-word name)
                    # fired dozens more on a synthetic reviewer profile; the floor moved from
                    # >2 to >=4 rather than trying to special-case particles by language.
                    if len(part) >= 4 and not _is_ordinary_word(part):
                        terms.setdefault("name", set()).add(part)
        # dev #411 T4 — the mailbox term is READ FROM A DICT ENTRY, never derived from a
        # public provider's host. `user.json` stores `mailboxes` as dicts with `address`
        # today; the legacy string shape (still handled) yields the address itself. Before
        # this fix `isinstance(m, str)` derived nothing for the current dict shape, and the
        # legacy string branch derived the PROVIDER HOST (`gmail`), which fired 159 times on
        # the engine's own `gmail-multi` connector name — a public provider list is engine-safe
        # by definition; a user's own address is the leak shape, never the host it uses.
        mailboxes = u.get("mailboxes")
        entries = mailboxes.values() if isinstance(mailboxes, dict) else (mailboxes or [])
        for m in entries:
            addr = None
            if isinstance(m, dict):
                addr = m.get("address")
            elif isinstance(m, str) and "@" in m:
                addr = m
            if addr and "@" in str(addr):
                addr = str(addr)
                terms.setdefault("mailbox", set()).add(addr)
                local = addr.split("@")[0]
                if len(local) >= 4 and not _is_ordinary_word(local):
                    terms.setdefault("mailbox", set()).add(local)
    except Exception:
        pass
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            c = json.load(fh)
        er = (c.get("positioning") or {}).get("employer_recognition") or {}
        for e in (er.get("recognizable") or []) + (er.get("niche_needs_context") or []):
            if not _is_ordinary_word(e):
                terms.setdefault("employer", set()).add(e)
        # ⚠️ Extract the CITY TOKEN, not the whole string. The first version required a term
        # with no comma and no space, so a "City, ST" anchor never became a search term at all.
        # The gate then reported CLEAN while a task prompt described searches as "<city>-area
        # on-site" and an agent spec hard-coded that city into a LinkedIn search URL four times.
        # A checker that cannot see the profile's own commute anchors is worse than no checker,
        # because it CERTIFIES the leak. Guarded by
        # TestEngineIsPortable.test_the_checker_can_actually_see_the_profile_s_key_terms.
        geo = c.get("geography") or {}
        for v in re.findall(r'"([^"]{4,60})"', json.dumps(geo)):
            for tok in re.split(r"[,/()]| and |\s{2,}", v):
                tok = tok.strip()
                # a place name: capitalised, not a sentence, not a bare state code
                # dev #411 T1 — a single-token geo term under 4 characters is dropped, same
                # floor and same reasoning as the name floor just above.
                if (2 < len(tok) < 30 and tok[0].isupper() and tok.count(" ") <= 2
                        and not tok.endswith(".") and tok.upper() != tok
                        and not _is_ordinary_word(tok)
                        and (tok.count(" ") > 0 or len(tok) >= 4)):
                    terms.setdefault("geo", set()).add(tok)
    except Exception:
        pass

    # ⭐⭐ TARGET COMPANIES AND CONTACTS COME FROM `data/`, NOT FROM CONFIG — added 2026-08-09.
    #
    # Until now the employer terms came only from `config.positioning.employer_recognition`,
    # i.e. the places this person has WORKED. But the names that actually accumulate in engine
    # docstrings are the ones a run encountered: the company whose ATS lied about a closed req,
    # the recruiter whose draft published empty, the employer 25 minutes away that got
    # mis-tiered. Those live in `data/*.jsonl` and the gate was blind to every one of them —
    # roughly sixty survived across seventeen files while it reported CLEAN.
    #
    # ⚠️ AND NAMING THE FILES IS NOT THE SAME AS READING THEM. This comment said `data/*.jsonl`
    # from the start; the code below read two flat fields in two files, and the people were in
    # a nested array in a third. See the `contacts[]` block at the end of this function.
    #
    # ⚠️ LENGTH FLOOR AND WORD-BOUNDARY MATCHING ARE BOTH LOAD-BEARING. Short company names
    # ("Box", "Meta") appear in ordinary prose, and a gate that cries wolf gets switched off.
    # ⭐ PLATFORMS ARE NOT PROFILE DATA — and the difference is in the data, not in a list here.
    # The engine legitimately names the surfaces it INTEGRATES with: it parses Indeed digests
    # and drives LinkedIn. Those appear in `channels.jsonl` as `job-board`/`aggregator`. A
    # `recruiter` firm or an employer in the same file is a RELATIONSHIP, and naming one in a
    # portable file is a leak. Flagging the platforms too would produce noise in every run, and
    # a gate that cries wolf is a gate somebody switches off.
    platforms = set()
    try:
        with open(os.path.join(root, "data", "channels.jsonl"), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("type") in ("job-board", "aggregator"):
                    for tok in re.split(r"[-:_]", str(row.get("id") or "")):
                        if len(tok) > 2:
                            platforms.add(tok.lower())
    except Exception:
        pass

    # ⭐⭐ dev #225 — THE ENGINE'S OWN GENERIC JOB-BOARD VOCABULARY IS *ALSO* NOT PROFILE DATA,
    # EVEN WHEN NO PROFILE EVER DECLARED IT. The `channels.jsonl` read above only excludes a
    # board THIS profile subscribes to — but four of #225's own `KNOWN_EXCEPTIONS` entries were
    # never that: `watch.py`'s alert-digest query, `alert_sweep.py`'s docstring, and
    # `migrate.py`'s `LEGACY_ALERT_SENDERS` backfill table all name the SAME six generic
    # aggregator senders (indeed / linkedin / dice / careerbuilder / ladders / ziprecruiter) that
    # ship, unchanged, to EVERY installation — present whether or not any given profile ever
    # watches them. That list already exists exactly once, as `migrate.py`'s own
    # `LEGACY_ALERT_SENDERS` dict (kept there as the 0.27.0 backfill's source of truth) — reading
    # it directly, rather than retyping the six names here, is the SAME "derive, never hardcode"
    # discipline the profile-side set above already follows. A term that collides only because a
    # real employer happens to share a name with one of these six generic, install-wide board
    # names is not a leak by the identical reasoning that already exempts profile-declared
    # platforms two paragraphs up: flagging it produces the exact wolf-crying noise that gets a
    # gate switched off, and it was the actual, sole cause of four separate KNOWN_EXCEPTIONS
    # entries (all four retired in the same change that added this block).
    #
    # ⚠️ dev #342, 2026-09-12 — CORRECTED. This paragraph used to say the other nine #225
    # exceptions "stay exactly as manually-scoped KNOWN_EXCEPTIONS entries" — that is now false.
    # `_shape_exempt()` (below, near `scan()`) retires all but two of them structurally: a proper
    # noun is never written as a bare lowercase word, standing alone, inside longer text, and
    # every one of those nine collisions took exactly that shape. The two survivors —
    # `scripts/mailboxes.py`'s #222 provider row and `agents/opportunity-researcher.md`'s #225
    # staffing-agency example — are Title-case real entities used generically, the one shape
    # `_shape_exempt()` deliberately leaves strict; see its own docstring for the residual this
    # narrows the treadmill to, and why that residual is acceptable in this repo's threat model.
    # A named import, never a lookup with a `{}` default: when the table moved out of `migrate.py` (S2), the lookup kept
    # "succeeding" with nothing, and the platforms it names stopped being exempt in silence.
    from migrations import m_0_27_0_alert_sender_backfill as _m0270
    platforms.update(k.lower() for k in _m0270.LEGACY_ALERT_SENDERS)

    # ⭐ A MASKED EMPLOYER NAMES NO ENTITY — found auditing GitHub #19's blast radius. Several
    # company records here are recruiter-fronted searches where the end client was never
    # disclosed, recorded per this repo's own convention as "Confidential" plus a trailing
    # qualifier — a parenthetical naming the agency, or a longer descriptive phrase. The
    # head-truncation below (built to drop a trailing parenthetical qualifier) collapses the
    # FIRST shape down to the bare word "Confidential" — which is also ordinary engine
    # vocabulary (used generically elsewhere, for undisclosed-employer handling ANY candidate
    # might need) and not a leak: the whole point of the placeholder is that no real name exists
    # to leak. A descriptive-phrase record keeps real signal (geography, sector) after the
    # placeholder and is deliberately NOT touched here — only a head that, once truncated, IS one
    # of these placeholders verbatim is dropped.
    _MASKED_EMPLOYER_PLACEHOLDERS = {"confidential", "undisclosed", "unnamed", "unknown", "n/a"}

    def encountered(val):
        """One `encountered` term, or None. ⭐ ONE implementation, called from every source.

        The guards (length floor, capitalisation, platform exclusion, ordinary-word exclusion —
        dev #144) are the difference between a gate people keep and a gate people switch off, so
        they must not be re-typed per source and drift apart."""
        val = str(val or "").strip()
        if not val or "@" in val:
            return None
        # A person's display name and a company name are the same shape here, and both are
        # equally out of place in a portable file.
        head = val.split(",")[0].split("(")[0].strip()
        if not (4 <= len(head) <= 40 and head[0].isupper()):
            return None
        if head.lower() in platforms:
            return None
        if head.lower() in _MASKED_EMPLOYER_PLACEHOLDERS:
            return None
        if _is_ordinary_word(head):
            return None
        return head

    def record(val):
        head = encountered(val)
        if head:
            terms.setdefault("encountered", set()).add(head)

    def rows(rel):
        try:
            with open(os.path.join(root, "data", rel), encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    yield json.loads(line)
        except Exception:
            return

    for rel, fields in (("companies.jsonl", ("name",)),
                        ("messages.jsonl", ("from", "to")),
                        # ADR-031 B1 — a person's name is now a TOP-LEVEL field on `people`,
                        # promoted from `opportunities.contacts[]`/`channels.contacts[]`. See
                        # the retired comment (kept below) for why the nested shape was
                        # invisible to this loop before the promotion made it moot.
                        ("people.jsonl", ("name",))):
        for row in rows(rel):
            for f in fields:
                record(row.get(f))
            if rel == "companies.jsonl" and encountered(row.get("name")) and _ow.domain_qualifier(row):
                terms.setdefault("encountered", set()).add(_ow.domain_qualifier(row))   # dev #1029

    # ⭐⭐ CONTACTS USED TO LIVE NESTED, AND THE FLAT SCAN ABOVE COULD NOT SEE THEM — added
    # 2026-08-11, RESOLVED by ADR-031 B1 (2026-09-10): `contacts[]` is retired and every name
    # it held is now a top-level `people.jsonl.name` field, read by the loop just above like
    # every other flat string field. Kept here, unexecuted, as the incident record:
    #
    # `companies.jsonl.name` and `messages.jsonl.from/to` are top-level string fields, so the
    # loop above reads them by name. A contact was NOT stored that way — it lived in the
    # `contacts[]` ARRAY inside an opportunity, which is where the names of actual humans
    # accumulated, because that is where the engine put them. The gate therefore drew zero
    # person-terms from the one file that held people, and a contact named in a portable file
    # was invisible to it.
    #
    # It certified exactly that: four real third-party names survived across six engine files through every green
    # run. Same failure as above: a source never read gives an empty term set, which reads as CLEAN.

    return {k: sorted(v) for k, v in terms.items() if v}


def _publisher_allowances():
    """Strings that are PUBLIC BY DESIGN, so a match inside one is not a leak.

    ⭐ A marketplace has to say who publishes it. `marketplace.json.owner` and
    `plugin.json.author` carry the owner's name and address deliberately, and they are the
    reason a whole-tree scan reports the owner's own first name twice. Suppressing the
    FILES would blind the gate to everything else in them, so the allowance is the exact
    published identity string and nothing else — read from the manifests rather than
    hard-coded, because a hard-coded name here is the very thing this gate exists to stop.
    """
    vals = set()
    import _engine_version
    candidates = [_engine_version.manifest_path(ENGINE_ROOT) or os.path.join(ENGINE_ROOT, _engine_version.PLUGIN_JSON)]
    try:
        top = subprocess.run(["git", "-C", ENGINE_ROOT, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=30, encoding="utf-8").stdout.strip()
        if top:
            candidates.append(os.path.join(top, _engine_version.CATALOG_JSON))
    except (OSError, subprocess.SubprocessError):
        pass
    for path in candidates:
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        for key in ("author", "owner"):
            who = doc.get(key)
            if isinstance(who, dict):
                for f in ("name", "email"):
                    if who.get(f):
                        vals.add(str(who[f]))
            elif isinstance(who, str) and who:
                vals.add(who)
        for p in (doc.get("plugins") or []):
            if isinstance(p, dict) and isinstance(p.get("author"), dict):
                for f in ("name", "email"):
                    if p["author"].get(f):
                        vals.add(str(p["author"][f]))
    return sorted(vals, key=len, reverse=True)


ALLOWANCES = _publisher_allowances()


# ⭐⭐ dev #342 — EXEMPT BY OCCURRENCE SHAPE, NEVER BY TERM.
#
# Issue #342: a real, colliding term that also happens to be an ordinary English/software word
# (not caught by STOPWORDS, which only ever covers closed-class function words) becomes a
# `KNOWN_EXCEPTIONS` tuple for every site that already used the word in ordinary,
# installation-generic prose or code — a treadmill that scales with the codebase, not with real
# risk, and that never runs backwards (an entry is only ever removed by a data migration, never
# by a code fix). Two options already rejected by this file's own history (a dictionary of common
# words; globally silencing a colliding term) stay rejected — see the issue.
#
# The structural signal instead: **a proper noun is never written as a bare lowercase word,
# standing alone, inside longer text.** In English prose it is capitalised; in machine text
# (identifiers, slugs, domains, paths, emails) it is lowercase but JOINED to a neighbour across
# `-_./:@`; as a datum it is the WHOLE of a quoted literal. The one shape a name essentially never
# takes is exactly the shape a common noun, verb or parameter always takes. This is the SAME
# argument STOPWORDS above already accepted for closed-class words, turned from a property of the
# TERM into a property of the OCCURRENCE: the word still fires everywhere it is written the way a
# name is written — capitalised, joined, or quoted whole — and is exempt only in the one shape a
# name never takes.
#
# Every leak shape on this repo's record still fires under this rule: dev #45's joined
# identifiers (`NEEDS_<term>_HEADER`, `..._requires_<term>`) and dev #46's fixture map KEY (the
# whole of a quoted literal) are both excluded from the exemption by construction, not by
# coincidence — see the tests built against `_shape_exempt()`.
#
# ⭐ dev #710 / public #148 — AN UPPERCASE CONSTANT SEGMENT IS NOT SHAPE-EXEMPT, BY DESIGN. An
# ordinary word that is also a tracked company name, written as a segment of a module constant
# (`LANTERN_RETRY_LIMIT = 3`), has the same shape as dev #45's leak (`NEEDS_<term>_HEADER`), so no
# rule on the occurrence's shape can tell the two apart without becoming a word list (PS-10). It
# is answered by the user's own durable per-hit `not-my-data` answer (`hook_step()`), not here.
JOIN = "-_./:@"


def _shape_exempt(kind, w, m, line):
    """True when a match of term `w` (kind `kind`) at `m` on `line` is exempt by OCCURRENCE
    SHAPE — dev #342 — rather than by term. ALL of the following must hold:

      1. `kind != "name"` — the owner's own name kind stays fully strict; the treadmill cost
         there is zero, so there is nothing to trade away.
      2. `w` is single-token (no internal space) — a multi-word term (`"Ordinary Word" Fresh
         Robotics`-shaped) is never exempt; two ordinary words combining into one specific phrase
         is not something prose does by accident (the same reasoning `_is_ordinary_word()` above
         already applies).
      3. the matched TEXT — `m.group(0)`, not `w` — is entirely lowercase. Title-case, UPPER and
         mixed case all still fire; GitHub #19's case-insensitive matching is untouched.
      4. NOT joined to an alphanumeric neighbour exactly one separator deep on either side:
         neither `line[s-1] in JOIN and line[s-2].isalnum()` nor `line[e] in JOIN and
         line[e+1].isalnum()` (every index bounds-checked first). `self._x(` / `def _x(` are
         unjoined (`_` then `.` or a space); `NEEDS_X_HEADER`, `x-cto`, `login.x.com`,
         `docs/x/`, `old@x.com` are joined and still fire.
      5. NOT the whole of a quoted literal: not (`line[s-1] in "\\"'"` and `line[e] ==
         line[s-1]`). A JSON key (`"x": {`) or a value literal (`== 'x'`) still fires — the
         dev #46 shape. Backticks are NOT quotes here: a docstring's `` `param` `` reference is
         an identifier reference, one of the shapes this exempts.

    ⭐ dev #710 / public #148 — an UPPERCASE constant segment (`LANTERN_RETRY_LIMIT`) is NOT
    shape-exempt, by design: it fails rule 3 (not lowercase) and rule 4 (joined), exactly as dev
    #45's `NEEDS_<term>_HEADER` leak does, and the two cannot be told apart by shape. It is
    answered by a durable per-hit `not-my-data` dismissal (`hook_step()`), never by loosening
    this function.

    Residual, accepted deliberately (design §5 / CLAUDE.md dev #342): a real entity written as a
    bare lowercase word inside otherwise-ordinary text — "talked to sprocket today" — is exempt
    and NOT caught. No leak on this repo's record has ever taken that shape; every one on record
    (dev #45's joined identifiers, dev #46's quoted key) still fires under rules 4 and 5 above.
    The count of every exempted match prints on every run (see `main()`), so the trade is never
    silent.
    """
    if kind == "name" or " " in w or any(c in JOIN for c in w):   # dev #1029: a domain/address is never prose
        return False
    text = m.group(0)
    if text != text.lower():
        return False
    s, e = m.span()
    if s >= 2 and line[s - 1] in JOIN and line[s - 2].isalnum():
        return False
    if e + 1 < len(line) and line[e] in JOIN and line[e + 1].isalnum():
        return False
    if s >= 1 and e < len(line) and line[s - 1] in "\"'" and line[e] == line[s - 1]:
        return False
    return True


class ScanBudgetExceeded(Exception):
    """Raised by `scan()` when its `deadline` passes MID-FILE (dev #526, public #123)."""


# ⭐ dev #729 / public #157 (jobsearch 0.70.0, design-location-screen.md R1) -- A DELIBERATE, NAMED
# EXCLUSION, NOT A BLIND SPOT. The shipped place table `places/us_places.csv.gz` is the US Census
# Gazetteer places file: tens of thousands of PUBLIC place names. It is outside every
# `ENGINE_FAMILIES` glob, and as a gzip file it is already counted "not readable as UTF-8 text";
# this entry makes the reason a declared fact rather than a side effect of the file's encoding, so
# it holds if the table is ever shipped as plain text, and it is scoped to the PATH, never to a
# string. The reason is the whole justification: a public place name is not personal data, and the
# user's own city appearing in a gazetteer is expected. Everything else is scanned as before -- the
# same city written in a doc, a script or a fixture is still a finding.
#
# ⭐ dev #769 / public #164 (jobsearch 0.76.0, design-channel-catalog.md §8, CC11) -- THE SECOND ENTRY, EXACTLY ONE
# FILE. The shipped channel catalog names investment firms and job boards (a legal person's name is not personal
# data, GDPR Recital 14; every name is published by that organisation on its own site). Opting in to a portfolio
# entry writes the firm's name into the user's own `companies.jsonl`, which is a purity term, so without this
# entry the user's own SessionStart scan would flag the plugin's own file. The pattern has NO wildcard and is
# pinned to this one path by `TestChannelCatalogIsANamedPurityExclusion`; the same names in ANY other shipped
# file are still findings, and `TestChannelCatalogNamesStayInTheCatalog` (R3) proves it over the real published
# set rather than a scratch engine.
NAMED_EXCLUSIONS = (
    ("places/*.csv.gz",
     "the shipped US Census place table (public place names): a city in a gazetteer is not "
     "personal data, even when it is the user's own"),
    ("channel_catalog/channel_catalog.json",
     "the shipped channel catalog: public firm and board names (a legal person's name is not "
     "personal data, GDPR Recital 14); the same names in any other engine file are findings"),
)


def named_exclusion_for(rel):
    """Pure. The `NAMED_EXCLUSIONS` entry that covers `rel` (a path relative to the engine root),
    or None. Path-scoped by construction: only a file under `places/` and ending `.csv.gz`."""
    import fnmatch
    rel = rel.replace(os.sep, "/")
    return next((e for e in NAMED_EXCLUSIONS if fnmatch.fnmatchcase(rel, e[0])), None)


# dev #526 — how many CANDIDATE terms `scan()` tries between two looks at the clock. Small
# enough that one pathological LINE cannot outrun the budget by more than a few hundred regex
# passes; large enough that the clock read is noise next to the regex work.
_DEADLINE_EVERY_TERMS = 128


# ⭐⭐ dev #709 (public #149) — THE SCAN IS CHEAP BECAUSE IT NEVER ASKS A TERM THAT CANNOT MATCH.
#
# The old inner loop was `for line: for kind: for term: re.finditer(<pattern built from term>)`.
# Every term was compiled from source text on every line (Python's own compile cache holds a few
# hundred patterns, so a profile with thousands of terms missed it every time) and searched on
# every line. Measured on this plugin's tracked files with a SYNTHESIZED 3,000-term list: the
# per-term loop costs about one microsecond per (term, line), over 157,000 lines, so 5+ minutes
# of CPU for a CLEAN verdict. `STANDALONE_BUDGET_S` (300) and `hook_step()`'s 8 s slice could
# neither of them finish it: the issue measured 97 of 138 files and 9 of 138.
#
# The two fixes that were tried first, in this order, and why neither is the answer:
#   * ONE COMBINED ALTERNATION per kind (`(?:a|b|c|...)`) compiles once and is exactly right, but
#     `re` has no trie: it tries every alternative at every position. Measured on the same
#     157,601 lines, a 3,000-alternative pattern took 39.6 s, 8x better than the loop and still
#     over the hook's 8 s for ONE file set. It is correct and not enough.
#   * A per-term compile cache fixes the compile half only; the search half is the product.
#
# What is done instead: every term has a FIRST ALPHANUMERIC RUN (`[^\W_]+`, the very character
# class the boundary lookarounds below are built from). A term can only match at a position whose
# boundary lookbehind holds, so that first run must appear in the line as a WHOLE run, compared
# case-insensitively. So a line is cut into its runs once, each run is looked up in a dict from
# folded first-run to term positions, and ONLY the terms that found their first run on that line
# have their (lazily compiled, compiled once) pattern run. The pattern is still the old, exact
# one: this index decides which terms get asked, never what a match is, so every hit, every
# exemption and every ordering is identical to the per-term loop (TestScanIndexIsExact proves it
# line for line against a copy of the old loop). A term with no alphanumeric character at all is
# always asked. The fold below is `lower()` plus the pairs `re` itself treats as equal under
# IGNORECASE; a case this fold does not know would be a MISSED hit, which is why the differential
# test carries non-ASCII terms.
_RUN_RE = re.compile(r"[^\W_]+")
_FOLD_MAP = {
    0x130: "i", 0x131: "i", 0x17f: "s", 0x212a: "k",               # the four ASCII-adjacent ones
    0xb5: "μ", 0x345: "ι", 0x1fbe: "ι", 0x3d0: "β", 0x3f5: "ε",
    0x3d1: "θ", 0x3f0: "κ", 0x3d6: "π", 0x3f1: "ρ", 0x3c2: "σ",
    0x3d5: "φ", 0x1e9b: "ṡ", 0xfb06: "ﬅ", 0x1fd3: "ΐ", 0x1fe3: "ΰ",
}


def _fold(s):
    """Case-fold `s` the way `re.IGNORECASE` compares characters, for the run index only."""
    if s.isascii():
        return s.lower()
    return s.translate(_FOLD_MAP).lower().translate(_FOLD_MAP)


class _CompiledTerms:
    """One scan's term set, compiled ONCE: per kind, the terms in their original order, a dict
    from folded first run to term positions, and the (lazy) patterns. Also the published-identity
    allowance patterns, compiled once."""

    def __init__(self, terms):
        self.kinds = []
        for kind, words in terms.items():
            words = list(words)
            index, always = {}, []
            for pos, w in enumerate(words):
                m = _RUN_RE.search(_fold(w))
                if m is None:
                    always.append(pos)          # no alphanumeric character: always asked
                else:
                    index.setdefault(m.group(0), []).append(pos)
            self.kinds.append((kind, words, index, always, [None] * len(words)))
        self.allow = [re.compile(re.escape(a), re.IGNORECASE) for a in ALLOWANCES]
        self.compiles = len(self.allow)

    def pattern(self, kind_slot, pos):
        pats = self.kinds[kind_slot][4]
        p = pats[pos]
        if p is None:
            # ⭐ IDENTIFIER-AWARE, NOT JUST WORD-BOUNDARY (GitHub #45) and CASE-INSENSITIVE
            # (GitHub #19): see the long comment at the match site in `scan()`.
            p = pats[pos] = re.compile(r"(?<![^\W_])%s(?![^\W_])"
                                       % re.escape(self.kinds[kind_slot][1][pos]),
                                       re.IGNORECASE)
            self.compiles += 1
        return p


_COMPILED_CACHE = {}


def _compiled_terms(terms):
    """The `_CompiledTerms` for `terms`, built once per distinct term set (and allowance set)."""
    key = (tuple((k, tuple(v)) for k, v in terms.items()), tuple(ALLOWANCES))
    ct = _COMPILED_CACHE.get(key)
    if ct is None:
        if len(_COMPILED_CACHE) >= 4:
            _COMPILED_CACHE.clear()
        ct = _COMPILED_CACHE[key] = _CompiledTerms(terms)
    return ct


def scan(path, terms, exempt_sink=None, deadline=None):
    """Scan one file for profile terms; returns `(rel, hits)`, or `(rel, None)` for non-text.

    ⭐⭐ dev #526 (public #123) — `deadline` (a `time.monotonic()` value, or None for unbounded)
    makes the budget bind INSIDE a file. `main()`'s budget used to be checked only BETWEEN files,
    so one file whose scan was slow (many profile terms x many lines — the cost is their
    product) ran to completion no matter what `--budget-s` said: a 3 s budget measured 8.4 s on a
    synthetic 2,500-term profile, and a larger profile or file stretches that without limit. Past
    the deadline this raises `ScanBudgetExceeded`; the caller counts the file as NEVER SCANNED,
    exactly like the files after it. `hook_step()` and the tests call this with no deadline and
    are unchanged.

    ⭐⭐ dev #709 (public #149) — the term set is compiled once and each line is asked only the
    terms whose first alphanumeric run it contains; see the comment above `_RUN_RE`."""
    rel = os.path.relpath(path, ENGINE_ROOT)
    hits = []
    if named_exclusion_for(rel):
        return rel, None          # a NAMED exclusion (see NAMED_EXCLUSIONS): counted, never scanned
    if not os.path.exists(path):
        # A profile need not contain every optional file. This crashed CI on a fixture with no
        # CLAUDE.md while passing locally, because the local pointer resolved a real profile that
        # had one - a gate that depends on the developer's own machine is not a gate.
        return rel, hits
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
    except (OSError, UnicodeDecodeError):
        return rel, None          # not text — the caller counts it as excluded, with a reason
    ct = _compiled_terms(terms)
    tick = 0
    for n, line in enumerate(lines, 1):
        if deadline is not None and time.monotonic() >= deadline:
            raise ScanBudgetExceeded(rel)
        runs = set(_RUN_RE.findall(_fold(line)))
        per_kind = None
        for slot, (kind, words, index, always, _pats) in enumerate(ct.kinds):
            cand = list(always)
            for r in runs:
                found = index.get(r)
                if found:
                    cand.extend(found)
            if cand:
                if per_kind is None:
                    per_kind = []
                per_kind.append((slot, sorted(cand) if len(cand) > 1 else cand))
        if per_kind is None:
            continue
        # Spans that are published identity, so a term inside one is not a finding. Computed only
        # for a line that has a candidate at all.
        allowed = [m.span() for a in ct.allow for m in a.finditer(line)]
        for slot, cand in per_kind:
            kind, words = ct.kinds[slot][0], ct.kinds[slot][1]
            for pos in cand:
                w = words[pos]
                tick += 1
                if (deadline is not None and tick % _DEADLINE_EVERY_TERMS == 0
                        and time.monotonic() >= deadline):
                    raise ScanBudgetExceeded(rel)
                # ⭐⭐ CASE-INSENSITIVE, DELIBERATELY (GitHub #19) — the second near-miss in
                # this exact match. The first missed terms stored as regex source rather than
                # plain text (fixed by `re.escape`, in `_CompiledTerms.pattern`). This one
                # missed a term written in ANY OTHER CASE than the one it happened to be derived
                # in — `_profile_terms()` takes a name exactly as `user.json` capitalises it, so
                # an UPPERCASED source tag elsewhere in the engine (RULEBOOK.md's own
                # knowledge-base convention line names its source with one) never matched, and
                # the scan of that exact file reported CLEAN. `re.IGNORECASE` is the general fix
                # — a term can appear in mixed case too, which no small set of explicit case
                # variants (Title / UPPER / lower) would cover, and generating one is just
                # re-deriving what the flag already does. This gate certifies a repository safe
                # to publish; a case it cannot see is a leak it certifies clean.
                # ⭐ IDENTIFIER-AWARE, NOT JUST WORD-BOUNDARY — GitHub #45.
                #
                # `\b` treats `_` as a word character, so `\bname\b` does NOT match
                # `..._requires_<owner>` or `NEEDS_<OWNER>_HEADER`. Both sat in
                # tracked files while this gate reported CLEAN, because it was matching
                # VALUES and a name had been baked into an IDENTIFIER. Requiring a
                # non-alphanumeric neighbour instead treats `_`, `-`, `.` and `/` as the
                # separators they are, while still refusing to fire inside a longer word.
                # ⭐ dev #342 — this separator-aware match is what makes `_shape_exempt()`'s
                # own join test meaningful: it reuses the exact same neighbour-character
                # definition to tell "joined" from "unjoined". Loosen one without the other
                # and the two stop agreeing on what a boundary is.
                # dev #411 T5 — Unicode-aware boundary: `(?<![^\W_])...(?![^\W_])` treats
                # any Unicode letter/digit as a boundary-breaking neighbour (not just
                # A-Za-z0-9), so `Über` cannot match inside `Überprüfung`, while `_` stays
                # a separator (matches `[^\W_]`'s own exclusion) so dev #45's joined-
                # identifier shape keeps firing. Same character class `_shape_exempt()`'s
                # own join test already uses via `str.isalnum()` (Unicode-aware itself), so
                # the two stay in agreement about what a boundary is.
                for m in ct.pattern(slot, pos).finditer(line):
                    if any(s <= m.start() and m.end() <= e for s, e in allowed):
                        continue      # inside the published publisher identity
                    # dev #411 T2 — a single-token term under 6 characters must match in
                    # Title-case or UPPER to fire; a lowercase/mixed occurrence (e.g. `max`
                    # mid-sentence) no longer counts as a hit, for ANY kind including
                    # `name` (unlike `_shape_exempt()`, which leaves `name` strict).
                    text = m.group(0)
                    if len(w) < 6 and " " not in w and not (text.istitle() or text.isupper()):
                        continue
                    if _shape_exempt(kind, w, m, line):
                        if exempt_sink is not None:
                            exempt_sink.append((n, kind, w, line.strip()[:110]))
                        continue      # dev #342 — exempt by shape, never by term
                    hits.append((n, kind, w, line.strip()[:110]))
                    break
    return rel, hits


# ══════════════════════════════════════════════════════════════════════════════════════════
# dev #709 (public #149) — THE PROGRESS FILE: a scan that is cut short resumes, and one that is
# complete is not repeated for files that did not change.
#
# `hook_step()` slices its scan under `budget_s` because it runs inside a SessionStart hook. It
# used to begin at file zero on EVERY session, so a slice that covered 9 of 138 files covered the
# SAME 9 files every time and the scan could never finish ("resumes next session" was printed and
# was not true). The record below is what makes it true: one entry per engine file, keyed by the
# file's CONTENT HASH, holding that file's hits and exempt matches for the term set the file was
# scanned under. A run reuses an entry whose hash still matches and spends its budget on the
# files that have none, and `min_new=1` guarantees it scans at least one of those, so the covered
# count rises on every run and N slices complete the scan.
#
# ⚠️ AN ENTRY IS ONLY EVER REUSED UNDER THE SAME KEY (`_progress_key()`): the scanner's own source,
# the engine version, the published-identity allowances and the term set. Change any of them and
# the whole file is discarded and the scan restarts: a progress file that survived a changed term
# list would report CLEAN for a leak it had never looked for. An unreadable or malformed file is
# the same as an absent one.
#
# ⭐ The file names no term. A hit is `[line, kind, term_index, text_sha256]` where `term_index`
# points into the SORTED term list of its kind, exactly as the stamp's pervasive fold already
# does; the term list's hash is part of the key, so an index is never read against a different
# list. The text of the matched line is never stored either (it is re-read from the unchanged
# file when a caller needs it).
# ══════════════════════════════════════════════════════════════════════════════════════════
PROGRESS_REL = os.path.join(".jobsearch", "purity-progress.json")
PROGRESS_VERSION = 1


def _file_sha256(path):
    """sha256 of a file's bytes, or None when it cannot be read."""
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _scanner_sha():
    """sha256 of THIS script's source: a change to how matching or exemption works invalidates
    every cached verdict. If the source cannot be read, a random value is returned so that no
    progress file ever matches: a scanner that cannot identify itself must not reuse a verdict."""
    sha = _file_sha256(os.path.abspath(__file__))
    return sha or "unidentified-%s" % os.urandom(8).hex()


def _progress_key(engine_version, terms):
    blob = json.dumps({"progress": PROGRESS_VERSION, "scanner": _scanner_sha(),
                       "engine_version": engine_version, "terms": _terms_hash(terms),
                       "allowances": list(ALLOWANCES)}, sort_keys=True)
    return _sha256_text(blob)


def _load_progress(path, key):
    """The cached per-file records if `path` holds a well-formed progress file for exactly `key`;
    otherwise `{}`, which is a scan from the start."""
    obj = _read_json(path)
    if (isinstance(obj, dict) and obj.get("version") == PROGRESS_VERSION
            and obj.get("key") == key and isinstance(obj.get("files"), dict)):
        return obj["files"]
    return {}


def _save_progress(path, key, records, complete):
    """Best-effort and atomic: a profile that cannot persist state just rescans next time."""
    try:
        _write_json_atomic(path, {"version": PROGRESS_VERSION, "key": key,
                                  "complete": bool(complete), "written": _now_iso(),
                                  "files": records})
        return True
    except OSError:
        return False


class _IncrementalResult:
    """What `_scan_incremental()` produced: `records` (rel -> record) for every COVERED file, in
    scan order, plus how the run went."""

    def __init__(self, terms):
        self.terms = terms
        self.records = {}
        self.order = []             # (path, rel_key) of covered files, in order
        self.uncovered = []         # paths neither reused nor scanned this run
        self.scanned_now = 0
        self.reused = 0
        self.budget_hit = False

    @property
    def partial(self):
        return bool(self.uncovered)


def _hit_rows(path, terms, hits):
    """`[line, kind, term_index, text_sha256]` rows for scan()'s `(n, kind, w, text)` hits."""
    if not hits:
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
    except (OSError, UnicodeDecodeError):
        lines = []
    sorted_terms = {}
    out = []
    for n, kind, w, _text in hits:
        st = sorted_terms.get(kind)
        if st is None:
            st = sorted_terms[kind] = sorted(terms.get(kind, []))
        raw = lines[n - 1] if 0 < n <= len(lines) else ""
        out.append([n, kind, st.index(w) if w in st else -1, _sha256_text(raw)])
    return out


def _scan_incremental(files, base, terms, cached, over_budget=None, min_new=0,
                      need_exempt=False, deadline=None):
    """Cover `files` (absolute paths under `base`) for `terms`, reusing `cached` records whose
    content hash still matches and scanning the rest while `over_budget()` is false. After the
    budget runs out the remaining files are still checked against `cached` (a hash is cheap) but
    never scanned. `min_new` files are scanned regardless of the budget, which is what lets a
    budget smaller than one file still make progress. `need_exempt` requires the record to carry
    its shape-exempt matches (the standalone report prints them); a hook-made record does not, and
    is rescanned for that caller. `deadline` is handed into `scan()` so it binds inside a file."""
    res = _IncrementalResult(terms)
    for path in files:
        rel_key = os.path.relpath(path, base)
        sha = _file_sha256(path)
        rec = cached.get(rel_key)
        if (sha is not None and isinstance(rec, dict) and rec.get("sha") == sha
                and (not need_exempt or rec.get("exempt") is not None)):
            res.records[rel_key] = rec
            res.order.append((path, rel_key))
            res.reused += 1
            continue
        if res.budget_hit or (res.scanned_now >= min_new and over_budget is not None
                              and over_budget()):
            res.budget_hit = True
            res.uncovered.append(path)
            continue
        sink = [] if need_exempt else None
        try:
            if need_exempt or deadline is not None:
                rel, hs = scan(path, terms, exempt_sink=sink, deadline=deadline)
            else:
                rel, hs = scan(path, terms)
        except ScanBudgetExceeded:
            res.budget_hit = True
            res.uncovered.append(path)
            continue
        res.scanned_now += 1
        if hs is None:
            rec = {"sha": sha, "text": False, "path": rel, "hits": [], "exempt": []}
        else:
            rec = {"sha": sha, "text": True, "path": rel, "hits": _hit_rows(path, terms, hs),
                   "exempt": (_hit_rows(path, terms, sink) if need_exempt else None)}
        if sha is not None:
            res.records[rel_key] = rec
        res.order.append((path, rel_key))
    return res


def _materialize(path, terms, rows):
    """Back from stored rows to `(line, kind, term, stripped_text)` for display and exceptions."""
    if not rows:
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
    except (OSError, UnicodeDecodeError):
        lines = []
    out = []
    for n, kind, idx, _sha in rows:
        st = sorted(terms.get(kind, []))
        w = st[idx] if 0 <= idx < len(st) else "?"
        text = lines[n - 1].strip()[:110] if 0 < n <= len(lines) else ""
        out.append((n, kind, w, text))
    return out


# ══════════════════════════════════════════════════════════════════════════════════════════
# dev #411 — hook_step(): the INSTALL-SIDE caller. One scanner (scan()/_profile_terms() above),
# three callers (this hook, the CLI below, and the differential plant in
# scripts/check_shipped_package.py::run_purity_plant()). See
# plugins/jobsearch/docs/design-purity-at-startup.md §2 for the full design; this is a scoped
# build of it (§5.3's build order note in the design; residuals are named in the build's own
# hand-back, not hidden here).
# ══════════════════════════════════════════════════════════════════════════════════════════

# §2.3 — what the term set is derived FROM. `_profile_terms()` MUST iterate exactly this list
# (§6 Q7) so the key (below) and the reader can never drift apart.
TERM_SOURCES = ("user.json", "config.json",
                os.path.join("data", "channels.jsonl"),
                os.path.join("data", "companies.jsonl"),
                os.path.join("data", "messages.jsonl"),
                os.path.join("data", "people.jsonl"))

STAMP_REL = os.path.join(".jobsearch", "purity-check.json")

# §2.4 T3 — a term whose hits span this many distinct files or more is folded into one
# "pervasive" line instead of one line per hit. Threshold and its measurement travel together
# (design §2.4 T3): `Target`/`Reading`/`Mobile` on a hostile synthetic profile produced
# 316/246/32 hits respectively; a real employer leak is a handful of files, not dozens.
PERVASIVE_FILE_THRESHOLD = 6

ASK_ID = "system-engine-purity"


def _sha256_text(s):
    return hashlib.sha256((s or "").encode("utf-8", "replace")).hexdigest()


def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def _write_json_atomic(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)
    os.replace(tmp, path)


def _term_sources_stat(profile):
    out = {}
    for rel in TERM_SOURCES:
        p = os.path.join(profile, rel)
        try:
            st = os.stat(p)
            out[rel] = [st.st_mtime_ns, st.st_size]
        except OSError:
            out[rel] = None
    return out


def _terms_hash(terms):
    blob = json.dumps({k: sorted(v) for k, v in terms.items()}, sort_keys=True)
    return _sha256_text(blob)


def _engine_files_for(engine):
    """Every readable tracked engine file under `engine` — mirrors `_tracked_engine_files()`
    but against an arbitrary engine root, so the hook can run against the installed copy
    (`engine` param) rather than only the module-level ENGINE_ROOT."""
    try:
        out = subprocess.run(["git", "-C", engine, "ls-files"],
                             capture_output=True, text=True, timeout=60, encoding="utf-8")
        if out.returncode == 0 and out.stdout.strip():
            return sorted(os.path.join(engine, p) for p in out.stdout.split("\n") if p.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    found = []
    for dirpath, dirnames, filenames in os.walk(engine):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__")]
        found += [os.path.join(dirpath, f) for f in filenames if not f.endswith(".pyc")]
    return sorted(found)


def _engine_version_of(engine):
    import _engine_version
    return _engine_version.version(engine, "unknown")


# ⭐⭐ dev #710 / public #148 (jobsearch 0.82.1) — THE ANSWER IS PER ENTRY, AND IT IS DURABLE.
#
# An ordinary word that is also a tracked company name, written as a segment of a module constant,
# fires on every run, and no rule on the occurrence's shape may exempt it without exempting dev #45's
# leak (`_shape_exempt()`'s own note). The one list-free judgement that separates the two is the
# user's, and this file already collects it (`not-my-data`). Two things made that answer useless:
# it was keyed on the line NUMBER, so any release that shifted lines asked again; and it was an
# all-or-nothing answer (any resolution but `report` dismissed every open hit), so a user could
# silence a real leak with the same word that silenced the false positive.
#
#   * An entry is answered by id (`h1`, `p1`), through the map the ask was written with. A bare
#     answer is accepted only when exactly one entry is open. Anything else stays OPEN and says why.
#   * A dismissal row written by this version carries `"match": "text"` and matches on
#     (path, kind, text_sha256): quiet until that line's text changes. A row without the marker is a
#     LEGACY row and keeps its exact four-field match, so what an existing profile means does not
#     change and no migration is needed.
#   * The ask shows the line with every profile term masked (`[term]_RETRY_LIMIT = 3`). The term is
#     written nowhere (dev #411): not the stamp, not --json, not the ask, not stdout.
#
# ⚠️ WHERE THE ID MAP LIVES. The design put `id_map` and `engine_version` on the ask row. The asks
# store is a closed schema (`validate_data.py` refuses an unknown key on a row: measured against a
# scratch copy of the tracked fixture), so the map is kept in the stamp (`ask_map`), beside the hits
# and dismissals it resolves against. Same semantics: the ids are read only through the map, and a
# map written for another engine version is not trusted.
ASK_LIST_MAX = 20
MASK = "[term]"
ASK_FORMS = ("`report`, or `not-my-data h1 h3 ...` (only the ids you name), or a bare "
             "`not-my-data` (only when exactly one entry is open)")
ASK_NOTICE_MARK = "Your last answer was not accepted"


def _term_key(salt, kind, term):
    """M3 — the stable, term-free handle of a pervasive entry: sha256(salt + kind + NUL + term).
    The salt is kept in the stamp (`term_salt`); the term itself is never stored."""
    return _sha256_text("%s%s\0%s" % (salt, kind, term))


def _pervasive_fold(hits, terms, threshold=PERVASIVE_FILE_THRESHOLD, salt_getter=None,
                    skip_keys=frozenset()):
    """§2.4 T3 — hits: list of dicts with path/line/kind/term/text_sha256. Returns
    (kept, pervasive) where `pervasive` never names the term — only a stable per-kind index
    into the SORTED term list and (dev #710) a salted `term_key`, so the fold can be reported and
    answered without ever printing the term. `skip_keys` holds (kind, term_key) pairs the user has
    dismissed: such a term is folded away entirely (neither kept nor reported)."""
    by_term = {}
    for h in hits:
        by_term.setdefault((h["kind"], h["term"]), []).append(h)
    kept, pervasive = [], []
    for (kind, term), group in sorted(by_term.items()):
        files = {h["path"] for h in group}
        if len(files) >= threshold:
            key = _term_key(salt_getter(), kind, term) if salt_getter else None
            if key is not None and (kind, key) in skip_keys:
                continue
            index = sorted(terms.get(kind, [])).index(term) if term in terms.get(kind, []) else -1
            entry = {"kind": kind, "term_index": index,
                     "files": len(files), "lines": len(group)}
            if key is not None:
                entry["term_key"] = key
            pervasive.append(entry)
        else:
            kept.extend(group)
    return kept, sorted(pervasive, key=lambda p: -p["lines"])[:5]


def _dismissal_index(dismissed):
    """(text_keys, legacy_keys, pervasive_keys) from the stamp's `dismissed` rows (M1/M3).

    The discriminator is the explicit `match` MARKER, never the presence of `text_sha256`: every
    legacy row already carries a `text_sha256` (since 201a69e2), so keying on that would widen
    every old answer to text-keyed matching without consent. An unmarked row keeps today's exact
    four-field key; a row with an unrecognised marker matches nothing (it asks again)."""
    text, legacy, perv = set(), set(), set()
    for d in dismissed or []:
        if not isinstance(d, dict):
            continue
        m = d.get("match")
        if m == "text":
            text.add((d.get("path"), d.get("kind"), d.get("text_sha256")))
        elif m == "pervasive":
            perv.add((d.get("kind"), d.get("term_key")))
        elif m is None:
            legacy.add((d.get("path"), d.get("line"), d.get("kind"), d.get("text_sha256")))
    return text, legacy, perv


def _hit_dismissed(index, path, line, kind, text_sha256):
    text, legacy, _perv = index
    return (path, kind, text_sha256) in text or (path, line, kind, text_sha256) in legacy


def _term_masker(terms):
    """M4 — `mask(text)` replaces every case-insensitive occurrence of any profile term (ALL kinds,
    and as a bare substring, so `lanterns` cannot leave `lantern` showing) with `[term]`. A final
    backstop re-checks what is left; if a term could still be read, the whole line is withheld.
    The cost is one substring test per term per line, for at most `ASK_LIST_MAX` lines."""
    pairs = []
    for words in terms.values():
        for w in words:
            fw = _fold(w)
            if fw:
                pairs.append((w, fw, not w.isascii()))
    withheld = "[line withheld: a profile term could not be masked]"

    def _readable(seg):
        low = _fold(seg)
        for w, fw, wide in pairs:
            if fw in low or (wide and re.search(re.escape(w), seg, re.IGNORECASE)):
                return True
        return False

    def mask(text):
        low = _fold(text)
        spans = []
        for w, fw, wide in pairs:
            if fw in low or wide:
                spans.extend(m.span() for m in re.finditer(re.escape(w), text, re.IGNORECASE))
        spans.sort()
        merged = []
        for s, e in spans:
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        out, last = [], 0
        for s, e in merged:
            if _readable(text[last:s]):
                return withheld
            out.append(text[last:s])
            out.append(MASK)
            last = e
        if _readable(text[last:]):
            return withheld
        out.append(text[last:])
        return "".join(out)
    return mask


def _masked_line(path, n, mask):
    """The `n`th line of `path`, stripped, term-masked, cut to 120 chars (the cut is AFTER the
    masking, so it can never expose a term)."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
        raw = lines[n - 1] if 0 < n <= len(lines) else ""
    except (OSError, UnicodeDecodeError):
        raw = ""
    return mask(raw.strip())[:120]


def _ask_plan(open_hits, pervasive, masks=None):
    """The listed entries, their printed lines, and the id map the ask is answered through (M2).
    Ids are assigned in the SORTED order of the listed entries: `h1`...`h20` for hits (at most
    `ASK_LIST_MAX`), `p1`... for pervasive entries. A hit beyond the listed ones has NO id."""
    masks = masks or {}
    ordered = sorted(open_hits, key=lambda h: (h["path"], h["line"], h["kind"]))
    listed = ordered[:ASK_LIST_MAX]
    lines_txt, id_map = [], []
    for i, h in enumerate(listed, 1):
        lines_txt.append("    h%d  %s:%s  [%s]  %s"
                         % (i, h["path"], h["line"], h["kind"],
                            masks.get((h["path"], h["line"], h["kind"]), "")))
        id_map.append({"id": "h%d" % i, "path": h["path"], "kind": h["kind"],
                       "text_sha256": h["text_sha256"]})
    more = len(ordered) - len(listed)
    if more > 0:
        lines_txt.append("    ... and %d more not listed; answer the listed ones first and the "
                         "rest are asked again" % more)
    for j, p in enumerate(pervasive, 1):
        lines_txt.append("    p%d  [%s] term #%d matches %d line(s) in %d file(s) — a common "
                         "word, most likely; answering it quiets that term in every file until "
                         "it leaves your profile" % (j, p["kind"], p["term_index"], p["lines"],
                                                     p["files"]))
        id_map.append({"id": "p%d" % j, "kind": p["kind"], "term_key": p.get("term_key")})
    return {"lines": lines_txt, "id_map": id_map, "more": max(more, 0),
            "total": len(open_hits) + len(pervasive)}


def _notice_text(reason):
    return ("%s (%s). Accepted answers: %s. Nothing was dismissed for the part that was not "
            "accepted; this ask stays open." % (ASK_NOTICE_MARK, reason, ASK_FORMS))


def _write_purity_ask(profile, engine_version, plan, notice=None):
    """§2.5(b) — one `asks.jsonl` row, kind=system, stable id, replace-by-id, re-run safe. The
    ask text names id, path:line, kind and the TERM-MASKED line — NEVER the term (dev #411/#710)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _atomic
        asks_path = os.path.join(profile, "data", "asks.jsonl")
        asks = []
        if os.path.exists(asks_path):
            with open(asks_path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        asks.append(json.loads(line))
        body = ("%d engine line(s) contain text matching your profile (jobsearch %s). The "
                "engine must be portable. Nothing below is your data itself — only where a "
                "match sits, with each matched term masked as %s:\n%s\nDecide per entry, then "
                "resolve this ask with ONE of these as the resolution:\n"
                "    report                 the next session start files the file:line list and "
                "the engine version to the public tracker — never the matched text — from a "
                "machine that has `gh`\n"
                "    not-my-data h1 h3 ...  only the entries you name stay quiet, in every "
                "future release, until that line's text changes\n"
                "    not-my-data            no id: accepted only when exactly one entry is open\n"
                "Anything else is not accepted: this ask stays open and tells you why."
                % (plan["total"], engine_version, MASK, "\n".join(plan["lines"])))
        if notice:
            body = _notice_text(notice) + "\n\n" + body
        row = {"id": ASK_ID, "kind": "system",
               "title": "%d engine line(s) match your profile data" % plan["total"],
               "ask": body, "created": _now_iso()[:10], "act_by": None, "opp_id": None,
               "channel_id": None, "resolves_when": None, "resolved_on": None,
               "resolution": None, "trigger_kind": None, "trigger_ref": None, "note": None}
        # A genuinely new scan replaces the row fresh, exactly as system-application-endings does.
        new_asks = [a for a in asks if a.get("id") != ASK_ID] + [row]
        _atomic.write_jsonl(asks_path, new_asks)
    except Exception:
        pass                                      # dev #411 §2.2 — housekeeping never blocks


def _plog(**kw):
    try:
        from _diag import log as _dlog
        _dlog("purity", **kw)
    except Exception:
        pass


def _judge_not_my_data(ids, stamp, engine_version):
    """M2 — decide a `not-my-data [ids]` answer against the stamp, through the ask's own map.
    Returns (accepted_hit_keys, accepted_pervasive_keys, rejected_reasons, whole_reason):
    `whole_reason` is set when NOTHING can be accepted (no map, another engine version, a bare
    answer with more than one entry open); otherwise each bad id is named in `rejected_reasons`
    and the good ones are accepted."""
    amap = stamp.get("ask_map")
    if not isinstance(amap, dict) or not isinstance(amap.get("id_map"), list):
        return [], [], [], "no id map for this ask yet; wait for the next completed scan"
    if amap.get("engine_version") != engine_version:
        return [], [], [], "the engine version changed since this ask was written"
    by_id = {e.get("id"): e for e in amap["id_map"] if isinstance(e, dict)}
    open_hits = [h for h in (stamp.get("hits") or []) if isinstance(h, dict)]
    open_perv = [p for p in (stamp.get("pervasive") or []) if isinstance(p, dict)]
    hit_keys = {(h.get("path"), h.get("kind"), h.get("text_sha256")) for h in open_hits}
    perv_keys = {(p.get("kind"), p.get("term_key")) for p in open_perv}
    if not ids:
        n_open = len(open_hits) + len(open_perv)
        if n_open != 1:
            return [], [], [], ("a bare not-my-data needs exactly one open entry; %d are open — "
                                "name the ids" % n_open)
        ids = [e["id"] for e in amap["id_map"]
               if isinstance(e, dict) and e.get("id")
               and ((e["id"][0] == "h" and (e.get("path"), e.get("kind"), e.get("text_sha256"))
                     in hit_keys)
                    or (e["id"][0] == "p" and (e.get("kind"), e.get("term_key")) in perv_keys))]
        if len(ids) != 1:
            return [], [], [], "the one open entry is not one this ask lists; wait for the next scan"
    acc_h, acc_p, bad = [], [], []
    for tok in ids:
        e = by_id.get(tok)
        if e is None:
            bad.append("unknown id %s" % tok[:12])
        elif tok[0] == "h":
            key = (e.get("path"), e.get("kind"), e.get("text_sha256"))
            if key in hit_keys:
                acc_h.append(key)
            else:
                bad.append("%s is no longer an open entry" % tok)
        else:
            key = (e.get("kind"), e.get("term_key"))
            if e.get("term_key") and key in perv_keys:
                acc_p.append(key)
            else:
                bad.append("%s is no longer an open entry" % tok)
    return acc_h, acc_p, bad, None


def _resolve_purity_ask(profile, engine_version):
    """§2.5 decision table — read the ask's own `resolution` field (no shape change) and act.
    Returns `(changed, unaccepted)`: `changed` is True if it changed the stamp/ask (so the caller
    can re-read before reporting); `unaccepted` is a short reason when the answer was NOT (fully)
    accepted, else None.

    The accepted answers are exactly: `report` (best-effort, scoped: attempted only when `gh` is on
    PATH, else deferred); `not-my-data <ids>` (dismisses only the named ids, through the ask's own
    id map); and a bare `not-my-data` when exactly one entry is open. ⭐ Anything else — a typo, a
    bare `not-my-data` with several open, an unknown id, an answer for another engine version —
    is NOT accepted: `resolved_on` resets to None, the ask is re-shown with the accepted forms
    printed first, and the caller prints one hook line. (This replaces the old
    `resolution != 'report'` branch, which dismissed EVERY open hit on any other word.)"""
    try:
        asks_path = os.path.join(profile, "data", "asks.jsonl")
        if not os.path.exists(asks_path):
            return False, None
        asks = []
        with open(asks_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    asks.append(json.loads(line))
        row = next((a for a in asks if a.get("id") == ASK_ID), None)
        if not row or not row.get("resolved_on"):
            return False, None
        resolution = (row.get("resolution") or "").strip()
        stamp_path = os.path.join(profile, STAMP_REL)
        stamp = _read_json(stamp_path) or {}
        if not resolution:
            _plog(verdict="resolution-unreadable")
            return False, None
        if resolution == "report":
            import shutil as _shutil
            if not _shutil.which("gh"):
                stamp["report"] = {"decided": _now_iso(), "filed": None,
                                   "deferred_reason": "no-gh"}
                _write_json_atomic(stamp_path, stamp)
                _plog(verdict="report-deferred", reason="no-gh")
                return True, None
            return False, None

        parts = resolution.split()
        if parts[0] != "not-my-data":
            acc_h, acc_p, bad, whole = [], [], [], "unrecognised answer"
        else:
            acc_h, acc_p, bad, whole = _judge_not_my_data(parts[1:], stamp, engine_version)
        reason = whole or ("; ".join(bad[:3]) if bad else None)

        dismissed = list(stamp.get("dismissed", []))
        for (path, kind, sha) in dict.fromkeys(acc_h):
            line_no = next((h.get("line") for h in stamp.get("hits", [])
                            if (h.get("path"), h.get("kind"), h.get("text_sha256"))
                            == (path, kind, sha)), None)
            dismissed.append({"path": path, "line": line_no, "kind": kind, "text_sha256": sha,
                              "engine_version": engine_version, "match": "text"})
        for (kind, key) in dict.fromkeys(acc_p):
            dismissed.append({"match": "pervasive", "kind": kind, "term_key": key,
                              "engine_version": engine_version})
        if acc_h or acc_p:
            stamp["dismissed"] = dismissed
            stamp["hits"] = [h for h in stamp.get("hits", [])
                             if (h.get("path"), h.get("kind"), h.get("text_sha256")) not in acc_h]
            stamp["pervasive"] = [p for p in stamp.get("pervasive", [])
                                  if (p.get("kind"), p.get("term_key")) not in acc_p]
            _plog(verdict="dismissed", n=len(dismissed))
        remaining = len(stamp.get("hits", [])) + len(stamp.get("pervasive", []))
        if reason is None and not remaining:
            stamp.pop("ask_map", None)             # consumed: a stale id must not answer again
            _write_json_atomic(stamp_path, stamp)
            return True, None

        # Something is still open (or the answer was not accepted): the ask is re-shown. Force a
        # rescan on this run (the scan reuses unchanged files from the progress file) so the fresh
        # ask carries fresh ids and a fresh map; reset the row NOW so it is open even if that
        # scan cannot finish.
        if reason is None:
            stamp.pop("ask_map", None)
        stamp["sources"] = None
        stamp["terms_sha256"] = None
        _write_json_atomic(stamp_path, stamp)
        if reason is not None:
            import _atomic
            body = row.get("ask") or ""
            if body.startswith(ASK_NOTICE_MARK):
                body = body.split("\n\n", 1)[-1]
            row["ask"] = _notice_text(reason) + "\n\n" + body
            row["resolved_on"] = None
            row["resolution"] = None
            _atomic.write_jsonl(asks_path, [row if a.get("id") == ASK_ID else a for a in asks])
            _plog(verdict="answer-not-accepted")
        return True, reason
    except Exception:
        return False, None


def hook_step(profile, engine, budget_s=8, migrations_verdict="current"):
    """The INSTALL-SIDE caller — `migrate.py --hook`'s seventh (last) envelope (design §2.1).
    Every precondition (§2.2) is checked IN ORDER, each declining with a diag row and exit 0
    semantics (this never raises past its own try). Returns (verdict, lines) — `lines` is
    term-free stdout the caller may print.
    """
    def _decline(code, **extra):
        try:
            from _diag import log as _dlog
            _dlog("purity", verdict=code, **extra)
        except Exception:
            pass
        return code, []

    try:
        # §2.2 row 1
        if migrations_verdict != "current":
            return _decline("migrations-not-settled")
        # §2.2 row 2 — a maintainer checkout never scans on its own initiative; the explicit
        # env exception is what lets the plant (§3.3) and tests drive the hook path deliberately.
        explicit_root = bool(os.environ.get("CLAUDESEARCH_ROOT"))
        if not _is_installed_engine(engine) and not explicit_root:
            return _decline("not-installed")
        # §2.2 row 4 — `profile` must already have been resolved by the CALLER (never
        # `_root.profile_root()` here) — no caller in this module ever calls that itself for
        # the write side.
        if not profile:
            return _decline("no-profile")
        # §2.2 row 3 — BEFORE row 5's profile-shape check, and before any write.
        if _is_tracked_fixture(profile):
            return _decline("tracked-fixture")
        # §2.2 row 5
        if not _looks_like_profile(profile):
            return _decline("no-profile")
        # §2.2 row 6 — the one measurable form of "state does not persist here".
        state_dir = os.path.join(profile, ".jobsearch")
        try:
            os.makedirs(state_dir, exist_ok=True)
            probe = os.path.join(state_dir, ".purity-write-probe")
            with open(probe, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("x")
            os.remove(probe)
        except OSError:
            return _decline("no-persistent-state")

        terms = _profile_terms(profile)
        # §2.2 row 7
        if not terms:
            return _decline("no-terms")

        # §2.2 row 9 — never write under a user's own run.
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import runlock
            if runlock.read() is not None:
                return _decline("store-busy")
        except Exception:
            pass

        engine_version = _engine_version_of(engine)

        # §2.5 decision table — process a PENDING resolution on the ask row BEFORE the
        # stamp-fast-path decision below, so a resolution the user made between sessions is
        # acted on even on a session where nothing else about the engine or profile changed
        # (the common case: the scan itself would otherwise short-circuit as "unchanged" and
        # never look at the ask row again). Re-read the stamp AFTER this, since the resolution
        # step may have just mutated it (dismissed hits, cleared verdict). ⭐ dev #710 — an answer
        # that was not (fully) accepted, or that left entries open, forces a rescan on THIS run
        # (it clears the stamp's fast-path keys), so the re-shown ask is rebuilt with fresh ids.
        _changed, unaccepted = _resolve_purity_ask(profile, engine_version)

        stamp_path = os.path.join(state_dir, "purity-check.json")
        stamp = _read_json(stamp_path) or {}
        engine_real = os.path.realpath(engine)
        src_stat = _term_sources_stat(profile)
        thash = _terms_hash(terms)

        # §2.3 step 1 — the steady state. dev #529 — a PARTIAL stamp must never satisfy this: a
        # partial scan records the SAME engine_version/engine_root/sources a completed one would
        # (nothing about the PROFILE moved, only the scan itself ran out of budget), so without
        # this guard a later call — even one with a far larger budget_s, exactly what
        # `_hook_settled()`'s own retry uses — would silently reuse the unfinished verdict as
        # "unchanged" forever instead of ever finishing the scan. Reproduced: a `budget_s=0` first
        # call ("partial") followed by a `budget_s=120` retry against the SAME profile returns
        # "unchanged", never "hit", even though the collision is still there.
        if (stamp.get("verdict") != "partial"
                and stamp.get("engine_version") == engine_version and stamp.get("engine_root") == engine_real
                and stamp.get("sources") == src_stat):
            return _decline("unchanged")

        # §2.3 step 2 — term set unchanged even though a source's stat moved. Same dev #529 guard:
        # a partial scan's terms_sha256 match is not evidence the SCAN itself ever finished.
        if (stamp.get("verdict") != "partial"
                and stamp.get("terms_sha256") == thash and stamp.get("engine_version") == engine_version
                and stamp.get("engine_root") == engine_real):
            new_stamp = dict(stamp)
            new_stamp["sources"] = src_stat
            new_stamp["scanned_at"] = _now_iso()
            _write_json_atomic(stamp_path, new_stamp)
            return _decline("unchanged-terms")

        # §2.3 step 3 — the scan itself, sliced under budget_s (best-effort: a whole-file pass
        # is atomic here rather than mid-file, which keeps a hit's line count honest).
        #
        # ⭐⭐ dev #709 (public #149) — A SLICE RESUMES, IT DOES NOT RESTART. Every run used to
        # begin at file zero, so a budget that covered 9 of 138 files covered the same 9 every
        # session and the scan never finished. A file's record is reused while its hash holds, and `min_new=1` scans
        # at least one unrecorded file per run, so the covered count rises and the scan completes (`_scan_incremental`).
        t0 = time.time()
        files = _engine_files_for(engine)
        progress_path = os.path.join(state_dir, os.path.basename(PROGRESS_REL))
        progress_key = _progress_key(engine_version, terms)
        res = _scan_incremental(files, engine, terms, _load_progress(progress_path, progress_key),
                                over_budget=lambda: time.time() - t0 > budget_s, min_new=1, need_exempt=True)
        partial = res.partial
        covered = len(res.order)
        resume_from = files.index(res.uncovered[0]) if partial else None
        _save_progress(progress_path, progress_key, res.records, complete=not partial)
        hits_raw = []
        for path, rel_key in res.order:
            rec = res.records.get(rel_key)
            if not rec or not rec.get("text"):
                continue
            sorted_terms = {}
            for n, kind, idx, text_sha in rec["hits"]:
                st = sorted_terms.get(kind)
                if st is None:
                    st = sorted_terms[kind] = sorted(terms.get(kind, []))
                hits_raw.append({"path": rec["path"], "line": n, "kind": kind,
                                 "term": st[idx] if 0 <= idx < len(st) else "?",
                                 "text_sha256": text_sha, "_file": path})
        ordinary = _ow.ordinary_word_terms(res.records.values(), terms)   # dev #1029: set aside, never counted
        hits_raw = [h for h in hits_raw if (h["kind"], h["term"]) not in ordinary]
        dismissed = stamp.get("dismissed", [])
        if not isinstance(dismissed, list):
            dismissed = []
        dindex = _dismissal_index(dismissed)
        # dev #710 — the salt behind every pervasive `term_key`, created the first time a term is
        # actually folded and kept in the stamp from then on (a new one would orphan every
        # pervasive dismissal). Random, so a term_key cannot be recomputed from the stamp alone.
        salt_box = [stamp.get("term_salt")]

        def _salt():
            if not salt_box[0]:
                salt_box[0] = os.urandom(16).hex()
            return salt_box[0]
        kept, pervasive = _pervasive_fold(hits_raw, terms, salt_getter=_salt,
                                          skip_keys=dindex[2])

        open_hits_internal = [h for h in kept
                              if not _hit_dismissed(dindex, h["path"], h["line"], h["kind"],
                                                    h["text_sha256"])]
        # dev #411 §2.3/§2.5 — the TERM ITSELF is written NOWHERE past this point: not in the
        # stamp, not in --json, not in the ask, not on stdout. `open_hits_internal` (which still
        # carries `term`, used only for the pervasive fold and dismissal keying above) never
        # escapes this function; everything downstream uses this stripped shape.
        open_hits = [{"path": h["path"], "line": h["line"], "kind": h["kind"],
                     "text_sha256": h["text_sha256"]} for h in open_hits_internal]

        if partial:
            verdict = "partial"
        elif open_hits or pervasive:
            verdict = "hit"
        else:
            verdict = "clean"

        new_stamp = {
            "engine_version": engine_version, "engine_root": engine_real, "sources": src_stat,
            "terms_sha256": thash, "scanned_at": _now_iso(),
            "files_total": len(files), "files_scanned": covered,
            "resume_from": resume_from, "verdict": verdict, "hits": open_hits,
            "pervasive": pervasive, "dismissed": dismissed, "report": stamp.get("report"),
        }
        if salt_box[0]:
            new_stamp["term_salt"] = salt_box[0]
        plan = None
        if verdict == "hit":
            # dev #710 M2/M4 — the ask is built (and its id map recorded in the stamp) from the
            # SAME entries, so an id can only ever name what this ask listed. Each listed line is
            # shown with every profile term masked.
            mask = _term_masker(terms)
            masks = {}
            for h in sorted(open_hits_internal,
                            key=lambda h: (h["path"], h["line"], h["kind"]))[:ASK_LIST_MAX]:
                masks[(h["path"], h["line"], h["kind"])] = _masked_line(h["_file"], h["line"], mask)
            plan = _ask_plan(open_hits, pervasive, masks)
            new_stamp["ask_map"] = {"engine_version": engine_version, "id_map": plan["id_map"]}
        elif verdict == "partial" and isinstance(stamp.get("ask_map"), dict):
            new_stamp["ask_map"] = stamp["ask_map"]       # still the map of the ask on screen
        _write_json_atomic(stamp_path, new_stamp)

        lines = []
        if unaccepted:
            lines.append("purity ask: answer not accepted (%s); see Your Move" % unaccepted)
        if verdict == "hit":
            _write_purity_ask(profile, engine_version, plan, notice=unaccepted)
            if not unaccepted:
                lines.append("jobsearch: %d engine line(s) match your profile data — see Your "
                             "Move › System & tooling." % (len(open_hits) + len(pervasive)))
        elif verdict == "partial":
            lines.append("jobsearch: purity scan incomplete (%d of %d engine files) — resumes "
                         "next session where this profile's state persists"
                         % (covered, len(files)))

        try:
            from _diag import log as _dlog
            _dlog("purity", verdict=verdict, files=len(files), hits=len(open_hits),
                 pervasive=len(pervasive), partial=partial,
                 kinds=",".join(sorted(terms.keys())))
        except Exception:
            pass

        return verdict, lines
    except Exception as e:                        # noqa: BLE001 — housekeeping must never block
        try:
            from _diag import log as _dlog
            _dlog("purity", verdict="error", reason=type(e).__name__)
        except Exception:
            pass
        return "error", []


def _profile_from_env_or_cwd():
    """dev #411 §2.2 row 4 / #51 — the `--hook` CLI's own profile resolution: EXPLICIT
    `CLAUDESEARCH_ROOT`, or a plain cwd walk. Deliberately never `_root.profile_root()` — that
    function's remembered-pointer fallback (even though gated to installed copies only) is not
    a resolution this design ever wants for the hook path; see the design's #51 disposition."""
    env = os.environ.get("CLAUDESEARCH_ROOT")
    if env:
        return os.path.abspath(env)
    cur = os.path.abspath(os.getcwd())
    while True:
        if _looks_like_profile(cur):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def _run_hook_cli(args):
    engine = ENGINE_ROOT
    profile = _profile_from_env_or_cwd()
    verdict, lines = hook_step(profile, engine, budget_s=8, migrations_verdict="current")
    if args.json:
        stamp = _read_json(os.path.join(profile or "", STAMP_REL)) or {}
        print(json.dumps({"verdict": verdict, "hits": stamp.get("hits", []),
                          "pervasive": stamp.get("pervasive", [])}, sort_keys=True))
    else:
        for line in lines:
            print(line)
        print("purity hook: %s" % verdict)
    return 0


def _run_structure_only():
    """dev #411 §3.2 — the engine-side structural half. Enumerate, count, print coverage; fail
    on an unreadable engine file or a family that vanished in a checkout; NEVER print CLEAN, and
    always print the fixed disclosure so `gates.yml` can assert its continued presence (§6 Q6)."""
    print("ENGINE PURITY — STRUCTURE ONLY (dev #411)")
    print("=" * 78)
    print("  engine : %s" % ENGINE_ROOT)
    empty = [name for name, pat in ENGINE_FAMILIES if not glob.glob(pat)]
    if not ENGINE:
        print("\n  !! THE GATE SCANNED NOTHING — this is a BROKEN GATE, not a clean tree.")
        return 1
    is_checkout = os.path.isdir(os.path.join(ENGINE_ROOT, "tests"))
    if empty:
        if is_checkout:
            print("\n  !! FAMILY MATCHED NOTHING in a checkout: %s" % ", ".join(empty))
            return 1
        print("  note: family matching zero files in this package: %s" % ", ".join(empty))
    excluded, readable = [], []
    for p in ENGINE:
        try:
            with open(p, encoding="utf-8") as fh:
                fh.read(1)
            readable.append(p)
        except (OSError, UnicodeDecodeError):
            excluded.append((os.path.relpath(p, ENGINE_ROOT), "not readable as UTF-8 text"))
    print("  scanned %d of %d tracked engine file(s)  ·  %d excluded  ·  %d family taxonomy"
         % (len(readable), len(ENGINE), len(excluded), len(ENGINE_FAMILIES)))
    if len(readable) + len(excluded) != len(ENGINE):
        print("\n  !! COVERAGE DOES NOT ADD UP — %d scanned + %d excluded != %d tracked."
             % (len(readable), len(excluded), len(ENGINE)))
        return 1
    print("\n  TERM SCAN NOT RUN HERE — it runs on each install at SessionStart (dev #411)")
    return 0


# dev #411 §3.5/§3.2 — `--require-profile` is RETIRED, not narrowed: the only caller was the
# manual pre-publish step this design removes. Checked by hand, before argparse ever sees it, so
# the refusal names dev #411 rather than argparse's generic "unrecognized arguments".
def _refuse_require_profile_if_present(argv):
    if "--require-profile" in argv:
        print("REFUSED: --require-profile is retired (dev #411) — the term scan now runs on "
              "each install at SessionStart, never against a real profile from this checkout. "
              "See plugins/jobsearch/docs/design-purity-at-startup.md.", file=sys.stderr)
        sys.exit(2)


# ⭐⭐ dev #476 (public #117) — THE STANDALONE PATH HAD NO TIME BUDGET AT ALL.
#
# `hook_step()` (§2.3 above) slices its scan under `budget_s` because it runs inside a
# SessionStart hook with a shared 30 s envelope — it MUST return promptly. `main()`'s own scan
# loop, below, is the CLI a person or an unattended daily run invokes directly — it had no
# equivalent. A full scan was re-timed 2026-09-22 at over 600 seconds of high-CPU work before
# exiting cleanly (exit 0, no deadlock). A daily run watching for a shorter window than that has
# no way to tell "still working" from "hung" — and macOS ships no `timeout` binary, so nothing
# outside this process can cap it either. The cap has to come from inside the scan itself.
#
# The default below is HALF that measured 600 s worst case: generous enough that an ordinary
# scan (seconds, not minutes, on this repo's ~130 tracked engine files) never comes close to it,
# but low enough that the scan can self-report "incomplete" and exit before whatever external
# process is timing it reaches the 600 s point that gets logged as a hang. It is a CLI flag,
# not only a constant, because a slower machine or a larger engine tree is a real possibility
# this file cannot predict in advance — `--budget-s` overrides it per invocation.
STANDALONE_BUDGET_S = 300


def main():
    _refuse_require_profile_if_present(sys.argv[1:])
    ap = argparse.ArgumentParser(description="Is a reusable file carrying one person's data?")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--all", action="store_true", help="Audit every class, advisory only.")
    ap.add_argument("--structure-only", action="store_true",
                    help="dev #411 — engine-side half only: enumerate/count/print coverage, "
                         "never the term half. Never prints CLEAN. What the marketplace's own "
                         "release preflight and CI now run in place of --require-profile.")
    ap.add_argument("--hook", action="store_true",
                    help="dev #411 — the CLI entry to hook_step(), the install-side caller "
                         "migrate.py --hook drives directly. For tests and the CI plant.")
    ap.add_argument("--json", action="store_true",
                    help="with --hook: print the stamp's verdict/hits/pervasive as one JSON "
                         "object on stdout (the scanner's RETURN VALUE, never the human print — "
                         "§3.3 #52).")
    ap.add_argument("--budget-s", type=float, default=STANDALONE_BUDGET_S, dest="budget_s",
                    help="dev #476 — time budget in seconds for the term scan below (default "
                         "%(default)s). Exceeding it exits distinctly (3), never as CLEAN (0) — "
                         "see the INCOMPLETE verdict this file prints when it fires. No effect "
                         "on --hook or --structure-only, which have their own budgets.")
    ap.add_argument("--advisory", action="store_true",
                    help="dev #526 — for an UNATTENDED run-start sequence: a scan cut short by "
                         "--budget-s still says so loudly (the CUT SHORT line) but exits 0, so "
                         "an advisory step cannot wedge the run. Real findings still exit 1. "
                         "Without it a cut-short scan exits 3 (dev #476).")
    args = ap.parse_args()
    # dev #526 — the budget clock covers everything main() does from here, term derivation
    # included, and is `time.monotonic()` (never steps backwards with the system clock).
    t_start = time.monotonic()
    # dev #526 — piped (a daily run's log, a harness capture) stdout is block-buffered, so a long
    # scan printed NOTHING until it ended: the "no output for 4.5 minutes" of public #123.
    # Line-buffer it so the header and budget lines land at once. Best-effort: a stream without
    # `reconfigure` (a test's StringIO) is left alone.
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError, OSError):
        pass

    if args.hook:
        return _run_hook_cli(args)

    if args.structure_only:
        return _run_structure_only()

    print("ENGINE PURITY — could another candidate use these files unchanged?")
    print("=" * 78)
    print("  engine : %s" % ENGINE_ROOT)
    print("  profile: %s" % ROOT)

    # ⭐⭐ A SCAN THAT COVERED NOTHING IS A FAILURE, NEVER A PASS. Both halves are required:
    # files to scan, and terms to scan for. Missing either one used to exit 0 — one silently,
    # one with a friendly sentence — which is how this gate stayed green while checking nothing.
    # Report the two conditions SEPARATELY, because they have different causes and different
    # fixes, and a merged message sends you looking in the wrong place.
    # ⭐⭐ THE VACUITY TEST IS "DID IT SCAN ANYTHING", NOT "IS EVERY FAMILY POPULATED".
    #
    # The family list is a taxonomy and a rename-guard; since #45 the files come from
    # enumerating the tree, so an empty family no longer means an empty scan. Conflating
    # the two broke the SHIPPED package: `docs/adr-*.md` are deliberately not published, so
    # on a user's install the `docs` family matches nothing and this gate announced
    # "THE GATE SCANNED NOTHING — this is a BROKEN GATE" while 100 files sat there waiting
    # to be read. A gate that cries broken on every install is one nobody believes.
    #
    # So: nothing to scan is still a hard failure. An empty FAMILY is a note, and only a
    # note, because the coverage line below now measures the thing that actually matters.
    empty = [name for name, pat in ENGINE_FAMILIES if not glob.glob(pat)]
    if not ENGINE:
        print("\n  !! THE GATE SCANNED NOTHING — this is a BROKEN GATE, not a clean tree.")
        print("     No tracked engine file was found under %s." % ENGINE_ROOT)
        print("     Either the engine root above is wrong, or this is not an engine tree.")
        print("     Do NOT read a green run as evidence of anything.")
        return 1
    if empty:
        # ⭐ AN EMPTY FAMILY MEANS DIFFERENT THINGS IN THE TWO TREES, so it is judged
        # against which tree this is. In a CHECKOUT every family should be populated, and
        # one that is not is a stale glob — the rename this guard exists to catch. In a
        # SHIPPED PACKAGE `docs/adr-*.md` deliberately does not ship, so `docs` matching
        # nothing is correct, and failing on it made the gate announce "BROKEN GATE" on
        # every user's install while 100 files sat there waiting to be read.
        #
        # `tests/` never ships, so its presence is the marker for "this is a checkout".
        is_checkout = os.path.isdir(os.path.join(ENGINE_ROOT, "tests"))
        if is_checkout:
            print("\n  !! FAMILY MATCHED NOTHING in a checkout: %s" % ", ".join(empty))
            print("     Every family should be populated here, so a glob has gone stale.")
            return 1
        print("  note: family matching zero files in this package: %s" % ", ".join(empty))

    # ⭐⭐ COVERAGE IS STRUCTURAL, SO IT PRINTS BEFORE THE TERM CHECK AND ON EVERY PATH.
    # Printing it only after terms were found meant CI — which has no profile and returns
    # early — never showed what the gate could see, which is exactly the half CI CAN answer
    # and the half that was broken (#45).
    excluded, readable = [], []
    for p in ENGINE:
        try:
            with open(p, encoding="utf-8") as fh:
                fh.read(1)
            readable.append(p)
        except (OSError, UnicodeDecodeError):
            excluded.append((os.path.relpath(p, ENGINE_ROOT), "not readable as UTF-8 text"))
    print("  scanned %d of %d tracked engine file(s)  ·  %d excluded  ·  %d family taxonomy"
          % (len(readable), len(ENGINE), len(excluded), len(ENGINE_FAMILIES)))
    for rel, why in excluded[:10]:
        print("      excluded: %-44s %s" % (rel, why))
    if len(readable) + len(excluded) != len(ENGINE):
        print("\n  !! COVERAGE DOES NOT ADD UP — %d scanned + %d excluded != %d tracked."
              % (len(readable), len(excluded), len(ENGINE)))
        return 1

    # ⭐⭐ dev #299 — A REACHABLE PROFILE IS NOT THE SAME QUESTION AS A REAL ONE.
    #
    # `--require-profile` exists so a pre-publish run stops rather than certifying a leak check
    # that never ran. But `_profile_terms()` cannot tell "the owner's real profile" from "the
    # tracked, synthetic fixture" — both carry `user.json`/`config.json` and both produce a
    # non-empty term set, so ROOT resolving to `tests/fixtures/profile` used to sail straight
    # into the scan below and report a CONFIDENT verdict computed from synthetic terms:
    #
    #     real profile:     KNOWN EXCEPTIONS — suppressed, NOT resolved · CLEAN · exit 0
    #     fixture profile:  !! 13 STALE KNOWN EXCEPTION(S) — they match nothing and must be deleted
    #
    # Both ran to completion; only one of them was ever asking about real data. The 13
    # `KNOWN_EXCEPTIONS` entries document collisions with the OWNER's real profile terms — the
    # fixture's synthetic terms never produce them, so every one of those exceptions reads as
    # stale against the fixture even though every one is still live against the real profile.
    # Acting on the fixture's answer would delete thirteen load-bearing suppressions and the very
    # next REAL run would fail on the defects they cover — this already happened once, caught
    # only because a second measurement (against the real profile) disagreed.
    #
    # ⚠️ This got MORE dangerous the day `run_shipped.py` shipped (dev #259): its safe-by-default
    # behaviour is to pin `CLAUDESEARCH_ROOT` at exactly this fixture, so the ordinary, sanctioned
    # way to run a shipped script from this checkout now reaches the fixture every time — where
    # before, an unpinned invocation reaching the fixture at all was closer to an accident. An
    # accidental-but-often-right answer became a safe-but-confidently-wrong one.
    #
    # The fix mirrors the existing "no profile at all" discipline one level up: a profile that
    # CANNOT answer the purity/staleness question must say so loudly rather than answer anyway.
    # The structural half above (file coverage) is unaffected — it never depended on WHICH
    # profile resolved, only on the engine tree, so it stays meaningful either way.
    if _is_tracked_fixture(ROOT):
        # ⚠️ THIS MESSAGE SHIPS. Naming a marketplace-only maintainer wrapper here (one that
        # never ships to an install) would be the exact public #73 defect class this same wave
        # fixed elsewhere — a shipped file pointing a reader at something that does not exist on
        # the other end. `CLAUDESEARCH_ROOT` is the one mechanism this instruction can name that
        # is genuinely universal: it is `_root.py`'s own first, always-available resolution step,
        # true for a maintainer checkout and a real installed copy alike.
        print("\n  %d engine file(s) found — structure OK." % len(ENGINE))
        print("  !! NOT CHECKED for real profile data: the resolved profile is the TRACKED,")
        print("     SYNTHETIC FIXTURE (%s)," % ROOT)
        print("     not a real profile. Fixture terms cannot validate KNOWN_EXCEPTIONS staleness")
        print("     or find a real leak — a verdict computed from them would be CONFIDENTLY")
        print("     WRONG, not merely absent (dev #299).")
        print("     To actually check real data, point CLAUDESEARCH_ROOT at the real profile")
        print("     directory. dev #411: the term scan itself now runs on each install at")
        print("     SessionStart, never from this checkout — --require-profile is retired.")
        return 0

    terms = _profile_terms()
    if not terms:
        # No profile on this host — CI, a fresh clone, a container. The question this gate asks
        # ("does an engine file carry THIS person's data?") is genuinely unanswerable, so it must
        # say NOT CHECKED rather than CLEAN. It still ran the structural check above, which is
        # the half that CI can answer and the half that was actually broken.
        print("\n  %d engine file(s) found — structure OK." % len(ENGINE))
        print("  !! NOT CHECKED for profile data: no user.json/config.json reachable from %s"
              % ROOT)
        print("     This is expected in CI. It is NOT a clean result and must not be read as one.")
        return 0

    print("  terms drawn from the PROFILE (never hard-coded here): %s"
          % ", ".join("%s=%d" % (k, len(v)) for k, v in terms.items()))
    print("  time budget for this scan: %ss (--budget-s to change; dev #476)" % args.budget_s)
    total, dirty = 0, []
    fired = set()
    exempt_by_file = {}
    # ⭐⭐ dev #476 — SLICED UNDER A BUDGET, exactly like hook_step()'s §2.3 loop, and for the
    # same reason. dev #526 — and the deadline is handed INTO scan(), so it binds inside a file
    # too. ⭐ dev #709 (public #149) — and a file whose content hash matches its record in the
    # progress file (written by an earlier run of this scan or of the SessionStart hook, under
    # the same scanner, engine version and term list) is not read again; see `_scan_incremental`.
    deadline = t_start + args.budget_s
    progress_path = None
    cached = {}
    progress_key = _progress_key(_engine_version_of(ENGINE_ROOT), terms)
    if _looks_like_profile(ROOT):
        progress_path = os.path.join(ROOT, PROGRESS_REL)
        cached = _load_progress(progress_path, progress_key)
    t_scan = time.monotonic()
    res = _scan_incremental(readable, ENGINE_ROOT, terms, cached,
                            over_budget=lambda: time.monotonic() >= deadline,
                            need_exempt=True, deadline=deadline)
    scan_s = time.monotonic() - t_scan
    partial = res.partial
    resume_index = len(res.order)        # files covered; the rest were NEVER SCANNED
    if progress_path is not None:
        _save_progress(progress_path, progress_key, res.records, complete=not partial)
    scanned = [p for p, _k in res.order]

    # ⭐⭐ dev #710 / public #148 (M5) — THE STANDALONE SCAN HONOURS THE USER'S DISMISSALS, from the
    # SAME root its terms came from (`ROOT`, via `_profile_terms()`), never from a second root. No
    # stamp resolved is stated as NOT READ, never as 0: a count of zero would read as "nobody
    # dismissed anything" when the truth is "this run could not look".
    stamp_doc = _read_json(os.path.join(ROOT, STAMP_REL)) if ROOT else None
    dindex = _dismissal_index(stamp_doc.get("dismissed")) if isinstance(stamp_doc, dict) else None
    quiet_terms = set()
    if dindex is not None and dindex[2] and stamp_doc.get("term_salt"):
        files_by_term = {}
        for _p, rel_key in res.order:
            rec = res.records.get(rel_key)
            if not rec or not rec.get("text"):
                continue
            for _n, kind, idx, _sha in rec["hits"]:
                st = sorted(terms.get(kind, []))
                if 0 <= idx < len(st):
                    files_by_term.setdefault((kind, st[idx]), set()).add(rec["path"])
        for (kind, term), files_ in files_by_term.items():
            if (len(files_) >= PERVASIVE_FILE_THRESHOLD
                    and (kind, _term_key(stamp_doc["term_salt"], kind, term)) in dindex[2]):
                quiet_terms.add((kind, term))
    n_dismissed = n_ordinary = 0
    ordinary = _ow.ordinary_word_terms(res.records.values(), terms)       # dev #1029
    for p, rel_key in res.order:
        rec = res.records.get(rel_key)
        if not rec or not rec.get("text"):
            continue
        rel = rec["path"]
        ex = _materialize(p, terms, rec.get("exempt"))
        if ex:
            exempt_by_file[rel] = ex
        hits = _materialize(p, terms, rec["hits"])
        keep = []
        for h, row in zip(hits, rec["hits"]):
            exc = known_exception_for(rel, h[3])
            if exc:
                fired.add(exc)
            elif dindex is not None and ((h[1], h[2]) in quiet_terms
                                         or _hit_dismissed(dindex, rel, row[0], row[1], row[3])):
                n_dismissed += 1          # the user's own answer; counted below, never silent
            elif (h[1], h[2]) in ordinary:
                n_ordinary += 1           # dev #1029: an ordinary word; counted below, never silent
            else:
                keep.append(h)
        if keep:
            dirty.append((rel, keep)); total += len(keep)
        hits = keep
        if args.verbose and hits:
            print("\n  %s" % rel)
            for n, kind, w, line in hits[:12]:
                print("    %4d  [%s:%s]  %s" % (n, kind, w, line))
    # ⭐ dev #709 — THE TIME IS PRINTED, every run: "the default run completes" is a number, not a claim.
    print("  scan took %.1fs: %d file(s) read, %d unchanged since the last complete scan "
          "(progress file; dev #709)" % (scan_s, res.scanned_now, res.reused))

    # ⭐⭐ dev #476 — LOUD, AND BEFORE ANY "CLEAN"-SHAPED OUTPUT: a budget-exhausted scan must be impossible to
    # mistake for a completed one, so this prints the moment the loop stops early, not in the verdict line.
    if partial:
        print("\n  !! PURITY SCAN INCOMPLETE — budget of %ss exceeded after %d of %d readable "
              "file(s)." % (args.budget_s, resume_index, len(readable)))
        print("     Every finding printed below is real (files actually scanned are never "
              "under-reported).")
        print("     But %d file(s) were NEVER SCANNED this run — raise --budget-s or re-run; a "
              "lack of hits below is NOT a passing verdict." % (len(readable) - resume_index))

    # ⭐⭐ dev #342 — VISIBLE EVERY RUN, RED NEVER: the shape-exempt count prints unconditionally and --verbose
    # names every site, so the trade in `_shape_exempt()`'s docstring is never silent.
    total_exempt = sum(len(v) for v in exempt_by_file.values())
    print("\n  shape-exempt (dev #342): %d lowercase, unjoined single-token match(es) in %d "
          "file(s)" % (total_exempt, len(exempt_by_file)))
    if args.verbose:
        for rel, ex in sorted(exempt_by_file.items()):
            print("\n  %s (shape-exempt)" % rel)
            for n, kind, w, line in ex[:12]:
                print("    %4d  [%s:%s]  %s" % (n, kind, w, line))
    if dindex is None:
        print("  dismissals: NOT READ (no profile stamp resolved)")
    else:
        print("  dismissed (not-my-data): %d match(es), from this profile's own answers (dev #710)"
              % n_dismissed)
    print("  set aside (dev #1029): %d match(es) of %d single-token name(s) the engine writes as an ordinary word "
          "in %d+ files; a company's domain still counts" % (n_ordinary, len(ordinary), _ow.MIN_FILES))

    # ⭐⭐ THE COVERAGE LINE IS THE POINT OF #45. A gate that cannot say what it skipped is a
    # gate whose green run means nothing. scanned + excluded must equal the tracked total, and
    # every exclusion is named on the line above.
    # ⚠️ "Stale" means the file is STILL HERE and the term is GONE — the defect was fixed and
    # the exception outlived it. An exception whose file is absent from the tree under scan is
    # simply not applicable: the throwaway trees the regression tests build contain none of
    # these paths, and judging those as stale made this gate fail against every synthetic tree.
    # ⭐ dev #476 — and an exception whose file was NEVER REACHED because the budget ran out is
    # equally "not applicable" this run, for the identical reason: staleness can only be judged
    # against a file this run actually scanned. Without this, a budget cutoff could report a
    # LIVE exception as stale purely because its file sat past `resume_index` — the same
    # "missing thing reads as empty" shape this whole gate exists to refuse elsewhere.
    scanned_rels = {os.path.relpath(p, ENGINE_ROOT) for p in scanned}
    applicable = [e for e in KNOWN_EXCEPTIONS
                  if os.path.exists(os.path.join(ENGINE_ROOT, e[0]))
                  and (not partial or e[0] in scanned_rels)]
    stale = [e for e in applicable if e not in fired]
    if fired:
        print("\n  KNOWN EXCEPTIONS — suppressed here, tracked as issues, NOT resolved:")
        for path, term, issue, why in sorted(fired):
            print("      #%-4d %s  (%s)" % (issue, path, why))
    if stale:
        # An exception that matches nothing has outlived its defect. Left in place it becomes a
        # permanent blind spot that nobody re-examines, so it fails rather than being ignored.
        print("\n  !! %d STALE KNOWN EXCEPTION(S) — they match nothing and must be deleted:"
              % len(stale))
        for path, term, issue, _why in stale:
            print("      #%-4d %s :: %s" % (issue, path, term))
        return 1

    print("\n  %d ENGINE file(s) carrying profile data · %d marker(s)" % (len(dirty), total))
    if not dirty:
        # ⭐⭐ dev #476 — THE FALSE-NEGATIVE THIS ISSUE EXISTS TO CLOSE. Before this fix, "no hits
        # in what we scanned" and "no hits, full stop" printed the identical CLEAN line — the
        # exact shape that reads a missing thing (the unscanned remainder) as an empty thing (no
        # leak) and reports it as fact. A caller is entitled to conclude from CLEAN (exit 0) that
        # EVERY readable engine file was checked and none matched; from INCOMPLETE (exit 3) only
        # that the files actually scanned (named above) were checked — the rest is unknown, not
        # clean, and must not be treated as a passing run by any script or CI step.
        if partial:
            print("\n  !! INCOMPLETE — budget exhausted before every file was scanned. This is")
            print("     NOT a passing verdict: %d of %d readable file(s) were never checked."
                  % (len(readable) - resume_index, len(readable)))
            print("     Re-run with a larger --budget-s to get a verdict that covers the rest.")
            if args.advisory:
                # dev #526 — an advisory step in an unattended run must always exit 0 so it
                # cannot wedge the run; the line above and these two are the loud part.
                print("\n  ADVISORY: scan CUT SHORT at its %ss budget — exit 0 so the run goes on."
                      % args.budget_s)
                print("     NOT a clean verdict. Run it standalone (default budget %ss) to cover "
                      "the rest." % STANDALONE_BUDGET_S)
                return 0
            return 3
        print("\n  CLEAN. Every agent spec and run prompt is portable.")
        return 0

    for rel, hits in sorted(dirty, key=lambda x: -len(x[1])):
        kinds = {}
        for _n, k, w, _l in hits:
            kinds.setdefault(k, set()).add(w)
        print("    %-46s %3d  %s" % (rel, len(hits),
              " ".join("%s:%s" % (k, ",".join(sorted(v))[:34]) for k, v in kinds.items())))

    print("\n  THE TEST: could another candidate use this file unchanged? If a sentence would be")
    print("  WRONG for them, move the fact to config.json/user.json and point at it instead.")
    print("  RECORD files (docs/incident_archive.md, log.md, focus.md) are EXEMPT by design —")
    print("  they are the history of this search, and genericizing them deletes the evidence")
    print("  a rule rests on.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
