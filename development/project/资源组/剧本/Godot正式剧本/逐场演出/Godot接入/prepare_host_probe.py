"""Create a small isolated host candidate and diff against the supplied Godot source."""

import argparse
from difflib import unified_diff
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

from build_ot_audio import HERE


def substitute(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Host probe input has changed around {old!r}")
    return text.replace(old, new)


def session_patch(text):
    text = substitute(text, '"presentation-audio-chapter01.json"]',
                      '"presentation-audio-chapter01.json", "presentation-original-bgm-ot.json", "presentation-original-bgm-ota.json"]')
    text = substitute(text, '\tvar new_ids := {}', '\tvar new_ids := {}\n\tvar native_anchors := {}')
    text = substitute(text, '\t\tsignature += input["sha256"]', '''\t\tsignature += input["sha256"]
\t\tvar anchors: Variant = patch.get("anchor_positions", {})
\t\tif not anchors is Dictionary or (not anchors.is_empty() and scene["source"] != "OTA"):
\t\t\treturn _invalid_scene(key, "附加正文坐标的来源或类型不符")
\t\tfor id: Variant in anchors:
\t\t\tif not ids.has(id) or ids[id].get("kind") != "line" or not _nonnegative_integer(anchors[id]) or native_anchors.has(id):
\t\t\t\treturn _invalid_scene(key, "附加原正文坐标缺少唯一引用 " + str(id))
\t\t\tnative_anchors[id] = anchors[id]''')
    text = substitute(text, "not _valid_action(action):", "not _valid_action(action, scene):")
    text = substitute(text, '_upcoming_source_offsets(scene["steps"])', '_upcoming_source_offsets(scene["steps"], native_anchors)')
    text = substitute(text, '\t\tif step.get("kind") == "line" and _step_source_offset(step) >= 0:\n\t\t\tprevious_line = _step_source_offset(step)',
                      '\t\tif step.get("kind") == "line" and _step_source_offset(step, native_anchors) >= 0:\n\t\t\tprevious_line = _step_source_offset(step, native_anchors)')
    text = substitute(text, "func _valid_action(action: Dictionary) -> bool:",
                      "func _valid_action(action: Dictionary, scene: Dictionary = {}) -> bool:")
    text = substitute(text, '\tvar site: Dictionary = origin["site"]\n\treturn site.get("coordinate") == "SOB_CODE" and _nonnegative_integer(site.get("offset")) \\\n\t\tand _nonnegative_integer(site.get("order", 0))',
                      '''\tvar site: Dictionary = origin["site"]
\tvar bound := _nonnegative_integer(site.get("offset")) and _nonnegative_integer(site.get("order", 0))
\tif site.get("coordinate") == "SOB_CODE":
\t\treturn bound and scene.get("source", "OT") == "OT"
\treturn (bound and scene.get("source") == "OTA" and origin.get("system") == "OTA"
\t\tand origin.get("locator") == scene.get("scene") and site.get("coordinate") == "TOB_FILE"
\t\tand site.get("opcode") == 115 and gate == null and action["command"] == "audio.ota_source_bgm")''')
    text = substitute(text, "func _upcoming_source_offsets(steps: Array) -> PackedInt32Array:",
                      "func _upcoming_source_offsets(steps: Array, anchors: Dictionary) -> PackedInt32Array:")
    text = substitute(text, "var offset := _step_source_offset(step)", "var offset := _step_source_offset(step, anchors)")
    return substitute(text, "func _step_source_offset(step: Dictionary) -> int:",
                      '''func _step_source_offset(step: Dictionary, anchors: Dictionary = {}) -> int:
\tif anchors.has(step["id"]):
\t\treturn int(anchors[step["id"]])''')


def presentation_patch(text):
    original = 'const AudioOT = preload("res://formal/presentation_audio_ot.gd")'
    text = substitute(text, original, original + '\nconst AudioOTA = preload("res://formal/ota_source_bgm.gd")')
    return substitute(text, '\t\t"audio.ot_source_bgm":\n\t\t\treturn await AudioOT.run(self, location, action)',
                      '\t\t"audio.ot_source_bgm":\n\t\t\treturn await AudioOT.run(self, location, action)\n'
                      '\t\t"audio.ota_source_bgm":\n\t\t\treturn AudioOTA.run(self, location, action)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("ot_media", type=Path)
    parser.add_argument("ota_media", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    dest = args.output
    if dest.exists():
        parser.error("select a fresh temporary path")
    dest.mkdir(parents=True)
    formal = dest / "formal"
    formal.mkdir()
    for source in (args.host / "formal").glob("*.gd"):
        shutil.copyfile(source, formal / source.name)
    changes = []
    for leaf, patch in [("presentation.gd", presentation_patch), ("session_cues.gd", session_patch)]:
        target = formal / leaf
        old = target.read_text(encoding="utf-8-sig")
        new = patch(old)
        changes.extend(unified_diff(old.splitlines(True), new.splitlines(True), fromfile="a/formal/" + leaf,
                                    tofile="b/formal/" + leaf))
        target.write_text(new, encoding="utf-8", newline="\n")
    dest.joinpath("host-loader-and-dispatch.patch").write_text("".join(changes), encoding="utf-8", newline="\n")
    shutil.copyfile(HERE / "ota_source_bgm.gd", formal / "ota_source_bgm.gd")
    shutil.copyfile(HERE / "verify_audio_host.gd", dest / "verify_audio_host.gd")
    shutil.copyfile(HERE / "verify_cue_loader.gd", dest / "verify_cue_loader.gd")
    shutil.copyfile(formal / "session_cues.gd", dest / "session_cues.gd")
    (dest / "project.godot").write_text('[application]\nconfig/name="Source cue host probe"\n', encoding="utf-8")
    data = dest / "data"
    data.mkdir()
    for leaf in ("presentation-media-index.json", "presentation-audio-chapter01.json", "presentation-visual-chapter01.json"):
        shutil.copyfile(args.base / leaf, data / leaf)
    shutil.copyfile(HERE / "r03/presentation-original-bgm-ot.json", data / "presentation-original-bgm-ot.json")
    shutil.copyfile(HERE / "ota-r02/presentation-original-bgm-ota.json", data / "presentation-original-bgm-ota.json")
    for directory in (args.ot_media, args.ota_media):
        rows = json.loads((directory / "receipt.json").read_bytes())
        for row in rows.values():
            relative = row["path"]
            source = (args.base if row["operation"] == "base" else directory) / relative
            target = data / relative
            if target.is_file():
                if sha256(target.read_bytes()).hexdigest() != row["sha256"]:
                    raise ValueError(f"Conflicting original media file {relative}")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(source, target)


if __name__ == "__main__":
    main()
