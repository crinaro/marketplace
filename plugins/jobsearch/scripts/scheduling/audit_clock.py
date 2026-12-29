"""When was "did we miss a reply?" last asked of each mailbox? (jobsearch 0.105.0, dev 1265, docs/design-jobsearch-on-demand.md section 5.)

`reconcile.py --all` is that audit. It used to ride the weekly review; now the daily run does it at the end of its mail step, at most once in `EVERY_DAYS`
days, and this module says whether it is due. The clock is a fact already stored: the audit writes one `swept` row per mailbox with `by: "reconcile-audit"`
(`BY`), so there is no new store and no new event, and an older engine reads the row as any other sweep.

    due(recs, mailboxes, today)       the mailboxes with NO audit row in the last `EVERY_DAYS` days, successful or not: an unreachable mailbox does not
                                      rerun the whole audit every day. A mailbox a connector could not cover writes no row, so it stays due
    overdue(recs, mailboxes, today)   `[(mailbox, why)]` where the last SUCCESSFUL audit is over `STALE_DAYS` days old, or every audit since the first one,
                                      over `STALE_DAYS` days ago, has failed. A mailbox never audited at all is `due`, not overdue: the next run does it

Pure over the journal's rows. Capability module of `reconcile.py` and `doctor.py`. Python 3.9+, standard library only."""

import datetime

BY = "reconcile-audit"
EVERY_DAYS = 7
STALE_DAYS = 30


def _days(recs, mailbox, ok_only=False):
    out = []
    for r in recs:
        if r.get("event") == "swept" and r.get("by") == BY and r.get("mailbox") == mailbox and (r.get("ok") or not ok_only):
            try:
                out.append(datetime.date.fromisoformat(str(r.get("at"))[:10]))
            except ValueError:
                continue                                  # an unreadable date is no evidence of an audit: the mailbox stays due
    return out


def due(recs, mailboxes, today):
    return [m for m in mailboxes if not any((today - d).days < EVERY_DAYS for d in _days(recs, m))]


def due_line(recs, mailboxes, today):
    """`(due?, the one line --audit-due prints)`."""
    if not mailboxes:
        return False, "AUDIT DUE no: no mailbox is configured, so there is nothing to audit"
    late = due(recs, mailboxes, today)
    if late:
        return True, "AUDIT DUE yes: %s" % ", ".join(late)
    return False, "AUDIT DUE no: every mailbox was audited in the last %d days" % EVERY_DAYS


def overdue(recs, mailboxes, today):
    out = []
    for m in mailboxes:
        ok, tried = _days(recs, m, ok_only=True), _days(recs, m)
        if ok and (today - max(ok)).days > STALE_DAYS:
            out.append((m, "last completed %s (%d days ago)" % (max(ok).isoformat(), (today - max(ok)).days)))
        elif tried and not ok and (today - min(tried)).days > STALE_DAYS:
            out.append((m, "never completed; first tried %s" % min(tried).isoformat()))
    return out
