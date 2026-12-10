#!/usr/bin/env python3
"""connector_sweep.py: search a job board through its official claude.ai connector, and hand the result back as ROLES v1 (jobsearch 0.96.0; dev 784,
docs/design-jobsearch-0.96.0.md 2G; owner decisions OD-1, OD-2, OD-3; N3).

A connector tool can be called only by the model, so this script does everything around the call: it plans the queries, says whether the call may be
made (the preflight), refuses any tool that is not the board's own, and turns the result into the lines `deferred.py --add-roles` takes. A connector
board is swept inside the daily run's board step, on `board_days`, as ONE `connector-sweeper` dispatch per due board.

    connector_sweep.py plan      --entry <id>                                        the board's queries and the call to make for each
    connector_sweep.py preflight --entry <id> --run <id> --tools <mcp__s__t> ...     run by the DISPATCHING session before any dispatch, with the
                                                                                     full tool names it holds (mail's form). Exit 0 covered; 1 not
    connector_sweep.py bind      --entry <id> --server <name>                         the one owner decision when two servers fit
    connector_sweep.py resolve   --entry <id> --tool <mcp__s__t>                      inside the agent: the name must be the bound server's tool
    connector_sweep.py roles     --entry <id> --run <id> --query <n> (--results-file <path> | --stdin | --unreachable <code>)
    connector_sweep.py abort     --entry <id> --run <id> [--code connector-unreachable]   the board could not be searched at all

PREFLIGHT prints `CONNECTOR <id> covered server=<s>`, or `CONNECTOR <id> NOT CHECKED reason=<code>`, its remedy and, for a board with no browser access,
the one-board ROLES block the board step submits through `deferred.py --add-roles` as that batch's hand-back (a `not-attempted` channel under its code).
Indeed has a browser access: it prints `FALLBACK browser` instead and the board step dispatches board-sweeper for the same batch. See
`searching/connector_preflight.py` for how the server is told from the others and what the grant check does and does not claim.

ROLES maps ONE query's result and keeps the board's whole hand-back in `<profile>/.jobsearch/handbacks/connector-<run>-<entry>.md`: every call re-renders
that file as one valid ROLES v1 block (a posting several queries showed is listed once, `SEEN distinct` is the ROLE lines), so the agent hands back the
path and never assembles a block. The result is read from the file the harness saved for a large MCP result (`--results-file`, as given) or from
stdin, where the agent pipes it verbatim. The script refuses input that is not one JSON document with the adapter's envelope: a consistency check, not
a fidelity check (a model that altered a value inside valid JSON passes; NOT CLAIMED). `--unreachable <code>` records a query the connector could not
answer (a `journal.REASONS` code: `upstream-error`, `rate-limited`, `run-budget` ...).

WHAT THIS NEVER DOES: it writes no pipeline store (`data/*.jsonl`) and no `runs.jsonl` row. A connector result reaches the pipeline only as ROLES v1
(`surface=board`) through `deferred.py --add-roles`, so the first look, the lane and its caps, the capture and the networking-first rules apply as to
any board role (N3). A connector search is not an outward action: nothing is sent, applied or changed on the operator's side (both published tool
lists are search and read); every outward act that follows a sighting keeps both of ADR-040's modes and needs approval.

Python 3.9+. Standard library only."""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _atomic
import _grants
import _root
import handback as _hb
from browser_fallback import rungs as _rungs
from searching import connector_batches as _cb
from searching import connector_fallback as _fb
from searching import connector_preflight as _cp
from searching import connector_results as _cr
from searching import query_plan as _qp
from searching import local_titles as _lt

STATE_RE = re.compile(r"^<!-- connector-sweep-state (\{.*\}) -->$", re.MULTILINE)
ID_RE = re.compile(r"^[a-z0-9-]+$")


class Refused(Exception):
    """A request this script will not act on; the message says why."""


def _root_dir():
    root = _root.profile_root()
    if _root.is_unbound(root):
        raise Refused("no job-search profile is bound here, so there is nowhere to keep a binding or a hand-back")
    return root


def _entry(entry_id):
    """`(entry, entries)` for a connector board of the shipped catalog, else `Refused`."""
    try:
        entries = _rungs.catalog_entries()
    except _rungs.RouteError as e:
        raise Refused(str(e))
    got = next((e for e in entries if e.get("id") == entry_id and e.get("kind") == "swept-board" and isinstance(e.get("connector"), dict)
                and not e.get("retired")), None)
    if got is None:
        names = sorted(e["id"] for e in entries if isinstance(e.get("connector"), dict))
        raise Refused("%r is not a connector board of the channel catalog (boards with a connector: %s)" % (entry_id, ", ".join(names) or "none"))
    return got, entries


def _binding_path(entry_id):
    return os.path.join(_root_dir(), _root.STATE_DIRNAME, "connectors", entry_id + ".json")


def _read_binding(entry_id):
    try:
        with open(_binding_path(entry_id), encoding="utf-8") as fh:
            v = json.load(fh).get("server")
        return v if isinstance(v, str) else None
    except (OSError, ValueError, AttributeError, Refused):
        return None


def _write_binding(entry_id, server):
    _atomic.write_text(_binding_path(entry_id), json.dumps({"server": server}) + "\n")


def _cfg():
    try:
        with open(os.path.join(_root_dir(), "config.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise Refused("config.json cannot be read (%s): the queries come from targets.titles" % type(e).__name__)


def _queries(entry):
    """`([(n, geo, title)], location text)`: the board's planned queries and the first commute anchor's place for a local one."""
    cfg = _cfg()
    titles = _qp.titles_of(cfg)
    if not titles:
        raise Refused("targets.titles is empty, so there is nothing to search for")
    anchors = (cfg.get("geography") or {}).get("commute_anchors") or []
    place = next((str(a[k]) for a in anchors[:1] if isinstance(a, dict) for k in ("location", "name", "label", "address", "city") if a.get(k)), "")
    return _cb.plan_queries(titles, _cb.geos_of(cfg), local=_lt.entries(cfg)), place      # dev 1164: local titles, local geography only


def cmd_plan(a):
    e, _ = _entry(a.entry)
    block, (queries, place) = e["connector"], _queries(e)
    bound = _read_binding(a.entry)
    print("PLAN %s queries=%d page_size=%s call=%s" % (e["channel_id"], len(queries), block.get("page_size") or "default",
                                                       "mcp__%s__%s" % (bound, block["tools"]["search"]) if bound else "run `resolve` after preflight"))
    for n, geo, title in queries:
        print("  QUERY %d geo=%s title=\"%s\" -> %s" % (n, geo, _cr.clip(title), _cr.request_params(block["results"], geo, title, place, block.get("page_size"))))
    return 0


def cmd_preflight(a):
    e, entries = _entry(a.entry)
    block = e["connector"]
    others = {x["connector"]["tools"]["details"] for x in entries if isinstance(x.get("connector"), dict) and x is not e
              and "details" in x["connector"]["tools"]}
    try:
        settings = _grants.read_settings(_grants.settings_sources())
    except _grants.HostSettingsRefused as exc:
        raise Refused(str(exc))
    v = _cp.verdict(block, a.tools, _read_binding(a.entry), others, os.environ, settings)
    if v.bind:
        _write_binding(a.entry, v.bind)
    if e["access"] != "connector":                   # a board the browser can sweep (Indeed): keep the reason for the row the browser's block becomes (dev 1125)
        _fb.note(_root_dir(), a.run, a.entry, v.code)
    for line in _cp.render(v, e["channel_id"], a.run, browser_fallback=e["access"] != "connector"):
        print(line)
    return 0 if v.covered else 1


def cmd_bind(a):
    _entry(a.entry)
    if not _cp.connector_shaped(a.server):
        raise Refused("%r is not a connector-shaped server (a UUID, or claude_ai_<Name>): no other server is ever bound" % a.server)
    _write_binding(a.entry, a.server)
    print("BOUND %s -> %s" % (a.entry, a.server))
    return 0


def cmd_resolve(a):
    e, _ = _entry(a.entry)
    ok, why = _cp.accepts_tool(e["connector"], _read_binding(a.entry), a.tool)
    if ok:
        print("RESOLVED %s %s" % (a.entry, a.tool))
        return 0
    print("RESOLVE REFUSED %s: %s" % (a.entry, why))
    print("  this board ends as: CHANNEL %s not-attempted reason=connector-unreachable (connector_sweep.py abort)" % e["channel_id"])
    return 1


def _kept(entry_id, run_id):
    return os.path.join(_root_dir(), *_hb.kept_rel("connector", run_id, entry_id).split("/"))


def _state(path):
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except FileNotFoundError:
        return {}
    except OSError as e:
        raise Refused("the kept hand-back %s cannot be read (%s)" % (path, e))
    m = STATE_RE.search(text)
    if not m:
        raise Refused("the kept hand-back %s has no sweep state: it is not this script's file, and is not overwritten" % path)
    return {int(k): v for k, v in json.loads(m.group(1)).items()}


def _keep(path, run_id, state):
    text = _cr.render_block(run_id, list(state.values())) + "<!-- connector-sweep-state %s -->\n" % json.dumps({str(k): v for k, v in sorted(state.items())})
    _atomic.write_text(path, text)


def _read(a):
    """The result text: stdin, or the file the harness saved for a large result."""
    if a.stdin:
        return sys.stdin.read()
    with open(a.results_file, encoding="utf-8") as fh:
        return fh.read()


def cmd_roles(a):
    e, _ = _entry(a.entry)
    block, (queries, _place) = e["connector"], _queries(e)
    plan = {n: (geo, title) for n, geo, title in queries}
    if a.query not in plan:
        raise Refused("query %d is not one of this board's %d planned queries" % (a.query, len(plan)))
    geo, title = plan[a.query]
    if a.unreachable:
        if a.unreachable not in _cr.UNREACHABLE_CODES:
            raise Refused("--unreachable %s is not one of %s" % (a.unreachable, ", ".join(_cr.UNREACHABLE_CODES)))
        q = {"n": a.query, "line": _cr.query_line(a.query, geo, title, e["channel_id"], reason=a.unreachable), "roles": []}
        said = "unreachable reason=%s" % a.unreachable
    else:
        try:
            text = _read(a)
        except OSError as err:
            raise Refused("the results file cannot be read (%s)" % type(err).__name__)
        try:
            shown, total, roles = _cr.map_results(block["results"], block["operator"], _cr.parse_document(text), a.query)
        except _cr.ResultsRefused as err:
            raise Refused("RESULT REFUSED: %s; record the query as unreachable (--unreachable upstream-error)" % err)
        q = {"n": a.query, "line": _cr.query_line(a.query, geo, title, e["channel_id"], shown, total), "roles": roles}
        gaps = sum(1 for r in roles if r["url"] is None)
        said = "reached shown=%d total=%s roles=%d gaps=%d%s" % (shown, "?" if total is None else total, len(roles) - gaps, gaps,
                                                               " (adapter unverified: every result is a ROLE GAP)" if not _cr.ADAPTERS[block["results"]]["verified"] else "")
    path = _kept(a.entry, a.run)
    state = _state(path)
    state[a.query] = q
    _keep(path, a.run, state)
    missing = [n for n in sorted(plan) if n not in state]
    print("QUERY %d %s" % (a.query, said))
    print("HANDBACK %s %s" % (path, "COMPLETE (%d of %d queries recorded)" % (len(state), len(plan)) if not missing else
                              "PARTIAL: record %s (a result, or --unreachable run-budget) before handing back" % ",".join(map(str, missing))))
    return 0


def cmd_abort(a):
    e, _ = _entry(a.entry)
    if a.code not in _cp.CODES:
        raise Refused("--code %s is not one of %s" % (a.code, ", ".join(_cp.CODES)))
    path = _kept(a.entry, a.run)
    _atomic.write_text(path, "\n".join(_cp.not_attempted_block(a.run, e["channel_id"], a.code)) + "\n")
    print("HANDBACK %s (CHANNEL %s not-attempted reason=%s)" % (path, e["channel_id"], a.code))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Search a job board through its official claude.ai connector.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "preflight", "bind", "resolve", "roles", "abort"):
        p = sub.add_parser(name)
        p.add_argument("--entry", required=True, help="the catalog entry id (indeed, dice-jobs, ziprecruiter-jobs)")
        if name in ("preflight", "roles", "abort"):
            p.add_argument("--run", required=True)
        if name == "preflight":
            p.add_argument("--tools", nargs="*", default=[], help="full mcp__<server>__<tool> names this session holds")
        if name == "bind":
            p.add_argument("--server", required=True)
        if name == "resolve":
            p.add_argument("--tool", required=True)
        if name == "roles":
            p.add_argument("--query", type=int, required=True)
            src = p.add_mutually_exclusive_group(required=True)
            src.add_argument("--results-file")
            src.add_argument("--stdin", action="store_true")
            src.add_argument("--unreachable", metavar="CODE")
        if name == "abort":
            p.add_argument("--code", default="connector-unreachable")
    a = ap.parse_args(argv)
    try:
        return {"plan": cmd_plan, "preflight": cmd_preflight, "bind": cmd_bind, "resolve": cmd_resolve, "roles": cmd_roles, "abort": cmd_abort}[a.cmd](a)
    except Refused as e:
        print("CONNECTOR SWEEP REFUSED: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
