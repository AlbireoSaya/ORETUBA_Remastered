"""Build the isolated r10 single-library candidate from fixed r09 and OTV inputs."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys


HERE = Path(__file__).resolve().parent
CANDIDATES = HERE.parent
BASE = CANDIDATES / "统一取件-r09"
OTV = CANDIDATES / "OTV美咲BGM与MIS73取件-r01"
DELTA = OTV / "delta.json"
ROUTE = OTV / "music-route.md"
RECORDS = HERE.parents[5] / "工程记录"
R09_REVIEW = RECORDS / "2026-11-29_对于统一取件-r09的独立审查.md"
OTV_REVIEW = RECORDS / "2026-11-29_对于OTV美咲BGM与MIS73取件r01的独立审查.md"

EXPECTED = {
    "r09_manifest": "2007f54413ab8a4df2e7c8c2fbe41210dfee4ec3dea21d20c9534e9165c83240",
    "r09_catalog": "2d7165d956fe80ac0d401aa97705361d79aba267627645b0a0321e94fed9a0a0",
    "r09_service_catalog": "507b66029bb66038e369823d61b252ba57759f7934b58ce5f6884ba05b0608c0",
    "r09_reader": "e0f9da6a5a01cd14abdbcb2f6666bb94ec9c780a96a4656f0cd46f3cd2b0f1cb",
    "r09_review": "ca53a44ae1dd29977c9d0919e87dfd47d1086f6a120fa8aafc8761aac962c52f",
    "otv_delta": "d674e2e627d9eae6408f13abadff0e98d2dccf70295f9fe7d4c9c4e929d6e192",
    "otv_music_route": "270441dadd4ed1b5c201e061146ddf9a0842ae4c767dc5c493f7fb3e864b421b",
    "otv_review": "bd0cf192206a6d6199759d42820e8ccaf56e691f189cbd579715f4239a33b9ed",
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def load_reader(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def fixed_inputs():
    actual = {
        "r09_manifest": sha(BASE / "manifest.json"),
        "r09_catalog": sha(BASE / "catalog.sqlite3"),
        "r09_service_catalog": sha(BASE / "service-catalog.sqlite3"),
        "r09_reader": sha(BASE / "service_library.py"),
        "r09_review": sha(R09_REVIEW),
        "otv_delta": sha(DELTA),
        "otv_music_route": sha(ROUTE),
        "otv_review": sha(OTV_REVIEW),
    }
    for key, expected in EXPECTED.items():
        check(actual[key] == expected, f"Fixed input changed: {key} {actual[key]}")
    r09_manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf-8"))
    check(r09_manifest["status"] == "candidate_self_tested_pending_independent_review" or
          sha(R09_REVIEW) == EXPECTED["r09_review"], "Unexpected r09 state")
    delta = json.loads(DELTA.read_text(encoding="utf-8"))
    check(delta["counts"] == {
        "route_scenes": 28,
        "admitted_play_calls": 83,
        "admitted_stop_controls": 93,
        "unique_cues": 28,
        "unique_target_track_entities": 28,
        "unique_target_wave_files": 28,
        "mis73_calls": 1,
        "mis73_shared_donor_calls": 2,
        "new_media_bytes_copied": 0,
    }, "OTV delta count contract changed")
    return actual, delta


def link_file(source: Path, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    os.link(source, target)


def patch_reader(source_text: str) -> str:
    init_anchor = '''        self.has_np_face_candidates = self.db.execute(
            "SELECT 1 FROM base.sqlite_master WHERE type='table' AND name='r09_np_face_use'"
        ).fetchone() is not None
        self.db.executescript("""'''
    init_replacement = '''        self.has_np_face_candidates = self.db.execute(
            "SELECT 1 FROM base.sqlite_master WHERE type='table' AND name='r09_np_face_use'"
        ).fetchone() is not None
        delta_path = self.root / "otv-misaki-r01-delta.json"
        if not delta_path.is_file():
            raise FileNotFoundError(delta_path)
        self.otv_delta = json.loads(delta_path.read_text(encoding="utf-8"))
        self.otv_events = {row["binding_key"]: row for row in self.otv_delta["events"]}
        self.otv_image_overrides = self.otv_delta["asset_overrides"]
        self.otv_tracks = self.otv_delta["tracks"]
        self.db.executescript("""'''
    check(source_text.count(init_anchor) == 1, "Cannot identify r09 reader constructor")
    source_text = source_text.replace(init_anchor, init_replacement)

    resolve_anchor = '''        result = {**binding, "parts": self._parts(canonical)}
        if np_selection is not None:
            conditional = self._resolve_np_face_selection(result["binding_key"], result, np_selection)
            if conditional is not None:
                return conditional
        return result'''
    resolve_replacement = '''        result = {**binding, "parts": self._parts(canonical)}
        if np_selection is not None:
            conditional = self._resolve_np_face_selection(result["binding_key"], result, np_selection)
            if conditional is not None:
                result = conditional
        return self._decorate_otv(result)'''
    check(source_text.count(resolve_anchor) == 1, "Cannot identify r09 resolve return path")
    source_text = source_text.replace(resolve_anchor, resolve_replacement)

    metadata_anchor = '''        for base, name in (*baseline, (self.root, "service-catalog.sqlite3")):
            path = base / name
            yield {"relative_path": name, "sha256": sha(path), "bytes": path.stat().st_size, "source_path": path}
'''
    metadata_replacement = '''        for base, name in (*baseline, (self.root, "service-catalog.sqlite3")):
            path = base / name
            yield {"relative_path": name, "sha256": sha(path), "bytes": path.stat().st_size, "source_path": path}
        for name in ("otv-misaki-r01-delta.json", "otv-misaki-r01-music-route.md"):
            path = self.root / name
            yield {"relative_path": name, "sha256": sha(path), "bytes": path.stat().st_size, "source_path": path}
'''
    check(source_text.count(metadata_anchor) == 1, "Cannot identify r09 packaging metadata path")
    source_text = source_text.replace(metadata_anchor, metadata_replacement)

    method_anchor = '''    def _resolve_np_face_selection(self, call_id, original, selection):'''
    methods = '''    def _decorate_otv(self, result):
        key = result.get("binding_key")
        image = self.otv_image_overrides.get(key)
        if image is not None:
            return self._resolve_otv_mis73(result, image)
        event = self.otv_events.get(key)
        if event is None:
            return result
        if key_json(result.get("original_request_and_gate")) != key_json(event["original_request_and_gate"]):
            raise ValueError(f"Pinned OTV original request/gate changed: {key}")
        if event["kind"] == "BgmPlay":
            return self._attach_otv_bgm(result, event)
        if event["kind"] == "BgmStop":
            if result.get("status") != event["status_before_overlay"] or event.get("resource_request") is not False:
                raise ValueError(f"Pinned OTV stop behavior changed: {key}")
            return {**result, "audio_control": event["control"]}
        raise ValueError(f"Unsupported OTV BGM event kind: {event['kind']}")

    def _resolve_otv_mis73(self, original, entry):
        key = original.get("binding_key")
        if (original.get("canonical_id") != entry["original_canonical_id"] or
                original.get("status") != entry["original_status"] or
                key_json(original.get("original_request_and_gate")) != key_json(entry["original_request_and_gate"])):
            raise ValueError(f"Pinned original MIS73 binding changed: {key}")
        donor = self.resolve(entry["donor_call_ids"][0])
        if (donor.get("canonical_id") != entry["target_canonical_id"] or
                donor.get("status") != "selected_hd" or
                any(part["sha256"] != entry["target_file_sha256"] for part in donor["parts"])):
            raise ValueError("Accepted MIS73 shared high-resolution entity changed")
        return {
            **original,
            "original_canonical_id": original["canonical_id"],
            "original_r09_status": original["status"],
            "status": "selected_hd",
            "canonical_id": entry["target_canonical_id"],
            "dispatch_mode": "accepted_small_delta_override",
            "operation": donor["operation"],
            "composition": donor["composition"],
            "parts": donor["parts"],
            "geometry": entry["target_geometry"],
            "asset_override_evidence": {
                "reviewed_geometry_sha256": entry["geometry_evidence_sha256"],
                "donor_call_ids": entry["donor_call_ids"],
                "logical_size_preserved": True,
                "origin_preserved_from_original_call": True,
            },
        }

    def _attach_otv_bgm(self, result, event):
        track = self.otv_tracks[str(event["cue"])]
        alias = self.source_alias("OTV", track["source_asset_key"])
        if alias is None:
            raise LookupError(f"Missing original OTV BGM alias: {track['source_asset_key']}")
        original_asset = json.loads(alias["original_asset_json"])
        original_file = json.loads(alias["original_file_json"])
        raw_loop = {"loop_enabled": original_asset.get("loop_enabled"), "loops": original_asset.get("loops")}
        if key_json(raw_loop) != key_json(track["original_loop_fields"]):
            raise ValueError(f"Pinned original loop metadata changed for cue {event['cue']}")
        if result.get("canonical_id") != track["target_canonical_id"] or result.get("status") != "selected_original":
            raise ValueError(f"Resolved OTV BGM entity changed for cue {event['cue']}")
        target = next((part for part in result.get("parts", []) if part.get("part") == "main"), None)
        if target is None or target["sha256"] != original_file["sha256"]:
            raise ValueError(f"Resolved OTV BGM file changed for cue {event['cue']}")
        if target["relative_path"] != track["target_wave"]["relative_path"]:
            raise ValueError(f"Resolved OTV BGM path changed for cue {event['cue']}")
        return {
            **result,
            "audio_original": {
                "source_asset_key": track["source_asset_key"],
                "source_raw_sha256": alias["raw_sha256"],
                "source_codec": original_asset.get("codec"),
                "sample_rate": original_asset.get("sample_rate"),
                "channels": original_asset.get("channels"),
                "effective_samples": original_asset.get("effective_samples"),
                "loop_enabled": original_asset.get("loop_enabled"),
                "loops": original_asset.get("loops"),
                "loop_interpretation": track["loop_interpretation"],
            },
            "audio_resolved_file": {
                "canonical_id": result["canonical_id"],
                "sha256": target["sha256"],
                "bytes": target["bytes"],
                "relative_path": target["relative_path"],
                "sample_rate": track["target_wave"]["sample_rate"],
                "channels": track["target_wave"]["channels"],
                "frames": track["target_wave"]["frames"],
            },
        }


    def _resolve_np_face_selection(self, call_id, original, selection):'''
    check(source_text.count(method_anchor) == 1, "Cannot identify r09 method insertion point")
    source_text = source_text.replace(method_anchor, methods)
    return source_text


def build(actual_inputs, delta):
    other = [path.name for path in HERE.iterdir() if path.name != "build_r10.py"]
    check(not other, f"r10 directory is not a fresh candidate: {other[:5]}")
    base_reader = load_reader(BASE / "service_library.py", "r09_reader_for_r10_build")
    with base_reader.Library(BASE) as library:
        media_rows = list(library.packaging_files())
        metadata_rows = list(library.packaging_metadata())
    check(len(media_rows) == 39690, f"Unexpected r09 media package count: {len(media_rows)}")
    check(len({row["relative_path"] for row in media_rows}) == len(media_rows), "r09 media paths are not unique")
    check(len(metadata_rows) == 4, f"Unexpected r09 metadata count: {len(metadata_rows)}")

    for row in media_rows:
        relative = Path(row["relative_path"])
        check(not relative.is_absolute() and ".." not in relative.parts, f"Unsafe media path: {relative}")
        source = Path(row["source_path"]).resolve()
        check(BASE.resolve() in source.parents, f"r09 package returned an external media source: {source}")
        check(source.is_file() and source.stat().st_size == row["bytes"], f"Missing r09 media source: {source}")
        link_file(source, HERE / relative)

    metadata_names = [row["relative_path"] for row in metadata_rows]
    check(set(metadata_names) == {"catalog.sqlite3", "unbound-source-evidence.json",
                                  "ota-history-evidence.json", "service-catalog.sqlite3"},
          "Unexpected r09 metadata closure")
    for name in metadata_names:
        source = BASE / name
        check(source.is_file(), f"Missing r09 metadata source: {source}")
        link_file(source, HERE / name)

    shutil.copyfile(DELTA, HERE / "otv-misaki-r01-delta.json")
    shutil.copyfile(ROUTE, HERE / "otv-misaki-r01-music-route.md")
    reader_text = (BASE / "service_library.py").read_text(encoding="utf-8")
    (HERE / "service_library.py").write_text(patch_reader(reader_text), encoding="utf-8", newline="\n")

    r09_review_sha = sha(R09_REVIEW)
    otv_review_sha = sha(OTV_REVIEW)
    check(r09_review_sha == EXPECTED["r09_review"], "r09 independent review hash changed")
    check(otv_review_sha == EXPECTED["otv_review"], "OTV independent review hash changed")
    verification = verify(actual_inputs, delta, media_rows, metadata_rows)
    verification_path = HERE / "verification.json"
    verification_path.write_text(json.dumps(verification, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8", newline="\n")

    readme = '''# 五源定稿素材库统一取件 r10

状态：独立目录候选，离线自测完成，待累计包独立审查。r10 以已审 r09 为数据基线，将已独审的 OTV 美咲 BGM/MIS73 差量并入同一普通 `Library` 查询与打包入口。稳定入口、r09、安装和存档均未改。

## 普通查询

`service_library.py` 是本目录的普通读取入口，直接解析、service key、字段、NP 条件同步脸、素材清单和新增 OTV 事件都由同一个 `Library` 提供。原位 `BgmPlay` 查询返回同一 r09 规范 WAV 实体，并附带原 AWB loop 采样字段；`BgmStop` 返回原位控制语义，不请求媒体。查询门、Task、跨场状态和事件条件保留于调用原字段及 `otv-misaki-r01-delta.json`。MIS73 `index:84831` 共用 `index:84789/#84819` 的唯一高清实体，但取件返回本调用 Task770 的几何、逻辑画布和原点。

`packaging_files()` 仍返回 r09 的 39,690 个唯一媒体路径，每个实际文件都从本目录解析。`packaging_metadata()` 在 r09 原四项外纳入 OTV 差量和完整逐场 BGM 读本。媒体、SQLite 与来源证据在本卷用硬链接复用；只有小型索引、说明和读取器文件新写入，没有复制媒体载荷。读取器遵循 r09 约定，不计入 `packaging_metadata()`。

## 继承与边界

r09 已接入的纯黑白原图、267 个 NP 条件脸、OTV 普通几何与 NP 剑图，以及服务别名、字段、条件历史和旧调用回退均保留；r08 不重做。媒体实体和原别名仍只有一个目录内的规范数据层，没有为 OTV 音轨或 MIS73 添加重复文件。

自测只覆盖本包固定数据、普通离线查询和打包闭包，不是引擎或游戏运行通过。见 `verification.json` 与本包 manifest 的固定摘要；独立审查待路由。
'''
    (HERE / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    manifest = {
        "schema": "five-source-unified-catalog-r10-manifest/1",
        "version": "统一取件-r10",
        "status": "candidate_self_tested_pending_independent_review",
        "base": "统一取件-r09",
        "inputs": actual_inputs,
        "reviews": {
            "r09": {"path": f"工程记录/{R09_REVIEW.name}", "sha256": EXPECTED["r09_review"]},
            "otv_bgm_mis73": {"path": f"工程记录/{OTV_REVIEW.name}", "sha256": EXPECTED["otv_review"]},
        },
        "counts": {
            "otv_play_calls": 83,
            "otv_stop_controls": 93,
            "otv_unique_loop_tracks": 28,
            "mis73_call": "index:84831",
            "mis73_shared_donor_calls": ["index:84789", "index:84819"],
            "r09_media_paths": 39690,
            "r09_canonical_entities": 39537,
        },
        "files": {
            name: {"sha256": sha(HERE / name), "bytes": (HERE / name).stat().st_size}
            for name in ("catalog.sqlite3", "service-catalog.sqlite3", "service_library.py",
                         "otv-misaki-r01-delta.json", "otv-misaki-r01-music-route.md",
                         "verification.json", "README.md", "build_r10.py")
        },
        "packaging": {
            "media_paths": verification["packaging"]["media_path_count"],
            "metadata_paths": verification["packaging"]["metadata_paths"],
            "media_payload_bytes_copied": 0,
            "media_payload_paths_hardlinked_from_r09": verification["reuse"]["hardlinked_media_paths"],
            "metadata_base_files_hardlinked_from_r09": verification["reuse"]["hardlinked_metadata_files"],
            "reader_in_packaging_metadata": False,
        },
        "ordinary_api_includes_otv_delta": True,
        "r09_and_stable_entry_modified": False,
        "actual_engine_or_game_test": False,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    # Re-read the frozen final entry points after all documentation/manifest writes.
    module = load_reader(HERE / "service_library.py", "r10_final_reader")
    with module.Library(HERE) as library:
        check(len(list(library.packaging_files())) == 39690, "Final package entry changed after manifest write")
        check(library.resolve("index:84831")["canonical_id"] ==
              "image-rgba8-1934x1450-9352970ffb29584e00e8ffb7ab88b83092d5caa7ac0c17ce54cb0e26393878db",
              "Final ordinary MIS73 lookup failed")
    print(json.dumps({"status": manifest["status"], "directory": str(HERE),
                      "manifest_sha256": sha(HERE / "manifest.json"),
                      "verification_sha256": sha(HERE / "verification.json"),
                      "reader_sha256": sha(HERE / "service_library.py"),
                      "counts": manifest["counts"]}, ensure_ascii=False, indent=2))


def verify(inputs, delta, media_rows, metadata_rows):
    module = load_reader(HERE / "service_library.py", "r10_reader_under_test")
    plays = stops = 0
    cues = set()
    with module.Library(HERE) as library:
        for event in delta["events"]:
            result = library.resolve(event["binding_key"])
            check(result.get("source") == "OTV" and result.get("scene") == event["scene"],
                  f"OTV event source/scene mismatch: {event['binding_key']}")
            check(module.key_json(result.get("original_request_and_gate")) ==
                  module.key_json(event["original_request_and_gate"]),
                  f"OTV original gate mismatch: {event['binding_key']}")
            if event["kind"] == "BgmPlay":
                plays += 1
                cues.add(event["cue"])
                track = delta["tracks"][str(event["cue"])]
                check(result.get("status") == event["status_before_overlay"] == "selected_original",
                      f"BGM play changed original status: {event['binding_key']}")
                check(result["audio_original"]["loop_interpretation"] == track["loop_interpretation"],
                      f"BGM loop interpretation changed: {event['binding_key']}")
                check(result["audio_original"]["loops"] == track["original_loop_fields"]["loops"],
                      f"Original AWB loop field changed: {event['binding_key']}")
                wave = result["audio_resolved_file"]
                check(wave["canonical_id"] == track["target_canonical_id"] and
                      wave["relative_path"] == track["target_wave"]["relative_path"] and
                      wave["sha256"] == track["target_wave"]["sha256"],
                      f"BGM ordinary lookup target changed: {event['binding_key']}")
                path = Path(result["parts"][0]["path"]).resolve()
                check(HERE.resolve() in path.parents, f"BGM resolved outside r10: {path}")
            elif event["kind"] == "BgmStop":
                stops += 1
                check(result.get("status") == event["status_before_overlay"],
                      f"BGM stop status changed: {event['binding_key']}")
                check(result.get("resource_request") is not True and result.get("audio_control") == event["control"],
                      f"BGM stop became a media request or lost control semantics: {event['binding_key']}")
                check(not result.get("parts"), f"BGM stop unexpectedly owns media parts: {event['binding_key']}")
            else:
                raise AssertionError(f"Unexpected OTV event kind: {event['kind']}")
        check((plays, stops, len(cues)) == (83, 93, 28),
              f"OTV call totals changed: plays={plays}, stops={stops}, cues={len(cues)}")

        mis73 = library.resolve("index:84831")
        donor = library.resolve("index:84789")
        check(mis73["canonical_id"] == donor["canonical_id"] ==
              delta["asset_overrides"]["index:84831"]["target_canonical_id"],
              "MIS73 call did not share its canonical entity with the accepted donors")
        check(mis73["geometry"] == delta["asset_overrides"]["index:84831"]["target_geometry"],
              "MIS73 call-specific geometry was lost")
        check(mis73["geometry"]["native_size"] == [967, 725] and
              mis73["geometry"]["texture_scale"] == [2.0, 2.0] and
              mis73["geometry"]["native_origin"] is None,
              "MIS73 logical geometry/origin contract changed")
        check(mis73["parts"][0]["relative_path"] == donor["parts"][0]["relative_path"],
              "MIS73 shared entity resolved to a duplicate path")

        service = library.resolve("service:OTA:24_5b:10467:sr.dat:load")
        field = library.field("np-asuka-ending", [
            "np-v101-bgi1539:data01100.arc:end_oretuba", "steps", 0, "background"])
        np_default = library.resolve("index:716846")
        np_bad_selection = library.resolve("index:716846", np_selection={
            "original_gate_satisfied": True, "active_asset_key": "NP:incorrect-alias",
            "active_rgba8_sha256": "0" * 64,
        })
        check(service.get("canonical_id") and field.get("canonical_id"),
              "Existing service key/NP field no longer resolves")
        check(np_default["canonical_id"] == np_bad_selection["canonical_id"] and
              np_bad_selection.get("operation") != "np_highres_region",
              "NP original fallback was not preserved")
        check(library.source_alias("OTV", delta["tracks"]["13"]["source_asset_key"]) is not None,
              "Existing OTV BGM source alias was lost")

        package_rows = list(library.packaging_files())
        metadata = list(library.packaging_metadata())
        paths = [row["relative_path"] for row in package_rows]
        check(len(package_rows) == 39690 and len(set(paths)) == 39690,
              "Ordinary packaging inventory has missing or duplicate media paths")
        check(len(metadata) == 6 and len({row["relative_path"] for row in metadata}) == 6,
              "Ordinary packaging metadata count or uniqueness changed")
        check({"otv-misaki-r01-delta.json", "otv-misaki-r01-music-route.md"}.issubset(
            {row["relative_path"] for row in metadata}), "OTV data/docs are missing from packaging metadata")
        for row in package_rows + metadata:
            physical = Path(row["source_path"]).resolve()
            check(HERE.resolve() in physical.parents and physical.is_file() and
                  physical.stat().st_size == row["bytes"],
                  f"Package path is missing, external, or size-mismatched: {physical}")
        # The shared MIS73 PNG has one row in the ordinary inventory, irrespective of its three calls.
        mis_path = delta["asset_overrides"]["index:84831"]["target_file_relative_path"]
        check(paths.count(mis_path) == 1, "Shared MIS73 entity is duplicated in the package")

        catalog = sqlite3.connect(module.readonly(HERE / "catalog.sqlite3"), uri=True)
        try:
            canonical_count = catalog.execute("select count(*) from canonical_asset").fetchone()[0]
            media_object_count = catalog.execute("select count(*) from media_object").fetchone()[0]
        finally:
            catalog.close()
        check(canonical_count == 39537, f"r09 canonical entity set changed: {canonical_count}")

    # Every payload path is an NTFS hardlink to the accepted r09 file; no media bytes are copied.
    linked = 0
    for row in media_rows:
        new_path = HERE / row["relative_path"]
        old_path = BASE / row["relative_path"]
        check(os.path.samefile(new_path, old_path), f"Media payload is not reused by hardlink: {row['relative_path']}")
        linked += 1
    metadata_linked = 0
    for row in metadata_rows:
        check(os.path.samefile(HERE / row["relative_path"], BASE / row["relative_path"]),
              f"r09 metadata is not reused by hardlink: {row['relative_path']}")
        metadata_linked += 1
    packaging_paths = [row["relative_path"] for row in metadata_rows] + [
        "otv-misaki-r01-delta.json", "otv-misaki-r01-music-route.md"]
    return {
        "schema": "five-source-unified-catalog-r10-verification/1",
        "status": "self_test_passed_pending_independent_review",
        "inputs": inputs,
        "source_counts": delta["counts"],
        "ordinary_query": {
            "plays_with_original_loop_fields": plays,
            "control_only_stops": stops,
            "unique_tracks_and_cues": len(cues),
            "mis73_canonical_shared_with_donors": True,
            "mis73_geometry_is_call_specific": True,
            "existing_service_key_and_np_field": "resolved",
            "np_wrong_identity_falls_back_to_original": True,
        },
        "packaging": {
            "media_path_count": len(media_rows),
            "unique_media_paths": len({row["relative_path"] for row in media_rows}),
            "unique_canonical_entities": canonical_count,
            "media_object_rows_in_catalog": media_object_count,
            "metadata_paths": packaging_paths,
            "all_package_sources_inside_r10": True,
            "shared_mis73_path_count": 1,
        },
        "reuse": {
            "hardlinked_media_paths": linked,
            "hardlinked_metadata_files": metadata_linked,
            "new_media_payload_bytes": 0,
            "r09_modified": False,
            "stable_entry_modified": False,
        },
        "limits": [
            "Offline ordinary-query and packaging validation only; no Godot or game playback was run.",
            "The directory uses root-relative data and contains no external runtime path fallback; a physical rename probe is left to independent review.",
            "OTV source-level evidence does not establish retail PSV full-route listening or final engine playback.",
        ],
    }


def main():
    check(BASE.is_dir() and DELTA.is_file() and ROUTE.is_file(), "Fixed r09 or OTV candidate is missing")
    actual, delta = fixed_inputs()
    build(actual, delta)


if __name__ == "__main__":
    main()
