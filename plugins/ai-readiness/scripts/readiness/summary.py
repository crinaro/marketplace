"""The summary one readiness plugin writes for another (design 7.5): `readiness-summary`, version 1.

It holds codes, counts and short labels and no sentence. `build` takes a dict that may hold a whole run and copies only
the fields the schema has, so a statement, a quote or a name in it goes nowhere. Every code is compared with the writer's
fixed tables, and no value is long enough to carry eight words in a row. `check` reads one as strictly. The file says of
itself that it is a map of weak points. Nothing here opens a file.
"""

from collections import namedtuple

from readiness import cleantext, rules, schema
from readiness.refusal import Refusal

MOST_WORDS = cleantext.SUMMARY_WORDS
GIVEN = ("date", "unit", "systems", "outcomes", "exposures", "counts")
OUTCOME = ("code", "result", "basis", "owner")
EXPOSURE = ("class", "route_kind", "reason", "rank")

# The fixed codes a writer may use, or a reader knows: classes, kinds of route, reasons, and what is counted.
Codes = namedtuple("Codes", "classes route_kinds reasons counted")


def _few_words(value, where):
    """Every text inside a value has too few words for a run of eight."""
    if type(value) is str:
        count = len(cleantext.words(value))
        if count > MOST_WORDS:
            raise Refusal("summary_too_many_words", where=where, limit=MOST_WORDS, count=count)
    elif type(value) is dict:
        for name in value:
            _few_words(value[name], where + "." + name)
    elif type(value) is list:
        for at, item in enumerate(value):
            _few_words(item, "%s.%d" % (where, at))


def _known(value, table, where):
    if value not in table:
        raise Refusal("summary_code_not_known", where=where)


def _known_codes(record, codes):
    for at, item in enumerate(record["exposures"]):
        for name, table in (("class", codes.classes), ("route_kind", codes.route_kinds), ("reason", codes.reasons)):
            _known(item[name], table, "exposures.%d.%s" % (at, name))
    for at, item in enumerate(record["counts"]):
        _known(item["what"], codes.counted, "counts.%d.what" % at)


def _once(values, where):
    if len(set(values)) != len(values):
        raise Refusal("summary_repeats", where=where)


def check(record, codes=None):
    """A summary's object, checked: its schema, its few words, its bases, nothing said twice, its codes when given."""
    made = schema.parse_summary(record)
    _few_words({name: value for name, value in made.items() if name != "marker"}, "summary")
    for at, item in enumerate(made["outcomes"]):
        _known(item["basis"], rules.BASES, "outcomes.%d.basis" % at)
    _once([item["code"] for item in made["outcomes"]], "outcomes.code")
    _once([item["rank"] for item in made["exposures"]], "exposures.rank")
    _once([item["what"] for item in made["counts"]], "counts.what")
    _once(made["systems"], "systems")
    if codes is not None:
        _known_codes(made, codes)
    return made


def build(run, plugin, plugin_version, codes):
    """The summary of a run. `run` has GIVEN, `counts` as what to how many; anything else in it is left behind."""
    try:
        given = {name: run[name] for name in GIVEN}
        outcomes = [{name: item[name] for name in OUTCOME} for item in given["outcomes"]]
        exposures = [{name: item[name] for name in EXPOSURE} for item in given["exposures"]]
    except KeyError as error:
        raise Refusal("missing_key", where="summary." + error.args[0])
    return check({
        "marker": schema.MARK + plugin, "schema": schema.SUMMARY_SCHEMA, "version": schema.SUMMARY_VERSIONS[-1],
        "plugin": plugin, "plugin_version": plugin_version, "date": given["date"],
        "unit": cleantext.short_label(given["unit"]),
        "systems": [cleantext.short_label(system) for system in given["systems"]],
        "outcomes": sorted(outcomes, key=lambda item: item["code"]),
        "exposures": sorted(exposures, key=lambda item: item["rank"]),
        "counts": [{"what": what, "count": given["counts"][what]} for what in sorted(given["counts"])],
        "is_map_of_weaknesses": True,
    }, codes)


def dump(record):
    """A checked summary as the bytes of its file."""
    return schema.dump_line(record)


def lines(record):
    """A checked summary as lines of text, one fact each, for an agent to read and cite."""
    made = ["A summary from %s %s, dated %s by itself." % (record["plugin"], record["plugin_version"], record["date"]),
            "unit: " + record["unit"]]
    made += ["system: " + system for system in record["systems"]]
    made += ["outcome %d: result %s, basis claimed there %s, owner %s" % tuple(item[name] for name in OUTCOME)
             for item in record["outcomes"]]
    made += ["exposure %d: class %s, route %s, reason %s" % (
        item["rank"], item["class"], item["route_kind"], item["reason"]) for item in record["exposures"]]
    return made + ["count of %s: %d" % (item["what"], item["count"]) for item in record["counts"]]
