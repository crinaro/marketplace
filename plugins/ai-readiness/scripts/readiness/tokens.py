"""The tokens that tie a dispatch to one agent, one phase and one batch (design 5.2, check 3; TM-2).

A token is 128 random bits. Its text is handed out once by `issue`; the store holds its hash, so nothing on disk or in a
refusal lets anyone use it. It answers only to the signed caller whose agent name it was issued for, and from its first use
only to that caller's agent ID. It dies when its dispatch or its phase closes. What is known is folded from the store's
events, whoever appended them. Whether a dispatch is due is for the caller to say before `issue`.
"""

import hashlib
import hmac
import re
from collections import namedtuple

from readiness import cleantext, store as stores
from readiness.refusal import Refusal

TOKEN_BYTES = 16
REPLACED = "replaced"
TEXT = re.compile(r"^[0-9a-f]{32}\Z")

Token = namedtuple("Token", "id dispatch sha256 agent phase batch model reissue_of agent_id how")


class Issued:
    """A new token's text with its IDs. Printing it does not show the text."""

    __slots__ = ("text", "token", "dispatch")

    def __init__(self, text, token, dispatch):
        self.text = text
        self.token = token
        self.dispatch = dispatch

    def __repr__(self):
        return "Issued(%s, %s)" % (self.token, self.dispatch)


def text_hash(text):
    """The hash a token's text is stored as, or None for what cannot be one."""
    if type(text) is not str or not TEXT.match(text):
        return None
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def fold(events, tokens=None):
    """The tokens these events describe, by ID, added to `tokens`; events that contradict each other are refused."""
    tokens = {} if tokens is None else tokens
    for event in events:
        if event["type"] == "token":
            _token_event(tokens, event)
        elif event["type"] == "dispatch_closed":
            body = event["body"]
            known = _known(tokens, event, body["token"], body["dispatch"])
            if known.how is not None:
                raise Refusal("token_record_broken", seq=event["seq"])
            tokens[known.id] = known._replace(how=body["how"])
    return tokens


def _token_event(tokens, event):
    body = event["body"]
    if body["act"] == "bound":
        known = _known(tokens, event, body["id"], body["dispatch"])
        if known.agent_id is not None or known.how is not None:
            raise Refusal("token_record_broken", seq=event["seq"])
        tokens[known.id] = known._replace(agent_id=body["agent_id"])
        return
    if body["id"] in tokens:
        raise Refusal("token_record_broken", seq=event["seq"])
    for known in list(tokens.values()):
        if known.dispatch == body["dispatch"]:
            if known.how not in (None, REPLACED) or body["reissue_of"] is None or (
                    known.agent, known.phase, known.reissue_of) != (body["agent"], body["phase"], body["reissue_of"]):
                raise Refusal("token_record_broken", seq=event["seq"])
            tokens[known.id] = known._replace(how=REPLACED)
    tokens[body["id"]] = Token(body["id"], body["dispatch"], body["sha256"], body["agent"], body["phase"],
                               tuple(body["batch"]), body["model"], body["reissue_of"], None, None)


def _known(tokens, event, token, dispatch):
    known = tokens.get(token)
    if known is None or known.dispatch != dispatch:
        raise Refusal("token_record_broken", seq=event["seq"])
    return known


class Tokens:
    """The tokens of one open store."""

    def __init__(self, store, token_bytes):
        self.store = store
        self._token_bytes = token_bytes
        self._seen = 0
        self._tokens = {}
        self._caught_up()

    def _caught_up(self):
        """The tokens as of the store's last event."""
        fold(self.store.events[self._seen:], self._tokens)
        self._seen = len(self.store.events)
        return self._tokens

    def all(self):
        """Every token, in the order issued."""
        return list(self._caught_up().values())

    def open(self, phase=None):
        """The tokens whose dispatch is open, of one phase or of all."""
        return [token for token in self.all() if token.how is None and phase in (None, token.phase)]

    def of_dispatch(self, dispatch):
        """The last token of a dispatch, or the refusal of one nobody issued."""
        for token in reversed(self.all()):
            if token.dispatch == dispatch:
                return token
        raise Refusal("dispatch_unknown")

    def issue(self, agent, phase, batch, model, by, reissue_of=None):
        """A new token for a new dispatch: an `Issued`, the only time its text exists here.

        `reissue_of` names a dispatch that closed as failed, was not reissued before, and had this agent and phase; the
        batch is what is left of its batch.
        """
        tokens = self.all()
        if reissue_of is not None:
            self._check_reissue(tokens, agent, phase, batch, reissue_of)
        text = self._token_bytes(TOKEN_BYTES).hex()
        hashed = text_hash(text)
        if hashed is None or any(hmac.compare_digest(token.sha256, hashed) for token in tokens):
            raise Refusal("token_not_random")
        number = len(tokens) + 1
        made = Issued(text, cleantext.make_id("token", number), cleantext.make_id("dispatch", number))
        self.store.append("token", dict(
            id=made.token, dispatch=made.dispatch, act="issued", sha256=hashed, agent=agent, phase=phase,
            batch=list(batch), model=model, reissue_of=reissue_of, agent_id=None), by)
        return made

    def _check_reissue(self, tokens, agent, phase, batch, reissue_of):
        old = self.of_dispatch(reissue_of)
        if old.how != "failed":
            raise Refusal("reissue_not_failed")
        if any(token.reissue_of == reissue_of for token in tokens):
            raise Refusal("reissue_twice")
        if (agent, phase) != (old.agent, old.phase) or not set(batch) <= set(old.batch):
            raise Refusal("reissue_differs")

    def check(self, caller, text, phase):
        """The `Token` this signed caller may use in this phase, bound to its agent ID; every misuse has its own code."""
        if text is None or text == "":
            raise Refusal("token_missing")
        if caller.kind != "agent":
            raise Refusal("token_not_for_main")
        token = self._find(text)
        if caller.agent != token.agent:
            raise Refusal("token_other_agent", token=token.id)
        if token.agent_id is not None and caller.agent_id != token.agent_id:
            raise Refusal("token_other_agent_id", token=token.id)
        if token.how is not None:
            raise Refusal("token_closed", token=token.id, how=token.how)
        if phase != token.phase:
            raise Refusal("token_other_phase", token=token.id, phase=token.phase)
        if token.agent_id is None:
            token = self._bind(token, caller)
        return token

    def _find(self, text):
        """The token of a text; every stored hash is compared, whichever one matches."""
        hashed = text_hash(text)
        found = None
        for token in self.all():
            if hashed is not None and hmac.compare_digest(token.sha256, hashed):
                found = token
        if found is None:
            raise Refusal("token_unknown")
        return found

    def _bind(self, token, caller):
        """Tie a token to its first user, who may not be at work on another open dispatch."""
        if any(other.agent_id == caller.agent_id for other in self.open()):
            raise Refusal("agent_has_other_token", token=token.id)
        self.store.append("token", dict(
            id=token.id, dispatch=token.dispatch, act="bound", sha256=None, agent=None, phase=None, batch=None,
            model=None, reissue_of=None, agent_id=caller.agent_id), stores.by_caller(caller, token.id))
        return self._caught_up()[token.id]

    def close(self, dispatch, how, left, by):
        """End a dispatch, once: met, failed, phase_closed or given_up, with how much of its work was left."""
        token = self.of_dispatch(dispatch)
        if token.how is not None:
            raise Refusal("dispatch_closed", how=token.how)
        self.store.append("dispatch_closed", dict(
            dispatch=dispatch, token=token.id, agent=token.agent, phase=token.phase, how=how, left=left), by)

    def close_phase(self, phase, by, left=None):
        """End every open dispatch of a phase and return them; `left` is how much of each one's work was left."""
        ended = self.open(phase)
        for token in ended:
            self.close(token.dispatch, "phase_closed", (left or {}).get(token.dispatch, 0), by)
        return [token.dispatch for token in ended]
