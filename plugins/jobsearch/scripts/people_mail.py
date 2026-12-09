#!/usr/bin/env python3
"""people_mail.py -- the deterministic human-mail sweep (jobsearch 0.97.0, dev 1135 and dev 1140; docs/design-jobsearch-0.97.0.md 3.7).

    python3 scripts/people_mail.py [--days N] [--mailbox ADDRESS] [--dry-run]

For each configured mailbox it reads the examined window (IMAP through `mail_client.Mailbox`, a connector through the kept bundle the model fetched
and `mail_ingest.py ingest` accepted), classifies EVERY message (`mailparts/_classes.classify`: receipt, alert, meeting, human, other; the display name
is never read), joins the human ones to a person and a role (`mailparts/human.decide`: address, thread, company domain), STORES the joined ones in
`messages.jsonl` through `recording.outbound.harvest_write` (idempotent on the mail tag: a second sweep writes nothing), COUNTS and names the rest,
and writes one `swept` row carrying the counts, and (B10) the LinkedIn notification emails it saw (`counts.linkedin`, `mailparts/linkedin_notices.py`), the fallback of the LinkedIn message check. Nothing here asks a model "is this a person?".

`swept ok` is printed only for a window that was read; a connector mailbox prints `swept ok (connector bundle, completeness as fetched)`, because
the bundle is what the model fetched. A mailbox the run could not read prints `NOT SWEPT (<reason>)` and writes `ok: false`; a configured mailbox is
never left out of the output. A human message that joins nothing is counted and named, never stored (the engine does not copy a person's unrelated
mail into the profile), EXCEPT cold job mail (dev #1143 (Q4), design 14.1): a stranger's message that is job-related (`_classes.is_job_related`: recruiter context only, a closed role phrase or a link to an applicant-tracking or job host) and has no bulk signal is stored with
`join: cold` and no person, with ONE `asks` question per sender address (`reach/asks.contact_row`), counted as `cold`. Exit 0 every mailbox swept, 1 any NOT SWEPT or
a refused write, 3 the profile is not pinned to 0.97.0 or the run lock is held by another run. `--dry-run` classifies and prints, and writes no message and no
`swept` row.

    python3 scripts/people_mail.py --settle <message id> [--ignore]     # `/jobsearch:reply message:<id>`: add the cold sender as a contact (default), or ignore them

Python 3.9+, standard library only."""

import argparse
import datetime
import json
import os
import sys
from email.utils import parseaddr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _root
from _mailtag import normalize_source_tag
from mail_client import (BundleError, ConnectorNotSelected, CredentialError, GMAIL_MULTI, Mailbox, _classify_failure, body_text,
                         configured_accounts, decode_header_value, header_date, lookback_days, selected_connector)
from mailparts import _classes as C
from mailparts import human as H
from mailparts import linkedin_notices as LN
from pursuits.app_endings import ended_because
from reach import asks as RA
from recording import mail_sweep as W

FLOOR_DAYS = 3
QUERY = "newer_than:%dd -in:sent"
STORES = ("people", "companies", "opportunities", "involvements", "messages", "channels", "asks")     # `applications` is read by name in `build_world`


def _rows(root, name):
    """The rows of `data/<name>.jsonl`; an absent file is empty."""
    try:
        with open(os.path.join(root, "data", name + ".jsonl"), encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    except OSError:
        return []


def _load(root):
    """`{store: rows}` for the stores a decision reads; an absent file is empty."""
    return {name: _rows(root, name) for name in STORES}


def build_world(root, stores, ctx):
    """The `human.World` over the stores `_load` read and the applications store (`data/applications.jsonl`, read by file name as its other
    readers do: the promoted store, never the retired nested `opportunity["applications"]` array; an absent file is empty)."""
    apps = _rows(root, "applications")
    return H.build_world(stores["people"], stores["companies"], stores["opportunities"], apps, stores["involvements"], stores["messages"],
                         list(ctx.configured) + list(ctx.derived), ended_because, stores.get("asks", ()))


def _config(root):
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _context(cfg, stores, accounts):
    """The `Ctx` every message of this run is classified under: ONE configured list, ONE derived list (`derived_sender_domains`), the status phrases,
    the channels' alert senders, and the candidate's own mailboxes."""
    configured = list(((cfg.get("ats") or {}).get("receipt_sender_domains")) or [])
    alerts = [c["alert_sender"] for c in stores["channels"] if c.get("alert_sender") and c.get("relationship_status") != "retired"]
    return C.Ctx(configured, C.derived_sender_domains(stores["messages"]), C.status_phrases(cfg), alerts, accounts)


def _fields(msg, imap):
    """The classification input of a mail message. Headers are exposed only on the IMAP route, so `Auto-Submitted` is None (no signal) for a connector."""
    has_cal = any((p.get_content_type() or "").lower() == "text/calendar" or (p.get_filename() or "").lower().endswith(".ics") for p in msg.walk())
    try:
        body = body_text(msg, limit=8000) or ""
    except Exception:                                  # noqa: BLE001 - an unreadable body is an empty one, never a crash of the sweep
        body = ""
    return {"from": decode_header_value(msg.get("From")), "subject": decode_header_value(msg.get("Subject")), "body": body,
            "auto_submitted": (msg.get("Auto-Submitted") or "") if imap else None, "has_calendar": has_cal,
            "bulk": C.has_bulk_signal(msg.get("List-Unsubscribe"), msg.get("Precedence"))}      # read WHEN PRESENT on either route: a header the message carries is never ignored


def _sent_on(msg):
    d = header_date(msg)
    return d.astimezone().strftime("%Y-%m-%d %H:%M") if d else datetime.date.today().isoformat()


def _row(account, uid, msg, f, dec):
    """The `messages` row of a stored message: an inbound email reply, `join` (and `sender_class` when judged unverified) recorded."""
    source, on = "gmail:%s:%s" % (account, uid), _sent_on(msg)
    body = f["body"].strip() or "(no text in the message; subject: %s)" % f["subject"]
    row = {"id": W.message_id(source, on, body, not dec.opp_id and not dec.channel_id), "opp_id": dec.opp_id, "channel_id": dec.channel_id,
           "person_id": dec.person_id, "direction": "inbound", "medium": "email-reply", "sent_on": on, "from": f["from"],
           "to": decode_header_value(msg.get("To")), "subject": f["subject"], "body": body, "source": source, "variant": None, "answers": None,
           "resolves": None, "resolved_by": None, "join": dec.join}
    if dec.sender_class:
        row["sender_class"] = dec.sender_class
    return row


def _read(account, days):
    """`(messages, frm, through, basis)` of one mailbox's examined window, `messages` as `(uid, message)`. Raises when it cannot be read or a connector
    window is not provably complete."""
    connector = selected_connector()
    with Mailbox(account) as mb:
        cov = mb.coverage(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days))
        if cov.ok_from is None:
            raise BundleError("the fetched bundle does not cover the window (not exhausted, or it stops short of it)")
        msgs = [(uid, mb.fetch_full(uid)) for uid in mb.search(QUERY % days)]
    return [(u, m) for u, m in msgs if m is not None], cov.ok_from, cov.through, "imap-window" if connector == GMAIL_MULTI else "connector-bundle"


def _stamp(d):
    return d.astimezone().strftime("%Y-%m-%dT%H:%M")


def sweep_mailbox(root, account, days, ctx, world, held, locked, dry):
    """One mailbox: `(lines, ok)`. Reads, classifies, writes the joined human mail and the `swept` row, and returns the lines to print."""
    imap = selected_connector() == GMAIL_MULTI
    try:
        msgs, frm, through, basis = _read(account, days)
    except (CredentialError, BundleError, ConnectorNotSelected, RuntimeError, OSError) as exc:
        reason = H.not_swept_reason(account, str(exc))
        if not dry:
            W.write_swept(root, account, None, None, False, reason=_classify_failure(str(exc)))
        return [H.not_swept_line(account, reason)], False
    decisions, names, missing, lines, refused, wrote, notices = [], [], [], [], [], 0, []
    for uid, msg in msgs:
        f = _fields(msg, imap)
        dec = H.decide(f, ctx, world, _sent_on(msg)[:10])
        decisions.append(dec)
        note = LN.linkedin_notice(f, "gmail:%s:%s" % (account, uid), _sent_on(msg))      # LinkedIn's own notification email: the fallback signal of the message check (B10, design 3.10)
        if note:
            notices.append(note)
        if dec.kind == C.HUMAN and dec.fate == H.UNVERIFIED:
            lines.append(H.unverified_line(C.address_of(f["from"])))
        elif dec.fate == H.UNLINKED:
            names.append(decode_name(f["from"]))
            missing.extend(m for m in (dec.company,) if m and m not in missing)
        elif dec.fate == H.STORED:
            row = _row(account, uid, msg, f, dec)
            if normalize_source_tag(row["source"]) not in held and not dry:
                status, out = W.write_message(row, locked)
                held.add(normalize_source_tag(row["source"]))
                wrote += status == "added"
                if status == "refused":
                    refused.append(out)
                    continue
            if dec.join == C.COLD:                               # dev #1143 (Q4): one question per sender, raised in the pass that stored the message
                extra, bad = _cold_question(row, f, world, locked, dry)
                lines.extend(extra)
                refused.extend(bad)
    counts = dict(H.tally(decisions), basis=basis, linkedin=notices)      # `[]` is a sweep that checked and saw none: not the same row as no sweep
    if refused:
        return [H.not_swept_line(account, "a store write was refused: %s" % refused[0].strip())], False
    if names:
        lines.insert(0, H.unlinked_line(names, missing))
    if not dry:
        W.write_swept(root, account, frm, through, True, source="connector-bundle" if basis == "connector-bundle" else None,
                      counts=counts)
    head = H.sweep_line(account, _stamp(frm), _stamp(through), counts) + (" (wrote %d new row(s))" % wrote if wrote else "")
    return [head + (" [dry run: nothing written]" if dry else "")] + lines, True


def _cold_question(row, f, world, locked, dry):
    """`(lines, refusals)` for one stored cold message (design 14.1, dev #1143 (Q4)): the ask about its sender, raised once per address (`world.needs_ask`: none open,
    none ignored) and the line that names it with both settling commands. A dry run counts the question and writes none. An ask that was refused is reported, so the
    sweep is not `ok` and the next one retries it (the message is already held, the ask is not)."""
    addr = C.address_of(f["from"])
    if not world.needs_ask(addr):
        return [], []
    world.note_asked(addr)
    ask = RA.contact_row(row["id"], parseaddr(f["from"])[0] or None, addr, f["subject"], datetime.date.today().isoformat())
    if not dry:
        status, text = W.write_contact_ask(ask, locked)
        if status == "refused":
            return [], [text]
    return [H.new_contact_line(decode_name(f["from"]), addr, row["id"])], []


def decode_name(header):
    """The sender's display name for the unlinked line (a PRINTED name only: nothing is classified on it), else its address."""
    name, addr = parseaddr(header or "")
    return name or addr or "(unknown sender)"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Classify, join and store the human mail of each configured mailbox; one `swept` row with counts.")
    ap.add_argument("--days", type=int, default=0, help="window floor in days (default: the ledger's lookback, at least %d)" % FLOOR_DAYS)
    ap.add_argument("--mailbox", help="sweep only this mailbox")
    ap.add_argument("--dry-run", action="store_true", help="classify and print; write no message and no swept row")
    ap.add_argument("--settle", metavar="MESSAGE_ID", help="no mailbox is read: settle the new-contact question about a stored cold message (`/jobsearch:reply message:<id>`): "
                    "add the sender as a contact, and with --ignore ignore them instead")
    ap.add_argument("--ignore", action="store_true", help="with --settle: resolve the question `ignored` (the sender's message text and subject are removed, the rows stay; a later reply still adds them)")
    args = ap.parse_args(argv)
    if args.ignore and not args.settle or args.settle and args.dry_run:
        ap.error("--ignore goes with --settle <message id>, and --settle writes, so it takes no --dry-run")
    root = _root.profile_root()
    refusal, locked = W.ready(root, args.dry_run)
    if refusal:
        print(("NOT SETTLED: " if args.settle else "NOT SWEPT: ") + refusal)
        return 3
    if args.settle:
        status, lines = W.settle_contact(args.settle, "ignore" if args.ignore else "add", datetime.date.today().isoformat(), locked)
        print("\n".join(lines))
        return 1 if status == "refused" else 0
    accounts = [args.mailbox] if args.mailbox else configured_accounts()
    if not accounts:
        print("NOT SWEPT: no mailbox is configured")
        return 1
    stores, cfg = _load(root), _config(root)
    ctx = _context(cfg, stores, configured_accounts())
    world = build_world(root, stores, ctx)
    held = {normalize_source_tag(m.get("source")) for m in stores["messages"] if m.get("source")}
    ok = True
    for account in accounts:
        try:
            lines, good = sweep_mailbox(root, account, lookback_days(root, account, args.days or FLOOR_DAYS, by=W.BY), ctx, world, held, locked,
                                        args.dry_run)
        except W.REFUSED_ERROR as exc:
            lines, good = [H.not_swept_line(account, str(exc))], False
        print("\n".join(lines))
        ok = ok and good
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
