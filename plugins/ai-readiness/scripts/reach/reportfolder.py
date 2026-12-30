"""Where both reports are written: `~/ai-readiness-report/report.html` and `secrets.html` (design 3; part 2, 3.2).

The folder is ours only when it holds nothing but what this writes and what a Mac leaves behind. Anything else there is
refused and nothing is overwritten. Every step works from an open handle and follows no link.
"""

import os
import re
import stat

from reach.disk import Disk, Unread, flags
from reach.refusal import Refusal
from reach.report import MARK
from reach.secretreport import MARK as SECRETS_MARK

FOLDER, REPORT, SECRETS, IGNORE = "ai-readiness-report", "report.html", "secrets.html", ".gitignore"
SHOWN, SECRETS_SHOWN = "~/%s/%s" % (FOLDER, REPORT), "~/%s/%s" % (FOLDER, SECRETS)
MARKS = {REPORT: MARK, SECRETS: SECRETS_MARK}
IGNORED = b"*\n"
TEMPORARY = re.compile(r"\A\.report-[0-9a-f]{16}\.tmp\Z")
LEFTOVERS = (".DS_Store", ".localized", "Icon\r")
NOT_OURS = ("There is already a folder ~/%s that holds something this did not write, so no report was written and nothing there was "
            "changed. Move or rename that folder, then run this again." % FOLDER)
FAILED = "The report could not be written to ~/%s. Nothing else was changed." % FOLDER


def _starts(folder, name, wanted, whole):
    """Whether an ordinary file of ours begins with these bytes, or is exactly them."""
    try:
        handle = os.open(name, flags("O_NONBLOCK"), dir_fd=folder)
    except OSError:
        return False
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            return False
        data = os.read(handle, len(wanted) + (1 if whole else 0))
    finally:
        os.close(handle)
    return data == wanted


class ReportFolder:
    """The report's folder, checked before the look and written after it."""

    def __init__(self, home, token):
        self.home, self.token = home, token
        self.corrected = False

    def _folder(self, make):
        """A handle on the folder, made first if asked; None when it is not there."""
        try:
            home = Disk().folder(self.home)
        except Unread:
            raise Refusal("report_folder", FAILED) from None
        try:
            if make:
                try:
                    os.mkdir(FOLDER, 0o700, dir_fd=home)
                except FileExistsError:
                    pass
            try:
                return os.open(FOLDER, flags("O_DIRECTORY"), dir_fd=home)
            except FileNotFoundError:
                return None
            except OSError:
                raise Refusal("report_folder_not_ours", NOT_OURS) from None
        except OSError:
            raise Refusal("report_folder", FAILED) from None
        finally:
            os.close(home)

    def _check(self, folder):
        """Refuse a folder that is not ours; returns our own leftover temporary files."""
        if os.fstat(folder).st_uid != os.geteuid():
            raise Refusal("report_folder_not_ours", NOT_OURS)
        old = []
        for name in os.listdir(folder):
            if name in LEFTOVERS:
                continue
            if TEMPORARY.match(name) and stat.S_ISREG(os.stat(name, dir_fd=folder, follow_symlinks=False).st_mode):
                old.append(name)
            elif not (name == IGNORE and _starts(folder, name, IGNORED, True)
                      or name in MARKS and _starts(folder, name, b"<!DOCTYPE html>\n" + MARKS[name].encode("ascii"), False)):
                raise Refusal("report_folder_not_ours", NOT_OURS)
        return old

    def check(self):
        """Refuse now, before anything is looked at, when the report could not be written."""
        folder = self._folder(make=False)
        if folder is not None:
            try:
                self._check(folder)
            except OSError:
                raise Refusal("report_folder", FAILED) from None
            finally:
                os.close(folder)

    def write(self, page, name=REPORT):
        """The folder, its ignore file, a new temporary file, then the rename over the last report of that name."""
        folder = self._folder(make=True)
        try:
            for old in self._check(folder):
                os.unlink(old, dir_fd=folder)
            if stat.S_IMODE(os.fstat(folder).st_mode) != 0o700:
                os.fchmod(folder, 0o700)
                self.corrected = True
            if IGNORE not in os.listdir(folder):
                self._new(folder, IGNORE, IGNORED)
            temporary = ".report-%s.tmp" % self.token(8).hex()
            self._new(folder, temporary, page.encode("utf-8", "replace"))
            os.rename(temporary, name, src_dir_fd=folder, dst_dir_fd=folder)
        except OSError:
            raise Refusal("report_folder", FAILED) from None
        finally:
            os.close(folder)

    @staticmethod
    def _new(folder, name, data):
        handle = os.open(name, flags("O_WRONLY", "O_CREAT", "O_EXCL"), 0o600, dir_fd=folder)
        try:
            while data:
                data = data[os.write(handle, data):]
            os.fsync(handle)
        finally:
            os.close(handle)
