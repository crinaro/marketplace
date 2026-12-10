"""The strict parsers of each structured row kind (start, drain, readmit, mail-status, profile-schema, network,
companies-raised, recruiter-batch, play-chosen) and `_ROW_CHECKS`, the table `journal_file.read` checks every row against; the profile-pin version
pattern.

Capability module of `journal.py` (S4a, moved unedited)."""

import datetime
import re
from journaling import connector_reason
from journaling.search_rows import (
    check_matching_block,
    check_roles_new_fields,
    check_search_on_row,
    check_search_page_row,
    check_search_pass_row,
    check_skip_row,
    check_warning_row,
)
from journaling.tables import JournalError, PASS_PANE_STATES


_MACHINE_RE = re.compile(r"^[0-9a-f]{32}$")
_OFFSET_RE = re.compile(r"^[+-](?:[01]\d|2[0-3]):[0-5]\d$")


# ⭐⭐ dev #834 (jobsearch 0.86.0; design-network-first.md sections 12.1, 13.1, 14.2) -- THE PROFILE PIN.
#
# A `profile-schema` journal event, `{event, at, min_engine, by}`, says "this profile carries shapes an engine
# older than `min_engine` cannot read". It is a JOURNAL event on purpose: the only stop jobsearch 0.83.0-0.85.0
# honour is `journal.read` raising on an event it does not know, so a pin that is anything else (a stamp, a config
# key) would stop none of them. 0.86.0 and later consult THIS pin, never the `.jobsearch-schema` stamp, for the
# forward refusal.
#
# THE PIN IS READ TWO WAYS, AND THE DIFFERENCE IS LOAD-BEARING:
#   `pin_scan(root)`      TOLERANT. Line by line, ignoring every line that does not parse or is not a
#                         `profile-schema` event, and NOTHING else is validated. Why: a LATER engine may add an event
#                         this engine does not know, and the strict reader would raise "unknown event" before it
#                         reached the pin, so the refusal would name the unknown event instead of the pin.
#   `profile_pin(recs)`   the same answer over rows `read()` already returned (the migration's success condition).
# `pin_refusal(root)` is the sentence both `read()` and `append()` raise with when the pin is above this engine, so a
# 0.86.0 machine on a 0.87.0 profile writes nothing and stops at its first journal call (V1).
PIN_EVENT = "profile-schema"
PIN_FIELDS = ("event", "at", "min_engine", "by")
_PIN_VER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def _pin_ver(v):
    """`(major, minor, patch)` for an `X.Y.Z` string, else None (never raises: the tolerant scan ignores a pin it
    cannot parse, and the strict row check refuses one)."""
    m = _PIN_VER_RE.match(v) if isinstance(v, str) else None
    return tuple(int(g) for g in m.groups()) if m else None


# dev #820 / public #175 (design-role-pipeline.md section 4.5, 17) -- the `drain` event: one `planned`
# when a run admits its intake, one `closed` when it checks every admitted role finished (and at most one
# MORE, written on its behalf by the next run when it died). CLOSED vocabularies, validated at write and
# again at read. `lifecycle.CAUSES` is these plus the three causes `stage()` derives and never stores.
DRAIN_PHASES = ("planned", "closed")
CAPACITY_REASONS = ("no-render-route", "time-bound")
DRAIN_RUN_CAUSES = ("run-died", "cause-not-recorded", "not-dispatched", "deadline-reached")
DRAIN_ROLE_CAUSES = ("agent-returned-nothing", "capture-refused", "challenge", "render-failed",
                     "surface-cannot-read", "site-not-allowed")
# 0.85.0 (dev #839 / public #182, dev #840 / public #181; design-hidden-pane-reads.md sections 7.1, 10): a third cause
# class. The page was never read (the Browser pane was hidden, or the reader's tab stayed in the background), so the
# cause is neither the run's fault nor the role's: it breaks both retry-stop chains and counts toward neither.
DRAIN_ENV_CAUSES = ("pane-hidden",)
DRAIN_CLOSE_CAUSES = DRAIN_RUN_CAUSES + DRAIN_ROLE_CAUSES + DRAIN_ENV_CAUSES
# The admission classes. `held` (0.85.0) is a role whose read could not happen for an ENVIRONMENT cause: it waits
# behind retry, returned and legacy, and new roles keep their reserved share ahead of it. The 0.84.0 reader's key set
# is the first four: a stored `admitted_by_class` carries EITHER those four OR those plus `held`, and 0.85.0 WRITES
# `held` ONLY WHEN IT IS NON-ZERO (a journal that never held a role stays readable by 0.84.0).
DRAIN_CLASSES = ("retry", "returned", "legacy", "held", "new")
DRAIN_CLASSES_084 = ("retry", "returned", "legacy", "new")
# ⚠️ ROLLBACK RISK, STATED (0.85.0): an engine older than 0.85.0 raises on any journal holding a `held` admission
# class, a `readmit` event or an environment-class close cause (`read()` refuses them), so after one run on this
# version an older version cannot read this profile's journal. It is the 0.82.0 cutover's accepted behaviour (the
# older machine "stops at the journal read"); `lifecycle.process_report`'s `ENGINE SKEW` line shows it on the newer
# machine. The break starts at the FIRST `held` admission, environment close or `readmit` event, not at upgrade.
# The 0.85.0 release note says: upgrade every machine that shares the profile.
RENDER_ROUTES = ("yes", "no")
DRAIN_PLANNED_FIELDS = ("intake", "capacity", "render_route", "attended", "admitted", "waiting",
                        "retry_stopped", "fanout", "solo", "fetch_calls", "reserved_new",
                        "admitted_by_class", "excluded_open")


def _is_int(v, lo=0, hi=None):
    return isinstance(v, int) and not isinstance(v, bool) and v >= lo and (hi is None or v <= hi)


def _id_list(label, v, what="drain"):
    if (not isinstance(v, list) or any(not isinstance(i, str) or not i or re.search(r"\s", i) for i in v)
            or len(set(v)) != len(v)):
        raise JournalError("%s %s=%r is not a list of distinct ids (non-empty strings without "
                           "whitespace)" % (what, label, v))


DRAIN_COMPANIES_FIELDS = ("setting", "admitted", "considered", "capped", "split")


def _check_companies_block(c):
    """dev #834 (design-network-first.md 3.5) -- the shape of the `companies` block a `drain planned` event may carry (0.86.0:
    intake is counted in COMPANIES, and the figures sit BESIDE the role fields, which keep their 0.83.0 meaning). Exactly the
    five keys `setting`, `admitted`, `considered`, `capped`, `split`: `setting` an int 1..100; `admitted` and `split` lists of
    distinct company ids with `split` a subset of `admitted`; `considered` an int >= len(admitted); `capped` an int with
    0 <= capped <= considered - len(admitted). ONE function, called by the reader (`_check_drain_row`) and by `record_drain`
    BEFORE it appends, so a row the reader would refuse is never written. A legacy `planned` event with no block is a
    role-unit plan and reads as before."""
    if not isinstance(c, dict) or set(c) != set(DRAIN_COMPANIES_FIELDS):
        raise JournalError("drain planned companies must be exactly {%s} -- got %r"
                           % (", ".join(DRAIN_COMPANIES_FIELDS), c))
    if not _is_int(c["setting"], 1, 100):
        raise JournalError("drain planned companies.setting=%r is not 1..100" % (c["setting"],))
    _id_list("companies.admitted", c["admitted"])
    _id_list("companies.split", c["split"])
    if not set(c["split"]) <= set(c["admitted"]):
        raise JournalError("drain planned companies.split %r names a company that is not in companies.admitted %r"
                           % (c["split"], c["admitted"]))
    n = len(c["admitted"])
    if not _is_int(c["considered"]) or c["considered"] < n:
        raise JournalError("drain planned companies.considered=%r is not an integer >= len(admitted) (%d)"
                           % (c["considered"], n))
    if not _is_int(c["capped"]) or c["capped"] > c["considered"] - n:
        raise JournalError("drain planned companies.capped=%r is not 0..considered-admitted (%d)"
                           % (c["capped"], c["considered"] - n))


def _check_drain_row(rec):
    """The shape of a `drain` event, for the writer and the reader alike. Raises `JournalError`."""
    phase = rec.get("phase")
    if phase not in DRAIN_PHASES:
        raise JournalError("drain phase %r is not one of %r" % (phase, DRAIN_PHASES))
    if not isinstance(rec.get("run_id"), str) or not rec["run_id"]:
        raise JournalError("drain requires run_id")
    if phase == "planned":
        if rec.get("on_behalf_of") is not None:
            raise JournalError("drain planned: a plan is the run's own act (on_behalf_of is for a close)")
        missing = [k for k in DRAIN_PLANNED_FIELDS if rec.get(k) is None]
        if missing:
            raise JournalError("drain planned is missing %s" % ", ".join(missing))
        if not _is_int(rec["intake"], 1, 300):
            raise JournalError("drain planned intake=%r is not 1..300" % (rec["intake"],))
        if not _is_int(rec["capacity"], 0) or rec["capacity"] > rec["intake"]:
            raise JournalError("drain planned capacity=%r is not 0..intake (%r)" % (rec["capacity"], rec["intake"]))
        reason = rec.get("capacity_reason")
        if rec["capacity"] < rec["intake"]:
            if reason not in CAPACITY_REASONS:
                raise JournalError("drain planned capacity %r is below intake %r, so capacity_reason must be "
                                   "one of %r (got %r): a cut is never silent"
                                   % (rec["capacity"], rec["intake"], CAPACITY_REASONS, reason))
        elif reason is not None:
            raise JournalError("drain planned capacity_reason %r with capacity == intake" % (reason,))
        if rec["render_route"] not in RENDER_ROUTES:
            raise JournalError("drain planned render_route %r is not one of %r" % (rec["render_route"], RENDER_ROUTES))
        if rec["render_route"] == "no" and rec["capacity"] != 0:
            raise JournalError("drain planned: no render route admits nothing (capacity must be 0)")
        if not isinstance(rec["attended"], bool):
            raise JournalError("drain planned attended=%r is not a boolean" % (rec["attended"],))
        adm = rec["admitted"]
        if not isinstance(adm, dict) or set(adm) != {"opps", "items"}:
            raise JournalError("drain planned admitted must be {opps: [...], items: [...]} -- got %r" % (adm,))
        _id_list("admitted.opps", adm["opps"])
        _id_list("admitted.items", adm["items"])
        w = rec["waiting"]
        if (not isinstance(w, dict) or set(w) != {"count", "oldest"} or not _is_int(w["count"])
                or not (w["oldest"] is None or re.match(r"^\d{4}-\d{2}-\d{2}$", str(w["oldest"])))):
            raise JournalError("drain planned waiting must be {count: n, oldest: date|null} -- got %r" % (w,))
        _id_list("retry_stopped", rec["retry_stopped"])
        _id_list("solo", rec["solo"])
        if not _is_int(rec["fanout"], 1) or not _is_int(rec["fetch_calls"]) or not _is_int(rec["reserved_new"]):
            raise JournalError("drain planned fanout/fetch_calls/reserved_new are not non-negative integers")
        byc = rec["admitted_by_class"]
        if (not isinstance(byc, dict) or set(byc) not in (set(DRAIN_CLASSES), set(DRAIN_CLASSES_084))
                or any(not _is_int(v) for v in byc.values())):
            raise JournalError("drain planned admitted_by_class must be {%s: n} (`held` is optional: a missing "
                               "one reads as 0) -- got %r" % (", ".join(DRAIN_CLASSES_084), byc))
        if sum(byc.values()) > rec["capacity"]:
            raise JournalError("drain planned admits %d roles with capacity %d" % (sum(byc.values()), rec["capacity"]))
        ex = rec["excluded_open"]
        if not isinstance(ex, dict) or any(not isinstance(k, str) or not k or not _is_int(v, 1) for k, v in ex.items()):
            raise JournalError("drain planned excluded_open must be {run id: count >= 1} -- got %r" % (ex,))
        for k in ("finished", "left", "elapsed_s", "per_role_s"):
            if rec.get(k) is not None:
                raise JournalError("drain planned carries %s, which belongs to a close" % k)
        if "companies" in rec:
            _check_companies_block(rec["companies"])
        if "matching" in rec:                                # jobsearch 0.94.0 (dev 1062, design 4.1): the lane's own figures
            check_matching_block(rec["matching"], rec)
        return
    # --- closed ---
    for k in DRAIN_PLANNED_FIELDS + ("capacity_reason", "companies", "matching"):
        if k != "admitted" and rec.get(k) is not None:       # `admitted` is a count here, a map in a plan
            raise JournalError("drain closed carries %s, which belongs to a plan" % k)
    if not _is_int(rec.get("admitted")) or not _is_int(rec.get("finished")) or rec["finished"] > rec["admitted"]:
        raise JournalError("drain closed needs integers 0 <= finished <= admitted (got admitted=%r finished=%r)"
                           % (rec.get("admitted"), rec.get("finished")))
    left = rec.get("left")
    if not isinstance(left, dict):
        raise JournalError("drain closed left must be {id: cause} -- got %r" % (left,))
    for i, cause in left.items():
        if not isinstance(i, str) or not i or re.search(r"\s", i):
            raise JournalError("drain closed left has the id %r (a non-empty string without whitespace)" % (i,))
        if cause not in DRAIN_CLOSE_CAUSES:
            raise JournalError("drain closed left[%r]=%r is not a cause a close may record (%s); "
                               "retry-stopped, legacy-backlog and unclassified are derived, never stored"
                               % (i, cause, ", ".join(DRAIN_CLOSE_CAUSES)))
    if rec["finished"] + len(left) != rec["admitted"]:
        raise JournalError("drain closed: admitted=%d but finished=%d + left=%d -- every admitted role "
                           "finished or has a cause" % (rec["admitted"], rec["finished"], len(left)))
    obh = rec.get("on_behalf_of")
    if obh is not None:
        if not isinstance(obh, str) or not obh or obh == rec["run_id"]:
            raise JournalError("drain closed on_behalf_of=%r must name ANOTHER run" % (obh,))
        for k in ("elapsed_s", "per_role_s"):
            if rec.get(k) is not None:
                raise JournalError("drain closed on behalf of %s carries %s: a close written for a dead "
                                   "run measures nothing" % (obh, k))
    else:
        if rec.get("elapsed_s") is not None and not _is_int(rec["elapsed_s"]):
            raise JournalError("drain closed elapsed_s=%r is not a non-negative integer" % (rec["elapsed_s"],))
        prs = rec.get("per_role_s")
        if prs is not None and (isinstance(prs, bool) or not isinstance(prs, (int, float)) or prs < 0):
            raise JournalError("drain closed per_role_s=%r is not a non-negative number" % (prs,))


# jobsearch 0.85.0 (dev #840 / public #181; design-hidden-pane-reads.md sections 9, 10) -- the `readmit` event: roles a
# migration put back into intake because their stop was counted under rules that did not know the cause. One
# event, appended once by `record_readmit` (the ONLY writer), naming the role ids. `lifecycle.Ctx.working()` drops
# every admission planned at or before it for those ids; it reads two events of the same `by` as ONE (the union of
# the ids, at the earliest `at`), so two machines that each ran the migration before syncing cannot re-admit twice.
READMIT_FIELDS = ("event", "at", "by", "cause", "ids")
_READMIT_AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def _check_readmit_row(rec):
    """The shape of a `readmit` event, for the writer and the reader alike. Raises `JournalError`."""
    unknown = sorted(set(rec) - set(READMIT_FIELDS))
    missing = [k for k in READMIT_FIELDS if k not in rec]
    if unknown:
        raise JournalError("readmit has unknown field(s) %s" % ", ".join(unknown))
    if missing:
        raise JournalError("readmit is missing field(s) %s" % ", ".join(missing))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("readmit at=%r is not an ISO date and time" % (at,))
    try:
        datetime.datetime.fromisoformat(at)
    except ValueError:
        raise JournalError("readmit at=%r is not a real date and time" % (at,))
    by = rec["by"]
    if not isinstance(by, str) or not by or re.search(r"\s", by):
        raise JournalError("readmit by=%r is not a non-empty name without whitespace" % (by,))
    if rec["cause"] not in DRAIN_ROLE_CAUSES:
        raise JournalError("readmit cause=%r is not a role-class cause (%s)"
                           % (rec["cause"], ", ".join(DRAIN_ROLE_CAUSES)))
    if not isinstance(rec["ids"], list) or not rec["ids"]:
        raise JournalError("readmit ids=%r must be a non-empty list: a re-admit of nothing is not an event"
                           % (rec["ids"],))
    _id_list("ids", rec["ids"], what="readmit")


MAIL_CLASSES = ("ats-status", "human", "digest", "noise")
MAIL_UNMATCHED_CAP = 200


def _check_mail_status_row(rec):
    if not isinstance(rec.get("run_id"), str) or not rec["run_id"]:
        raise JournalError("mail-status requires run_id")
    mb = rec.get("mailbox")
    if not isinstance(mb, str) or not mb.strip():
        raise JournalError("mail-status mailbox %r is not a non-empty string" % (mb,))
    counts = rec.get("counts")
    if not isinstance(counts, dict) or set(counts) != set(MAIL_CLASSES) \
            or any(not _is_int(v) for v in counts.values()):
        raise JournalError("mail-status counts must be {%s: n >= 0} (every class, no other) -- got %r"
                           % (", ".join(MAIL_CLASSES), counts))
    un = rec.get("unmatched")
    if not isinstance(un, list):
        raise JournalError("mail-status unmatched must be a list -- got %r" % (un,))
    for u in un:
        if (not isinstance(u, dict) or set(u) != {"source", "subject"}
                or not isinstance(u["source"], str) or not u["source"].strip()
                or not isinstance(u["subject"], str)
                or len(u["source"]) > MAIL_UNMATCHED_CAP or len(u["subject"]) > MAIL_UNMATCHED_CAP):
            raise JournalError("mail-status unmatched entries are {source, subject}, each at most %d "
                               "characters, source non-empty -- got %r" % (MAIL_UNMATCHED_CAP, u))
    if len(un) > counts["ats-status"]:
        raise JournalError("mail-status: %d unmatched but only %d ats-status messages -- an unmatched "
                           "message is an ats-status one that matched no application"
                           % (len(un), counts["ats-status"]))


def _check_start_row(rec):
    """dev #836 (N14): the three optional fields a `start` carries. TOLERANT OF ABSENCE (every older start lacks them, and
    a missing field means "not measured"), STRICT ON SHAPE: `machine` a 32-hex id, `dirty_at_start` a list of non-empty
    strings, `utc_offset` `+HH:MM`. A malformed one is refused at write and at read, naming the field, so a hand edit never
    turns into a quiet "nothing was left"."""
    m = rec.get("machine")
    if "machine" in rec and not (isinstance(m, str) and _MACHINE_RE.match(m)):
        raise JournalError("start machine=%r is not a 32-character hex id" % (m,))
    d = rec.get("dirty_at_start")
    if "dirty_at_start" in rec and not (isinstance(d, list) and all(isinstance(x, str) and x for x in d)):
        raise JournalError("start dirty_at_start must be a list of non-empty path strings -- got %r" % (d,))
    o = rec.get("utc_offset")
    if "utc_offset" in rec and not (isinstance(o, str) and _OFFSET_RE.match(o)):
        raise JournalError("start utc_offset=%r is not +HH:MM" % (o,))


SWEPT_COUNT_KEYS = ("examined", "human", "stored", "unlinked", "unverified", "receipt", "alert", "meeting", "other")
SWEPT_BASES = ("imap-window", "connector-bundle")


def check_swept_counts(counts):
    """jobsearch 0.97.0 (design 4.2; dev 1135): the shape of a `swept` row's `counts`: exactly `SWEPT_COUNT_KEYS`, each a non-negative int, plus a `basis`
    of `SWEPT_BASES` (a connector bundle's window is the bundle the model fetched, so its basis says so), and `stored + unlinked + unverified == human`
    (every human message is accounted for, nothing is counted twice). `cold` (dev #1143 (Q4), cold job mail) is OPTIONAL and a SUBSET of `stored`: absent means none was
    stored cold, and a `cold` larger than `stored` is refused, so the invariant above never changes. Raises JournalError naming the first fault."""
    if not isinstance(counts, dict):
        raise JournalError("swept counts=%r is not an object" % (counts,))
    extra, missing = sorted(set(counts) - set(SWEPT_COUNT_KEYS) - {"basis", "linkedin", "cold"}), [k for k in SWEPT_COUNT_KEYS + ("basis",) if k not in counts]
    if extra or missing:
        raise JournalError("swept counts has %s (it is {%s, basis})" % ("; ".join(
            x for x in (extra and "unknown key(s) %s" % ", ".join(extra), missing and "missing key(s) %s" % ", ".join(missing)) if x),
            ", ".join(SWEPT_COUNT_KEYS)))
    bad = [k for k in SWEPT_COUNT_KEYS if not _is_int(counts[k])]
    if bad:
        raise JournalError("swept counts %s must be non-negative integers" % ", ".join(bad))
    if counts["basis"] not in SWEPT_BASES:
        raise JournalError("swept counts basis=%r is not one of %s" % (counts["basis"], ", ".join(SWEPT_BASES)))
    if counts["stored"] + counts["unlinked"] + counts["unverified"] != counts["human"]:
        raise JournalError("swept counts: stored + unlinked + unverified must equal human (%d + %d + %d != %d)"
                           % (counts["stored"], counts["unlinked"], counts["unverified"], counts["human"]))
    if counts["human"] + counts["receipt"] + counts["alert"] + counts["meeting"] + counts["other"] != counts["examined"]:
        raise JournalError("swept counts: the classes must add up to examined")
    if "cold" in counts and not (_is_int(counts["cold"]) and counts["cold"] <= counts["stored"]):       # dev #1143 (Q4): cold job mail is a SUBSET of what was stored
        raise JournalError("swept counts: cold must be a non-negative integer no larger than stored (%r > %d): a cold message is a stored one" % (counts["cold"], counts["stored"]))
    if "linkedin" in counts:
        _check_linkedin_notices(counts["linkedin"])


MESSAGES_SCOPE = "messages"
MESSAGES_REASONS = ("no-text", "linkedin-warning", "signed-out", "tool-error", "no-browser", "off-by-setting")
_NOTICE_ON_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")


def _check_linkedin_notices(notices):
    """B10 (design 3.10): `counts.linkedin`, the LinkedIn notification emails a sweep saw, `[]` when it checked and none arrived: a list of exactly
    `{source, on: "YYYY-MM-DD HH:MM", name: str or null, hint: bool}` (`mailparts/linkedin_notices.linkedin_notice`), one per `source`."""
    if not isinstance(notices, list):
        raise JournalError("swept counts linkedin=%r is not a list" % (notices,))
    for n in notices:
        ok = (isinstance(n, dict) and set(n) == {"source", "on", "name", "hint"} and isinstance(n["source"], str) and n["source"]
              and isinstance(n["on"], str) and _NOTICE_ON_RE.match(n["on"]) and (n["name"] is None or isinstance(n["name"], str))
              and isinstance(n["hint"], bool))
        if not ok:
            raise JournalError("swept counts linkedin entry %r is not {source, on (YYYY-MM-DD HH:MM), name (text or null), hint (true or false)}" % (n,))
    if len({n["source"] for n in notices}) != len(notices):
        raise JournalError("swept counts linkedin names one notification email twice")


def check_messages_pass_row(rec):
    """B10 (design 3.10, 4.2; 13 surfaces 1): a `pass` row of `scope: messages`, the verdict of `linkedin_sweep.py inbox`: `kind: linkedin`, `phase: returned`,
    `threads_new` a non-negative int, `read` a boolean, `reason` one of `MESSAGES_REASONS` exactly when `read` is false (else null), `pane` a pane-line state or
    null, and `ext` (a word, checked against `jd_read.EXTENSION_CODES` by the writer) only with reason `no-browser`, where an unattended run records `unattended-unprobed`. A row that did not
    read names no new thread."""
    if rec.get("kind") != "linkedin" or rec.get("phase") != "returned":
        raise JournalError("pass scope: messages is only for a linkedin pass with phase returned (got kind=%r phase=%r)" % (rec.get("kind"), rec.get("phase")))
    n, read, reason, pane = rec.get("threads_new"), rec.get("read"), rec.get("reason"), rec.get("pane")
    if not _is_int(n):
        raise JournalError("pass scope: messages needs `threads_new`, a non-negative integer -- got %r" % (n,))
    if not isinstance(read, bool):
        raise JournalError("pass scope: messages needs `read`, true or false -- got %r" % (read,))
    if read != (reason is None) or (reason is not None and reason not in MESSAGES_REASONS):
        raise JournalError("pass scope: messages reason must be one of %s exactly when read is false -- got read=%r reason=%r" % (", ".join(MESSAGES_REASONS), read, reason))
    if not read and n:
        raise JournalError("pass scope: messages did not read, so it names no new thread (threads_new=%d)" % n)
    if pane is not None and (pane not in PASS_PANE_STATES or pane == "unreported"):
        raise JournalError("pass scope: messages pane=%r is not a pane-line state or null" % (pane,))
    if "ext" in rec and (reason != "no-browser" or not isinstance(rec["ext"], str) or not rec["ext"]):
        raise JournalError("pass scope: messages `ext` is a word of `jd_read.EXTENSION_CODES` and goes only with reason no-browser -- got reason=%r ext=%r" % (reason, rec["ext"]))


def _check_pass_row(rec):
    """A `pass` row's scope half: `scope: messages` (B10) is `check_messages_pass_row`'s, every other row is `check_search_pass_row`'s."""
    (check_messages_pass_row if rec.get("scope") == MESSAGES_SCOPE else check_search_pass_row)(rec)


def _check_swept_row(rec):
    """A `swept` row's `counts`, when present: every row written before 0.97.0 has none, and a failed sweep (`ok: false`) examined nothing."""
    if "counts" in rec:
        if not rec.get("ok"):
            raise JournalError("a swept row with ok: false carries no counts (it examined nothing)")
        check_swept_counts(rec["counts"])


# the event -> its row check, read by `read()` (a row of one of these events is validated when it is read)
_ROW_CHECKS = {"swept": _check_swept_row, "start": _check_start_row, "drain": _check_drain_row, "mail-status": _check_mail_status_row, "readmit": _check_readmit_row,
               "profile-schema": lambda rec: _check_profile_schema_row(rec),
               "network": lambda rec: _check_network_row(rec),
               "recruiter-batch": lambda rec: _check_recruiter_batch_row(rec),
               "play-chosen": lambda rec: _check_play_chosen_row(rec),
               "play-draft": lambda rec: _check_play_draft_row(rec),
               "linkedin-accepted": lambda rec: check_linkedin_accepted_row(rec),
               "companies-raised": lambda rec: _check_companies_raised_row(rec),
               # jobsearch 0.94.0 (dev 1065, 1055; design 8.1, 19.6): a `pass` row's `scope: search` half and a `roles` event's new optional
               # fields are checked when present (a row without them is every row written before 0.94.0), and the three LinkedIn search events.
               "pass": _check_pass_row, "roles": lambda rec: (check_roles_new_fields(rec), connector_reason.check(rec)), "linkedin-search-skip": check_skip_row,
               "linkedin-warning": check_warning_row, "linkedin-search-on": check_search_on_row,
               "linkedin-search-page": check_search_page_row}


def _check_profile_schema_row(rec):
    """dev #834 -- the shape of a `profile-schema` (pin) event, for the writer and the reader alike: exactly
    `{event, at, min_engine, by}`, `min_engine` an `X.Y.Z` string, `by` a name without whitespace."""
    unknown = sorted(set(rec) - set(PIN_FIELDS))
    missing = [k for k in PIN_FIELDS if k not in rec]
    if unknown:
        raise JournalError("profile-schema has unknown field(s) %s" % ", ".join(unknown))
    if missing:
        raise JournalError("profile-schema is missing field(s) %s" % ", ".join(missing))
    if _pin_ver(rec["min_engine"]) is None:
        raise JournalError("profile-schema min_engine=%r is not X.Y.Z" % (rec["min_engine"],))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("profile-schema at=%r is not an ISO date and time" % (at,))
    by = rec["by"]
    if not isinstance(by, str) or not by or re.search(r"\s", by):
        raise JournalError("profile-schema by=%r is not a non-empty name without whitespace" % (by,))


NETWORK_FIELDS = ("event", "at", "run_id", "week", "budget", "open_drafts", "sent_this_week", "planned")
_ISO_WEEK_RE = re.compile(r"^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$")


def _check_network_row(rec):
    """dev #834 -- the shape of a `network` event (one per run that worked the network block; 0.97.0 writes none and keeps reading the ones
    an earlier engine wrote, so an old journal validates unchanged): exactly
    `{event, at, run_id, week, budget, open_drafts, sent_this_week, planned}`, the four counts ints >= 0, `week`
    an ISO week `YYYY-Www`. The funnel's weeks-at-budget reads these, so a week counts only when the block ran in
    it, against the budget recorded that week."""
    unknown = sorted(set(rec) - set(NETWORK_FIELDS))
    missing = [k for k in NETWORK_FIELDS if k not in rec]
    if unknown:
        raise JournalError("network has unknown field(s) %s" % ", ".join(unknown))
    if missing:
        raise JournalError("network is missing field(s) %s" % ", ".join(missing))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("network at=%r is not an ISO date and time" % (at,))
    if not isinstance(rec["run_id"], str) or not rec["run_id"].strip():
        raise JournalError("network run_id=%r is not a non-empty string" % (rec["run_id"],))
    if not isinstance(rec["week"], str) or not _ISO_WEEK_RE.match(rec["week"]):
        raise JournalError("network week=%r is not an ISO week YYYY-Www" % (rec["week"],))
    for k in ("budget", "open_drafts", "sent_this_week", "planned"):
        if not _is_int(rec[k]):
            raise JournalError("network %s=%r is not an int >= 0" % (k, rec[k]))


RECRUITER_BATCH_FIELDS = ("event", "at", "month", "week", "gap_weeks", "drafted", "never_contacted", "late")
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _check_recruiter_batch_row(rec):
    """jobsearch 0.97.0 (dev 1133 c; design-jobsearch-0.97.0.md 4.2) -- the shape of a `recruiter-batch` event, for the writer and the
    reader alike: exactly `{event, at, month, week, gap_weeks, drafted, never_contacted, late}`; `month` is `YYYY-MM`, `week` 1..4,
    `gap_weeks` 1..8, `drafted` and `never_contacted` lists of non-empty channel ids (`never_contacted` holds the ones with no recorded
    contact at all, and each is also in `drafted`), `late` a bool: the batch ran outside its week (`cadence.py recruiter-batch --now`)."""
    unknown = sorted(set(rec) - set(RECRUITER_BATCH_FIELDS))
    missing = [k for k in RECRUITER_BATCH_FIELDS if k not in rec]
    if unknown:
        raise JournalError("recruiter-batch has unknown field(s) %s" % ", ".join(unknown))
    if missing:
        raise JournalError("recruiter-batch is missing field(s) %s" % ", ".join(missing))
    if rec["event"] != "recruiter-batch":       # the reader dispatches on `event`; the writer does not, so this is the writer's guard (dev 1133 B7fix)
        raise JournalError("recruiter-batch event=%r is not recruiter-batch" % (rec["event"],))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("recruiter-batch at=%r is not an ISO date and time" % (at,))
    if not isinstance(rec["month"], str) or not _MONTH_RE.match(rec["month"]):
        raise JournalError("recruiter-batch month=%r is not YYYY-MM" % (rec["month"],))
    if not _is_int(rec["week"], 1, 4):
        raise JournalError("recruiter-batch week=%r is not a whole number 1-4" % (rec["week"],))
    if not _is_int(rec["gap_weeks"], 1, 8):
        raise JournalError("recruiter-batch gap_weeks=%r is not a whole number 1-8" % (rec["gap_weeks"],))
    for k in ("drafted", "never_contacted"):
        v = rec[k]
        if not isinstance(v, list) or not all(isinstance(i, str) and i.strip() for i in v) or len(set(v)) != len(v):
            raise JournalError("recruiter-batch %s=%r is not a list of distinct non-empty channel ids" % (k, v))
    if not set(rec["never_contacted"]) <= set(rec["drafted"]):
        raise JournalError("recruiter-batch never_contacted names a channel that was not drafted")
    if not isinstance(rec["late"], bool):
        raise JournalError("recruiter-batch late=%r is not true or false" % (rec["late"],))


def check_recruiter_batch_once(recs, rec):
    """THE once-a-month rule (the only one; dev 1133 B7fix): ONE `recruiter-batch` event per month, called by the one writer
    (`recording/recruiter_event.record`) with the journal's own strict read. A second for the month of `rec` is refused (the event is what
    makes the batch once a month, whatever the message cadence)."""
    for r in recs:
        if r.get("event") == "recruiter-batch" and r.get("month") == rec.get("month"):
            raise JournalError("a recruiter-batch event for %s already exists (at %s): the batch runs once a month"
                               % (rec.get("month"), r.get("at")))


PLAY_CHOSEN_FIELDS = ("event", "at", "opp_id", "plan_id", "play_id", "rule", "by", "person_id")
# The closed rule vocabulary of a choice (design-jobsearch-0.97.0.md 15.10.1, 15.10.5 S5): the eight rows of `pursuits/choose_play.CHOICE_TABLE`, and `said`, the person's word in chat.
CHOICE_RULES = ("contract", "referral", "insider", "known-at-company", "recruiter-first", "recruiter", "side-contact", "default", "said")


def _check_play_chosen_row(rec):
    """jobsearch 0.97.0 (design-jobsearch-0.97.0.md 15.10.5 S5; dev 1143) -- the shape of a `play-chosen` event, for the writer and the reader alike: exactly
    `{event, at, opp_id, plan_id, play_id, rule, by, person_id}`. `play_id` is a pattern id or `manual` (a non-empty id); `rule` is one of `CHOICE_RULES`; `by` is
    `engine` or `person`, and `person` exactly when `rule` is `said`; `person_id` is a non-empty id (the person the rule's fact names) or null."""
    unknown = sorted(set(rec) - set(PLAY_CHOSEN_FIELDS))
    missing = [k for k in PLAY_CHOSEN_FIELDS if k not in rec]
    if unknown:
        raise JournalError("play-chosen has unknown field(s) %s" % ", ".join(unknown))
    if missing:
        raise JournalError("play-chosen is missing field(s) %s" % ", ".join(missing))
    if rec["event"] != "play-chosen":
        raise JournalError("play-chosen event=%r is not play-chosen" % (rec["event"],))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("play-chosen at=%r is not an ISO date and time" % (at,))
    for k in ("opp_id", "plan_id", "play_id"):
        if not isinstance(rec[k], str) or not rec[k].strip() or re.search(r"\s", rec[k]):
            raise JournalError("play-chosen %s=%r is not a non-empty id" % (k, rec[k]))
    if rec["rule"] not in CHOICE_RULES:
        raise JournalError("play-chosen rule=%r is not one of %s" % (rec["rule"], ", ".join(CHOICE_RULES)))
    if rec["by"] not in ("engine", "person"):
        raise JournalError("play-chosen by=%r is not engine or person" % (rec["by"],))
    if (rec["by"] == "person") != (rec["rule"] == "said"):
        raise JournalError("play-chosen by=%r with rule=%r: by is person exactly when the rule is said" % (rec["by"], rec["rule"]))
    pid = rec["person_id"]
    if pid is not None and (not isinstance(pid, str) or not pid.strip() or re.search(r"\s", pid)):
        raise JournalError("play-chosen person_id=%r is not a non-empty id or null" % (pid,))


def check_play_chosen_once(recs, rec):
    """THE once rule (design 15.10.1 step 3, S5): one `play-chosen` event per `(opp_id, plan_id, date of at)`, called by the one writer with the journal's own strict
    read. A second one for the same role, plan and day is refused, so a re-run that finds the role already on its plan writes nothing twice."""
    for r in recs:
        if (r.get("event") == "play-chosen" and r.get("opp_id") == rec.get("opp_id") and r.get("plan_id") == rec.get("plan_id")
                and str(r.get("at"))[:10] == str(rec.get("at"))[:10]):
            raise JournalError("a play-chosen event for %s on %s already exists (at %s)" % (rec.get("opp_id"), rec.get("plan_id"), r.get("at")))


PLAY_DRAFT_FIELDS = ("event", "at", "opp_id", "plan_id", "play_id", "step", "person_id", "trigger", "trigger_on")
# The closed vocabularies of a `play-draft` event (design-jobsearch-0.97.0.md 15.2, 15.7, 15.11.8 S6; mirrored by `reach/play_draft.EVENT_KINDS` and `ENDED`, which a test holds equal):
# what happened on the role (`trigger`), and, when nothing is to be drafted, the state the person was told (`step`).
PLAY_DRAFT_TRIGGERS = ("pursue", "sent", "reply", "declined", "applied", "found", "none-found", "clock", "replanned", "alternative", "asked")
PLAY_DRAFT_ENDED = ("answered", "answer-unclear", "role-not-open", "ended-declined", "ended-silent", "no-alternative", "plan-exhausted")   # plan-exhausted: dev 1165
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _check_play_draft_row(rec):
    """jobsearch 0.97.0 (design-jobsearch-0.97.0.md 15.7, 15.11.8 S6; dev 1143) -- the shape of a `play-draft` event, for the writer and the reader alike: exactly
    `{event, at, opp_id, plan_id, play_id, step, person_id, trigger, trigger_on}` and an optional `trigger_person`, every id a non-empty string without whitespace. `step` is a step id, or one of
    `PLAY_DRAFT_ENDED` (the told-mark of a state with nothing to draft); `trigger` is one of `PLAY_DRAFT_TRIGGERS`; `trigger_on` is `YYYY-MM-DD`, on or before the day of `at`."""
    unknown = sorted(set(rec) - set(PLAY_DRAFT_FIELDS) - {"trigger_person"})    # trigger_person: OPTIONAL, the person whose event drafted it (review 3 item 11)
    missing = [k for k in PLAY_DRAFT_FIELDS if k not in rec]
    if unknown:
        raise JournalError("play-draft has unknown field(s) %s" % ", ".join(unknown))
    if "trigger_person" in rec and (not isinstance(rec["trigger_person"], str) or not rec["trigger_person"].strip() or re.search(r"\s", rec["trigger_person"])):
        raise JournalError("play-draft trigger_person=%r is not a non-empty id" % (rec["trigger_person"],))
    if missing:
        raise JournalError("play-draft is missing field(s) %s" % ", ".join(missing))
    if rec["event"] != "play-draft":
        raise JournalError("play-draft event=%r is not play-draft" % (rec["event"],))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("play-draft at=%r is not an ISO date and time" % (at,))
    for k in ("opp_id", "plan_id", "play_id", "step", "person_id"):
        if not isinstance(rec[k], str) or not rec[k].strip() or re.search(r"\s", rec[k]):
            raise JournalError("play-draft %s=%r is not a non-empty id" % (k, rec[k]))
    if rec["trigger"] not in PLAY_DRAFT_TRIGGERS:
        raise JournalError("play-draft trigger=%r is not one of %s" % (rec["trigger"], ", ".join(PLAY_DRAFT_TRIGGERS)))
    on = rec["trigger_on"]
    if not isinstance(on, str) or not _DAY_RE.match(on):
        raise JournalError("play-draft trigger_on=%r is not YYYY-MM-DD" % (on,))
    try:
        datetime.date.fromisoformat(on)
    except ValueError:
        raise JournalError("play-draft trigger_on=%r is not a calendar date" % (on,))
    if on > at[:10]:
        raise JournalError("play-draft trigger_on=%s is after the day it was drafted (%s)" % (on, at[:10]))


def check_play_draft_once(recs, rec):
    """THE once rule (design 15.7): one `play-draft` event per `(opp_id, step, trigger, trigger_on)`, called by the one writer with the journal's own strict read. A second one
    is refused, so a re-run of `play_drafts.py --record` writes nothing twice."""
    key = tuple(rec.get(k) for k in ("opp_id", "step", "trigger", "trigger_on"))
    for r in recs:
        if r.get("event") == "play-draft" and tuple(r.get(k) for k in ("opp_id", "step", "trigger", "trigger_on")) == key:
            raise JournalError("a play-draft event for %s %s (%s %s) already exists (at %s)" % (key + (r.get("at"),)))


LINKEDIN_ACCEPTED_FIELDS = ("event", "at", "run_id", "person_id", "touch_id", "on")   # touch_id: the invitation it answers (review 3 item 3)


def check_linkedin_accepted_row(rec):
    """jobsearch 0.97.0 (owner ruling 2026-12-08, dev #1143) -- the shape of a `linkedin-accepted` event, for the writer and the reader alike: exactly `{event, at, run_id, person_id, touch_id, on}`.
    The reply sweep saw the person accept the candidate's LinkedIn connection (`linkedin_sweep.py record`'s `ACCEPTED` line); `on` is the day it was seen accepted (`YYYY-MM-DD`, on or before
    the day of `at`). It is an answer to the candidate's message, so it stops the alternative path (`reach/play_draft.answered`)."""
    unknown = sorted(set(rec) - set(LINKEDIN_ACCEPTED_FIELDS))
    missing = [k for k in LINKEDIN_ACCEPTED_FIELDS if k not in rec]
    if unknown or missing:
        raise JournalError("linkedin-accepted has unknown field(s) %s, missing field(s) %s" % (", ".join(unknown) or "none", ", ".join(missing) or "none"))
    if rec["event"] != "linkedin-accepted":
        raise JournalError("linkedin-accepted event=%r is not linkedin-accepted" % (rec["event"],))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("linkedin-accepted at=%r is not an ISO date and time" % (at,))
    for k in ("run_id", "person_id", "touch_id"):
        if not isinstance(rec[k], str) or not rec[k].strip() or re.search(r"\s", rec[k]):
            raise JournalError("linkedin-accepted %s=%r is not a non-empty id" % (k, rec[k]))
    on = rec["on"]
    if not isinstance(on, str) or not _DAY_RE.match(on) or on > at[:10]:
        raise JournalError("linkedin-accepted on=%r is not YYYY-MM-DD on or before the day it was recorded" % (on,))


COMPANIES_RAISED_FIELDS = ("event", "at", "run_id", "setting", "raised", "waiting")
# jobsearch 0.92.0 (dev #950, docs/design-decision-surface.md §C.3): `held` is OPTIONAL, `{"undecided", "watching", "passed": n}`
# (exactly those three keys, each an int >= 0), the roles held for a company decision when the step ran (opportunities only).
# Its writer writes it only on a profile pinned at 0.92.0, so an engine that refuses an unknown field never meets it.
COMPANIES_RAISED_OPTIONAL = ("held",)
HELD_KEYS = ("undecided", "watching", "passed")


def _check_companies_raised_row(rec):
    """dev #834 (design-network-first.md 3.3) -- the shape of a `companies-raised` event, for the writer and the reader alike:
    exactly `{event, at, run_id, setting, raised, waiting}`, plus the optional `held` (0.92.0, above). No run writes one since 0.97.0 (dev 1142: no company approval); the journal is
    append-only, so the shape stays and an old row still reads. `setting` is `search.companies_raised_per_run` (0.93.0, dev #1021; before, `search.company_intake_per_run`) as it read when the  # retired-terms: ok: the shape of rows already in a journal
    step ran (int 1..100); `raised` the company ids newly raised this run (distinct, non-empty, whitespace-free, at most
    `setting`); `waiting` the qualifying companies still unraised (int >= 0). It is written EVEN WHEN `raised` is empty, so
    "the step ran and raised nothing" differs from "the step never ran"."""
    unknown = sorted(set(rec) - set(COMPANIES_RAISED_FIELDS) - set(COMPANIES_RAISED_OPTIONAL))
    missing = [k for k in COMPANIES_RAISED_FIELDS if k not in rec]
    if unknown:
        raise JournalError("companies-raised has unknown field(s) %s" % ", ".join(unknown))
    if missing:
        raise JournalError("companies-raised is missing field(s) %s" % ", ".join(missing))
    at = rec["at"]
    if not isinstance(at, str) or not _READMIT_AT_RE.match(at):
        raise JournalError("companies-raised at=%r is not an ISO date and time" % (at,))
    if not isinstance(rec["run_id"], str) or not rec["run_id"].strip():
        raise JournalError("companies-raised run_id=%r is not a non-empty string" % (rec["run_id"],))
    if not _is_int(rec["setting"], 1, 100):
        raise JournalError("companies-raised setting=%r is not 1..100" % (rec["setting"],))
    _id_list("raised", rec["raised"], what="companies-raised")
    if len(rec["raised"]) > rec["setting"]:
        raise JournalError("companies-raised raised %d companies with a setting of %d: a run never raises more than "
                           "the setting" % (len(rec["raised"]), rec["setting"]))
    if not _is_int(rec["waiting"]):
        raise JournalError("companies-raised waiting=%r is not an int >= 0" % (rec["waiting"],))
    if "held" in rec:
        held = rec["held"]
        if not isinstance(held, dict) or sorted(held) != sorted(HELD_KEYS) or not all(_is_int(held[k]) for k in HELD_KEYS):
            raise JournalError("companies-raised held=%r is not {undecided, watching, passed} of ints >= 0" % (held,))
