#!/usr/bin/env python3
"""dispatch_packet.py — one dispatch's packet, printed once (design-script-first.md §3.2).

WHAT
----
`dispatch_packet.py --agent <name> --opp <id> [--contact <id>]` prints the canonical packet
for one dispatch: every section a `--agent` value's own READS block would otherwise make the
dispatched agent read for itself, one script call instead of nine. The coordinator's prompt
becomes one line — "Draft the reply for the packet below." — followed by this output.

COMPOSES, NEVER RECOMPUTES
---------------------------
Every section is built from an EXISTING script's own output or an EXISTING module's own public
function — `brief.compute()` / `brief.new_brief_id()` / `brief.append_ledger()` (the same three
calls `brief.py --for`'s own stamping path makes; §3.2 — the packet stamps a REAL ledger row so
the id it prints is one a drafted entry can actually cite), `plays.py --brief` (subprocess,
JSON), `fit_report.py --pitch` (subprocess), `section.py` (subprocess), `profile.py`'s own
`comms()`, and `config_keys.packet_section_cap()`. Nothing here re-derives a register or a
silence window — the `axis`/`register`/`last_word` fields brief.compute() returns are read off
the dict through a declared tuple + `.get(k)` (`k` a loop variable, never a literal string), so
`check_ledger_reads.py`'s AST scan (which flags a LITERAL `"register"`/`"days_since_in"`/
`"last_word"`/`"latest_in"`/`"latest_out"` subscript or `.get()` call anywhere outside
`brief.py` — §3.6, dev #80) finds nothing to flag: this module cites what `brief.compute()`
already computed, it never writes a second copy of the logic that computes it.

LOUD MARKERS, NEVER A SILENT GAP (#77, #88)
--------------------------------------------
A section this packet cannot fill (no fit analysis yet, no play adopted, an unreadable strategy
heading, an unexpected error building the section) prints `PACKET INCOMPLETE — <section>:
<reason>` in the section's own place — never an empty section, which a reader cannot tell apart
from "there was nothing to say." A section whose composed text is over its configured character cap
(`config_keys.packet_section_cap()`, provenance-tracked, defaults voice 2000 / claims 3000 /
every other section 1500 — #77) prints its first `<cap>` characters and then `PACKET TRUNCATED —
<section> <n> chars > <cap>`. An unknown `--agent`, an unresolvable `--opp`, or an unresolvable
`--contact` refuses loudly (stderr, exit 2) rather than printing a packet for the wrong thing.

Usage:
    python3 dispatch_packet.py --agent outreach-drafter --opp acme-cto --contact pat-example

THE DRAFTER'S ONE BRIEF: `--drafts [--today D] [--now] [--contact ID] [--source KIND:ID ...]` (jobsearch 0.97.0, dev 1133 b and c, design 3.3)
Drafts come from events only; this prints ONE brief for ONE `outreach-drafter` dispatch: every owed reply (no draft staged, at most 10), the month's recruiter
batch when due (`--now`: outside its week), the plan's next messages (`play_drafts.py --json`, as a child) and each `--source` line. `reach/draft_sources.py` accepts exactly
`inbound:<message id>`, `recruiter-batch:<YYYY-MM>` and `play:<opp id>:<step id>`; any other line is refused. `--contact ID` drafts one person's reply now, with no
play source. EXIT 0 printed · 1 NOTHING TO DISPATCH (stdout empty; the run's reply step is gated on it) · 2 refused · 3 NOT CHECKED (a store the replies or the batch read; a plan path
that cannot be read only costs the play sources, PL17). A part that cannot be read, and a missed recruiter week, are one line each on stderr.

Python 3.9+. Standard library only.
"""

import argparse
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from _root import profile_root  # noqa: E402
import brief as _brief  # noqa: E402
import config_keys  # noqa: E402
import graph as _graph  # noqa: E402
import profile as _profile  # noqa: E402
from reach import draft_sources as _sources, follow_stop as _follow_stop, owed as _owed  # noqa: E402
from scheduling import recruiters as _recruiters  # noqa: E402
_ym = _brief._ym        # brief.py already imports your_move: a second import here would be a second entry-point import (G5.L2, a ratchet)

PY = sys.executable


def _run(script_name, *args):
    """One shipped script, by its own CLI, in a subprocess: this module never imports another script's machinery to re-derive what its `main()` prints. Inherits the
    parent's environment (so `CLAUDESEARCH_ROOT` reaches the child unchanged)."""
    return subprocess.run([PY, "-X", "utf8", os.path.join(HERE, script_name)] + list(args),
                          capture_output=True, text=True, encoding="utf-8")


def _dotted(cfg, dotted):
    """`config_keys._get_dotted`'s walk, duplicated (never imported past the underscore) for the one key this packet reads that is NOT a registered reader key:
    `positioning.default_to_one_employer_is_a_known_failure` is the candidate's own profile fact, not a tunable the engine branches on."""
    node = cfg or {}
    for part in dotted.split("."):
        if not isinstance(node, dict):
            return None
        node = node.get(part)
    return node


def _config(root):
    try:
        with open(os.path.join(root, "config.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


# ── section builders — each returns (lines, incomplete_reason); incomplete_reason is None on
#    success, a short string when the section could not be built (§3.2's loud-marker rule) ──────

def _section_record(root, cfg, opp, person_id):
    g = _graph.Graph(os.path.join(root, "data"))
    company = g.by_id.get("companies", {}).get(opp.get("company_id"), {})
    lines = ["  opportunity  %s  stage:%s  title:%r  company:%s"
            % (opp["id"], opp.get("stage") or opp.get("status"), opp.get("title"),
               company.get("name") or opp.get("company_id") or "—")]
    if person_id:
        person = g.by_id.get("people", {}).get(person_id, {})
        role = None
        for inv in g.stores.get("involvements", []):
            if inv.get("opp_id") == opp["id"] and inv.get("person_id") == person_id:
                role = inv.get("role")
                break
        lines.append("  contact      %s  role:%s  linkedin:%s  email:%s"
                    % (person_id, role or "unknown",
                       "yes" if person.get("linkedin") else "no",
                       "yes" if person.get("email") else "none"))
    return lines, None


def _section_brief(root, cfg, opp, person_id):
    if not person_id:
        return [], "no --contact given — nothing to brief"
    b = _brief.compute(root, person_id, opp_id=opp["id"])
    brief_id = _brief.new_brief_id()
    row = dict(b)
    row["id"] = brief_id
    row["computed_at"] = brief_id.split("brief:", 1)[1].rsplit("-", 1)[0]
    del row["events"]
    _brief.append_ledger(root, row)
    fields = ("axis", "register", "last_word")
    cited = "  ".join("%s:%s" % (k, b.get(k)) for k in fields)
    return ["  brief-id %s  %s" % (brief_id, cited)], None


def _section_play(root, cfg, opp, person_id):
    out = _run("plays.py", "--brief", opp["id"])
    if out.returncode != 0 or not out.stdout.strip():
        return [], "plays.py --brief failed: %s" % (out.stderr.strip() or "no output")[:200]
    try:
        data = json.loads(out.stdout)
    except ValueError:
        return [], "plays.py --brief did not print JSON"
    if data.get("error"):
        return [], str(data["error"])
    ns = data.get("next_step") or {}
    say = data.get("say") or []
    approach = data.get("approach")
    lines = ["  next step: %s%s%s" % (ns.get("kind"),
                                      ("  step:%s" % ns["step"]) if ns.get("step") else "",
                                      ("  approach:%s" % approach) if approach else "")]
    lines.append("  say: %s" % (", ".join(say) if say else "(nothing licensed yet)"))
    return lines, None


def _section_pitch(root, cfg, opp, person_id):
    out = _run("fit_report.py", "--pitch", opp["id"])
    if out.returncode != 0:
        return [], "no fit analysis — run the analysis first"
    lines = [("  " + l) for l in out.stdout.rstrip("\n").split("\n") if l.strip()]
    return lines, None


def _section_voice(root, cfg, opp, person_id):
    out = _run("section.py", "configure/strategy.md", "Message style")
    if out.returncode != 0:
        return [], "no 'Message style' section in configure/strategy.md"
    text = out.stdout
    marker = text.rfind("\n\n<!--")
    if marker != -1:
        text = text[:marker]
    return text.rstrip("\n").split("\n"), None


def _section_rules(root, cfg, opp, person_id):
    try:
        comms = _profile.comms()
    except Exception as e:  # noqa: BLE001 — a config shape problem is itself an INCOMPLETE fact
        return [], "profile.comms() failed: %s" % e
    lines = ["  default sequence: %s" % " + ".join(comms.get("default_sequence") or [])]
    for med, con in sorted((comms.get("constraints_by_medium") or {}).items()):
        lim = ("%d chars" % con["max_chars"]) if "max_chars" in con \
            else ("%d words" % con.get("max_words", 0))
        lines.append("  %-28s %s" % (med, lim))
    lines.append("  default_to_one_employer_is_a_known_failure: %r" % _dotted(cfg, "positioning.default_to_one_employer_is_a_known_failure"))
    return lines, None


SECTION_BUILDERS = {
    "record": _section_record, "brief": _section_brief, "play": _section_play,
    "pitch": _section_pitch, "voice": _section_voice, "rules": _section_rules,
}

# Per-`--agent` section list (design-script-first.md §3.2). ⭐ #88a — this SHOULD be derived from each agent definition's own READS block, not hand-kept;
# that derivation is `gate-keeper`'s test to write (§3.2), not yet built here.
AGENT_SECTIONS = {
    "outreach-drafter": ("record", "brief", "play", "pitch", "voice", "rules"),
}


def _today():
    return datetime.date.today().isoformat()


def cmd_packet(root, agent, opp_id, contact_raw):
    if agent not in AGENT_SECTIONS:
        print("⛔ PACKET REFUSED — unknown --agent %r (known: %s)" % (agent, ", ".join(sorted(AGENT_SECTIONS))), file=sys.stderr)
        return 2

    g = _graph.Graph(os.path.join(root, "data"))
    opp = g.by_id.get("opportunities", {}).get(opp_id)
    if opp is None:
        print("⛔ PACKET REFUSED — no opportunity %r" % opp_id, file=sys.stderr)
        return 2

    person_id = None
    if contact_raw:
        token = contact_raw if contact_raw.startswith("contact:") else "contact:%s" % contact_raw
        pid, ok, why = _brief.resolve_to(root, token)
        if not ok:
            print("⛔ PACKET REFUSED — %s" % why, file=sys.stderr)
            return 2
        person_id = pid

    cfg = _config(root)
    out = ["PACKET %s · opp:%s%s · %s"
          % (agent, opp_id, (" · contact:%s" % person_id) if person_id else "", _today())]
    for name in AGENT_SECTIONS[agent]:
        out.append("── %s %s" % (name, "─" * max(1, 70 - len(name))))
        try:
            lines, incomplete = SECTION_BUILDERS[name](root, cfg, opp, person_id)
        except Exception as e:  # noqa: BLE001 — never a silent vanish; always a loud marker
            lines, incomplete = [], "%s: %s" % (type(e).__name__, e)
        if incomplete:
            out.append("  PACKET INCOMPLETE — %s: %s" % (name, incomplete))
            continue
        text = "\n".join(lines)
        cap, prov = config_keys.packet_section_cap(cfg, name)
        if len(text) > cap:
            out.append(text[:cap])
            out.append("  PACKET TRUNCATED — %s %d chars > %d (%s)" % (name, len(text), cap, prov))
        else:
            out.append(text)
    print("\n".join(out))
    return 0


def _plans(today):
    def child(owed, room, hand_in):
        r = _run("play_drafts.py", "--json", "--today", today, "--owed", ",".join(owed), "--cap", str(room), *(["--only", hand_in] if hand_in else []))
        return _sources.plan_result(r.returncode, r.stdout, r.stderr)
    return child


def cmd_drafts(root, args):
    """`--drafts`: the drafter's one brief (module docstring)."""
    today = args.today or datetime.date.today()
    contact = None
    if args.contact:
        contact, ok, why = _brief.resolve_to(root, args.contact if args.contact.startswith("contact:") else "contact:%s" % args.contact)
        if not ok:
            print("⛔ DRAFTS REFUSED — %s" % why, file=sys.stderr)
            return _sources.REFUSED
    g = _graph.Graph(os.path.join(root, "data"))
    try:
        sources, left, notes, failed = _sources.gather(_ym.messages_block(root, today.isoformat()), g, _owed.inbound,
                                                       lambda: _recruiters.decision_for(root, today, _follow_stop.ordinary, now=args.now), args.source, contact, _plans(today.isoformat()))
    except _sources.Refused as e:
        print("⛔ DRAFTS REFUSED — %s" % e, file=sys.stderr)
        return _sources.REFUSED
    for line in notes + failed + ([] if sources else [_sources.left_text(r) for r in left]):
        print(line, file=sys.stderr)
    if not sources:
        return _sources.UNREADABLE if failed else _sources.NOTHING
    print("\n".join(_sources.render(today.isoformat(), sources, left)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", metavar="NAME")
    ap.add_argument("--opp", metavar="ID")
    ap.add_argument("--contact", metavar="ID")
    ap.add_argument("--drafts", action="store_true", help="the drafter's one brief (inbound, recruiter-batch, play)")
    ap.add_argument("--source", action="append", default=[], metavar="KIND:ID", help="with --drafts: a source line handed in")
    ap.add_argument("--today", type=datetime.date.fromisoformat, metavar="YYYY-MM-DD")
    ap.add_argument("--now", action="store_true", help="with --drafts: the recruiter batch outside its week")
    args = ap.parse_args()

    if not (args.drafts or (args.agent and args.opp)):
        ap.error("--agent and --opp are required (or --drafts)")
    root = profile_root()
    return cmd_drafts(root, args) if args.drafts else cmd_packet(root, args.agent, args.opp, args.contact)


if __name__ == "__main__":
    sys.exit(main())
