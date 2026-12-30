"""engine_ids: is this `asks.jsonl` id one the ENGINE mints? (dev #1247 / public #353).

`check_sections.py` judges the wording of an ask a person or a session wrote: it must read as a question or an
imperative, carry the right `kind`, and not repeat a role row or a commitment. A row the engine writes is keyed and
de-duplicated by its producer, and no session can reword it, so a finding on one can never be cleared. Such a row is
recognised by its id alone and left out of those rules. A new producer adds its id here; `tests/test_check_sections.py`
runs each producer's real output through the gate, so a producer this list misses is a red test.

A suggestion (`record.py suggest`, ids `suggest-...`) is NOT listed: its question is written by the session.
Capability module of `check_sections.py`. Python 3.9+, standard library only."""

from ats_mail import ask_digest as _digest

PREFIXES = (
    "ask-ats-status-conflict-",         # reconcile.status_conflict_ask_id
    "ask-ats-empty-phrase-classes-",    # reconcile.empty_phrase_classes_ask_id
    "ask-sibling-",                     # reach.asks.sibling_id
    "ask-contact-",                     # reach.asks.contact_ask_id
    "ats-proposals-",                   # ats_finder.ASK_PREFIX
    "channel-catalog:",                 # channel_catalog.ASK_PREFIX
    "source-adopt:",                    # channel_catalog.ADOPT_ASK_PREFIX
    "source-notice:",                   # init_profile.py and migration 0.96.0
    "letter-stopped:",                  # letters.stop_asks
    "mailbox-unregistered:",            # migration 0.63.0
    "resume-word-edited:",              # presence.changes.WORD_EDITED_ASK
)

IDS = frozenset((
    "ask-posting-fetch-auto",           # browser_fallback.fetch_notice.NOTICE_ID
    "system-engine-purity",             # check_engine_purity.ASK_ID
    "system-application-endings",       # migration 0.48.0
    "system-linkedin-quota-unreadable", # migration 0.54.0
    "set-compensation-currency",        # migration 0.67.0
    "legacy-placeholders-unfixed",      # migration 0.76.1
    "system-board-schedule-unreadable", # migration 0.78.0
    "letter-guide-candidate",           # migration 0.95.0
    "jd-url-not-a-posting",             # migration 0.96.0
    "plays-reordered",                  # migrations 0.96.0 and 0.97.0
    "plays-not-reordered",
    "system-plays-kept",                # migration 0.97.0
    "system-cadence-messages",
    "system-cadence-schedule",
))


def is_engine_ask(ask_id):
    """True for an id the engine minted: the ATS sweep's digest ids, or one of `PREFIXES` / `IDS`."""
    text = str(ask_id or "")
    return text in IDS or text.startswith(PREFIXES) or _digest.is_digest_id(text)
