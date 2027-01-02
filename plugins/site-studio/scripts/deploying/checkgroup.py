"""deploying.checkgroup -- starts one program so that it and everything it starts can be ended together (`deploying.ownchecks`, dev 1293).

  start(argv, cwd, env, sink)   -> a group: `proc` (the Popen), `empties(seconds)` (True once nothing of it runs), `end()` (ends all of it; True
                                   when nothing is left). Raises OSError when it cannot start, or cannot be held together
  SETTLE, END_WAIT                 seconds: for a child that is just finishing, and for the system to end what was told to end

No shell and no input. Output goes to the file `sink`, never a pipe: a child that outlives its parent holds a pipe open, and the reader hangs.

macOS and Linux: a session of its own, so a process group (`killpg`) and no terminal to read from.
Windows: `taskkill /T /F`, and a job object, because `taskkill` finds a child only while its parent runs. The program starts suspended, joins the
job, then runs, so nothing it starts is outside. The job ends with this process too, if something ends that first."""

import ctypes
import os
import signal
import subprocess
import time

import _windows

SETTLE = 1.0
END_WAIT = 10.0
POLL = 0.02
NEW_GROUP, SUSPENDED, NO_WINDOW = 0x200, 0x4, 0x08000000     # CREATE_NEW_PROCESS_GROUP, CREATE_SUSPENDED, CREATE_NO_WINDOW
KILL_ON_CLOSE = 0x2000                                       # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
LIMITS_CLASS, COUNTS_CLASS = 9, 1                            # JobObjectExtendedLimitInformation, JobObjectBasicAccountingInformation


class _Limits(ctypes.Structure):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION, flat: the same fields in the same order, so the same layout."""
    _fields_ = ([("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32), ("min_set", ctypes.c_size_t),
                 ("max_set", ctypes.c_size_t), ("active", ctypes.c_uint32), ("affinity", ctypes.c_size_t), ("priority", ctypes.c_uint32),
                 ("scheduling", ctypes.c_uint32)] + [("io%d" % i, ctypes.c_uint64) for i in range(6)]
                + [("memory%d" % i, ctypes.c_size_t) for i in range(4)])


class _Counts(ctypes.Structure):
    """JOBOBJECT_BASIC_ACCOUNTING_INFORMATION."""
    _fields_ = [("time%d" % i, ctypes.c_int64) for i in range(4)] + [(n, ctypes.c_uint32) for n in ("faults", "total", "active", "ended")]


class _Group:
    def empties(self, seconds):
        until = time.monotonic() + seconds
        while self.running():
            if time.monotonic() >= until:
                return False
            time.sleep(POLL)
        return True

    def end(self):
        try:
            self.kill()
            try:
                self.proc.wait(END_WAIT)
            except subprocess.TimeoutExpired:
                return False
            return self.empties(END_WAIT)
        finally:
            self.close()

    def close(self):
        pass


class PosixGroup(_Group):
    def __init__(self, argv, cwd, env, sink):
        self.proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT, start_new_session=True)

    def _signal(self, number):
        """True unless the group is gone. macOS answers "not permitted" for a group of ended programs nobody has collected yet: not gone, so wait."""
        try:
            os.killpg(self.proc.pid, number)
        except ProcessLookupError:
            return False
        except PermissionError:
            pass
        return True

    def running(self):
        return self._signal(0)

    def kill(self):
        self._signal(signal.SIGKILL)


def _libraries():
    """kernel32 and ntdll with the types of the calls below: a handle is a pointer, which ctypes would cut to 32 bits."""
    k, n = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("ntdll")
    handle, flag, number = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32
    for fn, result, args in ((k.CreateJobObjectW, handle, (ctypes.c_void_p, ctypes.c_wchar_p)), (k.AssignProcessToJobObject, flag, (handle, handle)),
                             (k.SetInformationJobObject, flag, (handle, ctypes.c_int, ctypes.c_void_p, number)),
                             (k.QueryInformationJobObject, flag, (handle, ctypes.c_int, ctypes.c_void_p, number, ctypes.c_void_p)),
                             (k.TerminateJobObject, flag, (handle, number)), (k.CloseHandle, flag, (handle,)),
                             (n.NtResumeProcess, ctypes.c_int32, (handle,))):
        fn.restype, fn.argtypes = result, list(args)
    return k, n


class WindowsGroup(_Group):
    """`libraries` and `popen` are a test's seams: off Windows it shows which calls are made, never that Windows obeys them."""

    def __init__(self, argv, cwd, env, sink, libraries=None, popen=subprocess.Popen):
        self.kernel, self.nt = libraries or _libraries()
        self.proc, self.job = None, self.kernel.CreateJobObjectW(None, None)
        if not self.job:
            raise OSError("Windows could not make a job for it; try again, and restart the computer if it happens twice")
        try:
            limits = _Limits(flags=KILL_ON_CLOSE)
            self._need(self.kernel.SetInformationJobObject(self.job, LIMITS_CLASS, ctypes.byref(limits), ctypes.sizeof(limits)))
            self.proc = popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT,
                              creationflags=NEW_GROUP | SUSPENDED | NO_WINDOW)
            handle = int(self.proc._handle)
            self._need(self.kernel.AssignProcessToJobObject(self.job, handle))
            self._need(self.nt.NtResumeProcess(handle) == 0)
        except BaseException:
            if self.proc is not None:
                self.proc.kill()
                self.proc.wait()
            self.close()
            raise

    @staticmethod
    def _need(ok):
        if not ok:
            raise OSError("Windows could not hold it and what it starts together; try again, and restart the computer if it happens twice")

    def running(self):
        counts = _Counts()
        if not self.kernel.QueryInformationJobObject(self.job, COUNTS_CLASS, ctypes.byref(counts), ctypes.sizeof(counts), None):
            return True                   # not answered is not "nothing runs"
        return counts.active > 0

    def kill(self):
        if self.proc.poll() is None:
            exe = os.path.join(os.environ.get("SYSTEMROOT", "C:\\Windows"), "System32", "taskkill.exe")
            try:
                subprocess.run([exe, "/PID", str(self.proc.pid), "/T", "/F"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=END_WAIT)
            except (OSError, subprocess.SubprocessError):
                pass                      # the job ends them all the same
        self.kernel.TerminateJobObject(self.job, 1)

    def close(self):
        if self.job:
            self.kernel.CloseHandle(self.job)
            self.job = None


def start(argv, cwd, env, sink):
    """See the module docstring."""
    return (WindowsGroup if _windows.is_windows() else PosixGroup)(argv, cwd, env, sink)
