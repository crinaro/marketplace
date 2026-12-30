"""not_a_repeat: the person's "these are two different roles" (jobsearch 0.106.0, public 361, criterion S2).

    record.py unlink-sibling <row-id> --to <other-id>        (no --url)

`capture_identity.repeats` flags a new role that looks like one already decided on. When the person says it is another role, this writes the other row's id
into the row's `distinct_from`, the field every matcher already reads as "never the same" (`pipeline_index.siblings`, `siblings.pairs`, `repeats.find`), so
the role is an ordinary one again at the next read. Neither row's decision changes. With `--url` the verb is the older one: a listing split off a folded row.

Capability module of record.py (`generic.unlink_sibling_mutation` calls it). Python 3.9+, standard library only."""

from recording.common import Mutation
from recording.store_files import find


def refusal(rid, other, rec, rows):
    """Why the pair cannot be recorded as different, or None."""
    target = find(rows, other)
    if other == rid:
        return "a row cannot be told apart from itself"
    if target is None:
        return "no opportunity with id %r (--to)" % other
    if rec.get("duplicate_of") == other or target.get("duplicate_of") == rid:
        return ("%r and %r are folded into one role. Split the listing off with --url <its source_url> on the row that kept it" % (rid, other))
    if other in (rec.get("distinct_from") or []) or rid in (target.get("distinct_from") or []):
        return "%r and %r are already recorded as different roles" % (rid, other)
    return None


def mutation(args, rows, rec):
    """The Mutation that adds `--to` to the row's `distinct_from`, or 1 after printing the refusal."""
    why = refusal(args.rid, args.to_token, rec, rows)
    if why:
        print("⛔ REFUSED — %s." % why)
        return 1

    def apply(r):
        r["distinct_from"] = list(r.get("distinct_from") or []) + [args.to_token]
    return Mutation("unlink-sibling: %s is not a repeat of %s (distinct_from; no decision changes)" % (args.rid, args.to_token), apply)
