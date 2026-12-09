"""A FROZEN copy of the 0.96 posture reads that `m_0_97_0_messaging_first` needs (docs/design-jobsearch-0.97.0.md 5).

One module of `migrations/` (design-component-segmentation.md §5). `posture.py` and `presence/posture_cfg.py` are deleted by 0.97.0 (piece B3), and a released (retired-terms: ok)
migration must never depend on code a later release removes or changes, so what the mapping needs of the old reads is held here: which posture was active, the
words the cron field says, the shipped hours of each posture name, and how a list of weekdays becomes one of the three board schedules. Nothing here imports another
migration or an entry point, and nothing here writes. Python 3.9+, standard library only.

A line that names a key 0.97.0 removed ends with the marker `scripts/check_retired_terms.py` reads (retired-terms: ok)."""

# ---- what the shipped postures were (the 0.96 tables), reduced to what the mapping reads -------------------------------------------------------------------------
SHIPPED_DEFAULT = "economy"                     # `SEARCH_POSTURE_DEFAULT`: the posture a profile with none named was read as
SHIPPED_HOURS = {"minimal": [8], "economy": [8, 15], "standard": [8, 12, 16], "full": [7, 9, 11, 13, 15]}     # the hours of each shipped cron
# The whole shipped table, frozen (dev #1143, second review item 4): what 0.96 ran for a posture the config NAMED but did not define. Read from `SEARCH_POSTURES_DEFAULT` in
# `plugins/jobsearch/scripts/config_keys.py` at tag `jobsearch--v0.96.1` (commit b7040cec), reduced to the keys the mapping reads (the `_for` prose, the runs per day and the
# drafting budget are not carried to the two cadences).
# `shipped_posture(name)` hands out a copy, so a caller can never change the table.
SHIPPED_POSTURES = {
    "minimal": {"cron": "0 8 * * *", "max_agents_per_run": 0, "unattended": ["sweeps"], "company_days": [], "board_days": []},                                          # retired-terms: ok
    "economy": {"cron": "0 8,15 * * *", "max_agents_per_run": 1, "unattended": ["sweeps", "linkedin", "board"], "company_days": ["mon"], "board_days": ["tue"]},               # retired-terms: ok
    "standard": {"cron": "0 8,12,16 * * *", "max_agents_per_run": 2, "unattended": ["sweeps", "linkedin", "research", "board"], "company_days": ["mon", "wed"],             # retired-terms: ok
                 "board_days": ["tue", "thu"]},
    "full": {"cron": "0 7,9,11,13,15 * * *", "max_agents_per_run": 5, "unattended": ["sweeps", "linkedin", "research", "drafting", "board"], "company_days": ["mon", "wed", "fri"],  # retired-terms: ok
             "board_days": ["tue", "thu", "sat"]},
}
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ON_DAYS = WEEKDAYS[:5]
MAX_HOURS = 8
BOARD_TOKEN = "board"
LINKEDIN_TOKEN = "linkedin"

# The keys 0.97.0 removes from config.json, as path tuples (a dotted name would be a retired-term hit in a file that is not a record), each with where it went.
REMOVED = (
    (("search", "posture"), "cadence.messages and cadence.boards"),
    (("search", "postures"), "cadence.messages and cadence.boards"),
    (("search", "linkedin_search_every_days"), "cadence.boards.linkedin-jobsearch"),          # retired-terms: ok: the 0.97.0 conversion reads the key
    (("search", "company_intake_per_run"), "nothing (the company step is gone)"),             # retired-terms: ok: the 0.97.0 conversion reads the key
    (("network", "new_reachouts_per_week"), "nothing (drafts come from events)"),            # retired-terms: ok: the 0.97.0 conversion reads the key
    (("network", "followup_business_days"), "nothing (drafts come from events)"),            # retired-terms: ok: the 0.97.0 conversion reads the key
)
# A note beside the removed key that only describes it ("pick a name from `postures` below"): removed with it, since it would describe nothing.
NOTE_PATH = ("search", "_posture_note")


def dig(cfg, path):
    """The value at `path` (a tuple of keys) in `cfg`, or None when any step is absent or not an object."""
    node = cfg
    for part in path:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def active(cfg):
    """`(name, posture, why)`: the active posture's name and object, or `(name, None, the sentence)` when the profile names none, names one it does not define, or
    defines it as something that is not an object. The sentence is what the migration says it did instead (the shipped default)."""
    search = cfg.get("search") if isinstance(cfg, dict) else None
    if not isinstance(search, dict):
        return SHIPPED_DEFAULT, None, "config.json has no search settings, so the shipped %s settings were used" % SHIPPED_DEFAULT
    name = search.get("posture")
    postures = search.get("postures")
    if not isinstance(name, str) or not name:
        return SHIPPED_DEFAULT, None, "config.json names no posture, so the shipped %s settings were used" % SHIPPED_DEFAULT
    if not isinstance(postures, dict) or not isinstance(postures.get(name), dict):
        return name, None, "the posture %r is not defined in config.json, so the shipped settings for its name were used" % name
    return name, postures[name], None


def shipped_posture(name):
    """A copy of the shipped posture called `name` (the keys `SHIPPED_POSTURES` holds), or None for a name the engine never shipped."""
    row = SHIPPED_POSTURES.get(name) if isinstance(name, str) else None
    return {k: list(v) if isinstance(v, list) else v for k, v in row.items()} if row else None


def shipped_hours(name):
    """The hours of the shipped cron for `name`; a name the engine never shipped reads as the default's."""
    return list(SHIPPED_HOURS.get(name, SHIPPED_HOURS[SHIPPED_DEFAULT]))


def unattended(posture):
    """The posture's `unattended` tokens as a list (an absent or unreadable list reads as none)."""
    u = posture.get("unattended") if isinstance(posture, dict) else None
    return [t for t in u if isinstance(t, str)] if isinstance(u, list) else []


def linkedin_unattended(posture):
    """True when `linkedin` is in the posture's `unattended` tokens (an unreadable posture is read as the shipped one, which has it)."""
    return not isinstance(posture, dict) or LINKEDIN_TOKEN in unattended(posture)


def linkedin_runs_zero(posture):
    """True when the posture set `linkedin_runs_per_day` to zero (an absent or unreadable value reads as the shipped one)."""      # retired-terms: ok: the 0.97.0 conversion reads the key
    return isinstance(posture, dict) and _int(posture.get("linkedin_runs_per_day")) and posture["linkedin_runs_per_day"] == 0       # retired-terms: ok: the 0.97.0 conversion reads the key


def max_agents(posture):
    """The posture's agent budget as a whole number, or None when absent or unreadable."""
    v = posture.get("max_agents_per_run") if isinstance(posture, dict) else None       # retired-terms: ok: the 0.97.0 conversion reads the key
    return v if _int(v) else None


def weekday_list(value):
    """`(days, None)` for a list of distinct weekday names, or `(None, the reason)` when `value` is absent or is not one."""
    if value is None:
        return None, "it is not set"
    if not isinstance(value, list) or not all(isinstance(d, str) and d in WEEKDAYS for d in value) or len(set(value)) != len(value):
        return None, "it is %r, not a list of distinct weekday names" % (value,)
    return list(value), None


def map_days(days):
    """`(entry, exact)` for a list of weekdays: the schedule it becomes and whether it became exactly that.

    `[]` is `off`; one weekday is `weekly` on that day; Mon to Fri (five or more days including them) is `every-weekday`; anything else is `tue-fri`. Exact means the
    new schedule fires on the very days the old list named: a Saturday, a Thursday or any list the three words cannot say is mapped and reported, never silently."""
    s = set(days)
    if not days:
        return {"every": "off"}, True
    if len(days) == 1 and days[0] in ON_DAYS:
        return {"every": "weekly", "on": days[0]}, True
    if len(days) >= 5 and set(ON_DAYS) <= s:
        return {"every": "every-weekday"}, s == set(ON_DAYS)
    return {"every": "tue-fri"}, s == {"tue", "fri"}


def linkedin_search_entry(posture_off, every_days):
    """`(entry, exact)` for `linkedin-jobsearch`: off when the posture kept LinkedIn off; else 1 or fewer days apart is every weekday, 2 or 3 is `tue-fri`, 4 or more is
    weekly on Monday, and an absent or unreadable value is `tue-fri` (the shipped 2). `exact` is False for an unreadable value."""
    if posture_off:
        return {"every": "off"}, True
    if every_days is None:
        return {"every": "tue-fri"}, True
    if not _int(every_days):
        return {"every": "tue-fri"}, False
    if every_days <= 1:
        return {"every": "every-weekday"}, True
    if every_days <= 3:
        return {"every": "tue-fri"}, True
    return {"every": "weekly", "on": "mon"}, True


WEEKDAY_CRON = ("1-5", "1,2,3,4,5", "mon-fri")


def read_cron(cron, name):
    """`(hours, days, why)`: the message hours and the message days a posture's cron field gives.

    Hours are the hour field's list, ascending and without repeats. Days are `every-weekday` when the day-of-week field is `1-5` (or says the same five days), else
    `every-day`. `why` is None when the cron was read exactly (minute 0, day-of-month and month `*`, day-of-week `*` or Monday to Friday) and is the sentence naming
    what the cadence words cannot say otherwise. A cron that cannot be read at all (not five fields, an hour that is not a whole number 0 to 23, a range or a step, more
    than eight hours) gives the shipped hours for the posture's name and every day, with a `why` that names it."""
    fallback = (shipped_hours(name), "every-day")
    fields = cron.split() if isinstance(cron, str) else []
    if cron is None:
        return fallback + ("the posture has no cron schedule",)
    if len(fields) != 5:
        return fallback + ("the schedule %r is not a cron line the migration can read" % (cron,),)
    minute, hour, dom, month, dow = fields
    parts = hour.split(",")
    if not all(p.isdigit() and 0 <= int(p) <= 23 for p in parts):
        return fallback + ("the hours in %r are not a list of whole hours" % (cron,),)
    hours = sorted({int(p) for p in parts})
    if len(hours) > MAX_HOURS:
        return fallback + ("%r names more than %d hours" % (cron, MAX_HOURS),)
    days = "every-weekday" if dow.lower() in WEEKDAY_CRON else "every-day"
    said = []
    if minute != "0":
        said.append("the minute %s is dropped (messages are checked on the hour)" % minute)
    if dom != "*" or month != "*":
        said.append("its day-of-month and month fields are dropped")
    if dow != "*" and dow.lower() not in WEEKDAY_CRON:
        said.append("its days %s became every day" % dow)
    return hours, days, ("the schedule %r: %s" % (cron, "; ".join(said))) if said else None
