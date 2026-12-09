"""Binding a person's act: what the host's prompt shows is what the store takes (design 5.4; RDC-11, RDC-12, RDC-25, TM-4).

The one module for it. An act is a line of a table the plugin passes in: its arguments, in two sorts. A stored argument is
composed by the helper and has to come back equal; a typed one is the person's own and is checked for form, clean text,
wording and what the detector knows. `Case` is one act that may be sent now. `check` takes a call and the open cases and
returns the case with the typed values, or refuses and names the argument. Nothing here records anything, and nothing is
recorded of a call the host never sent.

A prompt shows the names and values of a call as they are, so what crosses the wire is in plain words: `wire` gives each
argument the name it `says`, a fixed word without its underscores, yes or no for a flag, in the table's order, and `unwire`
takes that back. Everything else here and in the plugin uses the short names.

Every act is at most `callers.ACT_CHARACTERS` of compact JSON, so that a prompt can be read in full: `fits` measures a case
with every typed argument at its longest.
"""

import re
from collections import namedtuple

from readiness import callers, cleantext, fields, rules, schema, unknowns, wrap
from readiness.refusal import Refusal

ACT_FIRST = ("act", "words")
PAST, AHEAD = "past", "ahead"
NAMED, STATED = "named", "stated"
PROMPT = {"anthropic/requiresUserInteraction": True}
COPIED = "Copied exactly from what the helper returned."
TYPED = "The person's own."
PLAIN_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}\Z")
MORE = "\u2026"
YES_OR_NO = ("no", "yes")

# One argument. `field` is a kind of `schema`. A typed one may be `optional`; `day` says a date is not after today or not
# before it; `along` names the stored list it runs along, one value for each entry, where an optional value is empty text.
# `always` is whether every call of the act carries it. `question` is the one put to the person for it. `says` is the name
# the prompt shows; empty where the name itself is plain. `known` is what may not be an unknown: `NAMED` where somebody or
# something has to be named, `STATED` where the person's own words are what is recorded.
Arg = namedtuple("Arg", "name field about typed optional day along always question says known",
                 defaults=("", False, False, None, None, True, None, "", None))
# One act: its tool, what the host is told of it, its arguments in the order a prompt shows them, those that tell one
# open case from another, and its title in plain words.
Act = namedtuple("Act", "tool about args keys title", defaults=((), ""))
# One act that may be sent. `stored`: its composed arguments. `typed`: the names asked of the person in this case.
# `recorded`: a part already in the store. `refusal`: why it cannot be sent. `about`: what its event is made from.
Case = namedtuple("Case", "stored typed recorded refusal about", defaults=((), False, None, None))
# What is due, for a result: the exact arguments, the names the person supplies, and whether it is only offered.
Due = namedtuple("Due", "tool arguments ask offered refusal")
# What free text goes through: `wording(text)` and `detector(text)` give a short code or None; `clean(text, limit)` refuses.
Guard = namedtuple("Guard", "wording detector clean", defaults=(cleantext.clean,))


# the plain words of a prompt


def said(arg):
    """The name an argument has in a prompt."""
    return arg.says or arg.name


def order(act):
    """The names a prompt shows, in order."""
    return [said(arg) for arg in act.args]


def _is_words(field):
    """Whether a field holds one fixed word or a word of the store's."""
    return isinstance(field, schema.Choice) or field is schema.WORD


def _out(field, value):
    if isinstance(value, list):
        return [_out(getattr(field, "field", field), one) for one in value]
    if isinstance(value, bool) and isinstance(field, schema.Flag):
        return YES_OR_NO[value]
    return value.replace("_", " ") if _is_words(field) and isinstance(value, str) else value


def choices(field):
    """The words an argument may be, as a prompt shows them; none where it is not one of a few."""
    if isinstance(field, schema.Flag):
        return list(YES_OR_NO)
    return [_out(field, value) for value in field.values] if isinstance(field, schema.Choice) else []


def _back(field, value):
    if isinstance(value, list):
        return [_back(getattr(field, "field", field), one) for one in value]
    if isinstance(field, schema.Flag) and value in YES_OR_NO and not isinstance(value, bool):
        return bool(YES_OR_NO.index(value))
    return value.replace(" ", "_") if _is_words(field) and isinstance(value, str) else value


def wire(act, arguments):
    """Arguments as they cross the wire. A name the act does not have comes last, as it is."""
    known = {arg.name: arg for arg in act.args}
    made = {said(arg): _out(arg.field, arguments[arg.name]) for arg in act.args if arg.name in arguments}
    return dict(made, **{name: arguments[name] for name in sorted(set(arguments) - set(known))})


def unwire(act, given):
    """Arguments off the wire under their short names, or the refusal of one the act does not have."""
    callers.check_plain(given)
    known = {said(arg): arg for arg in act.args}
    for name in sorted(set(given) - set(known)):
        raise _differs(name)
    return {known[name].name: _back(known[name].field, value) for name, value in given.items()}


def in_words(act, refusal):
    """A refusal about one argument, naming it as the prompt does."""
    names = {arg.name: said(arg) for arg in act.args}
    detail = {key: names.get(value, value) if key in ("field", "what", "where") and isinstance(value, str) else value
              for key, value in refusal.detail.items()}
    return Refusal(refusal.code, **detail)


# the table as the host sees it


def in_order(names):
    """Argument names in the order they are looked at: the act, the words, then by name."""
    first = [name for name in ACT_FIRST if name in names]
    return first + sorted(set(names) - set(first))


def ordered(arguments):
    """Arguments in that order."""
    return {name: arguments[name] for name in in_order(arguments)}


def _form(field, typed):
    """One field as JSON Schema: text, whole numbers, yes or no, and flat lists of those."""
    kind = type(field).__name__
    if kind == "Items":
        return {"type": "array", "items": _form(field.field, typed)}
    if kind == "Flag":
        return {"type": "string", "enum": choices(field)}
    if kind == "Number":
        return {"type": "integer"}
    if kind == "Choice":
        return {"type": "string", "enum": choices(field)}
    if kind == "Day":
        return {"type": "string", "maxLength": len("2026-12-31")}
    return {"type": "string", "maxLength": field.limit} if typed else {"type": "string"}


def _property(arg):
    made = _form(arg.field, arg.typed)
    if arg.along and arg.optional:
        made["items"] = {"type": "string"}
    made["description"] = " ".join(text for text in (arg.about, TYPED if arg.typed else COPIED) if text)
    return made


def declare(act, prompt=True):
    """The act as a tool: its name, description and input schema, and, where `prompt`, the mark that makes the host ask
    each time."""
    by_name = {said(arg): arg for arg in act.args}
    names = order(act)
    made = {"title": act.title} if act.title else {}
    return dict(made, name=act.tool, description=act.about, _meta=dict(PROMPT) if prompt else {}, inputSchema={
        "type": "object", "additionalProperties": False, "properties": {name: _property(by_name[name]) for name in names},
        "required": [name for name in names if by_name[name].always and not by_name[name].optional]})


# measuring


def _longest(field):
    kind = type(field).__name__
    if kind == "Choice":
        return max(field.values, key=lambda value: len(str(value)))
    if kind == "Flag":
        return False
    if kind == "Items":
        return [_longest(field.field)] * field.most
    return "2026-12-31" if kind == "Day" else "x" * field.limit


def longest(act, case):
    """The arguments of a case as they cross the wire, with every typed one at its longest."""
    made = dict(case.stored)
    for arg in _asked(act, case):
        made[arg.name] = ([_longest(arg.field.field)] * len(case.stored[arg.along]) if arg.along
                          else _longest(arg.field))
    return wire(act, made)


def _texts(arguments):
    for value in arguments.values():
        for one in value if isinstance(value, list) else [value]:
            if isinstance(one, str):
                yield one


def fits(act, case):
    """Whether a prompt can show the case in full, and a result can return each of its texts whole."""
    return (callers.act_characters(longest(act, case)) <= callers.ACT_CHARACTERS
            and all(len(text) <= wrap.COORDINATOR.field for text in _texts(case.stored)))


def fitting(act, case):
    """The case, or the same with the refusal that it cannot be shown."""
    if fits(act, case):
        return case
    return case._replace(refusal=Refusal(
        "act_too_long", tool=act.tool, characters=callers.act_characters(longest(act, case)),
        limit=callers.ACT_CHARACTERS))


# showing


def shown(text):
    """A stored text as a result shows it, without the prefix: the form it is copied in."""
    return wrap.unwrapped_text(text)


def cut(text, limit):
    """The first characters of a stored text as it is shown, with a mark when there is more."""
    text = shown(text)
    return text if len(text) <= limit else text[:limit] + MORE


def blocks(act, arguments):
    """Arguments as [(name, text)] of the wire, one data block of a result each: a list gives one per entry, `files 1`."""
    made = []
    for name, value in wire(act, arguments).items():
        if isinstance(value, list):
            made += [("%s %d" % (name, at), _as_text(one)) for at, one in enumerate(value, 1)] or [(name, "[]")]
        else:
            made.append((name, _as_text(value)))
    return made


def _as_text(value):
    return value if isinstance(value, str) else str(value).lower()


def due(act, case, offered=False):
    """One case as what is due, under the short names."""
    return Due(act.tool, ordered(case.stored), tuple(arg.name for arg in _asked(act, case)), offered, case.refusal)


# the check


def same(given, stored):
    """Whether an argument given is the one stored: of the same type, a text compared as it is shown."""
    if type(given) is not type(stored):
        return False
    if isinstance(stored, str):
        return shown(given) == shown(stored)
    if isinstance(stored, list):
        return len(given) == len(stored) and all(same(one, other) for one, other in zip(given, stored))
    return given == stored


def _asked(act, case):
    return [arg for arg in act.args if arg.typed and arg.name in case.typed]


def _differs(name):
    return Refusal("act_differs", field=name if PLAIN_NAME.match(name) else "another")


def pick(act, given, cases):
    """The open case a call is about, by the act's keys. The first key that is of no open case is the argument that differs.

    A case with a refusal and nothing stored stands for an act that could not be composed at all.
    """
    left = list(cases)
    if not left:
        raise Refusal("act_not_due", tool=act.tool)
    if left[0].refusal is not None and not left[0].stored:
        return left[0]
    for key in act.keys:
        left = [case for case in left if same(given.get(key), case.stored.get(key))]
        if not left:
            raise _differs(key)
    return left[0]


def check(act, given, cases, guard, today):
    """(the case, the typed values by name) of a call, or a refusal. Nothing is recorded of a refused call."""
    callers.check_plain(given)
    callers.check_act_length(given)
    case = pick(act, given, cases)
    if case.refusal is not None:
        raise case.refusal
    for name in in_order(case.stored):
        if name not in given or not same(given[name], case.stored[name]):
            raise _differs(name)
    if case.recorded:
        raise Refusal("part_recorded", tool=act.tool)
    asked = _asked(act, case)
    for name in in_order(set(given) - set(case.stored) - {arg.name for arg in asked}):
        raise _differs(name)
    return case, {arg.name: _typed(arg, case, given, guard, today) for arg in asked}


def _typed(arg, case, given, guard, today):
    if arg.optional and not arg.along and given.get(arg.name, "") == "":
        return None
    if arg.optional and arg.along and arg.name not in given:
        return [None] * len(case.stored[arg.along])
    if arg.name not in given:
        raise Refusal("act_missing", field=arg.name)
    value = given[arg.name]
    if not arg.along:
        return _value(arg, arg.field, value, guard, today)
    if type(value) is not list:
        raise Refusal("wrong_type", where=arg.name)
    if len(value) != len(case.stored[arg.along]):
        raise Refusal("count_differs", what=arg.name, stored=len(case.stored[arg.along]))
    return [None if arg.optional and one == "" else _value(arg, arg.field.field, one, guard, today) for one in value]


def _value(arg, field, value, guard, today):
    """One typed value, checked: its form, then clean text, wording and the detector, or a day on its side of today."""
    made = fields.check(field, value, arg.name)
    if isinstance(field, schema.Text):
        rules.check_texts([(arg.name, made, field.limit, True)], guard)
        if (arg.known == NAMED and unknowns.names_nothing(made)) or (arg.known == STATED and unknowns.says_nothing(made)):
            raise Refusal("nothing_said", field=arg.name)
    if isinstance(field, schema.Day) and arg.day == PAST and made > today:
        raise Refusal("day_in_future", field=arg.name)
    if isinstance(field, schema.Day) and arg.day == AHEAD and made < today:
        raise Refusal("day_in_past", field=arg.name)
    return made
