"""What a tool may be called with (design 5.1): the part of JSON Schema the tool list uses, and the check of a call by it.

A schema is an object of named arguments, each text, a whole number, yes or no, or a flat list of those, which is all the hook
lets through. The same dict is what the host lists and what `check` reads, so the two cannot differ. A refusal names an
argument by our own name for it and never repeats a value, nor the name of an argument we do not know.
"""

from readiness.refusal import Refusal

TEXT, WHOLE, YES_NO, LISTED = "string", "integer", "boolean", "array"
TYPES = {TEXT: str, WHOLE: int, YES_NO: bool, LISTED: list}


def check(schema, given):
    """The arguments by name, each one of the schema's there: None for one that was not given, an empty list for a list,
    except None for a list whose schema says `"default": null`, where not sent and sent empty differ (the 0.1.0 re-test,
    finding A: a list of account connectors not received is never read as an empty one).

    An optional text given empty, or a list entry given empty, says the same as nothing.
    """
    known = schema["properties"]
    unknown = [name for name in given if name not in known]
    if unknown:
        raise Refusal("argument_unknown", count=len(unknown))
    made = {}
    for name, field in known.items():
        value = given.get(name)
        if value is None or value == "":
            if name in schema["required"]:
                raise Refusal("argument_missing", argument=name)
            made[name] = [] if field["type"] == LISTED and "default" not in field else None
        else:
            made[name] = _value(name, field, value)
    return made


def _value(name, field, value):
    if type(value) is not TYPES[field["type"]]:
        raise Refusal("argument_wrong_type", argument=name)
    if field["type"] != LISTED:
        return _one(name, field, value)
    if len(value) > field["maxItems"]:
        raise Refusal("argument_too_many", argument=name, limit=field["maxItems"], count=len(value))
    item = field["items"]
    if any(type(one) is not TYPES[item["type"]] for one in value):
        raise Refusal("argument_wrong_type", argument=name)
    return [None if one == "" else _one(name, item, one) for one in value]


def _one(name, field, value):
    if "enum" in field and value not in field["enum"]:
        raise Refusal("argument_not_a_choice", argument=name)
    if field["type"] == TEXT and len(value) > field["maxLength"]:
        raise Refusal("argument_too_long", argument=name, limit=field["maxLength"], length=len(value))
    if field["type"] == WHOLE and not field["minimum"] <= value <= field["maximum"]:
        raise Refusal("argument_out_of_range", argument=name)
    return value


def together(given, names):
    """The rows of lists that run along each other, as dicts. The first has a value in every place; another may be left out
    whole, or have an empty place."""
    first = given[names[0]]
    for name in names[1:]:
        if len(given[name]) not in (0, len(first)):
            raise Refusal("lists_differ", argument=name, expected=len(first), count=len(given[name]))
    if any(value is None for value in first):
        raise Refusal("argument_missing", argument=names[0])
    columns = [given[name] or [None] * len(first) for name in names]
    return [dict(zip(names, row)) for row in zip(*columns)]
