"""从封口原录、日版 BGM.LPK、既有画面核对和 r08 原位复算。标准输出为 JSON。"""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
SCENES = HERE.parent / "各场"
TEMP = ROOT / "临时/FIVE-SEM-20261128-godot-cues"
CATALOG = next(p for p in HERE.parents if p.name == "资源组") / "游戏资源库/五源定稿候选/统一取件-r08/catalog.sqlite3"
ORIGINAL = Path("D:/Gal/[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)")
sys.path[:0] = [str(ROOT / "工程/我们没有翅膀R/工具"), str(ROOT / "工具/lucifen/Lucifen-Tools")]
import lpk_media

RATE = 8000
TAIL = 8872.0

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def decode(args, payload=None):
    command = ["ffmpeg", "-v", "error", *args, "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "pipe:1"]
    result = subprocess.run(command, input=payload, capture_output=True, check=True)
    return np.frombuffer(result.stdout, "<f4")

def best_match(recording, query):
    rec = recording.astype("d")
    query = query.astype("d") - query.mean(dtype="d")
    n = len(query)
    size = 1 << (len(rec) + n - 2).bit_length()
    sums = np.r_[0.0, rec.cumsum()]
    squares = np.r_[0.0, (rec*rec).cumsum()]
    variance = squares[n:] - squares[:-n] - (sums[n:] - sums[:-n])**2/n
    denominator = np.sqrt(np.maximum(1e-12, variance) * (query @ query))
    corr = np.fft.irfft(np.fft.rfft(rec, size) * np.fft.rfft(query[::-1], size), size)[n-1:len(rec)] / denominator
    index = int(corr.argmax())
    return index, round(float(corr[index]), 6)

def measure():
    old_path = TEMP / "ota-hayato-original-bgm-r02a/title-menu-pcm-r02a.json"
    old = read_json(old_path)
    receipt = old["capture_receipt"]
    capture = ROOT / receipt["path"]
    with capture.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    assert digest == receipt["sha256"]
    rec = decode(["-ss", str(TAIL), "-i", str(capture), "-t", "87.666"])
    lpk_media.KEYS = str(ROOT / "工具/lucifen/Lucifen-Tools/LPK-Keys.json")
    lpk_media.GAME = "Ore-tachi ni Tsubasa wa Nai AfterStory"
    archive = lpk_media.load(str(ORIGINAL / "BGM.LPK"))
    refs, calls = {}, []
    with sqlite3.connect(CATALOG.as_uri()+"?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""select use_id,scene,pc,asset_key,canonical_id,raw_sha256
            from asset_call join asset_alias using(source,asset_key)
            where source='OTA' and use_id in (84493,84494) order by use_id""").fetchall()
        assert len(rows) == 2
        for row in rows:
            entry = dict(row)
            name = entry["asset_key"].rsplit(":", 1)[1]
            blob = lpk_media.read(archive, name)
            assert entry["scene"] == "title" and entry["pc"] == 12464
            assert sha(blob) == entry["raw_sha256"] and entry["canonical_id"] == "file-sha256-" + sha(blob)
            key = name[:-4].upper()
            refs[key] = decode(["-i", "pipe:0"], blob)
            entry["decoded_length_s_at_8khz"] = len(refs[key])/RATE
            calls.append(entry)
    passes = []
    for key, lo, hi, offsets, seconds in [
        ("BGM89A", 0, 5, [.01, .09, .18, .34, .47], .18),
        ("BGM89B", 0, 23, [.25, 1, 3, 6, 10], 1),
        ("BGM89B", 70, 87.6, [.25, 1, 3, 6, 10], 1)]:
        probes = []
        for off in offsets:
            query = refs[key][round(off*RATE):round((off+seconds)*RATE)]
            at, score = best_match(rec[round(lo*RATE):round(hi*RATE)], query)
            probes.append({"source_s":off,"length_s":seconds,"score":score,
                           "origin_s": round(TAIL+lo+at/RATE-off, 6)})
        origins = {x["origin_s"] for x in probes}
        assert len(origins) == 1 and min(x["score"] for x in probes) > .85
        passes.append({"name":key,"search_clip_s":[TAIL+lo,TAIL+hi],"origin_s":origins.pop(),"probes":probes})
    origins = [p["origin_s"] for p in passes]
    assert abs(origins[1]-origins[0]-len(refs["BGM89A"])/RATE) < 1/RATE
    assert abs(origins[2]-origins[1]-len(refs["BGM89B"])/RATE) < 1/RATE
    checks = []
    for row in old["menu_window_rows"]:
        t = row["video_window_start_s"]
        start = round((t - TAIL)*RATE)
        phase = round((t - (origins[2] if t >= origins[2] else origins[1]))*RATE)
        q = refs["BGM89B"][phase:phase+RATE]
        score = float(np.corrcoef(rec[start:start+RATE],q)[0,1])
        checks.append({"capture_s":t,"predicted_phase_s":phase/RATE,"score":round(score,6)})
    source_event = next(e for e in read_json(SCENES/"13_5b.json")["events"] if e["site"]["FILE"] == 17951)
    return {"version":"r01","capture":receipt["path"],"capture_sha256":digest,
        "prior_menu_samples":str(old_path.relative_to(ROOT).as_posix()),"prior_menu_samples_sha256":sha(old_path.read_bytes()),
        "rate_hz":RATE,"source_calls":calls,"recorded_starts":passes,"predicted_clock_check_1s":checks,
        "visual_evidence":old["frame_evidence"],"source_gate":source_event["next"]["control"],
        "original_state_values_at_gate":None,"hidden_scene_captured_in_this_ending":False,
        "limits":"Decoded recording times. Menu identity also uses visible title buttons. This measurement contains no Godot playback."}

if __name__ == "__main__":
    print(json.dumps(measure(),ensure_ascii=False,indent=2))
