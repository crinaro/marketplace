#!/usr/bin/env python3
"""reachouts.py -- who is awaiting a reply, and which first-touch drafts were never observed sent. READ-ONLY (dev 1133 c).

    python3 reachouts.py --waiting [--today YYYY-MM-DD] [--json]

jobsearch 0.97.0 retired the network block's drafting timetable: the weekly first-touch budget, the 3B7 second-contact and follow-up
marks, the week arithmetic and the journal write are gone, with the two config keys that tuned them. A message is drafted only from an
inbound message from a person, the monthly recruiter batch, or a pursued role's letter (`dispatch_packet.py --drafts`), so nothing here
is ever a source of a draft. What stays is information.

`--waiting` (`waiting()`): the people the candidate has written to, and who have not answered. One row per living person: the
person, their company, the date of the newest SENT ask to them (`first-touch`, `chase`, `referral-ask`, `intro-request`,
`reconnect`) and how many days ago that was. A person who has answered since (an inbound message dated on or after the ask, the
touch's own outcome `replied`, `meeting-booked` or `declined`, or its `responded_on`) is not listed. Oldest first. It is what
`/jobsearch:status` shows as "awaiting a reply": nothing to draft, nothing to send.

`unobserved()`: the open first-touch drafts in `outreach/drafts.md` older than `network.draft_unobserved_days`, and those whose age
cannot be read, for `funnel_report.py` and the strategy view ("send it or delete it"; the engine never sees a send unless it is
recorded).

Exit codes: 0 ok, 2 a refusal (a bad date, an unreadable store), 3 the profile is pinned above this engine (the pin's own words).

Python 3.9+. Standard library only.
"""

import argparse
import datetime
import json
import os
import sys
from reach.plan_text import render_waiting

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ASK_TYPES = ("first-touch", "chase", "referral-ask", "intro-request", "reconnect")    # a sent touch that asks for an answer
REPLY_OUTCOMES = ("replied", "meeting-booked", "declined")                              # a touch outcome that says the person answered


def _date(v):
    try:
        return datetime.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def as_date(today):
    """The ONE boundary coercion for `today` (dev #834 verify): `reachouts.plan`/`due`/`context` take a `datetime.date`, and an ISO
    `YYYY-MM-DD` string (what `funnel_report` and the dashboard carry) is converted here, once. None is today on this machine.
    Anything else, or a string that is not a date, is a `ValueError` naming the value: a wrong type never reaches
    `.isocalendar()` as an AttributeError, and never reads as "today"."""
    if today is None:
        return datetime.date.today()
    if isinstance(today, datetime.datetime):
        return today.date()
    if isinstance(today, datetime.date):
        return today
    if isinstance(today, str) and _date(today) is not None:
        return _date(today)
    raise ValueError("today must be a date or a YYYY-MM-DD string, got %r" % (today,))


def _load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


class _History:
    """Who the candidate has been in contact with, by living person id (a merged id resolves to its survivor)."""

    def __init__(self, root):
        import graph as _graph
        self.g = _graph.Graph(os.path.join(root, "data"))
        self._graph = _graph

    def survivor(self, pid):
        try:
            row = self.g.resolve_person(pid)
        except self._graph.MergeCycleError:
            return None
        return row if row and row.get("status") != "merged" else None

    def sent_touches(self, person_id):
        return [t for t in self.g.touches_for_person(person_id) if t.get("status") == "sent"]

    def messages(self, person_id):
        return self.g.messages_for_person(person_id)

    def contacted_before(self, person_id, on, touch_id=None):
        """True when the person has an earlier SENT touch, or any earlier message either way, than `on` (a date). On the same
        date a touch with a smaller id is earlier, so two first touches on one day are not both 'first'."""
        for t in self.sent_touches(person_id):
            d = _date(t.get("date"))
            if d is None or t.get("id") == touch_id:
                continue
            if d < on or (d == on and touch_id is not None and str(t.get("id")) < str(touch_id)):
                return True
        for m in self.messages(person_id):
            d = _date(m.get("sent_on"))
            if d is not None and d < on:
                return True
        return False

    def ever_contacted(self, person_id):
        return bool(self.sent_touches(person_id) or self.messages(person_id))


def _config(root):
    p = os.path.join(root, "config.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def waiting(root, today=None):
    """The people awaiting a reply as of `today`, oldest ask first, read-only:

        [{"person_id", "person_name", "company_id", "company_name", "touch_id", "touch_type", "since": "YYYY-MM-DD", "days": n}]

    Per living person (a merged id resolves to its survivor), the newest SENT ask in `ASK_TYPES` that is not dated after `today`; the
    person is listed unless they have answered it (`_answered`). A touch whose date cannot be read is not guessed at: it is left out.
    Never drafts, never writes."""
    today = as_date(today)
    hist = _History(root)
    companies = {c.get("id"): c for c in _load(os.path.join(root, "data", "companies.jsonl"))}
    newest = {}
    for t in hist.g.stores["touches"]:
        d = _date(t.get("date"))
        row = hist.survivor(t.get("person_id"))
        if t.get("status") != "sent" or t.get("touch_type") not in ASK_TYPES or d is None or d > today or row is None:
            continue
        key = (d, str(t.get("id")))
        if row["id"] not in newest or key > newest[row["id"]][0]:
            newest[row["id"]] = (key, t, row)
    out = []
    for pid, ((d, _tid), t, row) in newest.items():
        if _answered(hist, pid, t, d):
            continue
        cid = row.get("company_id")
        out.append({"person_id": pid, "person_name": row.get("name"), "company_id": cid,
                    "company_name": (companies.get(cid) or {}).get("name"), "touch_id": t.get("id"),
                    "touch_type": t.get("touch_type"), "since": d.isoformat(), "days": (today - d).days})
    out.sort(key=lambda r: (r["since"], str(r["person_id"])))
    return out


def _answered(hist, person_id, touch, on):
    """True when the person has answered the ask `touch` (sent on the date `on`): its own outcome or `responded_on`, or an inbound
    message from them dated on or after it."""
    if touch.get("outcome") in REPLY_OUTCOMES or touch.get("responded_on"):
        return True
    for m in hist.messages(person_id):
        d = _date(m.get("sent_on"))
        if m.get("direction") == "inbound" and d is not None and d >= on:
            return True
    return False


def _age_unknown_reason(e):
    """Why an open draft's age cannot be read, in the words the candidate sees. Four different states, kept apart: no `**Brief:**`
    line at all, an intentional `none` (the drafter could not brief it: `outreach-drafter.md`), a value that is not a brief id with
    a date (a hand edit, a typo), and an id whose date is not a real date."""
    brief = e.get("brief")
    if brief is None:
        return "it has no **Brief:** line"
    if brief.strip().lower() == "none":
        return "its **Brief:** is none, so there is no timestamp to read"
    if e.get("drafted_on") is None:
        return "its **Brief:** %r is not a brief id with a date" % brief[:60]
    return "the date %s in its **Brief:** id is not a real date" % e["drafted_on"]


def unobserved(root, today, hist=None):
    """`(list, unknown)`: the open FIRST-TOUCH drafts older than `network.draft_unobserved_days` (design 9.1, "Send unobserved"),
    oldest first, and the open first-touch drafts whose age CANNOT be read:

        [{"ref": <the entry title>, "person_id", "person": <name or id>, "drafted_on": "YYYY-MM-DD", "days": n}]
        unknown: [{"ref", "person_id", "person", "reason"}]

    DRAFT AGE. Design 9.1 is silent on where it comes from: it names `network.draft_unobserved_days` and no date field, and an
    `outreach/drafts.md` entry has none of its own (OURS, INFERRED). So: today minus the date in the entry's `**Brief:** brief:<ISO
    timestamp>-<hex>` id, which `brief.new_brief_id` stamps when the drafter writes the entry (`warm_path.open_draft_entries`).

    A draft whose age cannot be read is NEVER guessed old and NEVER silently dropped (CLAUDE.md: an unparseable value is loud): it
    goes in `unknown` with the reason (`_age_unknown_reason`), and the strategy view and the funnel's network section each print it.
    It is not listed as a send unobserved, because nothing can say it is overdue.
    A draft to someone already in contact is a reply or a chase, not a first touch, and is in neither list. Read-only."""
    import config_keys as ck
    import warm_path as _wp
    today = as_date(today)
    hist = hist or _History(root)
    limit = ck.resolve_int(_config(root), ck.NETWORK_DRAFT_UNOBSERVED_DAYS)
    out, unknown = [], []
    for e in _wp.open_draft_entries(root):
        row = hist.survivor(e["person_id"])
        living = (row or {}).get("id") or e["person_id"]
        if row is not None and hist.ever_contacted(living):
            continue
        d = _date(e["drafted_on"]) if e["drafted_on"] else None
        who = (row or {}).get("name") or living
        if d is None:
            unknown.append({"ref": e["title"], "person_id": living, "person": who, "reason": _age_unknown_reason(e)})
            continue
        days = (today - d).days
        if days > limit:
            out.append({"ref": e["title"], "person_id": living, "person": who, "drafted_on": d.isoformat(), "days": days})
    out.sort(key=lambda u: (-u["days"], u["ref"]))
    return out, unknown


def _gate(root):
    """`None` when this engine can read the profile, else the pin's own refusal (a profile pinned above this engine)."""
    import journal
    return journal.pin_refusal(root) or None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--waiting", action="store_true", help="who is awaiting a reply, and since when (read-only; nothing to draft)")
    ap.add_argument("--today", metavar="YYYY-MM-DD")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if not args.waiting:
        ap.error("--waiting is required")
    today = _date(args.today) if args.today else None
    if args.today and today is None:
        print("--today %r is not a date" % args.today, file=sys.stderr)
        return 2
    from _root import profile_root
    root = profile_root()
    gate = _gate(root)
    if gate:
        print(gate)
        return 3
    try:
        rows = waiting(root, today)
    except (ValueError, KeyError) as e:
        print("reachouts.py: %s" % e, file=sys.stderr)
        return 2
    print(json.dumps(rows, indent=2, sort_keys=True) if args.json else render_waiting(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
