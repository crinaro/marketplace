"""Migration 0.103.0: `m_0_103_0_utf8_text()`, whose own docstring says what it does and why.

One module per registered migration (design-component-segmentation.md §5): listed in `registry.py`, frozen once released (§5.5).

SELF-CONTAINED, ON PURPOSE. It imports no other migration and no entry point: the set of file extensions it converts is a frozen
copy kept here (a later change to what the engine writes must never change what a released migration does), and its one write goes through
the shared atomic writer `_atomic.py`."""

import locale
import os
import _atomic

VERSION = "0.103.0"

# KEYED "0.103.0" (design-jobsearch-harness-neutral.md §W.6, criterion W6): 0.102.0 is the newest PUBLISHED jobsearch release at the branch
# base (`jobsearch--v0.102.0` is tagged), so a profile stamped "0.102.0" (or lower) fires a migration keyed "0.103.0" through pending_for()'s
# strict `<`. Re-verify the key at the moment 0.103.0 is cut. It runs LAST. The version appears literally in the module's name, its registry
# key, `_textio.read_text`'s refusal message (which names this migration) and its test.
PRE_SUFFIX = ".pre-utf8"                    # the original of a converted file is kept beside it as `<file>.pre-utf8`
# The text files the engine writes (a frozen copy, not read from the engine at run time): the markdown the person browses, the stores and the
# config, the generated pages, and the logs. Anything else (a PDF, a Word file, an image) is bytes and is never touched.
TEXT_EXTENSIONS = frozenset({".md", ".json", ".jsonl", ".txt", ".html", ".csv", ".tsv", ".yml", ".yaml", ".toml", ".log", ".ics"})
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv"})
# A file that opens with a byte-order mark names its own encoding (PowerShell's `>` and Notepad's "Unicode" write UTF-16). UTF-32 first: its mark starts
# with UTF-16's. Without this such a file "decodes" in cp1252, which accepts almost any byte, and would be rewritten as garbage (finding 2596).
MARKS = ((b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))
PENDING = "  ⏳ 0.103.0 PENDING -- %s. This runs again next session."


def _on_windows():
    return os.name == "nt"


def _text_files(profile, home):
    """The text files this run looks at, sorted: every file under the profile root (its `.jobsearch/` state folder included) and under
    the machine's own state folder `~/.claude/jobsearch/`, whose extension is in `TEXT_EXTENSIONS`. A symlink is never followed and a
    file that is itself a `.pre-utf8` copy is never a candidate (its extension is `.pre-utf8`, which is not in the set)."""
    roots, seen = [profile], {os.path.realpath(profile)}
    state = os.path.join(home, ".claude", "jobsearch")
    if os.path.isdir(state) and os.path.realpath(state) not in seen and not os.path.realpath(state).startswith(os.path.realpath(profile) + os.sep):
        roots.append(state)
    out = []
    for root in roots:
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, d)))
            for name in sorted(files):
                full = os.path.join(dirpath, name)
                if os.path.splitext(name)[1].lower() in TEXT_EXTENSIONS and not os.path.islink(full):
                    out.append(full)
    return out


def _shown(profile, path):
    """The name a message uses for a file: relative to the profile when it is inside it, else as it is."""
    rel = os.path.relpath(path, profile)
    return path if rel.startswith("..") else rel.replace(os.sep, "/")


def _classify(data, code_page):
    """`(kind, text)`: 'utf8' (it already decodes as UTF-8: leave it byte-identical), 'convert' (it decodes in the encoding its byte-order mark
    names, else in the code page that wrote it; `text` is the decoded string) or 'neither' (it decodes in neither, or holds a NUL byte with no
    mark: no text writer in a code page produces one, so decoding it would be a guess)."""
    try:
        data.decode("utf-8")
        return "utf8", None
    except UnicodeDecodeError:
        pass
    marked = next((name for mark, name in MARKS if data.startswith(mark)), None)
    if marked is None and b"\x00" in data:
        return "neither", None
    try:
        return "convert", data.decode(marked or code_page)
    except (UnicodeDecodeError, LookupError):
        return "neither", None


def _preserve(path, data):
    """Keep the original bytes as `<path>.pre-utf8`, created with O_EXCL and never over a copy already there. Returns None when the copy holds exactly
    `data` afterwards, else the reason it does not. A copy already there is the original of an earlier run that stopped part way, so it is kept as it is,
    and is accepted only when it is byte-identical to the file now (otherwise there are two originals and neither may be thrown away)."""
    copy = path + PRE_SUFFIX
    try:
        fd = os.open(copy, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    except FileExistsError:
        try:
            with open(copy, "rb") as fh:
                held = fh.read()
        except OSError as e:
            return "%s exists and cannot be read (%s)" % (os.path.basename(copy), e)
        return None if held == data else "%s already holds different bytes, and a kept original is never overwritten" % os.path.basename(copy)
    except OSError as e:
        return "the original could not be kept as %s (%s)" % (os.path.basename(copy), e)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        with open(copy, "rb") as fh:
            if fh.read() != data:
                raise OSError("the copy does not match the original")
    except OSError as e:
        try:
            os.remove(copy)             # a copy that failed its check must not pass for the true original later
        except OSError:
            pass
        return "the original could not be kept as %s (%s)" % (os.path.basename(copy), e)
    return None


def m_0_103_0_utf8_text(profile, apply_it, home=None, code_page=None):
    """0.103.0 -- the text files an earlier Windows install wrote in the Windows code page become UTF-8 (design-jobsearch-harness-neutral.md §W.6, W6).

    WHY. Before 0.103.0, jobsearch on native Windows wrote text with the machine's ANSI code page (cp1252 on an English install), because Python's default
    text encoding there is not UTF-8. From 0.103.0 every shipped read and write names UTF-8 (`_textio.py`), and `_textio.read_text` REFUSES a file that is not
    UTF-8 rather than hand back a mis-decoded string. So a file the old code wrote with a character outside ASCII would stop reading at some unrelated step.
    This converts those files once.

    WHAT IT DOES. ONLY WHEN `os.name == "nt"`; on macOS and Linux it writes nothing and returns done (their default text encoding is already UTF-8, so no such
    file exists). For each text file (extension in `TEXT_EXTENSIONS`) under the profile root and the machine's state folder `~/.claude/jobsearch/`:
      * a file that already decodes as UTF-8 is left BYTE-IDENTICAL (ASCII is UTF-8; this is the usual case, and the only one on a profile never used on Windows);
      * otherwise the original is first copied to `<file>.pre-utf8` (O_EXCL, never over a copy already there, verified byte for byte), then decoded with
        the encoding its byte-order mark names, else `locale.getpreferredencoding(False)` (the code page that wrote it), and rewritten as UTF-8 through `_atomic.py` (a line ending is kept as it was), then re-read;
      * a file that decodes in NEITHER is left untouched, and the migration returns PENDING naming it, never "0 done".

    ⭐ PRESERVE, THEN TRANSFORM, THEN QUERY. Nothing is rewritten before its original is kept and checked; the success condition is what the disk says after the
    write (the file reads as UTF-8 and holds exactly the decoded text), not that the write returned. IDEMPOTENT: a converted file is UTF-8 now, so a second run
    changes nothing and says nothing. Gmail-multi needs no such migration (its registry is ASCII JSON).

    `home` and `code_page` are TEST SEAMS (real runs read `$HOME` and the locale). Returns `(done, message)`."""
    if not _on_windows():
        return True, ""
    home = home or os.path.expanduser("~")
    code_page = code_page or locale.getpreferredencoding(False)
    convert, stuck, problems = [], [], []                   # (path, data, text) to convert; undecodable paths; (path, reason) for what could not be done
    for path in _text_files(profile, home):
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError as e:
            problems.append((path, "cannot be read (%s)" % e))
            continue
        kind, text = _classify(data, code_page)
        if kind == "convert":
            convert.append((path, data, text))
        elif kind == "neither":
            stuck.append(path)
    if not apply_it:
        if not convert and not stuck and not problems:
            return True, ""
        bits = ["would convert %d text file(s) from the %s code page (or UTF-16) to UTF-8 (each original is kept as <file>%s)" % (len(convert), code_page, PRE_SUFFIX)]
        if stuck or problems:
            bits.append("%d file(s) could not be converted: %s" % (len(stuck) + len(problems), ", ".join(_shown(profile, p) for p in stuck + [p for p, _r in problems])))
        return True, "  " + "; ".join(bits)
    done = 0
    for path, data, text in convert:
        why = _preserve(path, data)
        if why:
            problems.append((path, why + ", so NOTHING was written to it"))
            continue
        try:
            _atomic.write_text(path, text)
            with open(path, "rb") as fh:
                written = fh.read()
            if written != text.encode("utf-8"):
                raise OSError("what was written does not read back as the converted text")
        except (OSError, UnicodeError) as e:
            problems.append((path, "the conversion failed (%s); the original is kept as %s%s" % (e, os.path.basename(path), PRE_SUFFIX)))
            continue
        done += 1
    if stuck or problems:
        named = ["%s (decodes as neither UTF-8 nor %s; left as it is)" % (_shown(profile, p), code_page) for p in stuck]
        named += ["%s (%s)" % (_shown(profile, p), r) for p, r in problems]
        head = ("%d text file(s) converted to UTF-8" % done) if done else "nothing converted"
        return False, PENDING % ("%s, but %d file(s) could not be: %s. Until then the engine refuses to read them, naming each"
                                 % (head, len(named), "; ".join(named)))
    if not done:
        return True, ""
    return True, ("  ✅ UTF-8 text (0.103.0) -- %d text file(s) that were not UTF-8 (written on Windows in the %s code page, or in UTF-16) were converted to UTF-8; "
                  "each original is kept beside it as <file>%s." % (done, code_page, PRE_SUFFIX))
