"""Migration 0.104.0: `m_0_104_0_writing_voice()`, whose own docstring says what it does and why.

One module per registered migration (design-component-segmentation.md §5): listed in `registry.py`, frozen once released (§5.5). Frozen means self-contained: this module does not import `voice/` or `letters/`; it carries its OWN copy
of the hash of what an entry sends (`voice/enforce.py` `text_sha`, as it reads at 0.104.0). Its record, `archive/migrations/0.104.0/waiting.json`, and `voice/enforce.py`'s reading of it are one contract, held by
`tests/test_migrate_0_104_0_writing_voice.py`."""

import hashlib
import json
import os
import re
import shutil

import _atomic
import _tree
from migrations.support_config import _load_config, _rewrite_config

VERSION = "0.104.0"


# KEYED "0.104.0" (docs/design-jobsearch-writing-voice.md §5; docs/groups/jobsearch-0.104.0.md; dev 1260) -- 0.103.2 is the newest jobsearch release at the branch base and 0.103.3 lands before this. A profile stamped below "0.104.0"
# fires it through pending_for()'s strict `<`. It runs LAST among the migrations; it needs no pin (an older engine on the same profile is seen by the check itself, as engine skew, and its drafts get notes).
ARCHIVE_DIR = ("archive", "migrations", VERSION)
OLD_TARGET, NEW_TARGET = 320, 250
KEY = "cover_letter_target_body_words"
FILES = (("drafts", "drafts"), ("letters", "cover_letters"))           # the record's list -> the `_tree` key of the file it is read from
_ENTRY_RE = re.compile(r"^##\s+(.+?)$(.*?)(?=^##\s|\Z)", re.M | re.S)
_SUBJECT_RE = re.compile(r"^\*\*Subject:\*\*\s*(.+?)\s*$", re.M | re.I)
_PENDING = "  ⏳ 0.104.0 PENDING -- %s. This runs again next session."


def _text_sha(raw):
    """The hash of what an entry sends: its subject line and every quoted line, in order."""
    m = _SUBJECT_RE.search(raw)
    lines = ["Subject: " + (m.group(1) if m else "")]
    for line in raw.splitlines():
        lines.append(line.lstrip()[1:].strip() if line.lstrip().startswith(">") else "")
    return hashlib.sha256(re.sub(r"\n{2,}", "\n\n", "\n".join(lines)).strip().encode("utf-8")).hexdigest()


def _entries(text):
    """`[{"heading", "sha256"}]` for every entry of `text` with a quoted body. One already sent is recorded too: nothing checks it again, and leaving it out would need a second copy of the rule for what counts as sent."""
    return [{"heading": m.group(1).strip(), "sha256": _text_sha(m.group(0))} for m in _ENTRY_RE.finditer(text)
            if any(line.lstrip().startswith(">") for line in m.group(0).splitlines())]


def _record_waiting(profile, apply_it):
    """Step 1: `(done, message)`. The first record is kept: a later run must not excuse a text written since."""
    path = os.path.join(profile, *ARCHIVE_DIR, "waiting.json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if data["version"] != VERSION or not all(isinstance(data[name], list) for name, _key in FILES):
                raise ValueError("not a 0.104.0 record")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return False, _PENDING % ("archive/migrations/0.104.0/waiting.json exists and cannot be read (%s), so it was not changed" % exc)
        return True, ""
    record = {"version": VERSION}
    for name, key in FILES:
        source = _tree.path(profile, key)
        try:
            with open(source, encoding="utf-8") as fh:
                record[name] = _entries(fh.read())
        except FileNotFoundError:
            record[name] = []
        except (OSError, UnicodeDecodeError) as exc:
            return False, _PENDING % ("%s cannot be read (%s), so the texts already waiting were not recorded and nothing was written" % (os.path.relpath(source, profile), exc))
    n = len(record["drafts"]) + len(record["letters"])
    if not n:
        return True, ""
    if not apply_it:
        return True, "  would record %d text(s) already written, so the new wording rules are advice for them until you edit one" % n
    try:
        _atomic.write_json(path, record)
    except OSError as exc:
        return False, _PENDING % ("archive/migrations/0.104.0/waiting.json could not be written (%s)" % exc)
    return True, "  ✅ writing voice — %d text(s) already written keep going out as they are: the new wording rules are advice for them until you edit one" % n


def _shorten_letters(profile, apply_it):
    """Step 2: `(done, message)`. The old default becomes the new one; a number the person chose is left and named."""
    path, cfg, err = _load_config(profile)
    if err:
        return False, _PENDING % ("config.json cannot be read (%s), so the cover-letter length was not looked at" % err)
    writing = cfg.get("writing") if isinstance(cfg, dict) else None
    value = writing.get(KEY) if isinstance(writing, dict) else None
    if value is None or value == NEW_TARGET:
        return True, ""
    if type(value) is not int or value != OLD_TARGET:
        return True, "  writing.%s stays %s, the value you set (the new default is %d words)" % (KEY, json.dumps(value), NEW_TARGET)
    if not apply_it:
        return True, "  would change writing.%s from %d (the old default) to %d" % (KEY, OLD_TARGET, NEW_TARGET)
    kept = os.path.join(profile, *ARCHIVE_DIR, "config.json")
    if not os.path.exists(kept):
        try:
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            shutil.copy2(path, kept + ".tmp")
            with open(path, "rb") as a, open(kept + ".tmp", "rb") as b:
                if a.read() != b.read():
                    raise OSError("the copy differs from the original")
            _atomic.replace(kept + ".tmp", kept)
        except (OSError, shutil.Error) as exc:
            return False, _PENDING % ("config.json could not be preserved to archive/migrations/0.104.0/ (%s); it was not changed" % exc)
    writing[KEY] = NEW_TARGET
    try:
        _rewrite_config(path, cfg)
    except OSError as exc:
        return False, _PENDING % ("config.json could not be written (%s)" % exc)
    return True, ("  ✅ cover letters — the target is now %d words (it was %d, the old default); set writing.%s back to %d to keep the longer letter\n"
                  "     the original is kept at archive/migrations/0.104.0/config.json" % (NEW_TARGET, OLD_TARGET, KEY, OLD_TARGET))


def m_0_104_0_writing_voice(profile, apply_it):
    """0.104.0 -- messages and letters are held to one writing check (dev 1260; docs/design-jobsearch-writing-voice.md §5).

    From 0.104.0 a draft or letter with a refused word, a dash, a stock phrase or too many words is not staged or rendered. A text written before that must still go out, and the default letter target is shorter.

    WHAT IT DOES, IN THIS ORDER
      1. RECORD: `archive/migrations/0.104.0/waiting.json`, `{"version", "drafts": [{"heading", "sha256"}], "letters": [...]}`, the heading and the hash of what it sends for every entry of the drafts file and the cover-letters file that has a
         quoted body. `voice/enforce.py` gives a text whose heading and hash are both here notes in place of the new refusals, and keeps its old paragraph numbering; one edited character ends that. The FIRST record is kept by a later run.
      2. PRESERVE, THEN TRANSFORM: when `writing.cover_letter_target_body_words` is still 320, the old default, `config.json` is copied byte for byte to `archive/migrations/0.104.0/config.json` and the value becomes 250. Any other value
         is the person's and is left, and said. An absent key stays absent.
    No draft and no letter is changed.

    IDEMPOTENT: a second run finds the record and the new value and writes nothing. UNDO: restore `config.json`; delete the record. `apply_it` False writes nothing and says what it would do. Returns `(done, message)`; a refusal is
    `(False, "  ⏳ 0.104.0 PENDING -- <reason>. ...")`, offered again next session, and while it is pending every finding is a note."""
    done_a, msg_a = _record_waiting(profile, apply_it)
    done_b, msg_b = _shorten_letters(profile, apply_it)
    return done_a and done_b, "\n".join(m for m in (msg_a, msg_b) if m)
