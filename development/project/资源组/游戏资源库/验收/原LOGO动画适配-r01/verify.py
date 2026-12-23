"""Verify the neutral adapter against r05 bytes, the original OTA receipt and original OT x86."""

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import file_digest
import json
from pathlib import Path
import sys

from lag_animation import Use, Player, digest, open_clip, read_elg

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
LIB = HERE.parents[1] / "五源定稿候选"
VERSION = LIB / "r05"
R05_SHA = "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"
TOOL = ROOT / "工具/lucifen/Lucifen-Tools"
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
VISUAL = EVIDENCE.parent / "five-source-used-assets-20261122/OTA/work/visual"
OTA_CLOCK = EVIDENCE / "ota-3236-original-startup/logo-evidence.json"
OTA_SCRIPT = EVIDENCE / "ota-3236-original-startup/evidence.json"
OTA_REVIEW = EVIDENCE / "ota-reviews-3210/3236-original-r01/independent.json"
CALLS = (
    Use("OT", "logo.sob", 648, 2646, "OT:SYS.LPK/logo.lag"),
    Use("OT", "main.sob", 484, 2668, "OT:SYS.LPK/logo.lag"),
    Use("OTA", "logo", "sob:964", 83804, "ota:sys.lpk:logo.lag"),
)


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def pin(path):
    if path.is_relative_to(ROOT):
        key = path.relative_to(ROOT)
    else:
        key = path
    return {"path": key.as_posix(), "sha256": sha(path)}


def stage_sample(clip, frame):
    from PIL import Image

    texture = clip.read_image(frame, read_elg)
    with Image.frombytes("RGBA", texture.size, texture.rgba) as member:
        with Image.new("RGBA", (800, 600)) as plane:
            plane.paste(member, frame.position)
            return {"ordinal": frame.ordinal, "time_ms": frame.start_ms,
                    "image_index": frame.image_index, "position": list(frame.position),
                    "original_member_rgba_sha256": digest(texture.rgba),
                    "isolated_stage_plane_rgba_sha256": digest(plane.tobytes()),
                    "isolated_stage_alpha_bbox": plane.getchannel("A").getbbox()}


def trace(clip, samples):
    player = Player(clip)
    details = [[None, player.initial.image_index, *player.initial.position]]
    states = []
    for now in samples:
        update = player.update(now)
        issued = []
        if update.frame:
            frame = update.frame
            issued = [[now, frame.image_index, *frame.position]]
            details.extend(issued)
        states.append({"time": now, "issued": issued, "result": int(update.phase == "complete")})
    return details, states


def payload_check(clip, index):
    sys.path[:0] = [str(TOOL), str(VISUAL), str(LIB)]
    from audit_unbound_sources import elg_animation
    from recipes import visual_elg

    parsed = elg_animation(clip.raw, visual_elg)
    assert json.loads(json.dumps(parsed)) == index, clip.canonical_id
    counts = Counter()

    def decode(elg):
        counts[digest(elg)] += 1
        return read_elg(elg)

    clip.prepare(decode)
    assert sum(counts.values()) == 49
    layers = [stage_sample(clip, frame) for frame in clip.frames]
    assert layers[0]["isolated_stage_alpha_bbox"] == (384, 0, 416, 52), layers[0]
    assert clip.read_image(clip.frames[-1], read_elg).rgba == bytes([255] * 4)
    assert layers[-1]["isolated_stage_alpha_bbox"] == (288, 240, 289, 241)
    assert [f.start_ms for f in clip.frames[0:4]] == [0, 33, 66, 99]
    assert len({f.image_index for f in clip.frames[0:4]}) == 1
    assert len({f.position for f in clip.frames[0:4]}) == 4
    return {"container_canvas": clip.container_canvas, "duration_ms": clip.duration_ms,
            "original_terminal_record": clip.original_terminal, "time_rows": len(clip.frames),
            "decoded_embedded_images": len(counts), "durations_ms": Counter(f.duration_ms for f in clip.frames),
            "last_member_source_rgb24_expanded_pixel": [255, 255, 255, 255],
            "first_mid_tail_samples": [layers[i] for i in (0, 1, 30, 52, 59, 60)]}


def expect_rejected(action, error):
    try:
        action()
    except error:
        return
    raise AssertionError("Accepted a non-admitted original identity or entry")


def verify():
    from native_evidence import AUDIO, VECTOR, ot_clock, ot_entry, se23

    assert sha(VERSION / "catalog.sqlite3") == R05_SHA
    evidence_file = VERSION / "unbound-source-evidence.json"
    evidence = json.loads(evidence_file.read_bytes())
    ot, parent, ota = [open_clip(VERSION, call) for call in CALLS]
    assert ot.canonical_id == parent.canonical_id and ot.canonical_id != ota.canonical_id
    expect_rejected(lambda: Player(parent), ValueError)
    for bad in (
        Use("OT", "logo.sob", 649, 2646, CALLS[0].asset_key),
        Use("OTA", "logo", "sob:964", 2646, CALLS[2].asset_key),
        Use("OTA", "logo", 964, 83804, CALLS[2].asset_key),
        Use("OT", "other.sob", 648, 2646, CALLS[0].asset_key),
        Use("OT", "logo.sob", 648, 2646, CALLS[2].asset_key),
    ):
        expect_rejected(lambda: open_clip(VERSION, bad), LookupError)
    payload = [payload_check(clip, idx) for clip, idx in zip((ot, ota), evidence["animations"], strict=True)]
    assert all(t.position == a.position and t.image_index == a.image_index for t, a in zip(ot.frames, ota.frames, strict=True))
    assert all(t["rgba8_sha256"] == a["rgba8_sha256"] and t["size"] == a["size"]
               for t, a in zip(ot.images, ota.images, strict=True))
    assert ot.original_terminal != ota.original_terminal
    assert all(t.duration_ms == a.duration_ms for t, a in zip(ot.frames, ota.frames, strict=True) if t.ordinal != 52)
    assert (ot.frames[52].duration_ms, ota.frames[52].duration_ms) == (3000, 1800)
    ot_oracle = ot_clock(ot)
    for source_samples in (ot_oracle["dense_samples"], ot_oracle["sparse_samples"]):
        _, actual = trace(ot, [r["time"] for r in source_samples])
        expected = [{"time": r["time"], "issued": r["issued"], "result": r["return"]} for r in source_samples]
        assert actual == expected

    ota_oracle = json.loads(OTA_CLOCK.read_bytes())
    ota_independent = json.loads(OTA_REVIEW.read_bytes())["sparse_logolag_clock"]
    assert ota_oracle["asset"]["sha256"] == digest(ota.raw)
    dense, phases = trace(ota, [*ota.starts, ota.duration_ms, ota.duration_ms + 1])
    assert digest(json.dumps(dense).encode()) == ota_oracle["native_scheduler"]["request_sequence_sha256"]
    assert [r["result"] for r in phases[-2:]] == [0, 1]
    sparse, phases = trace(ota, [r["time"] for r in ota_independent["samples"]])
    assert len(sparse) == ota_independent["issued_total"] and phases == ota_independent["samples"]
    for clip in (ot, ota):
        player = Player(clip)
        assert player.update(10).frame is None
        assert player.update(43).frame == clip.frames[1]
        assert player.cancel().phase == player.update(9999).phase == "cancelled"
        player = Player(clip)
        player.update(0xFFFFFFF0)
        assert player.update(0x11).frame == clip.frames[1]
        player = Player(clip)
        player.update(0)
        last = player.update(clip.duration_ms)
        assert last.phase == "terminal" and last.frame == clip.frames[-1]
        assert player.update(clip.duration_ms + 1).phase == "complete"
    source_se = evidence["original_uses"]
    assert len([x for x in source_se if x["use_id"] == 53462]) == 1
    return {
        "schema": "wingless-r05-native-logo-adapter-verification/1",
        "r05_catalog_sha256": R05_SHA,
        "evidence_inputs": [pin(x) for x in (
            evidence_file, TOOL / "elg2png.py", OTA_CLOCK, OTA_SCRIPT, OTA_REVIEW, VECTOR,
            AUDIO / "probe_audio_source.py", LIB / "audit_unbound_sources.py", VISUAL / "recipes.py")],
        "calls": [{"original_call": asdict(call), "canonical_id": clip.canonical_id,
                   "load_in_effect_child": clip.load_in_effect_child}
                  for call, clip in zip(CALLS, (ot, parent, ota), strict=True)],
        "payloads": payload,
        "joint_comparison": {"cross_version_equal_member_rgba": 49, "cross_version_equal_frame_image_and_position": 61,
                             "duration_difference_ordinal_zero_based": 52, "sentinel_payload_fields_differ": True},
        "ot_clock_native": ot_oracle, "ot_script_load_entry": ot_entry(), "ot_se23_exact_slot": se23(),
        "ota_clock_check": {"direct_due_trace_sha256": digest(json.dumps(dense).encode()),
                            "independently_reviewed_sparse_trace_matches": True,
                            "next_poll_completes": True},
        "missing_or_parent_call_rejected": True,
        "outputs": {"media_files": 0, "rendered_layer_files": 0},
        "evidence_boundary": "Original x86 bounded tasks and source VM slices, and offline embedded RGBA. "
                             "No actual original application window, speaker or target program run.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    arg = parser.parse_args()
    data = verify()
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    receipt = HERE / "验收回执.json"
    if arg.write:
        with receipt.open("xb") as stream:
            stream.write(raw)
    else:
        assert receipt.read_bytes() == raw
    print(digest(raw), "98 ELG members, 122 timed positions, OT native clock/entry/SE23, OTA native receipts")


if __name__ == "__main__":
    main()

