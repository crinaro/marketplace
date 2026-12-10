"""unpolled_boards: say, in the person's words, when a channel the board sweep owns has no schedule, so no run checks it (jobsearch 0.98.0; dev 1145, coordinator ruling 2026-12-08).

A board (`job-board` or `aggregator`) is swept only on the schedule the person gave it (`cadence.boards.<id>`, owner decision 2 of 2026-12-06); a channel with no entry is swept by
nobody. Before 0.98.0 that reached the person only as `DUE, NOT SCHEDULED` in `channels_due.py`'s listing. Retyping a career page to `aggregator` (dev 1145's answer for a site that
lists many employers' roles) takes it OUT of the career-page rotation, so without a schedule it went from swept to never swept, silently. Two places now say so:

    retype_lines(row, root)    `record.py set <id> type aggregator --file channels` (and any channels write that leaves a board unscheduled): a loud warning after the write
    summary_lines(root)        the run summary: one line per aggregator nobody polls, naming the site and the one sentence that fixes it

Every aggregator with no entry is named, due today or not: with no schedule it is never checked, so it is always owed one. An unreadable `config.json` or channel store is said
(NOT CHECKED), never read as "all scheduled". Python 3.9+, standard library only."""

import json
import os

from scheduling import _cadence_cfg as _cfg

BOARD_TYPES = ("job-board", "aggregator")     # `config_keys.SWEEP_CHANNEL_TYPES["board"]`, held equal by `tests/searching/test_unpolled_boards.py`
KIND_WORDS = {"aggregator": "a site that lists many employers' roles", "job-board": "a job board"}
FIX = ("tell Claude how often to check it (for example every weekday: cadence.py schedule %s every-weekday; or weekly: cadence.py schedule %s weekly --on mon), "
       "or, to never check it, cadence.py schedule %s off")                 # finding 2092: `off` is an entry too, so the line stops


def _scheduled(cfg):
    """The keys `cadence.boards` has an entry for; `ValueError` when it cannot be read."""
    return set(_cfg.boards(cfg))


def read_config(root):
    """`config.json` at `root`, or `ValueError` naming what failed."""
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise ValueError("config.json unreadable (%s)" % e)


def read_channels(root):
    """`data/channels.jsonl` at `root` (absent: `[]`), or `ValueError` naming what failed."""
    path = os.path.join(root, "data", "channels.jsonl")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            return [json.loads(l) for l in fh if l.strip()]
    except (OSError, ValueError) as e:
        raise ValueError("data/channels.jsonl unreadable (%s)" % e)


def unpolled(channels, cfg, types=("aggregator",)):
    """The live channel rows of `types` that `cadence.boards` has no entry for, in store order. `ValueError` when the schedule cannot be read."""
    have = _scheduled(cfg)
    return [c for c in channels if isinstance(c, dict) and c.get("id") and c.get("type") in types
            and c.get("relationship_status") != "retired" and c["id"] not in have]


def retype_lines(row, root):
    """The warning a channels write prints when it leaves `row` a board with no schedule (`[]` when it is scheduled, retired or not a board)."""
    if not isinstance(row, dict) or row.get("type") not in BOARD_TYPES or row.get("relationship_status") == "retired" or not root:
        return []
    try:
        if unpolled([row], read_config(root), BOARD_TYPES) == []:
            return []
    except ValueError as e:
        return ["  ⚠️ SCHEDULE NOT CHECKED for %s: %s" % (row.get("id"), e)]
    rid = row["id"]
    return ["  ⚠️ NOT SCHEDULED: %s is now %s, and no run will check it until it has a schedule. It has left the career-page rotation."
            % (row.get("label") or rid, KIND_WORDS[row["type"]]),
            "     To have it checked, " + FIX % (rid, rid, rid) + "."]


def summary_lines(root):
    """The run summary's lines for the aggregators nobody polls (`[]` when there are none)."""
    if not root:
        return []
    try:
        rows = unpolled(read_channels(root), read_config(root))
    except ValueError as e:
        return ["aggregators: NOT CHECKED (%s)" % e]
    return ["NOT SCHEDULED: %s lists many employers' roles, but no run checks it; %s." % (c.get("label") or c["id"], FIX % (c["id"], c["id"], c["id"]))
            for c in rows]
