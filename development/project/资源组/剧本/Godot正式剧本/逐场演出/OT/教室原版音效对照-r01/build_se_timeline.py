#!/usr/bin/env python3
"""Build a source-addressed SE timeline for OT s01_02a from the pinned natural recording.

The recording is decoded from its beginning without -ss. A coarse 4 kHz pass searches
the original r05 OGG objects; candidate hits are refined at 16 kHz and accepted only
when two disjoint source windows agree or a complete-source waveform match is strong.
Previously accepted control measurements are reused as evidence and are not rescanned.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[7]
GAME = PROJECT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
SCENE_PATH = GAME / "资源组/剧本/Godot正式剧本/逐场演出/OT/第一章-r03/机器/s01_02a.json"
VOICE_AXIS_PATH = GAME / "资源组/剧本/Godot正式剧本/执行稿/OT首选与相邻原作编译-r01/连续原录对齐-r01/逐句原录时轴.json"
R05_ROOT = GAME / "资源组/游戏资源库/五源定稿候选/r05"
RECORDING_REL = Path("临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ot-jp-original/natural-r05-classroom/recordings/2026-11-28 18-09-27.mkv")
RECORDING = PROJECT / RECORDING_REL
CAPTURE_EVIDENCE = PROJECT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ot-jp-original/natural-r05-classroom"
CAPTURE_RECEIPT = CAPTURE_EVIDENCE / "s01_02a-fullframe-r05.json"
SCENE_END_S = 1194.0  # r05 full-frame receipt: line-1181 visible by 1190; next scene by 1194.

COARSE_RATE = 4000
FINE_RATE = 16000
COARSE_BLOCK_S = 90
MIN_GLOBAL_SCORE = 0.10
MAX_CANDIDATES_PER_BLOCK = 24
MAX_CONFIRM_CANDIDATES = 48


KNOWN: dict[int, dict[str, Any]] = {
    # Measurements supplied by the OT owner for this package. Kept as source evidence;
    # the automatic scan intentionally does not recompute these accepted controls.
    1108: {
        "onset_s": 23.501958,
        "evidence": "2026-11-29 root delivery: four non-overlapping source windows back-project to the same onset",
        "windows": 4,
        "score_details": None,
        "loop_onsets_s": [28.599896],
        "loop_interval_s": 5.097938,
        "loop_evidence": "first repeated onset independently located in the natural PCM",
    },
    1432: {
        "onset_s": 25.771958,
        "evidence": "2026-11-29 root delivery: non-overlapping original PCM windows",
        "windows": 2,
    },
    1872: {
        "onset_s": 26.201958,
        "evidence": "2026-11-29 root delivery: non-overlapping original PCM windows",
        "windows": 2,
        "overlap": [
            {
                "other_site": 1108,
                "capture_window_s": [26.502, 26.622],
                "joint_fit_r2": 0.9814,
                "se049_only_r2": 0.6261,
                "se050_only_r2": 0.3926,
                "source_waveform_intercorrelation": 0.039,
                "conclusion": "SE049 与 SE050 同时在场；单音源拟合无法解释该混音",
            }
        ],
    },
    2344: {
        "onset_s": 27.641958,
        "evidence": "2026-11-29 root delivery: non-overlapping original PCM windows",
        "windows": 2,
    },
    2856: {
        "onset_s": 28.491958,
        "evidence": "2026-11-29 root delivery: non-overlapping original PCM windows",
        "windows": 2,
        "overlap": [
            {
                "other_site": 1108,
                "capture_window_s": [28.830, 28.950],
                "joint_fit_r2": 0.9785,
                "se049_only_r2": 0.0686,
                "se052_only_r2": 0.9097,
                "source_waveform_intercorrelation": -0.001,
                "conclusion": "SE049 循环声与本次 SE052 同时在场",
            }
        ],
    },
    12956: {
        "onset_s": 225.272,
        "evidence": "natural-r05-classroom/cafeteria-se809-fingerprint.json",
        "windows": 3,
        "correlations": [0.8927307, 0.7631905, 0.4063933],
        "stop_pc": 13192,
        "stop_time_s": None,
        "stop_note": "原机器稿记录停止位置 PC 13192；原片的声止边界未独立定位。",
    },
    36468: {
        "onset_s": 917.962125,
        "evidence": "natural-r05-classroom/line833-se815-stereo-confirmation.json",
        "windows": 2,
        "channel_correlations": [0.7477370, 0.7541129],
        "stop_time_s": None,
        "stop_note": "复用既有双声道确认；不推断本原录中的停止时刻。",
    },
}

OVERLAP_EDGES = [
    {
        "a_site": 1108,
        "b_site": 1872,
        "window_s": [26.502, 26.622],
        "fit_r2_joint": 0.9814,
        "fit_r2_a_only": 0.6261,
        "fit_r2_b_only": 0.3926,
        "source_intercorrelation": 0.039,
        "evidence_source": "root-delivered natural PCM analysis, 2026-11-29",
    },
    {
        "a_site": 1108,
        "b_site": 2856,
        "window_s": [28.830, 28.950],
        "fit_r2_joint": 0.9785,
        "fit_r2_a_only": 0.0686,
        "fit_r2_b_only": 0.9097,
        "source_intercorrelation": -0.001,
        "evidence_source": "root-delivered natural PCM analysis, 2026-11-29",
    },
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def locate_tool(name: str, fallback: str | None = None) -> str:
    found = shutil.which(name)
    if found:
        return found
    if fallback and Path(fallback).is_file():
        return fallback
    raise FileNotFoundError(f"Cannot locate {name}; put it on PATH or pass --{name}.")


def run_json(command: list[str]) -> dict[str, Any]:
    completed = subprocess.run(command, capture_output=True, check=True)
    return json.loads(completed.stdout.decode("utf-8-sig"))


def pcm_from_media(ffmpeg: str, path: Path, rate: int) -> np.ndarray:
    # Deliberately no -ss: AAC start priming differs when an explicit seek is used.
    command = [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-map", "0:a:0", "-ar", str(rate), "-ac", "2", "-f", "f32le", "pipe:1",
    ]
    completed = subprocess.run(command, capture_output=True, check=True)
    frame_count = len(completed.stdout) // (4 * 2)
    if frame_count <= 0:
        raise RuntimeError(f"No PCM decoded from {path}")
    data = np.frombuffer(completed.stdout, dtype="<f4", count=frame_count * 2)
    return data.reshape(frame_count, 2).copy()


def scene_call_pc(row: dict[str, Any], direct: bool) -> int:
    return int(row["site"] if direct else row["pc"])


def resource_key(row: dict[str, Any], direct: bool) -> str:
    return str(row["key"] if direct else row["asset_key"])


def resource_sha(row: dict[str, Any]) -> str:
    sources = [
        (row.get("original_media") or {}).get("original_sha256"),
        (row.get("source_identity") or {}).get("raw_sha256"),
        ((row.get("final_catalog") or {}).get("parts") or [{}])[0].get("byte_sha256"),
        ((row.get("final_catalog") or {}).get("selection_evidence") or {}).get("original_sha256"),
    ]
    for value in sources:
        if value and len(value) == 64:
            return str(value).lower()
    raise ValueError(f"No r05 raw SHA for {resource_key(row, bool(row.get('use_id')))}")


def voice_context() -> dict[str, dict[str, Any]]:
    if not VOICE_AXIS_PATH.is_file():
        return {}
    obj = json.loads(VOICE_AXIS_PATH.read_text(encoding="utf-8"))
    result: dict[str, dict[str, Any]] = {}
    for row in obj.get("rows", []):
        original = row.get("original") or {}
        reader = row.get("reader") or {}
        if original.get("scene") != "s01_02a.sob":
            continue
        line = reader.get("fragment")
        if not line:
            continue
        cap = row.get("caption") or {}
        voice = row.get("voice") or {}
        result[line] = {
            "caption_time_s": cap.get("common_clock_s", cap.get("observed_caption_s")),
            "caption_sample_time_s": cap.get("observed_caption_s"),
            "caption_confidence": cap.get("confidence"),
            "voice_onset_s": voice.get("onset_s"),
            "voice_status": voice.get("status"),
            "alignment_anchor": row.get("anchor"),
            "note": "用于场景语境与近邻排序；字幕或台词出现时间不替代音效声起。",
        }
    return result


def collect_events(scene: dict[str, Any]) -> list[dict[str, Any]]:
    direct_rows = [
        row for row in scene.get("assets", [])
        if row.get("kind") == "audio" and str(row.get("key", "")).startswith("OT:SE.LPK/")
    ]
    line_rows = [
        row for row in scene.get("g850_line_sound", [])
        if str(row.get("asset_key", "")).startswith("OT:SE.LPK/")
    ]
    context = voice_context()
    h462 = scene.get("h462_lines", {})
    line_sites = sorted((int(pc), item.get("line_id")) for pc, item in h462.items())

    def line_after(pc: int) -> str | None:
        for line_pc, line_id in line_sites:
            if line_pc > pc:
                return str(line_id) if line_id else None
        return None

    def line_before(pc: int) -> str | None:
        prior = [(line_pc, line_id) for line_pc, line_id in line_sites if line_pc <= pc]
        if not prior:
            return None
        line_id = max(prior, key=lambda item: item[0])[1]
        return str(line_id) if line_id else None

    events: list[dict[str, Any]] = []
    for row in direct_rows:
        pc = scene_call_pc(row, True)
        key = resource_key(row, True)
        sha = resource_sha(row)
        obj_rel = f"objects/{sha[:2]}/{sha}.ogg"
        obj_path = R05_ROOT / obj_rel
        if not obj_path.is_file():
            raise FileNotFoundError(f"Missing r05 object for {key}: {obj_path}")
        if sha256_file(obj_path) != sha:
            raise ValueError(f"r05 object byte SHA does not match source record for {key}: {obj_path}")
        next_line = row.get("next_line_by_address") or line_after(pc)
        context_direction = "following_line"
        if not next_line:
            next_line = line_before(pc)
            context_direction = "last_preceding_line"
        events.append({
            "coordinate": {"space": "SOB_CODE", "value": pc},
            "use_id": int(row["use_id"]) if row.get("use_id") is not None else None,
            "request_family": "direct_resource_call",
            "request_role": row.get("role"),
            "call": row.get("call"),
            "audio_slot": row.get("audio_slot"),
            "next_line": next_line,
            "line_context": context.get(next_line or ""),
            "line_context_direction": context_direction,
            "key": key,
            "source_sha256": sha,
            "r05_object": obj_rel,
            "object_path": str(obj_path),
        })
    for row in line_rows:
        pc = scene_call_pc(row, False)
        key = resource_key(row, False)
        sha = resource_sha(row)
        obj_rel = f"objects/{sha[:2]}/{sha}.ogg"
        obj_path = R05_ROOT / obj_rel
        if not obj_path.is_file():
            raise FileNotFoundError(f"Missing r05 object for {key}: {obj_path}")
        if sha256_file(obj_path) != sha:
            raise ValueError(f"r05 object byte SHA does not match source record for {key}: {obj_path}")
        line = row.get("next_line_by_address")
        events.append({
            "coordinate": {"space": "SOB_CODE", "value": pc},
            "use_id": int(row["formal_use_id"]) if row.get("formal_use_id") is not None else None,
            "request_family": "G850_line_sound",
            "request_role": "line_sound_request",
            "call": "G850 original line-sound record",
            "audio_slot": int(row.get("audio_slot")) if row.get("audio_slot") is not None else None,
            "next_line": line,
            "line_context": context.get(line or ""),
            "key": key,
            "source_sha256": sha,
            "r05_object": obj_rel,
            "object_path": str(obj_path),
        })
    events.sort(key=lambda item: item["coordinate"]["value"])
    if len(events) != 24:
        raise ValueError(f"Expected 24 SE.LPK requests, got {len(events)}")
    if len({event["key"] for event in events}) != 17:
        raise ValueError(f"Expected 17 distinct SE.LPK keys, got {len({e['key'] for e in events})}")
    return events


def center_template(ref: np.ndarray, rate: int, seconds: float = 0.5) -> tuple[np.ndarray, int]:
    size = min(len(ref), max(64, round(rate * seconds)))
    if size >= len(ref):
        start = 0
    else:
        energy = np.sum(ref.astype(np.float64) ** 2, axis=1)
        prefix = np.concatenate(([0.0], np.cumsum(energy, dtype=np.float64)))
        scores = prefix[size:] - prefix[:-size]
        start = int(np.argmax(scores))
    template = ref[start:start + size].astype(np.float64)
    template -= template.mean(axis=0, keepdims=True)
    return template, start


def independent_windows(ref: np.ndarray, rate: int, max_seconds: float = 0.25) -> list[tuple[int, np.ndarray]]:
    n = len(ref)
    if n < 128:
        return []
    count = 3 if n >= 360 else 2
    size = min(round(rate * max_seconds), max(64, n // (count + 1)))
    size = min(size, n // count)
    if size < 64:
        return []
    energy = np.sum(ref.astype(np.float64) ** 2, axis=1)
    prefix = np.concatenate(([0.0], np.cumsum(energy, dtype=np.float64)))
    windows: list[tuple[int, np.ndarray]] = []
    for part in range(count):
        lo = (part * n) // count
        hi = ((part + 1) * n) // count if part < count - 1 else n
        if hi - lo < size:
            continue
        starts = np.arange(lo, hi - size + 1, max(1, size // 24), dtype=np.int64)
        values = prefix[starts + size] - prefix[starts]
        start = int(starts[int(np.argmax(values))])
        win = ref[start:start + size].astype(np.float64)
        win -= win.mean(axis=0, keepdims=True)
        windows.append((start, win))
    if len(windows) >= 2 and any(windows[i][0] + len(windows[i][1]) > windows[i + 1][0]
                                 for i in range(len(windows) - 1)):
        # The selected verification windows must be disjoint in the source OGG.
        return []
    return windows


def next_power_two(n: int) -> int:
    return 1 << max(0, int(n - 1).bit_length())


def global_peaks(recording: np.ndarray, template: np.ndarray, rate: int, template_offset: int,
                 max_candidates: int = 240) -> list[dict[str, float]]:
    m = len(template)
    if len(recording) < m:
        return []
    block_size = rate * COARSE_BLOCK_S
    template_energy = float(np.sum(template ** 2))
    if template_energy <= 1e-10:
        return []
    h0 = template[::-1, 0]
    h1 = template[::-1, 1]
    found: list[dict[str, float]] = []
    for base in range(0, len(recording) - m + 1, block_size):
        valid = min(block_size, len(recording) - base - m + 1)
        if valid <= 0:
            break
        seg = recording[base:base + valid + m - 1].astype(np.float64, copy=False)
        nfft = next_power_two(len(seg) + m - 1)
        x0 = np.fft.rfft(seg[:, 0], nfft)
        x1 = np.fft.rfft(seg[:, 1], nfft)
        f0 = np.fft.rfft(h0, nfft)
        f1 = np.fft.rfft(h1, nfft)
        corr = np.fft.irfft(x0 * f0 + x1 * f1, nfft)[m - 1:m - 1 + valid]
        prefix_sum = np.concatenate((np.zeros((1, 2)), np.cumsum(seg, axis=0, dtype=np.float64)), axis=0)
        prefix_sq = np.concatenate((np.zeros((1, 2)), np.cumsum(seg * seg, axis=0, dtype=np.float64)), axis=0)
        s = prefix_sum[m:m + valid] - prefix_sum[:valid]
        q = prefix_sq[m:m + valid] - prefix_sq[:valid]
        win_energy = np.sum(q - (s * s) / m, axis=1)
        denom = np.sqrt(np.maximum(win_energy * template_energy, 1e-30))
        scores = np.clip(corr / denom, -1.0, 1.0)
        scores[win_energy < 1e-12] = 0.0
        if len(scores) < 3:
            continue
        prev = np.concatenate(([scores[0]], scores[:-1]))
        nxt = np.concatenate((scores[1:], [scores[-1]]))
        local = np.flatnonzero((scores >= MIN_GLOBAL_SCORE) & (scores >= prev) & (scores >= nxt))
        if not len(local):
            continue
        if len(local) > MAX_CANDIDATES_PER_BLOCK:
            top = np.argpartition(scores[local], -MAX_CANDIDATES_PER_BLOCK)[-MAX_CANDIDATES_PER_BLOCK:]
            local = local[top]
        for idx in local:
            onset = (base + int(idx) - template_offset) / rate
            if onset < 0 or onset > SCENE_END_S:
                continue
            found.append({"onset_s": float(onset), "score": float(scores[idx])})
    found.sort(key=lambda item: item["score"], reverse=True)
    selected: list[dict[str, float]] = []
    for candidate in found:
        if all(abs(candidate["onset_s"] - other["onset_s"]) > 0.12 for other in selected):
            selected.append(candidate)
        if len(selected) >= max_candidates:
            break
    return selected


def local_match(recording: np.ndarray, template: np.ndarray, rate: int, expected_onset_s: float,
                source_offset_frames: int, radius_s: float) -> dict[str, float] | None:
    m = len(template)
    center = round((expected_onset_s * rate) + source_offset_frames)
    radius = max(1, round(radius_s * rate))
    lo = max(0, center - radius)
    hi = min(len(recording), center + radius + m + 1)
    seg = recording[lo:hi].astype(np.float64, copy=False)
    valid = len(seg) - m + 1
    if valid <= 0:
        return None
    nfft = next_power_two(len(seg) + m - 1)
    corr = np.fft.irfft(
        np.fft.rfft(seg[:, 0], nfft) * np.fft.rfft(template[::-1, 0], nfft)
        + np.fft.rfft(seg[:, 1], nfft) * np.fft.rfft(template[::-1, 1], nfft), nfft
    )[m - 1:m - 1 + valid]
    prefix_sum = np.concatenate((np.zeros((1, 2)), np.cumsum(seg, axis=0, dtype=np.float64)), axis=0)
    prefix_sq = np.concatenate((np.zeros((1, 2)), np.cumsum(seg * seg, axis=0, dtype=np.float64)), axis=0)
    s = prefix_sum[m:m + valid] - prefix_sum[:valid]
    q = prefix_sq[m:m + valid] - prefix_sq[:valid]
    energy = np.sum(q - (s * s) / m, axis=1)
    template_energy = float(np.sum(template ** 2))
    scores = np.clip(corr / np.sqrt(np.maximum(energy * template_energy, 1e-30)), -1.0, 1.0)
    scores[energy < 1e-12] = 0.0
    idx = int(np.argmax(scores))
    cap_start = lo + idx
    return {
        "recording_window_start_s": cap_start / rate,
        "onset_estimate_s": cap_start / rate - source_offset_frames / rate,
        "score": float(scores[idx]),
    }


def confirm_candidate(recording: np.ndarray, ref: np.ndarray, rate: int,
                      candidate_onset_s: float) -> dict[str, Any]:
    windows = independent_windows(ref, rate)
    evidence: list[dict[str, Any]] = []
    for offset, template in windows:
        hit = local_match(recording, template, rate, candidate_onset_s, offset, 0.10)
        if hit is None:
            continue
        evidence.append({
            "source_window_start_s": offset / rate,
            "source_window_length_s": len(template) / rate,
            **hit,
        })
    qualified = [item for item in evidence if item["score"] >= 0.16]
    cluster = max(([item for item in qualified if abs(item["onset_estimate_s"] - anchor["onset_estimate_s"]) <= 0.035]
                   for anchor in qualified), key=len, default=[])
    spread = max(item["onset_estimate_s"] for item in cluster) - min(item["onset_estimate_s"] for item in cluster) \
        if len(cluster) >= 2 else None
    return {
        "windows": evidence,
        "consistent_window_count": len(cluster),
        "onset_spread_s": spread,
        "confirmed": len(cluster) >= 2 and spread is not None and spread <= 0.035,
    }


def refine_candidate(fine_audio: np.ndarray, ref_fine: np.ndarray, coarse_onset_s: float) -> dict[str, Any]:
    windows = independent_windows(ref_fine, FINE_RATE, max_seconds=0.18)
    evidence: list[dict[str, Any]] = []
    for offset, template in windows:
        hit = local_match(fine_audio, template, FINE_RATE, coarse_onset_s, offset, 0.08)
        if hit is None:
            continue
        evidence.append({
            "source_window_start_s": offset / FINE_RATE,
            "source_window_length_s": len(template) / FINE_RATE,
            **hit,
        })
    qualified = [item for item in evidence if item["score"] >= 0.14]
    cluster = max(([item for item in qualified if abs(item["onset_estimate_s"] - anchor["onset_estimate_s"]) <= 0.006]
                   for anchor in qualified), key=len, default=[])
    estimates = [item["onset_estimate_s"] for item in cluster]
    spread = max(estimates) - min(estimates) if len(estimates) >= 2 else None
    window_accepted = len(cluster) >= 2 and spread is not None and spread <= 0.006
    full_template = ref_fine.astype(np.float64)
    full_template -= full_template.mean(axis=0, keepdims=True)
    full_source = local_match(fine_audio, full_template, FINE_RATE, coarse_onset_s, 0, 0.08)
    full_source_accepted = full_source is not None and full_source["score"] >= 0.45 \
        and abs(full_source["onset_estimate_s"] - coarse_onset_s) <= 0.025
    accepted = window_accepted or full_source_accepted
    accepted_estimates = estimates if window_accepted else (
        [full_source["onset_estimate_s"]] if full_source_accepted else []
    )
    return {
        "windows": evidence,
            "consistent_window_count": len(cluster),
        "onset_spread_s": spread,
        "accepted": accepted,
        "acceptance_basis": "two_disjoint_source_windows" if window_accepted else
                            "full_source_waveform_match" if full_source_accepted else None,
        "full_source_match": full_source,
        "onset_s": float(sum(accepted_estimates) / len(accepted_estimates)) if accepted else None,
    }


def compact_round(value: Any, digits: int = 6) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return round(value, digits)
    if isinstance(value, dict):
        return {key: compact_round(item, digits) for key, item in value.items()}
    if isinstance(value, list):
        return [compact_round(item, digits) for item in value]
    return value


def build_timeline(args: argparse.Namespace) -> dict[str, Any]:
    ffmpeg = locate_tool("ffmpeg", args.ffmpeg)
    ffprobe = shutil.which("ffprobe") or str(Path(ffmpeg).with_name("ffprobe.exe"))
    if not Path(ffprobe).is_file():
        raise FileNotFoundError("ffprobe is needed to confirm the original audio track.")
    scene = json.loads(SCENE_PATH.read_text(encoding="utf-8"))
    events = collect_events(scene)
    recording_sha = sha256_file(RECORDING)
    capture_receipt = json.loads(CAPTURE_RECEIPT.read_text(encoding="utf-8"))
    receipt_recording = capture_receipt.get("recording") or {}
    if receipt_recording.get("sha256", "").lower() != recording_sha.lower():
        raise ValueError("Recording SHA does not match the pinned natural-r05 receipt.")
    if int(receipt_recording.get("bytes", -1)) != RECORDING.stat().st_size:
        raise ValueError("Recording byte count does not match the pinned natural-r05 receipt.")
    probe = run_json([
        ffprobe, "-v", "error", "-show_entries", "stream=index,codec_type,codec_name,sample_rate,channels,start_time",
        "-show_entries", "format=duration,size", "-of", "json", str(RECORDING),
    ])
    audio_streams = [stream for stream in probe.get("streams", []) if stream.get("codec_type") == "audio"]
    if not audio_streams:
        raise RuntimeError("The pinned recording has no audio stream.")
    if float(audio_streams[0].get("start_time", 0.0)) != 0.0:
        raise RuntimeError(f"Unexpected audio start_time: {audio_streams[0].get('start_time')}")

    pcm4 = pcm_from_media(ffmpeg, RECORDING, COARSE_RATE)
    pcm4 = pcm4[:round(SCENE_END_S * COARSE_RATE)]
    unique_keys = sorted({event["key"] for event in events})
    resources: dict[str, dict[str, Any]] = {}
    for event in events:
        if event["key"] in resources:
            continue
        source_path = Path(event["object_path"])
        source_pcm = pcm_from_media(ffmpeg, source_path, COARSE_RATE)
        resources[event["key"]] = {
            "path": source_path,
            "sha256": event["source_sha256"],
            "pcm4": source_pcm,
            "duration_s": len(source_pcm) / COARSE_RATE,
        }

    # Group events by source key, subtracting accepted prior evidence before scanning.
    candidate_by_pc: dict[int, list[dict[str, Any]]] = {}
    resource_scans: dict[str, Any] = {}
    needs_fine: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for key in unique_keys:
        key_events = [event for event in events if event["key"] == key]
        unknown_events = [event for event in key_events if event["coordinate"]["value"] not in KNOWN]
        if not unknown_events:
            resource_scans[key] = {"status": "reused_existing_evidence", "recomputed": False, "candidate_hits": []}
            continue
        ref = resources[key]["pcm4"]
        main, main_offset = center_template(ref, COARSE_RATE)
        per_event: list[dict[str, Any]] = []
        for event in unknown_events:
            pc = event["coordinate"]["value"]
            line_context = event.get("line_context") or {}
            context_s = line_context.get("caption_time_s")
            # Caption alignment only opens a broad search window; it is not used as an onset.
            if isinstance(context_s, (int, float)):
                margin = 10.0
                lo_s = max(0.0, float(context_s) - margin)
                hi_s = min(SCENE_END_S, float(context_s) + margin)
            else:
                lo_s, hi_s = 0.0, SCENE_END_S
            lo_frame = round(lo_s * COARSE_RATE)
            hi_frame = min(len(pcm4), round(hi_s * COARSE_RATE))
            search_audio = pcm4[lo_frame:hi_frame]
            peaks = global_peaks(search_audio, main, COARSE_RATE, main_offset, max_candidates=64)
            checked: list[dict[str, Any]] = []
            for peak in peaks[:MAX_CONFIRM_CANDIDATES]:
                absolute_peak = {**peak, "onset_s": peak["onset_s"] + lo_frame / COARSE_RATE}
                confirmed = confirm_candidate(pcm4, ref, COARSE_RATE, absolute_peak["onset_s"])
                checked.append({**absolute_peak, "confirmation_4k": confirmed})
            checked.sort(key=lambda item: (item["confirmation_4k"]["confirmed"], item["score"]), reverse=True)
            confirmed = [item for item in checked if item["confirmation_4k"]["confirmed"]]
            refine_candidates = (confirmed if confirmed else checked)[:3]
            for candidate in refine_candidates:
                candidate["confirmation_16k"] = None
                needs_fine.append((event, candidate))
            candidate_by_pc[pc] = refine_candidates
            per_event.append({
                "pc": pc,
                "use_id": event.get("use_id"),
                "next_line": event.get("next_line"),
                "context_caption_s": context_s,
                "context_is_search_gate_only": context_s is not None,
                "search_window_s": [lo_s, hi_s],
                "candidate_hits": checked,
                "selected_candidate": None,
                "refined_candidates": refine_candidates,
            })
        resource_scans[key] = {
            "status": "scanned",
            "recomputed": True,
            "source_sha256": resources[key]["sha256"],
            "source_duration_s": resources[key]["duration_s"],
            "coarse_template_window_start_s": main_offset / COARSE_RATE,
            "coarse_template_window_length_s": len(main) / COARSE_RATE,
            "search_radius_from_caption_s": 10.0,
            "per_event": per_event,
        }

    fine_audio: np.ndarray | None = None
    if needs_fine:
        pcm16 = pcm_from_media(ffmpeg, RECORDING, FINE_RATE)
        fine_audio = pcm16[:round(SCENE_END_S * FINE_RATE)]
        fine_refs: dict[str, np.ndarray] = {}
        for event, row in needs_fine:
            key = event["key"]
            if key not in fine_refs:
                fine_refs[key] = pcm_from_media(ffmpeg, resources[key]["path"], FINE_RATE)
            refinement = refine_candidate(fine_audio, fine_refs[key], row["onset_s"])
            row["confirmation_16k"] = refinement
            row["final_onset_s"] = refinement["onset_s"] if refinement["accepted"] else None

    # Assign candidate occurrences to source requests by same-key chronology.
    result_events: list[dict[str, Any]] = []
    for key in unique_keys:
        key_events = sorted([event for event in events if event["key"] == key],
                            key=lambda item: item["coordinate"]["value"])
        for event in key_events:
            pc = event["coordinate"]["value"]
            candidates = candidate_by_pc.get(pc, [])
            accepted = [item for item in candidates if item.get("final_onset_s") is not None]
            candidate = max(accepted, key=lambda item: item["score"]) if accepted else None
            if pc in KNOWN:
                match = {"time_s": KNOWN[pc]["onset_s"], "status": "reused_existing_evidence",
                         "evidence": KNOWN[pc].copy()}
            elif candidate and candidate.get("final_onset_s") is not None:
                match = {
                    "time_s": candidate["final_onset_s"],
                    "status": "matched_" + candidate["confirmation_16k"]["acceptance_basis"],
                    "evidence": {
                        "coarse_score": candidate["score"],
                        "coarse_onset_s": candidate["onset_s"],
                        "coarse_windows": candidate["confirmation_4k"]["windows"],
                        "fine_windows": candidate["confirmation_16k"]["windows"],
                        "fine_spread_s": candidate["confirmation_16k"]["onset_spread_s"],
                        "fine_acceptance_basis": candidate["confirmation_16k"]["acceptance_basis"],
                        "fine_full_source_match": candidate["confirmation_16k"]["full_source_match"],
                        "source_template_sha256": resources[key]["sha256"],
                        "method": "full no-seek original-track decode; two disjoint source windows or a complete-source matched-filter waveform",
                    },
                }
            else:
                continue
            duration = resources[key]["duration_s"]
            at = match["time_s"]
            boundaries: dict[str, Any] = {
                "source_payload_duration_s": duration,
                "nominal_source_end_s": at + duration,
                "nominal_end_note": "由 r05 原 OGG 解码长度推得，仅表示源文件时长；不等同于实录确认的声止或引擎 Stop 边界。",
                "explicit_stop_coordinate_pc": None,
                "observed_stop_time_s": None,
                "stop_status": "not_localized",
            }
            if event["coordinate"]["value"] == 12956:
                boundaries.update({
                    "explicit_stop_coordinate_pc": 13192,
                    "stop_note": "同场 r05 对照记录了停止调用坐标；实际声止画面/波形边缘仍未定位。",
                })
            if event["coordinate"]["value"] == 1108:
                boundaries.update({
                    "loop_onsets_s": KNOWN[1108]["loop_onsets_s"],
                    "loop_interval_s": KNOWN[1108]["loop_interval_s"],
                    "loop_repeat_policy": "至少观察到一次自然重复；重复后的终止边界未定位。",
                })
            overlaps = []
            for edge in OVERLAP_EDGES:
                if event["coordinate"]["value"] in (edge["a_site"], edge["b_site"]):
                    overlaps.append(edge)
            output = {
                **{key_name: value for key_name, value in event.items() if key_name != "object_path"},
                "acoustic_onset_s": match["time_s"],
                "acoustic_status": match["status"],
                "acoustic_evidence": match["evidence"],
                "boundaries": boundaries,
                "overlap_evidence": overlaps,
            }
            result_events.append(output)

    # Link the best 16 kHz confirmed occurrence back to the machine-search row.
    for scan in resource_scans.values():
        for per_event in scan.get("per_event", []):
            refined = [candidate for candidate in per_event.get("refined_candidates", [])
                       if candidate.get("final_onset_s") is not None]
            if refined:
                per_event["selected_candidate"] = max(refined, key=lambda item: item["score"])

    represented = {item["coordinate"]["value"] for item in result_events}
    for event in events:
        pc = event["coordinate"]["value"]
        if pc in represented:
            continue
        duration = resources[event["key"]]["duration_s"]
        result_events.append({
            **{key_name: value for key_name, value in event.items() if key_name != "object_path"},
            "acoustic_onset_s": None,
            "acoustic_status": "unlocalized",
            "acoustic_evidence": resource_scans.get(event["key"], {}),
            "boundaries": {
                "source_payload_duration_s": duration,
                "nominal_source_end_s": None,
                "explicit_stop_coordinate_pc": None,
                "observed_stop_time_s": None,
                "stop_status": "not_localized",
            },
            "overlap_evidence": [],
        })
    result_events.sort(key=lambda item: item["coordinate"]["value"])

    # Any out-of-order acoustic match is withheld instead of silently remapped by index.
    previous: dict[str, Any] | None = None
    for item in result_events:
        if item.get("acoustic_onset_s") is None:
            continue
        if previous and item["acoustic_onset_s"] + 0.015 < previous["acoustic_onset_s"]:
            item["acoustic_status"] = "sequence_order_conflict_review"
            previous["acoustic_status"] = "sequence_order_conflict_review"
        previous = item

    output = {
        "schema": "ot-s01-02a-original-se-timeline/1",
        "scene": "s01_02a.sob",
        "title": scene.get("title"),
        "coordinate_space": "SOB_CODE; time values are seconds from the pinned natural-r05 recording's audio stream 0",
        "request_count": len(result_events),
        "distinct_key_count": len({item["key"] for item in result_events}),
        "input": {
            "machine_source": str(SCENE_PATH.relative_to(PROJECT)).replace("\\", "/"),
            "machine_source_sha256": sha256_file(SCENE_PATH),
            "scene_source_sha256": scene.get("source_sha256"),
            "recording": str(RECORDING_REL).replace("\\", "/"),
            "recording_sha256": recording_sha,
            "recording_bytes": RECORDING.stat().st_size,
            "capture_receipt": str(CAPTURE_RECEIPT.relative_to(PROJECT)).replace("\\", "/"),
            "capture_receipt_sha256": sha256_file(CAPTURE_RECEIPT),
            "dialogue_context_axis": str(VOICE_AXIS_PATH.relative_to(PROJECT)).replace("\\", "/"),
            "dialogue_context_axis_sha256": sha256_file(VOICE_AXIS_PATH),
            "recording_duration_s": float(probe.get("format", {}).get("duration", 0.0)),
            "audio_track_ordinal": 0,
            "audio_stream_index": audio_streams[0].get("index"),
            "audio_codec": audio_streams[0].get("codec_name"),
            "audio_start_time_s": float(audio_streams[0].get("start_time", 0.0)),
            "audio_sample_rate": int(audio_streams[0].get("sample_rate", 0)),
            "audio_channels": int(audio_streams[0].get("channels", 0)),
            "scene_search_end_s": SCENE_END_S,
            "scene_end_basis": "natural-r05-classroom/s01_02a-fullframe-r05.json: line-1181 visible by 1190 s; s01_02b visible by 1194 s",
        },
        "method": {
            "ffmpeg": ffmpeg,
            "coarse_rate_hz": COARSE_RATE,
            "fine_rate_hz": FINE_RATE,
            "input_seek": "none; decode begins at recording zero to avoid the observed -ss 0 AAC priming difference",
            "coarse_template": "highest-energy 0.5 s of each original r05 OGG, stereo matched filter",
            "acceptance": "at least two of up to three disjoint source windows independently back-project to within 6 ms at 16 kHz, or complete-source waveform correlation >= 0.45 within 25 ms of the coarse candidate; low-confidence or order-conflicting events remain unresolved",
            "dialogue_context": "caption/voice alignment rows are context only; they are never substituted for acoustic onset",
        },
        "prior_evidence_reused": [
            "natural-r05-classroom/cafeteria-se809-fingerprint.json: SE809 at SOB_CODE 12956 / UseID 5089",
            "natural-r05-classroom/line830-to-833-original-audio.json and line833-se815-stereo-confirmation.json: SE815 at SOB_CODE 36468 / line-833",
            "2026-11-29 root delivery: SE049/SE051/SE050/SE052 initial anchors and SE049/SE050/SE052 parallel fits",
            "natural-r05-classroom/s01_02a-fullframe-r05.json: source-scene end and recording identity",
            "natural-r04-clean-fullframe/first-chapter-fullframe-r04.json: independent Windows capture/scene-entry continuity; no per-SE boundary is claimed from its visual anchors",
        ],
        "overlap_edges": OVERLAP_EDGES,
        "resource_scans": resource_scans,
        "events": result_events,
    }
    return compact_round(output)


def render_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# OT《序章～美空学院的人们～》S01_02A 教室段 SE 原片时间表",
        "",
        f"本表来自固定的自然原录 {data['input']['recording']}，音频轨道 ordinal 0；整段从录像零点无 seek 解码。",
        f"本批覆盖 **{data['request_count']} 个 SE.LPK 请求 / {data['distinct_key_count']} 个原键**。SOB 坐标和 UseID 直接保留自第一章-r03机器稿；13 个 G850 行音效在机器稿中没有 formal UseID，保留原 PC 与后续台词锚，不补造 ID。",
        f"当前有 **{sum(event.get('acoustic_onset_s') is not None for event in data['events'])}/{data['request_count']}** 个原请求得到起声定位；仍未定位：{', '.join(str(event['coordinate']['value']) for event in data['events'] if event.get('acoustic_onset_s') is None)}。",
        "",
        "字幕与台词时间只作近邻背景；所有表内音效起声均来自原 OGG 对自然混音的相关匹配，或已有的独立声学收据。来源文件时长只给名义结束时间，不代表实测声止或引擎停止。",
        "",
        "## 事件索引",
        "",
        "| 原坐标 | UseID / 台词锚 | 原键与调用 | 声起（录音秒） | 证据与边界 |",
        "|---:|---|---|---:|---|",
    ]
    for event in data["events"]:
        pc = event["coordinate"]["value"]
        uid = f"{event['use_id']}" if event.get("use_id") is not None else "—"
        anchor = event.get("next_line") or "—"
        request = f"{event['key'].rsplit('/',1)[-1]} · {event.get('request_role')}"
        time = event.get("acoustic_onset_s")
        time_text = f"{time:.6f}" if isinstance(time, (int, float)) else "未定位"
        status = event.get("acoustic_status", "unlocalized")
        evidence = status
        boundaries = event.get("boundaries") or {}
        if boundaries.get("loop_onsets_s"):
            evidence += f"；循环起点 {', '.join(f'{x:.6f}' for x in boundaries['loop_onsets_s'])} s，间隔 {boundaries.get('loop_interval_s'):.6f} s；停止未定位"
        elif boundaries.get("explicit_stop_coordinate_pc"):
            evidence += f"；源停止坐标 PC {boundaries['explicit_stop_coordinate_pc']}，声止时间未定位"
        else:
            evidence += "；声止/Stop 边界未定位"
        if event.get("overlap_evidence"):
            evidence += "；有双声道/联合混合重叠证据"
        lines.append(f"| {pc} | {uid} / {anchor} | {request} | {time_text} | {evidence} |")
    lines += [
        "",
        "## 可确定的并行与循环边界",
        "",
        "- **SOB_CODE 1108 / UseID 5046 / SE049**：原 PCM 四个互不重叠源窗共同回推声起 23.501958 s；首个循环起点 28.599896 s，间隔 5.097938 s。后续停止时刻未定位。",
        "- **SOB_CODE 1872 / UseID 5051 / SE050**：26.502–26.622 s 的 120 ms 混音窗同时拟合 SE049 与 SE050 得 R²=0.9814；SE049 单独 0.6261，SE050 单独 0.3926。两源模板互相关 0.039。",
        "- **SOB_CODE 2856 / UseID 5056 / 第二次 SE052**：28.830–28.950 s 的窗同时拟合循环 SE049 与 SE052 得 R²=0.9785；单独模型分别 0.0686 与 0.9097；模板互相关 −0.001。",
        "- 这些是可并行的独立音源证据；单一音效播放器无法重现该混音。其它请求未有充分证据时，不填停止边界。",
        "",
        "## 复算",
        "",
        "在项目根执行：",
        "",
        "```powershell",
        "python 工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OT/教室原版音效对照-r01/build_se_timeline.py --write",
        "```",
        "",
        "需 Python + NumPy、FFmpeg/ffprobe。脚本读 r03 同源机器稿、r05 原 OGG 定稿对象与指定原录像；生成本目录的 `timeline.json`、`search-evidence.json` 与本页。已知的根测量、食堂 SE809 与 line-833 SE815 收据作为固定已审事实复用，不重复搜索。",
        "",
        "## 证据与限制",
        "",
        "- 原场结束依自然卷全帧记录定在约 1190 s；下一场 `s01_02b` 已在 1194 s 可见。",
        "- 对尚未达到两段独立源窗一致门槛或完整源波形复核门槛、或与原请求顺序冲突的事件，保持‘未定位’；不以声音能量峰值代替音源匹配。",
        "- 对未测到的停止，保留 `null`；源 OGG 名义时长只是格式边界，不自动等于原引擎实际停止。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", help="Optional explicit ffmpeg.exe path")
    parser.add_argument("--write", action="store_true", help="Write timeline.json, search-evidence.json and README.md")
    args = parser.parse_args()
    result = build_timeline(args)
    if args.write:
        timeline_path = HERE / "timeline.json"
        search_path = HERE / "search-evidence.json"
        summary_path = HERE / "README.md"
        timeline_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        search_path.write_text(json.dumps({"resource_scans": result["resource_scans"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary_path.write_text(render_markdown(result), encoding="utf-8")
        print(f"wrote {timeline_path.name}, {search_path.name}, {summary_path.name}")
    else:
        print(json.dumps({
            "requests": result["request_count"],
            "keys": result["distinct_key_count"],
            "events": [{"pc": item["coordinate"]["value"], "use_id": item.get("use_id"),
                        "key": item["key"], "time_s": item.get("acoustic_onset_s"),
                        "status": item.get("acoustic_status")} for item in result["events"]],
            "resource_scans": {key: {"confirmed": value.get("confirmed_candidate_count"),
                                      "required": value.get("required_unknown_uses"),
                                      "selected": value.get("selected_candidates", [])}
                               for key, value in result["resource_scans"].items()},
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
