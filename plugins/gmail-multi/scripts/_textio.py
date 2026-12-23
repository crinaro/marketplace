#!/usr/bin/env python3
"""Text and stdio portability for gmail-multi's shipped scripts (design-jobsearch-harness-neutral.md section W.6, W1).

WHY. On native Windows, Python's text files and standard streams use the ANSI code page unless told otherwise
(`sys.stdin` and every text writer use cp1252, measured by probe PW3, run 50671344895), and a text write turns `\\n`
into `\\r\\n` unless `newline="\\n"` is named, even under `PYTHONUTF8=1`. `Path.write_text` has no `newline`
parameter before Python 3.10 and the floor here is 3.9. The MCP server reads JSON-RPC requests from stdin, so a draft
body holding a non-ASCII letter would arrive mis-decoded. So every shipped text file operation names its encoding and
its line ending, and this module holds the ones that are not an `open()` call:

  reconfigure_stdio()  the first act of the MCP server and of every hook entry point: stdin, stdout and stderr to
                       UTF-8 with `newline="\\n"`, each keeping the error handler it already had
  write_text(path, text)  `Path.write_text` with both named
  read_text(path)      a UTF-8 read that REFUSES a file that is not UTF-8, naming it, instead of handing back a
                       mis-decoded string

gmail-multi's stored data needs no conversion: its registry is JSON written with the default `ensure_ascii=True`, so
it is ASCII. On macOS none of this changes a stored byte. `plugins/jobsearch/scripts/check_text_io.py` is the gate that
keeps every site honest. This plugin keeps its OWN copy of the module (never shared across plugins).

Core module: standard library only. Python 3.9+.
"""

import sys



class NotUtf8Text(ValueError):
    """A file that was meant to be UTF-8 text is not. The message names the file and the way out."""


def reconfigure_stdio():
    """stdin, stdout and stderr to UTF-8 with `\\n` line endings, keeping each stream's own error handler.

    A stream that cannot be reconfigured (replaced by a test harness, closed, or not a text stream) is left as it is.
    Call it once, before anything is read or written: Python refuses to change the encoding of a stream that has
    already been read."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if not hasattr(stream, "reconfigure"):
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict", newline="\n")
        except (ValueError, OSError):
            pass


def write_text(path, text):
    """Write `text` to `path` as UTF-8 with `\\n` line endings; returns the number of characters written."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        return fh.write(text)


def read_text(path):
    """Read `path` as UTF-8 text (universal newlines on read). Raises NotUtf8Text, naming the file, when it is not."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except UnicodeDecodeError as e:
        raise NotUtf8Text(
            "NOT READY: %s is not UTF-8 text; re-save it as UTF-8 (gmail-multi writes only ASCII JSON, so a file "
            "that is not UTF-8 was written by something else)" % path) from e
