"""store_rows: read one store of a profile as a list of rows (jobsearch 0.97.0, dev 1133 a, B6fix; the body is `trigger.load_jsonl`, moved here unedited).

`load_jsonl(root, name)` is `<root>/data/<name>` read line by line: a blank line is skipped, a line that is not JSON is skipped, a store that
cannot be opened is `[]`. It lives in a package so that `conversations.py` and `trigger.py` share ONE reader without `conversations.py` importing
`trigger.py` for it: that one import put `conversations.py` in the 39-file import cycle the segmentation gate ratchets (G6) the moment the
messages-from-people reader called `conversations.report`. Python 3.9+, standard library only."""

import json
import os


def load_jsonl(root, name):
    rows = []
    try:
        with open(os.path.join(root, "data", name), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return rows
