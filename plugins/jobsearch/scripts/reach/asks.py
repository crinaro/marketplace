"""asks: whether one ask concerns one person (dev #475, public #118).

An ask joins a pursuit or a channel, never a person, so it counts against a contact only when that contact is the SOLE living
person its scope resolves to (`_ask_concerns_person`). `g` is a `graph.Graph`, passed in: this module imports no entry point.
Moved out of `brief.py` unedited (jobsearch 0.91.0 B4 step A); `brief.is_stale` calls it. Capability module of `brief.py`.

The `sibling` ask (jobsearch 0.97.0, dev 1136; design 3.9, 4.4): "is this role the same one as that one?". One row per SORTED pair of opportunity rows, written by
`pipeline_index.py --siblings --file`, never a merge. `a` is the row asked about, `b` the row it may repeat, `shape` why they were paired
(`capture_identity.siblings`), `ratio` the title cores' similarity. It resolves as `fold` (`record.py link-sibling <a> --into <b>`, the ONE writer of
`duplicate_of`; no second verb exists) or `distinct` (the pair is never asked again: the row stays, keyed on the sorted pair).

The `new-contact` ask (jobsearch 0.97.0, dev #1143 (Q4); design 14.1): "a stranger wrote about a job: add them, or ignore?". It is a `kind: suggestion` ask with
`suggest: "person"`, `message_id` (the stored cold message), `sender_name` and `sender_address` (lowercased), written by `people_mail.py` in the sweep that stored the
message: one per sender address, none while one is open, none after one was resolved `ignored`. It resolves `added` (`/jobsearch:reply message:<id>`: the person is
added and the message is theirs) or `ignored` (`--ignore`; the sender's message BODIES are removed and the rows stay, the store is append-only; a later `reply` still adds them, dev #1143 review item 10). `contact_row` builds it, `asked_addresses` reads which
senders are open or ignored, `open_new_contacts` is the dashboard's reader.
Python 3.9+, standard library only."""

import hashlib

SIBLING = "sibling"
NEW_CONTACT = "person"                                   # the `suggest` value of a new-contact ask
CONTACT_RESOLUTIONS = ("added", "ignored")
SIBLING_SHAPES = ("abbreviation", "subset", "overlap", "aggregator", "repost")
RESOLUTIONS = ("fold", "distinct")


def _ask_concerns_person(g, ask, person_id):
    """dev #475 (public #118) — an ask joins `opp_id`/`channel_id`, never a person directly
    (asks.jsonl's own field list has no `person_id`), so on a pursuit or channel that has MORE
    THAN ONE person involved — a hiring manager and a recruiter on the same opportunity, say —
    the ask cannot be attributed to either one specifically. `is_stale()` used to flag staleness
    for ANY contact sharing that opp/channel the moment the ask resolved, even when it was
    really the OTHER party's ask that closed. That is the too-broad predicate this narrows:
    an ask counts against a contact only when that contact is the SOLE person its own scope
    resolves to. An ambiguous, shared scope is a false-positive risk, not evidence this
    particular contact's brief moved — so it is excluded rather than guessed at."""
    opp_id, channel_id = ask.get("opp_id"), ask.get("channel_id")
    if not opp_id and not channel_id:
        return False
    invs = g.involvements_for_opportunity(opp_id) if opp_id else g.involvements_for_channel(channel_id)
    people = set()
    for inv in invs:
        p = g.resolve_person(inv.get("person_id"))
        if p is not None:
            people.add(p["id"])
    return people == {person_id}


def sibling_id(a_id, b_id):
    """The stable id of the ask about a pair, the same for either order: one row per sorted pair, so filing twice is refused as a duplicate id."""
    lo, hi = sorted((str(a_id), str(b_id)))
    return "ask-sibling-%s--%s" % (lo, hi)


def sibling_row(pair, a_row, b_row, today):
    """The `asks.jsonl` row for one `siblings.pairs` pair. `title` and `ask` are plain sentences with no id in them; `opp_id` is `a`, which scopes the
    ask to the role it concerns (the validator resolves it). `today` is an ISO date."""
    return {"id": sibling_id(pair["a"], pair["b"]), "kind": SIBLING, "title": "Possible duplicate role",
            "ask": "Is %s the same role as %s? Fold them into one, or keep them distinct."
                   % (a_row.get("title") or "this role", b_row.get("title") or "that role"),
            "created": today, "opp_id": pair["a"], "a": pair["a"], "b": pair["b"], "shape": pair["shape"], "ratio": pair["ratio"]}


def open_siblings(asks, opps, terminal):
    """`{a opp id: (ask, b row)}` for the sibling asks still worth asking: open, both rows present, neither folded nor called distinct, and `a` not decided since (a role
    the person has since passed on needs no question). One per `a`; the earliest filed wins."""
    by_id = {o.get("id"): o for o in opps or () if isinstance(o, dict)}
    out = {}
    for ask in sorted((x for x in asks or () if isinstance(x, dict) and x.get("kind") == SIBLING and not x.get("resolved_on")),
                      key=lambda x: (str(x.get("created")), str(x.get("id")))):
        a, b = by_id.get(ask.get("a")), by_id.get(ask.get("b"))
        if (a is None or b is None or a.get("duplicate_of") or b.get("duplicate_of") or b["id"] in (a.get("distinct_from") or ())
                or a["id"] in (b.get("distinct_from") or ())):
            continue
        if a.get("verdict") not in (None, "undecided") or a.get("status") in terminal:
            continue
        out.setdefault(a["id"], (ask, b))
    return out


def is_new_contact(ask):
    """True for a new-contact ask (`kind: suggestion` with `suggest: "person"`), open or resolved."""
    return isinstance(ask, dict) and ask.get("kind") == "suggestion" and ask.get("suggest") == NEW_CONTACT


def contact_ask_id(message_id):
    """The stable id of the ask about one cold message: the same message is the same ask, so filing twice is refused as a duplicate id."""
    return "ask-contact-%s" % hashlib.sha1(str(message_id).encode("utf-8")).hexdigest()[:12]


def contact_text(name, address, subject=None):
    """The `ask` sentence of a new-contact question. `subject` is quoted when there is one; `recording/cold_contact._ignore` calls it with none, so an ignored stranger's
    subject is no longer in the profile (dev #1143 second review item 6)."""
    who = (name or "").strip() or address
    about = (" (%s)" % subject.strip()) if (subject or "").strip() else ""
    return "%s <%s> wrote to you about a job%s. Reply to add them as a contact, or ignore." % (who, address, about)


def contact_row(message_id, name, address, subject, today):
    """The `asks.jsonl` row for one cold message. `title` and `ask` are plain sentences with no id in them; the sender's own address is the thing to add. `today` is an
    ISO date; `address` is stored lowercased, the key `asked_addresses` matches."""
    who = (name or "").strip() or address
    return {"id": contact_ask_id(message_id), "kind": "suggestion", "title": "New contact: %s" % who,
            "ask": contact_text(name, address, subject),
            "created": today, "opp_id": None, "suggest": NEW_CONTACT, "message_id": message_id, "sender_name": name or None,
            "sender_address": str(address).strip().lower()}


def asked_addresses(asks):
    """`(open, ignored)`: the sender addresses (lowercased) with an OPEN new-contact ask, and with one resolved `ignored`. An address in neither was never asked about
    (or was added, and then joins by address like any contact)."""
    open_, ignored = set(), set()
    for a in asks or ():
        if is_new_contact(a) and a.get("sender_address"):
            addr = str(a["sender_address"]).strip().lower()
            if not a.get("resolved_on"):
                open_.add(addr)
            elif a.get("resolution") == "ignored":
                ignored.add(addr)
    return open_, ignored


def open_new_contacts(asks, messages):
    """The dashboard's reader: `[{ask, message}]` for every OPEN new-contact ask, the earliest filed first. `message` is the stored row the ask names, or None when it is
    not on file (the ask is still shown: a question about a sender is never dropped because its message is missing)."""
    by_id = {m.get("id"): m for m in messages or () if isinstance(m, dict)}
    mine = [a for a in asks or () if is_new_contact(a) and not a.get("resolved_on")]
    return [{"ask": a, "message": by_id.get(a.get("message_id"))} for a in sorted(mine, key=lambda x: (str(x.get("created")), str(x.get("id"))))]
