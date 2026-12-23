"""Small shared helpers for existing runners; no scheduler or background service."""
import codecs
import ctypes
import os
from pathlib import Path

import psutil


class ConsoleTail:
    """Read only appended bytes, preserving UTF-8/UTF-16 characters and partial lines."""
    def __init__(self, path):
        self.path = Path(path)
        self.offset = 0
        self.decoder = None
        self.pending = ""
        self.bytes_read = 0

    def read_lines(self):
        if not self.path.is_file():
            return []
        size = self.path.stat().st_size
        if size < self.offset:
            self.offset, self.decoder, self.pending = 0, None, ""
        if self.decoder is None and size < 2:
            return []
        if self.decoder is not None and size == self.offset:
            return []
        with self.path.open("rb") as stream:
            if self.decoder is None:
                head = stream.read(2)
                encoding = {b"\xff\xfe": "utf-16-le", b"\xfe\xff": "utf-16-be"}.get(head, "utf-8-sig")
                self.offset = 2 if encoding.startswith("utf-16") else 0
                self.decoder = codecs.getincrementaldecoder(encoding)(errors="replace")
            stream.seek(self.offset)
            raw = stream.read()
            self.offset += len(raw)
            self.bytes_read += len(raw)
        self.pending += self.decoder.decode(raw, final=False)
        rows = self.pending.splitlines(keepends=True)
        complete, self.pending = [], ""
        for row in rows:
            if row.endswith("\n"):
                complete.append(row.rstrip("\r\n"))
            else:
                self.pending += row
        return complete


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong) for name in
        ("total", "available", "commit_limit", "commit_available", "vtotal", "vavailable", "extended")]


def system_commit():
    if os.name != "nt":
        return None
    status = _MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return {"limit": status.commit_limit, "available": status.commit_available}


class ResourcePeaks:
    """Sample at the runner's existing cadence, independent of free-RAM minima.

    Working sets are summed, so shared pages may be counted more than once.
    Values are sampled extrema, not a claim of continuous measurement.
    """
    def __init__(self):
        self.data = {"samples": 0, "process_samples": 0,
                     "owned_tree_rss_peak_bytes": 0, "owned_tree_private_peak_bytes": 0,
                     "system_available_min_bytes": None, "system_commit_available_min_bytes": None,
                     "system_commit_used_peak_bytes": None}

    def sample(self, pid=None):
        available = psutil.virtual_memory().available
        d = self.data
        d["samples"] += 1
        old = d["system_available_min_bytes"]
        d["system_available_min_bytes"] = available if old is None else min(old, available)
        commit = system_commit()
        if commit:
            old = d["system_commit_available_min_bytes"]
            d["system_commit_available_min_bytes"] = commit["available"] if old is None else min(old, commit["available"])
            used = commit["limit"] - commit["available"]
            d["system_commit_used_peak_bytes"] = max(d["system_commit_used_peak_bytes"] or 0, used)
        rss = private = 0
        if pid:
            try:
                proc = psutil.Process(pid)
                processes = [proc] + proc.children(recursive=True)
            except psutil.Error:
                processes = []
            for proc in processes:
                try:
                    info = proc.memory_info()
                    rss += info.rss
                    private += getattr(info, "private", getattr(info, "pagefile", 0))
                except psutil.Error:
                    continue
            if processes:
                d["process_samples"] += 1
                d["owned_tree_rss_peak_bytes"] = max(d["owned_tree_rss_peak_bytes"], rss)
                d["owned_tree_private_peak_bytes"] = max(d["owned_tree_private_peak_bytes"], private)
        return available
