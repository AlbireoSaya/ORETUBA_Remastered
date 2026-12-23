"""Exercise build16's unchanged Godot data readers with headless audio and display."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from compile_chapter import (AUDIO, HERE, LIBRARY, MEDIA_INDEX, PROGRAM, R07, ROOT, STAGED,
                             VISUAL, VISUAL_MEDIA, file_digest, read_json, require)


GODOT = ROOT / "工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe"


def link_into(path, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    os.link(path, target)


def verify(data, receipt):
    version = read_json(data / "version.json")
    for pin in version["pins"].values():
        require(file_digest(ROOT / pin["file"]) == pin["sha256"], f"Input mismatch: {pin['file']}")
    for relative, sha256 in version["outputs"].items():
        require(file_digest(data / relative) == sha256, f"Generated data mismatch: {relative}")

    expected_scene = "s01_01a.sob"
    index = read_json(data / MEDIA_INDEX)
    media_relative = next(row["file"] for row in index["scenes"]
                          if (row["source"], row["scene"]) == ("OT", expected_scene))
    contract = read_json(data / "chapter-contract.json")
    require(contract["blocking_host_contracts"] is True, "Candidate requires program work")
    # The command reads normal relative paths. The temporary fixture binds only the
    # formal data consumed here and uses hard links to the exact r04 entities.
    with TemporaryDirectory(prefix=".read-only-consumer-", dir=HERE) as tmp:
        fixture = Path(tmp)
        (fixture / "project.godot").write_text('config_version=5\n[application]\nconfig/name="OT read-only data check"\n',
                                             encoding="utf-8")
        for relative in ("vendor/execution_store.gd", "session_cues.gd", "presentation_catalog.gd", "chapter_av_restore.gd"):
            shutil.copyfile(PROGRAM / relative, fixture / Path(relative).name)
        shutil.copyfile(HERE / "consume_chapter.gd", fixture / "consume_chapter.gd")
        formal = fixture / "formal_data"
        for relative in (VISUAL, AUDIO, VISUAL_MEDIA, MEDIA_INDEX, media_relative, "chapter-contract.json"):
            link_into(data / relative, formal / relative)
        link_into(R07 / "manifest.json", formal / "执行稿/r07/manifest.json")
        for row in read_json(R07 / "manifest.json")["scenes"]:
            if row["source"] == "OT" and row["scene"] == expected_scene:
                link_into(R07 / row["file"], formal / "执行稿/r07" / row["file"])
        for binding in contract["assets"].values():
            if binding["site"] == 368:
                continue  # Conditional original ScSkip is not part of this Godot read.
            for object_id in binding["parts"].values():
                entity = contract["objects"][object_id]
                relative = Path(entity["runtime_path"].removeprefix("res://"))
                link_into(LIBRARY / entity["r04_path"], formal / relative)

        tmp_receipt = fixture / "receipt.json"
        completed = subprocess.run(
            [str(GODOT), "--headless", "--audio-driver", "Dummy", "--path", str(fixture),
             "--script", "res://consume_chapter.gd", "--", str(R07 / "manifest.json"),
             str(STAGED / "text"), str(formal), str(tmp_receipt)],
            cwd=fixture, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=50,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        print(completed.stdout, end="")
        require(completed.returncode == 0 and not completed.stderr and tmp_receipt.is_file(),
                completed.stderr or f"Godot reader exited {completed.returncode} without receipt")
        result = read_json(tmp_receipt)
        require(len(result["lines"]) == 52 and sum("voice_use_id" in r for r in result["lines"]) == 50,
                "Godot reader receipt lacks chapter lines")
        with receipt.open("xb") as stream:
            stream.write(tmp_receipt.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    output = args.receipt.resolve()
    require(output.is_relative_to(HERE) and not output.exists(), "New receipt must be inside this work package")
    verify(args.data.resolve(), output)


if __name__ == "__main__":
    main()
