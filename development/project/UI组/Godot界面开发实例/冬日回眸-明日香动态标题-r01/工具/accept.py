"""Asuka Motion r01. Verify the pinned runs against the exported source and media."""
import json
import shutil
import statistics
import subprocess
import sys

from private import TEMP, STUDY, PACKAGE, ROOT, source, digest, check, write

EVIDENCE = STUDY / "证据"
RUNS = EVIDENCE / "运行"
RUNS.mkdir(exist_ok=True)
SAMPLES = ("gallery02", "perf02", "play03", "panel03", "export01", "package01", "package02", "film01")


def read(path):
    return json.loads(path.read_bytes())


def verify():
    check(sys.flags.optimize == 0, "Acceptance requires normal Python assertions")
    manifest = EVIDENCE / "冻结清单.sha256"
    frozen = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in manifest.read_text("utf-8").splitlines()}
    files = {"project/" + k: v for k, v in source().items()}
    files.update({"Windows/" + f.name: digest(f) for f in PACKAGE.iterdir()})
    assert files == frozen
    report = {"task": "ASU-MOTION-01", "freeze": digest(manifest), "frozen_files": len(files),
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
    controls = evidence["play03"]["records"]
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
    assert digest(TEMP / "play03/paused.png") == digest(TEMP / "play03/still.png")
    assert digest(TEMP / "play03/bare-original.png") == digest(TEMP / "basis02/summer.png")
    assert digest(TEMP / "play03/winter-compare.png") == digest(TEMP / "basis02/asuka.png")
    for name in ["summer.png", "asuka.png"]:
        assert read(TEMP / "basis02/launch.json")["before"]["art/" + name] == frozen["project/art/" + name]
    checks["keyboard_and_menu"] = ["1", "2", "Tab", "F1", "F2", "F3", "F4", "H", ".", "Esc", "Enter",
                                   "Down", "items 1..5 notices", "item 6 settings", "cancel exit"]
    checks["reference_matches_direct_render"] = ["summer", "winter"]
    checks["paused_pixels_same_after_32_draws"] = True
    panel = evidence["panel03"]["records"]
    assert panel["slider"]["amounts"]["blink"] == 1.6 and panel["toggle"]["amounts"]["blink"] == 0
    assert panel["blink"]["blink"] == 1 and panel["gust"]["wind"] > .85
    assert panel["reset"]["amounts"]["blink"] == 1 and not panel["reset"]["paused"]
    assert panel["back-to-summer"]["summer"] and not panel["winter-panel"]["summer"]
    checks["panel"] = ["season buttons", "slider", "toggle", "blink", "gust", "reset"]
    for season, expected in [("summer", {"summer", "summer_pose", "summer_air", "menu"}),
                             ("winter", {"hair", "face", "pose", "air", "menu"})]:
        frame = evidence["gallery02"]["records"][season + "-title"]
        assert set(frame["ready_modules"]) == expected and frame["overlay"]
        sample = evidence["perf02"]["details"][season]
        times = sample["frame_us"]
        assert len(times) == 540 and sum(times) == sample["elapsed_us"]
        assert evidence["perf02"]["records"][season + "0"]["summer"] == (season == "summer")
        report["performance"][season] = {
            "warmup_frames": 90, "consecutive_draws": len(times),
            "fps": round(sample["fps"], 3), "p50_ms": round(statistics.median(times) / 1000, 3),
            "p95_ms": round(statistics.quantiles(times, n=100, method="inclusive")[94] / 1000, 3),
            "max_ms": max(times) / 1000, "draw_calls_last": sample["draw_calls"]}
    checks["modules_ready"] = True
    cmd = read(TEMP / "package01/result.json")["events"]
    sizes = [row["window"]["client"] for row in cmd if row["action"] == "mark"]
    assert sizes == [[1080,810],[1920,1082],[1080,810]]
    assert [row["action"] for row in cmd[-2:]] == ["key=0x26", "key=0x0d"]
    checks["window_fullscreen_window"] = sizes
    checks["exit_via_menu"] = True
    packets = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v",
        "-show_entries", "packet=pts,data_hash", "-show_data_hash", "sha256", "-of", "json",
        str(TEMP / "package02/native.avi")]))["packets"]
    hashes = {p["pts"]: p["data_hash"].split(":")[-1] for p in packets}
    stills = sorted((EVIDENCE / "Windows").glob("*.jpg"))
    assert len(stills) == 11
    for p in stills:
        assert hashes[int(p.stem.split("-")[-1])] == digest(p), p.name
    assert digest(stills[3]) == digest(stills[4])
    checks["export_native_movie_frames"] = [p.name for p in stills]
    checks["export_paused_identical"] = [135,152]
    movie = EVIDENCE / "双景动态预览.mp4"
    media = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=width,height,codec_name,r_frame_rate,nb_read_frames,duration", "-of", "json", str(movie)]))["streams"]
    assert len(media) == 1
    assert media[0] == dict(width=1440, height=1080, codec_name="h264", r_frame_rate="30/1",
                            nb_read_frames="720", duration="24.000000")
    timeline = list(sorted(evidence["film01"]["records"].items(), key=lambda pair: int(pair[0])))
    assert len(timeline) == 720
    assert all(abs(p["dt"] - 1.0/30) < 1e-6 and not p["panel"] for i, p in timeline)
    assert any(p["summer"] and p["joy"] == 1 and not p["title"] for i,p in timeline)
    assert any(not p["summer"] and p["exhale"] > .95 and not p["title"] for i,p in timeline)
    assert any(p["focus"] == 1 and p["title"] for i,p in timeline)
    checks["movie_summer_joy_winter_breath_continue"] = True
    report["preview"] = dict(media[0], sha256=digest(movie), bytes=movie.stat().st_size)
    for name, src in [("夏日风信", "summer-title"), ("冬日回眸", "winter-title"),
                      ("夏日笑颜", "summer-joy"), ("冬日呼气", "winter-breath")]:
        assert digest(EVIDENCE / (name + ".png")) == digest(TEMP / "gallery02" / (src + ".png"))
    write(EVIDENCE / "验收摘要.json", report)
    print("Passed", report["freeze"], report["package_bytes"], report["performance"])


if __name__ == "__main__":
    verify()
