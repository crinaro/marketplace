"""The one refusal type of jobsearch-browser, and the sentence every Windows `NOT READY` about an installer ends with.

The sentence names the program to restart: OpenCode when the MCP client said it is OpenCode (`mcp_loop` records `clientInfo.name` in
`CLIENT` at `initialize`) or when a script runs from OpenCode's shell tool (OPENCODE=1, anomalyco/opencode@v2.5.1
packages/core/src/tool/plugin/shell.ts:569), else the Claude app (dev 1237).

A `NOT READY` is never an empty catalog and never a silent skip: the tools stay listed and each call answers the line
(design section 4.1). Every module of this package raises a subclass of `NotReady` whose message IS that line, so the
server loop answers `str(exc)` and nothing else needs to know which module refused.

Python 3.9+, standard library only.
"""

import os

CLIENT = {"name": None}   # the MCP client's `clientInfo.name`, set once by `mcp_loop` at `initialize`


def app_name(environ=None):
    """The program a person restarts after installing something: OpenCode on OpenCode, else the Claude app."""
    env = os.environ if environ is None else environ
    return "OpenCode" if CLIENT["name"] == "opencode" or env.get("OPENCODE") == "1" else "the Claude app"


def restart_sentence(environ=None):
    return "after installing it, restart %s" % app_name(environ)


class NotReady(Exception):
    """A refusal whose message is the person-facing `NOT READY: ...` line."""


def windows(os_name=None):
    """True when `os_name` (default `os.name`) is Windows."""
    return (os_name or os.name) == "nt"


def with_restart(line, os_name=None):
    """`line` with the restart sentence on Windows (an app already running does not see a `PATH` entry an installer
    adds until it restarts, design section W.3), and unchanged elsewhere."""
    return "%s; %s" % (line, restart_sentence()) if windows(os_name) else line
