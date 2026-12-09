"""staged: the entries of `outreach/drafts.md` that name a plan step (jobsearch 0.97.0 B7c2; design-jobsearch-0.97.0.md 15.3 dedupe, 15.11.5 the record; dev 1143).

`drafts.md` is the person's file, not a store: an entry is a `## title` and its meta lines (`**To:** contact:<id>`, `**Source:** play:<opp id>:<step id>` once per role it answers,
`**Trigger:** <kind> <YYYY-MM-DD>[ contact:<id>]` in the same order, the contact the person whose event it was, `**Status:**`). This module only READS it, and only the three lines the plan cares about. An entry is OPEN until its own `**Status:**`
line closes it (`_entry_status.is_closed`: sent, submitted, applied or moot); an open entry whose step is the role's next step is `drafted`, and `play_drafts.py --record` writes the
`play-draft` event of every entry it has not recorded yet.

Capability module of `play_drafts.py`. Python 3.9+, standard library only."""

import re
import _tree
from _entry_status import is_closed

_ENTRY = re.compile(r"^##\s+(.+?)$(.*?)(?=^##\s|\Z)", re.M | re.S)
_SOURCE = re.compile(r"^\*\*Source:\*\*\s*play:([^\s:]+):(\S+)\s*$", re.M | re.I)
_TRIGGER = re.compile(r"^\*\*Trigger:\*\*\s*(\S+)\s+(\d{4}-\d{2}-\d{2})(?:\s+(\S+))?\s*$", re.M | re.I)   # the optional person: whose event it was (review 3 item 11)
_PERSON = re.compile(r"contact:([^\s:]+)$")
_TO = re.compile(r"^\*\*To:\*\*\s*contact:(\S+)", re.M | re.I)


def _person(token):
    """The id of a `contact:<id>` token; None when absent (unknown, coordinator 2026-12-08); `!<token>` when present but malformed, which the recorder refuses loudly."""
    if not token:
        return None
    m = _PERSON.match(token)
    return m.group(1) if m else "!" + token


def parse(text):
    """The entries of `text` that carry a `**Source:** play:<opp id>:<step id>` line: `[{title, open, pairs: [(opp id, step id)], triggers: [(kind, day)], trigger_people: [person id or None], to}]`, in file order."""
    out = []
    for m in _ENTRY.finditer(text or ""):
        title, body = m.group(1).strip(), m.group(2)
        pairs = [(a, b) for a, b in _SOURCE.findall(body)]
        if pairs:
            to = _TO.search(body)
            out.append({"title": title, "open": not is_closed(body), "pairs": pairs, "triggers": [(k, d) for k, d, _p in _TRIGGER.findall(body)],
                        "trigger_people": [_person(p) for _k, _d, p in _TRIGGER.findall(body)], "to": to.group(1) if to else None})
    return out


def entries(root):
    """`(entries, readable)`: `parse` of the profile's `drafts.md`; a file that does not exist is no entries (`readable` True), one that cannot be read is `([], False)`: said, never nothing."""
    path = _tree.resolve_rel(root, _tree.rel("drafts"))
    try:
        with open(path, encoding="utf-8") as fh:
            return parse(fh.read()), True
    except FileNotFoundError:
        return [], True
    except (OSError, UnicodeDecodeError):
        return [], False


def open_steps(found, opp_id):
    """The step ids of the OPEN entries that answer `opp_id`, with the title of the first: `({step id: title})`."""
    out = {}
    for e in found:
        if e["open"]:
            for opp, step in e["pairs"]:
                if opp == opp_id:
                    out.setdefault(step, e["title"])
    return out
