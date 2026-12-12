"""owed_followups: the submitted applications no follow-up names, said in the run summary (jobsearch 0.100.0, dev 1172 / public 350).

Until 0.100.0 `views/applying.md` carried a section, "Follow-up work your applications created", with one line per submitted application
that no ask, draft or touch names as its trigger ("generate the follow-up and stamp it `trigger_kind: application`"). That is work the
ENGINE owes, not an action the candidate takes, so it left the candidate's to-do view and is said here, once per run, in the summary a
daily or search run already writes (`run_summary.py`). The rows are `trigger.report()["untriggered"]`, which the caller reads and passes
in: this module imports no entry point.

    summary_lines(rows, error=None)   [] when nothing is owed; else one line naming the count and the first titles. A failed read is
                                      said (`error`), never silent.

Pure. Python 3.9+, standard library only."""

TITLES_SHOWN = 5


def summary_lines(rows, error=None):
    """The run summary's line about the follow-ups owed (module docstring)."""
    if error:
        return ["FOLLOW-UPS OWED: not checked (%s)" % error]
    seen, names = set(), []
    for r in rows or ():
        key = r.get("opp_id") or r.get("app_id")
        if key in seen:
            continue
        seen.add(key)
        names.append(str(r.get("title") or r.get("opp_id") or "?"))
    if not names:
        return []
    more = len(names) - TITLES_SHOWN
    return ["FOLLOW-UPS OWED: %d submitted application(s) have no follow-up linked yet -- %s%s. Draft each one's follow-up with "
            "`trigger_kind: application` and the application as `trigger_ref`."
            % (len(names), ", ".join(names[:TITLES_SHOWN]), " (+%d more)" % more if more > 0 else "")]


def lines_for(root, report):
    """`summary_lines` over `report(root)["untriggered"]`; `report` is `trigger.report`, passed in by the caller. No root, no line;
    a report that raises is said, never silent."""
    if root is None:
        return []
    try:
        rows = report(root)["untriggered"]
    except Exception as e:                                      # noqa: BLE001 - said, never silent
        return summary_lines((), error="%s: %s" % (type(e).__name__, str(e)[:100]))
    return summary_lines(rows)
