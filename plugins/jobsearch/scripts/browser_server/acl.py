"""Owner-only access for the saved sign-in (design-jobsearch-harness-neutral.md section 4.3, section W.2; criterion B5a).

THE SAVED STATE IS A SECRET AT REST. It is protected the way a browser's own cookie store is: by the account's file
permissions, and this module is the one place that sets them and the one place that reads them back.

  POSIX    the folder is mode 0700 and every file in it 0600 (`os.chmod`; the temp file of a write is created with
           `mkstemp`, which is 0600 already, so there is no window with a wider mode).
  Windows  `os.chmod` cannot express it (DOCUMENTED: it sets the read-only flag only), so the folder is restricted ONCE with
           `%SystemRoot%\\System32\\icacls.exe <dir> /inheritance:r /grant:r *<SID>:(OI)(CI)F`, `<SID>` being the numeric
           SID that `%SystemRoot%\\System32\\whoami.exe /user /fo csv /nh` prints (never `%USERNAME%`: it can hold spaces,
           non-ASCII letters or a domain prefix). Every file written inside inherits that single entry before a byte is
           written. `/inheritance:r` drops INHERITED entries only (MEASURED, run 50750454712: a folder can carry an entry of
           its own for Administrators, which stayed and was refused), so when the read-back is not clean the entries
           Windows itself adds (`OS_SIDS`) are removed and it is read again; an entry for any other account still refuses.
           Both the folder and the file are READ BACK with `icacls <path>`: anything other than the one account
           with full control (on the file, marked inherited `(I)`; on the folder, no inherited entry) refuses.

Both tools are run by full path: under Git Bash's `PATH` the MSYS `whoami` comes first and rejects `/user`. Their output
is decoded as ASCII with `errors="replace"` and only ASCII tokens are read (the `S-1-...` SID, the permission letters), so
the console code page cannot change the verdict; the account name is compared as the same replaced text on both sides.

WHAT IT DOES NOT STOP: an administrator, or a process running as the same account. The same is true of 0600 on macOS (the
degradation register, design section 10). A domain account or a profile on a network share is UNVERIFIED (no such machine
has been measured; the runner measured one local account).

The refusal is `AclRefused` (a `NotReady`): `NOT READY: jobsearch could not make its sign-in folder private (<path>); <why>`.
The state is never written to a folder that fails the check.

Python 3.9+, standard library only. Nothing here prints or logs a cookie.
"""

import os
import re
import stat

from browser_server import proc
from browser_server.notready import NotReady

DIR_MODE = 0o700
FILE_MODE = 0o600
OS_SIDS = ("S-1-5-32-544", "S-1-5-18", "S-1-3-0", "S-1-5-32-545", "S-1-5-11", "S-1-1-0")   # Administrators, SYSTEM, CREATOR OWNER, Users, Authenticated Users, Everyone
_PERMS = re.compile(r"((?:\([A-Za-z,]+\))+)\s*$")
_SID = re.compile(r"S-1-[0-9]+(?:-[0-9]+)+")


class AclRefused(NotReady):
    """The folder or file is not private to its owner, or could not be made so."""


def refusal(path, why):
    return AclRefused("NOT READY: jobsearch could not make its sign-in folder private (%s); %s" % (path, why))


def parse_icacls(text, path=""):
    """`[(principal, permissions)]` from `icacls <path>` output: the first line carries the path and then the first entry,
    later lines are indented entries, the closing `Successfully processed` line is dropped. `permissions` is the run of
    `(..)` groups (for example `(OI)(CI)(F)`); `principal` is the text before its colon."""
    entries = []
    for line in (text or "").splitlines():
        body = line.strip()
        if not body or body.startswith(("Successfully", "Failed")):
            continue
        if path and body.lower().startswith(path.lower()):
            body = body[len(path):].strip()
        m = _PERMS.search(body)
        if not m:
            continue
        head = body[:m.start()].rstrip()
        if not head.endswith(":"):
            continue
        entries.append((head[:-1].strip(), m.group(1)))
    return entries


def whoami(environ=None, run=None):
    """(account name, numeric SID) of the person running this, from `whoami /user /fo csv /nh`; raises `AclRefused`."""
    code, text = (run or proc.run_text)([proc.system32("whoami", environ), "/user", "/fo", "csv", "/nh"], 20)
    sid = _SID.search(text or "")
    if not sid:
        raise refusal("whoami", "whoami printed no SID (exit %s): %s" % (code, (text or "").strip()[:80]))
    return (text or "").strip().split('","')[0].strip('"'), sid.group(0)


def _problems(entries, person, sid, inherits):
    """The reasons `entries` (parsed `icacls` output) are not one owner-only entry; [] when they are. `inherits` is True
    for a file (and for a folder made inside the restricted one): the entry must be marked inherited `(I)`. For the
    restricted folder itself it must not be."""
    if len(entries) != 1:
        return ["%d access entries, not the owner's alone: %s" % (len(entries), "; ".join("%s%s" % e for e in entries) or "none")]
    who, perms = entries[0]
    out = []
    if who.lower() not in (person.lower(), sid.lower()):
        out.append("the entry is for %s, not the owner" % who)
    if "(F)" not in perms:
        out.append("the owner does not hold full control (%s)" % perms)
    if inherits and "(I)" not in perms:
        out.append("the entry is not inherited from the sign-in folder (%s)" % perms)
    if not inherits and "(I)" in perms:
        out.append("the folder carries an inherited entry (%s)" % perms)
    return out


def _read_back(path, folder, environ, run, os_name, inherits):
    """[problem] for `path` on Windows by reading `icacls <path>`; on POSIX by reading the mode."""
    if os_name != "nt":
        mode = stat.S_IMODE(os.stat(path).st_mode)
        want = DIR_MODE if folder else FILE_MODE
        return [] if mode == want else ["mode is %o, not %o" % (mode, want)]
    person, sid = whoami(environ, run)
    code, text = (run or proc.run_text)([proc.system32("icacls", environ), path], 20)
    entries = parse_icacls(text, path)
    if not entries:
        return ["icacls printed no readable entry (exit %s): %s" % (code, (text or "").strip()[:80])]
    return _problems(entries, person, sid, inherits)


def check_dir(path, os_name=None, environ=None, run=None, inherited=False):
    """[problem] naming why `path` is not a private folder; [] when it is. `inherited` is for a folder made inside the
    already-restricted one (a lane folder), which carries the one entry marked inherited."""
    return _read_back(path, True, environ, run, os_name or os.name, inherited)


def check_file(path, os_name=None, environ=None, run=None):
    """[problem] naming why `path` is not owner-only; [] when it is."""
    return _read_back(path, False, environ, run, os_name or os.name, True)


def protect_dir(path, os_name=None, environ=None, run=None):
    """Make `path` (created if need be) private to its owner, read it back, and raise `AclRefused` on any miss."""
    os_name = os_name or os.name
    os.makedirs(path, exist_ok=True)
    if os_name == "nt":
        _, sid = whoami(environ, run)
        code, text = (run or proc.run_text)(set_argv(path, sid, environ), 20)
        if code != 0:
            raise refusal(path, "icacls exited %s: %s" % (code, (text or "").strip()[:120]))
    else:
        os.chmod(path, DIR_MODE)
    problems = check_dir(path, os_name, environ, run)
    if problems and os_name == "nt":
        (run or proc.run_text)([proc.system32("icacls", environ), path, "/remove:g"] + ["*" + s for s in OS_SIDS], 20)   # judged by the read-back, not its exit
        problems = check_dir(path, os_name, environ, run)
    if problems:
        raise refusal(path, "; ".join(problems))


def set_argv(path, sid, environ=None):
    """The `icacls` command that drops inheritance and grants the numeric SID full control of the folder and what it
    will hold. `/inheritance:r` is what leaves the folder with the one entry (the W-acl plant skips it)."""
    return [proc.system32("icacls", environ), path, "/inheritance:r", "/grant:r", "*%s:(OI)(CI)F" % sid]


def protect_file(path, os_name=None, environ=None, run=None):
    """A file just written inside a private folder: mode 0600 on POSIX; on Windows it inherited the folder's one entry.
    Read back either way; raises `AclRefused`."""
    os_name = os_name or os.name
    if os_name != "nt":
        os.chmod(path, FILE_MODE)
    problems = check_file(path, os_name, environ, run)
    if problems:
        raise refusal(path, "; ".join(problems))
