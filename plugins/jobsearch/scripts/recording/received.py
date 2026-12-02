"""received: the `received` verb: an inbound message recorded through `messages.append_message`, anchored to a role,
a channel or a person, with the parts jobsearch 0.96.0 added: `--kind invite --commitment` (a calendar invite, anchored from its commitment),
`--read-depth preview|thread` with `--upgrades <id>` / `--distinct`, and `--attachment` / `--attachment-missing`.

Capability module of record.py (an entry point over `recording/`)."""

import os
import re
from journaling.pins import RECORDS_MIGRATION, RECORDS_PIN, require_pin
from journaling.tables import JournalError
from mailparts import attached, depth, invite
from recording import profile_paths as _paths
from recording.common import _validator_module
from recording.ids import mint_inbound_id
from recording.messages import append_message, recorded_as, upgrade_attachments, upgrade_message
from recording.row_checks import _diagnostic_lines, new_problems, validate
from recording.store_files import (
    LockError,
    _load_or_empty,
    find,
    load,
    lock_is_held,
    release_lock,
    restore,
    save_atomic,
    snapshot,
    take_lock,
)
from validation.source_tags import normalize_source_tag
from validation.vocab import MESSAGE_KINDS


_TIMESTAMP_ARG_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$")
NO_ANCHOR = (None, None, None)
USAGE = ("usage: received --opp <opp_id> | --channel <channel_id> | --person <id> "
         "--from <addr> [--to <addr>] --on <ISO ts> --subject <text> "
         "--body-file <path> --source <token> [--medium email] "
         "[--resolves <app_id> --resolved-by req-id|url|company-single] "
         "[--kind invite --commitment <id>] [--read-depth preview|thread [--upgrades <id> | --distinct]] "
         "[--attachment <file>]... [--attachment-missing <name>:<type>[:<state>]]... | "
         "received --upgrades <message-id> --attachment <file> [--as <declared name>]... [--person <id>] [--source <token>] [--on <ISO ts>]   "
         "(a not-fetched attachment, saved later; the row named supplies the rest)")


def _refused(text):
    print("⛔ REFUSED — %s" % text)
    return 1


def _shape_refusal(kind, cid, read_depth, upgrades, distinct, attachments, missing=(), declared=()):
    """The refusal for a contradictory combination of the 0.96.0 flags, or None. Every one is checked before the lock and before any write.
    `--upgrades <id>` with no `--read-depth` is the attachment upgrade (dev #1121): it takes `--attachment` files (each with an optional `--as`)."""
    if upgrades and not read_depth:
        if not attachments or missing or kind or cid or distinct:
            return ("--upgrades without --read-depth thread replaces a `not-fetched` attachment with the file itself: give --attachment <file> and "
                    "drop --kind, --commitment, --distinct and --attachment-missing.")
        return None if len(declared or attachments) == len(attachments) else "--as names the declared file of each --attachment, one per file, in order."
    if declared:
        return "--as belongs to the attachment upgrade (--upgrades <id> --attachment <file>, no --read-depth)."
    if kind and kind not in MESSAGE_KINDS:
        return "--kind for received is one of %s, got %r." % (", ".join(MESSAGE_KINDS), kind)
    if cid and not kind:
        return "--commitment names the commitment an INVITE became; it needs --kind invite."
    if (upgrades or distinct) and read_depth != depth.THREAD:
        return "--upgrades and --distinct belong to --read-depth thread."
    if upgrades and distinct:
        return "--upgrades (the same message) and --distinct (a different one) contradict each other."
    if upgrades and (kind or attachments):
        return "an upgrade replaces body and read_depth only; drop --kind, --attachment and --attachment-missing."
    return None


def _pin_refusal(wanted):
    """The pin refusal for writing a 0.96.0 shape on a profile that has no 0.96.0 pin, or None (design 3, 4 step 1)."""
    try:
        require_pin(_paths.ROOT, "a message's %s" % ", ".join(wanted), RECORDS_PIN, RECORDS_MIGRATION)
    except JournalError as e:
        return str(e)
    return None


def _attachment_entries(files, missing, message_id, copy):
    """`(entries, copied, refusal)`: the `attachments[]` entries for the `--attachment` files and `--attachment-missing` specs. `copy` False checks
    and builds nothing on disk (`--dry-run`); `copied` is what `attached.remove_copies` undoes when the write is refused."""
    connector = attached.configured_connector(_paths.ROOT)
    absent, entries, copied = [], [], []
    for spec in missing:
        e, why = attached.parse_missing(spec, connector)
        if e is None:
            return [], [], why
        absent.append(e)
    for f in files:
        if not os.path.isfile(f):
            attached.remove_copies(_paths.ROOT, copied)
            return [], [], "--attachment %r is not a file" % f
        if copy:
            try:
                e = attached.copy_in(f, _paths.ROOT, message_id)
            except OSError as exc:
                attached.remove_copies(_paths.ROOT, copied)
                return [], [], "could not copy --attachment %r into the profile: %s" % (f, exc)
            copied.append(e)
            entries.append(e)
    return entries + absent, copied, None


def _stamp_commitment(cid, source):
    """Under the caller's lock hold: stamp `source` onto commitment `cid` when its own is empty, validator-run and rolled back (that file only) on a
    new problem. Returns the printable line, or None when nothing needed stamping."""
    rows = load("commitments")
    row = find(rows, cid)
    if row is None or not invite.needs_stamp(row):
        return None
    before = snapshot("commitments")
    pre_rc, _, _, pre_problems = validate()
    row["source"] = source
    save_atomic("commitments", rows)
    rc, out, err, problems = validate()
    if rc != 0:
        added = new_problems(pre_problems, problems)
        if not (pre_rc != 0 and added == []):
            restore("commitments", before)
            return ("  ⚠️ the message WROTE, but stamping commitment %s's source broke the store; rolled back.\n  " % cid
                    + "\n  ".join(_diagnostic_lines(rc, out, err)))
    return "  ✦ commitment %s source stamped %s" % (cid, source)


def _commitment_anchor(cid, opp_id, channel_id, person_id):
    """`((opp_id, channel_id, person_id), None)` taken from commitment `cid` (an invite is anchored to the commitment it became), or `(None, why)`:
    the commitment must resolve, carry an anchor, and agree with an explicit `--person`; `--opp` / `--channel` are the commitment's to give."""
    if opp_id or channel_id:
        return NO_ANCHOR, "--commitment anchors the invite to its commitment's role or channel; drop --opp / --channel."
    commitment = find(_load_or_empty("commitments"), cid)
    if commitment is None:
        return NO_ANCHOR, "--commitment %r resolves to no commitments row." % cid
    anchor, why = invite.anchor_of(commitment)
    if anchor is None:
        return NO_ANCHOR, why
    if person_id and anchor[2] and person_id != anchor[2]:
        return NO_ANCHOR, "--person %r is not commitment %s's person %r." % (person_id, cid, anchor[2])
    return (anchor[0], anchor[1], person_id or anchor[2]), None


def _resolved_opp(app_id, opp_id, channel_id):
    """`(opp_id, None)`: the role the application `app_id` (`--resolves`) belongs to, or `(None, why)` when it resolves to no application or
    contradicts `--opp` / `--channel` (a message cannot point at one role while resolving another's application)."""
    app = find(load("applications"), app_id)
    if app is None:
        return None, "--resolves %r does not resolve to any applications row." % app_id
    derived = app.get("opp_id")
    if opp_id and opp_id != derived:
        return None, ("--opp %r conflicts with --resolves %r's own opp_id %r — a message cannot point at one role while resolving "
                      "another's application." % (opp_id, app_id, derived))
    if channel_id:
        return None, "--resolves names an application (always role-anchored); --channel is refused alongside it."
    return derived, None


def _dry_run_note(row, stored, upgrades, files, missing):
    """What `--dry-run` says would happen (nothing is written, copied or locked)."""
    if upgrades:
        refusal = depth.upgrade_refusal(stored, upgrades, row)
        return "would REFUSE the upgrade: %s" % refusal if refusal else "would upgrade message %s" % upgrades
    _entries, _copied, refusal = _attachment_entries(files, missing, row["id"], copy=False)
    return refusal or ("message already recorded" if recorded_as(row, stored) is not None else "would record message %s" % row["id"])


def _write(row, args, commitment_id):
    """`(rc, text)`: the row through `append_message`; with a commitment, the message and the commitment's source stamp are ONE locked write."""
    if commitment_id is None:
        return append_message(row, already_locked=args.already_locked, wait=args.wait)
    if args.already_locked:
        if not lock_is_held():
            return 1, "  REFUSED — --already-locked, but NOBODY holds the run lock.\n  Take it first (runlock.py --take), or drop the flag."
    else:
        try:
            take_lock("record.py received %s (invite)" % row["id"], wait=args.wait)
        except LockError as e:
            return 1, "  REFUSED — %s" % e
    try:
        rc, text = append_message(row, already_locked=True, wait=args.wait)
        line = _stamp_commitment(commitment_id, row["source"]) if rc == 0 else None
        return rc, text + ("\n" + line if line else "")
    finally:
        if not args.already_locked:
            release_lock()


def _upgrade_attachments(args, message_id, files, declared):
    """`received --upgrades <message-id> --attachment <file>...` (dev #1121): a message recorded with a `not-fetched` attachment can have it saved later.
    Replaces that row's `not-fetched` entry of each file's name with the `saved` one and nothing else (`mailparts.attached.upgrade`); every other case
    refuses and names its reason. The file is copied in first and the copy removed when the upgrade refuses. The row named by `<message-id>` supplies the
    person, source and date (0.96.0 final review F3): `--person`, `--source` and `--on` are optional, and one given must match it. `--as` names
    the declared filename when the saved file's name differs."""
    why = _pin_refusal(["attachments"])
    if why:
        return _refused(why)
    for f in files:
        if not os.path.isfile(f):
            return _refused("--attachment %r is not a file" % f)
    probe = {"person_id": args.person_id_arg, "source": args.source_token, "sent_on": args.on_date}
    if args.dry_run:
        _rows, why = attached.upgrade(_load_or_empty("messages"), message_id, probe,
                                      [attached.missing_entry(d or os.path.basename(f), None, attached.SAVED) for f, d in zip(files, declared)])
        print("  --dry-run: nothing written. (%s)" % ("would REFUSE the attachment upgrade: %s" % why if why
                                                      else "would save %d attachment(s) on message %s" % (len(files), message_id)))
        return 0
    saved = []
    for f, d in zip(files, declared):
        try:
            saved.append(attached.copy_in(f, _paths.ROOT, message_id, declared=d))
        except OSError as exc:
            attached.remove_copies(_paths.ROOT, saved)
            return _refused("could not copy --attachment %r into the profile: %s" % (f, exc))
    rc, text = upgrade_attachments(message_id, probe, saved, already_locked=args.already_locked, wait=args.wait)
    if rc != 0:
        attached.remove_copies(_paths.ROOT, saved)
    print(text)
    return rc


def _same_message(row, stored):
    """The id of a stored row that IS this message under another id: the same normalized source, anchor, person, `sent_on` and body. A role- or
    channel-anchored inbound recorded before 0.96.0 carries a source-only id, and a thread read after an upgrade carries the preview's id; a second
    write of either is this message again, never a new row."""
    key = normalize_source_tag(row["source"])
    for m in stored:
        if (normalize_source_tag(m.get("source")) == key and m.get("sent_on") == row["sent_on"] and m.get("body") == row["body"]
                and all(m.get(k) == row.get(k) for k in ("opp_id", "channel_id", "person_id", "direction"))):
            return m.get("id")
    return None


def cmd_received(args):
    """`record.py received --opp <opp_id> | --channel <channel_id> | --person <person_id>
    --from <addr> [--to <addr>] --on <ISO ts> --subject <text> --body-file <path>
    --source <token> [--medium email] [--resolves <app_id> --resolved-by
    req-id|url|company-single] [--already-locked]`

    design-inbound-resolution.md §2 — the ONE public writer for an INBOUND message
    (ADR-029). `id` is minted from `--source` (`ids.mint_inbound_id`), deterministic, so a
    second write of the same source is idempotent by construction (see `append_message`).
    dev #686: with `--person` alone (no --opp, no --channel) the message anchors on its person
    and the id also folds in `--on`, so two inbounds in one thread are two messages. R4 of
    0.96.0: a role- or channel-anchored inbound whose source is a LinkedIn thread URL folds in
    `--on` and a body hash too, for the same reason. `--body-file`, never `--body`: an ATS body
    is thousands of characters and argv is the wrong place.

    jobsearch 0.96.0 (design 2B): `--kind invite --commitment <cid>` records a calendar invite
    (dev #1122) anchored from its commitment, which gets its empty `source` stamped in the same
    locked write; `--read-depth preview|thread` (dev #1114) says how much was read, and
    `--read-depth thread --upgrades <id>` replaces that stored PREVIEW's body and read_depth
    (the one in-place change a row takes), while a thread read that shares a preview's source,
    person and date appends nothing and prints the candidates unless `--distinct`;
    `--attachment <file>` copies a saved file into `conversations/attachments/<message-id>/`
    and `--attachment-missing <name>:<type>[:<state>]` records one that was not saved (dev
    #1121). Each needs the 0.96.0 pin (`require_pin`), refused otherwise."""
    if args.rest:
        print(USAGE)
        return 2
    attach_upgrade = bool(getattr(args, "upgrades", None)) and not getattr(args, "read_depth", None)   # F3: the row supplies them
    if not args.source_token and not attach_upgrade:
        print("⛔ REFUSED — --source is required — a body with no provenance cannot be "
              "re-verified against the mailbox.")
        return 1
    if (args.on_date or not attach_upgrade) and not _TIMESTAMP_ARG_RE.match(args.on_date or ""):
        print("⛔ REFUSED — --on must be an ISO date or 'YYYY-MM-DD HH:MM[:SS]' timestamp, "
              "got %r" % args.on_date)
        return 1
    if args.opp_id and args.channel_id:
        print("⛔ REFUSED — pass --opp OR --channel, never both.")
        return 1
    kind, cid = getattr(args, "cc_kind", None), getattr(args, "commitment", None)
    read_depth, upgrades = getattr(args, "read_depth", None), getattr(args, "upgrades", None)
    distinct = getattr(args, "distinct", False)
    files, missing = getattr(args, "attachments_in", None) or [], getattr(args, "attachments_missing", None) or []
    declared = getattr(args, "attachments_as", None) or []
    why = _shape_refusal(kind, cid, read_depth, upgrades, distinct, files or missing, missing, declared)
    if why:
        return _refused(why)
    if upgrades and not read_depth:
        return _upgrade_attachments(args, upgrades, files, declared or [None] * len(files))
    opp_id, channel_id, person_id = args.opp_id, args.channel_id, args.person_id_arg
    if cid:
        (opp_id, channel_id, person_id), why = _commitment_anchor(cid, opp_id, channel_id, person_id)
        if why:
            return _refused(why)
    if not opp_id and not channel_id and not args.resolves:
        # dev #686 / public #139 (rule 1a) — a resolving --person is the THIRD anchor: a
        # message to/from a person about no role and no channel belongs to the relationship.
        if not (person_id and find(_load_or_empty("people"), person_id)):
            return _refused("needs an anchor: --opp <opp_id>, --channel <channel_id>, or --person <person_id> naming an existing people record "
                            "(at least one, unless --resolves derives one). A message anchored to nothing is unfindable.%s"
                            % ((" (--person %r resolves to no people record.)" % person_id) if person_id else ""))
    if not args.body_file:
        print("⛔ REFUSED — --body-file is required — an ATS body belongs in a file, never "
              "argv.")
        return 1
    try:
        with open(args.body_file, encoding="utf-8") as fh:
            body = fh.read()
    except OSError as e:
        print("⛔ REFUSED — could not read --body-file %r: %s" % (args.body_file, e))
        return 1
    # `email-reply` is the default: MEDIA is an OUTREACH taxonomy (validate_data.py's own
    # comment) and bare 'email' is legal only for direction='third-party' — an inbound ATS/
    # employer message is a reply-channel event, not a third party, so it needs a real MEDIA
    # value. Checked BEFORE the write (the touched/answered convention) rather than left to the
    # validator's rollback, so a bad --medium refuses immediately with the legal set named.
    medium = args.medium or "email-reply"
    if medium not in _validator_module().MEDIA:
        print("⛔ REFUSED — --medium must be one of %s"
              % ", ".join(sorted(_validator_module().MEDIA)))
        return 1
    if bool(args.resolves) != bool(args.resolved_by):
        print("⛔ REFUSED — --resolves and --resolved-by are required TOGETHER, or not at "
              "all (ADR-030: the tier that matched is recorded).")
        return 1
    wanted = [n for n, on in (("kind", kind), ("read_depth", read_depth), ("attachments", files or missing)) if on]
    if wanted:
        why = _pin_refusal(wanted)
        if why:
            return _refused(why)

    if args.resolves:
        opp_id, why = _resolved_opp(args.resolves, opp_id, channel_id)
        if why:
            return _refused(why)

    # dev #686 / public #139 (P3) and R4 — see `ids.mint_inbound_id`: a person-anchored inbound's id folds in the timestamp, a role- or
    # channel-anchored one with a thread-URL source folds in the timestamp and a body hash, and a mail tag stays source-only.
    mid = mint_inbound_id(args.source_token, args.on_date, body, not opp_id and not channel_id)
    row = {
        "id": mid, "opp_id": opp_id, "channel_id": channel_id,
        "person_id": person_id, "direction": "inbound",
        "medium": medium, "sent_on": args.on_date,
        "from": args.from_addr, "to": args.to_token, "subject": args.subject, "body": body,
        "source": args.source_token, "variant": None, "answers": None,
        "resolves": args.resolves, "resolved_by": args.resolved_by,
    }
    if kind:
        row["kind"] = kind
    if read_depth:
        row["read_depth"] = read_depth
    stored = _load_or_empty("messages")
    row["id"] = _same_message(row, stored) or mid

    # ⭐ public #103's own shape, closed for THIS verb too — `received` is its own
    # early-return branch in main(), reached and returned from before main()'s shared
    # dry-run gate ever runs, exactly like `touched`/`answered` were. Every refusal check
    # above has already run, so this is the same point those two verbs stop at.
    if args.dry_run:
        print("received: %s -> inbound message %s (source=%s)" % (opp_id or channel_id, row["id"], args.source_token))
        print("  --dry-run: nothing written. (%s)" % _dry_run_note(row, stored, upgrades, files, missing))
        return 0

    if upgrades:
        rc, text = upgrade_message(upgrades, row, already_locked=args.already_locked, wait=args.wait)
        print(text)
        return rc
    if read_depth == depth.THREAD and not distinct and recorded_as(row, stored) is None:
        cands = depth.candidates(stored, row["source"], person_id, args.on_date)
        if cands:
            print("\n".join(depth.candidate_lines(cands)))
            return 1
    copied = []
    if (files or missing) and recorded_as(row, stored) is None:
        entries, copied, refusal = _attachment_entries(files, missing, row["id"], copy=True)
        if refusal:
            return _refused(refusal)
        row["attachments"] = entries
    rc, msg = _write(row, args, cid)
    print(msg)
    if rc == 0:
        print("received: %s -> inbound message %s recorded (source=%s)"
             % (opp_id or channel_id, row["id"], args.source_token))
    elif copied:
        attached.remove_copies(_paths.ROOT, copied)
    return rc
