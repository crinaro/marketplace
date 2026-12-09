"""The check behind each kind of field a stored record may have (design 5.5).

The kinds are the named tuples of `schema`, told apart here by their name, so the table is plain data. `check(field, value,
where)` returns the value, a record as a copy with its keys in the table's order, or refuses by code; `where` is a path of
our own key names and never of the file's. No field repairs anything: a value that is not already right is refused.
"""

import datetime
import re

from readiness import cleantext
from readiness.refusal import Refusal


def check(field, value, where):
    """The value of a field, or a refusal."""
    return CHECKS[type(field).__name__](field, value, where)


def id_text(field):
    """The pattern text of an Id field, unanchored."""
    return cleantext.id_pattern(*field.kinds) + ("|[a-z][a-z0-9_]{0,59}" if field.or_word else "")


def rule_words(rule):
    """A rule of a record in a few words, ours alone."""
    kind = type(rule).__name__
    if kind == "OneOf":
        return "exactly one of " + ", ".join(rule.names)
    if kind == "AtMost":
        return "%s is at most %s" % (rule.low, rule.high)
    named = list(rule.has) + (["exactly one of " + ", ".join(rule.one_of)] if rule.one_of else [])
    return "%s only when %s is %s" % (" and ".join(named), rule.field, " or ".join(map(str, when_values(rule))))


def when_values(rule):
    """The values a rule holds for: one, or any of a few."""
    return rule.value if type(rule.value) is tuple else (rule.value,)


def broken(rule, record):
    """Whether a checked record breaks a rule."""
    kind = type(rule).__name__
    if kind == "OneOf":
        return sum(record[name] is not None for name in rule.names) != 1
    if kind == "AtMost":
        low, high = record[rule.low], record[rule.high]
        return low is not None and high is not None and low > high
    if not any(record[rule.field] == value for value in when_values(rule)):
        return any(record[name] is not None for name in rule.has + rule.one_of)
    if any(record[name] is None for name in rule.has):
        return True
    return bool(rule.one_of) and sum(record[name] is not None for name in rule.one_of) != 1


def _is(kind, value, where):
    if type(value) is not kind:
        raise Refusal("wrong_type", where=where)
    return value


def _clean(call, value, where, *limits):
    _is(str, value, where)
    try:
        return call(value, *limits)
    except Refusal as refusal:
        raise Refusal(refusal.code, where=where, **refusal.detail)


def _text(field, value, where):
    return _clean(cleantext.clean, value, where, field.limit, field.many_lines)


def _label(field, value, where):
    stored = _clean(cleantext.short_label if field.short else cleantext.label, value, where)
    if stored != value:
        raise Refusal("label_not_as_stored", where=where)
    return value


def _pattern(pattern, limit, value, where):
    _is(str, value, where)
    if len(value) > limit:
        raise Refusal("text_too_long", where=where, limit=limit, length=len(value))
    if not re.fullmatch(pattern, value, re.ASCII):
        raise Refusal("bad_format", where=where)
    return value


def _code(field, value, where):
    return _pattern(field.pattern, field.limit, value, where)


def _id(field, value, where):
    return _pattern(id_text(field), 60, value, where)


def _day(field, value, where):
    pattern, form = "[0-9]{4}-[0-9]{2}-[0-9]{2}", "%Y-%m-%d"
    if field.moment:
        pattern, form = pattern + "T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", form + "T%H:%M:%SZ"
    _pattern(pattern, 20, value, where)
    try:
        datetime.datetime.strptime(value, form)
    except ValueError:
        raise Refusal("not_a_date", where=where)
    return value


def _number(field, value, where):
    if not field.low <= _is(int, value, where) <= field.high:
        raise Refusal("out_of_range", where=where)
    return value


def _flag(_field, value, where):
    return _is(bool, value, where)


def _choice(field, value, where):
    if _is(type(field.values[0]), value, where) not in field.values:
        raise Refusal("not_a_choice", where=where)
    return value


def _maybe(field, value, where):
    return None if value is None else check(field.field, value, where)


def _items(field, value, where):
    _is(list, value, where)
    if len(value) > field.most:
        raise Refusal("too_many", where=where, limit=field.most, count=len(value))
    if len(value) < field.least:
        raise Refusal("too_few", where=where, limit=field.least, count=len(value))
    return [check(field.field, item, "%s.%d" % (where, at)) for at, item in enumerate(value)]


def _record(field, value, where):
    _is(dict, value, where)
    for name in field.fields:
        if name not in value:
            raise Refusal("missing_key", where=where + "." + name)
    if len(value) != len(field.fields):
        raise Refusal("unknown_key", where=where, count=len(value) - len(field.fields))
    kept = {name: check(inner, value[name], where + "." + name) for name, inner in field.fields.items()}
    for rule in field.rules:
        if broken(rule, kept):
            raise Refusal("rule_broken", where=where, rule=rule_words(rule))
    return kept


CHECKS = {
    "Text": _text, "Label": _label, "Code": _code, "Id": _id, "Day": _day, "Number": _number, "Flag": _flag,
    "Choice": _choice, "Maybe": _maybe, "Items": _items, "Record": _record,
}
