"""Asuka Motion r02. Verify the pinned runs against the exported source and media."""
import json
import shutil
import statistics
import subprocess
import sys

from private import TEMP, STUDY, EVIDENCE_ROOT, PACKAGE, ROOT, source, digest, check, write

EVIDENCE = EVIDENCE_ROOT / "证据"
RUNS = EVIDENCE / "运行"
RUNS.mkdir(exist_ok=True)
SAMPLES = ("gallery02", "hover02", "greeting02", "perf02", "play02", "blink03", "deploy02", "stable01", "stable02", "replay02")


def read(path):
    return json.loads(path.read_bytes())


def verify():
    check(sys.flags.optimize == 0, "Acceptance requires normal Python assertions")
    manifest = EVIDENCE / "冻结清单.sha256"
    frozen = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in manifest.read_text("utf-8").splitlines()}
    files = {"project/" + k: v for k, v in source().items()}
    files.update({"Windows/" + f.name: digest(f) for f in PACKAGE.iterdir()})
    assert files == frozen
    report = {"task": "ASU-MOTION-02", "freeze": digest(manifest), "frozen_files": len(files),
              "manifest_root": "../../" + STUDY.name, "only_player": "Windows/AsukaMotion.exe",
              "platform": "Windows 11 x64 22621 / Godot 4.7.2 / AMD Radeon RX 5600 XT / OpenGL 3.3",
              "package_bytes": sum(f.stat().st_size for f in PACKAGE.iterdir()),
              "runs": {}, "checks": {}, "performance": {}}
    evidence = {}
    for label in SAMPLES:
        run = TEMP / label
        first = read(run / "launch.json")
        last = read(run / "result.json")
        assert first["before"] == source() == last["after"] and not last["errors"]
        execution = last["terminal"]
        assert execution["desktop_mode"] == "private" and execution["desktop_name"].startswith("d77_private_")
        assert all(execution[k] for k in ("desktop_owned", "desktop_closed", "desktop_handle_closed", "cleanup_ok"))
        assert not any(execution[k] for k in ("timed_out", "launch_error", "observer_errors", "errors"))
        assert execution["returncode"] == 0
        for name, sha in last.get("package", {}).items():
            assert frozen["Windows/" + name] == sha
        if first["mode"] == "native":
            assert first["cmd"][0] == str(PACKAGE / "AsukaMotion.exe")
            assert "--script" not in first["cmd"]
        probe = read(run / "probe.json") if (run / "probe.json").exists() else {}
        assert not probe.get("errors")
        if probe:
            data = probe["details"]
            assert data["user_dir"].lower().startswith((run / "roaming").as_posix().lower())
            data["user_dir"] = "<run>/roaming/Wingless/AsukaMotion-r01"
            evidence[label] = probe
        summary = {"mode": first["mode"], "source_matches": True, "returncode": execution["returncode"],
                   "private_desktop_closed": execution["desktop_closed"], "error_count": len(last["errors"]),
                   "samples": last["samples"], "sampled_resources_bytes": last["metrics"]}
        report["runs"][label] = summary
        cmd = [str(s).replace(str(run), "<run>").replace(str(ROOT), "<workspace>") for s in first["cmd"]]
        write(RUNS / (label + ".json"), {"source_manifest": digest(manifest), "cmd": cmd,
              "terminal": execution, "events": last["events"], "runner_sha256": first["runner"],
              "probe_script_sha256": first["probe"], "summary": summary, "probe": probe})
    checks = report["checks"]
    controls = evidence["play02"]["records"]
    for stage, state in {
        "title": {"summer": True, "title": True, "focus": 0},
        "panel": {"panel": True, "menu_enabled": False},
        "dismiss": {"panel": False, "menu_enabled": True},
        "original": {"original": True}, "animated": {"original": False},
        "mesh": {"wire": True}, "clean": {"wire": False},
        "paused": {"paused": True}, "still": {"paused": True}, "hidden": {"title": False},
        "winter-compare": {"summer": False, "original": True, "title": False, "paused": True},
        "winter-bare": {"summer": False, "original": False, "title": False, "paused": True},
        "winter-paused": {"summer": False, "title": True, "paused": True},
        "resumed": {"summer": False, "paused": False}, "summer-resumed": {"summer": True},
        "next": {"focus": 1}, "notice": {"notice": 1}, "dismiss-notice": {"notice": -1},
        "tab-winter": {"summer": False}, "choice5": {"panel": True},
        "confirm-exit": {"notice": 6}, "cancel-exit": {"notice": -1}
    }.items():
        assert all(controls[stage][k] == v for k, v in state.items()), stage
    assert [controls["choice" + str(i)]["notice"] for i in range(5)] == list(range(5))
    assert abs(controls["step"]["t"] - controls["paused"]["t"] - 1.0/60) < 1e-7
    assert digest(TEMP / "play02/paused.png") == digest(TEMP / "play02/still.png")
    assert digest(TEMP / "play02/bare-original.png") == digest(TEMP / "baseline-gallery/summer-original.png")
    assert digest(TEMP / "play02/winter-compare.png") == digest(TEMP / "baseline-gallery/winter-original.png")
    checks["keyboard_and_menu"] = ["1", "2", "Tab", "F1", "F2", "F3", "F4", "H", ".", "Esc", "Enter",
                                   "Down", "items 1..5 notices", "item 6 settings", "cancel exit"]
    checks["reference_matches_direct_render"] = ["summer", "winter"]
    checks["paused_pixels_same_after_32_draws"] = True
    for season, expected in [("summer", {"summer", "summer_pose", "summer_air", "menu"}),
                             ("winter", {"hair", "face", "pose", "air", "menu"})]:
        frame = evidence["gallery02"]["records"][season + "-title"]
        assert set(frame["ready_modules"]) == expected and frame["overlay"]
        sample = evidence["perf02"]["details"][season]
        times = sample["frame_us"]
        assert len(times) == 480 and sum(times) == sample["elapsed_us"]
        assert evidence["perf02"]["records"][season + "0"]["summer"] == (season == "summer")
        report["performance"][season] = {
            "warmup_frames": 90, "consecutive_draws": len(times),
            "fps": round(sample["fps"], 3), "p50_ms": round(statistics.median(times) / 1000, 3),
            "p95_ms": round(statistics.quantiles(times, n=100, method="inclusive")[94] / 1000, 3),
            "max_ms": max(times) / 1000, "draw_calls_last": sample["draw_calls"]}
    checks["modules_ready"] = True
    cmd = read(TEMP / "stable01/result.json")["events"]
    sizes = [row["window"]["client"] for row in cmd if row["action"] == "mark"]
    assert sizes == [[1080,810],[1920,1082],[1080,810]]
    assert [row["action"] for row in cmd[-2:]] == ["key=0x26", "key=0x0d"]
    checks["window_fullscreen_window"] = sizes
    checks["exit_via_menu"] = True
    packets = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v",
        "-show_entries", "packet=pts,data_hash", "-show_data_hash", "sha256", "-of", "json",
        str(TEMP / "stable02/native.avi")]))["packets"]
    hashes = {p["pts"]: p["data_hash"].split(":")[-1] for p in packets}
    stills = sorted((EVIDENCE / "Windows").glob("*.jpg"))
    assert len(stills) == 9
    for p in stills:
        assert hashes[int(p.stem.split("-")[-1])] == digest(p), p.name
    assert digest(stills[1]) == digest(stills[2]) != digest(stills[3])
    checks["export_native_movie_frames"] = [p.name for p in stills]
    checks["export_paused_identical"] = [int(p.stem.split("-")[-1]) for p in stills[1:3]]
    initial = read(TEMP / "baseline.json")
    assert len(initial) == 69 and read(TEMP / "init01/result.json")["source_unchanged"]
    assert {"project/" + k: v for k, v in read(TEMP / "init01/launch.json")["before"].items()} == initial
    changed = [k for k,v in initial.items() if frozen.get(k) != v]
    assert sorted(changed) == ["project/motion.gd", "project/pose/summer_pose.gd"]
    checks["initial_import_changed_files"] = []
    checks["runtime_changes"] = {k: {"r01":initial[k], "r02":frozen[k]} for k in changed}
    checks["unchanged_inputs"] = len(initial)-len(changed)
    for label in ("baseline-gallery", "baseline-film"):
        data = read(TEMP / label / "result.json")
        assert data["source_unchanged"] and data["terminal"]["desktop_closed"] and not data["errors"]
        assert {"project/" + k: v for k, v in data["after"].items()} == initial
    ref = read(TEMP / "baseline-gallery/probe.json")["records"]
    gallery = evidence["gallery02"]["records"]
    winter = {}
    for key in ref:
        if not key.startswith("winter-"):
            continue
        a = digest(TEMP / "baseline-gallery" / (key + ".png"))
        b = digest(TEMP / "gallery02" / (key + ".png"))
        assert a == b and ref[key] == gallery[key], key
        winter[key] = {"t": ref[key]["t"], "r01_sha256":a, "r02_sha256":b, "identical_state": True}
    assert len(winter) == 9
    checks["winter_comparison"] = winter
    blink = evidence["blink03"]["records"]
    assert blink["manual-frozen"]["paused"] and blink["manual-frozen"]["blink"] == 1
    assert abs(blink["single-step"]["t"] - blink["manual-frozen"]["t"] - 1/60) < 1e-7
    assert blink["95"]["blink"] == 0 and blink["100"]["blink"] > .8
    assert max(blink[str(i)]["blink"] for i in range(97,125)) == 1 and blink["125"]["blink"] == 0
    phases = {k: round(v["blink"],5) for k,v in blink.items() if k.startswith("eyelid-")}
    assert len(phases) == 8 and phases["eyelid-0955"] == 1 and phases["eyelid-1220"] == 0
    checks["summer_blink"] = phases
    checks["manual_blink_and_step"] = True
    motion_file = (EVIDENCE / "motion-r022-check.out").read_text("utf8")
    numerics = json.loads(motion_file[motion_file.index("{"):])
    assert not numerics["errors"] and numerics["candidate"] == frozen["project/motion.gd"]
    assert numerics["default"]["diff"]["winter_byte_mismatches"] == numerics["winter_live"]["byte_mismatches"] == 0
    assert all(v["duration_ms"] == 420 for v in numerics["cadence_cases"].values())
    checks["winter_parameter_samples"] = numerics["default"]["samples_per_season"] + numerics["winter_live"]["frames"]
    checks["summer_blink_duration_ms"] = 420
    orig = read(TEMP / "baseline-film/probe.json")["records"]
    cur = evidence["replay02"]["records"]
    assert len(orig) == 720 and len(cur) == 840
    assert cur == read(TEMP / "film01/probe.json")["records"]
    assert evidence["replay02"]["details"]["different_frames"] == []
    before_fix = read(TEMP / "film01/result.json")["after"]
    assert [k for k, v in source().items() if v != before_fix[k]] == ["motion.gd"]
    raw = (EVIDENCE / "interaction-r022.out").read_text("utf8")
    interactions = json.loads(raw[raw.index("{"):])
    assert interactions["from"] == before_fix["motion.gd"] and interactions["to"] == frozen["project/motion.gd"]
    assert not interactions["failures"] and interactions["summer_default"] == {"frames":21600,"mismatches":0}
    assert interactions["sweep"]["new_errors"] == 0
    for key in ("R","B + R","B + B","hover"):
        assert interactions[key]["after_fix"] == [1,1,1]
    assert interactions["B + R"]["joy_peak"] == 1
    greet = evidence["greeting02"]["records"]
    hover = evidence["hover02"]["records"]
    assert all(greet[str(i)]["blink"] == 1 for i in (57,58,189,190,405,406))
    assert all(hover[str(i)]["blink"] == 1 for i in (583,584,585)) and hover["635"]["joy"] > .8
    assert abs(greet["58"]["greeting_at"] - .95) < 1e-7
    assert abs(hover["584"]["greeting_at"] - 584/60) < 1e-7
    checks["summer_overlap"] = {"R": [57,58], "hover": [583,584,585], "B_R_cooldown": [189,190],
                                "B_B": [405,406], "director_sweep": interactions["sweep"]}
    checks["film_replay"] = {"motion_at_capture": interactions["from"], "motion_at_repeat": interactions["to"],
                             "state_and_pre_encode_jpeg_identical": len(cur),
                             "default_numerical_comparison": interactions["summer_default"]}
    for i in range(720):
        old, new = orig[str(i)], cur[str(i)]
        assert old["summer"] and new["summer"] and old["title"] == new["title"]
        assert abs(old["t"]-new["t"]) < 1e-7 and abs(new["dt"]-1/60)<1e-7
    assert any(x["joy"] == 1 and not x["title"] for x in cur.values())
    phases = [i for i in range(100) if cur[str(i)]["blink"] > 1e-5]
    old_phases = [i for i in range(100) if orig[str(i)]["blink"] > 1e-5]
    assert len(phases) > len(old_phases)
    checks["same_phase_frames"] = 720
    checks["opening_blink_60hz"] = {"r01_frames": old_phases, "r02_frames": phases}
    for k in ["breath","neck_breath","hand_breath","lean","reaction"]:
        values = [x[k] for x in cur.values()]
        assert max(values) - min(values) > .2
    report["previews"] = {}
    for name, w, h, n in [("夏日风信-r02.mp4",1440,1080,840),("夏日风信-r01-r02对比.mp4",1920,720,720)]:
        path = EVIDENCE / name
        media = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
            "stream=width,height,codec_name,r_frame_rate,nb_read_frames,duration", "-of", "json", str(path)]))["streams"]
        assert media == [dict(width=w, height=h, codec_name="h264", r_frame_rate="60/1",
                              nb_read_frames=str(n),duration=f"{n/60:.6f}")]
        report["previews"][name] = dict(media[0], sha256=digest(path), bytes=path.stat().st_size)
    assert digest(EVIDENCE / "夏日风信.png") == digest(TEMP / "gallery02/summer-title.png")
    write(EVIDENCE / "验收摘要.json", report)
    print("Passed", report["freeze"], report["package_bytes"], report["performance"])

if __name__ == "__main__":
    verify()
