"""skipped: the lines of a draft or an ask that are not the profile's own claim (dev #1246 / public #354).

A blockquoted line (`>`) is a message body: it is what a recipient reads, and no config key can be cited inside it.
A `## ` entry of drafts.md whose `**Status:**` says it is over (`_entry_status.is_closed`) is history. Each such
line is blanked, not removed, so line numbers and paragraph breaks stay as they were. Capability module of
`check_prose_drift.py`. Python 3.9+, standard library only."""

from _entry_status import is_closed


def _quoted(line):
    return line.lstrip().startswith(">")


def quoted_blanked(lines):
    """`lines` with every blockquoted line blank."""
    return ["" if _quoted(line) else line for line in lines]


def drafts_blanked(lines):
    """drafts.md's `lines` with every blockquoted line, and every closed `## ` entry, blank."""
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    out = quoted_blanked(lines)
    for first, after in zip(starts, starts[1:] + [len(lines)]):
        if is_closed("\n".join(lines[first:after])):
            out[first:after] = [""] * (after - first)
    return out
