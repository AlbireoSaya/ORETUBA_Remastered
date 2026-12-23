from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image


SCHEMA = "np-r12a-ending-frame-pixel-match/1"
EXPECTED_VIDEO_SHA256 = "dd9de862806b1631fc892b454fd2c6c4552d343317e25c7d82d6d244629ca985"
EXPECTED_REVIEW_SHA256 = "086573cb3edad67dd6e176e5f2ccddf40c159ab3806ed1335387c5896c118675"
EXPECTED_CORRECTION_03_SHA256 = "da1c353aa92b2f4203a58256ad03d2807af6090617691120e18e89d62997f52e"
EXPECTED_ASSET_SHA256 = "43b65c044784b8cfc8519ea9f5610c74886f3d4bacdcd4370eee051e1c24eb1c"


def sha256(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def project_root() -> Path:
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "Galgame.md").is_file() and (candidate / ".codex" / "agents" / "README.md").is_file():
            return candidate
    raise RuntimeError("Could not locate the Galgame project root from this script.")


def load_library_class(service_path: Path):
    spec = importlib.util.spec_from_file_location("r06_service_library", service_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {service_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Library


def video_frame(ffmpeg: str, video: Path, seconds: float) -> bytes:
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error",
        "-ss", f"{seconds:g}", "-i", str(video),
        "-frames:v", "1", "-vf", "scale=160:90:flags=area",
        "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace"))
    expected_bytes = 160 * 90 * 3
    if len(result.stdout) != expected_bytes:
        raise RuntimeError(f"Expected {expected_bytes} RGB bytes at {seconds}s, received {len(result.stdout)}")
    return result.stdout


def main() -> None:
    root = project_root()
    package = Path(__file__).resolve().parent
    service_root = root / "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/游戏资源库/五源定稿候选/r06-services-r02"
    service_file = service_root / "service_library.py"
    video = root / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/np-v101-original/natural-03-asuka-ending-02/recordings/2026-11-28 20-26-22.mkv"
    review = root / "工程记录/2026-11-28_对于NP明日香路线实录r12的独立核对.md"
    correction_03 = root / "工程记录/2026-11-28_对于NP路线视觉索引r01及菜单时间修正r02的独立核对-03.md"
    output = package / "r12a_尾段结束图像素复算.json"

    ffmpeg = shutil.which("ffmpeg") or r"D:\ffmpeg-master-latest-win64-lgpl\bin\ffmpeg.exe"
    if not Path(ffmpeg).is_file():
        raise FileNotFoundError(ffmpeg)
    ffmpeg_version = subprocess.run([ffmpeg, "-version"], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, check=True).stdout.decode(
                                        "utf-8", errors="replace").splitlines()[0]

    video_sha, video_bytes = sha256(video)
    review_sha, review_bytes = sha256(review)
    correction_sha, correction_bytes = sha256(correction_03)
    if video_sha != EXPECTED_VIDEO_SHA256:
        raise RuntimeError(f"N03-route SHA changed: {video_sha}")
    if review_sha != EXPECTED_REVIEW_SHA256:
        raise RuntimeError(f"r12 independent-review SHA changed: {review_sha}")
    if correction_sha != EXPECTED_CORRECTION_03_SHA256:
        raise RuntimeError(f"menu correction -03 SHA changed: {correction_sha}")

    Library = load_library_class(service_file)
    with Library(service_root) as library:
        binding = library.resolve("index:718292")
    if binding["original_use_id"] != 718292 or len(binding["parts"]) != 1:
        raise RuntimeError("UseID 718292 did not resolve to one final raster part.")
    part = binding["parts"][0]
    image_path = Path(part["path"])
    asset_sha, asset_bytes = sha256(image_path)
    if asset_sha != EXPECTED_ASSET_SHA256 or asset_sha != part["sha256"]:
        raise RuntimeError(f"Resolved final asset SHA mismatch: {asset_sha}")

    with Image.open(image_path) as source:
        source_size = list(source.size)
        source_mode = source.mode
        if source_size != [1920, 1080] or source_mode != "RGB":
            raise RuntimeError(f"Unexpected final asset raster: {source_size} {source_mode}")
        reference = np.asarray(source.resize((160, 90), Image.Resampling.BOX), dtype=np.uint8)

    comparisons = []
    for seconds in (1996.0, 2038.0, 2045.0):
        frame = np.frombuffer(video_frame(ffmpeg, video, seconds), dtype=np.uint8).reshape((90, 160, 3))
        delta = np.abs(reference.astype(np.int16) - frame.astype(np.int16))
        mae = float(delta.mean())
        pearson = float(np.corrcoef(reference.reshape(-1).astype(np.float64),
                                    frame.reshape(-1).astype(np.float64))[0, 1])
        comparisons.append({
            "video_time_s": seconds,
            "frame_size_px": [160, 90],
            "rgb_values": int(frame.size),
            "mae_rgb_channel_values": mae,
            "pearson_rgb_channel_values": pearson,
            "interpretation": "same first-view ending image" if seconds < 2042.5 else "title controls are visible; expected to differ",
        })

    result = {
        "schema": SCHEMA,
        "revision": "NP r12a",
        "purpose": "Independently recalculate the reported XXX02A match at ending-image samples and a title-controls control sample.",
        "prior_artifact": {
            "route_recording_sha256": video_sha,
            "r12_independent_review": {
                "path_from_project_root": review.relative_to(root).as_posix(),
                "sha256": review_sha,
                "bytes": review_bytes,
            },
            "menu_correction_03": {
                "path_from_project_root": correction_03.relative_to(root).as_posix(),
                "sha256": correction_sha,
                "bytes": correction_bytes,
            },
        },
        "recording": {
            "path_from_project_root": video.relative_to(root).as_posix(),
            "sha256": video_sha,
            "bytes": video_bytes,
        },
        "audio_window_extent_inherited_from_r12_review": {
            "review_path_from_project_root": review.relative_to(root).as_posix(),
            "review_sha256": review_sha,
            "measured_by_this_script": False,
            "windows_with_sound": [
                {"start_s": 1984.0, "duration_s": 0.1, "end_exclusive_s": 1984.1},
                {"start_s": 2066.0, "duration_s": 1.0, "end_exclusive_s": 2067.0},
                {"start_s": 2075.0, "duration_s": 1.0, "end_exclusive_s": 2076.0},
            ],
        },
        "asset_resolution": {
            "resolver": "r06-services-r02/service_library.py Library.resolve('index:718292')",
            "use_id": binding["original_use_id"],
            "source_asset_key": binding["asset_key"],
            "source_asset_name": binding["original_request_and_gate"]["name"],
            "canonical_id": binding["canonical_id"],
            "raster_size_px": source_size,
            "mode": source_mode,
            "part_path_from_project_root": image_path.relative_to(root).as_posix(),
            "part_bytes": asset_bytes,
            "part_sha256": asset_sha,
        },
        "method": {
            "reproducer_script_path_from_project_root": Path(__file__).resolve().relative_to(root).as_posix(),
            "reference_downscale": "PIL.Image.resize((160,90), Image.Resampling.BOX); reference is RGB.",
            "video_frame_extraction": "ffmpeg -ss <t> -i <N03-route.mkv> -frames:v 1 -vf scale=160:90:flags=area -pix_fmt rgb24 -f rawvideo pipe:1",
            "mae": "Mean absolute difference over all 160*90*3 uint8 RGB channel values.",
            "pearson": "np.corrcoef(reference_rgb.reshape(-1), frame_rgb.reshape(-1))[0,1] over all channel values.",
            "no_media_copies": True,
            "full_video_decode": False,
        },
        "runtime": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "pillow": Image.__version__,
            "ffmpeg_version": ffmpeg_version,
        },
        "ffmpeg_executable": str(Path(ffmpeg).resolve()),
        "comparisons": comparisons,
        "limits": [
            "This is a spatial comparison of the recorded samples only; it does not identify engine registers or prove all frames in the interval are identical.",
            "The 2045s sample is a control showing that visible title buttons lower whole-frame similarity.",
        ],
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
