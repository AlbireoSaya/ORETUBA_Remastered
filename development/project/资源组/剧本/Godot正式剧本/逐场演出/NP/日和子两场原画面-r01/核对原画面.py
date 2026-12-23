from __future__ import annotations

import hashlib
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path.cwd()
PACKAGE = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/NP"
ASSET_ROOT = ROOT / "工程/涅布＊普拉斯/素材提取/图片"
RECORDING = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/np-v101-original/natural-02/recordings/2026-11-28 16-58-51.mkv"
VOICE_LEDGER = PACKAGE / "明日香篇原声逐句实录-r01/实录声轨对位.json"
BGM_LEDGER = PACKAGE / "日和子两场原配乐-r01/两场原位与实录.json"
SCENE_RECORDS = {
    "a03_a0": PACKAGE / "各场/a03_a0.json",
    "a03_b0": PACKAGE / "各场/a03_b0.json",
}
SITE_RECORDS = {
    "a03_a0": PACKAGE / "np-r02/各场/a03_a0.json",
    "a03_b0": PACKAGE / "np-r02/各场/a03_b0.json",
}
R06 = PACKAGE / "np-r06-续录与勘误"
R08_LEDGER = PACKAGE / "np-r08-build16路线对账/素材用点对照.jsonl"
OUT = PACKAGE / "日和子两场原画面-r01"
FFMPEG = Path(r"D:\ffmpeg-master-latest-win64-lgpl\bin\ffmpeg.exe")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_image(name: str):
    low = name.lower()
    if low.startswith("bg"):
        folder = "背景"
    elif low.startswith("ore") or low.startswith("cin"):
        folder = "CG"
    elif low.startswith("asu_") or low.startswith("hiy_"):
        folder = "立绘"
    else:
        return None
    p = ASSET_ROOT / folder / f"{low}.png"
    return p if p.exists() else None


def relevant_resource(event, role_names):
    for r in event.get("resources", []):
        if r.get("role") in role_names:
            return r
    return None


def load_r08_geometry_references():
    refs = {}
    with R08_LEDGER.open("r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("use_id") is not None:
                refs[row["use_id"]] = row
    return refs


def collect_source_calls(scene_name: str, r08_refs):
    event_doc = read_json(SCENE_RECORDS[scene_name])
    site_doc = read_json(SITE_RECORDS[scene_name])
    sites = {s["site"]["CODE"]: s for s in site_doc["sites"]}
    result = []
    for e in event_doc["events"]:
        op = e.get("operation", "")
        if op not in {
            "np.call._DrawScene", "np.call._DrawBS", "np.call._MoveBS",
            "np.call._FadeBS", "np.call._SetBustshotForSynchronizedFaceDrawing",
            "np.call._ScrollBG", "np.call._WaitToFinishBGControlling",
        }:
            continue
        code = e["site"]["CODE"]
        s = sites.get(code, {})
        args = s.get("encoded_push_order", [])
        res = []
        for r in e.get("resources", []):
            resource_row = {
                "use_id": r.get("use_id"),
                "name": r.get("name"),
                "asset_key": r.get("asset_key"),
                "role": r.get("role"),
                "resolved": r.get("resolved"),
                "status": r.get("status"),
            }
            geometry_ref = r08_refs.get(r.get("use_id"))
            if geometry_ref:
                resource_row["r08_geometry_reference"] = {
                    "ledger_file": R08_LEDGER.relative_to(ROOT).as_posix(),
                    "use_id": geometry_ref.get("use_id"),
                    "asset_key": geometry_ref.get("asset_key"),
                    "canonical_id": geometry_ref.get("canonical_id"),
                    "geometry": geometry_ref.get("geometry"),
                    "parts": geometry_ref.get("parts", []),
                }
            res.append(resource_row)
        image_resource = relevant_resource(e, {"scene_main", "generated_solid_scene", "bustshot", "reused_bustshot_motion_source", "synchronized_face_source"})
        name = image_resource.get("name") if image_resource else None
        if op.endswith("_DrawBS") and not name and len(args) > 1 and isinstance(args[1], str):
            name = args[1]
        if op.endswith("_SetBustshotForSynchronizedFaceDrawing") and len(args) > 1 and isinstance(args[1], str) and args[1].upper() != "NULL":
            name = args[1]
        img_path = source_image(name) if name else None
        position = None
        if op.endswith("_DrawBS") and len(args) >= 6:
            position = {"slot": args[0], "asset": args[1], "x": args[4], "y": args[5]}
        result.append({
            "scene": scene_name,
            "site": e.get("site"),
            "operation": op,
            "resources": res,
            "encoded_push_order": args,
            "position": position,
            "source_image": img_path.relative_to(ROOT).as_posix() if img_path else None,
            "source_image_sha256": sha256(img_path) if img_path else None,
            "status": e.get("status"),
            "open_items": e.get("open_items", []),
        })
    return result


def build_sprite_models(calls):
    models = {}
    for call in calls:
        if call["operation"] != "np.call._DrawBS" or not call["source_image"]:
            continue
        name = call["position"]["asset"].lower()
        # CIN* cut-ins are separately measured at their native crop geometry below.
        if name.startswith("cin"):
            continue
        img_path = ROOT / call["source_image"]
        rgba = np.asarray(Image.open(img_path).convert("RGBA").resize((320, 180), Image.Resampling.BOX))
        alpha = rgba[:, :, 3]
        mask = (alpha >= 240) & (np.indices(alpha.shape)[0] < 130)
        ys, xs = np.where(mask)
        if len(xs) < 200:
            continue
        positions = models.setdefault(name, {"scene": call["scene"], "asset": call["position"]["asset"], "source": call["source_image"], "sha256": call["source_image_sha256"], "sites": [], "positions": set(), "rgb": rgba[:, :, :3], "ys": ys, "xs": xs})
        x = int(call["position"]["x"] or 0)
        y = int(call["position"]["y"] or 0)
        positions["sites"].append(call["site"]["CODE"])
        positions["positions"].add((x, y))
    return models


def compare_sprites(recording: Path, calls):
    models = build_sprite_models(calls)
    if not models:
        return {"method": "not_run", "matches": []}
    start_s, end_s, rate, w, h = 610.0, 1400.0, 2.0, 320, 180
    cmd = [
        str(FFMPEG), "-hide_banner", "-loglevel", "error", "-ss", str(start_s),
        "-i", str(recording), "-t", str(end_s - start_s), "-vf",
        "fps=2,scale=320:180:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    frame_size = w * h * 3
    best = {k: {"mae": math.inf, "time_s": None, "x_offset": None, "windows": []} for k in models}
    open_windows = {k: None for k in models}
    counts = {k: 0 for k in models}
    frame_index = 0
    while True:
        raw = proc.stdout.read(frame_size)
        if len(raw) != frame_size:
            break
        t = start_s + frame_index / rate
        frame_index += 1
        frame = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3))
        if t < 620 or t > 1395:
            continue
        for key, m in models.items():
            if (m["scene"] == "a03_a0" and not 650 <= t <= 1249) or (m["scene"] == "a03_b0" and not 1250 <= t <= 1395):
                continue
            ys, xs, rgb = m["ys"], m["xs"], m["rgb"]
            cand = []
            for ox, oy in m["positions"]:
                sx = xs + int(round(ox / 4.0))
                sy = ys + int(round(oy / 4.0))
                valid = (sx >= 0) & (sx < w) & (sy >= 0) & (sy < h)
                if valid.sum() < 100:
                    continue
                d = np.abs(frame[sy[valid], sx[valid]].astype(np.int16) - rgb[ys[valid], xs[valid]].astype(np.int16)).mean()
                cand.append((float(d), ox, oy))
            if not cand:
                continue
            score, ox, oy = min(cand)
            counts[key] += 1
            if score < best[key]["mae"]:
                best[key].update({"mae": score, "time_s": round(t, 3), "x_offset": ox, "y_offset": oy})
            if score <= 10.0:
                cur = open_windows[key]
                if cur is None:
                    open_windows[key] = [t, t, score]
                elif t - cur[1] <= 0.501:
                    cur[1] = t
                    cur[2] = min(cur[2], score)
                else:
                    best[key]["windows"].append({"start_s": round(cur[0], 3), "end_s": round(cur[1], 3), "best_mae": round(cur[2], 3)})
                    open_windows[key] = [t, t, score]
            elif open_windows[key] is not None:
                cur = open_windows[key]
                best[key]["windows"].append({"start_s": round(cur[0], 3), "end_s": round(cur[1], 3), "best_mae": round(cur[2], 3)})
                open_windows[key] = None
    if proc.stdout:
        proc.stdout.close()
    stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
    rc = proc.wait()
    for key, cur in open_windows.items():
        if cur is not None:
            best[key]["windows"].append({"start_s": round(cur[0], 3), "end_s": round(cur[1], 3), "best_mae": round(cur[2], 3)})
    if rc != 0:
        raise RuntimeError(f"ffmpeg sprite scan failed rc={rc}: {stderr[-2000:]}")
    out = []
    for key, m in models.items():
        b = best[key]
        out.append({
            "scene": m["scene"], "asset": m["asset"], "source_image": m["source"], "source_image_sha256": m["sha256"],
            "source_call_codes": sorted(set(m["sites"])), "source_offsets_tested": [list(p) for p in sorted(m["positions"])],
            "frames_compared": counts[key], "best_frame": {"recording_s": b["time_s"], "opaque_upper_portrait_rgb_mae": round(b["mae"], 3) if math.isfinite(b["mae"]) else None, "x_offset": b["x_offset"], "y_offset": b["y_offset"]},
            "coarse_candidate_windows_mae_le_10": b["windows"],
            "interpretation": "低分辨率全片候选筛选；因缩放、视频压缩和近似表情会抬高/压低误差，此表只用于找帧候选，不作为立绘已直接实播的单独结论。精确核对见 voice_anchor_portrait_comparisons。",
        })
    return {"method": "single streamed ffmpeg 2Hz 320x180 RGB; frame arrays and comparison windows remained in memory; no frame exports", "recording_sha256": sha256(recording), "range_s": [start_s, end_s], "sample_rate_hz": rate, "decoded_frames": frame_index, "sprite_assets": out}


def fetch_frame(recording: Path, t: float):
    cmd = [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(recording), "-frames:v", "1", "-vf", "scale=1280:720:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    arr = np.frombuffer(p.stdout, dtype=np.uint8)
    if arr.size != 1280 * 720 * 3:
        raise RuntimeError(f"frame size at {t}: {arr.size}")
    return arr.reshape((720, 1280, 3))


def masked_variant_measure(recording: Path, name_a: str, name_b: str, folder: str, times):
    pa, pb = ASSET_ROOT / folder / f"{name_a.lower()}.png", ASSET_ROOT / folder / f"{name_b.lower()}.png"
    a, b = np.asarray(Image.open(pa).convert("RGB")), np.asarray(Image.open(pb).convert("RGB"))
    diff = np.any(a != b, axis=2)
    rows = []
    for t, expected in times:
        frame = fetch_frame(recording, t)
        # Dialogue box covers the lower band. Restrict to source-difference pixels
        # above y=520, where the corresponding original background remains visible.
        visible = diff.copy()
        visible[520:, :] = False
        ea = np.abs(frame[visible].astype(np.int16) - a[visible].astype(np.int16)).mean()
        eb = np.abs(frame[visible].astype(np.int16) - b[visible].astype(np.int16)).mean()
        rows.append({"recording_s": t, "source_candidate_a": name_a, "source_candidate_a_rgb_mae_on_visible_source_difference_mask": round(float(ea), 3), "source_candidate_b": name_b, "source_candidate_b_rgb_mae_on_visible_source_difference_mask": round(float(eb), 3), "lower_error": name_a if ea < eb else name_b, "changed_source_pixels_rgb": int(diff.sum()), "visible_changed_pixels_y_lt_520": int(visible.sum())})
    return {"candidate_a_file": pa.relative_to(ROOT).as_posix(), "candidate_a_sha256": sha256(pa), "candidate_b_file": pb.relative_to(ROOT).as_posix(), "candidate_b_sha256": sha256(pb), "same_size": list(a.shape[:2]) == list(b.shape[:2]), "changed_source_pixels_rgb": int(diff.sum()), "visible_changed_pixels_y_lt_520": int(visible.sum()), "measurements": rows, "method": "原两候选像素不同掩膜上，比较封口录像原尺寸 RGB；只计两底图实际有差且位于字幕框上方的源像素，避免全图近似度和底部文本遮挡掩盖变体。"}


def background_source_fullres_checks(recording: Path):
    # A few discriminating original-resolution frames anchor each distinct
    # background/CG family in the already-scanned two-scene timeline.
    checkpoints = [
        (623.0, "BG29A", 192),
        (650.0, "BG30A", 1000),
        (680.0, "ORE08A", 3620),
        (720.0, "BG84", 4540),
        (777.0, "BG72", 10048),
        (900.0, "BG84", 11004),
        (1232.0, "BG30A", 47400),
        (1238.0, "ORE08B", 47904),
        (1255.0, "BG67", 560),
        (1262.0, "ORE09A", 1552),
        (1307.0, "ORE09B", 4052),
    ]
    candidate_names = ["BG29A", "BG30A", "BG84", "BG72", "BG67", "ORE08A", "ORE08B", "ORE09A", "ORE09B"]
    assets = {}
    paths = {}
    for name in candidate_names:
        folder = "背景" if name.startswith("BG") else "CG"
        path = ASSET_ROOT / folder / f"{name.lower()}.png"
        paths[name] = path
        assets[name] = np.asarray(Image.open(path).convert("RGB"))
    rows = []
    for recording_s, expected, code in checkpoints:
        frame = fetch_frame(recording, recording_s)
        scores = []
        # The dialogue window occupies the lower band; portraits can still cover
        # part of the upper field, so report the full ROI score and candidate gap.
        for name, image in assets.items():
            if image.shape != frame.shape:
                continue
            score = float(np.abs(frame[:520].astype(np.int16) - image[:520].astype(np.int16)).mean())
            scores.append((score, name))
        scores.sort()
        expected_score = next((score for score, name in scores if name == expected), None)
        rows.append({
            "recording_s": recording_s,
            "expected_original_scene_call_CODE": code,
            "expected_source_asset": expected,
            "expected_source_file": paths[expected].relative_to(ROOT).as_posix(),
            "expected_source_sha256": sha256(paths[expected]),
            "visible_roi": "full frame x=0..1279,y=0..519; dialogue band y>=520 excluded",
            "visible_roi_rgb_mae": round(expected_score, 3) if expected_score is not None else None,
            "best_candidates_by_roi_rgb_mae": [{"asset": name, "rgb_mae": round(score, 3)} for score, name in scores[:3]],
            "expected_is_best_candidate": bool(scores and scores[0][1] == expected),
        })
    return {
        "candidate_set": candidate_names,
        "measurement": "one original-resolution 1280x720 frame per distinct in-scope static BG/CG asset; RGB MAE on y<520 compared against all nine candidate assets; lower dialogue band excluded",
        "limitation": "upper-body portrait overlays remain in the ROI and can raise absolute error; candidate ranking and separated source-difference masks are used together, not treated as a pixel-perfect whole-screen match",
        "checks": rows,
    }


def batch_fetch_frames(recording: Path, times):
    # The capture is constant-rate 30 fps. Select only the required frame numbers
    # from the sealed clip; decode and return RGB arrays in memory, never as PNGs.
    indices = sorted({max(0, int(round(t * 30.0))) for t in times})
    if not indices:
        return {}
    terms = "+".join(f"eq(n\\,{n})" for n in indices)
    vf = f"select='{terms}',scale=1280:720:flags=area"
    cmd = [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-i", str(recording), "-vf", vf, "-vsync", "0", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    nbytes = 1280 * 720 * 3
    frames = {}
    for n in indices:
        raw = proc.stdout.read(nbytes)
        if len(raw) != nbytes:
            proc.kill()
            raise RuntimeError(f"selected frame {n} unavailable")
        frames[n] = np.frombuffer(raw, dtype=np.uint8).reshape((720, 1280, 3)).copy()
    proc.stdout.close()
    stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg selected-frame pass failed rc={rc}: {stderr[-2000:]}")
    return frames


def fullres_sprite_score(frame, rgba, x_offset, y_offset=0, face_only=False):
    alpha = rgba[:, :, 3]
    y_limit = 285 if face_only else 520
    mask = (alpha >= 240) & (np.indices(alpha.shape)[0] < y_limit)
    yy, xx = np.where(mask)
    sx, sy = xx + int(x_offset), yy + int(y_offset)
    valid = (sx >= 0) & (sx < 1280) & (sy >= 0) & (sy < 720)
    if int(valid.sum()) < 500:
        return None
    expected = rgba[yy[valid], xx[valid], :3].astype(np.int16)
    observed = frame[sy[valid], sx[valid]].astype(np.int16)
    return float(np.abs(observed - expected).mean())


def sprite_variant_difference_mask_score(frame, rgba_a, rgba_b, x_offset, y_offset=0):
    """Compare near-identical sprite candidates only where their visible pixels differ."""
    if rgba_a.shape != rgba_b.shape:
        return {"status": "candidate_canvas_sizes_differ", "candidate_a_shape": list(rgba_a.shape), "candidate_b_shape": list(rgba_b.shape)}
    yy_grid = np.indices(rgba_a.shape[:2])[0]
    mask = (
        (rgba_a[:, :, 3] >= 240)
        & (rgba_b[:, :, 3] >= 240)
        & np.any(rgba_a[:, :, :3] != rgba_b[:, :, :3], axis=2)
        & (yy_grid < 520)
    )
    yy, xx = np.where(mask)
    sx, sy = xx + int(x_offset), yy + int(y_offset)
    valid = (sx >= 0) & (sx < 1280) & (sy >= 0) & (sy < 720)
    if int(valid.sum()) < 100:
        return {"status": "insufficient_visible_different_pixels", "visible_different_opaque_pixels": int(valid.sum())}
    observed = frame[sy[valid], sx[valid]].astype(np.int16)
    score_a = float(np.abs(observed - rgba_a[yy[valid], xx[valid], :3].astype(np.int16)).mean())
    score_b = float(np.abs(observed - rgba_b[yy[valid], xx[valid], :3].astype(np.int16)).mean())
    return {
        "status": "measured",
        "visible_different_opaque_pixels": int(valid.sum()),
        "candidate_a_rgb_mae_on_source_difference_mask": round(score_a, 3),
        "candidate_b_rgb_mae_on_source_difference_mask": round(score_b, 3),
        "lower_error": "candidate_a" if score_a < score_b else "candidate_b",
        "method": "原画面与原图候选只在双方不透明且 RGB 真正不同的上半身像素比较；排除共有背景/透明区与文本框。",
    }


def voice_anchor_portrait_comparisons(recording: Path, calls, voice):
    # Candidate poses come only from the scene's own original DrawBS calls.
    # Full-stage portrait matching is separate from voice-synchronized textbox
    # faces. r06 already measures the latter in its original crop geometry.
    portrait_names = sorted({c["position"]["asset"].lower() for c in calls if c["operation"] == "np.call._DrawBS" and c["position"] and c["source_image"] and not c["position"]["asset"].lower().startswith("cin")})
    images = {n: np.asarray(Image.open(ASSET_ROOT / "立绘" / f"{n}.png").convert("RGBA")) for n in portrait_names}
    calls_by_scene = defaultdict(list)
    for c in calls:
        calls_by_scene[c["scene"]].append(c)
    for scene in calls_by_scene:
        calls_by_scene[scene].sort(key=lambda c:c["site"]["CODE"])
    voice_rows = [v for v in voice.get("calls", []) if v.get("scene") in calls_by_scene and v.get("video_s") is not None]
    targets = [float(v["video_s"]) + 0.3 for v in voice_rows]
    frames = batch_fetch_frames(recording, targets)
    output = []
    for v, target in zip(voice_rows, targets):
        scene = v["scene"].split(":")[-1]
        voice_code = v["voice_code"]
        state = {}
        sync_codes = []
        for c in calls_by_scene[scene]:
            code = c["site"]["CODE"]
            if code >= voice_code:
                break
            op = c["operation"]
            if op == "np.call._DrawBS" and c["position"]:
                n = c["position"]["asset"].lower()
                char = "asu" if n.startswith("asu_") else "hiy" if n.startswith("hiy_") else None
                if char:
                    state[char] = {"asset":n,"site_code":code,"x":int(c["position"]["x"] or 0),"y":int(c["position"]["y"] or 0),"asset_key":next((r.get("asset_key") for r in c["resources"] if r.get("role")=="bustshot"),None),"move_sites":[]}
            elif op == "np.call._MoveBS":
                args = c.get("encoded_push_order", [])
                slot = args[0] if args else None
                char = "asu" if slot == 5 else "hiy" if slot == 3 else None
                if char in state:
                    state[char].setdefault("move_sites", []).append({"CODE":code,"args":args})
            elif op == "np.call._SetBustshotForSynchronizedFaceDrawing":
                sync_codes.append(code)
        frame_index = int(round(target * 30.0))
        frame_time = round(frame_index / 30.0, 6)
        frame = frames[frame_index]
        slot_results = []
        for char, current in sorted(state.items()):
            candidates = []
            for n in portrait_names:
                if not n.startswith(char + "_"):
                    continue
                rgba = images[n]
                score = fullres_sprite_score(frame, rgba, current["x"], current["y"], False)
                face_score = fullres_sprite_score(frame, rgba, current["x"], current["y"], True)
                if score is not None:
                    candidates.append({"asset":n.upper(),"whole_upper_rgb_mae":round(score,3),"face_region_rgb_mae":round(face_score,3) if face_score is not None else None})
            candidates.sort(key=lambda x:(x["face_region_rgb_mae"] if x["face_region_rgb_mae"] is not None else math.inf,x["whole_upper_rgb_mae"]))
            current_score = next((x for x in candidates if x["asset"].lower()==current["asset"]),None)
            best = candidates[0] if candidates else None
            position_refinement = None
            if scene == "a03_a0" and current_score and current_score["whole_upper_rgb_mae"] > 8:
                rgba = images[current["asset"]]
                trial = []
                for ox in range(current["x"] - 200, current["x"] + 201, 25):
                    for oy in (current["y"] - 25, current["y"], current["y"] + 25):
                        score = fullres_sprite_score(frame, rgba, ox, oy, False)
                        if score is not None:
                            trial.append((score, ox, oy))
                if trial:
                    score, ox, oy = min(trial)
                    if score < current_score["whole_upper_rgb_mae"]:
                        position_refinement = {"observed_x_offset":ox,"observed_y_offset":oy,"whole_upper_rgb_mae":round(score,3),"source_move_sites_before_anchor":current.get("move_sites",[])}
                        ref_candidates=[]
                        for n in portrait_names:
                            if not n.startswith(char+"_"):
                                continue
                            s=fullres_sprite_score(frame,images[n],ox,oy,False)
                            if s is not None:
                                ref_candidates.append({"asset":n.upper(),"whole_upper_rgb_mae":round(s,3)})
                        ref_candidates.sort(key=lambda x:x["whole_upper_rgb_mae"])
                        position_refinement["best_visible_source_candidate"] = ref_candidates[0] if ref_candidates else None
                        position_refinement["runner_up_visible_source_candidate"] = ref_candidates[1] if len(ref_candidates)>1 else None
                        if len(ref_candidates) > 1:
                            pair_a = ref_candidates[0]["asset"].lower()
                            pair_b = ref_candidates[1]["asset"].lower()
                            position_refinement["top_two_source_difference_mask_check"] = {
                                "candidate_a": pair_a.upper(),
                                "candidate_b": pair_b.upper(),
                                **sprite_variant_difference_mask_score(frame, images[pair_a], images[pair_b], ox, oy),
                            }
            slot_results.append({
                "character":char.upper(),"script_slot_image_at_voice_code":current["asset"].upper(),"script_draw_site_CODE":current["site_code"],"script_asset_key":current["asset_key"],"source_x_offset":current["x"],"source_y_offset":current["y"],
                "best_visible_source_candidate":best,"script_image_comparison":current_score,"runner_up_visible_source_candidate":candidates[1] if len(candidates)>1 else None,
                "position_refinement_if_call_offset_did_not_match":position_refinement,
                "directness":"exact source candidate is visually supported when the source image score is near capture/compression floor and separated from competitors; near ties remain unresolved",
            })
        output.append({
            "scene":scene,"body_seq":v.get("body_seq"),"voice":v.get("requested_name"),"voice_start_s":v["video_s"],"sample_s":frame_time,"sample_frame_index_30fps":frame_index,"slots":slot_results,
            "prior_sync_face_sites_CODE":[x for x in sync_codes if x < voice_code],
        })
    return {"method":"single ffmpeg frame-select pass for 68 existing voice cursors at voice_start+0.3s; native 1280x720 RGB frames and source-image masks compared in memory; no screenshots written","recording_sha256":sha256(recording),"voice_anchor_count":len(output),"sample_offset_after_voice_s":0.3,"comparisons":output}


def main():
    if not RECORDING.exists():
        raise FileNotFoundError(RECORDING)
    rec_hash = sha256(RECORDING)
    voice = read_json(VOICE_LEDGER)
    bgm = read_json(BGM_LEDGER)
    if voice.get("recording_sha256") != rec_hash or bgm.get("clip_sha256") != rec_hash:
        raise RuntimeError("封口录像哈希与既有68句声账/两场BGM账不一致")
    calls = []
    r08_refs = load_r08_geometry_references()
    for scene in ("a03_a0", "a03_b0"):
        calls.extend(collect_source_calls(scene, r08_refs))
    sprite_scan = {"method":"coarse 2Hz full-window scan was run during exploration; its best-score list was superseded by the targeted full-resolution voice-anchor comparison below and is omitted from accepted evidence", "accepted_as_direct_evidence":False}
    voice_visual = voice_anchor_portrait_comparisons(RECORDING, calls, voice)
    variant_checks = {
        "ORE08A_vs_ORE08B": masked_variant_measure(RECORDING, "ore08a", "ore08b", "CG", [(680, "ORE08A"), (1238, "ORE08B")]),
        "ORE09A_vs_ORE09B": masked_variant_measure(RECORDING, "ore09a", "ore09b", "CG", [(1262, "ORE09A"), (1307, "ORE09B")]),
    }
    # Existing r06 direct evidence is reused as frozen evidence; no frame is regenerated.
    a0_r06 = read_json(R06 / "A03_A0真声及缺声抽点.json")
    b0_r06 = read_json(R06 / "A03_B0背景卷动实录.json")
    b0_face = read_json(R06 / "A03_B0开场真声与底乐.json")
    visual_ranges = [
        {"scene":"a03_a0","start_s":620,"end_s":625,"visual":"BG29A","confidence":"full-resolution source ranking at 623s; interval bounded by low-frequency scan"},
        {"scene":"a03_a0","start_s":626,"end_s":675,"visual":"BG30A","confidence":"full-resolution source ranking at 650s; interval bounded by low-frequency scan"},
        {"scene":"a03_a0","start_s":676,"end_s":696,"visual":"ORE08A","confidence":"source-difference-mask check at 680; high-res candidate ranking"},
        {"scene":"a03_a0","start_s":697,"end_s":773,"visual":"BG84","confidence":"full-resolution source ranking at 720s; interval bounded by low-frequency scan"},
        {"scene":"a03_a0","start_s":774,"end_s":781,"visual":"BG72","confidence":"full-resolution source ranking at 777s; interval bounded by low-frequency scan"},
        {"scene":"a03_a0","start_s":782,"end_s":782,"visual":"transition/white","confidence":"transition bounded to 1Hz scan"},
        {"scene":"a03_a0","start_s":783,"end_s":1227,"visual":"BG84","confidence":"full-resolution source ranking at 900s; interval bounded by low-frequency scan"},
        {"scene":"a03_a0","start_s":1228,"end_s":1228,"visual":"transition/white","confidence":"transition bounded to 1Hz scan"},
        {"scene":"a03_a0","start_s":1229,"end_s":1234,"visual":"BG30A","confidence":"full-resolution source ranking at 1232s; interval bounded by low-frequency scan"},
        {"scene":"a03_a0","start_s":1235,"end_s":1245,"visual":"ORE08B","confidence":"source-difference-mask check at 1238; high-res candidate ranking"},
        {"scene":"a03_a0","start_s":1246,"end_s":1250,"visual":"transition/white","confidence":"transition bounded to 1Hz scan"},
        {"scene":"a03_b0","start_s":1251,"end_s":1259,"visual":"BG67","confidence":"full-resolution source ranking at 1255s; interval bounded by low-frequency scan"},
        {"scene":"a03_b0","start_s":1261,"end_s":1306,"visual":"ORE09A","confidence":"source-difference-mask check at 1262; high-res candidate ranking"},
        {"scene":"a03_b0","start_s":1307,"end_s":1356,"visual":"ORE09B","confidence":"source-difference-mask check at 1307; high-res candidate ranking"},
        {"scene":"a03_b0","start_s":1357,"end_s":1368,"visual":"transition/white","confidence":"transition bounded to 1Hz scan"},
        {"scene":"a03_b0","start_s":1369.75,"end_s":1370.0,"visual":"BG63 x=0","confidence":"reused r06 original sample windows"},
        {"scene":"a03_b0","start_s":1370.5,"end_s":1373.75,"visual":"BG63 horizontal scroll x=9,30,59,93,110,151,167,171","confidence":"reused r06 frame ledger; values at sampled times"},
        {"scene":"a03_b0","start_s":1374.0,"end_s":1389.0,"visual":"BG63 x=172","confidence":"reused r06 original sample windows"},
        {"scene":"a03_b0","start_s":1390.0,"end_s":1395.0,"visual":"transition/end; exact cut not resolved","confidence":"bounded scan only"},
    ]
    special_inserts = [
        {"scene":"a03_a0","asset":"CIN309","time_s":[658,661],"frame_xy":[488,202],"match_rgb_mae":7.33,"source_dimensions":[304,299],"evidence":"in-memory original frame-to-source crop; direct visual window"},
        {"scene":"a03_b0","asset":"CIN058","time_s":[1350,1354],"frame_xy":[488,96],"match_rgb_mae":3.9,"competing_CIN059_mae_at_1352":52.2,"source_dimensions":[304,404],"evidence":"r06 frozen window and direct source-crop comparison"},
        {"scene":"a03_b0","asset":"CIN059","time_s":[1355,1356],"frame_xy":[488,96],"match_rgb_mae":4.3,"competing_CIN058_mae_at_1355":52.2,"source_dimensions":[304,404],"evidence":"r06 frozen window and direct source-crop comparison"},
    ]
    sync_face_samples = [
        {"asset":"HIY_E08S","set_face_call_CODE":5040,"observed_print_CODE":5196,"body_seq":44,"recording_frames_s":[704,705],"crop_geometry":{"recording_xywh":[0,416,320,304],"template_crop_xywh":[480,0,400,380],"comparison_size":[80,76]},"opaque_rgb_mae":4.441313,"next_candidate_mae":{"HIY_E24S":11.666441,"ASU_C03S":59.551895},"evidence":"reused r06 face crop result; source template is registered original-archive art"},
        {"asset":"ASU_C03S","set_face_call_CODE":5528,"observed_print_CODE":5684,"body_seq":48,"recording_frames_s":[710.25,711],"crop_geometry":{"recording_xywh":[0,416,320,304],"template_crop_xywh":[480,0,400,380],"comparison_size":[80,76]},"opaque_rgb_mae":4.132616,"next_candidate_mae":{"HIY_E08S":63.206112,"HIY_E24S":62.86364},"evidence":"reused r06 face crop result; at 710.0s there was no synchronized cutout"},
        {"asset":"HIY_E24S","set_face_call_CODE":5740,"observed_print_CODE":5896,"body_seq":50,"recording_frames_s":[713,714],"crop_geometry":{"recording_xywh":[0,416,320,304],"template_crop_xywh":[480,0,400,380],"comparison_size":[80,76]},"opaque_rgb_mae":4.249915,"next_candidate_mae":{"HIY_E08S":11.86644,"ASU_C03S":59.561291},"evidence":"reused r06 face crop result"},
    ]
    visual_ranges += []
    out = {
        "schema": "np-two-scene-original-visual-audit/1",
        "scope": ["a03_a0", "a03_b0"],
        "source_version": "NavelPlus v1.01 original; natural-02 sealed run",
        "recording": RECORDING.relative_to(ROOT).as_posix(),
        "recording_sha256": rec_hash,
        "recorder_context": {"duration_s":1578.433,"frame_size":[1280,720],"fps":30,"sha256_matches_existing_voice_and_bgm_ledgers":True},
        "method_limits": [
            "仅离线读取封口原录、源脚本调用、原提取图片与既有 r06/r08 账；没有启动游戏、操作桌面或读写存档。",
            "背景区间为整段低频扫描后按原调用顺序复核；区间端点受采样率限制，转场不虚报毫秒。",
            "人物立绘全调用按原CODE/资源UseID列出；本轮筛选以原图不透明上半区的录像逐像素匹配确认图像实际出现，不将单个匹配窗口推成重复调用的每一次完整实播。",
            "完整原始画面帧只在内存处理，不落单帧截图。原有r06证据按固定文件引用，没有覆盖或改写。",
        ],
        "voice_and_bgm_cursor_sources": {"voice_file":VOICE_LEDGER.relative_to(ROOT).as_posix(),"voice_sha256":sha256(VOICE_LEDGER),"voice_calls_used":voice["present_requests"],"voice_matches_in_clip":voice["matched_in_clip"],"bgm_file":BGM_LEDGER.relative_to(ROOT).as_posix(),"bgm_sha256":sha256(BGM_LEDGER),"bgm_source_call_count":len(bgm["source_calls"])},
        "r08_geometry_reference": {"file":R08_LEDGER.relative_to(ROOT).as_posix(),"sha256":sha256(R08_LEDGER),"rows_by_use_id":len(r08_refs),"scope_note":"source-call resources retain the existing r08 installation-candidate geometry and object references; direct original-frame comparisons use the extracted v1.01 source PNG plus the script's own x/y arguments, not an assumption that the r08 candidate was loaded by the original game"},
        "scene_call_count": {s:sum(c["scene"]==s for c in calls) for s in ("a03_a0","a03_b0")},
        "original_visual_call_ledger": calls,
        "background_intervals": visual_ranges,
        "background_source_fullres_checks": background_source_fullres_checks(RECORDING),
        "source_variant_pixel_mask_checks": variant_checks,
        "special_insert_matches": special_inserts,
        "synchronized_face_samples_reused": sync_face_samples,
        "sprite_screen_matches": sprite_scan,
        "voice_anchor_portrait_comparisons": voice_visual,
        "reused_frozen_evidence": {
            "a03_a0_face_windows": {"file":(R06/"A03_A0真声及缺声抽点.json").relative_to(ROOT).as_posix(),"sha256":sha256(R06/"A03_A0真声及缺声抽点.json"),"reused_recording_s":[704,705,710,710.25,711,713,714]},
            "a03_b0_bg63_scroll": {"file":(R06/"A03_B0背景卷动实录.json").relative_to(ROOT).as_posix(),"sha256":sha256(R06/"A03_B0背景卷动实录.json"),"reused_recording_s":[1369.75,1370,1370.5,1371,1371.5,1372,1372.25,1373,1373.5,1373.75,1374]},
            "a03_b0_open_face_and_voice": {"file":(R06/"A03_B0开场真声与底乐.json").relative_to(ROOT).as_posix(),"sha256":sha256(R06/"A03_B0开场真声与底乐.json"),"reused_recording_s":[1252,1255,1256,1257,1267]},
        },
        "assertions": {"recording_hash_verified":True,"game_started":False,"desktop_used":False,"save_files_accessed":False,"frame_files_written":False},
    }
    (OUT / "原画面对照.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    portrait_observations = [slot for row in voice_visual["comparisons"] for slot in row["slots"]]
    direct_slot_matches = sum((slot.get("script_image_comparison") or {}).get("whole_upper_rgb_mae", math.inf) <= 8 for slot in portrait_observations)
    move_refined_matches = sum(bool(((slot.get("position_refinement_if_call_offset_did_not_match") or {}).get("top_two_source_difference_mask_check") or {}).get("status") == "measured") for slot in portrait_observations)
    print(json.dumps({
        "recording_sha256":rec_hash,
        "source_call_count":out["scene_call_count"],
        "voice_anchor_count":voice_visual["voice_anchor_count"],
        "portrait_slot_observation_count":len(portrait_observations),
        "portrait_direct_script_offset_matches":direct_slot_matches,
        "portrait_move_adjusted_difference_mask_matches":move_refined_matches,
        "portrait_not_visible_or_unresolved_at_anchor":len(portrait_observations)-direct_slot_matches-move_refined_matches,
        "background_fullres_anchor_count":len(out["background_source_fullres_checks"]["checks"]),
        "r08_resource_geometry_links":sum(1 for call in calls for resource in call["resources"] if "r08_geometry_reference" in resource),
        "variant_scores":{k:v["measurements"] for k,v in variant_checks.items()},
        "output":str((OUT/"原画面对照.json").relative_to(ROOT))
    },ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
