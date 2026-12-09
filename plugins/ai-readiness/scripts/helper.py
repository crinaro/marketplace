"""The helper: a local server on standard input and output, one session to a process (design 3, 3.5, 5.1).

It starts on any folder and any system and touches nothing until `start` is called. Its own folder is its one path entry,
everything it needs is imported before the environment is emptied and network and process events are barred, and whatever
goes wrong ends in a fixed code: a call that fails is answered with one, and a program that cannot go on exits with one.
Python is given no error output, so nothing is ever written there.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILED = 3
SERVER_NAME = "helper"

sys.stderr = None
sys.path.insert(0, HERE)
try:
    import secrets
    import time

    from airpath import agenttools, coordinatortools, host, opening, persontools, reporttools, scantable, session
    from readiness import guardrail, portable, rpc, schema
except BaseException:
    session = None

FOLDER_NAME = "ai-readiness"
MARK = "readiness-file/1 ai-readiness"


def make(environ):
    """The session and the wire it answers on; nothing is opened but what ships."""
    parts = session.shipped()
    held = session.Session(environ, parts, [agenttools.TOOLS, reporttools.TOOLS, coordinatortools.tools(),
                                            persontools.tools()],
                           host.now, time.monotonic, secrets.token_bytes, lines=reporttools.owed_lines(parts))
    if (opening.FOLDER_NAME, schema.MARK + parts.grants.plugin) != (FOLDER_NAME, MARK):
        raise ValueError("the hook and the helper name one folder")

    def heard(version):
        held.host = version

    return host.Server(SERVER_NAME, parts.version, held.specs(), held.call, heard)


def main():
    if session is None:
        return FAILED
    try:
        environ = guardrail.begin(os.environ, extra=(scantable.MOVED,))
        reader, writer = portable.here().byte_streams()
        return rpc.serve(make(environ), reader, writer)
    except BaseException:
        return FAILED


if __name__ == "__main__":
    sys.exit(main())
