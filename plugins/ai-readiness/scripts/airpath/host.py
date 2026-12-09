"""Which version of the host is asking, and the one that is needed (design 3; RDC-21). Its name is whatever it says it is.

The version comes out of the first message of the wire. One that is not there, or does not read as a version, is not known;
`check` refuses both that and a version below the one the probes of this plugin ran on.
"""

import datetime
import re

from readiness import rpc, schema
from readiness.refusal import Refusal

NEEDED = (2, 1, 331)
NUMBER = re.compile(r"[0-9]+")


def needed_text():
    """The version needed, as it is said."""
    return ".".join(str(number) for number in NEEDED)


def version_of(client):
    """The version a client's own account of itself gives, or None."""
    given = client.get("version") if isinstance(client, dict) else None
    return given if isinstance(given, str) and re.match(schema.RELEASE.pattern + r"\Z", given) else None


def check(version):
    """Refuse a host whose version is not known, or is below the one needed."""
    if version is None:
        raise Refusal("host_unknown")
    if tuple(int(number) for number in NUMBER.findall(re.split("[-+]", version)[0])) < NEEDED:
        raise Refusal("host_too_old", needed=needed_text(), found=version)


def now():
    """The time it is."""
    return datetime.datetime.now(datetime.timezone.utc)


class Server(rpc.Server):
    """The wire, which tells `heard` the host's version once, when the host has said who it is."""

    def __init__(self, name, version, tools, handler, heard):
        super().__init__(name, version, tools, handler)
        self._heard = heard

    def handle(self, message):
        before = self.initialized
        reply = super().handle(message)
        if self.initialized and not before:
            self._heard(version_of(message["params"].get("clientInfo")))
        return reply
