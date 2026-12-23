"""Reproduce the isolated stage evidence. Requires Python 3, NumPy and Pillow."""
from pathlib import Path
import argparse
import hashlib
import json
import wave

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
S = HERE.parents[3]
ROOT = HERE.parents[8]
T = ROOT / "临时" / "Wingless-FullMotion-20261219"
RUN = T / "speech" / "release"
EARLY = T / "release"
RJ = S / "project"
EV = S / "证据"
CUT = EV / "明日香直切"
R2 = EV / "全量制作"
LID = "routes/eyes/lid.gdshader"
BASE = "48496d9f2cec21dd6170de5977dfe3ac5897866ed390442343aa886e97b0e377"
ROSTER = "asu21 asu20 miy01 miy05 hiy10a hiy09 nar25 nar13 ai_36a ai_38 kob28a kob27 mis76 mis74a tl2_bg1".split()
TARGET = {"mis76", "mis74a"}
checklist = {}
runs = {}


def sha(path):
    key = path.relative_to(ROOT).as_posix()
    if key not in checklist:
        checklist[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return checklist[key]


def read(path):
    sha(path)
    return json.loads(path.read_bytes())


def frame(path, size=(1440, 1080)):
    sha(path)
    with Image.open(path) as img:
        assert img.size == size, path
        return hashlib.sha256(img.convert("RGB").tobytes()).hexdigest()


def rgb(path):
    sha(path)
    with Image.open(path) as img:
        return np.array(img.convert("RGB"))


assert sha(R2 / "冻结清单.sha256") == BASE
base = read(RUN / "baseline.json")
assert base["version"]["冻结清单.sha256"] == BASE
fixed = {k: v for k, v in base["inputs"].items() if not k.startswith("motion/")}
assert len(fixed) == 187
assert sha(HERE / "r2-base" / "lid.gdshader") == fixed[LID]
for path in ("art/actor/face/asu02n_face.png", "actor/face/portrait.gdshader", "actor/studio.gd",
             "actor/voice/asuka_curve.gd", "actor/voice/asuka.wav", "actor/voice_playback.gd",
             "art/routes/mis76.png", "art/routes/mis74a.png", "routes/eyes.gd",
             "routes/eyes/traces.gd", "routes/eyes/skin.gdshaderinc", "motion.gd"):
    assert sha(RJ / path) == fixed[path]


def capture(name, case, helper, candidate=None):
    folder = RUN / name
    actual = read(folder / "actual.json")
    result = read(folder / "result.json")
    probe = read(folder / "probe.json")
    assert actual["case"] == case and actual["baseline"] == sha(RUN / "baseline.json")
    assert actual["helpers"]["inspection/stage/" + helper] == sha(HERE / helper)
    assert result["terminal"]["cleanup_ok"] and result["terminal"]["returncode"] == 0
    assert result["source_unchanged"] and not result["errors"] and not probe["errors"]
    assert probe["window"] == [1440, 1080] and not probe["packed"]
    changed = {k: result["after"].get(k) for k, v in fixed.items() if result["after"].get(k) != v}
    assert changed == ({LID: sha(HERE / candidate / "lid.gdshader")} if candidate else {}), changed
    assert not {k for k in result["after"] if k not in fixed and not k.startswith("motion/")}
    data = probe["details"]["stage"]
    assert data["ok"] and not data["failures"]
    for shot, values in probe["records"].items():
        assert sha(folder / (shot + ".png")) == values["png"]
    log = folder / "godot.log"
    sha(log)
    assert "SHADER ERROR" not in log.read_text("utf8") and "SCRIPT ERROR" not in log.read_text("utf8")
    runs[name] = {"case": case, "probe": sha(folder / "probe.json"), "changed": changed,
                  "renderer": probe["renderer"], "test": actual["helpers"]["inspection/stage/" + helper]}
    return data


def title_check(data, folder_name, original=None):
    assert data["checks"] == 140 and len(data["switches"]) == 22
    assert all(item[1] == item[2] and ROSTER[item[1]] == item[3] for item in data["switches"])
    assert [item[3] for item in data["switches"][:15]] == ROSTER
    legacy = read(R2 / "候选-r2" / "旧版同相位.json")
    source = read(EARLY / "titles01" / "result.json")["after"]
    assert all(source[k] == v for k, v in fixed.items())
    parts = {}
    changed = {}
    assert set(data["titles"]) == set(ROSTER)
    for scene in ROSTER:
        record = data["titles"][scene]
        assert record["title"] != record["clear"]
        for label, key in (("at-207", "clear"), ("title", "title")):
            path = EARLY / "titles01" / (scene + "-" + label + ".png")
            assert sha(path) == legacy["scenes"][scene][label]
            assert frame(path) == record[key], (scene, label)
        assert frame(RUN / folder_name / ("lid-" + scene + ".png")) == record["closed"]
        parts[scene] = [k for k in ("blink", "breath", "hair") if record[k] != record["neutral"]]
        assert len(parts[scene]) == 3
        if original:
            before = original["titles"][scene]
            delta = sorted(k for k in record if record[k] != before[k])
            if delta:
                changed[scene] = delta
    if original:
        assert changed == {k: ["blink", "closed"] for k in TARGET}, changed
        assert original["classroom"] == data["classroom"]
    classic = read(EARLY / "packed05" / "probe.json")["details"]["classic"]
    classroom = data["classroom"]
    assert all(classic[k] == v for k, v in legacy["selected"].items())
    assert len(classroom["frames"]) == 14 and classroom["frames"] == legacy["selected"]
    cuts = []
    for key, digest in classroom["frames"].items():
        path = CUT / "直切定格" / ("frame-%04d.png" % int(key))
        if path.exists():
            assert frame(path) == digest
            cuts.append(int(key))
    speech = {}
    for key in [185, 278, 474, 561, 890, 1020]:
        point = classroom[str(key)]
        assert point["active"] != point["rest"] and point["mouth"] > 0.8
        assert frame(RUN / folder_name / ("speech-%04d.png" % key)) == point["active"]
        speech[str(key)] = [point["expression"], point["pose"], round(point["mouth"], 4)]
    assert len(cuts) == 8
    return {"r2_titles": 30, "r2_classroom": 14, "cuts": sorted(cuts), "samples": speech,
            "parts": parts, "changed": changed, "switches": len(data["switches"])}


def delta_stats(sec):
    return [round(float(v * 1000), 3) for v in np.percentile(sec, [0, 50, 95, 100])]


def clock_report(values):
    a = np.asarray(values, dtype=float)
    active = (a[:, 4] > 0) & (a[:, 5] > 0)
    assert abs(a[:, 1] - a[:, 2]).max() < 1e-6
    assert set(a[:, 7]) == {0.0, 1.0} and a[-1, 2] > 13 and a[-1, 6] == 0
    curve = json.loads((RJ / "actor/voice/asuka_curve.gd").read_text("utf8").split("const VALUES :=", 1)[1].strip().replace(",\n]", "\n]"))
    assert len(curve) == 1251
    error = abs(np.interp(a[:, 2] * 100, np.arange(len(curve)), curve, right=0) - a[:, 6])
    assert error.max() < 1e-5
    pos = (a[:, 3] - a[:, 2])[active]
    assert not np.any(a[a[:, 5] == 0, 6])
    turns = a[np.nonzero(np.diff(a[:, 7]))[0] + 1, 1]
    assert len(turns) == 2 and 5.15 <= turns[0] < 5.25 and 10.15 <= turns[1] < 10.25
    return {"samples": len(values), "playing": int(active.sum()), "max_curve_error": round(float(error.max()), 8),
            "voice_minus_clock_ms": delta_stats(pos), "absolute_ms": delta_stats(abs(pos)),
            "over_85ms": int((abs(pos) > 0.085).sum()), "poses": [round(float(v), 6) for v in turns],
            "player_done": round(float(a[a[:, 4] == 0, 1][0]), 6),
            "clock_done": round(float(a[a[:, 5] == 0, 1][0]), 6)}


def bus_report(data):
    f = RUN / "stage03"
    assert data["driver"] == "Dummy" and data["discarded"] == 0
    assert sha(f / "master.f32") == data["audio"]
    bus = np.fromfile(f / "master.f32", "<f4").reshape(-1, 2)
    assert len(bus) == data["mix_frames"] and np.all(np.isfinite(bus))
    y = bus.mean(axis=1, dtype=float)
    rate = int(data["sample_rate"])
    with wave.open(str(RJ / "actor/voice/asuka.wav")) as w:
        assert w.getframerate() == rate and w.getnchannels() == 1 and w.getsampwidth() == 2
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
    n = 1 << (len(x) + len(y) - 1).bit_length()
    corr = np.fft.irfft(np.fft.rfft(y, n) * np.conj(np.fft.rfft(x, n)), n)
    shift = int(np.argmax(corr))
    if shift > n // 2:
        shift -= n
    offset_x = max(0, -shift)
    offset_y = max(0, shift)
    common = min(len(x) - offset_x, len(y) - offset_y)
    assert np.where(abs(x) > 0.0001)[0][-1] < offset_x + common
    xa = x[offset_x:offset_x + common]
    ya = y[offset_y:offset_y + common]

    def energy(signal):
        width = int(rate * 0.01)
        return np.sqrt(np.mean(signal[:len(signal) // width * width].reshape(-1, width)**2, axis=1))

    a = np.asarray(data["trace"], dtype=float)
    expected = (a[:, 9] - shift) / rate
    active = (a[:, 4] > 0) & (a[:, 5] > 0)
    skew = (expected - a[:, 2])[active]
    assert np.corrcoef(xa, ya)[0, 1] > 0.99999
    samples = []
    for t in [1, 3, 5, 7, 9, 10, 11, 12, 12.5]:
        ix = np.argmin(abs(a[:, 2] - t))
        samples.append([round(float(v), 5) for v in (a[ix, 2], a[ix, 3], expected[ix])])
    return {"shift": shift, "rate": rate, "bus_samples": len(y), "aligned_samples": common,
            "corr": round(float(np.corrcoef(xa, ya)[0, 1]), 12),
            "energy_corr": round(float(np.corrcoef(energy(xa), energy(ya))[0, 1]), 12),
            "sample_end_ms": round(float(np.where(abs(x) > 0.0001)[0][-1] / rate * 1000), 3),
            "mix_minus_clock_ms": delta_stats(skew), "checkpoints": samples,
            "clock": clock_report(data["trace"])}


def lid_report(data):
    folder = RUN / "stage03"
    assert set(data["eye_frames"]) == {str(i) for i in range(323, 354)}
    traces = {}
    for key, point in data["eye_frames"].items():
        path = folder / ("eye-" + key + ".png")
        assert sha(path) == point[4] and point[3] == 1
        if key == "351":
            assert np.array_equal(rgb(path), rgb(RUN / "stage01" / "speech-0561.png")[155:385, 480:960])
        if int(key) not in [331, 334, 335, 336, 351, 337, 338, 339, 340, 341, 353]:
            continue
        with Image.open(path) as img:
            intensity = np.asarray(img.convert("L"), float)
        profile = []
        for (y, x, end) in [(125, 169, 200), (120, 268, 310)]:
            rows = np.where(intensity[y:168, x:end].mean(1) < 114)[0] + y
            runs_ = np.split(rows, np.where(np.diff(rows) > 1)[0] + 1)
            profile.append([[int(r[0]), int(r[-1])] for r in runs_ if len(r)])
        traces[key] = [round(point[0], 6), round(point[1], 6), *profile]
    for key in ["335", "336", "351", "337", "338", "353"]:
        assert all(len(bands) == 1 for bands in traces[key][2:])
    return traces


def historical_hair():
    """Re-evaluate the historical author's rectangles and eye outlines. No renderer."""
    import ast
    import math
    import re
    folder = ROOT / "临时" / "Wingless-14"
    helper = folder / "hair" / "verify.py"
    assert sha(helper) == "1f848d8d22b044693225b793fe0c3f97481e02eb79f3970ba1c474ee202781b3"
    specs = {row.targets[0].id: ast.literal_eval(row.value)
             for row in ast.parse(helper.read_text("utf8")).body
             if isinstance(row, ast.Assign) and isinstance(row.targets[0], ast.Name)
             and row.targets[0].id in ("FIXED", "LIVE")}
    old = read(folder / "hair" / "WINGS14-hair04-check.json")
    assert not old["failures"] and len(old["captures"]) == 12
    for k, fingerprint in old["hash"].items():
        assert fixed["routes/" + k] == fingerprint == sha(RJ / "routes" / k)
    data = (RJ / "routes/eyes/traces.gd").read_text("utf8").split("const DATA := ", 1)[1]
    eyes = ast.literal_eval(re.sub(r"Vector[24]\(([^)]+)\)", r"[\1]", data))
    count = 0
    points = 0
    for scene, info in eyes.items():
        prior = old["captures"][scene]
        source = folder / "release" / prior["source"]
        records = read(source / "probe.json")["records"]
        still = rgb(source / (scene + "-neutral.png"))
        neutral = records[scene + "-neutral"]
        assert neutral["hair"] == neutral["scarf"] == neutral["wind"] == 0
        masks = []
        a, b, c, d = info["frame"]
        angle = info["angle"]
        for eye in info["eyes"]:
            line = np.asarray(eye["line"])
            x = np.arange(line[0, 0], line[-1, 0]+1)
            top = np.interp(x, line[:, 0], line[:, 1])
            low = np.interp(x, line[:, 0], line[:, 3])
            coords = np.concatenate([u + 1j*np.arange(v, w+1) for u, v, w in zip(x, top, low)])
            art = complex(a, b) + (coords - complex(c, d)) * complex(math.cos(angle), math.sin(angle))
            index = np.unique((art.imag * 1080 / 1450).astype(int) * 1440 + (art.real * 1440 / 1934).astype(int))
            count += 1
            points += len(index)
            masks.append(index)
        for label, direction in (("left", -1), ("right", 1)):
            record = records[scene + "-" + label]
            assert record["wind"] == direction and record["hair"] == record["scarf"] == 1.5
            assert not any(record[k] for k in ("blink", "breath", "mist", "snow"))
            moved = rgb(source / (scene + "-" + label + ".png"))
            mask = np.any(moved != still, axis=2)
            assert int(mask.sum()) == prior[label]["changed_pixels"]
            for eye in masks:
                assert not mask.ravel()[eye].any()
            for branch, key in (("LIVE", "dynamic_changes"), ("FIXED", "fixed_changes")):
                for desc, (left, top, right, bottom) in specs[branch][scene].items():
                    amount = int(mask[top:bottom, left:right].sum())
                    assert amount == prior[label][key][desc] and bool(amount) == (branch == "LIVE")
    return {"eyes": count, "samples": int(points), "fixed": sum(map(len, specs["FIXED"].values())),
            "live": sum(map(len, specs["LIVE"].values())), "scenes": len(eyes)}


def history():
    keep = {}
    for label in ("正常播放", "实包声音", "实包画面", "逐帧差量"):
        data = read(CUT / (label + ".json"))
        if label == "逐帧差量":
            assert data["speech_equal"] and data["clock_expression_blink_breath_equal"]
            assert data["original_take_sha256"] == fixed["actor/voice/asuka.wav"]
            assert len(data["changed"]) + data["unchanged"] == 750
        elif label == "实包声音":
            keep["energy_corr"] = data["correlation"]
            keep["post_exit_peak"] = data["post_exit_peak"]
        elif label == "实包画面":
            keep["red_vs_expected"] = data["red_vs_expected"]
    old = read(EV / "十四景" / "验收摘要.json")
    assert old["scenes"] == ROSTER
    controls = old["controls"]["refs_and_freeze"]
    assert sorted(controls) == sorted(ROSTER)
    for item in controls.values():
        assert item["held"] == item["paused"] and item["held"] != item["step"]
        assert item["back"] == item["step"] and item["back"] != item["ref"]
    measured = {}
    for scene, info in old["sample"].items():
        folder = ROOT / "临时" / "Wingless-14" / "release" / "movement01"
        assert [sha(folder / (scene + "-" + label + ".png")) for label in ("exhale", "inhale")] == info["endpoints"]
        measured[scene] = {k: v["xy"] for k, v in info["points"].items()}
    assert len(measured) == 13
    for scene in TARGET:
        for k in (50, 100):
            sha(ROOT / "临时" / "Wingless-14" / "release" / "face02" / ("%s-blink-%d.png" % (scene, k)))
    return {"previous_points": measured, "previous_CUT": keep}


def lower_profile(path, scene, stamp=75):
    '''Locate the lower border of the dark aperture in the rotated chart, at one fixed pose only.'''
    img=np.asarray(Image.open(path/(scene+'-%03d.png'%stamp)).convert('RGB'),float)
    if scene=='mis76':
        ax,ay,c,d,ang,ox,oy=963,477,322,182,-.10,485,185
        specs=[(188,44,222,-7,10),(477,52,221,-7,8)]
    else:
        ax,ay,c,d,ang,ox,oy=563,444,260,200,-.58,240,158
        specs=[(164,28,242,-2,11),(365,41,244,-4,9)]
    out=[]
    for mx,rx,yb,dx,dy in specs:
        x=mx+rx*np.arange(-.85,.86,.10)
        y=np.arange(yb-47,yb+1,0.25)
        sx=(ax+(x[None,:]-c)*np.cos(ang)-(y[:,None]-d)*np.sin(ang))*1440/1934-ox+dx-.5
        sy=(ay+(x[None,:]-c)*np.sin(ang)+(y[:,None]-d)*np.cos(ang))*1080/1450-oy+dy-.5
        xx=sx.astype(int);yy=sy.astype(int)
        xw=sx-xx;yw=sy-yy
        r=((1-xw)*(1-yw)*img[yy,xx,0]+xw*(1-yw)*img[yy,xx+1,0]+(1-xw)*yw*img[yy+1,xx,0]+xw*yw*img[yy+1,xx+1,0])
        n=np.where(r <202, y[:,None], np.nan)
        track=np.nanmax(n,axis=0)
        assert np.isfinite(track).all()
        middle = float(np.mean(track[8:10]))
        side = float(np.mean(track[[2,3,14,15]]))
        out.append({"rim":track.tolist(), "central_minus_sides":round(middle - side,3)})
    return out


def fringe(before, after, candidate, natural, original):
    case = "stagephase" if natural else "stagefringe"
    helper = "fringe_phase.gd" if natural else "fringe.gd"
    a = capture(before, case, helper)["captures"]
    b = capture(after, case, helper, candidate)["captures"]
    assert a.keys() == b.keys()
    assert len(a) == (46 if natural else 30)
    changes = {}
    for key in a:
        assert a[key]["pose"] == b[key]["pose"] and a[key]["box"] == b[key]["box"]
        scene, phase = key.split("-")
        assert scene in TARGET
        src, dst = RUN / before / (key + ".png"), RUN / after / (key + ".png")
        assert sha(src) == a[key]["png"] and sha(dst) == b[key]["png"]
        aa, bb = rgb(src), rgb(dst)
        if scene == "mis76" and phase == "100":
            assert np.array_equal(aa[189:217, 342:376], bb[189:217, 342:376]), key
        y, x = np.where(np.any(aa != bb, axis=2))
        same = a[key]["frame"] == b[key]["frame"]
        assert same == (len(y) == 0), key
        if phase in ("000", "120", "140"):
            assert same, key
        if phase in ("045", "075", "100", "110", "130", "885", "1052"):
            assert not same, key
        if phase in ("045", "100"):
            whole = [RUN / case_name / ("whole-" + key + ".png") for case_name in (before, after)]
            assert [frame(p) for p in whole] == [a[key]["frame"], b[key]["frame"]]
            assert int(np.any(rgb(whole[0]) != rgb(whole[1]), axis=2).sum()) == len(y)
        if phase == "100":
            assert a[key]["frame"] == original["titles"][scene]["closed"]
        # Each mask uses two eye windows in the saved crop. This is a bound
        # on affected pixels, not a measure of subjective drawing quality.
        if scene == "mis76":
            inside = (((x > 32) & (x < 201) & (y > 94) & (y < 246)) |
                      ((x > 247) & (x < 444) & (y > 69) & (y < 218)))
        else:
            inside = (((x > 44) & (x < 172) & (y > 137) & (y < 282)) |
                      ((x > 161) & (x < 316) & (y > 50) & (y < 213)))
        assert inside.all(), (key, int((~inside).sum()))
        box = [int(x.min()), int(y.min()), int(x.max()), int(y.max())] if len(y) else []
        changes[key] = [len(y), box]
    return changes


def review(args):
    old = capture("stage01", "stagecheck", "inspect.gd")
    clock = capture("stage02", "stageclock", "inspect.gd")
    bus = capture("stage03", "stagebus", "clock_check.gd")
    notes = {
        "baseline": title_check(old, "stage01"),
        "history": history(),
        "locks": historical_hair(),
        "clock": clock_report(clock["clock"]),
        "bus": bus_report(bus),
        "lids": lid_report(bus),
        "initial": fringe("fringe01", "fringe02", "r01", False, old),
    }
    if args.phase and args.candidate:
        notes["narrow"] = fringe("fringephase01", "fringephase02", "r02", True, old)
        notes["narrow_profile"] = {scene: lower_profile(RUN / "fringephase02", scene)
                                   for scene in sorted(TARGET)}
        notes["phase"] = fringe(args.phase[0], args.phase[1], args.candidate, True, old)
        notes["lower"] = {scene: {run: lower_profile(RUN / run, scene) for run in args.phase}
                          for scene in sorted(TARGET)}
    if args.final and args.candidate:
        current = capture(args.final, "stagecheck", "inspect.gd", args.candidate)
        notes["regression"] = title_check(current, args.final, old)
        assert args.phase
        data = read(RUN / args.phase[1] / "probe.json")["details"]["stage"]["captures"]
        for scene in TARGET:
            assert data[scene + "-100"]["frame"] == current["titles"][scene]["closed"]
    sha(HERE / "readback.py")
    if args.seal or (HERE / "audit.json").exists():
        assert sha(HERE.parents[1] / "project" / LID) == sha(HERE / args.candidate / "lid.gdshader")
    for path in HERE.glob("*.md"):
        import re
        sha(path)
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text("utf8")):
            if target != "audit.json":
                file = (HERE / target).resolve()
                assert file.is_relative_to(ROOT) and file.is_file(), target
    return {"baseline": BASE, "runs": runs, "readback": notes, "files": checklist}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate")
    parser.add_argument("--phase", nargs=2)
    parser.add_argument("--final")
    parser.add_argument("--seal", action="store_true", help="Write the first, immutable local evidence manifest.")
    arguments = parser.parse_args()
    frozen_path = HERE / "audit.json"
    if frozen_path.exists() and not arguments.candidate:
        frozen = json.loads(frozen_path.read_bytes())
        for k, v in frozen["parameters"].items():
            setattr(arguments, k, v)
    manifest = review(arguments)
    manifest["parameters"] = {k: v for k, v in vars(arguments).items() if k != "seal"}
    if arguments.seal:
        assert arguments.final and arguments.phase and arguments.candidate
        with frozen_path.open("x", encoding="utf8", newline="\n") as sink:
            json.dump(manifest, sink, ensure_ascii=False, sort_keys=True, indent=1)
            sink.write("\n")
    if frozen_path.exists():
        saved = json.loads(frozen_path.read_bytes())
        assert manifest == saved, "evidence or source changed"
        print("Manifest verified", sha(frozen_path))
    print("Windows evidence", list(runs))
    print("Classroom clock", manifest["readback"]["clock"])
    if "phase" in manifest["readback"]:
        phase = manifest["readback"]["phase"]
        print("Paired samples", len(phase), "unchanged", [k for k, v in phase.items() if not v[0]])
    if "regression" in manifest["readback"]:
        print("Changed title tests", manifest["readback"]["regression"]["changed"])

