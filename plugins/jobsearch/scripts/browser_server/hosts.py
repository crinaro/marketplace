"""The manual-only boards: the channel list the refusal rule asks `board_hosts.blocked_channel` about (design-jobsearch-harness-
neutral.md section 4.5; criterion B5b of group jobsearch-0.103.0).

A `manual-candidate` channel is a site whose terms forbid automated access (ADR-037): the candidate opens it, the engine never does.
Two lists, one reader, the way `guard_board_hosts.py` reads them (that guard retires with the pane, B7, so this module restates the
reading and imports nothing from it):

  the FLOOR    the shipped catalog's entries (`channel_catalog/channel_catalog.json`, read as `channel_catalog.load_catalog` reads it): applies even to a board the candidate never adopted,
               and to a retired entry (retiring a source does not change the site's terms).
  the PROFILE  `<profile>/data/channels.jsonl`, for a board the candidate added that the catalog does not know. No profile resolves
               (most sessions): the floor alone.

FAIL CLOSED, unlike the hook, which allowed what it could not read: a catalog that cannot be read, or a profile's channels file that is
unreadable or holds a line that does not parse, raises `HostsUnreadable`, a `NotReady` whose line says so. A refusal that cannot know
the boards must not behave as if there were none. A profile with no `channels.jsonl` at all is a profile with no boards of its own.

Python 3.9+, standard library only. `load` takes its two readers as parameters so a test needs no profile.
"""

import json
import os

import _root
from browser_server.notready import NotReady

SCHEMA = 1   # `channel_catalog.SCHEMA`: restated because that module is an entry point and a package module imports none
CATALOG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "channel_catalog", "channel_catalog.json")


class HostsUnreadable(NotReady):
    """The manual-only board list cannot be read in full."""


def _floor():
    try:
        with open(os.environ.get("CLAUDESEARCH_CHANNEL_CATALOG") or CATALOG_PATH, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
        if not isinstance(doc, dict) or doc.get("channel_catalog") != SCHEMA:
            raise ValueError("not schema %d" % SCHEMA)
        return [e for e in doc["entries"] if isinstance(e, dict)]
    except Exception as exc:   # noqa: BLE001 - whatever stopped the read, the answer is the same
        raise HostsUnreadable("NOT READY: jobsearch-browser could not read the shipped board list (%s), so it cannot tell which "
                              "boards are manual-only; run /jobsearch:doctor" % type(exc).__name__)


def _profile_root():
    try:
        root = _root.profile_root()
        if _root.is_unbound(root) or not _root.looks_like_profile(root):
            return None
        return root
    except Exception:   # noqa: BLE001 - an unresolvable profile is no profile
        return None


def _profile(root):
    if root is None:
        return []
    path = os.path.join(root, "data", "channels.jsonl")
    rows = []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        raise ValueError("a row that is not an object")
                    rows.append(row)
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise HostsUnreadable("NOT READY: jobsearch-browser could not read this profile's channels (%s), so it cannot tell which "
                              "boards are manual-only; run /jobsearch:doctor" % type(exc).__name__)
    return rows


def load(floor=_floor, profile=None):
    """The floor's entries then the profile's rows, for `board_hosts.blocked_channel`. Raises `HostsUnreadable`."""
    return list(floor()) + list((profile or (lambda: _profile(_profile_root())))())
