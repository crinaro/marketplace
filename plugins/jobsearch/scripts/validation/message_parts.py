"""A `messages` row's own classification fields: `medium`, and the three optional parts jobsearch 0.96.0 added (design-jobsearch-0.96.0.md
2B and 3). Each part is ABSENT on every older row and absent means unknown or none, so only a PRESENT value is checked; a present value that
is malformed is refused here, never repaired.

  kind          `invite` (`MESSAGE_KINDS`), and only on an INBOUND row: a calendar invite the run recorded. An outbound row cannot be an
                invite, and a row that says so would be skipped by the reply-owed reader for the wrong reason.
  read_depth    `preview` or `thread` (`READ_DEPTHS`): how much of the message the run read.
  attachments   a list of entries carrying exactly `ATTACHMENT_KEYS`. `state` is one of `ATTACHMENT_STATES`; `path` is a string exactly when
                `state` is `saved` and null otherwise, and a saved path sits under `_tree.rel("attachments")` with no traversal (a path that
                names a file outside the profile's attachments directory is not evidence of anything the run saved). `size` is an integer
                of 0 or more or null, `sha256` a non-empty string or null, `content_type` a string, `filename` a non-empty string.

`docs/data_model.json` declares the same fields and `arrays.attachments.fields`; `tests/journaling/test_pins.py` holds the two equal.

  join: cold    (0.97.0, dev #1143 (Q4); design 14.1) a stranger's job-related mail the sweep stored with no person yet. It is INBOUND and anchored to no role and no channel;
                its `person_id` is null until the person says reply (`/jobsearch:reply message:<id>`), and then the person's. `is_unplaced_cold` is the one
                test the anchor rule of `validate_data.py` (a message must anchor to something) is relaxed by: a cold row with no person yet is the ONE message that may
                anchor to nothing, because the question about its sender is what holds it. Every other row keeps the anchor rule.

Capability module of `validate_data.py`. Python 3.9+, standard library only."""

import _tree
from validation.vocab import ATTACHMENT_KEYS, ATTACHMENT_STATES, MEDIA, MESSAGE_KINDS, READ_DEPTHS


def _path_problem(path):
    """The reason `path` is not a saved attachment's profile-relative path under `conversations/attachments/`, or None."""
    prefix = _tree.rel("attachments") + "/"
    if not isinstance(path, str) or not path:
        return "must be a non-empty string when state is 'saved'"
    if "\\" in path or not path.startswith(prefix):
        return "must be a '/' path under %s" % prefix
    if any(seg in ("", ".", "..") for seg in path.split("/")):
        return "must name a file under %s with no empty, '.' or '..' segment" % prefix
    return None


def _entry_problems(e):
    """Every problem with one `attachments[]` entry (a list of short phrases, empty when it is well formed)."""
    if not isinstance(e, dict):
        return ["is not an object"]
    out = []
    missing, extra = [k for k in ATTACHMENT_KEYS if k not in e], sorted(set(e) - set(ATTACHMENT_KEYS))
    if missing:
        out.append("lacks %s" % ", ".join(missing))
    if extra:
        out.append("carries unknown key(s) %s" % ", ".join(extra))
    if "filename" in e and not (isinstance(e["filename"], str) and e["filename"].strip()):
        out.append("filename must be a non-empty string -- %r" % (e["filename"],))
    if "content_type" in e and not isinstance(e["content_type"], str):
        out.append("content_type must be a string -- %r" % (e["content_type"],))
    if "size" in e and e["size"] is not None and not (isinstance(e["size"], int) and not isinstance(e["size"], bool) and e["size"] >= 0):
        out.append("size must be an integer of 0 or more, or null -- %r" % (e["size"],))
    if "sha256" in e and e["sha256"] is not None and not (isinstance(e["sha256"], str) and e["sha256"]):
        out.append("sha256 must be a non-empty string, or null -- %r" % (e["sha256"],))
    if "state" in e and e["state"] not in ATTACHMENT_STATES:
        out.append("state %r not in {%s}" % (e["state"], ", ".join(ATTACHMENT_STATES)))
    elif "path" in e and "state" in e:
        bad = _path_problem(e["path"]) if e["state"] == "saved" else (None if e["path"] is None else "must be null unless state is 'saved'")
        if bad:
            out.append("path %r %s" % (e["path"], bad))
    return out


COLD_JOIN = "cold"


def is_unplaced_cold(m):
    """True for a cold-job-mail row nobody has been added for yet: `join: cold`, inbound, no person, no role, no channel. The anchor rule lets exactly this shape through."""
    return m.get("join") == COLD_JOIN and m.get("direction") == "inbound" and not (m.get("person_id") or m.get("opp_id") or m.get("channel_id"))


def _cold_problems(m):
    """What is wrong with a `join: cold` row (design 14.1): it is an inbound email reply that no role and no channel holds."""
    out = []
    if m.get("direction") != "inbound":
        out.append("join 'cold' is legal only on an inbound message -- direction is %r" % (m.get("direction"),))
    if m.get("medium") != "email-reply":
        out.append("join 'cold' is cold EMAIL: medium is %r, not 'email-reply'" % (m.get("medium"),))
    if m.get("opp_id") or m.get("channel_id"):
        out.append("join 'cold' means the sender joined no role and no channel, so opp_id and channel_id must be empty")
    return out


def check_message_row(m, label, problems):
    """Append a problem for a `medium` outside the vocabulary (a third-party message is not the candidate's own outreach, so a plain
    `email` is also legal for it: MEDIA is the OUTREACH taxonomy, and forcing `email-cold` there would corrupt the funnel denominators)
    and for a malformed `kind`, `read_depth` or `attachments` (see the module docstring). Only a present value is checked."""
    media = MEDIA | {"email"} if m.get("direction") == "third-party" else MEDIA
    if m.get("medium") and m["medium"] not in media:
        problems.append("%s: medium %r not in {%s}" % (label, m["medium"], ", ".join(sorted(media))))
    if m.get("join") == COLD_JOIN:
        problems.extend("%s: %s" % (label, why) for why in _cold_problems(m))
    if "kind" in m:
        if m["kind"] not in MESSAGE_KINDS:
            problems.append("%s: kind %r not in {%s}" % (label, m["kind"], ", ".join(MESSAGE_KINDS)))
        elif m.get("direction") != "inbound":
            problems.append("%s: kind %r is legal only on an inbound message -- direction is %r" % (label, m["kind"], m.get("direction")))
    if "read_depth" in m and m["read_depth"] not in READ_DEPTHS:
        problems.append("%s: read_depth %r not in {%s}" % (label, m["read_depth"], ", ".join(READ_DEPTHS)))
    if "attachments" not in m:
        return
    if not isinstance(m["attachments"], list):
        problems.append("%s: attachments must be a list -- %r" % (label, m["attachments"]))
        return
    for i, e in enumerate(m["attachments"]):
        for why in _entry_problems(e):
            problems.append("%s: attachments[%d] %s" % (label, i, why))
