"""owed: the MESSAGES FROM PEOPLE block, the one text behind both the coordinator's start-up lines and the run summary's first lines (jobsearch
0.97.0, dev 1133 a, design 3.8; owner decision 1: "the first job is keeping up with networking: responding to messages that arrive by email or
LinkedIn").

    MESSAGES FROM PEOPLE (2)
      Rowan Example · email · asked: "Could you do Thursday at 2?" · act by Tue 2026-12-08 · draft staged (drafts.md, Reply to Rowan)
      Dana Fixture · LinkedIn · asked: "Are you open to contract work?" · act by Mon 2026-12-07 · not drafted: /jobsearch:reply contact:p-0193
      CALL Thu 2026-12-10 14:00 · Rowan Example · Intro call · prep owed
    WEEKLY REVIEW last ran 2026-11-25 (11 days ago)

THIS MODULE IS PURE (dev 1133, B6fix): it builds the block from data it is GIVEN and reads no profile. The reader that opens the profile, the graph,
the drafts, the calls and the journal is `your_move.messages_block(root, today)`, which composes the entry points a package module may not import
and hands their answers to the functions here; it returns `{"rows", "calls", "weekly", "failed", "lines", "checked"}` and prints nothing, and
`your_move.messages_block_lines` is what both callers (`coordinator.py`, `run_summary.py`) print, first, ahead of every pipeline count. A person is
a row when `reach.follow_rows.plan_people` would list them as owed a reply (so the dev 1141 clearing, the aged cutoff, the ended-role drop and a
stopped person apply), WITH a staged draft or an open outbox row too: those rows are the Network's "in hand", but a person who wrote to you is owed a
reply whether or not a draft exists, and the block says which.

  asked    the first sentence ending in `?` or a full-width question mark of the newest inbound body after quote-stripping, else its subject, cut to 100
           characters. A script computes it, never a model. LOCALE LIMIT: no other question mark is matched (the Arabic one, for example); the line
           then shows the subject, a degraded line and never a missing one.
  act by   the inbound day plus 2 business days on `network.workdays` (OURS: a reply within two working days).
  channel  `email` for an email medium, `LinkedIn` for a linkedin one, the stored medium otherwise.
  CALL     a `commitments` row inside the conversations horizon (`conversations.report`), nearest first.
  WEEKLY   the newest journal `start` row of kind `weekly` is older than 8 days, or there is none: a skipped weekly review is seen at the next
           start-up and never re-run by a rule.

Nothing is ever an empty block by silence: a read that fails prints `MESSAGES FROM PEOPLE NOT CHECKED (<why>)` (`not_checked`, `block`), and a person
the plan could not read is named under it. The functions take strings, rows and the graph the caller built (`inbound` calls its
`messages_for_person`); none touches the disk. Python 3.9+, standard library only."""

import datetime
import os
import re

from _entry_status import STATUS_RE, is_closed
from mailparts import depth as _depth
from reach.measures import add_business_days

HEADER = "MESSAGES FROM PEOPLE (%d)"
ASKED_CAP = 100                      # characters of the `asked:` text, the cut included
ACT_BY_BUSINESS_DAYS = 2             # OURS: a reply within two working days
WEEKLY_STALE_DAYS = 8                # the weekly review's cadence is one week; a start older than this was skipped
DRAFT_COMMAND = "/jobsearch:reply contact:%s"
CLOSED_STATE = {"sent": "reply sent, not yet recorded", "discarded": "draft discarded"}      # what a closed reply entry's row says (dev #1143, second review item 3)
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")      # never `%a`: it follows the machine's locale
QUESTION_MARKS = ("?", "？")     # the ASCII and the full-width mark; a locale gap for every other (module docstring)
INBOUND_SOURCE = re.compile(r"^\*\*Source:\*\*\s*inbound:(\S+)", re.M | re.I)          # the message a reply draft answers (outreach-drafter.md)
_SENTENCES = re.compile(r"(?<=[.!?？])\s+|(?<=[。！？])\s*|\n+")
_QUOTE_CUT = re.compile(r"^(?:on [^\n]{0,200}(?:\n[^\n]{0,80})?wrote:|-{3,}\s*original message\s*-{3,}|_{8,})\s*$", re.I | re.M)


def _day(value):
    try:
        return datetime.date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def day_of(value):
    """The `datetime.date` of an ISO day (or the first ten characters of a timestamp), None when it does not read."""
    return _day(value)


def day_text(day):
    """`Tue 2026-12-08` for a date, `?` for none."""
    return "%s %s" % (DAY_NAMES[day.weekday()], day.isoformat()) if day else "?"


def strip_quotes(body):
    """The body without what it quotes: lines beginning with `>`, and everything from an `On <date> <who> wrote:` line or an original-message
    rule onward. A body that is all quote comes back empty."""
    text = str(body or "")
    cut = _QUOTE_CUT.search(text)
    if cut:
        text = text[:cut.start()]
    return "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith(">")).strip()


def _cut(text, cap=ASKED_CAP):
    text = " ".join(str(text or "").split())
    return text if len(text) <= cap else text[:cap - 1] + "…"


def asked(body, subject):
    """What the person asked: the first sentence of `body` (quotes stripped) that ends in a question mark, else `subject`, else a plain
    statement that neither was stored. At most `ASKED_CAP` characters."""
    for piece in _SENTENCES.split(strip_quotes(body)):
        piece = piece.strip()
        if piece.endswith(QUESTION_MARKS):
            return _cut(piece)
    return _cut(subject) if str(subject or "").strip() else "(no question or subject stored)"


def act_by(inbound_day, workdays):
    """The date a reply is due: the inbound day plus `ACT_BY_BUSINESS_DAYS` business days on `workdays` (ISO weekday numbers), or None when
    the inbound day does not read."""
    start = _day(inbound_day)
    return add_business_days(start, ACT_BY_BUSINESS_DAYS, workdays) if start else None


def channel_of(medium):
    """`LinkedIn`, `email`, or the stored medium."""
    m = str(medium or "").lower()
    return "LinkedIn" if m.startswith("linkedin") else "email" if m.startswith("email") or not m else m


def row_line(row):
    """One person's line (the module docstring)."""
    draft = row.get("draft")
    state = ("%s (%s, %s)" % (CLOSED_STATE.get(draft.get("closed"), "draft staged"), draft["where"], draft["ref"])) if draft else "not drafted: %s" % (DRAFT_COMMAND % row["person_id"])
    return "  %s · %s · asked: \"%s\" · act by %s · %s" % (
        row["name"], row["channel"], row["asked"], day_text(_day(row.get("act_by"))), state)


def call_line(call):
    """One upcoming call's line; `prep owed` when the conversations view says the prep is not written."""
    who = call.get("who") or call.get("counterparty_name") or "?"
    when = ("%s %s" % (day_text(_day(call.get("date"))), call.get("time") or "")).strip()
    owed = " · prep owed" if call.get("needs_prep") else ""
    return "  CALL %s · %s · %s%s" % (when, who, call.get("title") or "?", owed)


def weekly_line(recs, today):
    """The weekly review line, or None. `recs` are the journal rows; the newest `start` row of kind `weekly` decides: none is `has never
    run`, one older than `WEEKLY_STALE_DAYS` days is `last ran <date> (<n> days ago)`, a newer one says nothing."""
    today = _day(today)
    starts = sorted(str(r.get("at") or "") for r in recs or () if r.get("event") == "start" and r.get("kind") == "weekly" and r.get("at"))
    if not starts:
        return "WEEKLY REVIEW has never run"
    last = _day(starts[-1])
    if last is None or today is None:
        return "WEEKLY REVIEW last run not readable (%s)" % starts[-1][:30]
    age = (today - last).days
    return "WEEKLY REVIEW last ran %s (%d days ago)" % (last.isoformat(), age) if age > WEEKLY_STALE_DAYS else None


def render(rows, calls, weekly, failed):
    """The block's lines, header first. Rows are oldest act-by first."""
    lines = [HEADER % len(rows)] + [row_line(r) for r in rows] + [call_line(c) for c in calls]
    lines += ["  NOT CHECKED — %s" % f for f in failed]
    return lines + ([weekly] if weekly else [])


# ── the assembly of what the reader hands over ─────────────────────────────────────────────────────────────────────────────────────

def closed_as(body):
    """`None` for an entry that is still a draft the person may send, `"discarded"` for one whose `**Status:**` opens with `moot` (the documented discard), `"sent"` for any other closed one
    (`sent`, `submitted`, `applied`): the entry's own Status line read by the rule every other reader of `drafts.md` uses (`_entry_status.is_closed`)."""
    if not is_closed(body):
        return None
    text = re.sub(r"^[^a-z]+", "", STATUS_RE.search(body).group(1).lower())
    return "discarded" if text.startswith("moot") else "sent"


def drafts_from(entries):
    """`{person id: {"where": file name, "ref": entry title}}` for every staged draft addressed `**To:** contact:<id>` (the first wins). An entry already closed (`closed_as`: a reply the person
    sent, or discarded by setting its Status to moot) is a draft only when no OPEN entry names the person, and then carries `"closed": "sent" | "discarded"`: the plan is not held for it
    (`reach/draft_sources.gather`), the run does not draft that reply again, and the block says which it is. `entries` is `[(file name, entry title, entry body)]`, in the order the files are read.
    A person whose entries are all closed also carries `"discarded_for"`: the inbound message ids a DISCARDED entry's `**Source:** inbound:<id>` lines name (dev #1143, coordinator ruling
    2026-12-08: the person chose not to answer that message, and `rows_from` no longer lists them as owed for it)."""
    out, discarded = {}, {}
    for fname, title, body in entries:
        closed = closed_as(body)
        for pid in re.findall(r"^\*\*To:\*\*\s*contact:(\S+)", body, re.M | re.I):
            if pid not in out or (out[pid].get("closed") and not closed):
                out[pid] = dict({"where": os.path.basename(fname), "ref": _cut(title, 40)}, **({"closed": closed} if closed else {}))
            if closed == "discarded":
                discarded.setdefault(pid, set()).update(INBOUND_SOURCE.findall(body))
    for pid, ids in discarded.items():
        if ids and out[pid].get("closed"):
            out[pid]["discarded_for"] = sorted(ids)
    return out


def inbound(g, pid):
    """The person's newest inbound conversation message (a calendar invite is none), or None. `g` is the graph the caller built."""
    msgs = [m for m in _depth.conversation_messages(g.messages_for_person(pid)) if m.get("direction") == "inbound"]
    return sorted(msgs, key=lambda m: str(m.get("sent_on") or ""))[-1] if msgs else None


def rows_from(owed, g, drafts, in_hand, workdays):
    """The block's rows, oldest act-by first. `owed` is `reach.follow_rows.plan_people`'s owed list, `drafts` is `drafts_from`'s answer, `in_hand`
    the open outbox rows by person id (a person with a draft is still owed a reply: the row says so), `workdays` the ISO weekday numbers."""
    rows = []
    for r in owed:
        pid = r["subject"].split(":", 1)[1]
        msg = inbound(g, pid) or {}
        if msg.get("id") and msg["id"] in (drafts.get(pid) or {}).get("discarded_for", ()):
            continue                                                  # the reply to this very message was discarded: the person chose not to answer it
        draft = drafts.get(pid) or ({"where": "outbox", "ref": str(in_hand[pid].get("id") or in_hand[pid].get("state"))} if pid in in_hand else None)
        due = act_by(msg.get("sent_on") or r.get("last_touch"), workdays)
        rows.append({"person_id": pid, "name": r["who"], "channel": channel_of(msg.get("medium")), "asked": asked(msg.get("body"), msg.get("subject")),
                     "inbound_on": str(msg.get("sent_on") or r.get("last_touch") or ""), "act_by": due.isoformat() if due else "",
                     "draft": draft})
    rows.sort(key=lambda r: (r["act_by"] or "9999", r["name"], r["person_id"]))
    return rows


def not_checked(e):
    """The header line for a read that failed: `MESSAGES FROM PEOPLE NOT CHECKED (<ErrorName>: <why>)`."""
    return "MESSAGES FROM PEOPLE NOT CHECKED (%s: %s)" % (type(e).__name__, str(e)[:160])


def block(rows, calls, weekly, failed, head=None):
    """`{"rows", "calls", "weekly", "failed", "lines", "checked"}`. `head` is `not_checked(...)` when the person read failed: it replaces the
    header, so the start of a session is never an empty block that reads as "nobody wrote"."""
    lines = render(rows, calls, weekly, failed)
    if head:
        lines[0] = head
    return {"rows": rows, "calls": calls, "weekly": weekly, "failed": failed, "lines": lines, "checked": head is None}
