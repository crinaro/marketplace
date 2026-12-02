"""attached: a mail message's attachments as files in the profile (jobsearch 0.96.0, dev #1121; design 2B.3).

Before 0.96.0 an attachment was a filename in a body: nothing saved, extracted or linked it, so a document sent ahead of a call was never read.
`record.py received --attachment <file>` copies a file the mail connector already saved into `conversations/attachments/<message-id>/<safe name>`
and the `messages` row records `{filename, content_type, size, sha256, path, state}` (`entry`); `--attachment-missing` records one that was not
saved, `not-fetched` (the run saw it and did not fetch it: loud, call prep lists it) or `not-fetchable` (this connector has no attachment-read
tool). Which state a connector gives is `CONNECTOR_ATTACHMENTS`, keyed by the configured mail client (`communications.mail_connector`).

A filename is untrusted input (RFC 2183 `filename` is whatever the sender wrote): `safe_name` keeps the basename only, `[A-Za-z0-9._-]`, at most
120 characters, and a name that collides with a file already in the message's directory gets a `-<n>` suffix. The saved path is always built
from the sanitised name under the attachments directory, never from the declared one.

Capability module of record.py and mailparts/prep_inputs.py. Python 3.9+, standard library only."""

import hashlib
import json
import mimetypes
import os
import re
import shutil

import _tree
from _mailtag import normalize_source_tag
from _message_vocab import ATTACHMENT_STATES

SAVED, NOT_FETCHED, NOT_FETCHABLE = ATTACHMENT_STATES
MAX_NAME = 120
FALLBACK_NAME = "attachment"
# What each mail client's connector gives an attachment the run chooses not to (or cannot) save. `fetchable` means the connector publishes a
# read tool that returns a saved path, so a missing one is `not-fetched`. Each row is written to the connector's published contract and is
# rewritten from that connector's own listing when it changes (docs/design-jobsearch-0.96.0.md 2B.3; spec/mail_connector_contracts.json).
CONNECTOR_ATTACHMENTS = {
    "gmail-multi": "fetchable",          # `gmail_get_attachment` returns a saved path
    # UNDETERMINED: Superhuman publishes `get_attachment` (guard_mail_scope.CLAUDE_SUPERHUMAN_TOOL_NAMES), and its return shape is unread.
    # Until it is, the run records `not-fetched` (loud: call prep chases it), never `not-fetchable`, which would claim it cannot be done.
    "claude-superhuman": "fetchable",
    "claude-gmail": "not-fetchable",     # no attachment-read tool in the published list
    "claude-m365": "not-fetchable",
    "claude-fastmail": "not-fetchable",
}
DEFAULT_CONNECTOR = "gmail-multi"


def configured_connector(root):
    """`communications.mail_connector` from `<root>/config.json`, or the default when absent or unreadable (a table lookup, never a refusal)."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            value = ((json.load(fh).get("communications") or {}).get("mail_connector"))
    except (OSError, ValueError, AttributeError):
        value = None
    return value if value in CONNECTOR_ATTACHMENTS else DEFAULT_CONNECTOR


def missing_state(connector):
    """The state an attachment that was not saved takes under `connector`: `not-fetched` when the connector can fetch it, else `not-fetchable`.
    A connector the table does not name is `not-fetched`, never a claim that it cannot be fetched."""
    return NOT_FETCHABLE if CONNECTOR_ATTACHMENTS.get(connector) == "not-fetchable" else NOT_FETCHED


def safe_name(declared):
    """The file name an attachment is stored under: the basename of `declared` (either separator), every character outside `[A-Za-z0-9._-]`
    replaced by `_`, leading dots stripped (no hidden or dot-only name), at most 120 characters keeping the extension; `attachment` if nothing is left."""
    base = re.split(r"[\\/]", str(declared or ""))[-1]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", base).lstrip(".")
    if len(name) > MAX_NAME:
        stem, ext = os.path.splitext(name)
        name = stem[:MAX_NAME - len(ext)] + ext if len(ext) < MAX_NAME else name[:MAX_NAME]
    return name or FALLBACK_NAME


def unique_name(name, taken):
    """`name`, or `<stem>-<n><ext>` (n from 1) when `name` is in `taken`."""
    if name not in taken:
        return name
    stem, ext = os.path.splitext(name)
    n = 1
    while "%s-%d%s" % (stem, n, ext) in taken:
        n += 1
    return "%s-%d%s" % (stem, n, ext)


def entry(filename, content_type, size, sha256, path, state):
    """One `attachments[]` entry, in `ATTACHMENT_KEYS` order."""
    return {"filename": filename, "content_type": content_type, "size": size, "sha256": sha256, "path": path, "state": state}


def missing_entry(filename, content_type, state):
    """The entry for an attachment that was not saved (`path`, `size` and `sha256` null)."""
    return entry(filename, content_type, None, None, None, state)


def directory(root, message_id):
    """The directory a message's saved attachments live in: `<root>/conversations/attachments/<message-id>`. The id is sanitised the same way a
    name is: a message id is a source hash or a minted name, never a path, and this refuses to let it be one."""
    return os.path.join(root, _tree.rel("attachments"), safe_name(message_id))


def copy_in(src, root, message_id, declared=None):
    """Copy the file `src` into the message's attachments directory under `safe_name(declared or basename(src))` and return its `saved` entry.
    The stored `filename` is the name as declared; the stored `path` is profile-relative, `/`-separated, and built from the sanitised name only."""
    declared = declared or os.path.basename(src)
    dest_dir = directory(root, message_id)
    os.makedirs(dest_dir, exist_ok=True)
    name = unique_name(safe_name(declared), set(os.listdir(dest_dir)))
    dest = os.path.join(dest_dir, name)
    digest = hashlib.sha256()
    with open(src, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    shutil.copyfile(src, dest)
    rel = "/".join((_tree.rel("attachments"), safe_name(message_id), name))
    return entry(declared, content_type_of(declared), os.path.getsize(dest), digest.hexdigest(), rel, SAVED)


def content_type_of(filename):
    """The MIME type a file name implies (`application/octet-stream` when it implies none)."""
    return mimetypes.guess_type(str(filename))[0] or "application/octet-stream"


def remove_copies(root, entries):
    """Undo `copy_in` for `entries` (a refused write must leave no orphaned file) and drop the message directory when it is left empty."""
    for e in entries:
        if e.get("state") == SAVED and e.get("path"):
            try:
                os.unlink(os.path.join(root, *e["path"].split("/")))
            except OSError:
                pass
    for d in {os.path.dirname(os.path.join(root, *e["path"].split("/"))) for e in entries if e.get("path")}:
        try:
            os.rmdir(d)
        except OSError:
            pass


def parse_missing(spec, connector):
    """`(entry, None)` from `--attachment-missing <name>:<content-type>[:<state>]`, or `(None, why)`. The state is `not-fetched` or `not-fetchable`
    (never `saved`: a saved file is `--attachment`); omitted, it is `missing_state(connector)`. The name may itself hold `:`."""
    parts = str(spec).split(":")
    state = None
    if len(parts) >= 3 and parts[-1] in ATTACHMENT_STATES:
        state = parts.pop()
        if state == SAVED:
            return None, "--attachment-missing %r: state `saved` needs the file itself (--attachment <file>)" % spec
    if len(parts) < 2 or "/" not in parts[-1] or not ":".join(parts[:-1]).strip():
        return None, "--attachment-missing %r must read <name>:<content-type>[:not-fetched|not-fetchable]" % spec
    return missing_entry(":".join(parts[:-1]), parts[-1], state or missing_state(connector)), None


def upgrade_entries(entries, saved):
    """`(new entries, None)` with each stored `not-fetched` entry replaced by the `saved` entry of the same filename and every other entry returned
    unchanged, or `(None, why)` naming the first reason it cannot be: a saved name no entry carries (or two do), an entry that is already `saved`, or
    one recorded `not-fetchable` (a settled answer, never retried here), or the same filename given twice."""
    out, seen = list(entries), set()
    for s in saved:
        name = s["filename"]
        if name in seen:
            return None, "--attachment names %r twice" % name
        seen.add(name)
        at = [i for i, e in enumerate(out) if isinstance(e, dict) and e.get("filename") == name]
        if not at:
            return None, "the message records no attachment named %r" % name
        if len(at) > 1:
            return None, "the message records %d attachments named %r; which one is meant is not known" % (len(at), name)
        state = out[at[0]].get("state")
        if state != NOT_FETCHED:
            return None, "attachment %r is %s, and only a `not-fetched` one is ever replaced" % (name, "already saved" if state == SAVED else "recorded %s" % state)
        out[at[0]] = s
    return out, None


def _identity_refusal(old, message_id, new):
    """The sentence naming the first way row `old` is not the message `new` (`person_id`, `source`, `sent_on`) describes, or None. A value `new` leaves
    None was not given (the attachment upgrade takes it from the stored row, 0.96.0 final review F3); one given must match."""
    if old.get("direction") != "inbound":
        return "row %s is not an inbound message (direction=%r)" % (message_id, old.get("direction"))
    if new.get("person_id") is not None and old.get("person_id") != new.get("person_id"):
        return "row %s is from person %r, not %r" % (message_id, old.get("person_id"), new.get("person_id"))
    if new.get("source") is not None and normalize_source_tag(old.get("source")) != normalize_source_tag(new.get("source")):
        return "row %s has source %r, not %r" % (message_id, old.get("source"), new.get("source"))
    if new.get("sent_on") is not None and str(old.get("sent_on"))[:10] != str(new.get("sent_on"))[:10]:
        return "row %s is dated %s, not %s" % (message_id, str(old.get("sent_on"))[:10], str(new.get("sent_on"))[:10])
    if not isinstance(old.get("attachments"), list) or not old["attachments"]:
        return "row %s records no attachments" % message_id
    return None


def upgrade(rows, message_id, new, saved):
    """`(new rows, None)` with the `attachments` of row `message_id`, and nothing else of it, upgraded by `upgrade_entries`, or `(None, why)`. The row must be
    exactly one, inbound, and carry the same person, normalized source and date as `new` (a dict with `person_id`, `source`, `sent_on`; None = not given)."""
    found = [m for m in rows if m.get("id") == message_id]
    if len(found) != 1:
        return None, "%d stored rows have id %r; an attachment upgrade needs exactly one" % (len(found), message_id)
    why = _identity_refusal(found[0], message_id, new)
    if why:
        return None, why
    entries, why = upgrade_entries(found[0]["attachments"], saved)
    if why:
        return None, why
    return [dict(m, attachments=entries) if m.get("id") == message_id else m for m in rows], None
