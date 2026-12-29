"""Report before change (design S2): `plan` writes down what a job would do and returns an id; `run` needs that id and uses it once."""
import os
import time
import uuid

from records import project, store
from records.jobs import ID
from records.words import Stop

LIFE = 86400


def make(root, kind, body, now=None):
    plan_id = uuid.uuid4().hex
    store.write(project.path(root, "plans", plan_id + ".json"),
                {"schema": 1, "kind": kind, "made": time.time() if now is None else now, "body": body})
    return plan_id


def take(root, plan_id, kinds, now=None):
    """(kind, body) of a plan. Not of these kinds, a day old, or already used: a Stop."""
    path = project.path(root, "plans", "%s.json" % plan_id)
    got = store.read(path) if ID.match(str(plan_id)) else None
    if not got or got.get("kind") not in kinds:
        raise Stop("plan", "there is no plan with that id here. Run `plan` first, show the person what it says, then run it with its id.")
    if (time.time() if now is None else now) - got["made"] > LIFE:
        raise Stop("plan", "that plan is more than a day old. Run `plan` again.")
    return got["kind"], got["body"]


def used(root, plan_id):
    """The plan has been carried out: its id works no more."""
    path = project.path(root, "plans", "%s.json" % plan_id)
    if os.path.exists(path):
        os.remove(path)
