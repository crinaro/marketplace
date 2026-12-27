#!/usr/bin/env python3
"""voice_check.py: does what jobsearch drafted read like a professional writing to a peer? (jobsearch 0.104.0; dev 1260)

    voice_check.py [<brief id>] [--json]                 check every pending entry of outreach/drafts.md, or the one citing that brief
    voice_check.py --summary                             the run summary's one line: how many waiting drafts have a finding that stops them
    voice_check.py --use-as-written <ref> --attended     the candidate said to use this text as it is; ONLY on their word, in a session they are in

A FAIL is what a script can judge: punctuation, stock phrases, refused words, length. A note needs a reader. `outbox.py stage` refuses an email with a
FAIL; a LinkedIn draft is sent by hand, so nothing refuses it, and the dashboard shows its findings. Letters are checked by `letter_out.py --check`, with
the same lists. `<ref>` is a draft's brief id, or part of one pending letter's heading in applying/cover_letters.md.

"Use as written" records a hash of the exact text: any later edit is checked again. It is refused without `--attended`, and in a session the platform calls
unattended.

Exit 0: nothing stops a draft. 1: a FAIL, a setting that cannot be read, or a refusal. 2: usage. The lists, the limits and what turns a rule off:
`profile.py --writing`. Python 3.9+, standard library only."""

import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.path.realpath(__file__)))
sys.path.insert(0, HERE)
from _root import profile_root                                    # noqa: E402
import _tree                                                      # noqa: E402
from _entry_status import is_closed                               # noqa: E402
from letters import stop_asks as _asks                            # noqa: E402
from migrations import stamp as _stamp                            # noqa: E402
from voice import enforce as E                                    # noqa: E402

UNREADABLE = "NOT CHECKED: %s"
EXCUSED = {E.AS_WRITTEN: "used as written, on the candidate's word", E.WAITING: "already waiting before 0.104.0, so its findings are notes",
           E.PENDING: "the profile is not on 0.104.0 yet, so its findings are notes", E.SKEW: "an older engine may have drafted this, so its findings are notes"}


def load(root):
    with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
        config = json.load(fh)
    return E.load(root, config, E.engine_skew(root, HERE), _stamp.read_stamp(root))


def report(state, rows):
    """The text form: every draft with something to say, then the count."""
    out = ["  PROBLEM  %s" % p for p in state.rules["problems"]]
    for r in rows:
        if r["not_checked"]:
            out.append("  %s  %s" % (r["not_checked"], r["title"]))
        for level, found in (("FAIL", r["fails"]), ("note", r["notes"])):
            if found:
                out += ["  %s  %s" % (level, r["title"])] + ["        %s" % f for f in found]
        if r["excuse"] and (r["fails"] or r["notes"]):
            out.append("        (%s)" % EXCUSED[r["excuse"]])
    stopped = sum(1 for r in rows if r["fails"])
    return ["DRAFT WORDING: %d pending checked, %d with a FAIL" % (len(rows), stopped)] + out


def summary(state, rows):
    """The run summary's line, or none when nothing stops a draft."""
    if state.rules["problems"]:
        return ["The writing rules could not all be read: %s" % "; ".join(state.rules["problems"])]
    stopped = sum(1 for r in rows if r["fails"])
    if not stopped:
        return []
    return ["%d of %d waiting draft%s need%s a wording fix before going out; the page marks each one."
            % (stopped, len(rows), "" if len(rows) == 1 else "s", "s" if stopped == 1 else "")]


def find(root, ref):
    """(title, raw) of the one draft citing `ref`, or the one pending letter whose heading holds it; `SystemExit` naming why otherwise."""
    drafts = [(t, raw) for t, raw in E.entries(E.drafts_text(root)) if E.is_pending(t, raw)]
    hits = [(t, raw) for t, raw in drafts if E.brief_of(raw) == ref]
    if not hits:
        path = _tree.path(root, "cover_letters")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                hits = [(t, raw) for t, raw in E.entries(fh.read()) if ref.lower() in t.lower() and not is_closed(raw)]
    if len(hits) != 1:
        raise SystemExit("REFUSED: %s pending draft or letter answers to %r. Nothing was recorded." % ("no" if not hits else "more than one", ref))
    return hits[0]


def use_as_written(root, ref, attended):
    if not attended or E.unattended():
        print("REFUSED: \"use as written\" is the candidate's own word, given in a session they are in (--attended). An unattended run never records it.")
        return 1
    title, raw = find(root, ref)
    sha = E.text_sha(raw)
    if any(r.get("note") == E.NOTE_PREFIX + sha and r.get("resolution") == E.ANSWER for r in _asks.rows(root)):
        print("Already recorded: \"%s\" goes out as written." % title)
        return 0
    why = E.record_yes(title, sha, datetime.date.today().isoformat(), lambda row: _asks.create_row(root, HERE, row))
    print(why or "Recorded: \"%s\" goes out as written. An edit to its text ends this." % title)
    return 1 if why else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("brief", nargs="?", help="the brief id of one draft (default: every pending draft)")
    ap.add_argument("--json", action="store_true", help="one JSON object: problems, drafts")
    ap.add_argument("--summary", action="store_true", help="the run summary's one line; always exit 0")
    ap.add_argument("--use-as-written", dest="as_written", metavar="REF", help="record the candidate's yes for one exact text")
    ap.add_argument("--attended", action="store_true", help="--use-as-written: the candidate is here and said so (never inferred)")
    args = ap.parse_args(argv)
    root = profile_root()
    if args.as_written:
        return use_as_written(root, args.as_written, args.attended)
    try:
        state = load(root)
        rows = E.check_drafts(state, E.drafts_text(root))
    except (OSError, ValueError) as exc:
        why = UNREADABLE % ("%s: %s" % (type(exc).__name__, str(exc)[:160]))
        print(json.dumps({"not_checked": why}) if args.json else "Draft wording %s" % why)
        return 0 if args.summary else 1
    if args.summary:
        print("".join(line + "\n" for line in summary(state, rows)), end="")
        return 0
    if args.brief:
        rows = [r for r in rows if r["brief"] == args.brief]
        if not rows:
            print("No pending draft cites %s." % args.brief)
            return 1
    print(json.dumps({"problems": state.rules["problems"], "drafts": rows}, ensure_ascii=False) if args.json else "\n".join(report(state, rows)))
    return 1 if state.rules["problems"] or any(r["fails"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
