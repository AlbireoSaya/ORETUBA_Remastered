"""Recheck the two sword cut-ins against the original NavelPlus recording."""
from pathlib import Path
import hashlib
import json
import re
import sqlite3
import subprocess

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[4] / "游戏资源库/五源定稿候选"
LIB = BASE / "统一取件-r07"
MAP = BASE / "NP原调用高清裁取-r01/mapping.json"
CALLS = ("index:717551", "index:717554")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def texture(db, canonical_id):
    part, relative, expected = db.execute(
        "select part,relative_path,byte_sha256 from asset_part join media_object using(object_id) "
        "where canonical_id=?", (canonical_id,),
    ).fetchall()[0]
    assert part == "main"
    path = LIB / relative
    assert digest(path.read_bytes()) == expected
    with Image.open(path) as im:
        return im.convert("RGBA")


def video_frames(movie, start, count, width, height):
    vf = "format=rgb24,showinfo"
    if width != 1280:
        vf = f"scale={width}:{height}:flags=area," + vf
    run = subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info", "-copyts", "-ss", str(start),
        "-i", str(movie), "-map", "0:v:0", "-frames:v", str(count), "-vf", vf,
        "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1",
    ], capture_output=True, check=True)
    assert b"config in time_base: 1/1000" in run.stderr
    pts = [int(x) for x in re.findall(rb"\bn:\s*\d+\s+pts:\s*(-?\d+)", run.stderr)][:count]
    frames = np.frombuffer(run.stdout, np.uint8).reshape(-1, height, width, 3)
    assert len(pts) == len(frames) == count
    return list(zip(pts, frames))


def estimate_origin(frame, source):
    # Test the entire drawable area at four-pixel spacing, then refine the best neighbourhood.
    h, w, _ = source.shape
    ys, xs = np.mgrid[10:h-12:29, 11:w-10:25]
    ys, xs = ys.ravel(), xs.ravel()
    ref = source[ys, xs]
    def search(x_positions, y_positions):
        best = (float("inf"), None, None)
        for y in y_positions:
            pixels = frame[y+ys, x_positions[:, None]+xs]
            score = np.abs(pixels-ref).mean(axis=(1, 2))
            i = int(score.argmin())
            best = min(best, (float(score[i]), int(x_positions[i]), int(y)))
        return best
    _, x, y = search(np.arange(0, 1281-w, 4), range(0, 721-h, 4))
    _, x, y = search(np.arange(max(0,x-3), min(1280-w,x+3)+1),
                     range(max(0,y-3), min(720-h,y+3)+1))
    return x, y


def transition_samples(movie, sources):
    ref = np.stack([np.asarray(im.convert("RGB").resize((76,101), Image.Resampling.BOX),
                               dtype=np.int16) for im in sources])
    times = video_frames(movie, 1348.7, 180, 320, 180)
    bg = times[0][1].astype(float)
    sy, sx = np.mgrid[6:94:11, 3:74:8]
    sy, sx = sy.ravel(), sx.ravel()
    # Moving picture is partly outside the screen at first. Score visible samples
    # by improvement over the pre-entry frame, with the blend strength fitted.
    left = np.arange(0, 320)
    screen_x = left[:,None] + sx
    valid = screen_x < 320
    screen_x = screen_x.clip(0,319)
    before = bg[24+sy,screen_x]
    diff = ref[0,sy,sx] - before
    norm = np.sum(diff**2 * valid[:,:,None], axis=(1,2)).clip(1)
    photo_diff = ref[1,sy,sx].astype(float) - ref[0,sy,sx]
    entry, replacement = [], []
    for pts, frame in times:
        if 1348933 <= pts <= 1349200:
            residual = frame[24+sy,screen_x] - before
            dot = np.sum(diff*residual*valid[:,:,None], axis=(1,2))
            alpha = np.clip(dot/norm, 0, 1)
            gain = 2*alpha*dot - alpha**2*norm
            i = int(np.argmax(gain))
            entry.append(dict(pts_ms=pts, fitted_left_px=int(left[i]*4),
                              fitted_mix=round(float(alpha[i]),4), search_pixel_step=4))
        if 1353800 <= pts <= 1354333:
            obs = frame[24+sy,122+sx].astype(float)
            first = ref[0,sy,sx]
            weight = np.sum((obs-first)*photo_diff)/np.sum(photo_diff**2)
            residual = np.abs(obs-first-weight*photo_diff).mean()
            replacement.append(dict(pts_ms=pts, frame_mean_rgb=round(float(frame.mean()),3),
                                    fitted_second_weight=round(float(weight),4),
                                    fit_mae=round(float(residual),3)))
    return entry, replacement


def main():
    mapping = load_json(MAP)
    movie_info = mapping["inputs"]["natural_02_capture"]
    movie = Path(movie_info["path"])
    assert digest(movie.read_bytes()) == movie_info["sha256"]
    scene_path = HERE.parent / "各场/a03_b0.json"
    scene = load_json(scene_path)
    source_events = {e["site"]["CODE"]:e for e in scene["events"]}
    db = sqlite3.connect((LIB/"catalog.sqlite3").as_uri()+"?mode=ro", uri=True)
    sources, hd, rows = [], [], []
    for call in CALLS:
        line = mapping["by_original_call_id"][call]
        ev = source_events[line["site"]["CODE"]]
        assert ev["operation"] == "np.call._DrawBS"
        native, high = [texture(db, line[field]) for field in ("original_canonical_id","highres_canonical_id")]
        assert native.size == (304,404) and high.size == (608,808)
        assert native.getextrema()[3] == high.getextrema()[3] == (255,255)
        assert digest(native.tobytes()) == line["original_rgba8_sha256"]
        asset = json.loads(db.execute("select original_asset_json from asset_alias where asset_key=?",
                                     (line["original_asset_key"],)).fetchone()[0])
        loc = asset["locator"]
        with Path(loc["archive"]).open("rb") as arc:
            arc.seek(loc["offset"])
            raw = arc.read(loc["raw_bytes"])
        assert digest(raw) == line["original_raw_sha256"]
        assert asset["embedded_anchor_flag"] == 0 and asset["embedded_anchor"] is None
        src = np.asarray(native.convert("RGB"), dtype=np.int16)
        projected = np.asarray(high.convert("RGB").resize(native.size, Image.Resampling.LANCZOS),dtype=np.int16)
        sources.append(native)
        hd.append(projected)
        rows.append(dict(call_id=call, scene=line["scene"], site=line["site"], original_request=line["original_request_and_gate"],
                         source_call=ev["parameters"]["call"], source_archive_locator=loc,
                         source_raw_sha256=digest(raw), source_rgba_sha256=digest(native.tobytes()),
                         cbg_header_hex=raw[:32].hex(), embedded_anchor_flag=0, embedded_anchor=None,
                         original_canonical_id=line["original_canonical_id"],
                         candidate_canonical_id=line["highres_canonical_id"], candidate_from_call=line["highres_reference_call_id"],
                         native_size=[304,404], highres_size=[608,808], logical_size=[304,404],
                         candidate_downsample_vs_native_rgb_mae=round(float(np.abs(src-projected).mean()),4)))
    db.close()
    images = [np.asarray(im.convert("RGB"), dtype=np.int16) for im in sources]
    for i, time in enumerate([1352,1355]):
        pts, frame = video_frames(movie, time, 1, 1280, 720)[0]
        x,y = estimate_origin(frame, images[i])
        crop = frame[y:y+404,x:x+304].astype(np.int16)
        rows[i]["settled_picture"] = dict(pts_ms=pts, frame_rgb_sha256=digest(frame.tobytes()),
            stage=[1280,720], xywh=[x,y,304,404],
            rgb_mae_native=round(float(np.abs(crop-images[i]).mean()),4),
            rgb_mae_other=round(float(np.abs(crop-images[1-i]).mean()),4),
            rgb_mae_projected_hd=round(float(np.abs(crop-hd[i]).mean()),4))
    entry, replacement = transition_samples(movie, sources)
    result = dict(scene=scene["scene"], source_scene_index_sha256=digest(scene_path.read_bytes()),
                  source_mapping_sha256=digest(MAP.read_bytes()), original_movie=movie_info,
                  applicable_scope="only these two calls; use the original NP transform for motion, placement, fade and restoration",
                  lookup_policy="same full opaque texture at 2x density; no physical crop; preserve original logical size, placement and slot",
                  rows=rows, entry=entry, flash_and_replacement=replacement)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
