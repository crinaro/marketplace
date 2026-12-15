"""Which name of a file may be said or shown: one test for a result, a stored row and a page (AI-SDLC reviews 406 F1, 408 M1,
410 F2).

A name can say something, and the person has not agreed to Claude seeing it. A file is named only if the latest consent of
the open assessment lists it, if its name is one this plugin gives or one of the system's fixed ones (`purge.sayable`), or if
it is refused by one of `NAMED_ALWAYS`, each of which names a fixed name the app or git reads: an instruction file
(`consent.listing` says so), an ignore file below the assessment folder, or one of the project's two settings files. A row
stored by 0.1.0 may still carry a name: it is read through this test, and the store is never rewritten.
"""

from readiness import names, purge

NAMED_ALWAYS = ("instruction_name", "nested_ignore", "settings_unreadable")
NOT_NAMED = ("not named; only these are: files you agreed to, once the assessment is open; names this plugin gives, or "
             "fixed ones the system gives; names like those the app or git takes instructions from")


def agreed_names(state):
    """The shown names of the files the latest consent of `state` lists; none for no state."""
    if state is None or not state.consents:
        return frozenset()
    return frozenset(names.shown(item["name"]) for item in state.consents[-1].files)


def may_name(state, name, code=None):
    """Whether a shown name may be said: agreed to in `state` (None before the assessment is open), ours, or carried by
    a refusal of one of `NAMED_ALWAYS`."""
    return code in NAMED_ALWAYS or name in agreed_names(state) or purge.sayable(name)
