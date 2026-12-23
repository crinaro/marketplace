"""sibling_asks: `pipeline_index.py --siblings`, the sweep that turns possible-sibling pairs into questions (jobsearch 0.97.0, dev 1136; design 3.9).

    pipeline_index.py --siblings               print the pairs, in words (nothing is written)
    pipeline_index.py --siblings --file-asks   write ONE `asks.jsonl` row of kind `sibling` for each pair that has none, through `record.py create`

The pairs are `capture_identity.siblings.pairs`; the row is `reach.asks.sibling_row`. Filing goes through `record.py` (the one locked, validated, rolled-back
writer of a store) and is idempotent: the ask id is the SORTED pair, so a pair already asked, open or answered, is never filed twice. Nothing here folds a role:
that is the person's word, carried out by `record.py link-sibling <a> --into <b>`, the one writer of `duplicate_of`.

REPOST reads the earlier row's STORED status (`expired`: the posting vanished before any decision). The lifecycle's own `gone` and `removed` stages need
`your_move`, an entry point this module may not import, so a posting that closed without the status moving is not found here: said in the design note, not
guessed at.

Python 3.9+, standard library only."""

import datetime
import json
import os
import subprocess
import sys

from capture_identity import siblings
from reach import asks as _asks

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find(opps, companies_rows, asks, applications, channels=()):
    """The pairs to ask about (`siblings.pairs`), with each company's kind read from what is stored (`siblings.with_kinds`)."""
    return siblings.pairs(opps, siblings.with_kinds(companies_rows, channels), asks, applications)


def describe(pair, by_id):
    """One plain line for a pair: the two titles and why they were paired. Ids stay in the row, not in the words."""
    a, b = by_id[pair["a"]], by_id[pair["b"]]
    return "POSSIBLE SIBLING (%s): %r may be the same role as %r" % (pair["shape"], a.get("title"), b.get("title"))


def _file(root, row):
    env = dict(os.environ, CLAUDESEARCH_ROOT=root, CLAUDESEARCH_DATA_DIR=os.path.join(root, "data"))
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "record.py"), "create", row["id"], json.dumps(row), "--file", "asks"],
                       capture_output=True, text=True, timeout=180, env=env, cwd=root, encoding="utf-8")
    return r.returncode, " ".join(((r.stdout or "") + " " + (r.stderr or "")).split())


def run(root, opps, companies_rows, asks, applications, channels, file_asks, out=print, today=None):
    """Print the pairs; with `file_asks`, write the asks. Returns 0, or 1 when a filing was refused (said, with record.py's own words)."""
    today = today or datetime.date.today().isoformat()
    found = find(opps, companies_rows, asks, applications, channels)
    by_id = {o.get("id"): o for o in opps if isinstance(o, dict)}
    for pair in found:
        out(describe(pair, by_id))
    if not found:
        out("SIBLINGS none: no pair of roles needs the question")
    if not file_asks:
        return 0
    bad = 0
    for pair in found:
        rc, text = _file(root, _asks.sibling_row(pair, by_id[pair["a"]], by_id[pair["b"]], today))
        if rc:
            bad += 1
            out("⛔ the question about %r was NOT filed (%s)" % (by_id[pair["a"]].get("title"), text[:200]))
    out("SIBLINGS %d pair(s), %d question(s) filed" % (len(found), len(found) - bad))
    return 1 if bad else 0
