"""Findings of one topic, confirmed in one call (RDC-12, v5; `OWN 2026-11-26 (topic groups)`).

A topic is the subject a finding names: one of the subjects the person confirmed (TM-2), or the whole path, which the helper
adds to every list (`subjects.PATH`, `OWN 2026-11-26 (statements in the prompt)`). A finding's subject is set when it is
first proposed and checked against that list then; a revision has no subject field, so it cannot move a finding to another
topic. Members are picked by the helper, lowest ID first, among findings it holds eligible; the coordinator only names
the subject. Eligibility is read from records, never from wording: the kind the helper recorded, the result and status,
what each challenge was closed by, and what was recorded about the sources it cites. Six things in a statement keep a
finding alone however it was recorded: a line break or a control or format character, a quoted span, a link, the separator
the call uses, a name a person gave (RDC-11), and the words of an instruction recorded anywhere in the run (RDC-9). A group has at most `MOST` members and its call fits `CALL` characters;
a longer topic is several calls. The host's prompt allows or rejects a whole call: a member the person wants out is taken
out by the session (`group_take_out`), and a group the person rejected is never composed again as it was.
Pure functions over a run's state.
"""

import re
import unicodedata

from airpath import kinds, subjects
from readiness import actparts, runstate

MOST = 5
CALL = 600
SEPARATOR = " | "
# Owners, duplicates, exposures and funding candidates: one by one. The row's obligations are EVR-12's, which this plugin
# does not hold; its environment findings answer AIR-6's questions and are not obligations.
EXCLUDED = (kinds.FIVE, kinds.DUPLICATE, kinds.EXPOSURE, kinds.FUNDING)
QUOTES = '"“”„«»'
# The scheme's separator is two literals side by side, so that no line of this file reads as a connection string.
LINK = re.compile(r":" r"//|\bwww\.|\b[a-z0-9-]+\.(?:com|org|net|io|ai|gov|edu|co|uk|de|fr|info|biz|app|dev)\b|@[a-z0-9-]+\.",
                  re.IGNORECASE)
QUOTED_SPAN = 12
NAME_SHORTEST = 3
PERSON, REVISION = "person", "revision"


def closed_by(state, made, record):
    """How one objection to a finding was closed, or None. By the person: their decision of the dispute (TM-4), or their
    answer to the request, which they were shown in a read-back they approved (RDC-7). By a revision: the author revised
    the finding for it and the evidence checker supported the text after that revision (TM-4, TM-5). When the author
    only accepts an objection, or keeps the finding and gives a reason, the objection stays open."""
    if made.decision is not None:
        return PERSON
    if record.needs_person:
        answered = [name for name, held in state.answers.items() if held["need"] == record.id]
        if answered and all(name in state.read_back for name in answered):
            return PERSON
        return None
    if record.answer is not None and record.answer["act"] == "revised":
        after = record.answer["revision"]
        if any(check["act"] == "supported" and check["revision"] >= after for check in made.checks):
            return REVISION
    return None


def objection_counts(state, made):
    """(drawn, answered, closed) of a finding's objections: each one, each the author answered, each closed as above."""
    drawn = [record for record in runstate.challenges_of(state, made) if record.objected]
    return (len(drawn), sum(record.answer is not None for record in drawn),
            sum(closed_by(state, made, record) is not None for record in drawn))


def held_names(state):
    """The names of people this run holds (RDC-11): each owner a finding names, unless the run keeps roles only."""
    if state.settings.get("role_only"):
        return []
    names = []
    for made in state.findings.values():
        for part in made.content.get("parts", []):
            if part.get("name") == kinds.OWNER and part.get("text") and len(part["text"]) >= NAME_SHORTEST:
                names.append(part["text"])
    return names


def _text_reason(state, made):
    statement = made.content["statement"]
    if any(unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp") for char in statement):
        return "line_or_control"
    if SEPARATOR.strip() in statement:
        return "separator"
    if any(char in QUOTES for char in statement):
        return "quoted"
    folded = statement.casefold()
    for item in made.content["citations"]:
        quote = (item.get("quote") or "").casefold()
        if len(quote) >= QUOTED_SPAN and quote in folded:
            return "quoted"
    if LINK.search(statement):
        return "link"
    if any(name.casefold() in folded for name in held_names(state)):
        return "name"
    if any(len(body.get("quote") or "") >= QUOTED_SPAN and body["quote"].casefold() in folded
           for body in state.instructions.values()):
        return "instruction"
    return None


def alone(state, made):
    """Why a finding is confirmed alone and in no topic group, or None when it may be in one."""
    if made.subject != subjects.PATH:
        subject = state.subjects.get(made.subject)
        if subject is None or subject.withdrawn:
            return "no_topic"
    if made.kind in EXCLUDED:
        return "kind"
    if made.status != "supported" or made.result == "disputed" or made.confirmation is not None:
        return "status"
    cited = [item["source"] for item in made.content["citations"]]
    if any(state.sources.get(source, {}).get("kind") == "imported" for source in cited):
        return "imported"
    if any(body.get("source") in cited for body in state.instructions.values()):
        return "instruction"
    for record in runstate.challenges_of(state, made):
        if record.needs_person and closed_by(state, made, record) is None:
            return "request_open"
        if record.objected and closed_by(state, made, record) is None:
            return "challenge_open"
    return _text_reason(state, made)


def member_text(state, made):
    """One member as the call shows it: ID, result and basis, its counts, and the statement whole, never shortened."""
    drawn, answered, closed = objection_counts(state, made)
    sources = len({item["source"] for item in made.content["citations"]})
    return SEPARATOR.join((made.id, "%s, %s" % ((made.result or "none").replace("_", " "), made.content["basis"]),
                           "sources %d" % sources, "objections %d drawn, %d answered, %d closed" % (drawn, answered, closed),
                           made.content["statement"]))


def list_of(members):
    """The short code of one group: its members and the revision each was shown at."""
    return actparts.list_hash([[made.id, made.revision] for made in members])[:actparts.SHORT_HASH]


def taken_out(state):
    """The findings a person took out of a group: each is confirmed alone from then on."""
    return {body["finding"] for body in state.group_rejections if body["finding"] is not None}


def topics(state):
    """The topics of a run, in the order their groups are offered: the path as a whole, then each subject of the confirmed
    list in its order."""
    return [subjects.PATH] + [subject.id for subject in runstate.live_subjects(state)]


def groups(state, subject, fits):
    """The calls of one subject's topic groups, in ID order: no more than `MOST` members, each call one that `fits`, and
    none that a person rejected as it stands. A rejected group's members, unchanged, are confirmed alone."""
    rejected = {body["list"] for body in state.group_rejections}
    out = taken_out(state)
    eligible = [made for made in sorted(state.findings.values(), key=_number)
                if made.subject == subject and made.id not in out and alone(state, made) is None and fits([made])]
    while True:
        packed = _pack(eligible, fits)
        stale = [chosen for chosen in packed if list_of(chosen) in rejected]
        if not stale:
            return [chosen for chosen in packed if len(chosen) > 1]
        gone = {made.id for chosen in stale for made in chosen}
        eligible = [made for made in eligible if made.id not in gone]


def _number(made):
    return int(made.id.rpartition("-")[2])


def _pack(members, fits):
    """In ID order, as many to a call as `MOST` and the call allow."""
    packed = []
    for made in members:
        if packed and len(packed[-1]) < MOST and fits(packed[-1] + [made]):
            packed[-1].append(made)
        else:
            packed.append([made])
    return packed


def counts(state):
    """What the report counts of topic groups (zero stated as zero): the groups, their sizes, the members taken out and the
    groups rejected, and the findings confirmed in them."""
    sizes = [len(members) for group, members in state.group_sizes if group == "topic"]
    return {"topic_groups": len(sizes), "topic_sizes": sizes, "topic_confirmed": sum(sizes),
            "taken_out": len(taken_out(state)), "rejected": len(state.group_rejections)}
