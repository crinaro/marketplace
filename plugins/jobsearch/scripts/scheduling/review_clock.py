"""When was the last strategy review, and what does "since the last review" mean? (jobsearch 0.105.0, dev 1265, docs/design-jobsearch-on-demand.md section 5.)

    last_review(recs)       the date of the newest COMPLETED review: a journal run of kind `strategy-review`, or of the old kind `weekly`, with its `end` row.
                            `weekly-retired` is the old command saying it no longer reviews, so it is never one. None when there is none
    since(recs, today)      the start of the window a review reads: that date, at most `WINDOW_DAYS` back, and `WINDOW_DAYS` back when there is none
    line(recs)              the network summary's words. A date, never a judgement: a review is never late

Pure over the journal's rows. Capability module of `access.py` and `funnel_report.py`. Python 3.9+, standard library only."""

import datetime

KINDS = ("strategy-review", "weekly")
WINDOW_DAYS = 90
WORD = "last-review"               # `access.py --since last-review`


def last_review(recs):
    ended = {r.get("run_id") for r in recs if r.get("event") == "end"}
    days = []
    for r in recs:
        if r.get("event") == "start" and r.get("kind") in KINDS and r.get("run_id") in ended:
            try:
                days.append(datetime.date.fromisoformat(str(r.get("at"))[:10]))
            except ValueError:
                continue
    return max(days) if days else None


def since(recs, today):
    floor = today - datetime.timedelta(days=WINDOW_DAYS)
    last = last_review(recs)
    return max(last, floor) if last else floor


def line(recs):
    last = last_review(recs)
    return "%s   (start one with /jobsearch:strategy-review)" % (last.isoformat() if last else "none recorded")
