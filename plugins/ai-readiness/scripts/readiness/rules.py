"""The script check of a finding (design 7.2; RDC-2, and the first half of TM-5).

Pure functions over dicts. What a plugin looks at arrives as a table of `Kind`s and a `Context`; this module knows the
results, the bases and how one bounds the other. A source counts as showing something at work only on the word of a person,
given per source, with a date; an author may claim less than that and never more, and an imported record is never more
than a statement. Tags, gaps and what is still owed are worked out here and taken from no author.
"""

import datetime
import re
from collections import namedtuple

from readiness import citations, cleantext, fields, schema
from readiness.refusal import Refusal

MOST_FINDINGS = 68

NONE = "none"
STATED = "stated_by_role"
DOCUMENTED = "documented"
SHOWN = "shown_working"
BASES = (NONE, STATED, DOCUMENTED, SHOWN)

DOCUMENT = "document"
# A record of the work (an export of requests with dates) shows work done, as a log extract does (RDC-2, B7).
SHOWING_NATURES = ("log_extract", "test_result", "configuration_export", "work_record")
FILE_NATURES = (DOCUMENT,) + SHOWING_NATURES
DEMONSTRATION = "demonstration"
DEMONSTRATION_NATURES = SHOWING_NATURES + (DEMONSTRATION,)
NATURES = {citations.FILE: FILE_NATURES, citations.ANSWER: DEMONSTRATION_NATURES, citations.IMPORTED: ()}

ANSWERED = "answered"
NOBODY = "nobody"
NOT_CHECKED = "not_checked"
NOT_CHECKED_REASONS = ("nobody_looked", "nobody_knows")

# One named part of a finding. `texts` closes what an answered part may say; `owner` marks the part that may hold a
# person's name; a part in one of the `cited` states has a citation of its own; a part not checked has none.
Part = namedtuple("Part", "name states texts limit owner cited", defaults=(
    (ANSWERED, NOBODY, NOT_CHECKED), (), 200, False, (ANSWERED, NOBODY)))
# When `part` is answered with `text`, every one of `parts` is answered too.
Need = namedtuple("Need", "part text parts")
# A part in `state`, with `text` when that is not None, makes the finding a gap.
GapPart = namedtuple("GapPart", "part state text", defaults=(None,))
# A kind of finding. `about`: the register groups it may name. `most`: how many in a run. `results`: those an author may
# propose, None among them when a finding may have none. `keys`: the keys allowed, or a function of (subject, key, context).
# `bare_results`, `bare_keys`: with one of these no part is given. `dates`: parts that hold a day. `gap_results`,
# `gap_parts`: what makes it a gap. `tags`: pairs of a tag and the results that bring it.
Kind = namedtuple("Kind", (
    "name about most results keys parts needs bare_results bare_keys dates gap_results gap_parts tags"), defaults=(
        (), (), (), (), (), (), (), ()))

# What one check is given. `kinds`: by name. `subjects`: ID or word to its register group. `sources`: ID to
# citations.Source. `today`: a day as text. `wording(text)` and `detector(text)`: a short code of what is wrong, or None.
# `filed`: (kind, subject, key) of each finding there already is. `clean(text, limit)`: the clean-text check.
Context = namedtuple("Context", "kinds subjects sources today wording detector filed role_only clean", defaults=(
    (), False, cleantext.clean))

OPTIONAL = {"result": None, "reason": None, "citations": [], "parts": []}
OPTIONAL_OF_CITATION = {"part": None, "page": None}
IDENTITY = ("kind", "subject", "key")
DAY = re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)


def check_day(text, today, code):
    """A day that parses and is not after `today`; refused as `<code>_not_a_date` or `<code>_in_future`."""
    try:
        made = datetime.date(*(int(part) for part in text.split("-"))) if DAY.fullmatch(text) else None
    except ValueError:
        made = None
    if made is None:
        raise Refusal(code + "_not_a_date")
    if text > today:
        raise Refusal(code + "_in_future")
    return text


def check_nature(kind, nature):
    """What a person may say a source is: a file's nature, or what was shown with an answer. An import has no choice."""
    if nature not in NATURES[kind]:
        raise Refusal("nature_not_allowed")
    return nature


def source_basis(source):
    """The most a source can be cited as. Showing needs the person's word and a date, which an import cannot have."""
    if source.nature in NATURES[source.kind] and source.nature != DOCUMENT and source.date is not None:
        return SHOWN
    return DOCUMENTED if source.kind == citations.FILE else STATED


def strongest(cited, sources):
    """The most these citations carry together."""
    return max((source_basis(sources[citation["source"]]) for citation in cited), key=BASES.index, default=NONE)


def check_basis(result, basis, cited, sources):
    """The author's basis: never over what is cited, and not one that contradicts the result beside it."""
    if basis not in BASES:
        raise Refusal("unknown_basis")
    most = strongest(cited, sources)
    if BASES.index(basis) > BASES.index(most):
        raise Refusal("basis_too_high", most=most)
    if cited and basis == NONE:
        raise Refusal("basis_missing")
    if result in ("achieved", "partly_achieved") and basis != SHOWN:
        raise Refusal("result_over_basis", basis=basis)


def _shown(cited, sources):
    return [citation for citation in cited if source_basis(sources[citation["source"]]) == SHOWN]


def _achieved(cited, _reason, sources):
    return None if _shown(cited, sources) else "not_shown_working"


def _partly_achieved(cited, _reason, sources):
    if not any(citation["part"] is not None for citation in cited):
        return "part_not_named"
    if not any(citation["part"] is not None for citation in _shown(cited, sources)):
        return "part_not_shown_working"
    return None


def _described(cited, _reason, sources):
    described = any(source_basis(sources[citation["source"]]) in (DOCUMENTED, STATED) for citation in cited)
    return None if described else "nothing_describes"


def _not_achieved(cited, _reason, _sources):
    absent = any(citation["stance"] == citations.SAYS_ABSENT for citation in cited)
    return None if absent else "nothing_says_absent"


def _disputed(cited, _reason, _sources):
    return None if len({citation["source"] for citation in cited}) > 1 else "one_source_disputes_nothing"


def _not_checked(cited, reason, _sources):
    if cited:
        return "not_checked_cites"
    return None if reason in NOT_CHECKED_REASONS else "not_checked_needs_reason"


def _does_not_apply(cited, reason, _sources):
    if not cited:
        return "does_not_apply_needs_citation"
    return None if reason is not None else "does_not_apply_needs_reason"


RESULTS = {
    "achieved": _achieved, "partly_achieved": _partly_achieved, "described_not_shown": _described,
    "not_achieved": _not_achieved, "disputed": _disputed, "not_checked": _not_checked,
    "does_not_apply": _does_not_apply,
}


def check_result(result, cited, reason, sources):
    """The table of results: what each one needs in what is cited. A finding may have no result."""
    code = None if result is None else RESULTS[result](cited, reason, sources)
    if code is not None:
        raise Refusal(code, result=result)


def _proposed():
    """The shape of a finding as an author gives it."""
    return schema.Record(dict(
        kind=schema.WORD, subject=schema.ABOUT, key=schema.KEY, statement=schema.STATEMENT,
        result=schema.Maybe(schema.RESULT), basis=schema.WORD, reason=schema.Maybe(schema.REASON),
        citations=schema.Items(schema.Record(dict(
            source=schema.CITABLE, quote=schema.QUOTE, stance=schema.WORD, part=schema.Maybe(schema.WORD),
            page=schema.Maybe(schema.FIRST))), 20),
        parts=schema.Items(schema.PART_OF_FINDING, 12)))


def _shape(finding):
    if type(finding) is not dict:
        raise Refusal("wrong_type", where="finding")
    if finding.get("tags"):
        raise Refusal("tag_by_author")
    given = {**OPTIONAL, **finding}
    given.pop("tags", None)
    if type(given["citations"]) is list:
        given["citations"] = [{**OPTIONAL_OF_CITATION, **item} if type(item) is dict else item
                              for item in given["citations"]]
    return fields.check(_proposed(), given, "finding")


def _about(finding, context):
    kind = context.kinds.get(finding["kind"])
    if kind is None:
        raise Refusal("unknown_kind")
    group = context.subjects.get(finding["subject"])
    if group is None:
        raise Refusal("unknown_subject")
    if group not in kind.about:
        raise Refusal("kind_not_about_subject", kind=kind.name)
    named = (kind.keys(finding["subject"], finding["key"], context) if callable(kind.keys)
             else finding["key"] in kind.keys)
    if not named:
        raise Refusal("key_not_of_kind", kind=kind.name)
    if finding["result"] not in kind.results:
        raise Refusal("result_not_of_kind", kind=kind.name)
    return kind


def _room(finding, kind, context):
    filed = [tuple(item) for item in context.filed]
    if tuple(finding[name] for name in IDENTITY) in filed:
        raise Refusal("already_filed", kind=kind.name)
    if sum(item[0] == kind.name for item in filed) >= kind.most:
        raise Refusal("too_many_of_kind", kind=kind.name, limit=kind.most)
    if len(filed) >= MOST_FINDINGS:
        raise Refusal("too_many_findings", limit=MOST_FINDINGS)


def check_texts(texts, context):
    """Each (field, text, limit, ours): clean, worded as it may be when `ours`, and nothing the detector knows."""
    for field, text, limit, ours in texts:
        try:
            context.clean(text, limit)
        except Refusal as refusal:
            raise Refusal(refusal.code, **dict(refusal.detail, field=field))
        worded = context.wording(text) if ours else None
        if worded is not None:
            raise Refusal("wording", field=field, rule=worded)
        hit = context.detector(text)
        if hit is not None:
            raise Refusal("detector_hit", field=field, rule=hit)


def _texts(finding, kind):
    texts = [("statement", finding["statement"], schema.STATEMENT.limit, True)]
    if finding["reason"] is not None:
        texts.append(("reason", finding["reason"], schema.REASON.limit, True))
    limits = {part.name: part.limit for part in kind.parts}
    texts += [("part", part["text"], limits[part["name"]], True)
              for part in finding["parts"] if part["text"] is not None]
    return texts + [("quote", citation["quote"], citations.QUOTE_LIMIT, False) for citation in finding["citations"]]


def _check_parts(finding, kind, context):
    if finding["result"] in kind.bare_results or finding["key"] in kind.bare_keys:
        if finding["parts"]:
            raise Refusal("parts_not_expected", kind=kind.name)
        return
    if [part["name"] for part in finding["parts"]] != [part.name for part in kind.parts]:
        raise Refusal("parts_not_as_listed", kind=kind.name, expected=len(kind.parts), count=len(finding["parts"]))
    held = {}
    for known, part in zip(kind.parts, finding["parts"]):
        if part["state"] not in known.states:
            raise Refusal("part_state_not_allowed", part=known.name)
        if (part["state"] == ANSWERED) != (part["text"] is not None):
            raise Refusal("part_text_not_as_state", part=known.name)
        if known.texts and part["text"] is not None and part["text"] not in known.texts:
            raise Refusal("part_text_not_allowed", part=known.name)
        if known.name in kind.dates and part["text"] is not None:
            check_day(part["text"], context.today, "part")
        held[known.name] = part
    for need in kind.needs:
        if held[need.part]["text"] == need.text and any(held[name]["state"] != ANSWERED for name in need.parts):
            raise Refusal("part_needs_others", part=need.part)


def _check_part_citations(finding, kind):
    names = {part.name for part in kind.parts}
    cited = {citation["part"] for citation in finding["citations"]} - {None}
    if names and cited - names:
        raise Refusal("unknown_part")
    for known, part in zip(kind.parts, finding["parts"]):
        if part["state"] in known.cited and known.name not in cited:
            raise Refusal("part_not_cited", part=known.name)
        if part["state"] == NOT_CHECKED and known.name in cited:
            raise Refusal("part_not_checked_cites", part=known.name)


def check_source_dates(cited, sources, today):
    """Every date a person gave for a cited source: it parses, and it is not ahead of today."""
    for name in dict.fromkeys(citation["source"] for citation in cited):
        if sources[name].date is not None:
            try:
                check_day(sources[name].date, today, "source")
            except Refusal as refusal:
                raise Refusal(refusal.code, source=name)


def check_finding(finding, context):
    """A proposed finding as the store keeps it, less its ID, token and dispatch; or the refusal of the first wrong thing.

    The finding is `{kind, subject, key, statement, result, basis, reason, citations, parts}`, a citation `{source, quote,
    stance, part, page}`, a part `{name, state, text}`. What comes back has resolved citations and the tags the rule gives;
    in a role-only run no quote and no owner's name, though both were checked.
    """
    finding = _shape(finding)
    kind = _about(finding, context)
    _room(finding, kind, context)
    _check_parts(finding, kind, context)
    check_texts(_texts(finding, kind), context)
    cited = [citations.resolve(citation, context.sources) for citation in finding["citations"]]
    _check_part_citations(finding, kind)
    check_source_dates(cited, context.sources, context.today)
    check_result(finding["result"], cited, finding["reason"], context.sources)
    check_basis(finding["result"], finding["basis"], cited, context.sources)
    owners = {part.name for part in kind.parts if part.owner}
    return dict(
        finding,
        citations=[citations.for_store(citation, context.role_only) for citation in cited],
        parts=[dict(part, text=None) if context.role_only and part["name"] in owners else part
               for part in finding["parts"]],
        tags=tags_of(finding, context.kinds))


def check_revision(filed, change, context):
    """A change to a filed finding, checked whole: what it is about stays as it was."""
    if type(change) is not dict or any(name in change for name in IDENTITY):
        raise Refusal("revision_moves_finding")
    same = {name: filed[name] for name in IDENTITY}
    others = [item for item in context.filed if tuple(item) != tuple(same.values())]
    return check_finding({**change, **same}, context._replace(filed=others))


def check_decided(filed, result, context):
    """The result a person decides on, against what the stored finding cites (design 7.3, `decide`)."""
    if result not in RESULTS:
        raise Refusal("result_not_of_kind", kind=filed["kind"])
    if any(citation["source"] not in context.sources for citation in filed["citations"]):
        raise Refusal("unknown_source")
    check_source_dates(filed["citations"], context.sources, context.today)
    check_result(result, filed["citations"], filed["reason"], context.sources)


def is_gap(finding, kinds):
    """Whether a finding is a gap by its kind's own row; a status the helper set plays no part."""
    kind = kinds[finding["kind"]]
    if finding["result"] is not None and finding["result"] in kind.gap_results:
        return True
    held = {part["name"]: part for part in finding["parts"]}
    return any(
        gap.part in held and held[gap.part]["state"] == gap.state and gap.text in (None, held[gap.part]["text"])
        for gap in kind.gap_parts)


def tags_of(finding, kinds):
    """The tags a finding has by rule (TM-7): no author gives one or leaves one off."""
    return [tag for tag, results in kinds[finding["kind"]].tags if finding["result"] in results]


def missing(owed, filed):
    """What is owed and not there, in the order owed. Both are (kind, subject, key)."""
    there = {tuple(item) for item in filed}
    return [tuple(item) for item in owed if tuple(item) not in there]
