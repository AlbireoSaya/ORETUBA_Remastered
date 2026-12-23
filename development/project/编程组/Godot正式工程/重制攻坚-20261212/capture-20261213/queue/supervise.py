"""Child processes cannot outlive the queue. Windows 10/11, Python >= 3.11."""
import ctypes as C
from ctypes import wintypes as W
import os
import subprocess
import sys
import time

import psutil

kernel = C.WinDLL("kernel32", use_last_error=True)
kernel.CreateJobObjectW.restype = W.HANDLE
kernel.SetInformationJobObject.argtypes = [W.HANDLE, W.DWORD, C.c_void_p, W.DWORD]
kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
kernel.CloseHandle.argtypes = [W.HANDLE]


class Limits(C.Structure):
    _fields_ = [
        ("per_process", C.c_int64), ("per_job", C.c_int64), ("flags", W.DWORD),
        ("ws_min", C.c_size_t), ("ws_max", C.c_size_t), ("count", W.DWORD),
        ("affinity", C.c_size_t), ("priority", W.DWORD), ("scheduling", W.DWORD),
        ("io_counters", C.c_uint64 * 6), ("memory_limits_and_peaks", C.c_size_t * 4),
    ]


class Child:
    """Pause Python until it belongs to a private KILL_ON_JOB_CLOSE process tree."""
    def __init__(self, argv, log, cwd, capture=False, volume="X"):
        self.start = time.monotonic()
        self.stopping = None
        self.handle = kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise C.WinError(C.get_last_error())
        self.process = None
        try:
            limits = Limits(flags=0x2000)
            if not kernel.SetInformationJobObject(self.handle, 9, C.byref(limits), C.sizeof(limits)):
                raise C.WinError(C.get_last_error())
            env = dict(os.environ)
            for key in ("MANAGED", "MEDIA_VOLUME", "X_CAP", "E_CAP"):
                env.pop("WINGLESS_CAPTURE_" + key, None)
            if capture:
                env["WINGLESS_CAPTURE_MANAGED"] = "1"
                env["WINGLESS_CAPTURE_MEDIA_VOLUME"] = volume
            with log.open("xb") as stream:
                self.process = subprocess.Popen(
                    [sys.executable, "-B", "-X", "utf8", *argv], cwd=cwd,
                    stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                    env=env, creationflags=subprocess.CREATE_NO_WINDOW | 4,  # CREATE_SUSPENDED
                )
            if not kernel.AssignProcessToJobObject(self.handle, int(self.process._handle)):
                raise C.WinError(C.get_last_error())
            proc = psutil.Process(self.process.pid)
            self.born = proc.create_time()
            proc.resume()
        except BaseException:
            if self.process is not None:
                self.process.kill()
            self.close()
            raise

    def close(self):
        if self.handle:
            kernel.CloseHandle(self.handle)
            self.handle = None
        if self.process:
            self.process.wait(timeout=15)


def still_alive(pid, born):
    try:
        return abs(psutil.Process(pid).create_time() - born) < .01
    except psutil.NoSuchProcess:
        return False
