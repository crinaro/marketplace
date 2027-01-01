"""In OpenCode, the proof that the person was asked before a report is filed (dev 1290).

The plugin's OpenCode loader asks, and OpenCode goes on without a plugin it could not load, saying so only in its log. So the loader sets
`PROOF` in the environment of a command the person allowed, and `report.py file` stops without it. Claude Code has its own hook.
"""
import os

from records.words import Stop

PROOF = "ARCHITECTURE_STUDIO_OPENCODE_ASKED"   # the OpenCode registry's `guard.proof`; a maintainers' test holds the two equal


def check(env=None):
    """None to go on, or a Stop when OpenCode started this and nobody was asked."""
    env = os.environ if env is None else env
    if env.get("OPENCODE") == "1" and not env.get("CLAUDECODE") and env.get(PROOF) != "1":
        raise Stop("refused", "NOT FILED: OpenCode started this without asking the person, so architecture-studio is probably not loaded in this "
                              "session. Quit OpenCode, open it again and check that typing /architecture-studio lists its commands, then try again.")
