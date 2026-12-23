#!/usr/bin/env python3
"""Text and stdio portability for jobsearch's shipped scripts (design-jobsearch-harness-neutral.md section W.6, W1).

WHY. On native Windows, Python's text files and standard streams use the ANSI code page unless told otherwise
(`sys.stdin` and every text writer use cp1252, measured by probe PW3, run 50671344895), and a text write turns `\\n`
into `\\r\\n` unless `newline="\\n"` is named, even under `PYTHONUTF8=1`. `Path.write_text` has no `newline`
parameter before Python 3.10 and the floor here is 3.9. So every shipped text file operation names its encoding and
its line ending, and this module holds the two that are not an `open()` call:

  reconfigure_stdio()  the first act of every hook and MCP server entry point: stdin, stdout and stderr to UTF-8 with
                       `newline="\\n"`, each keeping the error handler it already had
  write_text(path, text)  `Path.write_text` with both named
  read_text(path)      a UTF-8 read that REFUSES a file that is not UTF-8, naming it, instead of handing back a
                       mis-decoded string (a Windows install's own earlier files are in its code page; migration
                       m_0_103_0_utf8_text converts them and keeps the original as `<path>.pre-utf8`)

On macOS none of this changes a stored byte: the default text encoding there is already UTF-8 and `\\n` is already
the line ending. `check_text_io.py` is the gate that keeps every site honest; it needs this file to exist and
`reconfigure_stdio` to touch all three streams. Each plugin keeps its OWN copy (never shared across plugins).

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
            "NOT READY: %s is not UTF-8 text; jobsearch's migration m_0_103_0_utf8_text converts it (it keeps the "
            "original as %s.pre-utf8)" % (path, path)) from e
