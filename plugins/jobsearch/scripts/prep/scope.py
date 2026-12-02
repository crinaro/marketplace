"""scope: which prep notes count for which call, THE one existence predicate (dev #153; jobsearch 0.96.0, dev #1120 and OD-5; design 2E).

`prep_hits(root, counterparty_id, kind, call_date)` answers "does this call have its prep written?" and nothing else answers it: `conversations.py`
(the PREP OWED report) and `knowledge.py --prep-exists` both call it, and neither grows a second file-existence check. A prep counts for ONE call:

  * a dated note (`call_prep_<date>.md`, `prep_date`) counts only when its date equals `call_date`: a note about last week's call with the same
    firm says nothing about this one, and before 0.96.0 it silently satisfied the new call (dev #1120);
  * an undated note counts for NO call and is a loud `undated` hit (a consumer treats it as not satisfying and says so);
  * `kb/<company>.md` NO LONGER counts (OD-5, the owner's decision; this reverses dev #153's rule that promoted knowledge satisfies prep): kb is
    reference, and a new call is owed its own prep;
  * the id match ends at an id character, so `channel:firm:ashgrove` never matches `channel:firm:ashgrove-search`.

Each hit carries its status: `complete`, `incomplete` (the degraded records-only note, `PREP_STATUS_RE`: STILL OWED), `unreadable` (a status field
nobody can parse: loud, and not satisfying) or `undated`. Only `complete` satisfies; the stores scanned are `call_preps/` and `archive/call-preps/`
(plus the older `archive/call_preps/` spelling).

Capability module of knowledge.py and conversations.py. Python 3.9+, standard library only."""

import datetime
import os
import re

import _tree

PREP_FIELD_RE = re.compile(r"^\*\*Companies:\*\*\s*(.+?)\s*$", re.M | re.I)
# Both archive spellings are scanned: the regression suite names archive/call-preps/, older trees may carry the underscore form. Scanning a
# directory that does not exist is a no-op, not an error.
ARCHIVE_DIRS = (os.path.join("archive", "call-preps"), os.path.join("archive", "call_preps"))
# ⭐ The degraded-prep marker (deployment.md, "call-prep on the unattended run"). A prep note written without its research half (browser broken,
# counterparty unresolvable) carries `**Prep status:** incomplete — <reason>`, so a partial prep cannot silently impersonate a full one. ABSENT
# field = complete: every note written before this marker existed is a full prep. A field that opens with neither word is UNREADABLE, loud, never
# guessed over (the precondition.py rule: a marker nobody can read looks handled and is not).
PREP_STATUS_RE = re.compile(r"^\*\*Prep status:\*\*\s*(.+?)\s*$", re.M | re.I)
PREP_INCOMPLETE_RE = re.compile(r"^incomplete\b", re.I)
PREP_COMPLETE_RE = re.compile(r"^complete\b", re.I)
# ⭐ The call's date, from the note's own filename: `call_prep_<date>.md` is the naming rule call-prep writes to. ONE parser (dev/audit 2026-09-02,
# build item 7): the dashboard's prep window, archive_preps.py and check_dashboard_coverage.py all ask this, never a regex of their own. A name
# that does not carry a date is "undated": loud in every consumer, never silently treated as current.
PREP_DATE_RE = re.compile(r"call_prep_(\d{4}-\d{2}-\d{2})")
UNDATED = "undated"


def prep_date(filename):
    """datetime.date of the call a prep note is for, from its filename, or None."""
    m = PREP_DATE_RE.search(os.path.basename(str(filename)))
    if not m:
        return None
    try:
        return datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return None


def prep_status(md):
    """complete | incomplete | unreadable, from the note's own `**Prep status:**` line. Absent = complete; unparseable = loud, never guessed."""
    m = PREP_STATUS_RE.search(md)
    if not m:
        return "complete"
    raw = m.group(1)
    if PREP_INCOMPLETE_RE.match(raw):
        return "incomplete"
    if PREP_COMPLETE_RE.match(raw):
        return "complete"
    return "unreadable"


def note_names(directory):
    """The names of the `.md` FILES directly in `directory`, sorted: the prep notes. A directory is never a note: `conversations/attachments/`
    (jobsearch 0.96.0, `_tree` key `attachments`) lives INSIDE the call-prep directory, and what it holds are mail attachments saved under their
    message ids, never preps, however they are named (a `.md` attachment is not a note and this listing is not recursive)."""
    if not os.path.isdir(directory):
        return []
    return sorted(n for n in os.listdir(directory) if n.endswith(".md") and os.path.isfile(os.path.join(directory, n)))


def _as_date(value):
    """`value` (a date, or an ISO `YYYY-MM-DD` string) as a date; a value that is neither raises ValueError: the question has no answer without a date."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    return datetime.date.fromisoformat(str(value))


def prep_hits(root, counterparty_id, kind, call_date):
    """`[(relpath, status)]` for the notes that carry `counterparty_id` (`kind` `company` or `channel`, a `<kind>:<id>` token on the note's
    `**Companies:**` line) and are THIS call's: dated `call_date`, plus the `undated` ones as loud non-satisfying hits. Empty means no prep for this
    call anywhere: still owed. Hits that are all `incomplete`, `unreadable` or `undated` mean the work is STILL OWED (a partial prep must never
    satisfy the predicate). `call_date` is required: an undated question about a dated fact has no answer."""
    day = _as_date(call_date)
    needle = re.compile(r"\b" + re.escape(kind) + r"\s*:\s*" + re.escape(counterparty_id) + r"(?![A-Za-z0-9._:-])", re.I)    # `:` is an id character: `channel:firm:x:y` is never `firm:x`
    hits = []
    for d in [_tree.path(root, "call_preps")] + [os.path.join(root, a) for a in ARCHIVE_DIRS]:
        rel_dir = os.path.relpath(d, root)
        for name in note_names(d):
            try:
                with open(os.path.join(d, name), encoding="utf-8") as fh:
                    md = fh.read()
            except OSError:
                continue
            m = PREP_FIELD_RE.search(md)
            if not (m and needle.search(m.group(1))):
                continue
            noted = prep_date(name)
            if noted is None:
                hits.append((os.path.join(rel_dir, name), UNDATED))
            elif noted == day:
                hits.append((os.path.join(rel_dir, name), prep_status(md)))
    return hits


def prep_exists_for(root, company_id, call_date):
    """The relative paths of the notes that already carry this company's prep FOR THIS CALL (`prep_hits`, company kind, paths only): what
    `knowledge.py --prep-exists <id> --on <date>` answers. A kb file is not a hit (OD-5)."""
    return [p for p, _status in prep_hits(root, company_id, "company", call_date)]
