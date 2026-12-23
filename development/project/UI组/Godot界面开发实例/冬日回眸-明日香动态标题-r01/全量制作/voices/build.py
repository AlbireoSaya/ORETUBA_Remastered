"""Verify the local voice catalog or write an isolated rebuild to a fresh directory."""
import argparse
import ast
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import runpy
import subprocess
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
P, S, W, ROOT = (HERE.parents[i] for i in (0, 1, 4, 6))
RES = W / "资源组"
LIB = RES / "krkr素材库"
RAW = RES / "游戏资源库/原始媒体"
GROUPS = RES / "美术统一/五源立绘超分前清点_20261125/主图分组.jsonl"
ROLES = ROOT / "成品/我们没有翅膀 重制版/formal_data/voice-roles.json"
ASU = S / "project/actor/voice"
APERTURE = runpy.run_path(str(S / "工具/语音开合.py"))["aperture"]


def jsonl(file):
    with file.open(encoding="utf-8-sig") as stream:
        for row in stream:
            yield json.loads(row)


def read(file):
    return json.loads(file.read_text("utf-8-sig"))


def content(x, pretty=True):
    opts = dict(indent=2, sort_keys=True) if pretty else dict(separators=(",", ":"))
    return (json.dumps(x, ensure_ascii=False, **opts) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(test, msg):
    if not test:
        raise ValueError(str(msg))


def source_rows(picks):
    actors, counts, identities = {}, Counter(), {}
    for row in jsonl(P / "catalog/portraits.jsonl"):
        # Identity coverage is stable when an existing picture changes its scene rating.
        if row.get("character_id") and row.get("art_class") == "立绘":
            k = row["character_id"]
            check(row["actor_id"] == k and actors.setdefault(k, row["actor"]) == row["actor"], k)
            counts[k] += 1
    check(set(actors) == set(picks) | {"y0301"} and "y0301" not in picks, "unreviewed identity")
    for q in jsonl(GROUPS):
        k = q["character_id"]
        check(actors[k] == q["character"] and q["character_identity_status"] in
              ("verified_character_alias", "verified_official_character_alias"), k)
        identities[k] = (q["character_aliases"], q["character_evidence"][0]["record"])
    for r in read(ROLES)["roles"]:
        if r["prefixes"] in (["CIT"], ["MIN"], ["PON"]):
            k = r["prefixes"][0].lower()
            identities[k] = ([r["source_role"]], "voice-roles.json #" + str(r["role_index"]))
    matches, silent = {}, []
    requests = {(r["scene"], r["seq"]): k for k, r in picks.items()}
    for src in ("ot", "ota", "otr", "otv", "otp", "np"):
        for scene in jsonl(RES / f"剧本/scene_{src}.jsonl"):
            sid = scene["scene_id"]
            for q in scene["lines"]:
                if q["speaker_jp"] in ("氷室", "インテリ眼鏡") or q["speaker"] in ("眼镜书生", "冰室"):
                    check(not q["voice"] and not q["audio"] and sid == "ota_13_4f", "check Himuro voice")
                    silent.append(q["seq"])
                k = requests.get((sid, q["seq"]))
                if not k:
                    continue
                expected = picks[k]
                check(k not in matches and q["voice"] == expected["voice"] and
                      q["speaker_jp"] == expected["speaker_jp"] and q["kind"] == "dialogue" and
                      len(q["audio"]) == 1 and q["audio"][0].startswith(src + "/voice/"), k)
                aliases, note = identities[k]
                check(q["speaker"] in aliases or q["speaker_jp"] in aliases, k)
                matches[k] = (src, q, note)
    check(set(matches) == set(picks) and len(silent) == 32, "speaker coverage changed")
    return actors, counts, matches, silent


def get_assets(matches):
    assets = {}
    for src in {m[0] for m in matches.values()} - {"otr"}:
        rows = read(LIB / src / "_清单.json")
        if isinstance(rows, dict):
            rows = rows["entries"]
        for row in rows:
            if row["out_relpath"].startswith("voice/") and row["kind"] in ("audio", "voice"):
                assets[src + "/" + row["out_relpath"]] = row
    physical = {r["name"]: r for r in jsonl(RAW / "manifest-OTR.jsonl") if r["kind"] == "audio"}
    for k, (src, q, _) in matches.items():
        voice = q["voice"].lower()
        key = q["audio"][0]
        if src == "otr":
            r = physical[voice + ".ogg"]
            path = RAW / r["path"]
            check(r["asset_key"] == f"OTR:voice.lpk:{voice}.ogg" and key == f"otr/voice/otr_{voice}.ogg"
                  and sha(path.read_bytes()) == r["original_sha256"] == r["sha256"], key)
            archive = r["asset_key"]
        else:
            r = assets[key]
            path = LIB / key
            archive = r["archive"] + "/" + r["orig_name"]
            check(path.stat().st_size == r["out_bytes"] and
                  (r["orig_name"].lower() == voice + ".ogg" or
                   (src == "otv" and r["orig_name"].startswith(voice + "_misaki_"))), key)
        yield k, path, archive


def measure(path):
    payload = path.read_bytes()
    pos = payload.index(b"vorbis")
    rate = int.from_bytes(payload[pos + 11:pos + 15], "little")
    eos = payload.rindex(b"OggS")
    frames = int.from_bytes(payload[eos + 6:eos + 14], "little")
    check(payload[:4] == b"OggS" and payload[pos + 10] == 1 and payload[eos + 5] & 4
          and rate in (22050, 44100), path)
    raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
                                   "-f", "f32le", "pipe:1"])
    x = np.frombuffer(raw, "<f4").astype(float)
    check(len(x) == frames and np.isfinite(x).all(), path)
    if rate != 44100:
        raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
                                       "-ar", "44100", "-f", "f32le", "pipe:1"])
    converted = np.frombuffer(raw, "<f4").astype(float)
    check(abs(len(converted) - frames * 44100 / rate) <= 1, path)
    return payload, rate, x, converted


def build(picks):
    names, counts, matches, silent = source_rows(picks)
    files, index, evidence = {}, {}, {}
    for k, path, archive in get_assets(matches):
        src, q, basis = matches[k]
        payload, rate, x, samples = measure(path)
        peak = float(np.max(np.abs(x)))
        gain = 1.
        duration = len(x) / rate
        audio_path = f"motion/voices/{k}.ogg"
        audio = payload
        levels = APERTURE(np.rint(samples * 32768)).tolist()
        if k == "asu" and q["voice"] == "ASU1159":
            audio_path = "actor/voice/asuka.wav"
            audio = (ASU / "asuka.wav").read_bytes()
            with wave.open(BytesIO(audio), "rb") as wav:
                pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
                check(wav.getparams()[:4] == (1, 2, 44100, 551250), k)
            check(np.array_equal(pcm, np.pad(np.rint(x * 32768), (32634, 88453))), k)
            levels = ast.literal_eval((ASU / "asuka_curve.gd").read_text("utf-8").split("VALUES := ")[1])
            check(levels == APERTURE(pcm).tolist(), k)
            duration = 12.5
        elif peak > 1:
            # Preserve the entire take. Lower a full-scale overrun once, before converting to s16.
            check(rate == 44100, k)
            gain = .98 / peak
            pcm = np.rint(x * gain * 32768).astype("<i2")
            data = BytesIO()
            with wave.open(data, "wb") as wav:
                wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                wav.writeframes(pcm.tobytes())
            audio_path = f"motion/voices/{k}.wav"
            audio, levels = data.getvalue(), APERTURE(pcm).tolist()
        if audio_path.startswith("motion/"):
            files[Path(audio_path).name] = audio
        check(levels[0] == levels[-1] == 0 and .4 < max(levels) <= 1 and min(levels) == 0 and
              abs(len(levels) - 1 - duration * 100) < 1.01, k)
        series = content(levels, pretty=False)
        files[k + ".json"] = series
        index[k] = dict(audio="res://" + audio_path, curve=f"res://motion/voices/{k}.json",
                        voice_id=q["voice"], duration=duration, hz=100)
        evidence[k] = dict(actor=names[k], source_cards=counts[k], identity_record=basis, source=src,
                           **picks[k], speaker=q["speaker"], original_request=q["audio"][0],
                           archive=archive, file=path.relative_to(ROOT).as_posix(), original_sha256=sha(payload),
                           rate=rate, frames=len(x), peak=round(peak, 8), gain=round(gain, 8),
                           runtime_sha256=sha(audio), curve_sha256=sha(series), curve_points=len(levels),
                           active_points=sum(v > 0 for v in levels), peak_time=levels.index(max(levels)) / 100)
    files["index.json"] = content(index)
    evidence["y0301"] = dict(actor=names["y0301"], source_cards=counts["y0301"], mode="silent",
                             scene="ota_13_4f", seq=silent, reason="两种名框在六源剧情中均无语音请求")
    return files, content(evidence)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selection", type=Path, default=HERE / "selection.json")
    ap.add_argument("--out", type=Path, help="fresh directory; omit to verify")
    args = ap.parse_args()
    files, evidence = build(read(args.selection))
    dest = args.out or P
    runtime = dest / "project/motion/voices"
    if args.out:
        dest.mkdir(exist_ok=False, parents=True)
        runtime.mkdir(parents=True)
        (dest / "voices").mkdir()
        for name, payload in files.items():
            (runtime / name).write_bytes(payload)
        (dest / "voices/provenance.json").write_bytes(evidence)
    check((dest / "voices/provenance.json").read_bytes() == evidence, "provenance")
    for name, payload in files.items():
        check((runtime / name).read_bytes() == payload, name)
    actual = {p.name for p in runtime.iterdir() if p.suffix in (".wav", ".ogg", ".json")}
    check(set(files) == actual, actual ^ set(files))
    rows = json.loads(evidence)
    active = Counter(r["character_id"] for r in jsonl(P / "catalog/portraits.jsonl") if r["eligible"])
    check(set(active) <= set(rows), "unmapped candidate identity")
    print(json.dumps(dict(voiced=sum("voice" in r for r in rows.values()), identities=len(rows),
                          source_voice_matches=sum(r["source_cards"] for r in rows.values() if "voice" in r),
                          source_cards=sum(r["source_cards"] for r in rows.values()),
                          candidate_cards=sum(active.values()), candidate_actors=len(active),
                          candidate_voice_matches=sum(active[k] for k,r in rows.items() if "voice" in r),
                          candidate_silent={k:active[k] for k,r in rows.items() if "voice" not in r},
                          source_counts=Counter(r["source"] for r in rows.values() if "voice" in r),
                          files=len(files), bytes=sum(map(len, files.values())),
                          runtime_index_sha256=sha(files["index.json"]), provenance_sha256=sha(evidence)), indent=2))


if __name__ == "__main__":
    main()
