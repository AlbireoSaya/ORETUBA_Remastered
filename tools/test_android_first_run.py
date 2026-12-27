"""Run the Android launcher in a disposable project without game data or network."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import android_part_install


TOOLS = Path(__file__).resolve().parent
GAME = TOOLS.parent / "game"


def stage_controls(root: Path) -> None:
    # Use the same label and button sizing with the engine's fallback font.
    style = (GAME/"formal/ui/h12.gd").read_text(encoding="utf-8")
    theme = ("extends RefCounted\nstatic var GAME_THEME := Theme.new()\n"
             "static func face_for(_family): return ThemeDB.fallback_font\n"
             "static func hui(): return ThemeDB.fallback_font\n"
             "static var _faces := {}\n")
    for first, after in (("const INK", "static var _faces"), ("static func tracked", "static func svg"),
                         ("static func label", "static func pic")):
        theme += style[style.index(first):style.index(after)]
    (root/"formal/ui/h12.gd").write_text(theme, encoding="utf-8")


def run(godot: str) -> None:
    with tempfile.TemporaryDirectory(prefix="wingless-first-run-") as work:
        root = Path(work)
        env = dict(os.environ, HOME=work, XDG_DATA_HOME=str(root/"data"),
                   XDG_CONFIG_HOME=str(root/"config"), XDG_CACHE_HOME=str(root/"cache"))
        for name in ("ports", "formal/ui", "fast"):
            (root/name).mkdir(parents=True)
        for name in ("ports/start.gd", "formal/data_paths.gd"):
            shutil.copyfile(GAME/name, root/name)
        # Keep the production receipt and file checks, shrinking only their reference sizes.
        installer = android_part_install.patch((GAME/"ports/data_install.gd").read_bytes(),
                                               hashlib.sha256(b"test-content").hexdigest()).decode()
        load = "static func _load_plan() -> Dictionary:"
        installer = installer.replace(load, f"static var plan_reads := 0\n{load}\n\tplan_reads += 1")
        begin = installer.index("const BETA_CHECKS := ")
        end = installer.index("static var _plan_lock", begin)
        paths = ("formal_data/执行稿/r07/manifest.json", "second.txt")
        checks = {name: len(name.encode()) for name in paths}
        (root/"ports/data_install.gd").write_text(
            installer[:begin] + f"const BETA_CHECKS := {checks!r}\n\n" + installer[end:], encoding="utf-8")
        # Mirror the production digest injection, plus malformed values that must be ignored.
        prefix = "unused container prefix before data"
        parts = [hashlib.sha256((prefix + name).encode()).hexdigest() for name in paths]
        parts += ["unrelated", "+" + "a" * 63, 123]
        entry = (TOOLS/"ports/android_first_run.gd").read_text(encoding="utf-8")
        # Control only the free-space reading. Cache, staged files and receipts stay real.
        if entry.count("dir.get_space_left()") != 1:
            raise RuntimeError("Unexpected first-run storage check")
        entry = entry.replace("dir.get_space_left()", "Fetch.space_left(dir)")
        (root/"ports/android_bundle.gd").write_text(
            entry.replace("const COMMITTED_PARTS := []", f"const COMMITTED_PARTS := {parts!r}"), encoding="utf-8")
        # The test script itself supplies Fetch.fetch. There is no HTTP client in this project.
        fixture = (TOOLS/"test_android_first_run.gd").read_text(encoding="utf-8")
        (root/"ports/android_fetch.gd").write_text(
            fixture.replace('const PREFIX := ""', f"const PREFIX := {prefix!r}"), encoding="utf-8")
        (root/"fast/boot.gd").write_text("extends Node\n")
        (root/"formal/title_startup.tscn").write_text('[gd_scene format=3]\n[node name="Title" type="Node"]\n')
        stage_controls(root)
        (root/"project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="FirstRunTest"\nconfig/quit_on_go_back=false\n'
            '[display]\nwindow/size/viewport_width=1280\nwindow/size/viewport_height=960\n'
            'window/stretch/mode="canvas_items"\nwindow/stretch/aspect="keep"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        for case in ("800 480 960", "1200 720 720 fresh", "1280 720 720 back-idle",
                     "800 480 720 back-active", "800 480 960 back-paused", "800 480 960 conflict",
                     "800 480 960 space"):
            result = subprocess.run([godot, "--headless", "--path", root,
                                     "--script", "res://ports/android_fetch.gd", "--", *case.split()],
                                    cwd=root, env={**env, "XDG_DATA_HOME": str(root/case)}, timeout=15,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if result.returncode or "ERROR:" in result.stdout or "PASS " not in result.stdout:
                raise RuntimeError(f"{case} exited {result.returncode}\n{result.stdout}")
            print(case, next(line for line in result.stdout.splitlines() if line.startswith("PASS ")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default="godot")
    run(parser.parse_args().godot)
