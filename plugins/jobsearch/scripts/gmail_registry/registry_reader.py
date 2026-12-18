"""gmail-multi's registry, READ-ONLY (dev #469; schema 3 and the pointer, dev 1224): a strict parser of the
published account list and the rule for where it lives. Moved out of `mail_client.py` unchanged by
split_module.py, which re-exports every name here; callers keep importing them from `mail_client`.
Needs only `json` and `os`: it never writes the registry and reads no profile."""

import json
import os


# Schemas the reader accepts (docs/design-jobsearch-harness-neutral.md section 2.4). 2 is the
# published registry; 3 is schema 2 plus `"home": "neutral"`, and is also the shape of the POINTER a
# gmail-multi migration leaves at the old path: `{"schema": 3, "moved_to": "<absolute path>"}`.
# Schema 1 is the bounded `RegistryPending` window and is not in this tuple.
REGISTRY_SCHEMAS = (2, 3)


class RegistryError(RuntimeError):
    """gmail-multi's registry cannot be used: the file is absent, unreadable, not a JSON object,
    or not schema 2 with a list of address strings. The message names the path and the fix."""


class RegistryPending(RuntimeError):
    """The registry is still schema 1 (no `schema` key, or `schema: 1`): gmail-multi has not
    migrated it yet. A distinct type — NOT a RegistryError — because it is a bounded window
    (the plugins update in either order), not a broken file; callers choose their own bounded
    behaviour for it and are always loud. `declared_accounts()` attaches the profile's declared
    list as `.declared`, which is what the bounded old rule scopes to."""

    declared = ()


def registry_candidates():
    """The registry paths in resolution order (design section 2.4), none of them probed:
    `GMAIL_MULTI_CONFIG` alone if set (it is the one override and nothing else is consulted), else the
    fixed neutral home `~/.config/gmail-multi/accounts.json`, then the old
    `~/.claude/gmail-multi/accounts.json`. `XDG_CONFIG_HOME` is NEVER read: a desktop-started process
    has no shell environment, so a variable a terminal exports would split the surfaces into two homes.
    Resolved per call (HOME can change in a test)."""
    env = os.environ.get("GMAIL_MULTI_CONFIG", "").strip()
    if env:
        return [env]
    home = os.path.expanduser("~")
    return [os.path.join(home, ".config", "gmail-multi", "accounts.json"),
            os.path.join(home, ".claude", "gmail-multi", "accounts.json")]


def registry_path():
    """Where gmail-multi's registry lives: the first of `registry_candidates()` that exists. When none
    exists it is the OLD path, so an absent registry reads as it always did (and a pointer or schema-2
    file at the old path is found, then followed by `registry_accounts`)."""
    candidates = registry_candidates()
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[-1]


def _is_pointer(data):
    """A schema-3 object that carries `moved_to` is a pointer, not a registry."""
    return (data.get("schema") == 3 and not isinstance(data.get("schema"), bool)
            and "moved_to" in data)


def _pointer_target(data, path):
    """`moved_to` when `data` is a schema-3 pointer, None when it is a registry; a RegistryError when
    the pointer is not usable (not a non-empty absolute path)."""
    if not _is_pointer(data):
        return None
    target = data["moved_to"]
    if not isinstance(target, str) or not target.strip() or not os.path.isabs(target.strip()):
        raise RegistryError("gmail-multi's registry at %s is a pointer whose `moved_to` is not an "
                            "absolute path (%r). Fix or remove it, then run /gmail-multi:accounts."
                            % (path, target))
    return target.strip()


def _load_registry_object(path, searched=None):
    """Read `path` as a JSON object or raise `RegistryError` naming the path. `searched` is every path
    consulted so far, so an absent registry names all of them."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        named = " and ".join(searched or [path])
        raise RegistryError("gmail-multi's registry was not found at %s. gmail-multi creates it "
                            "when you add an account: run /gmail-multi:accounts." % named)
    except (OSError, ValueError) as exc:
        raise RegistryError("gmail-multi's registry at %s cannot be read (%s: %s). Fix or remove "
                            "it, then run /gmail-multi:accounts." % (path, type(exc).__name__, exc))
    if not isinstance(data, dict):
        raise RegistryError("gmail-multi's registry at %s is not a JSON object (it is %s). Fix it, "
                            "then run /gmail-multi:accounts." % (path, type(data).__name__))
    return data


def registry_accounts(path=None):
    """The addresses in gmail-multi's registry: a STRICT parser of schemas 2 and 3 (marketplace
    ADR-004, `plugins/gmail-multi/.claude-plugin/plugin.json` `metadata.provides`). READ-ONLY: this
    module never writes the registry.

    A schema-3 POINTER `{"schema": 3, "moved_to": "<absolute path>"}` (what gmail-multi leaves at the
    old home when it moves the registry) is followed ONCE; the file it names must be a registry, never
    another pointer, so a loop or a chain cannot run on. A pointer to a missing file, to a pointer, or
    with no usable `moved_to` is a `RegistryError` naming both paths.

    Raises `RegistryError` when the file is absent, unreadable, not a JSON object, carries a schema
    other than 1, 2 or 3, or holds an `accounts` that is not a list of non-empty strings.
    Raises `RegistryPending` on schema 1 (no `schema` key, or `schema: 1`). Never returns a
    guess: an unreadable registry must not read as an empty one."""
    if path:
        searched = [path]
    else:
        searched = registry_candidates()
        path = registry_path()
    data = _load_registry_object(path, searched)
    target = _pointer_target(data, path)
    if target is not None:
        try:
            data = _load_registry_object(target)
        except RegistryError as exc:
            if not os.path.exists(target):
                raise RegistryError("gmail-multi's registry at %s points to %s, which does not exist. "
                                    "Run /gmail-multi:accounts to repair it." % (path, target))
            raise RegistryError("gmail-multi's registry at %s points to %s: %s" % (path, target, exc))
        if _is_pointer(data):
            raise RegistryError("gmail-multi's registry at %s points to %s, which is itself a pointer. "
                                "A pointer is followed once; fix it, then run /gmail-multi:accounts."
                                % (path, target))
        path = target
    schema = data.get("schema", 1)
    if schema == 1 and not isinstance(schema, bool):
        raise RegistryPending("gmail-multi's registry at %s is still schema 1 — gmail-multi has "
                              "not migrated it yet (it does at its next session start)." % path)
    if schema not in REGISTRY_SCHEMAS or isinstance(schema, bool):
        raise RegistryError("gmail-multi's registry at %s declares schema %r; this jobsearch "
                            "reads schemas 2 and 3. Update the older of the two plugins."
                            % (path, schema))
    accounts = data.get("accounts")
    if (not isinstance(accounts, list)
            or not all(isinstance(a, str) and a.strip() for a in accounts)):
        raise RegistryError("gmail-multi's registry at %s has an `accounts` that is not a list of "
                            "addresses. Fix it, then run /gmail-multi:accounts." % path)
    return [a.strip() for a in accounts]
