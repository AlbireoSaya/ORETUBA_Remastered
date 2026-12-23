"""Match source music and dialogue across the S02_03G -> G1 -> G4 choice."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
PROJECT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
TOOLS = PROJECT / "工具" / "lucifen" / "Lucifen-Tools"
sys.path[:0] = [str(PROJECT / "工程/我们没有翅膀R/工具"), str(TOOLS)]
import lpk_media

lpk_media.KEYS = str(TOOLS / "LPK-Keys.json")
MEDIA = PROJECT / "备份/我们没有翅膀R-安装介质/SET_UP"
CHOICE = HERE.parents[1] / "跨源对照" / "OTR第二章03G第一项原录-20261129.json"
RATE = 4000
START = 15010


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wave(options, data=None, rate=RATE, channel="side"):
    args = ["ffmpeg", "-v", "error", *options, "-vn", "-map", "0:a:0", "-ar", str(rate),
            "-ac", "2", "-f", "f32le", "pipe:1"]
    raw = subprocess.run(args, input=data, capture_output=True, check=True).stdout
    stereo = np.frombuffer(raw, "<f4").reshape(-1, 2)
    signal = (stereo[:, 0] - stereo[:, 1]) / 2 if channel == "side" else stereo.mean(axis=1)
    return np.diff(signal, prepend=np.float32(0))


def match_start(reference, recording, scan_start, intervals):
    length = round(RATE * .45)
    energy = np.r_[0., np.cumsum(reference.astype("d") ** 2)]
    local = energy[length:] - energy[:-length]
    energy = np.r_[0., np.cumsum(recording.astype("d") ** 2)]
    rec_energy = energy[length:] - energy[:-length]
    nfft = 1 << (len(recording) + length - 2).bit_length()
    spectrum = np.fft.rfft(recording, nfft)
    matches = []
    for lo, hi in intervals:
        lower = round(lo * RATE)
        upper = min(round(hi * RATE) - length, len(local))
        if upper <= lower:
            continue
        pos = lower + int(np.argmax(local[lower:upper]))
        excerpt = reference[pos:pos + length]
        dots = np.fft.irfft(spectrum * np.fft.rfft(excerpt[::-1], nfft), nfft)[length - 1:len(recording)]
        scores = dots / np.sqrt(np.maximum(rec_energy, rec_energy.max() * 1e-8) * (excerpt @ excerpt))
        best = int(scores.argmax())
        matches.append({"source_offset_s": pos / RATE, "onset_s": scan_start + (best - pos) / RATE,
                        "correlation": round(float(scores[best]), 5)})
    return matches


def fit(rec, ref, t, origin, seconds, loop_length=None, radius=0):
    n = round(seconds * RATE)
    offset = round((t - START) * RATE)
    y = rec[offset:offset + n].astype("d")
    phase = t - origin
    if loop_length is not None:
        phase %= loop_length
    pos = round(phase * RATE)
    results = []
    for shift in range(-radius, radius + 1):
        indices = pos + shift + np.arange(n)
        if loop_length is None and (indices[0] < 0 or indices[-1] >= len(ref)):
            continue
        x = ref[indices % len(ref)].astype("d")
        energy = x @ x
        cov = x @ y
        correlation = cov / np.sqrt(energy * (y @ y)) if energy > 0 and y @ y > 0 else 0
        results.append((float(correlation), float(cov / energy) if energy else 0., shift))
    corr, gain, shift = max(results)
    return {"t": t, "correlation": round(corr, 5), "gain": round(gain, 5), "shift_samples": shift}


def original_commands():
    selections = {"s02_03g": (35567, 35799, 36414, 37091), "s02_03g1": (1140, 2752, 3019),
                  "s02_03g4": (1923, 2089, 5479, 5643, 5896)}
    commands = []
    for scene, pcs in selections.items():
        data = (PROJECT / "工程/我们没有翅膀R/语料/R版SCRIPT" / (scene + ".tob")).read_bytes()
        bundle = PROJECT / "临时/r-full-scene-bundles-20261028-01/bundles" / scene / "records.json"
        parsed = json.loads(bundle.read_bytes())
        assert parsed["source_sha256"] == sha(data)
        for pc in pcs:
            row = next(item for item in parsed["records"] if item["start"] == pc)
            assert sha(data[pc:row["end"]]) == row["raw_sha256"]
            commands.append({"scene": scene, "pc": pc, "source_sha256":sha(data), "op":row["opcode"],
                             "gate":row["condition"], "args":[{"kind":a["kind"], "value":a["text"] or a["value"]}
                                                              for a in row["items"]]})
    return commands


def main():
    choice = json.loads(CHOICE.read_bytes())
    movie = PROJECT / choice["recording"]
    rec = wave(["-ss", str(START), "-i", str(movie), "-t", "1100"])
    bgm = lpk_media.load(str(MEDIA / "BGM.LPK"))
    refs, media = {}, {}
    for name in ("23a","23b","24a","22a","22b","29a","29b"):
        member = "bgm" + name + ".ogg"
        data = lpk_media.read(bgm, member)
        refs[name] = wave(["-i","pipe:0"], data)
        pcm = subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-map","0:a:0",
                              "-ac","1","-f","s16le","pipe:1"],input=data,capture_output=True,check=True).stdout
        info = subprocess.run(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=sample_rate",
                              "-of","csv=p=0","-i","pipe:0"],input=data,capture_output=True,check=True).stdout
        native_rate = int(info.strip())
        media[name] = {"member":member,"ogg_sha256":sha(data),"native_rate":native_rate,
                       "native_sample_count":len(pcm)//2,"duration_s":len(pcm)/(2*native_rate)}
    starts, measures = {}, {}
    for name, lo, hi in (("23a",15095,15165),("24a",15095,15165),("22a",15105,15175),("29a",15965,16030)):
        sample = rec[(lo-START)*RATE:(hi-START)*RATE]
        matches = match_start(refs[name],sample,lo,[(0,2),(2,5),(5,10),(10,15)])
        offsets = [m["onset_s"] for m in matches]
        assert len(offsets) >= 3 and max(offsets)-min(offsets) <= .001 and min(m["correlation"] for m in matches) > .6
        starts[name] = float(np.median(offsets))
        measures[name] = matches
    b_start = starts["22a"] + media["22a"]["duration_s"]
    loop_len = media["22b"]["duration_s"]
    continuous = [fit(rec, refs["22b"], second, b_start, 1, loop_len, radius=2)
                  for second in range(15177,15976)]
    fade = [fit(rec,refs["22b"],round(t,3),b_start,.2,loop_len,radius=1)
            for t in np.arange(15976.25,15978.751,.125)]
    b29 = starts["29a"] + media["29a"]["duration_s"]
    follow = [fit(rec,refs["29b"],t,b29,1,radius=2) for t in (16003,16020,16055,16090)]
    b23 = starts["23a"] + media["23a"]["duration_s"]
    short_loop = [fit(rec,refs["23b"],t,b23,.5,radius=2) for t in (15130,15131,15132)]
    # Verify that G4 really ran after G1 and before track 29. Use the voice archive independently.
    voice = lpk_media.load(str(MEDIA / "VOICE.LPK"))
    speech = wave(["-ss","15900","-i",str(movie),"-t","92"],channel="mid")
    voices = {}
    for name in ("eri0192","eri0194"):
        data = lpk_media.read(voice,name+".ogg")
        ref = wave(["-i","pipe:0"],data,channel="mid")
        matches = match_start(ref,speech,15900,[(0,1),(1,2),(2,4)])
        assert len(matches)>=2 and max(m["onset_s"] for m in matches)-min(m["onset_s"] for m in matches)<.002
        voices[name]={"source_sha256":sha(data),"matches":matches}
    assert min(x["correlation"] for x in follow)>.65
    return {"source":"OTR","movie":choice["recording"],"recording_status":"active; past interval only",
            "range_checked":[START,START+1100],"choice_evidence":CHOICE.name,"choice_sha256":sha(CHOICE.read_bytes()),
            "commands":original_commands(),"ogg":media,"A_starts":measures,"B_first_22_s":b_start,
            "B_first_29_s":b29,"B_23_before_24":short_loop,"B_22_continuous_1s":continuous,
            "B_22_fade_0_2s":fade,"B_29_after_A":follow,"G4_voice":voices,
            "scope":"R original chapter 2 research-only common segment; no change to five-source admission or deployed game."}


if __name__ == "__main__":
    print(json.dumps(main(),ensure_ascii=False,indent=2))
