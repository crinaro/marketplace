#!/usr/bin/env python3
"""
The WATCHER — a frequent, strictly read-only sweep that reports findings to a queue.

WHY THIS EXISTS
---------------
The candidate, 2026-08-02:

    "How do we support the daily check running more often. The issue, I'm interacting in a
     session and it conflicts with another session running. Is there a way to have a global
     (coordinator concept) that's the interactive session and what happens in the daily today
     can run behind the scenes and executes more often and sends a message back to the
     coordinator (long running session)... I could run what's happening in the daily more often
     (say every 2 hours between 7am and 4pm)."

**The conflict is about WRITES, not reads.** Two sessions reading the mailbox is harmless; two
sessions rewriting `data/*.jsonl`, `log.md` and git is what clobbers. So the split is:

    WATCHER (this script, every 2h)   read-only. Finds things. Appends to data/inbox.jsonl.
                                      NEVER writes state, NEVER touches git, NEVER edits the stores.
    COORDINATOR (the interactive      the ONLY writer. Drains the queue, decides, updates the
    session, or a daily run)          JSON, commits.

**A queue file beats a message**, which matters because whether a scheduled-task run can `SendMessage`
a live session is UNVERIFIED (probe P-4, `docs/deployment.md`) and the engine does not depend on it. A file also survives session death, can
be drained hours later, and is idempotent — findings are keyed, so running every two hours does
not produce ten copies of the same alert.

By construction this script cannot conflict with anything: the only file it opens for writing is
`data/inbox.jsonl`, and only in append mode.

WHAT IT WATCHES
---------------
  * new alert-digest roles not already in the pipeline
  * meeting artifacts whose date is in no data/commitments.jsonl row
  * inbound mail from a tracked contact after we last wrote to them (an unrecorded reply)
  * ATS receipts for applications still marked `submitted`

Usage:
    python3 scripts/watch.py                  # sweep and queue findings
    python3 scripts/watch.py --dry-run        # show what it would queue, write nothing
    python3 scripts/watch.py --since 4        # look back N hours (default 3)

Python 3.9+. Standard library only.
"""

import argparse
import datetime
import json
import os
import re
import sys

import os, sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _root import profile_root as _profile_root
import _mailtag as _st

try:
    from mail_client import (
        Mailbox, configured_accounts, decode_header_value, CredentialError, sweep_accounts,
        print_coverage,
    )
except ImportError as exc:  # pragma: no cover
    sys.stderr.write("Run as `python3 scripts/watch.py` from the repo root: %s\n" % exc)
    sys.exit(2)

ROOT = _profile_root()
DATA = os.path.join(ROOT, "data")
INBOX = os.path.join(DATA, "inbox.jsonl")


def load(name):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


# dev #704 / public #154 (R2) — the queue's `key` is `<kind>:<account>:<uid>`. Before 0.66.0 the uid
# was the repr of a bytes object (`alert:a:b'101'`); today it is `101`. `data/inbox.jsonl` is an
# append-only queue the coordinator drains, so it is NOT rewritten by the migration: the old keys
# are normalized when they are READ, and a fresh key is normalized the same way before it is
# compared.
KEY_KINDS = ("alert", "meet", "reply")


def normalize_key(key):
    return _st.normalize_source_tag(key, prefixes=KEY_KINDS)


def existing_keys():
    """Every finding already queued, so a 2-hourly sweep doesn't re-report the same thing. Keys
    are compared NORMALIZED (dev #704): a stored `alert:a:b'101'` and a fresh `alert:a:101` are the
    same finding."""
    keys = set()
    if os.path.exists(INBOX):
        with open(INBOX, encoding="utf-8") as fh:
            for l in fh:
                if l.strip():
                    try:
                        keys.add(normalize_key(json.loads(l).get("key")))
                    except ValueError:
                        pass
    return keys


class Reader(object):
    """Read-only mailbox access. One connection per account, reused.

    ⭐⭐ dev #334 — connections open THROUGH `mail_client.sweep_accounts()` now, not through a
    loop this class runs itself. `open_account()` below IS the `search_one(account)`
    `sweep_accounts()` calls (see `main()`): it opens (or fails to open) exactly one mailbox,
    keeps it in `self.boxes` for `search()` to reuse across every category, and hands back the
    error `sweep_accounts()` needs to write that account's ONE `swept` coverage row. Before this
    fix `__init__` looped over `configured_accounts()` directly — the exact private,
    unrecorded "loop every account, note a failure" copy dev #321 built the shared ledger site
    to retire. `account_errors` is the per-account twin of `errors` (which stays the full,
    possibly-repeated audit trail used for the terminal banner's detail): each account's FIRST
    failure — from opening OR from any later per-category `search()` call — lands there once.
    """

    def __init__(self):
        self.boxes, self.errors, self.account_errors = {}, [], {}

    def open_account(self, acct):
        """search_one(account) for mail_client.sweep_accounts() — see the class docstring."""
        try:
            mb = Mailbox(acct)
            mb.__enter__()
            self.boxes[acct] = mb
            return None
        except CredentialError as exc:
            self._record_error(acct, "%s: %s" % (acct, exc))
            return str(exc)
        except Exception as exc:
            self._record_error(acct, "%s: %s: %s" % (acct, type(exc).__name__, exc))
            return "%s: %s" % (type(exc).__name__, exc)

    def _record_error(self, acct, msg):
        self.errors.append(msg)
        self.account_errors.setdefault(acct, msg)   # first failure per account wins

    def search(self, query, limit=30):
        out = []
        for acct, mb in self.boxes.items():
            try:
                for uid in reversed(mb.search(query)[-limit:]):
                    msg = mb.fetch_headers(uid)
                    if msg is None:
                        continue
                    out.append({
                        "account": acct, "uid": str(uid),
                        "date": decode_header_value(msg.get("Date")),
                        "from": decode_header_value(msg.get("From")),
                        "subject": decode_header_value(msg.get("Subject")),
                    })
            except Exception as exc:
                self._record_error(acct, "%s: %s: %s" % (acct, type(exc).__name__, exc))
        return out

    def close(self):
        for mb in self.boxes.values():
            try:
                mb.__exit__(None, None, None)
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser(description="Read-only watcher; queues findings for the coordinator.")
    ap.add_argument("--since", type=int, default=3, help="Look-back window in hours (default 3).")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    now = datetime.datetime.now()
    opps = load("opportunities.jsonl")
    import touches as _touches                  # ADR-031 B3 — o["_touches"], never nested
    _touches.enrich_opportunities(ROOT, opps)
    seen, findings = existing_keys(), []
    held = _st.held_mail_uids(load("messages.jsonl"))       # dev #1114 (a): a message the store already holds is no "possible reply"

    def add(kind, key, summary, detail=None, opp_id=None, urgency="normal"):
        key = normalize_key(key)
        if key in seen or (kind == "reply" and _st.mail_key_uid(key, KEY_KINDS) in held):
            return
        seen.add(key)
        findings.append({
            "id": "%s-%s" % (now.strftime("%Y%m%dT%H%M"), key[:48]),
            "key": key, "kind": kind, "urgency": urgency,
            "found_at": now.isoformat(timespec="seconds"),
            "opp_id": opp_id, "summary": summary, "detail": detail,
            "status": "pending", "acked_at": None,
        })

    rd = Reader()
    days = max(1, (args.since + 23) // 24)

    # dev #334 — open every configured account's connection through the shared coverage-ledger
    # site: `since_days=days` is the same `newer_than:%dd` window every category search below
    # actually uses. This is now the ONLY place `configured_accounts()` is consulted for this
    # sweep — `sweep_accounts()` calls it internally to build the account list `open_account`
    # (Reader's `search_one`) runs against, and writes one `swept` row per account before any
    # category search below ever runs.
    def search_one(account):
        return [], rd.open_account(account)

    _sweep_results, incomplete = sweep_accounts(search_one, since_days=days, root=ROOT, by="watch")

    # ---- 1. alert digests: roles we may not have -------------------------------
    for m in rd.search('(from:indeed OR from:linkedin OR from:ladders OR '
                       'subject:("new jobs" OR "job alert")) newer_than:%dd' % days, limit=20):
        add("alert", "alert:%s:%s" % (m["account"], m["uid"]),
            "Job-alert digest: %s" % (m["subject"] or "")[:90],
            "from %s | %s" % (m["from"], m["date"]))

    # ---- 2. meeting artifacts not in the commitments store ---------------------
    # dev #93 — This Week is a view of data/commitments.jsonl now; a date is "seen" when any
    # commitment row carries it. meeting_check.py does the full date+who reconciliation; this
    # read-only sweep only needs the date set.
    known_dates = set()
    cp = os.path.join(ROOT, "data", "commitments.jsonl")
    if os.path.exists(cp):
        with open(cp, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        d = str(json.loads(line).get("date") or "")
                    except ValueError:
                        continue
                    if re.match(r"^20\d\d-\d\d-\d\d$", d):
                        known_dates.add(d)
    for m in rd.search('(subject:(Invitation OR "Updated invitation" OR "Appointment booked" OR '
                       '"Event accepted" OR interview) OR filename:ics) newer_than:%dd' % days,
                       limit=20):
        subj = m["subject"] or ""
        # ⭐ SENDER-BASED exclusion, deliberately NOT subject-based. LinkedIn's connection-request
        # notifier sends "You have an invitation", which the Invitation sweep matches — on
        # 2026-08-03 three of four MEETING findings were connection requests, diluting the one
        # queue kind that costs opportunities when it sits. invitations@linkedin.com never sends a
        # calendar invite, and these already appear under `alert`, so nothing is lost.
        # ⚠️ Do NOT narrow this sweep by SUBJECT — CLAUDE.md's hard rule is that a subject line can
        # be weeks stale while the newest message in the thread schedules something tomorrow.
        if "invitations@linkedin.com" in (m["from"] or "").lower():
            continue
        dates = set(re.findall(r"\b(20\d\d-\d\d-\d\d)\b", subj))
        unseen = [d for d in dates if d not in known_dates]
        add("meeting", "meet:%s:%s" % (m["account"], m["uid"]),
            "Meeting artifact: %s" % subj[:90],
            "from %s | %s%s" % (m["from"], m["date"],
                                " | date(s) in no commitment row: %s" % ", ".join(unseen) if unseen else ""),
            urgency="high" if unseen else "normal")

    # ---- 3. inbound mail from a tracked contact we're awaiting ------------------
    awaiting = []
    for o in opps:
        for r in (o.get("_touches") or []):
            if r.get("status") == "sent" and r.get("outcome") == "awaiting" and r.get("to"):
                nm = re.split(r"\(|,", r["to"])[0].strip()
                if len(nm.split()) >= 2:
                    awaiting.append((o, r, nm))
    for o, r, nm in awaiting[:25]:
        for m in rd.search('from:"%s" newer_than:%dd' % (nm, days), limit=5):
            add("reply", "reply:%s:%s" % (m["account"], m["uid"]),
                "POSSIBLE REPLY from %s — row says awaiting" % nm,
                "%s | %s | opp %s" % (m["subject"], m["date"], o["id"]),
                opp_id=o["id"], urgency="high")

    # Block 4 (ATS movement on submitted applications) RETIRED —
    # design-inbound-resolution.md §4.5 (ADR-030). This subject-phrase-only detection had no
    # opp_id, no resolution, and no idempotency beyond a raw inbox key — it is exactly the
    # "company name in the subject" identification ADR-030 rejects. `reconcile.py --ats` is
    # the deterministic sweep now: sender-domain identification, three-tier resolution, and a
    # real write (or a proposed one) rather than a bare inbox finding.

    rd.close()

    print("WATCHER — read-only sweep, %s (window %dh)" % (now.strftime("%Y-%m-%d %H:%M"), args.since))
    print("=" * 74)
    if incomplete:
        # dev #334 — `incomplete` is the shared ledger site's own list (from the `search_one`
        # call above), not a second, independently-collected one; `account_errors` supplies the
        # detailed text for exactly those accounts so the banner keeps its original detail.
        print("!! INCOMPLETE COVERAGE: %s"
              % "; ".join(rd.account_errors.get(a, a) for a in sorted(set(incomplete))))
        print("   Findings below are PARTIAL. Do not read a zero as an absence.")
    # dev #799 — under a connector each account states what its bundle covered (a no-op under
    # gmail-multi); a zero below is read against these lines.
    print_coverage(ROOT, sorted({a for a in rd.boxes} | set(incomplete)), days)
    if not findings:
        print("  Nothing new. (%d finding(s) already queued from earlier sweeps.)" % len(seen))
    for f in sorted(findings, key=lambda x: (x["urgency"] != "high", x["kind"])):
        flag = "⚠️ " if f["urgency"] == "high" else "   "
        print("  %s[%s] %s" % (flag, f["kind"], f["summary"]))
        if f["detail"]:
            print("        %s" % f["detail"][:110])

    if findings and not args.dry_run:
        # APPEND ONLY. This is the single file this script writes, and the reason it
        # cannot conflict with an interactive session or a daily run.
        with open(INBOX, "a", encoding="utf-8", newline="\n") as fh:
            for f in findings:
                fh.write(json.dumps(f, ensure_ascii=False) + "\n")
        print("\n  Queued %d finding(s) -> data/inbox.jsonl" % len(findings))
        print("  The COORDINATOR (your interactive session) drains it:")
        print("      python3 scripts/inbox.py")
    elif findings:
        print("\n  (--dry-run: nothing written)")

    print("\n  This sweep wrote NO state and touched NO git. The coordinator is the only writer.")
    return 1 if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
