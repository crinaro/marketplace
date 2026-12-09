"""Messages to send: the second of the page's TWO sections (jobsearch 0.97.0, dev 1139, criterion DB1; design §3.6, §3.3, §3.8).

    build(drafts, letters, owed)                -> (items, closed)   the section's items, and the keys of letters that are over
    render(items, owed_notes, letters_note, ledger, pd) -> (html, n)  the section; `n` is the whole count of messages
    source_of(blocks), recipient_of(blocks)     -> str | None        a staged entry's `**Source:**` value and `**To:** contact:<id>`

An ENTRY (the loader's) is a dict: `title`, `blocks` (`drafts.parse_drafts`' typed blocks), `key` (the record key, `your_move.entry_keys`),
`state` (the precondition state) and `medium`. `owed` is `your_move.messages_block(...)["rows"]`: a person who wrote to you and is owed a
reply, oldest act-by first. The item kinds, in the page's order:

    reply            a staged reply draft, or an owed reply with no draft (shown with its `/jobsearch:reply` line). Any staged draft
                     that is not a recruiter-batch draft is a reply: the three source kinds of design §3.3 are `inbound`, `recruiter-batch`
                     and `pursue`, and a draft that names none of them is still a message the person must see, never a lost record
    recruiter-batch  this month's drafts (`**Source:** recruiter-batch:<YYYY-MM>`), under ONE heading, `caps.RECRUITER_BATCH_NAMES_CAP`
                     names and then one counted line
    letter           a cover letter or form answer for a pursued role. A letter whose `**Status:**` line is closed (`_entry_status.is_closed`:
                     sent, submitted, applied or moot) is OVER and is never listed (dev 1139 b): the loader's precondition rule reads `sent`
                     only, so a SUBMITTED letter would otherwise stay on the page

    next             the next message of a pursued role's plan, staged by the daily run (`**Source:** play:<opp id>:<step id>`; design §15.4, jobsearch 0.97.0 B7c3, dev 1143):
                     `<Name> · <role at company> · <step phrase>`, then the why line, then the entry's own send controls. It sits between `reply` and `recruiter-batch`, is keyed like a
                     staged reply (the entry key), and counts against the cap. The words come from the entry's `play` (`planning/gather.staged_lines`, built from `reach/play_phrases`
                     and `reach/play_draft.WHY`): never a step id, an opp id, a token or a script line. An entry the plan cannot describe has no `play` and stays a `reply`, so it is
                     never hidden. A superseded entry (`moot-derived`, the plan moved on) is not rendered

    new-contact      a stranger's job-related message the sweep stored cold (`join: cold`, design §14.1, dev #1143 (Q4)) with the open question about its sender: ONE line per
                     open question, `<sender> · "<subject>" · <date>`, then both settling commands, `/jobsearch:reply message:<id>` (reply) and
                     `/jobsearch:reply message:<id> --ignore` (ignore). It sits between `reply` and `next`, counts against the cap, and has no draft: a cold message is a
                     choice between reply and ignore, so nothing is drafted until the person picks reply (the one exception to "drafted by default"; OURS). It is not a
                     primary row of the ledger (no `data-rec`: an ask is an OFF-PAGE record the panel carries), so a shown one stays `elsewhere:panel` and one past the cap is
                     counted in the `+K more` line like every other item (`render`).

THE CAP IS A NUMBER, `caps.MESSAGES_CAP` (12), over ITEMS (the batch is one item, its names capped separately). The messages past it
are one counted line (`data-more="messages:K"`, K the RECORDS in the trimmed items, a REMAINDER in the ledger), never silently dropped.

A person's owed reply with no draft is the primary row `person:<id>`; a draft is the primary row `<its entry key>`. Nothing here sends: the
page copies a prompt, and every message waits on the person (the work-through button, `levels.group_button`).

ALWAYS ON THE PAGE, with one sentence when there is nothing to send. When the owed-reply read could not be made the section says `NOT CHECKED`
(`owed_notes`), never an empty list that reads as nobody wrote. Pure: no I/O, no clock, no import of a flat script. Python 3.9+, stdlib only."""
import re

from _entry_status import is_closed
from dashboard import caps, levels
from dashboard.actions_ui import group_attr
from dashboard.drafts import _row
from dashboard.markup import _rec_attrs, esc, theirs
from reach import owed as _owed

SECTION = "messages"
KINDS = ("reply", "new-contact", "next", "recruiter-batch", "letter")
SUPERSEDED = "moot-derived"          # `precondition`'s derived state: the loader ledgers such an entry `terminal` and never passes it; this is the second guard
EMPTY = "No message waits on you right now."
ASK = "Show me every message waiting for me to send."
DRAFT_COMMAND = _owed.DRAFT_COMMAND
_SOURCE = re.compile(r"^\*\*Source:\*\*\s*(\S+)", re.M | re.I)
_PLAN_LINE = re.compile(r"^\*\*(?:Source:\*\*\s*play:|Trigger:\*\*)", re.I)
_TO = re.compile(r"^\*\*To:\*\*\s*contact:(\S+)", re.M | re.I)


def _meta_text(blocks):
    return "\n".join(line for kind, val in blocks if kind == "meta" for line in val)


def source_of(blocks):
    """The entry's `**Source:**` value (`inbound:<id>`, `recruiter-batch:<YYYY-MM>`, `play:<opp id>:<step id>`), or "" when it names none."""
    m = _SOURCE.search(_meta_text(blocks))
    return m.group(1) if m else ""


def recipient_of(blocks):
    """The person id of the entry's `**To:** contact:<id>` line, or None."""
    m = _TO.search(_meta_text(blocks))
    return m.group(1) if m else None


def build(drafts, letters, owed, contacts=()):
    """`(items, closed)`. `drafts` and `letters` are the open entries of the two staged files; `owed` the owed-reply rows; `contacts` the open new-contact questions
    (`reach/asks.open_new_contacts`: `{ask, message}`). `closed` is the keys of the letters whose own `**Status:**` line says they are over: the loader ledgers them
    `terminal`."""
    drafts = [d for d in drafts if d.get("state") != SUPERSEDED]
    batch = [d for d in drafts if source_of(d["blocks"]).startswith("recruiter-batch:")]
    nexts = [d for d in drafts if d not in batch and d.get("play") and source_of(d["blocks"]).startswith("play:")]
    replies = [d for d in drafts if d not in batch and d not in nexts]
    by_person = {}
    for d in replies:
        by_person.setdefault(recipient_of(d["blocks"]), d)
    items, used = [], set()
    for row in owed:
        d = by_person.get(row["person_id"])
        if d is not None:
            used.add(d["key"])
        items.append({"kind": "reply", "row": row, "entry": d, "records": [d["key"] if d else "person:%s" % row["person_id"]]})
    items += [{"kind": "reply", "row": None, "entry": d, "records": [d["key"]]} for d in replies if d["key"] not in used]
    items += [{"kind": "new-contact", "ask": c["ask"], "message": c["message"], "records": ["ask:%s" % c["ask"]["id"]]} for c in contacts]
    items += [{"kind": "next", "entry": d, "records": [d["key"]]} for d in nexts]
    if batch:
        month = source_of(batch[0]["blocks"]).split(":", 1)[1]
        items.append({"kind": "recruiter-batch", "month": month, "entries": batch, "records": [d["key"] for d in batch]})
    closed = [l["key"] for l in letters if is_closed(_meta_text(l["blocks"]))]
    items += [{"kind": "letter", "entry": l, "records": [l["key"]]} for l in letters if l["key"] not in closed]
    return items, closed


def _line(d, pd, full=True):
    """A staged entry's primary row: its tick box, its state, its hand-off and its text in a closed fold (`drafts._row`)."""
    return _row(d["title"], d["blocks"], d["key"], d["state"], pd, levels.row_pick(pd, d["key"], d["title"], 1), full, d.get("medium"))


def _owed_head(row):
    return ('<div class="sub msg-ask">%s &middot; %s &middot; asked: %s &middot; act by %s</div>'
            % (theirs(row["name"], "person-name"), esc(row["channel"]), theirs("“%s”" % row["asked"], "message-snippet"),
               esc(_owed.day_text(_owed.day_of(row.get("act_by"))))))


def _reply(it, pd):
    row, d = it["row"], it["entry"]
    if d is not None:
        return '<div class="msg-item" data-kind="reply">%s%s</div>' % (_owed_head(row) if row else "", _line(d, pd))
    key = it["records"][0]
    return ('<div class="draft msg-item" data-kind="reply"%s data-subject="%s"><div class="draft-title">%s '
            '<span class="chip action">no draft</span></div>%s<div class="sub">Not drafted: <code>%s</code></div></div>'
            % (_rec_attrs(key), esc(key), theirs(row["name"], "person-name"), _owed_head(row), esc(DRAFT_COMMAND % row["person_id"])))


def _new_contact(it):
    """A stranger who wrote about a job: `<sender> · "<subject>" · <date>`, then the two commands that settle it. The sender's name and the subject are theirs (wrapped); the
    commands are the engine's, so the NO CLI scan reads them. Nothing here is drafted or sent."""
    ask, msg = it["ask"], it["message"] or {}
    mid = ask.get("message_id")
    return ('<div class="msg-item" data-kind="new-contact"><div class="sub msg-new">%s &middot; %s &middot; %s</div>'
            '<div class="sub msg-new-cmds">reply: <code>/jobsearch:reply message:%s</code> &middot; ignore: <code>/jobsearch:reply message:%s --ignore</code></div></div>'
            % (theirs(ask.get("sender_name") or ask.get("sender_address") or "?", "person-name"),
               theirs("“%s”" % (msg.get("subject") or "(subject not on file)"), "message-snippet"),
               esc(_owed.day_text(_owed.day_of(msg.get("sent_on") or ask.get("created")))), esc(str(mid)), esc(str(mid))))


def _next(it, pd):
    """The next message: for each role it answers, `<Name> · <role> · <step phrase>` and the why line (the person's own words wrapped as theirs; the sentences are the engine's, so the NO CLI scan reads them), then the entry's primary row."""
    d, heads = it["entry"], ""
    for name, role, phrase, why in d["play"]:
        heads += '<div class="sub msg-next">%s &middot; %s &middot; %s</div><div class="sub msg-why">%s</div>' % (theirs(name, "person-name"), theirs(role, "role-title"), esc(phrase), esc(why))
    return '<div class="msg-item" data-kind="next">%s%s</div>' % (heads, _line(dict(d, blocks=_without_plan_lines(d["blocks"])), pd))


def _without_plan_lines(blocks):
    """The entry's blocks without its `**Source:** play:<opp id>:<step id>` and `**Trigger:**` lines: the row's meta line prints the other meta lines, and a step id and an opp id are never shown (design §15.4)."""
    return [(kind, [ln for ln in val if not _PLAN_LINE.match(ln)]) if kind == "meta" else (kind, val) for kind, val in blocks]


def _batch(it, pd, ledger):
    """`(html, K)`: the batch group, its first `RECRUITER_BATCH_NAMES_CAP` names as one-line rows, and K the names left off the page."""
    shown, rest = caps.cut(it["entries"], caps.RECRUITER_BATCH_NAMES_CAP)
    ledger.cover_set("recruiter-batch", [d["key"] for d in shown], [d["key"] for d in rest])
    return ('<div class="msg-item" data-kind="recruiter-batch"><h3 class="dgroup">Recruiter batch %s <span class="tcount">%d</span></h3>%s%s</div>'
            % (esc(it["month"]), len(it["entries"]), "".join(_line(d, pd, False) for d in shown),
               levels.more_line("recruiter-batch", len(rest), "recruiters in this month's batch",
                                "Show me every recruiter in this month's batch."))), len(rest)


def render_item(it, pd, ledger):
    """`(html, K)`: one item's html (a reply, the batch group or a letter) and K, the records of it left off the page (a batch's names past its cap)."""
    if it["kind"] == "reply":
        return _reply(it, pd), 0
    if it["kind"] == "new-contact":
        return _new_contact(it), 0
    if it["kind"] == "next":
        return _next(it, pd), 0
    if it["kind"] == "recruiter-batch":
        return _batch(it, pd, ledger)
    return '<div class="msg-item" data-kind="letter">%s</div>' % _line(it["entry"], pd), 0


def render(items, owed_notes, letters_note, ledger, pd):
    """`(html, n)`: the section. `n` is the whole count of messages (records). `owed_notes` are the owed-reply read's `NOT CHECKED` header line
    (a string), `letters_note` the letters' own notice html (`drafts.letters_notice`, or "")."""
    shown, rest = caps.cut(items, caps.MESSAGES_CAP)
    records = lambda group: [k for it in group for k in it["records"]]            # noqa: E731
    n, n_shown = len(records(items)), len(records(shown))
    ledger.cover_set(SECTION, [k for it in shown if it["kind"] not in ("recruiter-batch", "new-contact") for k in it["records"]], records(rest))
    parts = [render_item(it, pd, ledger) for it in shown]
    html, cut = "".join(p[0] for p in parts), sum(p[1] for p in parts)
    n_boxes = html.count('class="pick"')
    body = (levels.group_button(pd, "Work through", n_boxes, len(records(rest)) + cut)
            + (html or '<div class="sub">%s</div>' % esc(EMPTY)) + levels.more_line(SECTION, len(records(rest)), "messages", ASK))
    notes = "".join('<div class="note">&#9940; <strong>%s</strong></div>' % esc(t) for t in owed_notes)
    return ('<section data-section="%s" id="%s"><h2>Messages to send <span class="tcount">%d</span>%s</h2>'
            '<div class="sub" style="margin:-6px 0 10px">Nothing is sent without your approval. Each text is in its fold.</div>%s%s<div%s>%s</div></section>'
            % (SECTION, SECTION, n, levels.showing(n_shown, n) if n else "", notes, letters_note or "", group_attr(SECTION), body)), n
