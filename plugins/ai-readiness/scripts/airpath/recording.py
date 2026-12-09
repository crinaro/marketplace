"""One run in hand: its store, the order of work over it, its tokens and its counts (design 5.2, 5.5, 7.3).

`Run.record` is the only way anything is recorded. An event is tried on the order of work first, then written, then applied, so
nothing that would be refused is ever in the store; after it come the events the helper itself owes (a dispatch that is over,
what a role that was given up leaves, the counts at a phase's close). Whatever the store writes by itself is taken in the same
way, so the state is always the fold of the whole file.
"""

from readiness import counters, dispatches, phases, schema, tokens
from readiness import store as stores
from readiness.refusal import Refusal

NO_LINK = "0" * 64


class Run:
    """An open run. `table` is the grants as JSON; `models` the model each agent asks for."""

    def __init__(self, store, table, plan, models, now, token_bytes):
        self.store = store
        self.models = models
        self._now = now
        self._token_bytes = token_bytes
        self.flow = phases.play(store.events, table, plan)
        self.tokens = tokens.Tokens(store, token_bytes)
        self.counters = counters.Counters(store, table["tools"])

    @property
    def state(self):
        return self.flow.state

    def moment(self):
        """The time of an event made now."""
        return stores.moment(self._now())

    # recording

    def catch_up(self):
        """Take in every event the store has and the order of work has not."""
        for event in self.store.events[self.flow.state.seq:]:
            self.flow.apply(event)

    def tried(self, events, by):
        """The flow these events would give, in order, or the refusal; nothing is written."""
        self.catch_up()
        flow = self.flow
        for at, (kind, body) in enumerate(events):
            event = schema.make_event(flow.state.seq + 1, self.moment(), kind, by, NO_LINK, body)
            flow = flow.apply(event) if at else flow.tried(event)
        return flow

    def record(self, kind, body, by):
        """One event, and what follows from it."""
        return self.record_all([(kind, body)], by)[0]

    def record_all(self, events, by):
        """Several events of one call: all of them tried before the first is written."""
        self.tried(events, by)
        before = self.flow.phase
        made = [self._write(kind, body, by) for kind, body in events]
        self._follow(before)
        return made

    def _write(self, kind, body, by):
        event = self.store.append(kind, body, by)
        self.catch_up()
        return event

    def _follow(self, before):
        """The helper's own events, until it owes none; then the counts, when a phase has closed."""
        owed = dispatches.pending(self.flow)
        while owed:
            self.tried(owed[:1], schema.no_caller())
            self._write(owed[0][0], owed[0][1], schema.no_caller())
            owed = dispatches.pending(self.flow)
        if self.flow.phase != before:
            self.counters.flush(before)
            self.catch_up()

    def refused(self, refusal, by, tool=None, dispatch=None):
        """Record or count a refused call. What the refusal names is kept only when it is in this run."""
        named = refusal.detail.get("finding")
        self.counters.refused(refusal.code, by, tool, self.flow.phase, named if named in self.state.findings else None,
                              dispatch if dispatch in self.state.dispatches else None)
        self.catch_up()

    # tokens

    def check_token(self, caller, text):
        """The token this caller may use now, bound to it at its first use, and its dispatch still open (5.2)."""
        self.catch_up()
        token = self.tokens.check(caller, text, self.flow.phase)
        self.catch_up()
        dispatch = self.state.dispatches[token.dispatch]
        if dispatch.token != token.id:
            raise Refusal("token_closed", token=token.id, how="replaced")
        return token

    def issue(self, agent, by, missing_model=False):
        """A token for the first dispatch due of an agent, as `tokens.Issued`: the only time its text exists here."""
        text, sha256 = self._new_token()
        return self._issued(text, dispatches.issue(self.flow, agent, sha256, self.models, missing_model), by)

    def try_again(self, dispatch, by, last_call=None, missing_model=False):
        """A fresh token for a dispatch that failed twice, when the person says to try again."""
        text, sha256 = self._new_token()
        return self._issued(text, dispatches.try_again(self.flow, dispatch, sha256, self.models, self.moment(), last_call,
                                                       missing_model), by)

    def close_failed(self, dispatch, by, last_call=None):
        """Close the dispatch the host reports as over, with something left: once for each dispatch."""
        return self.record("dispatch_closed", dispatches.close_failed(self.flow, dispatch, self.moment(), last_call), by)

    def _new_token(self):
        self.catch_up()
        text = self._token_bytes(tokens.TOKEN_BYTES).hex()
        sha256 = tokens.text_hash(text)
        if sha256 is None or any(token.sha256 == sha256 for token in self.state.tokens.values()):
            raise Refusal("token_not_random")
        return text, sha256

    def _issued(self, text, body, by):
        self.record("token", body, by)
        return tokens.Issued(text, body["id"], body["dispatch"])
