"""The limits block under "How it was made": every count, from the store, zeros stated (design 5.4, 8.2; RDC-20, TM-8), and
page one's one line of the counts a funding decision rests on (AIR-10, A14).

`counts` is one dict of numbers and lists, from the state and what the caller knows of the folder. `lines` is the same as the
fixed sentences of page one filled in, in the fixed texts' order, one per challenger where a sentence names one. `missing`
reads a page back against them. A call refused is counted once whether it was stored by itself or as a number.
"""

import re

from airpath import kinds, questions, runplan, shown, topicgroups
from readiness import runstate, states

PREFIX = "count."
# 12.9 (RDC-26, `OWN 2026-11-30 (scan simplified)`): for a personal account the organization approved, R1 to R5 together,
# once, beside the account in How it was made, and nothing about the account on page one.
ACCOUNT = "count.route_role"
PERSONAL = ("personal.r1", "personal.r2", "personal.r3", "personal.r4", "personal.r5")
RESTS_ON = "report.rests_on"
PROPOSING = ("finding_propose", "finding_revise")
DECLINED = "declined"
LIST_LENGTH = 3500
BLOCK = re.compile(r'<p class="counts">(.*?)</p>', re.S)


def counts(view, leftovers=0):
    """Every number and list of the limits block."""
    state = view.state
    stored = states.counts(state)
    refused = {key: sum(pair) for key, pair in state.refusals.items()}
    route = runstate.route_of(state) or {}
    places = shown.places(view)
    findings = list(state.findings.values())
    done = state.person_done or {"operator_answered": False, "operator_confirmed": False}
    made = {name: stored[name] for name in (
        "sources_read", "sources_refused", "not_checked", "moved", "assessed_nothing_confirmed", "acts_prompted", "acts_unprompted", "sessions",
        "instructions_found", "questions_added", "unconfirmed", "challenges")}
    if runstate.quick(state):  # AIR-14: every question not asked in the quick version is not checked
        made["not_checked"] += len(questions.not_asked_quick(view.question_set))
    made["any_finding"] = bool(findings)
    replaced = runplan.superseded(state)
    made["unshown"] = sum(name not in state.read_back and name not in replaced for name in state.answers)
    made["grouped"] = sum(group != "topic" for group in state.grouped.values())
    made["personal_route"] = shown.personal_account(state)
    made.update(topicgroups.counts(state))
    made["named_unasked"] = runplan.Rules(view.question_set, named=lambda name: name).named(state)[1]
    made.update(
        sources_skipped=leftovers,
        disputed=sum(shown.disputed(one) for one in shown.printed(view)),
        sources_imported=sum(one["kind"] == "imported" for one in state.sources.values()),
        findings_refused=stored["findings_refused"] + sum(
            count for (tool, _, _), count in refused.items() if tool in PROPOSING),
        not_gaps=sum(places.get(one.id) == shown.EVIDENCE and not one.moved and one.status == "confirmed"
                     for one in findings),
        subjects_given_up=len({about for _, about in state.unfiled_subjects}
                              | {one.subject for one in findings if one.status == "given_up"}),
        roles=roles(view), roles_missing=roles_missing(view), referred=referred_missing(view),
        operator_answered=done["operator_answered"], operator_confirmed=done["operator_confirmed"],
        advisor=route.get("respondent") == "outside_advisor", route_role=route.get("approved_by"), host=route.get("host"),
        calls_refused=sum(refused.values()),
        calls_not_attested=sum(count for (_, _, attested), count in refused.items() if not attested),
        findings_confirmed=sum(one.confirmation is not None and one.confirmation["act"] == "confirm" for one in findings),
        loaded=_loaded(state), loaded_names=_loaded_names(state), instructions_by_source=_by_source(state),
        old_reader=sum(bool(one["old_reader"]) for one in state.sources.values()),
        old_readers=sorted({one["reader"] for one in state.sources.values() if one["old_reader"] and one["reader"]}))
    return made


def rests_on(view):
    """The values of page one's line: findings left unconfirmed, disputed, and roles not interviewed, as the block counts
    them."""
    made = counts(view)
    return {"unconfirmed": made["unconfirmed"], "disputed": made["disputed"], "missing": len(made["roles_missing"])}


def roles(view):
    """The roles that gave an answer of any kind, a refusal to answer apart, in order of the alphabet."""
    return sorted({one["role"] for one in view.state.answers.values() if one["state"] != DECLINED}, key=str.casefold)


REFERRAL = "referral"


def referrals(view):
    """The roles named, after an "I don't know", as the ones who would know (B12, the answer record's `referral`), each once
    whatever its case, in the order first named."""
    found = {}
    for one in view.state.answers.values():
        role = one.get(REFERRAL)
        if role and role.strip():
            found.setdefault(" ".join(role.split()).casefold(), " ".join(role.split()))
    return list(found.values())


def referred_missing(view):
    """The roles referred to that gave no answer."""
    asked = {role.casefold() for role in roles(view)}
    return sorted((name for name in referrals(view) if name.casefold() not in asked), key=str.casefold)


def roles_missing(view):
    """Who is named as an owner in what was confirmed, or accepted sponsorship, or was named as the one who would know, and
    gave no answer; each role once. A role-only run names no owner."""
    named = set()
    for made in shown.printed(view):
        owner = shown.part(made, kinds.OWNER) if made.kind == kinds.FIVE and not shown.disputed(made) else None
        if owner is not None and owner["text"] and not view.role_only:
            named.add(owner["text"])
    if view.state.scope is not None:
        named.add(view.state.scope["accepted_by"])
    asked = {role.casefold() for role in roles(view)}
    kept = {}
    for name in sorted(named, key=str.casefold) + referred_missing(view):
        if name.casefold() not in asked:
            kept.setdefault(name.casefold(), name)
    return sorted(kept.values(), key=str.casefold)


def _loaded(state):
    """The last count of the project's own instructions and settings: the folder's, or the one consented to."""
    listed = [body["count"] for kind, body in state.notes if kind == "project_items"]
    if listed:
        return listed[-1]
    return state.consents[-1].terms["loaded_count"] if state.consents else 0


def _loaded_names(state):
    """The names of the project's own instructions and settings, as the last look listed them (RDC-20, v3)."""
    listed = [body for kind, body in state.notes if kind == "project_items"]
    if listed:
        return [item["name"] + (", worktree" if item["root"] == "worktree" else "") for item in listed[-1]["items"]]
    return list(state.consents[-1].terms["loaded"]) if state.consents else []


def _by_source(state):
    """How many instructions to a model were noted in each source, by its ID (RDC-20, v3)."""
    found = {}
    for made in state.instructions.values():
        if made["source"]:
            found[made["source"]] = found.get(made["source"], 0) + 1
    return ["%s: %d" % pair for pair in sorted(found.items())]


def _listed(names):
    """Names as one text. Past what a fixed sentence may hold, the rest are counted."""
    kept = []
    for name in names:
        if len("; ".join(kept + [name])) > LIST_LENGTH:
            return "%s; + %d" % ("; ".join(kept), len(names) - len(kept))
        kept.append(name)
    return "; ".join(kept) or shown.WORDS["none"]


def _yes(flag):
    return shown.WORDS["yes" if flag else "no"]


def _values(made):
    """{text id: the values of each of its lines}."""
    one = {
        "sources": dict(read=made["sources_read"], refused=made["sources_refused"], skipped=made["sources_skipped"]),
        "imported": dict(n=made["sources_imported"]), "not_checked": dict(n=made["not_checked"]),
        "disputed": dict(n=made["disputed"]), "unconfirmed": dict(n=made["unconfirmed"]),
        "refused": dict(n=made["findings_refused"]), "moved": dict(n=made["moved"]), "not_gaps": dict(n=made["not_gaps"]),
        "nothing_confirmed": dict(n=made["assessed_nothing_confirmed"]), "given_up": dict(n=made["subjects_given_up"]),
        "roles": dict(roles=_listed(made["roles"]), missing=_listed(made["roles_missing"])),
        "referred": dict(n=len(made["referred"]), roles=_listed(made["referred"])),
        "operator_answered": dict(answer=_yes(made["operator_answered"])),
        "operator_confirmed": dict(answer=_yes(made["operator_confirmed"])), "advisor": dict(answer=_yes(made["advisor"])),
        "route_role": dict(role=made["route_role"] or shown.WORDS["not_known"]),
        "unattested": dict(n=made["calls_not_attested"]),
        "prompts": dict(version=made["host"] or shown.WORDS["not_known"], acts=made["acts_prompted"],
                        findings=made["findings_confirmed"]),
        "unprompted": dict(n=made["acts_unprompted"]),
        "sessions": dict(n=made["sessions"]), "loaded": dict(n=made["loaded"], names=_listed(made["loaded_names"])),
        "instructions": dict(n=made["instructions_found"], sources=_listed(made["instructions_by_source"])),
        "added": dict(n=made["questions_added"]), "unshown": dict(n=made["unshown"]),
        "grouped": dict(n=made["grouped"], topic=made["topic_confirmed"], groups=made["topic_groups"],
                        sizes=", ".join(str(size) for size in made["topic_sizes"]) or "0",
                        alone=made["findings_confirmed"] - made["grouped"] - made["topic_confirmed"],
                        taken=made["taken_out"], rejected=made["rejected"]),
        "named_unasked": dict(n=made["named_unasked"]),
        "old_reader": dict(version=_listed(made["old_readers"]), n=made["old_reader"]),
        "helper_refusals": dict(n=made["calls_refused"]),
    }
    values = {PREFIX + name: [given] for name, given in one.items()}
    if not made["any_finding"]:  # with no finding, there was none to confirm
        values[PREFIX + "operator_confirmed"] = []
    values[PREFIX + "interview_only"] = [{}] if made["sources_read"] == 0 and made["sources_imported"] == 0 else []
    values[PREFIX + "challenger"] = [
        dict(name=name, filed=held["filed"], accepted=held["accepted"] + held["revised"], held=held["held"])
        for name, held in made["challenges"].items()]
    return values


def lines(view, leftovers=0):
    """[(text id, values)] of every sentence of the block, in the fixed texts' order, with 12.9's five after the account's
    line where the account is one person's own; a run about the person alone has them beside the account at its head
    instead. One with no values refuses by name."""
    made = counts(view, leftovers)
    values = _values(made)
    found = []
    for text_id in view.texts.ids("report.page_one"):
        if text_id.startswith(PREFIX):
            found += [(text_id, given) for given in values[text_id]]
        if text_id == ACCOUNT and made["personal_route"] and not runstate.just_you(view.state):
            found += [(name, {}) for name in PERSONAL]
    return found


def filled(view, leftovers=0):
    """The sentences of the block, as plain text."""
    return [view.texts.fill(text_id, **values) for text_id, values in lines(view, leftovers)]


def missing(page, view, leftovers=0):
    """The ids of the sentences the block of a rendered page does not hold once each, counted again from the state."""
    block = BLOCK.search(page)
    there = block.group(1).split("\n") if block else []
    return [text_id for text_id, values in lines(view, leftovers)
            if there.count(view.texts.fill_html(text_id, **values)) != 1]


def block_html(view, leftovers=0):
    """The block as HTML, one sentence a line."""
    return '<p class="counts">%s</p>' % "\n".join(view.texts.fill_html(text_id, **values)
                                                  for text_id, values in lines(view, leftovers))
