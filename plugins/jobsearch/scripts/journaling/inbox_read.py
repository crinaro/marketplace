"""inbox_read: `linkedin_sweep.py inbox`, the LinkedIn message check by script (jobsearch 0.97.0, decision 1; docs/design-jobsearch-0.97.0.md 3.10, 4.2, 13 surfaces 1).

The session (never an agent) opens LinkedIn's messaging list, takes `get_page_text` (in hidden mode too: lists are read by text), writes it to a scratch file and runs the verb; this module
judges that read and says which threads have a new inbound line. Only a named thread is then read by `linkedin-runner`, at most 10. The verb writes ONE row and nothing else: a `pass linkedin`
row of `scope: messages` (`linkedin_passes.record_messages_pass`).

WHAT DECIDES (the reason is keyed on what the read RETURNED, never on the pane line, which is recorded and decides nothing: 0.94.0, MEASURED), in this order:
  `no-browser`       `--no-browser`: no pane and no extension tool exists in the session. An UNATTENDED run never uses the extension (`browser_fallback/rungs`), so its row says `ext:
                     unattended-unprobed`; an attended one says `--ext` (default `tools-absent`)
  `tool-error`       `--tool-error TEXT`: the read tool call itself failed
  `linkedin-warning` a warning stands for this run (`search_state.warning_for_run`, the owner's clear honoured), or the text holds a STRONG phrase of a warning kind (`page_warning.PHRASES`
                     less `ORDINARY_PHRASES`, which an employer or a message may also say). A warning holds LinkedIn off: messages stop too (ADR-045 row 9)
  `signed-out`       the text holds a strong sign-in phrase
  `no-text`          the file holds no non-whitespace text, or no list row parses
The text recogniser is `text_warning`. It sees the whole page, message previews included, so a preview that quotes a strong phrase reads as a warning: the safe direction (NOT READ, with the
mail fallback), never a missed one.

THE LIST GRAMMAR is INFERRED and UNDETERMINED live (no maintainer has seen real `get_page_text` output of LinkedIn's list): a row is a NAME line directly followed by a DATE line (`2026-12-05`,
`Dec 5`, `5 Dec 2025`, `Today`, `Yesterday`, a weekday, a time), then PREVIEW lines up to the next row; a preview opening `You:` is our own line. English only (a recorded locale gap). A page that
holds text but no such row is `no-text`, never "zero new threads". A thread is NEW when its newest line is inbound and `messages.jsonl` holds no inbound LinkedIn row of that name (by `from` or
by the person's name) dated that day or later, a same-day row only counting when its body holds the preview.

Pure functions plus `run`, which reads the journal and `messages.jsonl` and writes the one row. Capability module of linkedin_sweep.py (in `journaling/`: it reads and writes the journal, and a `searching/` module importing `journaling` would close a package cycle). Python 3.9+, standard library only."""

import datetime
import json
import os
import re
import sys

from browser_fallback import page_warning as PW
from journaling import linkedin_passes as LP
from journaling import search_state as SS
from journaling.journal_file import read
from jd_read import EXTENSION_CODES

EXIT_READ, EXIT_NOT_READ, EXIT_UNUSABLE = 0, 2, 3
NAME_MAX = 60
TURN_ON = "journal.py --linkedin-search-on --attended --warning <the warning's date> turns LinkedIn back on"
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_TIME = re.compile(r"^\d{1,2}:\d{2}(\s?[ap]m)?$")
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_MD = re.compile(r"^([a-z]{3,9})\.? (\d{1,2})(?:,? (\d{4}))?$")
_DM = re.compile(r"^(\d{1,2}) ([a-z]{3,9})\.?(?:,? (\d{4}))?$")
_WORD = re.compile(r"^[a-z]{3,9}$")
# dev 1159 / public 342: the page's control labels are never a sender. "Show message actions" followed by a time line was read as a conversation row from a person of
# that name. INFERRED (LinkedIn publishes no contract for its page text): the closed list holds the labels of the messaging page's buttons and menus as the report and
# the page's own wording give them, and `_CONTROL` the shape they share, an imperative verb and a control noun ("Open the options list", "Hide conversation menu").
# A person's name that happens to start with such a word ("Mark Ellison") has no control noun, so it is still a name.
CHROME = frozenset({"show message actions", "message actions", "more actions", "more options", "options", "open the options list", "mark as unread", "mark as read",
                    "archive", "delete", "mute", "unmute", "report", "star", "unstar", "move to other", "move to focused", "compose message", "new message",
                    "write a message", "search messages", "manage conversations", "filter", "focused", "other", "unread", "my connections", "inmail", "starred",
                    "sponsored", "load more conversations", "send", "attach", "close your conversation", "minimize", "maximize", "messaging"})
_CONTROL = re.compile(r"^(show|hide|open|close|load|see|view|manage|compose|write|search|turn|mark as|press|select|toggle|expand|collapse)\b.*"
                      r"\b(actions?|options?|list|menu|messages?|conversations?|settings|filters?|notifications?|more|details|window)$", re.I)


def text_warning(text):
    """The warning kind (`page_warning.SEVERITY`'s most severe) whose STRONG phrase the page text holds, or None. Apostrophes and white space are folded as the page script folds them."""
    low = " ".join(str(text).lower().translate({ord(c): "'" for c in PW.FOLD}).split())
    kinds = {k for k, phrases in PW.PHRASES.items() for p in phrases if p not in PW.ORDINARY_PHRASES and p in low}
    return next((k for k in PW.SEVERITY if k in kinds), None)


def _dated(year, month, day, today):
    try:
        d = datetime.date(year or today.year, month, day)
    except ValueError:
        return None
    return d.replace(year=d.year - 1) if year is None and d > today else d


def when(token, today):
    """The date a list row's date line names, or None when the line is not a date. Relative words and times are today's, a weekday is its latest day before today, a month and day without a year
    is the latest such day not after today."""
    t = " ".join(str(token).lower().split())
    m = _ISO.match(t)
    if m:
        return _dated(int(m.group(1)), int(m.group(2)), int(m.group(3)), today)
    if t == "today" or _TIME.match(t):
        return today
    if t == "yesterday":
        return today - datetime.timedelta(days=1)
    for rx, mi, di in ((_MD, 1, 2), (_DM, 2, 1)):
        m = rx.match(t)
        if m and m.group(mi)[:3] in _MONTHS:
            return _dated(int(m.group(3)) if m.group(3) else None, _MONTHS.index(m.group(mi)[:3]) + 1, int(m.group(di)), today)
    if _WORD.match(t) and t[:3] in _WEEKDAYS:
        back = (today.weekday() - _WEEKDAYS.index(t[:3])) % 7 or 7
        return today - datetime.timedelta(days=back)
    return None


def parse_rows(text, today):
    """`[{name, day, preview, inbound}]` for the list rows of `text`, newest first as the page lists them (see the module docstring for the grammar). A name appears once."""
    lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    starts = [i for i in range(len(lines) - 1) if when(lines[i], today) is None and _name(lines[i]) and when(lines[i + 1], today) is not None]
    rows, seen = [], set()
    for k, i in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        preview = " ".join(lines[i + 2:end])
        if lines[i].lower() not in seen:
            seen.add(lines[i].lower())
            rows.append({"name": lines[i], "day": when(lines[i + 1], today), "preview": preview, "inbound": not preview.lower().startswith("you:")})
    return rows


def _name(line):
    """Can `line` be a sender's name: short, a letter in it, and not a control label of the page (`CHROME`, `_CONTROL`; dev 1159)."""
    low = " ".join(line.lower().split())
    return (len(line) <= NAME_MAX and len(line.split()) <= 6 and any(c.isalpha() for c in line)
            and low not in CHROME and not _CONTROL.match(low))


def _norm(s):
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def new_threads(rows, messages, people):
    """The rows whose newest line is a new inbound one (the module docstring's rule), each `{key, from, at}` with `at` an ISO date; `messages` and `people` are the stores' rows."""
    names = {p.get("id"): _norm(p.get("name")) for p in people if isinstance(p, dict)}
    out = []
    for r in rows:
        if not r["inbound"]:
            continue
        me = _norm(r["name"])
        mine = [m for m in messages if m.get("direction") == "inbound" and str(m.get("medium") or "").startswith("linkedin")
                and me and me in (_norm(m.get("from")), names.get(m.get("person_id")))]
        days = [str(m.get("sent_on") or "")[:10] for m in mine]
        newest, day = max(days, default=""), r["day"].isoformat()
        prev = _norm(r["preview"]).rstrip("…")[:40]
        seen_today = any(d == day and prev and prev in _norm(m.get("body")) for d, m in zip(days, mine))
        if day > newest or (day == newest and not seen_today):
            out.append({"key": re.sub(r"[^a-z0-9]+", "-", r["name"].lower()).strip("-"), "from": r["name"], "at": day})
    return out


def judge(text, today, messages, people, standing=None):
    """`(reason or None, threads)` for one read of the list: `reason` is a `MESSAGES_REASONS` word when it was not read (the module docstring's order, after `no-browser` and `tool-error`,
    which `run` decides from its arguments)."""
    if standing:
        return "linkedin-warning", []
    if not str(text).strip():
        return "no-text", []
    kind = text_warning(text)
    if kind:
        return ("signed-out" if kind == "sign-in" else "linkedin-warning"), []
    rows = parse_rows(text, today)
    return (None, new_threads(rows, messages, people)) if rows else ("no-text", [])


NEVER = " (LinkedIn may be sending its notifications to a mailbox this profile does not sweep, or they are turned off)"
NONE_SWEPT = "no mailbox has been swept for LinkedIn notification emails (people_mail.py sweeps them)"
NO_NAME = "(no sender name in the subject)"


def _plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def linkedin_tail(recs, since):
    """The tail of the NOT READ line, one of FOUR, decided by the notices `people_mail.py` records on its `swept` rows (`counts.linkedin`, `mailparts/linkedin_notices.linkedin_notice`) for the window
    since the last read (`since`: `YYYY-MM-DD` or an ISO time, None for never), and a gap in the evidence is never "nobody wrote":

      N LinkedIn notification emails since then name: <names>                    at least one subject matched `LINKEDIN_MESSAGE_HINTS`
      N LinkedIn notification emails since then, none matched a known pattern    mail from a LinkedIn sender arrived and no hint matched (another locale, a changed template)
      no LinkedIn notification email arrived in any swept mailbox                swept, none since then (`NEVER` is added when none EVER did)
      no mailbox has been swept for LinkedIn notification emails                 no `swept` row carries the list: a missing thing is not an empty one

    A notice is one `source`, however many overlapping windows recorded it."""
    swept = [r for r in recs if r.get("event") == "swept" and r.get("ok") and isinstance(r.get("counts"), dict) and isinstance(r["counts"].get("linkedin"), list)]
    if not swept:
        return NONE_SWEPT
    seen = {}
    for r in swept:
        for n in r["counts"]["linkedin"]:
            seen.setdefault(n["source"], n)
    cut = str(since or "").replace("T", " ")[:16]
    mine = sorted((n for n in seen.values() if n["on"] > cut), key=lambda n: n["on"])
    if not mine:
        return "no LinkedIn notification email arrived in any swept mailbox" + ("" if seen else NEVER)
    head = "%s since then" % _plural(len(mine), "LinkedIn notification email")
    if not any(n["hint"] for n in mine):
        return head + ", none matched a known pattern"
    names = []
    for n in mine:
        if n["hint"] and (n["name"] or NO_NAME) not in names:
            names.append(n["name"] or NO_NAME)
    return "%s name: %s" % (head, ", ".join(names))


def not_read_line(reason, recs):
    """`LINKEDIN MESSAGES NOT READ: <reason> · last read <date> · <tail>` (design 3.10): the tail is `linkedin_tail`, the notification-email fallback for the window since the last read."""
    last = LP.last_messages_read(recs)
    since = last["at"] if last else None
    parts = ["LINKEDIN MESSAGES NOT READ: %s" % reason, "last read %s" % (since[:10] if since else "never")]
    if reason == "linkedin-warning":
        parts.append(TURN_ON)
    return " · ".join(parts + [linkedin_tail(recs, since)])


def _rows(root, name):
    try:
        with open(os.path.join(root, "data", name + ".jsonl"), encoding="utf-8") as fh:
            return [json.loads(ln) for ln in fh if ln.strip()]
    except (OSError, ValueError):
        return []


def _open(recs, run_id):
    return any(r.get("event") == "start" and r.get("run_id") == run_id for r in recs) and not any(r.get("event") == "end" and r.get("run_id") == run_id for r in recs)


def _usage(args, pane_states, recs):
    """The refusal sentence for an unusable call, or None."""
    given = [n for n, v in (("--page-file", args.page_file), ("--tool-error", args.tool_error), ("--no-browser", args.no_browser or None)) if v is not None]
    if len(given) != 1:
        return "inbox: give exactly one of --page-file, --tool-error, --no-browser (got %s)" % (", ".join(given) or "none")
    if args.pane_line is not None and args.pane_line not in pane_states:
        return "inbox: --pane-line %r is not one of %s" % (args.pane_line, ", ".join(pane_states))
    try:
        args.today and datetime.date.fromisoformat(args.today)
    except ValueError:
        return "inbox: --today %r is not YYYY-MM-DD" % args.today
    if args.ext is not None and (not args.no_browser or args.ext not in EXTENSION_CODES):
        return "inbox: --ext goes with --no-browser and is one of %s" % ", ".join(EXTENSION_CODES)
    return None if _open(recs, args.run) else "inbox: run %s is not open (journal.py --start opens one)" % args.run


def _read_text(path):
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def run(root, args, pane_states, out=print, today=None):
    """Judge one message-list read, write the one `scope: messages` row, print the result. Exit 0 read (even with no new thread), 2 not read, 3 unusable input (nothing written)."""
    recs = read(root)
    why = _usage(args, pane_states, recs)
    if why:
        out(why)
        return EXIT_UNUSABLE
    today = today or (datetime.date.fromisoformat(args.today) if args.today else datetime.date.today())
    text, reason, threads, ext = "", None, [], None
    if args.no_browser:
        reason, ext = "no-browser", (args.ext or ("tools-absent" if args.attended else "unattended-unprobed"))
    elif args.tool_error is not None:
        reason = "tool-error"
    else:
        try:
            text = _read_text(args.page_file)
        except (OSError, UnicodeDecodeError) as exc:
            out("inbox: cannot read %s: %s" % (args.page_file, exc))
            return EXIT_UNUSABLE
        reason, threads = judge(text, today, _rows(root, "messages"), _rows(root, "people"), SS.warning_for_run(recs, args.run))
    LP.record_messages_pass(root, args.run, len(threads), reason is None, reason, pane=args.pane_line, ext=ext)
    if args.json:
        out(json.dumps({"read": reason is None, "reason": reason, "threads": threads, "pane": args.pane_line}))
    elif reason:
        out(not_read_line(reason, recs))
    else:
        for t in threads:
            out('THREAD %s from="%s" at=%s new' % (t["key"], t["from"], t["at"]))
        out("MESSAGES threads_new=%d read=yes" % len(threads))
    return EXIT_READ if reason is None else EXIT_NOT_READ
