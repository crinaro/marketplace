"""cold_contact: the two writes of cold job mail, `raise_ask` and `settle` (jobsearch 0.97.0, dev #1143 (Q4); docs/design-jobsearch-0.97.0.md 14.1).

A stranger's message that the sweep stored as cold (`join: cold`, `person_id: null`, `mailparts/human.decide`) comes with ONE question, an `asks` row of `kind: suggestion`
with `suggest: "person"` (`reach/asks.contact_row`). This module is the only writer of that row and of the answers to it:

  `raise_ask(row)`                    append the question, under the lock, validator-run, put back byte for byte on a new problem. A row whose id is stored is a no-op
                                      (`exists`): a second sweep of the same window writes nothing.
  `settle(message_id, "add", ...)`    the person says REPLY. In ONE locked write of three stores, judged and rolled back together: the person is added (the stored person
                                      who already has that address is reused, never duplicated), every still-unplaced cold message from that address gets the person's id
                                      (the ONE in-place change a messages row takes here: `person_id` null -> the person, `join` stays `cold`; OURS: nothing in 0.97.0
                                      re-stamped a message before this, so the "re-stamp path" of the design is this function), and the ask resolves `added`.
  `settle(message_id, "ignore", ...)` the person says IGNORE: the ask resolves `ignored`, and the BODY of every still-unplaced cold message from that address is replaced
                                      by `BODY_REMOVED`, its SUBJECT is emptied (`""`, which the row validator accepts and no thread joins) and the ask's text is rewritten without the quoted
                                      subject, in the same locked, judged write (dev #1143 review item 10 and second review item 6: a stranger the person does not want keeps
                                      no text in the profile). The ROWS stay: the store is append-only, a row says a message was received and ignored, and a later `reply` needs the
                                      message the question names. A later message from that address raises no new ask and is counted unlinked.
  `settle(message_id, "add", ...)` after an ignore: TAKEN (review item 10: one false positive no longer ignores a person for good). The person is added, the sender's cold
                                      messages are theirs (their removed bodies stay removed), and the question resolves `added`. The reverse is refused: an `added`
                                      question is never turned into `ignored`.

The sender is never invented: the person row is the one the stranger's own message carries (display name and address), and only the person's `reply` writes it
(`validation/network_rules` says a person row is never SUGGESTED by the strategist; this is not the strategist, it is mail that arrived). Capability module of
`people_mail.py` through `mail_sweep.py`. Python 3.9+, standard library only."""

import re

import _fold
from mailparts import _classes as C
from recording import two_stores
from recording.row_checks import new_problems, validate
from recording.store_files import DEFAULT_WAIT, LockError, _load_or_empty, load, lock_is_held, release_lock, snapshot, take_lock
from reach import asks as RA

EXISTS, ADDED, REFUSED, IGNORED, ALREADY = "exists", "added", "refused", "ignored", "already"
# What an ignored stranger's message body is replaced with (dev #1143 review item 10): a stated placeholder, so the row still says a message was received and is still a
# valid row (a message has a body), and a later `reply` on the question still finds the message it names.
BODY_REMOVED = "(message text removed: you chose to ignore this sender)"


def _locked(why, already_locked, wait):
    """None when the lock is held for this call, else the refusal text."""
    if already_locked:
        return None if lock_is_held() else "--already-locked, but NOBODY holds the run lock"
    try:
        take_lock(why, wait=wait)
    except LockError as e:
        return str(e)
    return None


def _snap(store):
    """The store's bytes before a write; an ABSENT store (a profile that never had an ask) is empty bytes, so a rollback can put it back."""
    return snapshot(store) or b""


def _save(rows_of, before, changed):
    """Save the `changed` stores in order and judge them against what the validator said before. None when they landed, else the refusal (every store is back)."""
    _rc, _o, _e, pre = validate()
    failed = two_stores.save_in_order([(s, rows_of[s]) for s in changed], before)
    if failed:
        return "\n".join(failed)
    rc, _out, _err, post = validate()
    added = new_problems(pre, post) if rc != 0 else []
    if added == []:
        return None
    ok = two_stores.restore_all(before)
    return "a write that introduced %s was refused%s" % ("; ".join(added) if added else "a problem the validator could not name",
                                                        " and put back" if ok else "; ROLLBACK FAILED, " + two_stores.unrecoverable_line(before))


def raise_ask(row, already_locked=False, wait=DEFAULT_WAIT):
    """`(status, text)` of appending the new-contact ask `row`: `added`, `exists` (its id is stored, or an ask for the same sender is already open) or `refused`."""
    why = _locked("people_mail new-contact ask %s" % row.get("id"), already_locked, wait)
    if why:
        return REFUSED, why
    try:
        asks = _load_or_empty("asks")
        if any(a.get("id") == row["id"] for a in asks):
            return EXISTS, "ask %s already recorded" % row["id"]
        if row["sender_address"] in RA.asked_addresses(asks)[0]:
            return EXISTS, "an ask about %s is already open" % row["sender_address"]
        refusal = _save({"asks": asks + [row]}, {"asks": _snap("asks")}, ["asks"])
    finally:
        if not already_locked:
            release_lock()
    return (REFUSED, refusal) if refusal else (ADDED, "ask %s recorded" % row["id"])


def _slug(name, taken):
    """A person id from `name`: lowercase words joined by hyphens, a number appended while the id is taken. A name with no letters is `contact`."""
    base = _fold.id_slug(name) or "contact"                  # dev 1160: a non-ASCII letter kept in its base form
    pid, n = base, 1
    while pid in taken:
        n += 1
        pid = "%s-%d" % (base, n)
    return pid


def _name_of(ask):
    """The new person's name: the sender's display name, else the local part of the address with its separators read as spaces."""
    name = (ask.get("sender_name") or "").strip()
    return name or " ".join(re.split(r"[._+-]+", ask["sender_address"].split("@", 1)[0])).title()


def _person_row(pid, ask, today):
    """The people row of a stranger who wrote: the address is one we RECEIVED from (`verified-received`); nothing else is known and nothing is guessed."""
    return {"id": pid, "name": _name_of(ask), "email": ask["sender_address"], "email_status": "verified-received", "linkedin": None, "company_id": None, "title": None,
            "cadence": None, "status": "active", "merged_into": None, "not_same_as": [], "created": today, "note": None}


def _find(asks, messages, message_id):
    """`(ask, message, refusal)`: the new-contact ask about `message_id` (an open one wins over a resolved one) and the stored message it names."""
    mine = [a for a in asks if RA.is_new_contact(a) and a.get("message_id") == message_id]
    if not mine:
        return None, None, "no new-contact question names message %s (it is not a cold message, or its question was never raised)" % message_id
    ask = sorted(mine, key=lambda a: bool(a.get("resolved_on")))[0]
    msg = next((m for m in messages if m.get("id") == message_id), None)
    if msg is None or msg.get("join") != C.COLD or msg.get("direction") != "inbound":
        return ask, None, "message %s is not a stored cold message" % message_id
    return ask, msg, None


def _add(rows, ask, message_id, today):
    """`(status, lines, changed stores)` of the `add` edit, applied IN PLACE to `rows` (`people`, `messages`, `asks`)."""
    addr = ask["sender_address"]
    have = [p for p in rows["people"] if p.get("status") != "merged" and str(p.get("email") or "").strip().lower() == addr]
    if len(have) > 1:
        return REFUSED, ["%d people on file have the address %s (%s); settle which one it is with `people.py --duplicates` first"
                         % (len(have), addr, ", ".join(p.get("id", "?") for p in have))], []
    changed, lines = [], []
    if have:
        pid = have[0]["id"]
        lines.append("person %s already has %s: reused" % (pid, addr))
    else:
        pid = _slug(_name_of(ask), {p.get("id") for p in rows["people"]})
        rows["people"].append(_person_row(pid, ask, today))
        changed.append("people")
        lines.append("person %s added (%s <%s>)" % (pid, _name_of(ask), addr))
    stamped = [m for m in rows["messages"] if m.get("join") == C.COLD and not m.get("person_id") and C.address_of(m.get("from")) == addr]
    for m in stamped:
        m["person_id"] = pid
    if stamped:
        changed.append("messages")
        lines.append("%d cold message(s) from %s are now %s's" % (len(stamped), addr, pid))
    ask["resolved_on"], ask["resolution"] = today, ADDED
    changed.append("asks")
    return ADDED, lines + ["contact:%s" % pid], changed


def _ignore(rows, ask, today):
    """`(status, lines, changed stores)` of the `ignore` edit, applied IN PLACE to `rows` (`messages`, `asks`): the question resolves `ignored`, and the BODY of every still-unplaced
    cold message from that address is replaced by `BODY_REMOVED` (dev #1143 review item 10: "ignore" is the person saying they do not want this stranger's mail, so their text
    does not stay in the profile). The ROWS stay, for the two reasons the store gives: it is append-only (a row is never removed by a verb that only means "not interested"), and
    a later `reply` needs the message the question names. A message that is already a person's is theirs, not a stranger's, and is not touched."""
    addr = ask["sender_address"]
    gone = [m for m in rows["messages"] if m.get("join") == C.COLD and not m.get("person_id") and C.address_of(m.get("from")) == addr
            and (m.get("body") != BODY_REMOVED or m.get("subject"))]
    for m in gone:
        m["body"], m["subject"] = BODY_REMOVED, ""
    ask["ask"] = RA.contact_text(ask.get("sender_name"), addr)             # the question no longer quotes the stranger's subject (dev #1143 second review item 6)
    ask["resolved_on"], ask["resolution"] = today, IGNORED
    said = "ignored: %s <%s>; the text and subject of %d message(s) from them are removed and the rows stay" % (ask.get("sender_name") or "", addr, len(gone))
    return IGNORED, [said], (["messages"] if gone else []) + ["asks"]


def settle(message_id, action, today, already_locked=False, wait=DEFAULT_WAIT):
    """`(status, lines)` of the person's word on cold message `message_id`: `action` `add` (reply) or `ignore`. `added` or `ignored` when it wrote; `already` when the
    question was settled the same way before (nothing is written, the last line of an `add` is still `contact:<id>`); `refused` otherwise, with the reason and no
    store changed."""
    if action not in ("add", "ignore"):
        return REFUSED, ["unknown action %r (add or ignore)" % action]
    why = _locked("people_mail settle %s" % message_id, already_locked, wait)
    if why:
        return REFUSED, [why]
    try:
        rows = {"people": _load_or_empty("people"), "messages": load("messages"), "asks": _load_or_empty("asks")}
        ask, _msg, refusal = _find(rows["asks"], rows["messages"], message_id)
        if refusal:
            return REFUSED, [refusal]
        done = ask.get("resolution") if ask.get("resolved_on") else None
        if done == ADDED or (done == IGNORED and action == "ignore"):
            pid = next((p["id"] for p in rows["people"] if str(p.get("email") or "").strip().lower() == ask["sender_address"] and p.get("status") != "merged"), None)
            if (action == "add") == (done == ADDED) and (action == "ignore" or pid):
                return ALREADY, ["this question was already settled: %s" % done] + (["contact:%s" % pid] if action == "add" else [])
            return REFUSED, ["this question was already settled as %s; it is not changed" % done]        # `added` is never turned into `ignored`
        if ask.get("resolved_on") and done != IGNORED:
            return REFUSED, ["this question was resolved as %r; it is not reopened" % ask.get("resolution")]
        # an `ignored` question still takes `add` (dev #1143 review item 10): one false positive no longer ignores a person for good; the removed bodies stay removed
        before = {s: _snap(s) for s in ("people", "messages", "asks")}
        if action == "add":
            status, lines, changed = _add(rows, ask, message_id, today)
        else:
            status, lines, changed = _ignore(rows, ask, today)
        if status == REFUSED:
            return REFUSED, lines
        refusal = _save(rows, before, [s for s in ("people", "messages", "asks") if s in changed])
        return (REFUSED, [refusal]) if refusal else (status, lines)
    finally:
        if not already_locked:
            release_lock()
