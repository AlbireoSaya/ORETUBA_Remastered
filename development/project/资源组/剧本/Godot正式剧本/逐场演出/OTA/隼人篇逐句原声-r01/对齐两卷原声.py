"""Align registered dialogue voices on the two sealed OTA Hayato recordings."""
import bisect
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
OTA = HERE.parent
LIB = OTA.parents[3] / "游戏资源库/五源定稿候选/统一取件-r09"
BASE = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ota-hayato-scene-boundaries-r01"
sys.path.insert(0, str(LIB))
from service_library import Library

RATE = 8000
STEP = 4


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def audio(path):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-i", str(path),
           "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "pipe:1"]
    return np.frombuffer(subprocess.check_output(cmd), dtype="<f4")


def voice_calls(scene):
    entries = read(OTA / "ota-reading-r07/各场" / (scene + ".json"))["events"]
    calls = []
    for i, event in enumerate(entries):
        for item in event.get("resources", []):
            if item["role"] != "voice_line":
                continue
            following = entries[i + 1] if i + 1 < len(entries) else {}
            caption = following.get("chinese") if following.get("operation") == "ota.literal" else None
            calls.append({"scene": scene, "voice": item["name"], "use_id": item["use_id"],
                          "pc": event["site"]["offset"], "asset_key": item["asset_key"],
                          "canonical_id": item["asset_binding"]["canonical_id"],
                          "record_sha256": event["original"]["record_sha256"],
                          "next_literal": caption})
    return calls


def reduced(wave):
    return wave[:len(wave)//STEP*STEP].reshape(-1, STEP).mean(axis=1)


def scores(signal, template):
    """Pearson correlation for every valid start, avoiding silence divisions."""
    x = signal.astype(np.float64)
    y = template.astype(np.float64)
    y -= y.mean()
    n = len(y)
    if len(x) < n or np.dot(y, y) < 1e-9:
        return np.empty(0)
    fft_n = 1 << (len(x) + n - 2).bit_length()
    dots = np.fft.irfft(np.fft.rfft(x, fft_n) * np.fft.rfft(y[::-1], fft_n), fft_n)[n-1:len(x)]
    sums = np.r_[0., x.cumsum()]
    powers = np.r_[0., (x*x).cumsum()]
    var = powers[n:] - powers[:-n] - (sums[n:]-sums[:-n])**2/n
    return dots / np.sqrt(np.maximum(var, 1e-8) * np.dot(y, y))


def window_pair(wave, picker):
    # Restrict to the start of the utterance so fast AUTO advancement can still be measured.
    picked = picker(wave[:RATE*3])
    if picked is None:
        return []
    return [(round(w["source_offset_s"] * RATE), w["sample"].astype(np.float32)) for w in picked]


def search(mix, coarse, pair, bounds):
    lower, upper = bounds
    if not pair or upper < lower:
        return None
    # Propose on the loudest disjoint window, verify both independently at full rate.
    off, ref = max(pair, key=lambda item: float(np.sum(item[1]**2)))
    a = max(0, int((lower*RATE+off)//STEP))
    b = min(len(coarse), int((upper*RATE+off+len(ref))//STEP)+2)
    cor = scores(coarse[a:b], reduced(ref))
    matches = []
    for _ in range(6):
        if not len(cor):
            break
        pos = int(cor.argmax())
        if cor[pos] < .35:
            break
        start = (a+pos)*STEP-off
        cor[max(0,pos-80):pos+81] = -1
        obs = []
        for offset, sample in pair:
            left = max(0, start+offset-24)
            right = min(len(mix), start+offset+len(sample)+25)
            probe = scores(mix[left:right], sample)
            if len(probe):
                j = int(probe.argmax())
                obs.append((left+j-offset, float(probe[j])))
        if (len(obs)==2 and abs(obs[1][0]-obs[0][0]) <= 16
                and min(v for _,v in obs) >= .78 and max(v for _,v in obs) >= .86):
            matches.append(obs)
    if len(matches) != 1:
        return None
    obs = matches[0]
    return {"audio_zero_s": round(sum(i for i,_ in obs)/(2*RATE), 7),
            "windows": [{"source_offset_samples": off, "sample_count": len(sample),
                         "zero_sample": t, "r": round(r,6)} for (off,sample),(t,r) in zip(pair,obs)],
            "searched_audio_s": [round(lower,4), round(upper,4)]}


def bounds(marks, index, duration):
    ids = sorted(marks)
    k = bisect.bisect_left(ids, index)
    if k < len(ids) and ids[k] == index:
        t = marks[index]
        return max(0., t-.8), min(duration, t+.8)
    return (max(0., marks[ids[k-1]]-.06) if k else 0.,
            min(duration, marks[ids[k]]+.06) if k < len(ids) else duration)


def run():
    helper_file = BASE / "align_ota_scene_boundaries.py"
    spec = importlib.util.spec_from_file_location("hayato_edges", helper_file)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    baseline = read(BASE / "scene-boundaries-r01.json")
    catalog = Library(LIB)
    assets = {}
    result = {"sample_rate": RATE, "edge_input_sha256": sha(BASE / "scene-boundaries-r01.json"),
              "window_picker_sha256": sha(helper_file), "scenes": {}, "recordings": {}}
    for rec in baseline["inputs"]["recordings"]:
        clip = rec["clip_id"]
        scenes = baseline["route_scene_order"][clip]
        calls = [call for scene in scenes for call in voice_calls(scene)]
        for scene in scenes:
            result["scenes"][scene] = sha(OTA / "ota-reading-r07/各场" / (scene + ".json"))
        path = ROOT / rec["path"]
        assert sha(path) == rec["media_sha256"]
        offset = rec["calibration"]["audio_video_offset_s"]
        mix = audio(path)
        coarse = reduced(mix)
        duration = len(mix)/RATE
        nums = {call["use_id"]: i for i,call in enumerate(calls)}
        assert len(nums) == len(calls)
        marks = {}
        for scene in baseline["scenes"]:
            if scene["route_clip_id"] == clip:
                for kind in ("first", "last"):
                    anchor = scene.get(kind+"_audible_request_edge", {}).get("confirmed_boundary_call")
                    if anchor and anchor.get("matched_audio_onset_s") is not None:
                        marks[nums[anchor["use_id"]]] = anchor["matched_audio_onset_s"] - offset
        for i, call in enumerate(calls):
            use = call["use_id"]
            if use not in assets:
                item = catalog.resolve(use)
                part, = item["parts"]
                assert item["asset_key"] == call["asset_key"] and item["canonical_id"] == call["canonical_id"]
                assert sha(part["path"]) == part["sha256"]
                wav = audio(part["path"])
                assets[use] = (part["sha256"], window_pair(wav, helper.choose_windows))
            call["source_sha256"], pair = assets[use]
            lo, hi = bounds(marks, i, duration)
            hit = search(mix, coarse, pair, (lo, min(hi, lo+55)))
            call["match"] = hit
            if hit:
                marks[i] = hit["audio_zero_s"]
            if i%300==0:
                print(clip,i,len(calls),flush=True)
        # Recheck misses only inside the tightest source-ordered span bounded by
        # earlier/later anchors. No positive time is assigned by interpolation.
        for i, call in enumerate(calls):
            if not call["match"]:
                lo, hi = bounds(marks, i, duration)
                pair = assets[call["use_id"]][1]
                hit = search(mix, coarse, pair, (lo,hi))
                if hit:
                    call["match"] = hit
                    marks[i] = hit["audio_zero_s"]
            if call["match"]:
                call["match"]["recording_s"] = round(call["match"]["audio_zero_s"]+offset, 7)
        positive = [r["match"]["recording_s"] for r in calls if r["match"]]
        assert all(b>a for a,b in zip(positive,positive[1:])), "check repeated/reordered lines before release"
        result["recordings"][clip] = {"path": rec["path"], "sha256": rec["media_sha256"],
            "video_minus_audio_s": offset, "calls": calls, "confirmed": len(positive)}
        print(clip,len(positive),"/",len(calls),flush=True)
    target = HERE / "两卷逐句原声.json"
    if "--write" in sys.argv:
        with target.open("x",encoding="utf8") as stream:
            json.dump(result,stream,ensure_ascii=False,indent=1)
            stream.write("\n")
    else:
        assert read(target) == result


if __name__ == "__main__":
    run()
