"""draft_sources: the one place that says what the drafter may be asked to draft (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.3, 3.4; DR1, dev 1133 b and c).

Drafts come from events, and from nothing else. There are THREE source kinds, a line is `<kind>:<id>`, and every other line is refused:

    inbound:<message id>        a person wrote (email or LinkedIn) and the thread is owed a reply: a row of the messages-from-people block with no staged draft
    recruiter-batch:<YYYY-MM>   the month's recruiter check-ins: `scheduling/recruiters.decide` says `batch` and names at least one recruiter
    play:<opp id>:<step id>     the next message of a pursued role's plan after something happened on it (`play_drafts.py --json`, read as a child); a handed-in line is verified by that child

`dispatch_packet.py --drafts` builds the drafter's brief from these and prints it, one dispatch for everything the run owes. It prints NOTHING when there is
nothing to draft and exits 1 (`NOTHING`), so the run's reply step is gated on that exit code (a quiet run dispatches no agent). Nothing that used to produce a
draft line (the 3B7 `--due` timetable, a reach-out budget, a warm-path step, a quiet-recruiter rule) is a source, so a line of one of those shapes is `Refused` however it
reaches this module. A play step is a source only as the `play:` line `play_drafts.py` computes or a hand-in it verifies, and never with `--contact` (PL6). A plan path that cannot
be read degrades only the play sources (PL17): the replies and the recruiter batch are printed and the exit stays 0 when any exists.

An inbound source is at most `MAX_REPLIES` per dispatch; the rest, and a row with no stored message to answer, are `left`, each with the one command that drafts it
(`/jobsearch:reply contact:<person id>`).

PURE: this module reads no profile and imports no entry point. The caller (`dispatch_packet.py`) hands it the messages block's rows, the recruiter decision and a
lookup for the newest inbound message of a person. Python 3.9+, standard library only."""

import json
import re

KINDS = ("inbound", "recruiter-batch", "play")
MAX_REPLIES = 10
NOTHING, REFUSED, UNREADABLE = 1, 2, 3          # exit codes after 0 (a brief was printed): nothing to dispatch, a line refused, a read failed
REPLY_COMMAND = "/jobsearch:reply contact:%s"
_IDS = {"inbound": re.compile(r"^\S+$"), "recruiter-batch": re.compile(r"^\d{4}-(0[1-9]|1[0-2])$"), "play": re.compile(r"^[^\s:]+:[^\s:]+$")}


class Refused(ValueError):
    """A line that is not one of the three source kinds, or names something this run did not find."""


def parse_line(text):
    """`(kind, id)` of a draft source line, or `Refused`. Anything but `inbound:<id>`, `recruiter-batch:<YYYY-MM>` or `play:<opp id>:<step id>` is refused."""
    line = str(text).strip()
    kind, sep, ident = line.partition(":")
    if not sep or kind not in KINDS or not _IDS[kind].match(ident):
        raise Refused("%r is not a draft source: the drafter takes exactly %s (as kind:id), and nothing else is a source" % (line[:80], ", ".join(KINDS)))
    return kind, ident


def in_reply_to(message):
    """`<account>:<uid>` of a stored EMAIL message (the last two parts of its `gmail:<account>:<uid>` source), else None: a LinkedIn message has none."""
    parts = str((message or {}).get("source") or "").split(":")
    medium = str((message or {}).get("medium") or "")
    return "%s:%s" % (parts[-2], parts[-1]) if medium.startswith("email") and len(parts) >= 3 and parts[-1].isdigit() else None


def inbound_sources(rows, newest, cap=MAX_REPLIES, only=None):
    """`(sources, left, drafted)` from the messages block's `rows`. `newest(person id)` is that person's newest stored inbound message or None. A row with a
    staged draft is `drafted` (never drafted twice); the first `cap` of the rest that have a stored message are sources, oldest act-by first (the order of `rows`);
    the others are `left` with the reason. `only` limits the rows to one person id and lifts the cap (`/jobsearch:reply contact:<id>`)."""
    sources, left, drafted = [], [], []
    for row in rows:
        if only is not None and row["person_id"] != only:
            continue
        if row.get("draft"):
            drafted.append(row)
            continue
        msg = newest(row["person_id"])
        if not (msg and msg.get("id")):
            left.append(dict(row, why="no stored message to answer"))
        elif only is None and len(sources) >= cap:
            left.append(dict(row, why="over the %d replies one dispatch carries" % cap))
        else:
            sources.append({"kind": "inbound", "id": msg["id"], "line": "inbound:%s" % msg["id"], "person_id": row["person_id"], "name": row["name"],
                            "channel": row["channel"], "asked": row["asked"], "inbound_on": row["inbound_on"], "act_by": row["act_by"],
                            "in_reply_to": in_reply_to(msg)})
    return sources, left, drafted


def batch_source(decision, person_of):
    """The `recruiter-batch:<YYYY-MM>` source of a `scheduling/recruiters.decide` answer, or None unless it is a `batch` that names a recruiter. `person_of` maps a
    channel id to the person id on the channel (None for no person)."""
    if decision.get("state") != "batch" or not decision.get("batch"):
        return None
    people = [{"channel_id": cid, "label": label, "last": None if last is None else last.isoformat(), "days": days, "person_id": person_of.get(cid)}
              for cid, label, last, days in decision["batch"]]
    return {"kind": "recruiter-batch", "id": decision["month"], "line": "recruiter-batch:%s" % decision["month"], "gap_weeks": decision["gap_weeks"],
            "recruiters": people}


def choose(handed, computed):
    """The sources of the dispatch, in the order inbound, recruiter-batch, play. `computed` is the sources the scripts found; `handed` the lines the caller was
    given: each is parsed (`Refused` on any other shape) and must be one `computed` found (a hand-fed line cannot draft what the selection did not pick)."""
    found = {s["line"]: s for s in computed}
    for text in handed:
        kind, ident = parse_line(text)
        line = "%s:%s" % (kind, ident)
        alt = kind == "play" and any(s.get("opp_id") == ident.split(":")[0] and s.get("trigger") in ("alternative", "asked") for s in computed)   # the child already judged the hand-in:
        # "draft it" drafts the role's due alternative (review 3 item 8), or the plan's next step when there is no other route (review 4)
        if line not in found and not alt:
            raise Refused("%s is not a source this run found (%s)" % (line, WHY_NOT[kind]))
    return sorted(found.values(), key=lambda s: (KINDS.index(s["kind"]), s["line"]))


WHY_NOT = {"inbound": "no owed reply with that message", "recruiter-batch": "no recruiter batch is due for that month", "play": "that is not the role's next message"}


def plan_result(code, out, err, today=""):
    """`(sources, left, note, refused)` from the exit code, stdout and stderr of `play_drafts.py --json` run as a child. Exit 0: the JSON's `sources`, and each role named instead of
    drafted as a `left` row (its `name` the role, its `why` the reason, its `command` for the session or None). Exit 2: the hand-in was refused (`refused` is stderr's line). Any other
    exit, or output that is not the JSON: no sources and a `note`, `NOT CHECKED: next messages (<what>)`, so only the play sources degrade (PL17, `Refused` never raised)."""
    lines = [x for x in err.splitlines() if x.startswith(("REFUSED: ", "NOT CHECKED"))]      # the child's own line; its startup notices are not it
    if code == 2:
        return [], [], None, (lines[0].replace("REFUSED: ", "", 1) if lines else "the plan refused it")
    try:
        doc = json.loads(out) if code == 0 else None
    except ValueError:
        doc = None
    if not isinstance(doc, dict):
        return [], [], (lines or ["NOT CHECKED: next messages (the plan path could not be read)"])[0], None
    left = [{"name": n["opp_id"], "why": n["line"], "person_id": None, "command": n.get("command"), "kind": "play"} for n in doc.get("not_drafted") or []]
    return doc.get("sources") or [], left, (doc.get("told") or [None])[0], None      # `told`: a hand-in that found no other route says so in one line (review 4, item 8)


def plan_sources(plans, owed, room, handed, only):
    """`(sources, left, notes)` of the plan, from `plans(owed, cap, hand_in)` (the child's `plan_result`). The run's own computation first, then each handed-in `play:` line, which
    overrides the computed one of the same line (its trigger is `asked`) and raises `Refused` when the child refuses it. `--contact` (`only`) computes none and refuses a handed one."""
    plays = [h for h in handed if str(h).strip().startswith("play:")]
    if only is not None:
        if plays:
            raise Refused("a play line is never drafted for one person's reply (--contact): %s" % plays[0])
        return [], [], []
    got, left, note, _refused = plans(owed, room, None)
    notes = [note] if note else []
    found = {s["line"]: s for s in got}
    for text in plays:
        kind, ident = parse_line(text)
        more, _l, told, refused = plans(owed, 1, ident)
        if refused:
            raise Refused(refused)
        notes += [told] if told else []
        found.update({s["line"]: s for s in more})
    return list(found.values()), left, notes


def gather(block, g, owed_inbound, decide, handed=(), only=None, plans=None):
    """`(sources, left, notes, failed)` for one run. `block` is `your_move.messages_block`'s answer, `g` the profile's graph, `owed_inbound(g, person id)` the newest-inbound
    reader (`reach.owed.inbound`) and `decide()` the recruiter decision (`scheduling.recruiters.decision_for`; it raises `ValueError` when a store cannot be read).
    `plans(owed person ids, room, hand-in or None)` (every person with a row in the messages block, a staged-but-unsent reply included: the reply goes first until it is sent or discarded, and a draft already marked sent or moot is not one; dev #1143) is `plan_result` of the child `play_drafts.py --json` (None: no plan path). `notes` are lines for the session (a missed batch, a
    part that could not be read, the plan path's `NOT CHECKED`) and `failed` the ones that are `NOT CHECKED` for a store the inbound or batch read: a part that fails never hides
    another, and it is said, never read as nothing. `Refused` propagates."""
    notes, failed = [], []
    if not block.get("checked", True):
        failed.append(block["lines"][0])
    inbound, left, _drafted = inbound_sources(block.get("rows") or [], lambda pid: owed_inbound(g, pid), only=only)
    owed = [r["person_id"] for r in block.get("rows") or [] if not (r.get("draft") or {}).get("closed")]      # every row, a staged-but-unsent reply included: the reply goes first until it is sent
    # or its draft is discarded; a reply entry already marked sent or moot holds nothing (dev #1143, review item 3; second review item 3)
    batch = None
    if only is None:
        try:
            decision = decide()
        except ValueError as e:
            failed.append("NOT CHECKED: the recruiter batch (%s)" % e)
        else:
            people = {cid: c.get("person_id") for cid, c in g.by_id.get("channels", {}).items()}
            batch = batch_source(decision, people)
            if decision["state"] == "missed":
                notes.append(decision["line"])

    if plans is None:
        plays, plan_left, plan_notes = [], [], []
    else:
        plays, plan_left, plan_notes = plan_sources(plans, owed, max(0, MAX_REPLIES - len(inbound)), handed, only)
    return choose(handed, inbound + ([batch] if batch else []) + plays), left + plan_left, notes + plan_notes, failed


def left_text(row):
    """The text of a `left` row after `NOT DRAFTED · `: a reply names the person and the command that drafts it; a plan row is the line `play_drafts.py` printed, and the session's command."""
    if row.get("kind") == "play":
        return "%s%s" % (row["why"], (" · " + row["command"]) if row.get("command") else "")
    return "%s · %s · draft it with %s" % (row["name"], row["why"], REPLY_COMMAND % row["person_id"])


def _play_lines(s):
    out = ["SOURCE %s" % s["line"], "  role     %s · plan %s" % (s["role"], s["plan_id"]),
           "  step     %s · touch_type %s · to %s: %s (contact:%s)" % (s["phrase"], s["touch_type"], s["to"], s["name"], s["person_id"]),
           "  say      %s" % (", ".join(s["say"]) if s["say"] else "(nothing licensed yet)"), "  route    %s" % s["route"], "  trigger  %s %s%s" % (s["trigger"], s["trigger_on"], " contact:%s" % s["trigger_person"] if s.get("trigger_person") else ""),
           "  why      %s" % s["why"], "  brief    brief.py --for contact:%s --opp %s" % (s["person_id"], s["opp_id"])]
    if s.get("channel"):
        out.append("  channel  %s: write on this channel, not the one the unanswered message used" % s["channel"])
    if s.get("with"):
        out.append("  with     the same person, one entry, one **Source:** line each: %s" % ", ".join(s["with"]))
    return out


def _source_lines(s):
    if s["kind"] == "inbound":
        reply = "in-reply-to %s" % s["in_reply_to"] if s["in_reply_to"] else "no stored uid (leave the In-reply-to line off)"
        return ["SOURCE %s · contact:%s · %s · %s · asked: \"%s\" · they wrote %s · act by %s · %s" % (
            s["line"], s["person_id"], s["name"], s["channel"], s["asked"], s["inbound_on"][:10] or "?", s["act_by"] or "?", reply)]
    if s["kind"] == "play":
        return _play_lines(s)
    out = ["SOURCE %s · %d recruiter(s) with no contact in %d weeks: one check-in each, short, no ask beyond staying in touch" % (s["line"], len(s["recruiters"]), s["gap_weeks"])]
    for r in s["recruiters"]:
        last = "never contacted" if r["last"] is None else "last contact %s (%d days ago)" % (r["last"], r["days"])
        out.append("  channel:%s · %s · %s · %s" % (r["channel_id"], r["label"], last, ("contact:%s" % r["person_id"]) if r["person_id"] else "no person on record (create one)"))
    return out


def render(today, sources, left):
    """The drafter's brief: a header, every source with the exact `**Source:**` value it carries, and what was `left` (each with its command). Empty for no sources."""
    if not sources:
        return []
    out = ["DRAFTS %s · %d source(s) · ONE outreach-drafter dispatch" % (today, len(sources)),
           "  Each draft carries `**Source:** <the line after SOURCE>` and nothing else is a source (kinds: %s). A reply that closes the thread (a rejection, or \"not my search\" "
           "with no pointer) gets no draft: say so. A `play:` source's entry also carries `**Trigger:** <its trigger line, kind and day>`, copied the same way." % ", ".join(KINDS)]
    for s in sources:
        out += _source_lines(s)
    for row in left:
        out.append("NOT DRAFTED · %s" % left_text(row))
    return out
