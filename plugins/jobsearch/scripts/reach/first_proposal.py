"""first_proposal: a role a job board found is first proposed as a networking action, never as an application
(jobsearch 0.96.0, design-jobsearch-0.96.0.md 0.2 and 2N, owner direction 2026-12-01).

THE PRINCIPLE. A board is where the search learns that a role exists, never where it acts on it: by the time a role is on a board,
many people have applied. So for a BOARD-SOURCED role the first proposal on every surface that proposes a next step is a networking
route, in this order: the warm-path action (`warm_path.py`: a referral ask, a note to the hiring manager, an introduction ask, or a
lookup), then a recruiter route, then the side-door play's pending step. The play's own `apply` step comes after all of them and is
labelled `apply (after the networking ask)`. For any other role the order is today's: the play's step first.

BOARD-SOURCED means the channel of the role's EARLIEST sighting has a `type` in `BOARD_TYPES`: `job-board`, `aggregator` or
`alert-email` (a job-alert email is a board listing by any reading). Derived at read time from the stores, never stored. A role with
no sighting falls back to the row's own `channel_id`; a channel that resolves to no type is not a board, so an unknown never reads as
one. `BOARD_TYPES` restates `channel_catalog.SOURCE_TYPES` because a package module may not import that entry point (G5); a test
(`tests/reach/test_first_proposal.py`) holds the two, and `sources.SOURCE_TYPES`, equal.

NOTHING HERE SENDS. A proposal is a line for the candidate or the run to read. Every outward action stays the candidate's to take
or to approve (the warm-path draft waits for the pursue decision, ADR-039; "at the company" counts current employees only, ADR-041,
which is what `warm_path.py` already applies to the action this module is handed).

Takes rows and `plays.NextStep` objects; imports no entry point. A renderer that holds no channel list passes `channels=None` and the
module reads the answer `plays.next_step` already carried on the step (`NextStep.board`, the same predicate). Capability module of
`plays.py`. Python 3.9+, standard library only."""

from reach import sidedoor as _sd
from reach.recipients import class_known
from reach.staffing import RECRUITER

BOARD_TYPES = ("job-board", "aggregator", "alert-email")
APPLY_AFTER = "apply (after the networking ask)"
SIDE_DOOR_STEPS = (_sd.FIND_STEP, _sd.ASK_STEP, _sd.NOTE_STEP)
_WARM_VERB = {"referral-ask": "ask %s for a referral", "hm-note": "write to the hiring manager, %s",
              "backer-intro": "ask %s for an introduction"}
_WARM_NOTE = {"ready": "after you decide", "draft-owed": "draft owed", "drafted": "draft ready for you to send"}
RECRUITER_TEXT = "recruiter route: ask the recruiter whether the role is still open"


def _types(channels):
    return {c.get("id"): c.get("type") for c in channels or () if isinstance(c, dict) and c.get("id")}


def earliest_channel(opp):
    """The `channel_id` of the role's earliest sighting (ties by position; a sighting with no date is last), else the row's own."""
    seen = [(str(s.get("seen_on") or "9999")[:10], n, s["channel_id"]) for n, s in enumerate(opp.get("sightings") or ())
            if isinstance(s, dict) and s.get("channel_id")]
    return min(seen)[2] if seen else opp.get("channel_id")


def board_sourced(opp, channels):
    """True when the role's earliest sighting came through a channel whose type is in `BOARD_TYPES`. False for no channel list."""
    return bool(channels) and _types(channels).get(earliest_channel(opp)) in BOARD_TYPES


def _via_recruiter(opp, channels):
    """True when a channel the role is attached to (its own, or any sighting's) is a recruiting firm."""
    types = _types(channels)
    ids = [opp.get("channel_id")] + [s.get("channel_id") for s in opp.get("sightings") or () if isinstance(s, dict)]
    return any(types.get(i) == RECRUITER for i in ids if i)


def warm_text(a):
    """One line for a `warm_path.derive` action, from its own `kind`, `state` and `person_name` (never composed from the profile)."""
    who = a.get("person_name") or a.get("person_id") or "the contact"
    if a.get("kind") == "lookup":
        return "warm path: nobody known there, %s" % (("looked %s, none found" % a.get("on")) if a.get("state") == "looked-none"
                                                      else "look for someone who works there")
    if a.get("kind") not in _WARM_VERB:
        return "warm path: %s" % a.get("why")
    note = ("asked %s" % a.get("on")) if a.get("state") == "touched" else _WARM_NOTE.get(a.get("state"), a.get("state"))
    return "warm path: %s (%s)" % (_WARM_VERB[a["kind"]] % who, note)


def _proposal(route, text, step=None, kind=None, **more):
    return dict({"route": route, "text": text, "step": step, "kind": kind}, **more)


def _play_proposal(play_step):
    """The play's own step as a proposal, or None when the play has no runnable step (waiting, goal reached, manual, stalled)."""
    if getattr(play_step, "kind", None) != "step":
        return None
    kind = (play_step.detail or {}).get("kind")
    route = "side-door" if play_step.step in SIDE_DOOR_STEPS else "play"
    return _proposal(route, "%s %s" % (kind, play_step.step), play_step.step, kind, due=play_step.due)


def first_proposal(opp, warm_action, play_step, channels, recruiter_known=False):
    """`[proposal, ...]`, ordered: each `{route, text, step, kind}` with `route` one of `warm-path`, `recruiter`, `side-door`,
    `play`. `warm_action` is the role's `warm_path` action or None; `play_step` a `plays.NextStep`; `channels` the channel rows (None
    for a renderer that holds none: it reads `play_step.board`); `recruiter_known` the play token `recruiter-known`.

    Board-sourced: warm path, recruiter route, the side-door step, then the play's step (an `apply` there carries
    `after_network: True` and `APPLY_AFTER` when something networking precedes it). Otherwise: the play's step, then the same
    networking proposals."""
    board = board_sourced(opp, channels) if channels is not None else bool(getattr(play_step, "board", False))
    own = _play_proposal(play_step)
    net = [_proposal("warm-path", warm_text(warm_action), kind=warm_action.get("kind"), state=warm_action.get("state"))] if warm_action else []
    if recruiter_known or (channels and _via_recruiter(opp, channels)):
        net.append(_proposal("recruiter", RECRUITER_TEXT))
    if own is None:
        return net
    if not board:
        return [own] + net
    if own["route"] == "side-door":
        return net + [own]
    if net and own["kind"] == "apply":
        own.update(text=APPLY_AFTER, after_network=True)
    return net + [own]


def for_context(opp, play_step, warm, ctx):
    """`first_proposal` over a `plays.Context`: `warm` is `{opp_id: warm-path action}`, the channels and the play token
    `recruiter-known` come from `ctx`."""
    return first_proposal(opp, (warm or {}).get(opp.get("id")), play_step, getattr(ctx, "channels", None), class_known(opp.get("id"), RECRUITER, ctx))


def play_lines(opp, play_step, warm, ctx, prefix="", what="{kind} {step}", tail=""):
    """The lines a CLI prints for one role whose `play_step` is a runnable step. A role that is not board-sourced prints exactly the
    one line it always did: `prefix + what + ", due <date>" + tail`, `what` filled from the step's kind and id (`--confirm` says
    `apply apply`, `--late` says `step apply`). A board-sourced role prints its networking proposals first, each under `prefix`, and
    then that line, in which an `apply` that follows them reads `APPLY_AFTER`."""
    props = for_context(opp, play_step, warm, ctx)
    at = next(i for i, p in enumerate(props) if p["route"] in ("play", "side-door"))
    out = [prefix + p["text"] for p in props[:at]]          # networking before the step only for a board-sourced role
    own = props[at]
    head = APPLY_AFTER if own.get("after_network") else what.format(kind=own["kind"], step=own["step"])
    return out + ["%s%s, due %s%s" % (prefix, head, own["due"], tail)]
