"""Where gmail-multi's account list lives, how every reader finds it, and the migration that moves it (0.7.0).

docs/design-jobsearch-harness-neutral.md §2.4. `~/.claude/` is Claude Code's folder; an OpenCode-only or
Antigravity-only machine should not need it to hold mail addresses. The registry's home is now the FIXED path
`~/.config/gmail-multi/accounts.json`, computed from the home directory alone, on every OS.

THE RESOLVER (`candidates()`, `resolve_path()`)
  1. `GMAIL_MULTI_CONFIG`, ALONE, when it is set (the one override; nothing else is consulted);
  2. `~/.config/gmail-multi/accounts.json`;
  3. the old `~/.claude/gmail-multi/accounts.json`.
  `XDG_CONFIG_HOME` is NEVER read, on purpose: a server started by a desktop app has no shell environment, so a
  variable a terminal exports and launchd does not would split the surfaces into two homes (M-mixed-env).

THE FILE (`read_registry()`). Schema 2 is the published registry. Schema 3 is schema 2 plus `"home": "neutral"`.
A schema-3 object that carries `moved_to` is a POINTER, `{"schema": 3, "moved_to": "<absolute path>"}`, left at the
old path by the migration; a reader follows it ONCE. A chain (a pointer to a pointer), a missing target, a relative
`moved_to`, and a schema-3 object that is neither a registry nor a pointer are loud errors that name the paths. A
schema-1 file (the old shape) goes to the caller's `migrate` first. A schema newer than 3 is refused, never half-read.

THE MIGRATION (`migrate_home()`, registered as `m_0_7_0_registry_home` in `migrate.py`), PRESERVE THEN TRANSFORM:
  1. LOCK `accounts.json.lock` beside the old file, created `O_CREAT|O_EXCL` with the pid and the time; wait up to 5 s
     for another migration; a lock still held after that, or older than 60 s, is PENDING, never broken; removed in
     `finally`;
  2. RE-READ under the lock: the old path already a pointer is done; the new file already there beside a schema-2 old
     file with the SAME accounts is an interrupted run (go to 5), with DIFFERENT accounts is PENDING naming both;
  3. PRESERVE `accounts.json.pre-0.7.0` (`O_EXCL`), never overwritten: an existing one is kept only when it is a
     schema-2 registry with the same accounts, else PENDING naming it;
  4. TRANSFORM through the registry's one atomic writer (`write_registry`, handed in, because a capability module may
     not import the entry point that owns it), at schema 3;
  5. POINTER at the old path, by temp file plus rename;
  6. QUERY the success condition (the new file holds the preserved accounts and the old path points at it), PENDING
     otherwise: never a false "0 done".
A migration that cannot finish returns `(False, message)` and has changed nothing it could not undo.

Capability module: no `__main__`, nothing runs at import. Standard library only. Python 3.9+.
"""

import json
import os
import tempfile
import time

import _atomic

NEW_PARTS = (".config", "gmail-multi", "accounts.json")
OLD_PARTS = (".claude", "gmail-multi", "accounts.json")
LOCK_WAIT_SECONDS = 5.0
LOCK_STALE_SECONDS = 60.0
PRESERVED_SUFFIX = ".pre-0.7.0"


class RegistryHomeError(RuntimeError):
    """The registry cannot be read as published. The message names every path involved and the fix."""


def _home(home):
    return home or os.path.expanduser("~")


def neutral_path(home=None):
    return os.path.join(_home(home), *NEW_PARTS)


def old_path(home=None):
    return os.path.join(_home(home), *OLD_PARTS)


def override():
    """`GMAIL_MULTI_CONFIG` when it is set to something, else the empty string."""
    return os.environ.get("GMAIL_MULTI_CONFIG", "").strip()


def candidates(home=None):
    """The registry paths in resolution order, none of them probed. `XDG_CONFIG_HOME` is never read."""
    env = override()
    return [env] if env else [neutral_path(home), old_path(home)]


def resolve_path(home=None):
    """The first of `candidates()` that exists; when none does, the last (the old path), so an absent registry
    reads as it always did."""
    found = candidates(home)
    for path in found:
        if os.path.exists(path):
            return path
    return found[-1]


def write_target(home=None):
    """Where the registry's writer writes: the override, else the neutral home."""
    return override() or neutral_path(home)


def for_path(data, path, home=None):
    """`data` as it must be written to `path`: schema 3 with `"home": "neutral"` at the neutral home, unchanged
    anywhere else (an override path, a scratch file)."""
    if os.path.abspath(path) != os.path.abspath(neutral_path(home)):
        return data
    out = dict(data)
    out["schema"] = 3
    out["home"] = "neutral"
    return out


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_pointer(data):
    """A schema-3 object that carries `moved_to` is a pointer, not a registry."""
    return isinstance(data, dict) and data.get("schema") == 3 and _is_int(data.get("schema")) and "moved_to" in data


def load_object(path):
    """The JSON object at `path`, or a `RegistryHomeError` naming it."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise RegistryHomeError("Config file %s exists but cannot be read: %s\n"
                                "Fix or remove it — refusing to guess." % (path, exc))
    if not isinstance(data, dict):
        raise RegistryHomeError("Config file %s must hold a JSON object, got %s." % (path, type(data).__name__))
    return data


def pointer_target(data, path):
    """The absolute path a pointer names, or a `RegistryHomeError` when `moved_to` is not a usable one."""
    target = data.get("moved_to")
    if not isinstance(target, str) or not target.strip() or not os.path.isabs(target.strip()):
        raise RegistryHomeError("Config file %s is a pointer whose `moved_to` is not an absolute path (%r). Fix or "
                                "remove it, then run /gmail-multi:accounts." % (path, target))
    return target.strip()


def _old_shape(data):
    schema = data.get("schema")
    if "include" in data:  # retired-terms: ok
        return True
    return not (_is_int(schema) and schema >= 2)


def _checked(path, data):
    """`(data, path)` of the registry itself: a pointer followed once, the schema validated."""
    if is_pointer(data):
        target = pointer_target(data, path)
        if not os.path.exists(target):
            raise RegistryHomeError("Config file %s points to %s, which does not exist. Run /gmail-multi:accounts "
                                    "to repair it." % (path, target))
        data, path = load_object(target), target
        if is_pointer(data):
            raise RegistryHomeError("Config file %s is itself a pointer, reached from another. A pointer is "
                                    "followed once; fix it, then run /gmail-multi:accounts." % path)
    schema = data.get("schema")
    if _is_int(schema) and schema > 3:
        raise RegistryHomeError("Config file %s is registry schema %s, newer than this connector understands. "
                                "Update the gmail-multi plugin." % (path, schema))
    if schema == 3 and data.get("home") != "neutral":
        raise RegistryHomeError("Config file %s is registry schema 3 but neither a pointer (no `moved_to`) nor a "
                                "registry (no `\"home\": \"neutral\"`). Fix or remove it." % path)
    return data, path


def _moved(path, home):
    """True when a registry file is still at the OLD home, which this connector now moves."""
    return not override() and os.path.abspath(path) == os.path.abspath(old_path(home))


def _finish_quietly(migrate, home):
    """The new home is in use; if the old one still holds a registry (an interrupted move, or a surface with no
    SessionStart hook), let the migration finish. A pending answer is the hook's to report, never this read's."""
    old = old_path(home)
    try:
        if os.path.exists(old) and not is_pointer(load_object(old)):
            migrate(old)
    except (RegistryHomeError, OSError):
        pass


def read_registry(migrate, home=None):
    """`(data, path)` of the registry, or `(None, path)` when no file exists. `migrate(path)` is the caller's
    `(ok, message)` migration runner; it is called only for a file that needs one (the old shape, or a registry
    still at the old home), and a pending answer is a `RegistryHomeError` carrying its message."""
    path = resolve_path(home)
    if not os.path.exists(path):
        return None, path
    data = load_object(path)
    if not is_pointer(data) and (_old_shape(data) or _moved(path, home)):
        ok, message = migrate(path)
        if not ok:
            raise RegistryHomeError(message.strip())
        path = resolve_path(home)
        data = load_object(path)
    elif not override() and os.path.abspath(path) == os.path.abspath(neutral_path(home)):
        _finish_quietly(migrate, home)
    return _checked(path, data)


# ---------------------------------------------------------------------------------------------------------------
# The migration
# ---------------------------------------------------------------------------------------------------------------

def _pending(why, extra=""):
    return False, "  ⏳ 0.7.0 PENDING — %s.%s" % (why, extra)


def _accounts_of(data):
    accounts = data.get("accounts")
    if not isinstance(accounts, list):
        return None
    return [str(a).strip() for a in accounts if str(a).strip()]


def _read_state(path):
    """`(state, data, detail)` for the file at `path`: absent | pointer | registry2 | other | unreadable."""
    if not os.path.exists(path):
        return "absent", None, ""
    try:
        data = load_object(path)
    except RegistryHomeError as exc:
        return "unreadable", None, str(exc).splitlines()[0]
    if is_pointer(data):
        return "pointer", data, ""
    if data.get("schema") == 2 and "include" not in data:  # retired-terms: ok
        return "registry2", data, ""
    return "other", data, "schema %r" % (data.get("schema"),)


def _acquire(lock, wait, stale, clock, sleep):
    """`(fd, None)` once the lock is held, or `(None, message)` when it cannot be had. Never breaks a lock."""
    deadline = clock() + wait
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            fd = None
        except OSError as exc:
            return None, "could not create the lock %s (%s)" % (lock, exc)
        if fd is not None:
            try:
                os.write(fd, json.dumps({"pid": os.getpid(), "time": clock()}).encode("utf-8"))
            except OSError:
                pass  # the content only says who holds it; the file's existence is the lock
            return fd, None
        try:
            age = clock() - os.stat(lock).st_mtime
        except OSError:
            continue  # it vanished between the two calls: try to take it
        if age > stale:
            return None, ("the lock %s is %d s old, so a migration may have died holding it. It is never broken "
                          "automatically: delete it yourself, then restart" % (lock, age))
        if clock() >= deadline:
            return None, "another gmail server is migrating (%s is held); retry" % lock
        sleep(0.05)


def _preserve(old, old_bytes, accounts):
    """Step 3. `(True, preserved_path)` or `(False, why)`. An existing preserved copy is never overwritten."""
    preserved = old + PRESERVED_SUFFIX
    try:
        fd = os.open(preserved, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        state, data, _detail = _read_state(preserved)
        if state == "registry2" and _accounts_of(data) == accounts:
            return True, preserved
        return False, ("the preserved copy %s already exists and is not this registry's schema-2 copy; it is never "
                       "overwritten, so look at it, then delete or fix it" % preserved)
    except OSError as exc:
        return False, "could not keep a preserved copy at %s (%s)" % (preserved, exc)
    try:
        os.write(fd, old_bytes)
    finally:
        os.close(fd)
    return True, preserved


def _write_pointer(old, new):
    """Step 5: the old path becomes `{"schema": 3, "moved_to": <new>}`, by temp file plus rename."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(old), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"schema": 3, "moved_to": os.path.abspath(new)}, fh, indent=2, sort_keys=True)
            fh.write("\n")
        _atomic.replace(tmp, old)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _succeeded(old, new, accounts):
    """Step 6, queried now: `(True, "")` or `(False, why)`."""
    state, data, _d = _read_state(new)
    if state != "registry2" and not (state == "other" and data.get("schema") == 3 and data.get("home") == "neutral"):
        return False, "the new file %s does not read back as a registry" % new
    if _accounts_of(data) != accounts:
        return False, "the new file %s does not hold the preserved accounts" % new
    state, data, _d = _read_state(old)
    if state != "pointer" or data.get("moved_to") != os.path.abspath(new):
        return False, "the old path %s does not read back as a pointer to %s" % (old, new)
    return True, ""


def _pointer_done(old, pointer):
    """The old path is already a pointer: done when what it names reads as a registry, else PENDING naming both."""
    target = pointer.get("moved_to")
    if isinstance(target, str) and target.strip() and _read_state(target.strip())[0] in ("registry2", "other"):
        return True, ""
    return _pending("the old path %s is a pointer to %r, which does not read as a registry" % (old, target))


def _move(old, new, old_bytes, data, accounts, write_registry, new_state):
    """Steps 2 (the new file's side), 3, 4, 5 and 6, under the lock. `new_state` is `_read_state(new)`."""
    state, ndata, detail = new_state
    if state != "absent":
        if state == "unreadable" or _accounts_of(ndata or {}) is None:
            return _pending("the new home %s exists and cannot be read as a registry (%s); the old registry %s is "
                            "unchanged" % (new, detail or "no account list", old))
        if _accounts_of(ndata) != accounts:
            return _pending("both %s and %s hold a registry, with different accounts; no winner is guessed. Look at "
                            "both and delete the one you do not want" % (new, old))
    if state == "absent":
        ok, why = _preserve(old, old_bytes, accounts)
        if not ok:
            return _pending(why, " Nothing was moved.")
        out = dict((k, v) for k, v in data.items() if k not in ("schema", "home"))
        out["schema"], out["home"], out["accounts"] = 3, "neutral", accounts
        try:
            write_registry(out, new)
        except OSError as exc:
            return _pending("could not write %s (%s)" % (new, exc), " The old registry is unchanged.")
    try:
        _write_pointer(old, new)
    except OSError as exc:
        return _pending("could not leave the pointer at %s (%s)" % (old, exc),
                        " The new file %s is written; the next run finishes this." % new)
    ok, why = _succeeded(old, new, accounts)
    if not ok:
        return _pending("the move did not produce what it queries for (%s)" % why)
    return True, ("  registry 0.7.0: moved %d account(s) to %s; a preserved copy is at %s; a pointer is left at %s"
                  % (len(accounts), new, old + PRESERVED_SUFFIX, old))


def migrate_home(write_registry, home=None, apply_it=True, lock_wait=LOCK_WAIT_SECONDS,
                 lock_stale=LOCK_STALE_SECONDS, clock=time.time, sleep=time.sleep, on_locked=None):
    """`m_0_7_0_registry_home`: move the registry from the old home to the neutral one. Returns `(ok, message)`;
    `ok` False is PENDING and the message says why. `write_registry(data, path)` is the registry's one atomic
    writer. `GMAIL_MULTI_CONFIG` pins the registry where it is, so nothing moves. `on_locked` is called once
    the lock is held (a test seam for a second migration that starts while the first works)."""
    if override():
        return True, ""
    old, new = old_path(home), neutral_path(home)
    state, data, detail = _read_state(old)
    if state == "absent":
        return True, ""
    if state == "pointer":
        return _pointer_done(old, data)
    if state != "registry2":
        return _pending("the old registry %s is not a schema-2 registry (%s)" % (old, detail or "unreadable"),
                        " It is unchanged.")
    if not apply_it:
        return True, "  would move %s to %s" % (old, new)
    fd, why = _acquire(old + ".lock", lock_wait, lock_stale, clock, sleep)
    if fd is None:
        return _pending(why, " The registry %s is unchanged." % old)
    try:
        if on_locked is not None:
            on_locked()
        with open(old, "rb") as fh:
            old_bytes = fh.read()
        state, data, detail = _read_state(old)  # re-read under the lock
        if state == "absent":
            return True, ""
        if state == "pointer":
            return _pointer_done(old, data)
        if state != "registry2":
            return _pending("the old registry %s is not a schema-2 registry (%s)" % (old, detail or "unreadable"))
        accounts = _accounts_of(data)
        if accounts is None:
            return _pending("`accounts` in %s is not a list" % old)
        return _move(old, new, old_bytes, data, accounts, write_registry, _read_state(new))
    finally:
        os.close(fd)
        try:
            os.unlink(old + ".lock")
        except OSError:
            pass
