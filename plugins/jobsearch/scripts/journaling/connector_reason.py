"""connector_reason: why the browser fallback ran, kept on the `roles` row that records it (jobsearch 0.97.0, dev 1125; design 3.12, 4.2; criterion IX1).

Indeed has a connector AND a browser access (OD-1). When the connector cannot be used, the board step prints `FALLBACK browser · connector NOT CHECKED
reason=<code>` and the browser sweeps the board; the row that sweep writes names the board as REACHED, so neither `channels_not_attempted` nor
`channels_unreachable` holds the code (the red reproduction of dev 1125 shows `{}` and `{}`). `connector_reason` ADDS one value to that row:

    connector_reason   one of `pins.CONNECTOR_REASONS` (the closed vocabulary 0.96.0 already writes for connector boards), on a `board` row that
                       reached at least one channel by the browser. It neither replaces nor mirrors the two maps, which keep their meaning.
                       ABSENT when the connector ran, and on every row written before 0.97.0 (which therefore validate unchanged).

`check(rec)` is the reader's and the writer's check (`role_runs.record_roles` first requires the 0.97.0 pin: an older engine cannot read the field), and
`searching/connector_fallback.py` carries the code from the preflight, which knows it, to `deferred.py --add-roles`, which writes the row. The reader of a
stored reason is `role_runs.connector_reason_of`.

A module of its own so `role_runs.py` stays within its budget and `row_shapes.py` can check the field without importing `pins` (which imports it).
Python 3.9+, standard library only."""

from journaling.tables import JournalError

FIELD = "connector_reason"
# The closed vocabulary of a connector board's reason, written since 0.96.0 under `channels_not_attempted` and `channels_unreachable` (`journaling/tables.py`
# REASONS holds every word). Defined HERE, beside the check, so `row_shapes` can read it without importing `pins`, which imports `row_shapes`; `pins` re-exports
# it as `pins.CONNECTOR_REASONS` for the writers that already read it by that name.
CODES = frozenset({"connector-absent", "connector-elsewhere", "connector-ambiguous", "connector-unreachable", "grant-needed"})


def check(rec):
    """The optional `connector_reason` of a `roles` row, checked when present: a `CODES` word, on the `board` surface, beside a non-empty
    `channels_reached_ids` (a reason says why the browser reached a board, so a row that reached none has nothing to explain). A row without it is untouched."""
    if FIELD not in rec:
        return
    value = rec[FIELD]
    if not isinstance(value, str) or value not in CODES:
        raise JournalError("roles %s=%r is not one of %s" % (FIELD, value, ", ".join(sorted(CODES))))
    if rec.get("surface") != "board":
        raise JournalError("roles %s is for surface 'board' only (got surface=%r)" % (FIELD, rec.get("surface")))
    if not rec.get("channels_reached_ids"):
        raise JournalError("roles %s=%r needs channels_reached_ids: it says why the browser reached a board, and this row reached none" % (FIELD, value))
