"""The subject register of one assessment (design 7.1; AIR-1, AIR-2).

The register is the one thing every assessor shares before the first pass: the ordered steps, systems and agent teams of
one customer request, and nothing else. It is a fold of `subject` event bodies, so a withdrawn subject leaves no trace in
what is asked or accepted. Pure functions over plain values: a register is `{subjects, used, answers, frozen}` and a
subject `{id, kind, label, label_id, order}`. The pseudo-subject `path` is not in the register; it stands for what is
about the whole path. A finding naming any other subject is refused by the context this module builds.
"""

import hashlib
import json

from readiness import cleantext, schema
from readiness.refusal import Refusal

STEP = "step"
SYSTEM = "system"
TEAM = "agent_team"
PATH = "path"
GROUPS = (STEP, SYSTEM, TEAM)
MOST = {STEP: 10, SYSTEM: 8, TEAM: 4}
ORDER_LOW = 1
ORDER_HIGH = 99


def number(subject_id):
    """The number inside an ID such as P-04, or a refusal when it is not one."""
    prefix = cleantext.ID_PREFIXES["subject"] + "-"
    if type(subject_id) is not str or not subject_id.startswith(prefix) or not subject_id[len(prefix):].isdigit():
        raise Refusal("not_a_subject_id")
    return int(subject_id[len(prefix):])


def empty():
    """A register with nothing in it."""
    return {"subjects": [], "used": 0, "answers": [], "frozen": False}


def _sorted(live):
    return sorted(live.values(), key=lambda made: (made["order"], number(made["id"])))


def _held(body):
    return {name: body[name] for name in ("id", "kind", "label", "label_id", "order")}


def _apply(live, body, used):
    act, subject = body["act"], body["id"]
    if act == "propose":
        if subject in live or number(subject) <= used:
            raise Refusal("subject_id_repeated")
        live[subject] = _held(body)
        return number(subject)
    if subject not in live:
        raise Refusal("subject_not_in_register")
    if act == "change":
        live[subject] = _held(body)
    else:
        del live[subject]
    return used


def fold(bodies, confirmations=()):
    """The register that `subject` event bodies leave, in path order; frozen when a whole confirmation matches it."""
    live, used, answers = {}, 0, []
    for body in bodies:
        used = _apply(live, body, used)
        if body["answers"] is not None:
            answers.append((body["answers"], body["id"]))
    register = {"subjects": _sorted(live), "used": used, "answers": answers, "frozen": False}
    if confirmations:
        try:
            check_confirmation(register, confirmations)
            register["frozen"] = True
        except Refusal:
            pass
    return register


def counts(register):
    """How many live subjects each group has."""
    return {group: sum(item["kind"] == group for item in register["subjects"]) for group in GROUPS}


def _live(register, subject, code="subject_not_in_register"):
    for item in register["subjects"]:
        if item["id"] == subject:
            return item
    raise Refusal(code)


def _check_open(register):
    if register["frozen"]:
        raise Refusal("register_frozen")


def _check_point(point, points):
    if point is not None and point not in points:
        raise Refusal("unknown_point")
    return point


def _check_order(order):
    if type(order) is not int or not ORDER_LOW <= order <= ORDER_HIGH:
        raise Refusal("order_out_of_range", low=ORDER_LOW, high=ORDER_HIGH)
    return order


def _check_label(register, kind, label, own=None):
    stored = cleantext.label(label)
    label_id = cleantext.label_id(stored)
    for item in register["subjects"]:
        if item["kind"] == kind and item["label_id"] == label_id and item["id"] != own:
            raise Refusal("label_already_in_register", kind=kind)
    return stored, label_id


def _body(act, item, answers, last):
    return schema.parse_body("subject", dict(id=item["id"], act=act, kind=item["kind"], label=item["label"],
                                             label_id=item["label_id"], order=item["order"], answers=answers, last=last))


def propose(register, kind, label, order=None, answers=None, points=(), last=False):
    """The body of a `subject` event that adds a subject. A fourth team, an eleventh step: 'narrow the request'.

    Nothing is added for a label that is already there under the same kind: two accounts of one step stay one subject,
    and the findings about it carry both.
    """
    _check_open(register)
    if kind not in GROUPS:
        raise Refusal("subject_kind_unknown")
    if counts(register)[kind] >= MOST[kind]:
        raise Refusal("narrow_the_request", kind=kind, limit=MOST[kind])
    stored, label_id = _check_label(register, kind, label)
    after = max((item["order"] for item in register["subjects"]), default=0) + 1
    chosen = _check_order(after if order is None else order)
    item = dict(id=cleantext.make_id("subject", register["used"] + 1), kind=kind, label=stored, label_id=label_id,
                order=chosen)
    return _body("propose", item, _check_point(answers, points), last)


def change(register, subject, label=None, order=None, answers=None, points=(), last=False):
    """The body of a `subject` event that gives a subject a new label or a new place. Its kind never changes."""
    _check_open(register)
    held = _live(register, subject)
    item = dict(held)
    if label is not None:
        item["label"], item["label_id"] = _check_label(register, held["kind"], label, subject)
    if order is not None:
        item["order"] = _check_order(order)
    return _body("change", item, _check_point(answers, points), last)


def withdraw(register, subject, answers=None, points=(), last=False):
    """The body of a `subject` event that takes a subject out of the register."""
    _check_open(register)
    return _body("withdraw", _live(register, subject), _check_point(answers, points), last)


def answered_points(answer_bodies):
    """The cross-check points that have a `challenge_answer`: its challenge field names a point ID."""
    prefix = cleantext.ID_PREFIXES["point"] + "-"
    return [body["challenge"] for body in answer_bodies if body["challenge"].startswith(prefix)]


def open_points(points, answer_bodies):
    """The IDs of the points of a cross-check that no `challenge_answer` has met yet, in the order raised."""
    done = set(answered_points(answer_bodies))
    return [point["id"] for point in points if point["id"] not in done]


def ordered(register):
    """The live subjects in path order."""
    return list(register["subjects"])


def order_of(register):
    """Each subject's place in the path, from 1; the pseudo-subject `path` is 0."""
    places = {item["id"]: at for at, item in enumerate(register["subjects"], 1)}
    places[PATH] = 0
    return places


def context_subjects(register, need_frozen=True):
    """What the script check is given as `subjects`: ID or word to group. Nothing off the path is in it (AIR-1)."""
    if need_frozen and not register["frozen"]:
        raise Refusal("register_not_confirmed")
    made = {item["id"]: item["kind"] for item in register["subjects"]}
    made[PATH] = PATH
    return made


def expected_labels(register):
    """The labels a person is asked to confirm: every live subject with the order stored for it."""
    return [{"id": item["id"], "order": item["order"], "label": item["label"]} for item in register["subjects"]]


def labels_digest(labels):
    """The digest of an ordered list of labels, the same for every part of one confirmation."""
    text = json.dumps([[item["id"], item["order"], item["label"]] for item in labels], ensure_ascii=False,
                      separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _check_parts(bodies):
    if not bodies:
        raise Refusal("confirmation_has_no_parts")
    total = bodies[0]["parts"]
    if sorted(body["part"] for body in bodies) != list(range(1, total + 1)) or any(
            body["parts"] != total for body in bodies):
        raise Refusal("confirmation_parts_incomplete", parts=total, count=len(bodies))
    if len({body["list_sha256"] for body in bodies}) != 1:
        raise Refusal("confirmation_list_changed")
    return sorted(bodies, key=lambda body: body["part"])


def check_confirmation(register, bodies):
    """Whether these `subjects_confirmed` parts are one whole list that is the register as it stands; else a refusal."""
    if not register["subjects"]:
        raise Refusal("register_empty")
    expected = expected_labels(register)
    parts = _check_parts(list(bodies))
    given = [label for body in parts for label in body["labels"]]
    if given != expected:
        raise Refusal("labels_differ", expected=len(expected), count=len(given))
    if parts[0]["list_sha256"] != labels_digest(expected):
        raise Refusal("confirmation_digest_differs")
    return True
