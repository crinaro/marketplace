"""The page's caps (jobsearch 0.97.0, dev 1139; design §3.6): the TWO sections' row caps.

The caps are CONSTANTS here, never config keys. They are numbers fixed by the design, so the page-budget test takes them as
INPUTS and never derives them from the fixture it runs on:

    OPPORTUNITIES_CAP          10   rows of the Opportunities section, then one counted "+K more" line (a REMAINDER)
    MESSAGES_CAP               12   rows of the Messages section (the 10 replies one dispatch can stage, plus two letters), then "+K more"
    RECRUITER_BATCH_NAMES_CAP   8   names under the recruiter-batch heading, then "+K more"

THE CONTRACT a capped list is built with:

    cut(rows, cap) -> (shown, rest)

- `rows` is the list in its OWNER's order. `cut` never re-sorts it: both outputs keep that order.
- `shown`: the first `cap` rows. `rest`: everything after, which the caller counts ("+ N more that are not on this page",
  `data-more="<list>:<N>"`) and places in the ledger's remainder (`Ledger.cover_set`).
- Every row is in exactly one of the two; `shown + rest` is the input.
Pure: no I/O, no clock, no import beyond the standard library."""

OPPORTUNITIES_CAP = 10
MESSAGES_CAP = 12
RECRUITER_BATCH_NAMES_CAP = 8


def cut(rows, cap):
    """`(shown, rest)`: the list cut at `cap` rows (the module docstring is the contract)."""
    rows = list(rows)
    return rows[:int(cap)], rows[int(cap):]
