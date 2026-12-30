"""touch_rules: a touch's plan against its pursuit's plan (design-connected-entities.md §21; public #351).

A touch carries the `plan_id` that governed when it was made; a pursuit moved to another plan (`play_choice.py`) keeps its
earlier touches as they are. **Such a touch is history**, a NOTICE: printed, exit code unchanged, no write refused. It is
history when its plan id names a real plan and it is dated on or before `plan_assigned_on`, the day the pursuit was put on
its present plan (a date alone cannot order the two on that day). With no such date, a touch that was sent (status `sent`
and dated, a reply date or an outcome) is history. **Any other mismatch with a real plan is a WARNING**, which blocks nothing
either: a message drafted before the change and sent after it keeps its old plan id, and no command clears it. A plan id
naming no plan is a PROBLEM, which `validate_data.py` reports itself.

Capability module of `validate_data.py`. Python 3.9+, standard library only."""

import datetime


def _day(value):
    """The ISO day `value` starts with (`YYYY-MM-DD`, with or without a time), or None."""
    try:
        return datetime.date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def _is_history(touch, opp):
    since, day = _day(opp.get("plan_assigned_on")), _day(touch.get("date"))
    if since:
        return bool(day) and day <= since
    return bool((touch.get("status") == "sent" and day) or touch.get("responded_on") or touch.get("outcome"))


def check_touch_plan(touch, label, opp, plan_ids, warnings, notices):
    """Append to `warnings` or `notices` when `touch`'s plan is not its opportunity row `opp`'s plan."""
    mine, theirs = touch.get("plan_id"), (opp or {}).get("plan_id")
    if not (mine and theirs) or mine == theirs or mine not in plan_ids:
        return
    said = "%s: plan_id %r does not match opportunity %r's own plan_id %r" % (label, mine, opp.get("id"), theirs)
    if _is_history(touch, opp):
        notices.append(said + ": made under the earlier plan of a re-planned pursuit, kept as it is")
    else:
        warnings.append(said + ": dated after the pursuit changed plan, or not sent; it may have been drafted before the change")


def print_notices(notices):
    """The NOTICE block of the validator's report; nothing when there is none."""
    if not notices:
        return
    print("\n" + "-" * 68)
    print("%d NOTICE(S): history kept as it is; not a problem, exit code unchanged" % len(notices))
    print("-" * 68)
    for n in notices:
        print("  ~ " + n)
