"""Whether a quick group's run may be continued into a full one, in the same store (AIR-14 at crinaro/ai-sdlc `ed1352eb`).

Continuing replays the quick run's answers under what ships now. It is refused when the store's header names a question set
or a grants file other than the one installed (the quick answers would be covered by words the person never saw), and when
the quick report is older than an import may be (`importing.MAX_AGE_DAYS`): it has passed the deletion date it gave. Each
refusal names the day the quick report was made, which its sentence prints. Pure functions of a session and its state.
"""

import datetime

from readiness import importing, runstate
from readiness.refusal import Refusal

CHANGED, TOO_OLD = "continue_changed", "continue_too_old"


def refusal(session):
    """The refusal of continuing this run now, or None: also None where there is nothing to continue."""
    if session.run is None or not runstate.quick(session.state) or not session.state.renders:
        return None
    return refused(session.run.store.header, session.parts.grants_sha256, session.parts.questions.hash,
                   session.state.rendered_on, session.today)


def refused(header, grants_sha256, questions_sha256, made_on, today):
    """The refusal for a store `header` against what ships, a quick report made on `made_on`, on `today`; or None."""
    if header["grants_sha256"] != grants_sha256 or header["questions_sha256"] != questions_sha256:
        return Refusal(CHANGED, date=made_on)
    age = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(made_on)).days
    if age > importing.MAX_AGE_DAYS:
        return Refusal(TOO_OLD, date=made_on, limit=importing.MAX_AGE_DAYS, days=age)
    return None
