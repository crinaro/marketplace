"""The work of `play_choice.py` (jobsearch 0.97.0 B7c1; design-jobsearch-0.97.0.md 15.10; dev 1143): gather the facts of each pursued role, choose through `pursuits/choose_play.py`,
write through `recording/play_choice_write.py`.

Capability module of the entry point `play_choice.py`, which parses arguments and prints nothing of its own. Each token is evaluated through `plays.evaluate` against the shipped
`referral-first` pattern (15.11 row 1.8). `--apply` writes only for a role that is pursued, live, not folded, and whose governing plan has `play_id` null: a role already on a play
is never chosen for again. `--set` is refused without `--attended` (PARTIAL: the flag is the caller's claim, as for `presence-*`). `plans.py` and `plays.py` are entry points, so they
are reached through the lazy accessors of `recording/common.py` (nothing imports an entry point, G5). Python 3.9+, standard library only."""

import json
from journaling.journal_file import read as _read_journal
from journaling.pins import MESSAGING_MIGRATION, MESSAGING_PIN, require_pin
from journaling.tables import JournalError
from pursuits import choose_play as _pc
from reach import standing_rows as _standing
from reach.recipients import PATH_TYPE_CLASS
from recording import profile_paths as _paths
from recording.common import _plans_mod, _plays_mod
from recording.play_choice_write import write_choice
from validation.vocab import TERMINAL_OPP_STATUSES

TOKENS = ("has-referral", "insider-known", "recruiter-first", "recruiter-known", "side-contact-known")


def legal_values(patterns):
    """The closed set `--set` accepts: the shipped pattern ids and `manual`."""
    return sorted(patterns) + [_plans_mod().MANUAL_PLAY]


def pursued(o):
    """A role the chooser may act on: pursued, live and not folded."""
    return o.get("verdict") == "pursue" and o.get("status") not in TERMINAL_OPP_STATUSES and not o.get("duplicate_of")


def _name(ctx, person_id):
    p = next((p for p in ctx.people if p.get("id") == person_id), None)
    return (person_id, (p or {}).get("name") or "someone")


def _class_name(ctx, opp, cls):
    for inv in ctx.involvements_by_opp.get(opp["id"], ()):
        if PATH_TYPE_CLASS.get(inv.get("path_type")) == cls and inv.get("person_id"):
            return _name(ctx, inv["person_id"])
    return None


def facts_of(ctx, opp, ref, today):
    """The facts `pursuits/choose_play.choose` reads for one role, each token evaluated against `ref` (the shipped `referral-first`)."""
    toks = [t for t in TOKENS if _plays_mod().evaluate(t, opp, ref, ctx, today)]
    names = {}
    for cls, key in (("insider", "insider"), ("recruiter", "recruiter"), ("side-contact", "side-contact")):
        names[key] = _class_name(ctx, opp, cls)
    if "has-referral" in toks and names["insider"] is None:
        asks = [t for t in ctx.touches_by_opp.get(opp["id"], ()) if t.get("touch_type") == "referral-ask" and t.get("outcome") == "accepted"]
        names["insider"] = _name(ctx, asks[0].get("person_id")) if asks else None
    if "recruiter-first" in toks and names["recruiter"] is None:
        sent = [t for t in ctx.touches_by_opp.get(opp["id"], ()) if t.get("status") == "sent" and t.get("person_id")]
        names["recruiter"] = next((_name(ctx, t["person_id"]) for t in sent if _plays_mod().touch_class(t, ctx) == "recruiter"), None)
    emps = [p for p in sorted((p for p in ctx.people if p.get("status") != "merged" and p.get("ties")), key=lambda r: str(r.get("id")))
            if _standing.is_current(p, opp.get("company_id"), today)]
    names["employee"] = _name(ctx, emps[0]["id"]) if emps else None
    return {"engagement_type": opp.get("engagement_type"), "tokens": toks, "employee": bool(emps), "names": names}


def _company(ctx, opp):
    c = next((c for c in ctx.graph.stores["companies"] if c.get("id") == opp.get("company_id")), None)
    return (c or {}).get("name") or "the company"


def _role(ctx, opp):
    return "%s at %s" % (opp.get("title") or "the role", _company(ctx, opp))


def _decision_order(opp):
    return ((opp.get("decision") or {}).get("on") or "", str(opp.get("id")))


def candidates(ctx, only=None):
    """The roles `--apply` considers, in the order the company-plan rule needs: by `decision.on`, then id."""
    out = []
    for o in sorted(ctx.opps, key=_decision_order):
        if only and o.get("id") != only:
            continue
        plan = ctx.plans_by_id.get(o.get("plan_id"))
        if pursued(o) and (plan is None or plan.get("play_id") is None):
            out.append(o)
    return out


def _chosen_events(root):
    return {(r.get("opp_id"), r.get("plan_id")) for r in _read_journal(root) if r.get("event") == "play-chosen"}


def _plays_row(root, pattern, today):
    if pattern == _plans_mod().MANUAL_PLAY:
        return None
    ok, row = _plays_mod().adopt(root, pattern, None)
    if not ok:
        raise ValueError(row)
    row["pattern_reconciled_on"] = today
    return row


def cmd_apply(root, args, today):
    ctx = _plays_mod().Context(root)
    patterns = _plays_mod().load_patterns()
    if "referral-first" not in patterns:
        print("NOT CHECKED: the shipped referral-first pattern is missing, so no plan can be chosen")
        return 1
    ref = patterns["referral-first"]
    results, bad = [], 0
    todo = [(o, "choose") for o in candidates(ctx, args.opp)]
    if not args.json_out:
        have = _chosen_events(root)
        todo += [(o, "complete") for o in ctx.opps if pursued(o) and (not args.opp or o.get("id") == args.opp)
                 and (ctx.plans_by_id.get(o.get("plan_id")) or {}).get("subject_kind") == _plans_mod().PLAY_KIND
                 and (o.get("id"), o.get("plan_id")) not in have]
    named = set()                  # plans this run gave a play: a company's later roles are governed by it now, and the chooser chooses once
    for opp, what in todo:
        if what == "choose" and opp.get("plan_id") in named:
            continue
        ch = _pc.choose(facts_of(ctx, opp, ref, today))
        if what == "complete" and ch["pattern"] != ctx.plans_by_id[opp["plan_id"]].get("play_id"):
            continue
        row = {"opp_id": opp["id"], "role": _role(ctx, opp), "pattern": ch["pattern"], "rule": ch["rule"], "why": ch["why"], "approach": ch["approach"], "status": "would"}
        if not args.apply:
            results.append(row)
            continue
        try:
            status, line = write_choice(root, opp["id"], ch["pattern"], ch["rule"], "engine", ch["person_id"], today, _plays_row(root, ch["pattern"], today), args.already_locked)
        except (ValueError, OSError) as e:
            status, line = "refused", str(e)
        row.update(status=status, line=line)
        bad += status == "refused"
        if status == "wrote" and line == opp.get("plan_id"):
            named.add(line)
        results.append(row)
    if args.json_out:
        print(json.dumps(results, indent=2))
        return 1 if bad else 0
    for r in results:
        if r["status"] == "wrote":
            print("PLAN CHOSEN: %s: %s (%s)" % (r["role"], r["approach"], r["why"]))
        elif r["status"] == "refused":
            print("NOT CHECKED: no plan chosen yet for %s (%s); the next run chooses it" % (r["role"], r["line"]))
        elif r["status"] == "would":
            print("would choose: %s: %s (%s)" % (r["role"], r["approach"], r["why"]))
    return 1 if bad else 0


def cmd_set(root, args, today):
    if not args.attended:
        print("REFUSED: a plan changes only on the person's word in a chat session (--attended)")
        return 1
    opp_id, value = args.set
    ctx = _plays_mod().Context(root)
    legal = legal_values(_plays_mod().load_patterns())
    if value not in legal:
        print("REFUSED: %r is not an approach; the legal values are %s" % (value, ", ".join(legal)))
        return 1
    opp = ctx.opps_by_id.get(opp_id)
    if opp is None or not pursued(opp):
        print("REFUSED: %r is not a pursued, live role; only one is put on an approach (the legal values are %s)" % (opp_id, ", ".join(legal)))
        return 1
    cur = ctx.plans_by_id.get(opp.get("plan_id")) or {}
    if cur.get("subject_kind") == "person":
        print("REFUSED: the plan %s is a person's plan and governs no role (the legal values are %s)" % (cur.get("id"), ", ".join(legal)))
        return 1
    if cur.get("play_id") == value and (cur.get("subject_kind") in ("opportunity", "company") or cur.get("id") == _plans_mod().play_plan_id(value)):
        print("already: %s is on %s" % (_role(ctx, opp), _pc.APPROACH[value]))
        return 0
    status, line = write_choice(root, opp_id, value, "said", "person", None, today, _plays_row(root, value, today), args.already_locked)
    if status == "refused":
        print("REFUSED: %s" % line)
        return 1
    print("PLAN CHANGED: %s: %s" % (_role(ctx, opp), _pc.APPROACH[value]))
    return 0


def run(root, args, today):
    """Bind the profile, require the 0.97.0 pin, then `--set` or `--apply`. The exit code; a profile that cannot be read prints NOT CHECKED and returns 1."""
    _paths.bind(root)
    try:
        require_pin(root, "a play choice", MESSAGING_PIN, MESSAGING_MIGRATION)
        return cmd_set(root, args, today) if args.set else cmd_apply(root, args, today)
    except (JournalError, OSError, ValueError, _plays_mod().PlayError) as e:
        print("NOT CHECKED: no plan could be chosen (%s)" % e)
        return 1
