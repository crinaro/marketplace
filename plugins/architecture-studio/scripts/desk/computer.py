"""The real computer: how each open program is reached. Every call has a time limit, and no call is the proof that a job was done.

    Rhino     `rhinocode` runs a Python file in a Rhino window where StartScriptServer was typed
    InDesign  PowerShell asks its Windows automation interface to run a script file
    Revit     nothing reaches it from outside: the person presses Run in Dynamo Player

A test uses its own class with these methods, so what a stand-in shows is our side only.
"""
import glob
import json
import os
import re
import subprocess

import _registry
from records.words import Stop

JAVASCRIPT = 0x4a534c67  # InDesign's ScriptLanguage.JAVASCRIPT, as its automation interface takes it
YEARS = {"rhino": re.compile(r"^Rhino(?:ceros)? (\d+)", re.I), "indesign": re.compile(r"^Adobe InDesign (?:CC )?(20\d\d)", re.I),
         "revit": re.compile(r"^(?:Autodesk )?Revit (20\d\d)$", re.I)}
CALL = ("$ErrorActionPreference='Stop'; if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { 'BLOCKED'; exit 4 }; "
        "try { try { $app = New-Object -ComObject 'InDesign.Application.%d' } catch { $app = New-Object -ComObject 'InDesign.Application' }; "
        "[void]$app.DoScript(%s, %d); 'CALLED' } catch { 'ERROR'; exit 3 }")


def run(cmd, timeout):
    """(exit code, output). 124 when it did not answer in time, 127 when it could not start."""
    try:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, ""
    except OSError:
        return 127, ""
    return p.returncode, p.stdout.decode("utf-8", "replace").strip()


def quote(text):
    """A PowerShell single-quoted string."""
    return "'" + text.replace("'", "''") + "'"


def windows_in(text):
    """The Rhino windows in `rhinocode list --json` output: [{id, title, path}]; None when it is not that list."""
    try:
        rows = json.loads(text[text.index("["):text.rindex("]") + 1])
        return [{"id": r["pipeId"], "title": (r.get("activeDoc") or {}).get("title") or "",
                 "path": (r.get("activeDoc") or {}).get("location") or ""} for r in rows]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def versions(names):
    """{program: [versions]} of the three, from the names of installed programs."""
    out = {}
    for program, shape in YEARS.items():
        out[program] = sorted({int(m.group(1)) for m in map(shape.match, names) if m})
    return out


class Computer:
    def windows(self):
        return os.name == "nt"

    def documents(self):
        return _registry.documents()

    def installed(self):
        """{program: [versions]} of the three."""
        return versions(_registry.programs())

    def running(self, exe):
        code, out = run(["tasklist", "/FI", "IMAGENAME eq " + exe, "/NH"], 30)
        return code == 0 and exe.lower() in out.lower()

    def rhinocode(self):
        """The newest Rhino's `rhinocode.exe`, or None."""
        found = []
        for base in {os.environ.get("ProgramW6432"), os.environ.get("ProgramFiles")} - {None, ""}:
            found += glob.glob(os.path.join(glob.escape(base), "Rhino *", "System", "rhinocode.exe"))
        return sorted(found)[-1] if found else None

    def rhino_windows(self):
        """The Rhino windows that answer. A Stop says whether Rhino is missing, or not answering."""
        exe = self.rhinocode()
        if not exe:
            raise Stop("missing", "Rhino 8.11 or later was not found on this computer. Install or update it, then run this again.")
        code, out = run([exe, "list", "--json"], 60)
        got = windows_in(out) if code == 0 else None
        if got is None and code == 0 and "[" not in out:
            got = []
        if got is None:
            raise Stop("no-answer", "Rhino's own command did not answer. Close and reopen Rhino, type StartScriptServer in it, then run this again.")
        return got

    def rhino(self, script, window, timeout):
        """Run `script` in that window. Returns the exit code: 124 means it may still be working."""
        return run([self.rhinocode(), "--rhino", window, "script", script], timeout)[0]

    def indesign(self, script, year, timeout):
        """Run `script` in InDesign. Returns called, blocked, no-answer or error. The script itself refuses another version."""
        code, out = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", CALL % (year, quote(script), JAVASCRIPT)], timeout)
        if code == 124:
            return "no-answer"
        return "blocked" if "BLOCKED" in out or code == 127 else "called" if code == 0 else "error"
