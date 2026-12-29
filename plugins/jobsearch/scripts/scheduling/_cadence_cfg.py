"""Read, validate and change the two cadences in a profile's `config.json` (jobsearch 0.97.0, design-jobsearch-0.97.0.md 3.1, 3.2, 4.1).

    cadence.messages            {"days": every-weekday|every-day, "hours": [0-23, 1 to 8, ascending, unique], "linkedin": on|off}
    cadence.boards              {<board key>: {"every": every-weekday|weekly|tue-fri|off, "on": mon..fri, "split": bool}}
    cadence.board_batches_per_run   1 to 5
    cadence.runs                scheduled|on-demand (0.105.0; absent is scheduled; its one reader is `scheduling/run_mode.py`)
    recruiters                  {"batch_week": 1-4, "gap_weeks": 1-8}

`problems(cfg)` is the ONE validator: every refusal in design 4.1 is a sentence naming its key. `validate_data.py` runs it, and the two setters
(`set_schedule`, `set_messages`) run it on the result before anything is written, so a typed value and a hand edit are refused by the same code.
An unreadable value is refused, never read as `off` or as a default (an ABSENT optional key reads as its stated default: `linkedin` on, one
board batch, the recruiter pair 2 and 3).

A retired key (`RETIRED_KEYS`) on a profile pinned at 0.97.0 or later is a problem (`retired_problems`); on an unpinned profile the same key means
"the migration is pending" and is not one. The caller reads the pin (`validate_data` with `validation.records_pin.pin`, the tolerant scan it already
uses) and passes it in: importing `validation` from here would put this package in the largest import cycle (G6).

Capability module of `cadence.py`. Python 3.9+, standard library only."""

import copy

# This package imports nothing from the engine: `config_keys` sits in the largest import cycle (G6), and a package that imported it, and was imported
# back by `validate_data.py` and the posture script, would join it. So the weekday names live here, and `tests/scheduling/test__cadence_cfg.py` holds them
# equal to `config_keys.WEEKDAYS`, `SWEEP_KINDS` and `validate_days` (a second copy is only safe while a test says so).
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SWEEP_KINDS = ("company", "board")
COMPANY_DAYS = "company_days"
EVERY = ("every-weekday", "weekly", "tue-fri", "off")
MESSAGE_DAYS = ("every-weekday", "every-day")
LINKEDIN_KEY = "linkedin-jobsearch"
COMPANY_KEY = "company-pages"
SPECIAL_KEYS = (LINKEDIN_KEY, COMPANY_KEY)
ON_DAYS = WEEKDAYS[:5]
MAX_HOURS = 8
RUNS = ("scheduled", "on-demand")
BATCHES_RANGE = (1, 5)
SEED = {
    "cadence": {"messages": {"days": "every-weekday", "hours": [8, 15], "linkedin": "on"},
                "boards": {LINKEDIN_KEY: {"every": "tue-fri"}, COMPANY_KEY: {"every": "weekly", "on": "mon", "split": False}},
                "board_batches_per_run": 1},
    "recruiters": {"batch_week": 2, "gap_weeks": 3},
}
MESSAGING_PIN = "0.97.0"        # `journaling.pins.MESSAGING_PIN` holds the same; importing journaling here joins the largest cycle (G6)
# The keys 0.97.0 removed, each with where its value went. A line naming one carries the marker `scripts/check_retired_terms.py` reads.
RETIRED_KEYS = (
    ("search.posture", "cadence.messages and cadence.boards"),                                 # retired-terms: ok: the validator's refusal list
    ("search.postures", "cadence.messages and cadence.boards"),                                # retired-terms: ok: the validator's refusal list
    ("search.linkedin_search_every_days", "cadence.boards.linkedin-jobsearch"),                # retired-terms: ok: the validator's refusal list
    ("search.company_intake_per_run", "nothing (the company step is gone)"),                   # retired-terms: ok: the validator's refusal list
    ("network.new_reachouts_per_week", "nothing (drafts come from events)"),                   # retired-terms: ok: the validator's refusal list
    ("network.followup_business_days", "nothing (drafts come from events)"),                   # retired-terms: ok: the validator's refusal list
)


def validate_days(value, key="board_days"):
    """`config_keys.validate_days`, same sentences: problems with a list of DISTINCT lower-case weekday names (`[]` when valid)."""
    if not isinstance(value, list):
        return ["%s is %r -- not a list of weekday names (%s)" % (key, value, ", ".join(WEEKDAYS))]
    problems = ["%s has %r -- not one of %s" % (key, day, ", ".join(WEEKDAYS)) for day in value if not isinstance(day, str) or day not in WEEKDAYS]
    if not problems and len(set(value)) != len(value):
        problems.append("%s repeats a day: %r" % (key, value))
    return problems


def runs_problem(value):
    return "cadence.runs is %r: one of %s" % (value, ", ".join(RUNS))


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _hours_problem(hours):
    if not isinstance(hours, list) or not 1 <= len(hours) <= MAX_HOURS:
        return "cadence.messages.hours is %r: a list of 1 to %d hours" % (hours, MAX_HOURS)
    if not all(_int(h) and 0 <= h <= 23 for h in hours):
        return "cadence.messages.hours is %r: every hour is a whole number 0 to 23" % (hours,)
    if hours != sorted(set(hours)):
        return "cadence.messages.hours is %r: ascending, no duplicate hour" % (hours,)
    return None


def _messages_problems(m):
    if not isinstance(m, dict):
        return ["cadence.messages is %r: an object" % (m,)]
    out = ["cadence.messages.%s is not a known key (known: days, hours, linkedin)" % k for k in m if k not in ("days", "hours", "linkedin")]
    if m.get("days") not in MESSAGE_DAYS:
        out.append("cadence.messages.days is %r: one of %s" % (m.get("days"), ", ".join(MESSAGE_DAYS)))
    bad = _hours_problem(m.get("hours"))
    if bad:
        out.append(bad)
    if "linkedin" in m and m["linkedin"] not in ("on", "off"):
        out.append("cadence.messages.linkedin is %r: on or off" % (m["linkedin"],))
    return out


def _entry_problems(key, e):
    where = "cadence.boards.%s" % key
    if not isinstance(e, dict):
        return ["%s is %r: an object" % (where, e)]
    out = ["%s.%s is not a known key (known: every, on, split)" % (where, k) for k in e if k not in ("every", "on", "split")]
    if e.get("every") not in EVERY:
        out.append("%s.every is %r: one of %s" % (where, e.get("every"), ", ".join(EVERY)))
    if e.get("every") == "weekly" and e.get("on") not in ON_DAYS:
        out.append("%s.on is %r: weekly needs a weekday, one of %s" % (where, e.get("on"), ", ".join(ON_DAYS)))
    if "on" in e and e.get("every") != "weekly":
        out.append("%s.on is only for every: weekly" % where)
    if "split" in e and key != COMPANY_KEY:
        out.append("%s.split is only for %s" % (where, COMPANY_KEY))
    if "split" in e and not isinstance(e["split"], bool):
        out.append("%s.split is %r: true or false" % (where, e["split"]))
    return out


def problems(cfg):
    """Every refusal of design 4.1 over `cfg` (the whole config.json object), as sentences; `[]` when `cadence` and `recruiters` are valid or absent."""
    out = []
    cad = cfg.get("cadence") if isinstance(cfg, dict) else None
    if isinstance(cfg, dict) and "cadence" in cfg:
        if not isinstance(cad, dict):
            out.append("cadence is %r: an object" % (cad,))
        else:
            out += ["cadence.%s is not a known key (known: messages, boards, board_batches_per_run, runs)" % k
                    for k in cad if k not in ("messages", "boards", "board_batches_per_run", "runs")]
            if "runs" in cad and cad["runs"] not in RUNS:
                out.append(runs_problem(cad["runs"]))
            if "messages" in cad:
                out += _messages_problems(cad["messages"])
            boards = cad.get("boards", {})
            if not isinstance(boards, dict):
                out.append("cadence.boards is %r: an object" % (boards,))
            else:
                for key, e in boards.items():
                    out += _entry_problems(key, e)
            lo, hi = BATCHES_RANGE
            if "board_batches_per_run" in cad and not (_int(cad["board_batches_per_run"]) and lo <= cad["board_batches_per_run"] <= hi):
                out.append("cadence.board_batches_per_run is %r: a whole number %d to %d" % (cad["board_batches_per_run"], lo, hi))
    if isinstance(cfg, dict) and "recruiters" in cfg:
        r = cfg["recruiters"]
        if not isinstance(r, dict):
            return out + ["recruiters is %r: an object" % (r,)]
        out += ["recruiters.%s is not a known key (known: batch_week, gap_weeks)" % k for k in r if k not in ("batch_week", "gap_weeks")]
        for k, lo, hi in (("batch_week", 1, 4), ("gap_weeks", 1, 8)):
            if k in r and not (_int(r[k]) and lo <= r[k] <= hi):
                out.append("recruiters.%s is %r: a whole number %d to %d" % (k, r[k], lo, hi))
    return out


def _dig(cfg, dotted):
    node = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def retired_present(cfg):
    """`[(key, carried to)]` for every retired key `cfg` still holds."""
    return [(k, to) for k, to in RETIRED_KEYS if isinstance(cfg, dict) and _dig(cfg, k) is not None]


def retired_problems(cfg, have):
    """One sentence per retired key on a profile pinned at 0.97.0 or later (design 3.1 'Validation after migration'); `[]` on an unpinned profile,
    where the same key means the migration is pending. `have` is the profile's highest pin (`X.Y.Z`) or None."""
    held = retired_present(cfg)
    if not held or have is None or tuple(int(x) for x in have.split(".")) < tuple(int(x) for x in MESSAGING_PIN.split(".")):
        return []
    return ["retired in 0.97.0: %s; your setting was carried to %s by the migration; the original is in the migrations backup directory "
            "(config.0.96.json)" % (k, to) for k, to in held]


def problems_of_profile(cfg, have):
    """`validate_data`'s one call: the shape problems and the retired-key problems; `have` is the profile's highest pin or None."""
    return problems(cfg) + retired_problems(cfg, have)


def _need(cfg, *path):
    node = cfg
    for part in path:
        if not isinstance(node, dict) or part not in node:
            raise ValueError("%s is not set in config.json (a pinned profile is seeded by the migration; `doctor.py --fix` seeds a missing one)"
                             % ".".join(path))
        node = node[part]
    return node


def messages(cfg):
    """`{days, hours, linkedin}` (`linkedin` defaults to `on`). Raises `ValueError` naming the key when unset or unreadable."""
    m = dict(_need(cfg, "cadence", "messages"))
    bad = _messages_problems(m)
    if bad:
        raise ValueError("; ".join(bad))
    m.setdefault("linkedin", "on")
    return m


def boards(cfg):
    """`{key: {every, on, split}}` as stored (an absent `cadence.boards` is `{}`). Raises `ValueError` on an unreadable entry."""
    cad = _need(cfg, "cadence")
    b = cad.get("boards", {})
    bad = [p for p in problems({"cadence": {"boards": b}}) if p.startswith("cadence.boards")]
    if bad:
        raise ValueError("; ".join(bad))
    return b


def board_batches(cfg):
    n = _need(cfg, "cadence").get("board_batches_per_run", 1)
    if not (_int(n) and BATCHES_RANGE[0] <= n <= BATCHES_RANGE[1]):
        raise ValueError("cadence.board_batches_per_run is %r: a whole number %d to %d" % ((n,) + BATCHES_RANGE))
    return n


def recruiters(cfg):
    """`{batch_week, gap_weeks}`, each defaulting to the shipped 2 and 3 when absent. Raises `ValueError` when unreadable."""
    r = cfg.get("recruiters", {}) if isinstance(cfg, dict) else {}
    bad = problems({"recruiters": r})
    if bad:
        raise ValueError("; ".join(bad))
    return {"batch_week": r.get("batch_week", SEED["recruiters"]["batch_week"]), "gap_weeks": r.get("gap_weeks", SEED["recruiters"]["gap_weeks"])}


def board_keys(channels):
    """Every key `cadence.py schedule` accepts: the two specials and each non-retired `job-board` or `aggregator` channel id (the type-level
    reading; `channels_due` applies the finer access rules when it builds a worklist)."""
    ids = sorted(c["id"] for c in channels if isinstance(c, dict) and c.get("id") and c.get("type") in ("job-board", "aggregator")
                 and c.get("relationship_status") != "retired")
    return list(SPECIAL_KEYS) + [i for i in ids if i not in SPECIAL_KEYS]


def set_schedule(cfg, keys, board, every, on=None, split=None):
    """A COPY of `cfg` with `cadence.boards[board]` set, or `ValueError` and nothing changed. `keys` is `board_keys(channels)`. `on` defaults to
    `mon` for weekly (and is refused otherwise); `split` is `True`/`False`/None and only for `company-pages`. Returns `(copy, entry)`."""
    if board not in keys:
        raise ValueError("%r is not a board key (known: %s)" % (board, ", ".join(keys)))
    if every not in EVERY:
        raise ValueError("%r is not a schedule (one of %s)" % (every, ", ".join(EVERY)))
    if on is not None and every != "weekly":
        raise ValueError("--on is only for weekly")
    if split is not None and board != COMPANY_KEY:
        raise ValueError("--split is only for %s" % COMPANY_KEY)
    out = copy.deepcopy(cfg)
    cad = out.setdefault("cadence", {})
    old = cad.setdefault("boards", {}).get(board, {})
    entry = {"every": every}
    if every == "weekly":
        entry["on"] = on or "mon"
    if board == COMPANY_KEY:
        entry["split"] = old.get("split", False) if split is None else split
    bad = _entry_problems(board, entry)
    if bad:
        raise ValueError("; ".join(bad))
    cad["boards"][board] = entry
    return out, entry


def set_messages(cfg, days=None, hours=None, linkedin=None):
    """A COPY of `cfg` with `cadence.messages` changed in the given keys, or `ValueError` and nothing changed. `hours` is a list of ints."""
    out = copy.deepcopy(cfg)
    m = out.setdefault("cadence", {}).setdefault("messages", copy.deepcopy(SEED["cadence"]["messages"]))
    for key, value in (("days", days), ("hours", hours), ("linkedin", linkedin)):
        if value is not None:
            m[key] = value
    bad = _messages_problems(m)
    if bad:
        raise ValueError("; ".join(bad))
    return out, m
