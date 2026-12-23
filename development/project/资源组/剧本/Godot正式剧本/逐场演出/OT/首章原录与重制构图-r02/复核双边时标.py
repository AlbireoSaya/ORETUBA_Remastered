from pathlib import Path
import json
import hashlib
import math
import runpy
import subprocess

import numpy as np

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent / "首章原录与重制构图-r01"
M = runpy.run_path(str(LEGACY / "analyze_ot_s01_01a_composition.py"))
CAP = M["CAP"]

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()

def frame_after_stable(stable, stop, floor=0.0):
    # Both arguments are seconds from frame zero of the corresponding video.
    n = math.ceil(30 * max(stable + 0.50, floor) - 0.0001)
    assert stable < n / 30 < stop
    return n

def full_width_frames(path, indices):
    selected = sorted(set(indices))
    terms = "+".join(f"not(n-{n})" for n in selected)
    vf = "select='" + terms + "',scale=534:300:flags=lanczos"
    packed = subprocess.check_output([str(M["FFMPEG"]),"-v","error","-threads","2","-i",str(path),
                                      "-an","-vf",vf,"-vsync","0","-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
    frames = np.frombuffer(packed, np.uint8).reshape(len(selected),300,534,3)
    return dict(zip(selected, frames, strict=True))

def star_checks(a, b):
    checks = []
    for x,y in M["STATIC_POINTS"]:
        ac = M["peak"](a,x,y,r=4)
        bc = M["peak"](b,x,y,r=4)
        checks.append({"patch_center":[x,y],"original":ac,"remake":bc,
                       "delta_xy":[bc["xy"][i]-ac["xy"][i] for i in (0,1)]})
    return checks

def centered(image):
    patch = np.asarray(image,dtype=np.float32)[10:80,12:148]
    patch = patch - patch.mean()
    return patch / np.sqrt(np.sum(patch*patch))

def main():
    original = read(M["ORIG_TL"])["lines"]
    remake = read(M["CAND_GLYPHS"])
    short = read(CAP / "supplemental-av.json")["short_lines_and_following"]
    old = read(LEGACY / "composition-metrics.json")["feature_check"]["per_line"]
    clock = read(CAP / "clock-audit.json")
    receipt = read(CAP / "receipt.json")
    fade = next(row for row in receipt["stage_samples"] if row.get("pc") == 772 and row.get("scene") == "s01_01a.sob")
    fade_end = clock["receipt_start_s"] + fade["ms"] / 1000 + 2.0
    assert clock["zero"] == "first captured rendered viewport sample"
    assert len(old) == len(original) == len(remake) == 52
    inputs = [M["ORIG"], M["CAND"], M["ORIG_TL"], M["CAND_GLYPHS"], CAP/"supplemental-av.json", CAP/"clock-audit.json", CAP/"receipt.json", LEGACY/"composition-metrics.json"]
    hashes = {p.relative_to(M["ROOT"]).as_posix():sha(p) for p in inputs}
    assert hashes[M["ORIG"].relative_to(M["ROOT"]).as_posix()] == M["ORIG_VIDEO_SHA"]
    assert hashes[M["CAND"].relative_to(M["ROOT"]).as_posix()] == M["CAND_VIDEO_SHA"]
    rows = []
    for a, b, prev in zip(original, remake, old, strict=True):
        line = a["line"]
        assert line == b["id"] == prev["line"]
        full_size = b["pixel_stable_s"] is None
        source = short[line] if full_size else b
        first, stable = source["pixel_first_glyph_s"], source["pixel_stable_s"]
        accepted = b["accepted_sample_s"]
        old_s = prev["candidate_frame"] / 30
        old_phase = "before_first" if old_s < first else "typing" if old_s < stable else "stable" if old_s < accepted else "after_accept"
        rows.append({"line":line, "H462":a["source_call_pc"],
                     "original_stable_s":a["first_settled_text_pattern_s"], "original_clear_s":a["clear_or_fade_observed_s"],
                     "original_frame":frame_after_stable(a["first_settled_text_pattern_s"], a["clear_or_fade_observed_s"]),
                     "remake_first_ink_s":first, "remake_stable_s":stable, "remake_auto_accept_s":accepted,
                     "remake_frame":frame_after_stable(stable, accepted, fade_end+0.15 if line=="line-13" else 0.0),
                     "remake_glyph_evidence":"full_size_pixel_mask" if full_size else "downsampled_pixel_mask",
                     "previous_remake_frame":prev["candidate_frame"], "previous_frame_phase":old_phase})
    grab = M["decode_selected"]
    a_frames,_ = grab(M["ORIG"], [r["original_frame"] for r in rows], False)
    b_frames,_ = grab(M["CAND"], [r["remake_frame"] for r in rows], True)
    intervals = []
    for row in rows:
        lo = math.ceil((max(row["remake_stable_s"], fade_end if row["line"]=="line-13" else 0)+0.15)*30)
        hi = min(lo+84,math.floor((row["remake_auto_accept_s"]-0.20)*30))
        assert hi >= lo
        intervals.append((lo,hi))
    small,_,_ = M["decode_gray_windows"](M["CAND"], intervals)
    matched_ids = []
    for row,(lo,hi) in zip(rows,intervals,strict=True):
        a = a_frames[row["original_frame"]]
        ref = centered(Image.fromarray(a).resize((160,120),Image.Resampling.LANCZOS).convert("L"))
        score,n = max((float(np.sum(ref*centered(small[i]))),i) for i in range(lo,hi+1))
        matched_ids.append(n)
        row["similar_phase_remake_frame"]=n
        row["remake_phase_search_inclusive_frames"]=[lo,hi]
        row["similar_phase_background_ncc"]=round(score,6)
    matched,_=grab(M["CAND"],matched_ids,True)
    examples=["line-13","line-35","line-85","line-115"]
    ids=[row["remake_frame"] for row in rows if row["line"] in examples]
    wide=full_width_frames(M["CAND"],ids)
    viewport=full_width_frames(CAP/"viewport.mkv",ids)
    assert all(np.array_equal(wide[n],viewport[n]) for n in ids)
    sheet=Image.new("RGB",(934,4*326),(9,12,21))
    draw=ImageDraw.Draw(sheet)
    for row in rows:
        a=a_frames[row["original_frame"]]
        row["fixed_time_star_checks"]=star_checks(a,b_frames[row["remake_frame"]])
        row["similar_phase_star_checks"]=star_checks(a,matched[row["similar_phase_remake_frame"]])
        if row["line"] in examples:
            y=examples.index(row["line"])*326
            draw.text((6,y+4), f'{row["line"]}  original #{row["original_frame"]}     |     remake #{row["remake_frame"]}',fill="white")
            sheet.paste(Image.fromarray(a),(0,y+23))
            sheet.paste(Image.fromarray(wide[row["remake_frame"]]),(400,y+23))
    result={"source":"OT S01_01A, original natural-r04 and r05 release-natural-auto-r01",
            "stage_measurement_px":[400,300],"fps":30,
            "method":"Each video is sampled 0.50 s after that line's measured stable ink, rounded up to a frame. On the first remake line, also wait for the starfield fade. Fixed time frames are chosen without background phase matching. A separate field selects the closest background phase only inside the same stable sentence window. Four full-width remake samples also match the original viewport container at the same frame number. Prior frame phase uses the published pixel first/stable and AUTO accept from the same viewport clock.",
            "inputs_sha256":hashes, "rows":rows}
    sheet.save(HERE/"同句双边帧样.png")
    (HERE/"原位双边时标.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("pairs",len(rows),"frame_checks",sum(len(r["similar_phase_star_checks"]) for r in rows))

if __name__ == "__main__":
    main()
