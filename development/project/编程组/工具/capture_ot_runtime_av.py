#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT runtime A/V evidence CLI (thread 190).

Consumes the engine-side evidence emitted by
``原作忠实层/OT/ot_runtime_av_evidence.tjs`` and/or an existing run's
console log + saved PNGs.  It does not launch the game, click, focus, or
capture the interactive desktop.

Evidence layers are deliberately separate:
  * engine layer PNGs  -> composited locally, pixel/OCR checked
  * PrintWindow PNGs   -> legacy window-chain evidence only
  * audio events       -> log lines ("play"/"stop", volume, status)
  * audio buffer state -> WaveSoundBuffer status/position/volume
  * decoded asset PCM  -> ffmpeg decode of the exact opened asset
  * sample PCM         -> optional process-loopback/Frida WAV
A "playing" log or a decoded asset is never reported as "heard".  A pass
requires an actual non-silent sample aligned to an audible event.

Only derived metadata is written to JSON/Markdown: counts, hashes, sizes,
paths, dBFS.  Recognized text and story text are never printed or stored.

Exit codes: 0 pass, 2 inconclusive, 3 fail, 4 input/usage error.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as _dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from ctypes import wintypes as wt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except Exception as exc:  # pragma: no cover - dependency is checked in main
    np = None
    Image = None
    ImageDraw = None
    ImageFont = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None

SCHEMA = "ot-runtime-av-evidence/1"
LAYER_ORDER = ["layer", "effect", "char", "text", "name", "status",
               "transition", "choice"]
CREATE_NO_WINDOW = 0x08000000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PW_RENDERFULLCONTENT = 2
SRCCOPY = 0x00CC0020


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_int(text: str, default: int = 0) -> int:
    try:
        return int(str(text), 0)
    except Exception:
        try:
            return int(str(text), 10)
        except Exception:
            return default


def _kv_pairs(text: str) -> Dict[str, str]:
    """Parse key=value pairs; the last key may contain spaces."""
    out: Dict[str, str] = {}
    for m in re.finditer(r"(?:^|\s)([A-Za-z_][A-Za-z0-9_]*)=(\S*)", text):
        out[m.group(1)] = m.group(2)
    # file/path/dir may contain spaces, but are followed by key=value fields
    # (or end of line).  A Windows path cannot contain '=' followed by a key
    # name at a space boundary in these generated logs.
    for key in ("file", "path", "dir"):
        m = re.search(r"(?:^|\s)" + key + r"=(.*?)(?=\s[A-Za-z_][A-Za-z0-9_]*=|$)", text)
        if m:
            out[key] = m.group(1).strip()
    return out


def _tail_value(text: str, key: str) -> str:
    m = re.search(r"(?:^|\s)" + re.escape(key) + r"=(.*)$", text)
    return m.group(1).strip() if m else ""


def read_text_auto(path: Path) -> str:
    """Read KiriKiri/runner logs: UTF-16LE with BOM (krkr.console.log) or UTF-8."""
    try:
        raw = path.read_bytes()
    except Exception:
        return ""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    if b"\x00" in raw[:200]:
        # No BOM but NUL-heavy: KiriKiri commonly writes UTF-16LE.
        try:
            return raw.decode("utf-16-le", errors="replace")
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def normalize_storage_path(value: str) -> str:
    """Convert KiriKiri file URLs (file://./d/...) to a native Windows path.

    The helper logs Debug.logLocation's storage form, e.g.
    ``file://./d/e盘暂存/.../otav_...png``.  Python's Path cannot open that
    literal, so the CLI normalizes it.  Native paths and game-relative asset
    paths are returned unchanged.
    """
    s = str(value or "").strip()
    low = s.lower()
    if not low.startswith("file://./"):
        return s
    rest = s[len("file://./"):]
    if len(rest) < 3:
        return s
    drive = rest[0].upper()
    if rest[1] == ":":
        tail = rest[2:].lstrip("/\\")
    elif rest[1] in "/\\":
        tail = rest[2:]
    else:
        return s
    return drive + ":\\" + tail.replace("/", "\\")


def parse_seq_ranges(spec: str) -> Optional[set]:
    """Parse '1-8,250-257,500-507' into a set of seq numbers; empty = all."""
    if not spec:
        return None
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            try:
                lo, hi = int(a), int(b)
            except ValueError:
                continue
            if lo > hi:
                lo, hi = hi, lo
            out.update(range(lo, hi + 1))
        else:
            try:
                out.add(int(part))
            except ValueError:
                pass
    return out or None


# ---------------------------------------------------------------------------
# Engine evidence parser
# ---------------------------------------------------------------------------
@dataclass
class LayerMeta:
    name: str
    file: str = ""
    ok: int = 0
    visible: int = 0
    opacity: int = 255
    ltype: int = -1
    width: int = -1
    height: int = -1
    left: int = 0
    top: int = 0
    extra: int = 0


@dataclass
class FrameMeta:
    seq: int
    tag: str = ""
    t: int = 0
    prefix: str = ""
    from_log: bool = False
    layers: Dict[str, LayerMeta] = field(default_factory=dict)
    text: Dict[str, str] = field(default_factory=dict)
    audio: List[Dict[str, str]] = field(default_factory=list)
    done: bool = False
    failed: bool = False
    fail_stage: str = ""


def parse_otav_log(path: Path) -> Dict[int, FrameMeta]:
    frames: Dict[int, FrameMeta] = {}
    if not path.is_file():
        return frames
    text = read_text_auto(path)
    if not text:
        return frames
    for line in text.splitlines():
            if "[OTAV]" not in line:
                continue
            m = re.search(r"\[OTAV\]\s+(\S+)\s*(.*)$", line.rstrip("\r\n"))
            if not m:
                continue
            kind, body = m.group(1), m.group(2)
            if kind == "FRAME":
                kv = _kv_pairs(body)
                seq = parse_int(kv.get("seq", "0"))
                if seq <= 0:
                    continue
                fr = frames.setdefault(seq, FrameMeta(seq=seq))
                fr.from_log = True
                fr.tag = kv.get("tag", fr.tag)
                fr.t = parse_int(kv.get("t", str(fr.t)))
                fr.prefix = kv.get("prefix", fr.prefix)
                # dir is parsed separately because prefix follows it.
                dm = re.search(r"(?:^|\s)dir=(.*?)\s+prefix=", body)
                if dm:
                    fr.prefix = kv.get("prefix", fr.prefix)
                    fr.text["dir"] = dm.group(1)
                else:
                    fr.text["dir"] = kv.get("dir", "")
            elif kind == "LAYER":
                kv = _kv_pairs(body)
                seq = parse_int(kv.get("seq", "0"))
                if seq <= 0:
                    continue
                fr = frames.setdefault(seq, FrameMeta(seq=seq))
                lm = LayerMeta(
                    name=kv.get("name", ""),
                    file=normalize_storage_path(kv.get("file", "")),
                    ok=parse_int(kv.get("ok", "0")),
                    visible=parse_int(kv.get("visible", "0")),
                    opacity=parse_int(kv.get("opacity", "255")),
                    ltype=parse_int(kv.get("type", "-1")),
                    width=parse_int(kv.get("w", "-1")),
                    height=parse_int(kv.get("h", "-1")),
                    left=parse_int(kv.get("left", "0")),
                    top=parse_int(kv.get("top", "0")),
                    extra=1 if lm_extra(body) else 0,
                )
                if lm.name:
                    fr.layers[lm.name] = lm
            elif kind == "TEXT":
                kv = _kv_pairs(body)
                seq = parse_int(kv.get("seq", "0"))
                if seq > 0:
                    frames.setdefault(seq, FrameMeta(seq=seq)).text.update(kv)
            elif kind == "AUDIO":
                kv = _kv_pairs(body)
                seq = parse_int(kv.get("seq", "0"))
                if seq > 0:
                    frames.setdefault(seq, FrameMeta(seq=seq)).audio.append(kv)
            elif kind == "DONE":
                kv = _kv_pairs(body)
                seq = parse_int(kv.get("seq", "0"))
                if seq > 0:
                    frames.setdefault(seq, FrameMeta(seq=seq)).done = True
            elif kind == "CAPTURE_FAIL":
                kv = _kv_pairs(body)
                seq = parse_int(kv.get("seq", "0"))
                if seq > 0:
                    fr = frames.setdefault(seq, FrameMeta(seq=seq))
                    fr.failed = True
                    fr.fail_stage = kv.get("stage", "")
    return frames


def merge_frames(dst: Dict[int, FrameMeta], src: Dict[int, FrameMeta]) -> None:
    """Merge logs.  Metadata from krkr.console.log wins; stdout only fills gaps."""
    for seq, fr in src.items():
        if seq not in dst:
            dst[seq] = fr
            continue
        cur = dst[seq]
        cur.from_log = cur.from_log or fr.from_log
        if not cur.prefix and fr.prefix:
            cur.prefix = fr.prefix
        if not cur.tag and fr.tag:
            cur.tag = fr.tag
        for name, lm in fr.layers.items():
            if name not in cur.layers or not cur.layers[name].file:
                cur.layers[name] = lm
        for k, v in fr.text.items():
            if k not in cur.text or not cur.text[k]:
                cur.text[k] = v
        for a in fr.audio:
            key = (a.get("name"), a.get("status"), a.get("position"),
                   a.get("path"), a.get("token"))
            if not any((b.get("name"), b.get("status"), b.get("position"),
                        b.get("path"), b.get("token")) == key for b in cur.audio):
                cur.audio.append(a)
        cur.done = cur.done or fr.done
        cur.failed = cur.failed or fr.failed
        if not cur.fail_stage and fr.fail_stage:
            cur.fail_stage = fr.fail_stage


def lm_extra(body: str) -> bool:
    return bool(re.search(r"(?:^|\s)name=extra_", body))


def discover_layer_frames(frame_dir: Path, prefix_filter: str = "") -> Dict[int, FrameMeta]:
    """Fallback discovery when the console log is unavailable."""
    frames: Dict[int, FrameMeta] = {}
    for p in sorted(frame_dir.glob("otav_*.png")):
        m = re.search(r"otav_([0-9A-Za-z]+)_(\d{4})_(.+)\.png$", p.name)
        if not m:
            continue
        session, seqs, layer = m.group(1), m.group(2), m.group(3)
        if prefix_filter and prefix_filter not in p.name:
            continue
        seq = parse_int(seqs)
        fr = frames.setdefault(seq, FrameMeta(seq=seq))
        fr.prefix = f"otav_{session}_{seqs}"
        lm = LayerMeta(name=layer, file=str(p), ok=1, visible=1,
                       opacity=255, ltype=-1)
        if layer.startswith("extra_"):
            lm.extra = 1
        fr.layers[layer] = lm
    return frames


# ---------------------------------------------------------------------------
# Image analysis
# ---------------------------------------------------------------------------
def _dhash(im: Image.Image) -> str:
    g = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    vals = np.asarray(g, dtype=np.int16).reshape(-1).tolist()
    bits = 0
    n = 0
    for y in range(8):
        for x in range(8):
            left = vals[y * 9 + x]
            right = vals[y * 9 + x + 1]
            if left > right:
                bits |= (1 << n)
            n += 1
    return f"{bits:016x}"


def image_mean_abs_diff(path_a: Path, path_b: Path,
                        crop: Optional[Tuple[int, int, int, int]] = None) -> float:
    try:
        a = Image.open(path_a).convert("L")
        b = Image.open(path_b).convert("L")
        if crop:
            a = a.crop(crop)
            b = b.crop(crop)
        a = a.resize((240, 180), Image.Resampling.BILINEAR)
        b = b.resize((240, 180), Image.Resampling.BILINEAR)
        aa = np.asarray(a, dtype=np.int16)
        bb = np.asarray(b, dtype=np.int16)
        return float(np.mean(np.abs(aa - bb)))
    except Exception:
        return -1.0


def images_differ(path_a: Path, path_b: Path,
                  crop: Optional[Tuple[int, int, int, int]] = None,
                  min_diff: float = 1.0) -> bool:
    try:
        if sha256_file(path_a) == sha256_file(path_b):
            return False
    except Exception:
        return False
    return image_mean_abs_diff(path_a, path_b, crop) > min_diff


def hamming_hex(a: str, b: str) -> int:
    try:
        return (int(a, 16) ^ int(b, 16)).bit_count()
    except Exception:
        return 64


def image_metrics(path: Path, crop: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "path": str(path), "exists": path.is_file(), "sha256": "",
        "width": 0, "height": 0, "unique_colors": 0, "stddev": 0.0,
        "opaque_ratio": 0.0, "nonmodal_ratio": 0.0, "text_ink": 0,
        "text_bbox": None, "nonblank": False, "dhash": "0" * 16,
        "modal_rgb": None, "error": "",
    }
    if not path.is_file():
        out["error"] = "missing"
        return out
    try:
        out["sha256"] = sha256_file(path)
        im = Image.open(path).convert("RGBA")
        if crop:
            x, y, cw, ch = crop
            if x >= 0 and y >= 0 and cw > 0 and ch > 0 and x + cw <= im.width and y + ch <= im.height:
                im = im.crop(crop)
        out["width"], out["height"] = im.size
        arr = np.asarray(im, dtype=np.uint8)
        alpha = arr[..., 3]
        rgb = arr[..., :3]
        opaque = alpha > 8
        out["opaque_ratio"] = float(opaque.mean()) if opaque.size else 0.0
        if not opaque.any():
            out["dhash"] = _dhash(im)
            return out
        colors = rgb[opaque]
        uniq, counts = np.unique(colors.reshape(-1, 3), axis=0, return_counts=True)
        out["unique_colors"] = int(len(uniq))
        modal = uniq[int(counts.argmax())]
        out["modal_rgb"] = [int(v) for v in modal]
        diff = np.abs(colors.astype(np.int16) - modal.astype(np.int16)).max(axis=1)
        nonmodal = diff > 8
        out["nonmodal_ratio"] = float(nonmodal.mean())
        out["stddev"] = float(colors.astype(np.float32).std(axis=0).mean())
        out["text_ink"] = int(nonmodal.sum())
        if nonmodal.any():
            mask_full = np.zeros(alpha.shape, dtype=bool)
            mask_full[opaque] = nonmodal
            ys, xs = np.where(mask_full)
            if xs.size:
                out["text_bbox"] = [int(xs.min()), int(ys.min()),
                                    int(xs.max()), int(ys.max())]
        out["nonblank"] = (
            out["unique_colors"] >= 8
            and out["stddev"] >= 2.0
            and out["nonmodal_ratio"] >= 0.0015
        )
        out["dhash"] = _dhash(im)
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def composite_layers(frame: FrameMeta, out_dir: Path, text_region: Tuple[int, int, int, int]) -> Dict[str, Any]:
    """Composite engine layer PNGs in OTK10Window order.

    The TJS helper records visible/opacity.  Without metadata (fallback
    discovery) only the non-overlay layers are used, and the result is marked
    partial so it cannot be reported as a full composite.
    """
    result: Dict[str, Any] = {
        "path": "", "used": [], "skipped": [], "partial": False,
        "error": "", "metadata": bool(frame.from_log),
    }
    if Image is None:
        result["error"] = "PIL unavailable"
        return result
    canvas: Optional[Image.Image] = None
    order = LAYER_ORDER + [n for n in frame.layers if n.startswith("extra_")]
    for name in order:
        lm = frame.layers.get(name)
        if lm is None or not lm.ok or not lm.file:
            continue
        if not lm.visible:
            result["skipped"].append(name)
            continue
        # No metadata: overlays may be fully opaque files with opacity=0.
        if not result["metadata"] and name in ("effect", "transition", "choice", "status"):
            result["partial"] = True
            result["skipped"].append(name + ":no_metadata")
            continue
        p = Path(lm.file)
        if not p.is_file():
            result["partial"] = True
            result["skipped"].append(name + ":missing")
            continue
        try:
            im = Image.open(p).convert("RGBA")
            if im.size != (800, 600):
                im = im.resize((800, 600), Image.Resampling.NEAREST)
            opacity = max(0, min(255, lm.opacity if lm.opacity >= 0 else 255))
            if opacity < 255:
                a = im.getchannel("A").point(lambda v: (v * opacity) // 255)
                im.putalpha(a)
            # KiriKiri tTVPLayerType: 1=ltOpaque/ltCoverRect, 2=ltAlpha.
            # Other blend modes are approximated by alpha compositing.
            if lm.ltype not in (-1, 1, 2):
                result["partial"] = True
            if canvas is None:
                canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
            canvas = Image.alpha_composite(canvas, im)
            result["used"].append(name)
        except Exception as exc:
            result["partial"] = True
            result["skipped"].append(f"{name}:{type(exc).__name__}")
    if canvas is None:
        result["error"] = "no_layer_usable"
        return result
    out_path = out_dir / f"composite_{frame.seq:04d}_{frame.tag or 'frame'}.png"
    canvas.save(out_path, "PNG")
    result["path"] = str(out_path)
    result["width"], result["height"] = canvas.size
    return result


# ---------------------------------------------------------------------------
# Local Windows OCR (counts only, never text)
# ---------------------------------------------------------------------------
OCR_PS1 = r"""
param([string]$Path, [string]$Lang = "")
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation``1" })[0]
function Await($t, $rt) {
    $m = $asTask.MakeGenericMethod($rt)
    $nt = $m.Invoke($null, @($t))
    $nt.Wait(-1) | Out-Null
    $nt.Result
}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = $null
if ($Lang -ne "") {
    try { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language $Lang)) } catch { $engine = $null }
}
if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $engine) { Write-Output '{"ok":false,"error":"no_engine"}'; exit 0 }
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = 0; $words = 0; $chars = 0
foreach ($l in $result.Lines) {
    $lines = $lines + 1
    foreach ($w in $l.Words) {
        $words = $words + 1
        $chars = $chars + $w.Text.Length
    }
}
Write-Output ("{""ok"":true,""lines"":$lines,""words"":$words,""chars"":$chars}")
"""


def ensure_ocr_script(out_dir: Path) -> Path:
    tools = out_dir / "_tools"
    tools.mkdir(parents=True, exist_ok=True)
    p = tools / "ot_ocr.ps1"
    if not p.is_file() or p.read_text(encoding="utf-8", errors="replace") != OCR_PS1:
        p.write_text(OCR_PS1, encoding="utf-8")
    return p


def run_ocr(out_dir: Path, image_path: Path, lang: str = "", timeout: int = 60) -> Dict[str, Any]:
    if os.name != "nt":
        return {"ok": False, "error": "not_windows"}
    if not image_path.is_file():
        return {"ok": False, "error": "missing_image"}
    script = ensure_ocr_script(out_dir)
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
           "-File", str(script), "-Path", str(image_path)]
    if lang:
        cmd += ["-Lang", lang]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              creationflags=CREATE_NO_WINDOW)
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    text = (proc.stdout or "").strip().splitlines()
    for line in reversed(text):
        line = line.strip()
        if line.startswith("{"):
            try:
                obj = json.loads(line)
                obj["exit"] = proc.returncode
                return obj
            except Exception:
                continue
    return {"ok": False, "error": "ocr_output_unparsed",
            "exit": proc.returncode,
            "stderr_tail": (proc.stderr or "")[-300:]}


# ---------------------------------------------------------------------------
# Text map consistency (derived counts only)
# ---------------------------------------------------------------------------
def _tjs_unescape(raw: str) -> str:
    out: List[str] = []
    i = 0
    while i < len(raw):
        c = raw[i]
        if c != "\\" or i + 1 >= len(raw):
            out.append(c)
            i += 1
            continue
        n = raw[i + 1]
        if n == "n":
            out.append("\n"); i += 2
        elif n == "r":
            out.append("\r"); i += 2
        elif n == "t":
            out.append("\t"); i += 2
        elif n == "\\":
            out.append("\\"); i += 2
        elif n == '"':
            out.append('"'); i += 2
        else:
            out.append(n); i += 2
    return "".join(out)


def load_text_map(path: Path) -> Dict[str, str]:
    """Parse generated OT text maps.  Text stays in memory and is never output."""
    out: Dict[str, str] = {}
    if not path.is_file():
        return out
    pat = re.compile(r'OTK10TextMap[0-9]*\["(\d+)"\]\s*=\s*"(.*?)";\s*$',
                     re.MULTILINE)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return out
    for m in pat.finditer(text):
        out[m.group(1)] = _tjs_unescape(m.group(2))
    return out


def display_text_of(text: str) -> str:
    s = text
    if s.startswith("#"):
        dollar = s.find("$")
        if dollar >= 0:
            s = s[dollar + 1:]
    while s.startswith("&"):
        s = s[1:]
    if s.endswith("$"):
        s = s[:-1]
    return s


# ---------------------------------------------------------------------------
# Audio event / asset analysis
# ---------------------------------------------------------------------------
def parse_audio_events(log_path: Path) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    if not log_path.is_file():
        return events
    text = read_text_auto(log_path)
    if not text:
        return events
    for line in text.splitlines():
            if "[OTK10]" not in line:
                continue
            m = re.match(r"^(\d{2}):(\d{2}):(\d{2})\s+\[OTK10\]\s+(.*)$", line.rstrip("\r\n"))
            if not m:
                continue
            sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            body = m.group(4)
            if body.startswith("VOICE_PLAY "):
                kv = _kv_pairs(body)
                events.append({"t": sec, "kind": "voice", "action": "play",
                               "token": kv.get("token", ""),
                               "path": kv.get("path", ""),
                               "volume": parse_int(kv.get("volume", "-1")),
                               "status": kv.get("status", "")})
            elif body.startswith("VOICE_FINISH "):
                kv = _kv_pairs(body)
                events.append({"t": sec, "kind": "voice", "action": "finish",
                               "token": kv.get("token", ""),
                               "status": kv.get("status", "")})
            elif body.startswith("H650_BGM_PLAY "):
                kv = _kv_pairs(body)
                events.append({"t": sec, "kind": "bgm", "action": "play",
                               "hash": kv.get("hash", ""),
                               "volume": parse_int(kv.get("volume", "-1")),
                               "status": kv.get("status", ""),
                               "bytes": parse_int(kv.get("bytes", "0"))})
            elif body.startswith("H650_BGM_MISSING "):
                kv = _kv_pairs(body)
                events.append({"t": sec, "kind": "bgm", "action": "missing",
                               "hash": kv.get("hash", "")})
            elif body.startswith("SE_PLAY "):
                kv = _kv_pairs(body)
                events.append({"t": sec, "kind": "se", "action": "play",
                               "hash": kv.get("hash", ""),
                               "volume": parse_int(kv.get("volume", "-1")),
                               "status": kv.get("status", "")})
            elif body.startswith("SE_STOP "):
                kv = _kv_pairs(body)
                events.append({"t": sec, "kind": "se", "action": "stop",
                               "hash": kv.get("hash", "")})
            elif body.startswith("H672_AUDIO_FADE ") or "AUDIO_FADE" in body:
                events.append({"t": sec, "kind": "fade", "action": "event",
                               "detail": body[:160]})
    return events


def load_catalog(path: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not path.is_file():
        return out
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return out
    for m in re.finditer(r'\["([^"]+)"\]\s*=\s*"(.*?)";', text):
        out[m.group(1)] = m.group(2)
    return out


def align_sample_to_events(sample: Dict[str, Any], events: List[Dict[str, Any]],
                           start_unix: float) -> None:
    """Best-effort same-day alignment of a process sample to log events.

    Log timestamps are time-of-day only.  The caller supplies the wall-clock
    start of the sample; we anchor the log day to that date.  A voice event is
    bounded by its matching VOICE_FINISH; BGM is treated as ongoing for 15 s.
    """
    if not sample or not sample.get("ok") or start_unix <= 0:
        return
    try:
        dt0 = _dt.datetime.fromtimestamp(start_unix)
        midnight = dt0.replace(hour=0, minute=0, second=0, microsecond=0)
        base = midnight.timestamp()
        s0 = start_unix
        s1 = start_unix + float(sample.get("duration_s", 0) or 0)
        for ev in events:
            if ev.get("action") != "play" or int(ev.get("volume", -1)) <= 0:
                continue
            e0 = base + int(ev.get("t", 0))
            e1 = e0 + 15.0
            if ev.get("kind") == "voice":
                token = ev.get("token", "")
                for nxt in events:
                    if (nxt.get("kind") == "voice" and nxt.get("action") == "finish"
                            and nxt.get("token", "") == token and nxt.get("t", 0) >= ev.get("t", 0)):
                        e1 = base + int(nxt.get("t", 0)) + 0.5
                        break
            if max(s0, e0) < min(s1, e1):
                sample["aligned_to_event"] = True
                sample["aligned_event"] = {"kind": ev.get("kind"),
                                           "token": ev.get("token", ""),
                                           "t": ev.get("t", 0),
                                           "volume": ev.get("volume", -1)}
                sample["alignment_note"] = "same-day time-of-day overlap"
                return
        sample["aligned_to_event"] = False
        sample["alignment_note"] = "no audible event overlaps the sample window"
    except Exception as exc:
        sample["aligned_to_event"] = False
        sample["alignment_note"] = f"alignment_error: {type(exc).__name__}: {exc}"


def wav_metrics(path: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "path": str(path), "exists": path.is_file(), "ok": False,
        "sample_rate": 0, "channels": 0, "sample_width": 0,
        "frames": 0, "duration_s": 0.0, "rms_dbfs": -120.0,
        "peak_dbfs": -120.0, "non_silent_ratio": 0.0,
        "pcm_sha256": "", "error": "",
    }
    if not path.is_file():
        out["error"] = "missing"
        return out
    try:
        with wave.open(str(path), "rb") as w:
            out["sample_rate"] = w.getframerate()
            out["channels"] = w.getnchannels()
            out["sample_width"] = w.getsampwidth()
            n = w.getnframes()
            out["frames"] = n
            out["duration_s"] = round(n / float(w.getframerate() or 1), 3)
            raw = w.readframes(n)
        out["pcm_sha256"] = hashlib.sha256(raw).hexdigest()
        if out["sample_width"] == 2:
            a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
        elif out["sample_width"] == 1:
            a = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        elif out["sample_width"] == 4:
            a = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
        else:
            out["error"] = f"unsupported sample width {out['sample_width']}"
            return out
        if out["channels"] > 1 and a.size:
            a = a.reshape(-1, out["channels"]).mean(axis=1)
        if a.size == 0:
            out["ok"] = True
            return out
        out["rms_dbfs"] = round(float(20.0 * math.log10(max(1e-9, float(np.sqrt(np.mean(a * a)))))), 2)
        out["peak_dbfs"] = round(float(20.0 * math.log10(max(1e-9, float(np.max(np.abs(a)))))), 2)
        win = max(1, int(out["sample_rate"] * 0.05))
        nwin = max(1, a.size // win)
        rms = np.sqrt(np.mean(a[:nwin * win].reshape(nwin, win) ** 2, axis=1))
        out["non_silent_ratio"] = round(float(np.mean(rms > 0.001)), 4)
        out["ok"] = True
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def ffmpeg_decode(src: Path, dst_wav: Path, max_seconds: float) -> Dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"ok": False, "error": "ffmpeg_not_found"}
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-y", "-i", str(src),
           "-t", str(max_seconds), "-ac", "2", "-ar", "48000",
           "-acodec", "pcm_s16le", str(dst_wav)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                              creationflags=CREATE_NO_WINDOW)
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    if proc.returncode != 0 or not dst_wav.is_file():
        return {"ok": False, "error": f"ffmpeg_exit={proc.returncode}",
                "stderr_tail": (proc.stderr or "")[-300:]}
    return {"ok": True, "cmd": cmd}


def resolve_event_asset(event: Dict[str, Any], root: Path,
                        bgm_catalog: Dict[str, str],
                        voice_catalog: Dict[str, str]) -> Optional[Path]:
    kind = event.get("kind")
    if kind == "voice":
        token = event.get("token", "")
        rel = event.get("path", "")
        if not rel and token:
            rel = voice_catalog.get(token, "")
    elif kind == "bgm":
        rel = bgm_catalog.get(event.get("hash", ""), "")
    elif kind == "se":
        rel = ""
    else:
        rel = ""
    if not rel:
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = root / rel
    return p


# ---------------------------------------------------------------------------
# Live window capture (legacy evidence only; never used for pass)
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.GetWindowDC.restype = ctypes.c_void_p
user32.GetWindowDC.argtypes = [ctypes.c_void_p]
user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.RECT)]
user32.GetWindowRect.restype = wt.BOOL
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
user32.PrintWindow.restype = wt.BOOL
user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.ReleaseDC.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.EnumWindows.restype = wt.BOOL
gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
gdi32.SelectObject.restype = ctypes.c_void_p
gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
gdi32.BitBlt.restype = wt.BOOL
gdi32.BitBlt.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                         ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
                         ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.GetDIBits.restype = ctypes.c_int
gdi32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.UINT,
                             wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
gdi32.DeleteObject.restype = wt.BOOL
gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
gdi32.DeleteDC.restype = wt.BOOL
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = ctypes.c_void_p
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wt.DWORD,
                                               wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wt.BOOL


def process_exe(pid: int) -> Optional[Path]:
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        size = wt.DWORD(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return Path(buf.value)
    finally:
        kernel32.CloseHandle(h)
    return None


def find_hwnd(pid: int) -> Optional[int]:
    found: List[Tuple[int, int]] = []

    @WNDENUMPROC
    def cb(hwnd, _):
        p = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            rect = wt.RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
                if area > 0:
                    found.append((area, int(hwnd)))
        return True

    user32.EnumWindows(cb, 0)
    found.sort(reverse=True)
    return found[0][1] if found else None


def capture_window(hwnd: int, path: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {"ok": False, "hwnd": hwnd, "path": str(path),
                           "method": "", "error": "", "width": 0, "height": 0}
    if Image is None:
        out["error"] = "PIL unavailable"
        return out
    rect = wt.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        out["error"] = "GetWindowRect_failed"
        return out
    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w <= 0 or h <= 0:
        out["error"] = "bad_rect"
        return out
    out["width"], out["height"] = w, h

    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG),
                    ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                    ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                    ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                    ("biClrImportant", wt.DWORD)]

    class BI(ctypes.Structure):
        _fields_ = [("bmiHeader", BIH), ("bmiColors", wt.DWORD * 3)]

    hdc = user32.GetWindowDC(hwnd)
    if not hdc:
        out["error"] = "GetWindowDC_failed"
        return out
    mdc = bmp = old = None
    try:
        mdc = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        if not mdc or not bmp:
            out["error"] = "create_dc_bitmap_failed"
            return out
        old = gdi32.SelectObject(mdc, bmp)
        bmi = BI()
        bmi.bmiHeader.biSize = ctypes.sizeof(BIH)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0
        buf = ctypes.create_string_buffer(w * h * 4)
        ok = user32.PrintWindow(hwnd, mdc, PW_RENDERFULLCONTENT)
        method = "PrintWindow(2)"
        if not ok:
            ok = user32.PrintWindow(hwnd, mdc, 0)
            method = "PrintWindow(0)"
        if not ok:
            ok = gdi32.BitBlt(mdc, 0, 0, w, h, hdc, 0, 0, SRCCOPY)
            method = "BitBlt"
        if not ok:
            out["error"] = "printwindow_bitblt_failed"
            return out
        gdi32.SelectObject(mdc, old)
        old = None
        got = gdi32.GetDIBits(hdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
        if got != h:
            out["error"] = f"GetDIBits_{got}_of_{h}"
            return out
        im = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1)
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path, "PNG")
        out.update({"ok": True, "method": method})
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        if old and mdc:
            gdi32.SelectObject(mdc, old)
        if bmp:
            gdi32.DeleteObject(bmp)
        if mdc:
            gdi32.DeleteDC(mdc)
        user32.ReleaseDC(hwnd, hdc)
    return out


# ---------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------
def classify_frames(frames: List[Dict[str, Any]], print_frames: List[Dict[str, Any]]) -> Dict[str, Any]:
    engine = [f for f in frames if f.get("source") in ("engine_layers", "engine_text_layer")]
    composites = [f for f in engine if f.get("composite_metrics", {}).get("exists")]
    text_layers = [f for f in engine if f.get("text_metrics", {}).get("exists")]
    print_nonblank = [f for f in print_frames if f.get("metrics", {}).get("nonblank")]
    print_blank = [f for f in print_frames if f.get("metrics", {}).get("exists")
                   and not f.get("metrics", {}).get("nonblank")]
    engine_nonblank = [f for f in composites if f["composite_metrics"].get("nonblank")]
    text_nonblank = [f for f in text_layers if f["text_metrics"].get("nonblank")]

    if engine_nonblank and print_blank:
        chain = "printwindow_chain_blank_engine_frame_nonblank"
    elif engine_nonblank and print_nonblank:
        chain = "both_nonblank"
    elif engine_nonblank and not print_frames:
        chain = "engine_frame_nonblank_no_printwindow"
    elif not composites and text_nonblank and print_blank:
        chain = "no_engine_composite_printwindow_blank_text_layer_nonblank"
    elif not composites and text_nonblank:
        chain = "no_engine_composite_text_layer_nonblank"
    elif not composites and not text_nonblank:
        chain = "engine_capture_absent"
    elif composites and not engine_nonblank and text_nonblank:
        chain = "composite_blank_text_layer_nonblank"
    elif composites and not engine_nonblank and not text_nonblank:
        chain = "composite_and_text_layer_blank"
    else:
        chain = "inconclusive"

    distinct = 0
    if len(engine_nonblank) >= 2:
        first = Path(engine_nonblank[0]["composite"]["path"])
        if any(images_differ(first, Path(f["composite"]["path"]))
               for f in engine_nonblank[1:]):
            distinct = 2
        else:
            distinct = 1
    elif engine_nonblank:
        distinct = 1
    # Scene change must be judged on the background/primary layer, not on the
    # 9x8 dHash of the whole frame (text-only changes collapse to 0 bits).
    layer_hashes = set()
    text_hashes = set()
    for f in engine_nonblank:
        lm = (f.get("layers") or {}).get("layer") or {}
        fp = lm.get("file", "")
        if fp and Path(fp).is_file():
            try:
                layer_hashes.add(sha256_file(Path(fp)))
            except Exception:
                pass
        tm = f.get("text_metrics") or {}
        if tm.get("sha256"):
            text_hashes.add(tm["sha256"])
    nonblank_fraction = (len(engine_nonblank) / float(len(composites))
                         if composites else 0.0)
    return {
        "engine_composite_count": len(composites),
        "engine_composite_nonblank": len(engine_nonblank),
        "engine_text_layer_count": len(text_layers),
        "engine_text_layer_nonblank": len(text_nonblank),
        "printwindow_count": len(print_frames),
        "printwindow_blank": len(print_blank),
        "distinct_engine_composites": distinct,
        "nonblank_fraction": round(nonblank_fraction, 4),
        "scene_change_proven": len(layer_hashes) >= 2,
        "background_layer_distinct": len(layer_hashes),
        "text_change_proven": len(text_hashes) >= 2,
        "classification": chain,
    }


def frame_verdict(frames: List[Dict[str, Any]], print_frames: List[Dict[str, Any]],
                  chain: Dict[str, Any]) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    comps = [f["composite_metrics"] for f in frames
             if f.get("composite_metrics", {}).get("exists")]
    text = [f["text_metrics"] for f in frames
            if f.get("text_metrics", {}).get("exists")]
    if comps:
        nonblank = [c for c in comps if c.get("nonblank")]
        if not nonblank:
            reasons.append("engine composite exists but has no content pixels")
            return "fail", reasons
        if len(comps) == 1:
            reasons.append("only one engine composite; scene-to-scene difference unproven")
            return "inconclusive", reasons
        if len(nonblank) < 2:
            reasons.append("fewer than two nonblank engine composites")
            return "inconclusive", reasons
        if chain["distinct_engine_composites"] < 2:
            reasons.append("engine composites are visually identical after "
                           "nonblank filtering (mean-abs-diff)")
            return "inconclusive", reasons
        if chain.get("nonblank_fraction", 1.0) < 0.5:
            reasons.append(
                f"only {len(nonblank)}/{len(comps)} composites are nonblank; "
                "the rest are covered by an opaque transition/overlay, so the "
                "sample cannot prove a continuous visible scene")
            return "inconclusive", reasons
        reasons.append(f"{len(nonblank)}/{len(comps)} engine composites nonblank, "
                       f"distinct={chain['distinct_engine_composites']}, "
                       f"background_layers={chain.get('background_layer_distinct')}, "
                       f"scene_change={chain.get('scene_change_proven')}, "
                       f"text_change={chain.get('text_change_proven')}")
        return "pass", reasons
    if text:
        if any(t.get("nonblank") for t in text):
            reasons.append("engine text layer has content but no full composite was captured")
            return "inconclusive", reasons
        reasons.append("engine text layer is blank")
        return "fail", reasons
    if print_frames:
        reasons.append("PrintWindow frames are not sufficient for a frame verdict")
        return "inconclusive", reasons
    reasons.append("no frame evidence")
    return "inconclusive", reasons


def text_verdict(frames: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    text_frames = [f for f in frames if f.get("text_metrics", {}).get("exists")]
    if not text_frames:
        reasons.append("no engine text layer captured")
        return "inconclusive", reasons
    best = None
    for f in text_frames:
        ocr = f.get("ocr_text_layer") or {}
        expected = f.get("expected_chars")
        chars = int(ocr.get("chars", 0) or 0) if ocr.get("ok") else 0
        ink = int(f["text_metrics"].get("text_ink", 0) or 0)
        score = 0.0
        if expected and expected > 0:
            score = chars / float(expected)
        rank = (chars, score, ink)
        if best is None or rank > best[0]:
            best = (rank, f, chars, expected, ink, score)
    if best is None:
        reasons.append("engine text layer exists but no readable evidence")
        return "inconclusive", reasons
    _, f, chars, expected, ink, score = best
    if chars >= 4 and (not expected or expected <= 0 or score >= 0.25):
        if expected:
            reasons.append(f"best OCR {chars} chars vs expected {expected} (ratio {score:.2f})")
        else:
            reasons.append(f"best OCR {chars} chars on engine text layer")
        return "pass", reasons
    if ink > 0:
        reasons.append(f"text ink present ({ink} px) but best OCR is {chars} chars")
        return "inconclusive", reasons
    reasons.append("text layer has no ink and no OCR text")
    return "fail", reasons


def audio_verdict(audio: Dict[str, Any]) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    events = audio.get("events", [])
    sample = audio.get("sample") or {}
    decoded = audio.get("decoded", [])
    states = audio.get("states", [])
    play_events = [e for e in events if e.get("action") == "play"]
    audible_events = [e for e in play_events if int(e.get("volume", -1)) > 0]
    if sample.get("ok") and sample.get("non_silent_ratio", 0) > 0.01:
        if sample.get("aligned_to_event"):
            reasons.append("process sample is non-silent and aligned to an audible event")
            return "pass", reasons
        reasons.append("process sample is non-silent but event alignment is unproven")
        return "inconclusive", reasons
    if sample.get("exists"):
        reasons.append("process sample exists but is silent or unusable")
        return "inconclusive", reasons
    if decoded:
        good = [d for d in decoded
                if (d.get("pcm") or {}).get("ok")
                and (d.get("pcm") or {}).get("non_silent_ratio", 0) > 0.01]
        audible_good = [d for d in good if d.get("event_audible")]
        if audible_good:
            reasons.append(f"{len(audible_good)}/{len(decoded)} decoded assets contain "
                           "non-silent PCM on a non-zero-volume event; "
                           "this is decoded source data, not the run's mixed output")
        elif good:
            reasons.append(f"{len(good)}/{len(decoded)} decoded assets contain non-silent "
                           "PCM, but their play events were muted")
        else:
            reasons.append("decoded assets exist but are silent or failed")
    if audio.get("unresolved_play_events"):
        reasons.append(f"{len(audio['unresolved_play_events'])} play event(s) have no "
                       "resolvable local asset (event layer only)")
    if states:
        playing = [s for s in states if s.get("status") == "play" and int(s.get("volume", 0)) > 0]
        moving = [s for s in playing if int(s.get("position", 0)) > 0]
        if moving:
            reasons.append(f"{len(moving)} buffer state(s) playing with non-zero position/volume")
    if not audible_events and play_events:
        reasons.append("all play events are muted (volume<=0)")
    if not play_events and not states:
        reasons.append("no audio event/state evidence")
    if not sample:
        reasons.append("no process-loopback/Frida sample; audibility is unproven")
    return "inconclusive", reasons


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
def make_test_image(path: Path, text: str, background: Tuple[int, int, int, int],
                    box: bool = True) -> None:
    im = Image.new("RGBA", (800, 600), background)
    d = ImageDraw.Draw(im)
    if box:
        d.rectangle([0, 360, 799, 599], fill=(16, 16, 16, 255))
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except Exception:
        font = ImageFont.load_default()
    d.text((30, 400), text, fill=(255, 255, 255, 255), font=font)
    im.save(path)


def make_test_wav(path: Path, tone: bool, seconds: float = 1.0,
                  rate: int = 48000) -> None:
    n = int(rate * seconds)
    if tone:
        t = np.arange(n, dtype=np.float32) / rate
        a = (0.25 * np.sin(2 * math.pi * 440.0 * t) * 32767).astype("<i2")
    else:
        a = np.zeros(n, dtype="<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.tobytes())


def run_selftest(out_dir: Path) -> int:
    if Image is None or np is None:
        print("SELFTEST_FAIL missing PIL/numpy", file=sys.stderr)
        return 4
    root = out_dir / "selftest"
    root.mkdir(parents=True, exist_ok=True)
    blank = root / "blank.png"
    text1 = root / "text1.png"
    text2 = root / "text2.png"
    Image.new("RGBA", (800, 600), (255, 255, 255, 255)).save(blank)
    make_test_image(text1, "TEST ALPHA 123", (16, 16, 16, 255))
    make_test_image(text2, "SECOND LINE 456", (16, 16, 16, 255))
    silent = root / "silent.wav"
    tone = root / "tone.wav"
    make_test_wav(silent, False)
    make_test_wav(tone, True)
    checks: List[Tuple[str, bool, str]] = []

    b = image_metrics(blank)
    checks.append(("blank_not_nonblank", not b["nonblank"], f"uniq={b['unique_colors']}"))
    t1 = image_metrics(text1, crop=(0, 360, 800, 600))
    checks.append(("text1_nonblank", t1["nonblank"], f"ink={t1['text_ink']}"))
    t2 = image_metrics(text2, crop=(0, 360, 800, 600))
    diff = image_mean_abs_diff(text1, text2, (0, 360, 800, 600))
    checks.append(("text1_text2_distinct",
                   images_differ(text1, text2, (0, 360, 800, 600), 0.2),
                   f"mean_abs_diff={diff:.3f} hamming={hamming_hex(t1['dhash'], t2['dhash'])}"))
    s = wav_metrics(silent)
    checks.append(("silent_is_silent", s["ok"] and s["non_silent_ratio"] <= 0.01,
                   f"ns={s['non_silent_ratio']}"))
    t = wav_metrics(tone)
    checks.append(("tone_is_nonsilent", t["ok"] and t["non_silent_ratio"] > 0.5,
                   f"ns={t['non_silent_ratio']} rms={t['rms_dbfs']}"))
    ocr = run_ocr(out_dir, text1)
    checks.append(("ocr_available", bool(ocr.get("ok")),
                   json.dumps(ocr, ensure_ascii=False)[:200]))

    failed = [c for c in checks if not c[1]]
    result = {
        "schema": SCHEMA, "selftest": True,
        "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
        "passed": len(checks) - len(failed), "failed": len(failed),
        "status": "pass" if not failed else "fail",
    }
    (root / "selftest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not failed else 1


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="OT runtime A/V evidence (engine layers + audio)")
    ap.add_argument("--out", required=True, help="output directory (will be created)")
    ap.add_argument("--pid", type=int, default=0)
    ap.add_argument("--hwnd", default="", help="window handle, decimal or 0x...")
    ap.add_argument("--game-dir", default="")
    ap.add_argument("--log", default="", help="console stdout log containing [OTAV]/[OTK10]")
    ap.add_argument("--frame-dir", default="", help="directory containing otav_*.png")
    ap.add_argument("--frame-prefix", default="")
    ap.add_argument("--seq-ranges", default="",
                    help="analyze only these seqs, e.g. 1-8,250-257,500-507")
    ap.add_argument("--analyze-max-frames", type=int, default=0,
                    help="hard bound on engine frames analyzed (0=all)")
    ap.add_argument("--printwindow-frame", action="append", default=[],
                    help="legacy PrintWindow PNG (may repeat)")
    ap.add_argument("--printwindow-dir", default="")
    ap.add_argument("--text-layer", action="append", default=[],
                    help="engine text-layer PNG (may repeat)")
    ap.add_argument("--text-layer-dir", default="")
    ap.add_argument("--text-layer-glob", default="ot_pace_text_*.png")
    ap.add_argument("--text-map", default="", help="local OT text map for ptr/length consistency")
    ap.add_argument("--content-crop", default="8,39,800,600",
                    help="PrintWindow client crop x,y,w,h (default 8,39,800,600)")
    ap.add_argument("--text-region", default="0,360,800,600",
                    help="text region x,y,w,h (default 0,360,800,600)")
    ap.add_argument("--ocr", choices=("auto", "off"), default="auto")
    ap.add_argument("--ocr-lang", default="")
    ap.add_argument("--audio-wav", default="", help="optional process-loopback/Frida PCM WAV")
    ap.add_argument("--audio-start-unix", type=float, default=0.0,
                    help="wall-clock start of --audio-wav, for event alignment")
    ap.add_argument("--audio-event-log", default="")
    ap.add_argument("--audio-asset-root", default="")
    ap.add_argument("--bgm-catalog", default="")
    ap.add_argument("--voice-catalog", default="")
    ap.add_argument("--audio-max-seconds", type=float, default=8.0)
    ap.add_argument("--no-audio-decode", action="store_true")
    ap.add_argument("--keep-audio", action="store_true", default=True)
    ap.add_argument("--json-out", default="")
    ap.add_argument("--summary-out", default="")
    ap.add_argument("--request-capture", action="store_true")
    ap.add_argument("--request-timeout", type=float, default=20.0)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.selftest:
        return run_selftest(out_dir)
    if _IMPORT_ERROR is not None:
        print(f"input_error: {_IMPORT_ERROR}", file=sys.stderr)
        return 4

    # Resolve game dir from PID when possible.
    game_dir = Path(args.game_dir).resolve() if args.game_dir else None
    exe = process_exe(args.pid) if args.pid else None
    if game_dir is None and exe is not None:
        # candidate/ot/runtime/tvpwin32.exe -> candidate/ot/game
        if exe.parent.name.lower() == "runtime":
            game_dir = exe.parent.parent / "game"
        else:
            game_dir = exe.parent
    if game_dir is None and args.audio_asset_root:
        game_dir = Path(args.audio_asset_root).resolve()
    if game_dir is None:
        game_dir = Path(".").resolve()

    # Optional on-demand engine capture: write the flag, wait for new files.
    request_result: Dict[str, Any] = {"requested": False}
    if args.request_capture:
        flag = game_dir / "otav_request.flag"
        search_dirs = [game_dir, out_dir]
        if game_dir.name.lower() == "game":
            search_dirs.append(game_dir.parent / "runtime" / "savedata")
        if args.frame_dir:
            search_dirs.append(Path(args.frame_dir).resolve())
        before = set()
        for d in search_dirs:
            if d.is_dir():
                before |= set(d.glob("otav_*.png"))
        try:
            flag.write_text("190\n", encoding="ascii")
            request_result.update({"requested": True, "flag": str(flag),
                                   "search_dirs": [str(d) for d in search_dirs]})
        except Exception as exc:
            request_result.update({"requested": False, "error": f"{type(exc).__name__}: {exc}"})
        deadline = time.time() + max(1.0, args.request_timeout)
        while time.time() < deadline:
            now = set()
            for d in search_dirs:
                if d.is_dir():
                    now |= set(d.glob("otav_*.png"))
            if now - before:
                request_result["new_files"] = len(now - before)
                break
            time.sleep(0.5)
        else:
            request_result["timed_out"] = True
        try:
            flag.unlink()
        except Exception:
            pass

    log_path = Path(args.log).resolve() if args.log else None
    log_paths: List[Path] = []
    if log_path:
        # krkr.console.log carries FRAME/LAYER (UTF-16LE); console.stdout often
        # carries only TEXT/AUDIO/DONE.  Auto-merge both siblings.
        for name in ("krkr.console.log", "console.stdout.txt"):
            p = log_path.parent / name
            if p.is_file() and p.resolve() not in log_paths:
                log_paths.append(p.resolve())
        if log_path not in log_paths:
            log_paths.insert(0, log_path)
        log_paths.sort(key=lambda p: 0 if p.name.lower() == "krkr.console.log" else 1)
    frames_meta: Dict[int, FrameMeta] = {}
    for lp in log_paths:
        merge_frames(frames_meta, parse_otav_log(lp))
    seq_filter = parse_seq_ranges(args.seq_ranges)
    if seq_filter:
        frames_meta = {s: fr for s, fr in frames_meta.items() if s in seq_filter}
    if args.analyze_max_frames > 0 and len(frames_meta) > args.analyze_max_frames:
        keep = set(sorted(frames_meta)[:args.analyze_max_frames])
        frames_meta = {s: fr for s, fr in frames_meta.items() if s in keep}
    if args.frame_dir:
        fd = Path(args.frame_dir).resolve()
        found = discover_layer_frames(fd, args.frame_prefix)
        for seq, fr in found.items():
            if seq_filter and seq not in seq_filter:
                continue
            if seq not in frames_meta:
                frames_meta[seq] = fr
            else:
                # A truncated log may have FRAME but miss LAYER lines.
                for name, lm in fr.layers.items():
                    if name not in frames_meta[seq].layers:
                        frames_meta[seq].layers[name] = lm
    elif not frames_meta:
        # Try game-dir / savedata globs for otav_*.png.
        for cand in (game_dir, game_dir.parent / "runtime" / "savedata"):
            if cand.is_dir():
                found = discover_layer_frames(cand, args.frame_prefix)
                if found:
                    frames_meta = found
                    break

    if seq_filter:
        frames_meta = {s: fr for s, fr in frames_meta.items() if s in seq_filter}
    if args.analyze_max_frames > 0 and len(frames_meta) > args.analyze_max_frames:
        keep = set(sorted(frames_meta)[:args.analyze_max_frames])
        frames_meta = {s: fr for s, fr in frames_meta.items() if s in keep}

    text_crop = tuple(parse_int(x) for x in args.text_region.split(",")) if args.text_region else None
    if text_crop and len(text_crop) != 4:
        text_crop = (0, 360, 800, 600)
    content_crop = tuple(parse_int(x) for x in args.content_crop.split(",")) if args.content_crop else None
    if content_crop and len(content_crop) != 4:
        content_crop = None

    text_map: Dict[str, str] = load_text_map(Path(args.text_map).resolve()) if args.text_map else {}

    # Engine frames
    frames_out: List[Dict[str, Any]] = []
    for seq in sorted(frames_meta):
        fr = frames_meta[seq]
        if not fr.layers:
            continue
        comp = composite_layers(fr, out_dir, text_crop or (0, 360, 800, 600))
        comp_metrics = image_metrics(Path(comp["path"])) if comp.get("path") else {}
        text_meta = fr.layers.get("text")
        text_metrics = image_metrics(Path(text_meta.file)) if text_meta and text_meta.file else {}
        expected = parse_int(fr.text.get("chars", "-1"))
        item: Dict[str, Any] = {
            "seq": seq, "tag": fr.tag, "source": "engine_layers",
            "layers": {n: {"file": lm.file, "ok": lm.ok, "visible": lm.visible,
                           "opacity": lm.opacity, "type": lm.ltype}
                       for n, lm in fr.layers.items()},
            "composite": comp,
            "composite_metrics": comp_metrics,
            "text_meta": text_meta.__dict__ if text_meta else None,
            "text_metrics": text_metrics,
            "text_state": fr.text,
            "audio_states": fr.audio,
            "expected_chars": expected if expected >= 0 else None,
        }
        if text_metrics.get("exists") and args.ocr == "auto":
            item["ocr_text_layer"] = run_ocr(out_dir, Path(text_meta.file),
                                             args.ocr_lang) if text_meta else {}
        if comp_metrics.get("exists") and text_crop and args.ocr == "auto":
            crop_path = out_dir / f"ocr_crop_{seq:04d}.png"
            try:
                Image.open(Path(comp["path"])).convert("RGBA").crop(text_crop).save(crop_path)
                item["ocr_composite_text_region"] = run_ocr(out_dir, crop_path, args.ocr_lang)
            except Exception as exc:
                item["ocr_composite_text_region"] = {"ok": False,
                                                     "error": f"{type(exc).__name__}: {exc}"}
        frames_out.append(item)

    # Text-layer-only evidence (existing live-153-09 savedata snapshots)
    text_only_paths: List[Path] = [Path(p).resolve() for p in args.text_layer]
    if args.text_layer_dir:
        tdir = Path(args.text_layer_dir).resolve()
        text_only_paths += sorted(tdir.glob(args.text_layer_glob))
    text_only_out: List[Dict[str, Any]] = []
    for p in text_only_paths:
        if not p.is_file():
            continue
        m = image_metrics(p)
        item = {"source": "engine_text_layer", "path": str(p), "text_metrics": m}
        if args.ocr == "auto" and m.get("nonblank"):
            item["ocr_text_layer"] = run_ocr(out_dir, p, args.ocr_lang)
        text_only_out.append(item)

    # PrintWindow evidence
    print_paths: List[Path] = [Path(p).resolve() for p in args.printwindow_frame]
    if args.printwindow_dir:
        print_paths += sorted(Path(args.printwindow_dir).resolve().glob("*.png"))
    print_out: List[Dict[str, Any]] = []
    if (args.pid or args.hwnd) and not print_paths:
        hwnd = parse_int(args.hwnd) if args.hwnd else (find_hwnd(args.pid) if args.pid else 0)
        if hwnd:
            p = out_dir / f"printwindow_{int(time.time())}.png"
            cap = capture_window(hwnd, p)
            if cap.get("ok"):
                print_paths.append(p)
            else:
                print_out.append({"source": "printwindow", "capture": cap})
    for p in print_paths:
        m = image_metrics(p, content_crop)
        print_out.append({"source": "printwindow", "path": str(p), "metrics": m})

    all_frames = frames_out + text_only_out
    chain = classify_frames(frames_out + text_only_out, print_out)
    f_status, f_reasons = frame_verdict(frames_out + text_only_out, print_out, chain)
    t_status, t_reasons = text_verdict(frames_out + text_only_out)

    # Audio
    audio_log = (Path(args.audio_event_log).resolve() if args.audio_event_log
                 else (log_paths[0] if log_paths else log_path))
    events = parse_audio_events(audio_log) if audio_log else []
    audio_root = Path(args.audio_asset_root).resolve() if args.audio_asset_root else game_dir
    bgm_catalog = load_catalog(Path(args.bgm_catalog).resolve()) if args.bgm_catalog else load_catalog(game_dir / "ot_bgm_catalog.tjs")
    voice_catalog = load_catalog(Path(args.voice_catalog).resolve()) if args.voice_catalog else load_catalog(game_dir / "ot_voice_catalog.tjs")

    decoded: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, Any]] = []
    if not args.no_audio_decode:
        seen: set = set()
        unresolved_keys: set = set()
        for ev in events:
            if ev.get("action") != "play":
                continue
            asset = resolve_event_asset(ev, audio_root, bgm_catalog, voice_catalog)
            if asset is None or not asset.is_file():
                ukey = (ev.get("kind"), ev.get("token", ""), ev.get("hash", ""))
                if ukey not in unresolved_keys:
                    unresolved_keys.add(ukey)
                    unresolved.append({"kind": ev.get("kind"),
                                       "token": ev.get("token", ""),
                                       "hash": ev.get("hash", ""),
                                       "volume": ev.get("volume", -1),
                                       "t": ev.get("t", 0)})
                continue
            key = str(asset)
            if key in seen:
                continue
            seen.add(key)
            if len(decoded) >= 6:
                continue
            tag = ev.get("token") or ev.get("hash") or asset.stem
            dst = out_dir / "audio" / f"decoded_{ev.get('kind')}_{tag[:40]}.wav"
            dec = ffmpeg_decode(asset, dst, args.audio_max_seconds)
            item = {"kind": ev.get("kind"), "asset": str(asset), "event": ev,
                    "event_volume": ev.get("volume", -1),
                    "event_audible": int(ev.get("volume", -1)) > 0,
                    "decode": dec}
            if dec.get("ok"):
                item["pcm"] = wav_metrics(dst)
            decoded.append(item)

    sample: Optional[Dict[str, Any]] = None
    if args.audio_wav:
        src = Path(args.audio_wav).resolve()
        tmp = out_dir / "audio" / "sample_16k48.wav"
        dec = ffmpeg_decode(src, tmp, 600.0)
        if dec.get("ok"):
            sample = wav_metrics(tmp)
            sample["source"] = str(src)
            sample["converted"] = str(tmp)
            if args.audio_start_unix > 0:
                align_sample_to_events(sample, events, args.audio_start_unix)
            else:
                sample["aligned_to_event"] = False
                sample["alignment_note"] = "no --audio-start-unix; audibility remains unproven"
        else:
            sample = {"ok": False, "exists": src.is_file(), "error": dec.get("error"),
                      "source": str(src)}

    audio_summary = {
        "events": events,
        "states": [a for f in frames_out for a in f.get("audio_states", [])],
        "decoded": decoded,
        "unresolved_play_events": unresolved,
        "sample": sample,
        "play_events": len([e for e in events if e.get("action") == "play"]),
        "audible_play_events": len([e for e in events if e.get("action") == "play"
                                    and int(e.get("volume", -1)) > 0]),
        "muted_play_events": len([e for e in events if e.get("action") == "play"
                                  and int(e.get("volume", -1)) <= 0]),
    }
    a_status, a_reasons = audio_verdict(audio_summary)

    # Overall: pass only when all three are pass.
    statuses = [f_status, t_status, a_status]
    if "fail" in statuses:
        overall = "fail"
    elif all(s == "pass" for s in statuses):
        overall = "pass"
    else:
        overall = "inconclusive"
    overall_reasons = []
    if f_status != "pass":
        overall_reasons += [f"frame: {r}" for r in f_reasons]
    if t_status != "pass":
        overall_reasons += [f"text: {r}" for r in t_reasons]
    if a_status != "pass":
        overall_reasons += [f"audio: {r}" for r in a_reasons]

    result = {
        "schema": SCHEMA,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "inputs": {
            "pid": args.pid, "hwnd": args.hwnd, "game_dir": str(game_dir),
            "log": str(log_path) if log_path else "",
            "logs": [str(p) for p in log_paths],
            "frame_dir": str(Path(args.frame_dir).resolve()) if args.frame_dir else "",
            "audio_wav": str(Path(args.audio_wav).resolve()) if args.audio_wav else "",
            "ocr": args.ocr,
        },
        "request": request_result,
        "capture_chain": chain,
        "frames": frames_out,
        "text_layer_only": text_only_out,
        "printwindow": print_out,
        "frame_status": f_status,
        "text_status": t_status,
        "audio": audio_summary,
        "audio_status": a_status,
        "overall_status": overall,
        "reasons": overall_reasons,
        "human_review": {
            "required": True,
            "artifacts": {
                "composites": [f["composite"].get("path") for f in frames_out
                               if f.get("composite", {}).get("path")],
                "text_layers": [f["text_meta"]["file"] for f in frames_out
                                if f.get("text_meta") and f["text_meta"].get("file")],
                "decoded_audio": [d["pcm"]["path"] for d in decoded
                                  if d.get("pcm", {}).get("path")],
                "sample_audio": sample.get("converted") if sample else "",
            },
        },
    }
    json_out = Path(args.json_out).resolve() if args.json_out else out_dir / "evidence.json"
    json_out.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    summary_out = Path(args.summary_out).resolve() if args.summary_out else out_dir / "summary.md"
    summary_out.write_text(render_summary(result), encoding="utf-8")
    print(json.dumps({
        "overall_status": overall,
        "frame_status": f_status,
        "text_status": t_status,
        "audio_status": a_status,
        "capture_chain": chain["classification"],
        "json": str(json_out),
        "summary": str(summary_out),
    }, ensure_ascii=False, indent=2))
    return 0 if overall == "pass" else (3 if overall == "fail" else 2)


def render_summary(result: Dict[str, Any]) -> str:
    lines = [
        "# OT runtime A/V evidence (derived metadata only)",
        "",
        f"- generated: {result.get('generated_at', '')}",
        f"- overall: **{result.get('overall_status')}**",
        f"- frame: **{result.get('frame_status')}**",
        f"- text: **{result.get('text_status')}**",
        f"- audio: **{result.get('audio_status')}**",
        f"- capture chain: `{result.get('capture_chain', {}).get('classification')}`",
        f"- nonblank fraction: {result.get('capture_chain', {}).get('nonblank_fraction')}",
        f"- background layers: {result.get('capture_chain', {}).get('background_layer_distinct')}"
        f" ｜ scene_change: {result.get('capture_chain', {}).get('scene_change_proven')}"
        f" ｜ text_change: {result.get('capture_chain', {}).get('text_change_proven')}",
        "",
        "## Frame evidence",
    ]
    for f in result.get("frames", []):
        cm = f.get("composite_metrics", {})
        tm = f.get("text_metrics", {})
        ocr = f.get("ocr_text_layer") or {}
        lines.append(
            f"- seq {f.get('seq')} tag={f.get('tag')} composite="
            f"{'yes' if cm.get('exists') else 'no'} nonblank={cm.get('nonblank')} "
            f"dhash={cm.get('dhash', '')[:8]} text_ink={tm.get('text_ink')} "
            f"ocr_chars={ocr.get('chars')} expected={f.get('expected_chars')}"
        )
    if result.get("text_layer_only"):
        lines.append("")
        lines.append("## Text-layer-only evidence")
        for f in result["text_layer_only"]:
            m = f.get("text_metrics", {})
            ocr = f.get("ocr_text_layer") or {}
            lines.append(f"- {Path(f.get('path', '')).name} nonblank={m.get('nonblank')} "
                         f"ink={m.get('text_ink')} ocr_chars={ocr.get('chars')}")
    lines += ["", "## PrintWindow evidence"]
    for f in result.get("printwindow", []):
        m = f.get("metrics", {})
        lines.append(f"- {Path(f.get('path', '')).name} nonblank={m.get('nonblank')} "
                     f"sha={m.get('sha256', '')[:12]} uniq={m.get('unique_colors')}")
    lines += ["", "## Audio layers"]
    a = result.get("audio", {})
    lines.append(f"- play events: {a.get('play_events')} "
                 f"(audible={a.get('audible_play_events')}, "
                 f"muted={a.get('muted_play_events')})")
    for d in a.get("decoded", []):
        p = d.get("pcm", {})
        lines.append(f"- decoded {d.get('kind')}: ok={p.get('ok')} "
                     f"event_audible={d.get('event_audible')} "
                     f"rms={p.get('rms_dbfs')} dBFS ns={p.get('non_silent_ratio')} "
                     f"pcm_sha={p.get('pcm_sha256', '')[:12]}")
    if a.get("unresolved_play_events"):
        lines.append(f"- unresolved play events: {len(a['unresolved_play_events'])}")
    s = a.get("sample") or {}
    lines.append(f"- process sample: {'present' if s else 'absent'} "
                 f"ok={s.get('ok')} rms={s.get('rms_dbfs')} ns={s.get('non_silent_ratio')}")
    lines += ["", "## Reasons"]
    lines += [f"- {r}" for r in result.get("reasons", [])]
    lines += ["", "Images/WAV stay local for human review. No story text is stored here."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
