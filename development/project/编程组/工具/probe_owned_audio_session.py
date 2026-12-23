#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only / owned-session-only CoreAudio probe for one target PID.

Never touches the default endpoint volume, default device or any other app.
With --unmute-owned it changes ONLY the target PID's own render sessions
(ISimpleAudioVolume::SetMute(0) + SetMasterVolume(1.0)), then reads them back.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import uuid
from ctypes import wintypes

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]


class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [("wFormatTag", ctypes.c_ushort), ("nChannels", ctypes.c_ushort),
                ("nSamplesPerSec", ctypes.c_uint32), ("nAvgBytesPerSec", ctypes.c_uint32),
                ("nBlockAlign", ctypes.c_ushort), ("wBitsPerSample", ctypes.c_ushort),
                ("cbSize", ctypes.c_ushort)]


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


def guid(text: str) -> GUID:
    u = uuid.UUID(text)
    return GUID(u.fields[0], u.fields[1], u.fields[2],
                (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]))


def vcall(ptr, index, restype, argtypes, *args):
    vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return proto(vtbl[index])(ptr, *args)


def release(ptr):
    if ptr:
        try:
            vcall(ptr, 2, ctypes.c_ulong, [])
        except Exception:
            pass


def process_identity(pid: int):
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.POINTER(FILETIME),
                                    ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
                                    ctypes.POINTER(FILETIME)]
    k32.GetProcessTimes.restype = wintypes.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                               wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, pid)
    if not h:
        return {"ok": False, "pid": pid, "error": "OpenProcess",
                "winerror": ctypes.get_last_error()}
    try:
        c, e, k, u = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        ok = k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e),
                                 ctypes.byref(k), ctypes.byref(u))
        ft = ((int(c.dwHighDateTime) << 32) | int(c.dwLowDateTime)) if ok else 0
        buf = ctypes.create_unicode_buffer(2048)
        size = wintypes.DWORD(len(buf))
        iok = k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return {"ok": bool(ok), "pid": pid, "creation_filetime": ft,
                "image": buf.value if iok else "",
                "exited": (int(e.dwHighDateTime) or int(e.dwLowDateTime)) != 0}
    finally:
        k32.CloseHandle(h)


def endpoint_id(dev):
    p = ctypes.c_wchar_p()
    hr = vcall(dev, 5, ctypes.c_long, [ctypes.POINTER(ctypes.c_wchar_p)], ctypes.byref(p))
    return p.value if hr >= 0 else None


def endpoint_state(dev):
    s = ctypes.c_uint32(0xFFFFFFFF)
    hr = vcall(dev, 6, ctypes.c_long, [ctypes.POINTER(ctypes.c_uint32)], ctypes.byref(s))
    return int(s.value) if hr >= 0 else None


def endpoint_volume(dev):
    iid = guid("5CDF2C82-841E-4546-9722-0CF74078229A")
    out = ctypes.c_void_p()
    hr = vcall(dev, 3, ctypes.c_long,
               [ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p)],
               ctypes.byref(iid), 23, None, ctypes.byref(out))
    if hr < 0 or not out:
        return {"ok": False, "hr": hr}
    try:
        muted = ctypes.c_int(-1)
        hm = vcall(out, 15, ctypes.c_long, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(muted))
        scalar = ctypes.c_float(-1.0)
        hv = vcall(out, 9, ctypes.c_long, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(scalar))
        return {"ok": True, "mute_hr": hm, "muted": bool(muted.value),
                "volume_hr": hv, "volume_scalar": round(float(scalar.value), 6)}
    finally:
        release(out)


def mix_format(dev):
    iid = guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2")
    out = ctypes.c_void_p()
    hr = vcall(dev, 3, ctypes.c_long,
               [ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p)],
               ctypes.byref(iid), 23, None, ctypes.byref(out))
    if hr < 0 or not out:
        return {"ok": False, "hr": hr}
    try:
        fmt = ctypes.POINTER(WAVEFORMATEX)()
        hr2 = vcall(out, 8, ctypes.c_long,
                    [ctypes.POINTER(ctypes.POINTER(WAVEFORMATEX))], ctypes.byref(fmt))
        if hr2 < 0 or not fmt:
            return {"ok": False, "hr": hr2}
        try:
            f = fmt.contents
            return {"ok": True, "wFormatTag": int(f.wFormatTag),
                    "channels": int(f.nChannels), "sample_rate": int(f.nSamplesPerSec),
                    "avg_bytes_per_sec": int(f.nAvgBytesPerSec),
                    "block_align": int(f.nBlockAlign),
                    "bits_per_sample": int(f.wBitsPerSample), "cbSize": int(f.cbSize)}
        finally:
            try:
                ctypes.windll.ole32.CoTaskMemFree(fmt)
            except Exception:
                pass
    finally:
        release(out)


def session_volume(sess):
    iid = guid("87CE5498-68D6-44E5-9215-6DA47EF883D8")
    vol = ctypes.c_void_p()
    hr = vcall(sess, 0, ctypes.c_long,
               [ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)],
               ctypes.byref(iid), ctypes.byref(vol))
    if hr < 0 or not vol:
        return None
    return vol


def read_simple_volume(vol):
    muted = ctypes.c_int(-1)
    hm = vcall(vol, 6, ctypes.c_long, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(muted))
    scalar = ctypes.c_float(-1.0)
    hv = vcall(vol, 4, ctypes.c_long, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(scalar))
    return {"mute_hr": hm, "muted": bool(muted.value),
            "volume_hr": hv, "volume_scalar": round(float(scalar.value), 6)}


def set_simple_volume(vol):
    before = read_simple_volume(vol)
    hr_m = vcall(vol, 5, ctypes.c_long, [ctypes.c_int, ctypes.c_void_p], 0, None)
    hr_v = vcall(vol, 3, ctypes.c_long, [ctypes.c_float, ctypes.c_void_p], 1.0, None)
    after = read_simple_volume(vol)
    return {"set_mute_hr": hr_m, "set_volume_hr": hr_v,
            "before": before, "after": after}


def endpoint_sessions(dev, target_pid, unmute_owned):
    iid = guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
    mgr = ctypes.c_void_p()
    hr = vcall(dev, 3, ctypes.c_long,
               [ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p)],
               ctypes.byref(iid), 23, None, ctypes.byref(mgr))
    if hr < 0 or not mgr:
        return {"ok": False, "hr": hr, "sessions": []}
    rows = []
    try:
        se = ctypes.c_void_p()
        hr2 = vcall(mgr, 5, ctypes.c_long, [ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(se))
        if hr2 < 0 or not se:
            return {"ok": False, "hr": hr2, "sessions": []}
        try:
            count = ctypes.c_int(0)
            vcall(se, 3, ctypes.c_long, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(count))
            for i in range(max(0, int(count.value))):
                sess = ctypes.c_void_p()
                hr3 = vcall(se, 4, ctypes.c_long, [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)],
                            i, ctypes.byref(sess))
                if hr3 < 0 or not sess:
                    continue
                try:
                    ctl2 = ctypes.c_void_p()
                    iid_ctl2 = guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
                    hr4 = vcall(sess, 0, ctypes.c_long,
                                [ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)],
                                ctypes.byref(iid_ctl2), ctypes.byref(ctl2))
                    if hr4 < 0 or not ctl2:
                        continue
                    try:
                        spid = ctypes.c_uint32(0)
                        vcall(ctl2, 14, ctypes.c_long,
                              [ctypes.POINTER(ctypes.c_uint32)], ctypes.byref(spid))
                        if int(spid.value) != target_pid:
                            continue
                        state = ctypes.c_uint32(0)
                        vcall(ctl2, 3, ctypes.c_long,
                              [ctypes.POINTER(ctypes.c_uint32)], ctypes.byref(state))
                        row = {"pid": int(spid.value), "state": int(state.value)}
                        vol = session_volume(sess)
                        if vol:
                            try:
                                row["before"] = read_simple_volume(vol)
                                if unmute_owned:
                                    row["set"] = set_simple_volume(vol)
                                    row["after"] = row["set"]["after"]
                                else:
                                    row["after"] = row["before"]
                            finally:
                                release(vol)
                        rows.append(row)
                    finally:
                        release(ctl2)
                finally:
                    release(sess)
        finally:
            release(se)
    finally:
        release(mgr)
    return {"ok": True, "sessions": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--creation-filetime", default="")
    ap.add_argument("--expected-image", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--unmute-owned", action="store_true")
    args = ap.parse_args()

    identity = process_identity(args.pid)
    result = {"schema": "r_owned_audio_session_probe/1", "target": identity,
              "unmute_owned": bool(args.unmute_owned), "endpoints": [],
              "target_session_found": False, "target_session_count": 0,
              "changed": False, "errors": []}
    if not identity.get("ok"):
        result["errors"].append("target identity unavailable")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 3
    if args.creation_filetime:
        try:
            want = int(args.creation_filetime)
        except ValueError:
            want = -1
        if want != int(identity.get("creation_filetime") or 0):
            result["errors"].append("creation_filetime mismatch")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 3
    if args.expected_image:
        image = os.path.basename(str(identity.get("image") or "")).lower()
        if image != args.expected_image.lower():
            result["errors"].append("expected_image mismatch")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 3

    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoCreateInstance.argtypes = [ctypes.POINTER(GUID), ctypes.c_void_p,
                                       wintypes.DWORD, ctypes.POINTER(GUID),
                                       ctypes.POINTER(ctypes.c_void_p)]
    ole32.CoCreateInstance.restype = ctypes.c_long
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None
    hr = ole32.CoInitializeEx(None, 0)
    result["coinitialize_hr"] = hr
    try:
        enum = ctypes.c_void_p()
        clsid = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
        iid_enum = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
        hr2 = ole32.CoCreateInstance(ctypes.byref(clsid), None, 23,
                                     ctypes.byref(iid_enum), ctypes.byref(enum))
        result["create_hr"] = hr2
        if hr2 < 0 or not enum:
            result["errors"].append("MMDeviceEnumerator unavailable")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 4
        try:
            # default multimedia endpoint (read-only)
            ddev = ctypes.c_void_p()
            hrd = vcall(enum, 4, ctypes.c_long,
                        [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)],
                        0, 1, ctypes.byref(ddev))
            if hrd >= 0 and ddev:
                try:
                    result["default_endpoint"] = {
                        "id": endpoint_id(ddev), "state": endpoint_state(ddev),
                        "volume": endpoint_volume(ddev), "mix_format": mix_format(ddev)}
                finally:
                    release(ddev)
            # all active render endpoints
            col = ctypes.c_void_p()
            hrc = vcall(enum, 3, ctypes.c_long,
                        [ctypes.c_int, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)],
                        0, 1, ctypes.byref(col))
            if hrc >= 0 and col:
                try:
                    count = ctypes.c_uint32(0)
                    vcall(col, 3, ctypes.c_long, [ctypes.POINTER(ctypes.c_uint32)],
                          ctypes.byref(count))
                    for i in range(int(count.value)):
                        dev = ctypes.c_void_p()
                        hri = vcall(col, 4, ctypes.c_long,
                                    [wintypes.UINT, ctypes.POINTER(ctypes.c_void_p)],
                                    i, ctypes.byref(dev))
                        if hri < 0 or not dev:
                            continue
                        try:
                            eid = endpoint_id(dev)
                            ep = {"id": eid, "state": endpoint_state(dev),
                                  "volume": endpoint_volume(dev),
                                  "mix_format": mix_format(dev)}
                            sess = endpoint_sessions(dev, args.pid, args.unmute_owned)
                            ep["sessions_ok"] = sess.get("ok")
                            ep["target_sessions"] = sess.get("sessions", [])
                            result["endpoints"].append(ep)
                            for row in ep["target_sessions"]:
                                result["target_session_found"] = True
                                result["target_session_count"] += 1
                                if row.get("set"):
                                    if row["set"].get("before") != row["set"].get("after"):
                                        result["changed"] = True
                        finally:
                            release(dev)
                finally:
                    release(col)
        finally:
            release(enum)
    finally:
        ole32.CoUninitialize()

    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print("owned audio session probe: pid=%d captured=%s changed=%s endpoints=%d"
          % (args.pid, result["target_session_found"], result["changed"],
             len(result["endpoints"])))
    for ep in result["endpoints"]:
        for row in ep.get("target_sessions", []):
            b = row.get("before", {})
            a = row.get("after", {})
            print("  endpoint=%s state=%s muted=%s->%s volume=%s->%s"
                  % (ep.get("id"), row.get("state"), b.get("muted"), a.get("muted"),
                     b.get("volume_scalar"), a.get("volume_scalar")))
    if result["errors"]:
        print("errors: " + "; ".join(result["errors"]))
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
