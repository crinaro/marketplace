"""The helper: a local server on standard input and output, one session to a process (design 3).

It touches nothing of the person's until `look` is called and approved. Before it reads a byte of input it asks macOS which
permissions it already has, keeps four variables and empties the rest, and bars network and program events. Python is given
no error output, and whatever goes wrong ends in a fixed code.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILED = 3

sys.stderr = None
sys.path.insert(0, HERE)
try:
    import datetime
    import json
    import platform
    import secrets

    from reach import guard, mac, rpc, tools
except BaseException:
    tools = None


def facts(environ):
    """What the helper learns at its start; the guard is on when it returns."""
    with open(os.path.join(os.path.dirname(HERE), ".claude-plugin", "plugin.json"), encoding="utf-8") as shipped:
        manifest = json.load(shipped)
    on_mac = sys.platform == "darwin"
    known = {
        "version": manifest["version"], "email": manifest["author"]["email"], "system": sys.platform,
        "macos": platform.mac_ver()[0] if on_mac else "",
        "permissions": mac.permissions() if on_mac else {}, "placeholders_off": mac.placeholders_off() if on_mac else False,
    }
    known["environment"] = guard.begin(environ)
    return known


def now():
    """The time, as the report prints it."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def main():
    if tools is None:
        return FAILED
    try:
        held = tools.Tools(facts(os.environ), now, secrets.token_bytes, os.path.realpath)
        server = rpc.Server("helper", held.facts["version"], tools.specs(), held.call)
        held.client = lambda: server.client
        return rpc.serve(server, sys.stdin.buffer, sys.stdout.buffer)
    except BaseException:
        return FAILED


if __name__ == "__main__":
    sys.exit(main())
