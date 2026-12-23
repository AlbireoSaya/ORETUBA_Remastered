import argparse
from collections import Counter, defaultdict
from functools import cache
import hashlib
import json
from pathlib import Path
import sqlite3


HERE = Path(__file__).resolve().parent
LIB = HERE.parent.parent
RESOURCES = LIB.parent
ROOT = next(path for path in HERE.parents if (path / "Galgame.md").is_file())
SOURCE = RESOURCES / "剧本/Godot正式剧本/逐场演出"
MAPPING = ROOT / "临时/Godot-build16-r04-素材接入-r01/mapping"
PACK = ROOT / "临时/Godot-build16-五源r05-整批候选-r01"
ROOTS = {
    "public": ROOT / "成品/我们没有翅膀_Godot试玩/formal_data",
    "portable_r03": PACK / "windows-portable-r03/formal_data",
    "portable_dedup_ot_body": PACK / "assembly/data-portable-dedup-ot-body-r01/formal_data",
}
CATALOG = LIB / "五源定稿候选/r05/catalog.sqlite3"
REQUESTS = MAPPING / "active-r01/build16-requests.jsonl"
LINKS = [MAPPING / "active-r01/strict-links.jsonl", MAPPING / "extended-r01/line-voice-links.jsonl"]
NP_READBACK = SOURCE / "NP/np-r08-build16路线对账"
NP_FORMAL = SOURCE / "NP/np-r11-正式原位回执修订/正式原位输入.json"
NP_TEXT = SOURCE / "NP/np-r02/原正文核对.jsonl"
NP_VOICE = SOURCE / "NP/np-r02/原语音用点.jsonl"
NP_DYNAMIC = SOURCE / "NP/np-r04-动态同步脸/动态同步脸原位条件.jsonl"


def sha(data):
    return hashlib.sha256(data).hexdigest()


@cache
def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@cache
def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def only(values):
    first, = values
    return first


def location(row):
    return row["scene_file"], row["scene_row"]


def original_cohort():
    fixed = {location(row) for path in LINKS for row in rows(path)}
    assert len(fixed) == 51927
    totals = Counter()
    result = []
    for row in rows(REQUESTS):
        if location(row) in fixed:
            totals["strict"] += 1
        elif row["build16_reason"] == "explicit_product_fallback" or row["reference"].get("priority") == "production_fallback":
            totals["separately_classified_product_fallback"] += 1
        else:
            assert row["build16_status"] == "missing"
            assert row["build16_reason"] == "unresolved_asset_key"
            assert row["match_basis"] == "unresolved_without_original_use"
            assert not row["reference"].get("asset_key") and row["kind"] is None
            result.append(row)
    assert totals == {"strict": 51927, "separately_classified_product_fallback": 35777}
    assert len(result) == 1366
    return result, dict(totals)


class Product:
    def __init__(self, root):
        self.root = root
        self.inputs = set()
        media, self.media_path = self.pointer("presentation-media-index-visual-v2.json")
        execution, self.execution_path = self.pointer("执行稿/r07/manifest.json")
        self.media = {(e["source"], e["scene"]): e["file"] for e in media["scenes"]}
        self.execution = {(e["source"], e["scene"]): e for e in execution["scenes"]}
        self.assets = media["assets"]
        self.aliases, self.alias_path = self.pointer("presentation-media-aliases-r01.json", optional=True)
        self.save, self.save_path = self.pointer("build16-save-compat.json", optional=True)
        self.ota, self.ota_path = self.pointer("ota-source-11_1a-11_1b.json", optional=True)

    def pointer(self, path, optional=False):
        path = self.root / path
        if optional and not path.is_file():
            return {}, None
        self.inputs.add(path)
        return read(path), path

    @cache
    def execution_steps(self, key):
        manifest = self.execution[key]
        document, path = self.pointer("执行稿/r07/" + manifest["file"])
        assert file_hash(path) == manifest["sha256"]
        return document, path, {step["id"]: step for step in document["steps"]}

    @cache
    def media_rows(self, key):
        path = self.media[key]
        entries, _ = self.pointer(path)
        return path, entries

    def legacy(self, key, step_id, seq):
        _, execution, steps = self.execution_steps(key)
        path, entries = self.media_rows(key)
        pos, row = only(
            (pos, row) for pos, row in enumerate(entries)
            if row["reference"].get("step_id") == step_id
            and row["reference"].get("legacy_seq") == seq
            and row["reference"].get("asset_key") is None
        )
        assert row["reason"] == "unresolved_asset_key" and row["status"] in ("missing", "unresolved_asset_key"), (
            self.root, key, row,
        )
        assert row["kind"] is None and not row.get("files") and not row["reference"].get("use_id")
        return {
            "media_shard": path, "row": pos, "status": row["status"],
            "execution": execution.relative_to(self.root).as_posix(),
            "execution_sha256": file_hash(execution),
        }, steps[step_id]

    def native(self, key, use_id, asset_key):
        shard, entries = self.media_rows(key)
        selected = [
            (pos, row) for pos, row in enumerate(entries)
            if row["reference"].get("use_id") == use_id
            and row["reference"].get("asset_key") == asset_key
        ]
        found = []
        for pos, row in selected:
            objects = {}
            for part, uri in row.get("files", {}).items():
                alias = self.aliases.get("entries", {}).get(uri)
                target = alias["target_uri"] if alias else uri
                assert target.startswith("res://media/")
                physical = self.root / target.removeprefix("res://")
                digest = file_hash(physical) if physical.is_file() else None
                if alias:
                    assert digest == alias["target_sha256"]
                objects[part] = {"declared_uri": uri, "uri": target, "sha256": digest}
            document, _, steps = self.execution_steps(key)
            step_id = row["reference"].get("step_id")
            found.append({
                "media_shard": shard, "row": pos, "reference": row["reference"],
                "status": row["status"], "reason": row["reason"],
                "geometry": row.get("geometry"), "native_dependency": row.get("native_dependency"),
                "in_default_steps": step_id in steps,
                "in_r07_native_controls": any(
                    isinstance(control, dict) and control.get("id") == step_id
                    for control in document.get("native_controls", [])
                ),
                "parts": objects,
            })
        return found

    def summary(self):
        return {
            "root": self.root.relative_to(ROOT).as_posix(),
            "assets": self.assets, "media_index": file_hash(self.media_path),
            "execution_manifest": file_hash(self.execution_path),
            "alias_count": len(self.aliases.get("entries", {})),
            "save_compat_uri_count": len(self.save.get("entries", {})),
            "pck_sha256": {
                path.name: file_hash(path) for path in self.root.parent.glob("*.pck")
            },
            "queried_fingerprints": {
                path.relative_to(self.root).as_posix(): file_hash(path)
                for path in sorted(self.inputs)
            },
        }


class NP:
    def __init__(self, catalog):
        self.catalog = catalog
        self.prints = defaultdict(list)
        for row in rows(NP_READBACK / "原位差量.jsonl"):
            if row["family"] == "print":
                self.prints[row["scene"], row["line_ref"]["seq"]].append(row)
        self.formal = read(NP_FORMAL)["nodes"]
        self.voice = {row["use_id"]: row for row in rows(NP_VOICE)}
        self.text = {(row["scene"], row["site"]["CODE"]): row for row in rows(NP_TEXT)}
        self.assets = {row["use_id"]: row for row in rows(NP_READBACK / "素材用点对照.jsonl")}
        self.dynamic = {row["use_id"]: row for row in rows(NP_DYNAMIC)}

    def resolve(self, scene, seq, step_id, name):
        result = []
        for record in self.prints[scene, seq]:
            site = record["source"]
            key = (scene, site["CODE"])
            script = scene.rsplit(":", 1)[-1]
            text = self.text[key]
            node_name = f"{script}/CODE/{site['CODE']}"
            node = self.formal[node_name]
            semantics = node["semantics"]
            statement = semantics["text"]
            installed = record["installed"]
            assert (installed["step"], installed["legacy_requested_name"]) == (step_id, name)
            assert installed["same_cn_payload"] and not installed["lookup"]["path"]
            assert record["operation"] == node["operation"] and node["site"]["FILE"] == site["FILE"]
            assert statement["scene"] == text["body_scene"] and statement["seq"] == text["body_seq"] == seq
            assert statement["cn_sha256"] == text["formal_translation_sha256"] == record["line_ref"]["cn_sha256"]
            assert statement["original_speaker"] == text["original_speaker"]
            assert semantics.get("asset_uses", []) == record["use_ids"], (node_name, record, node)
            assert statement["voice_setup_use_id"] == record["source_voice_setup_use_id"]
            uses = []
            for use_id in record["use_ids"]:
                asset = self.assets[use_id]
                assert asset["site"]["CODE"] == site["CODE"] and asset["scene"] == scene
                uses.append({
                    "call_id": asset["call_id"], "use_id": use_id, "asset_key": asset["asset_key"],
                    "canonical_id": asset["canonical_id"], "status": asset["selection_status"],
                    "role": asset["role"], "geometry": asset["geometry"],
                    "conditional_active_state": self.dynamic.get(use_id),
                })
            voice_id = statement["voice_setup_use_id"]
            voice = None
            if voice_id is not None:
                request = self.voice[voice_id]
                assert request["scene"] == scene and request["following_print"]["site"]["CODE"] == site["CODE"]
                assert request["availability"] == "absent_from_verified_retail_and_local_originals"
                assert request["lookup_rule"] == "np.voice.1a8.first_miss"
                original = self.formal[f"{script}/CODE/{request['site']['CODE']}"]["semantics"]["voice"]
                assert original["use_id"] == voice_id and original["name"] == request["requested_name"]
                first_miss = original["first_miss_outcome"]
                assert first_miss == {
                    "status": 0, "new_playback": False, "show_dialog": False, "preserve_other_activities": True,
                }
                row = self.catalog.execute(
                    "SELECT source, scene, pc, selection_status, reason, canonical_id FROM asset_call WHERE call_id = ?",
                    (f"index:{voice_id}",),
                ).fetchone()
                assert tuple(row) == (
                    "NP", scene, request["site"]["CODE"], "missing", "np_verified_absent_original_voice", None,
                )
                voice = {
                    "call_id": f"index:{voice_id}", "use_id": voice_id, "site": request["site"],
                    "requested_name": request["requested_name"], "matches_legacy_name": request["requested_name"] == name,
                    "source_args": request["source_args"], "physical_lane": request["physical_lane"],
                    "lookup_rule": request["lookup_rule"], "after_original_lookup": first_miss,
                    "original_continuation": request["original_continuation"],
                }
            result.append({
                "original": node_name, "site": site, "operation": node["operation"],
                "guard": semantics["source_guard"], "next": node["next"], "archived_line_ref": record["line_ref"],
                "literal_file": text["text_literal_FILE"], "original_text_sha256": text["original_text_cp932_sha256"],
                "voice_policy": statement["voice_policy"], "voice": voice,
                "page_receipt": semantics["presentation_receipt"],
                "face_policy": statement["face_policy"], "face_use_evidence": uses,
            })
        assert result
        return result


class OTA:
    def __init__(self, catalog, products):
        self.catalog = catalog
        self.products = products
        self.actions = {}
        self.inputs = set()

    @cache
    def source(self, scene):
        path = SOURCE / f"OTA/ota-reading-r07/各场/{scene}.json"
        self.inputs.add(path)
        document = read(path)
        original = document["original_scene"]
        original_path = Path(original["partition_locator"]["file"])
        self.inputs.add(original_path)
        raw = original_path.read_bytes()
        assert sha(raw) == original["source_sha256"]
        return document, raw

    def original(self, scene, event, raw):
        pc = event["site"]["offset"]
        original = event["original"]
        record_hash = original.get("record_sha256", original.get("raw_sha256"))
        assert sha(raw[pc:original["end"]]) == record_hash
        return {
            "scene": scene, "site": event["site"], "operation": event["operation"],
            "record_sha256": record_hash, "source_sha256": original["source_sha256"],
            "original_end": original["end"], "condition": event["condition"],
        }

    def action(self, scene, event, resource, raw, legacy_identity):
        use_id = resource["use_id"]
        original = self.original(scene, event, raw)
        pc = original["site"]["offset"]
        asset_key = resource["asset_key"]
        row = self.catalog.execute("SELECT * FROM asset_call WHERE call_id = ?", (f"index:{use_id}",)).fetchone()
        assert (row["source"], row["scene"], row["pc"], row["asset_key"], row["role"]) == (
            "OTA", scene, pc, asset_key, resource["role"],
        )
        assert row["scope_status"] == "selected" and row["selection_status"] in (
            "selected_original", "selected_hd",
        ), dict(row)
        bound = row["canonical_id"]
        assert resource["asset_binding"]["canonical_id"] == bound
        call = json.loads(row["original_ref_json"])
        canonical = self.catalog.execute(
            "SELECT operation, composition_json FROM canonical_asset WHERE canonical_id = ?", (bound,),
        ).fetchone()
        parts = [dict(part) for part in self.catalog.execute(
            "SELECT ap.part, m.object_id, m.relative_path, m.byte_sha256, m.image_json "
            "FROM asset_part ap JOIN media_object m ON ap.object_id = m.object_id "
            "WHERE ap.canonical_id = ? ORDER BY ap.part", (bound,),
        )]
        assert parts
        for part in parts:
            part["image"] = json.loads(part.pop("image_json") or "null")
            assert file_hash(CATALOG.parent / part["relative_path"]) == part["byte_sha256"]
        reference = {
            "source": "OTA", "scene": scene, "pc": pc, "site": resource["site"],
            "use_id": use_id, "call_id": row["call_id"], "asset_key": asset_key,
        }
        products = {name: product.native(("OTA", scene), use_id, asset_key) for name, product in self.products.items()}
        action = {
            "reference": reference, "original": original, "role": row["role"], "kind": row["kind"],
            "original_name": resource["name"], "scope": row["scope_status"],
            "selection_status": row["selection_status"],
            "canonical_id": bound, "operation": canonical["operation"], "parts": parts,
            "catalog_geometry": json.loads(row["geometry_json"]),
            "source_performance": event["performance"],
            "source_conditional_use": call.get("condition"),
            "playback": call.get("playback"),
            "composition": json.loads(canonical["composition_json"] or "null"),
            "seen_in_catalogs": products,
        }
        previous = self.actions.setdefault(use_id, {"action": action, "legacy": []})
        assert previous["action"] == action
        previous["legacy"].append(legacy_identity)
        return dict(reference)

    def resolve(self, scene, seq, index, name, legacy):
        document, raw = self.source(scene)
        events = document["events"]
        literal = only(
            item for item in events if item["operation"] == "ota.literal"
            and any(ref["seq"] == seq and ref["index"] == index and ref["original_literal_prefix_matches"]
                    for ref in item.get("body_refs", []))
            and item["chinese"]["source_ref"]["seq"] == seq
        )
        literal_pc = literal["site"]["offset"]
        page_pos, page = only(
            (pos, item) for pos, item in enumerate(events)
            if item["operation"] == "ota.op.16" and item.get("display_text_site") == literal_pc
            and item["performance"]["page"]["message"] == index
        )
        assert page["performance"]["page"]["literal"]["raw_sha256"] == literal["original"]["raw_sha256"]
        previous = max(
            (pos for pos in range(page_pos) if events[pos]["operation"] == "ota.op.16"),
            default=-1,
        )
        here = events[previous + 1:page_pos]
        matches = [(event, resource) for event in here for resource in event["resources"]
                   if resource["name"] == name]
        voices = [(event, resource) for event in here if event["operation"] == "ota.op.24"
                  for resource in event["resources"] if resource["role"] == "voice_line" and resource["asset_key"]]
        assert len(voices) <= 1
        control = None
        if name == "cO255":
            assert not matches and not voices
            owner = only(
                event for event in here if event["operation"] == "ota.op.81"
                and any(p.get("decoded") == name for p in event["parameters"])
            )
            control = self.original(scene, owner, raw)
            assert b"\x06\x00cO255\x00" in raw[control["site"]["offset"]:control["original_end"]]
            assert not owner["resources"]
            control["parameters"] = owner["parameters"]
            control["selected"] = owner["performance"]["selected"]
            classification = "legacy_character_control_no_asset"
        else:
            owner, image = only(matches)
            assert owner["operation"] in ("ota.op.73", "ota.op.102")
            assert image["kind"] == "image" and image["role"] in ("foreground_image", "portrait_image"), (legacy, image)
            classification = "legacy_image_name_native_image_and_voice" if voices else "legacy_image_name_native_image"
        refs = [
            self.action(scene, event, resource, raw, legacy)
            for event, resource in sorted(matches + voices, key=lambda pair: pair[0]["site"]["offset"])
        ]
        return classification, {
            "literal": self.original(scene, literal, raw),
            "page": self.original(scene, page, raw),
            "logical_message": index,
            "previous_submit_offset": events[previous]["site"]["offset"] if previous >= 0 else None,
            "native_media_refs": refs,
            "native_character_control": control,
        }


def write_lines(path, values):
    text = "".join(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
                   for value in values)
    path.write_text(text, encoding="utf-8")


def audit():
    cohort, excluded_counts = original_cohort()
    products = {name: Product(root) for name, root in ROOTS.items()}
    db = sqlite3.connect(CATALOG.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    np = NP(db)
    ota = OTA(db, products)
    result = []
    counts = Counter()
    for row in cohort:
        source, scene = row["source"], row["scene"]
        step = row["step_id"]
        seq = row["reference"]["legacy_seq"]
        identity = {"source": source, "scene": scene, "step": step, "legacy_seq": seq}
        observed = {}
        originals = {}
        for product, reader in products.items():
            observed[product], originals[product] = reader.legacy((source, scene), step, seq)
        assert location(row) == (observed["public"]["media_shard"], observed["public"]["row"])
        show = originals["public"]
        for original in originals.values():
            assert original["id"] == step and original["kind"] == "line"
            assert original.get("voice_request") == show["voice_request"] and original["voice_request"]
            assert original["origin"]["site"] == show["origin"]["site"]
            assert original["line_ref"] == show["line_ref"]
            assert not original.get("voice") and original["line_ref"]["seq"] == seq
        name = show["voice_request"]
        if source == "NP":
            evidence = np.resolve(scene, seq, step, name)
            classification = (
                "np_native_request_first_miss" if any(print_site["voice"] for print_site in evidence)
                else "np_no_new_voice_request"
            )
            for site in evidence:
                counts["np_print_sites"] += 1
                counts["np_first_miss_sites" if site["voice"] else "np_no_new_request_sites"] += 1
                counts["np_dynamic_face_uses"] += sum(bool(use["conditional_active_state"]) for use in site["face_use_evidence"])
            counts["np_old_rows_with_multiple_prints"] += len(evidence) > 1
            counts["np_old_rows_with_different_native_request_name"] += any(
                site["voice"] is not None and not site["voice"]["matches_legacy_name"] for site in evidence
            )
        else:
            assert source == "OTA"
            classification, evidence = ota.resolve(scene, seq, show["line_ref"]["index"], name, identity)
        counts[classification] += 1
        result.append({
            "legacy": dict(identity, legacy_site=show["origin"]["site"], voice_hint=name),
            "observed": observed, "classification": classification, "original_evidence": evidence,
            "legacy_field_policy": "suppress_unresolved_legacy_voice_only_preserve_original_dispatch_and_state",
            "old_save_policy": "no_new_uri_alias_no_native_event_replay",
        })
    inputs = {
        CATALOG, REQUESTS, *LINKS, NP_FORMAL, NP_VOICE, NP_TEXT, NP_DYNAMIC,
        NP_READBACK / "原位差量.jsonl", NP_READBACK / "素材用点对照.jsonl", *ota.inputs,
        PACK / "assembly/data-portable-dedup-ot-body-r01/readback.json",
    }
    counts["ota_native_image_uses"] = sum(action["action"]["kind"] == "image" for action in ota.actions.values())
    counts["ota_native_voice_uses"] = sum(action["action"]["kind"] == "audio" for action in ota.actions.values())
    for product in products:
        for record in ota.actions.values():
            action = record["action"]
            current = action["seen_in_catalogs"][product]
            if current:
                counts[f"ota_native_{product}_indexed"] += 1
                expected = {part["part"]: part["byte_sha256"] for part in action["parts"]}
                if any({key: part["sha256"] for key, part in row["parts"].items()} == expected for row in current):
                    counts[f"ota_native_{product}_r05_byte_equal"] += 1
    return result, [ota.actions[key] for key in sorted(ota.actions)], {
        "schema": "wingless-unresolved-legacy-line-media-check/1",
        "cohort": {"source_counts": dict(Counter(x["source"] for x in cohort)), "rows": len(cohort), **excluded_counts},
        "counts": dict(counts),
        "products": {name: product.summary() for name, product in products.items()},
        "inputs": {path.relative_to(ROOT).as_posix(): file_hash(path) for path in sorted(inputs)},
        "exercised_engine": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE)
    options = parser.parse_args()
    legacy, original, evidence = audit()
    write_lines(options.output / "用点归属.jsonl", legacy)
    write_lines(options.output / "可采用原生用点.jsonl", original)
    (options.output / "量化回执.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    print(json.dumps({"cohort": evidence["cohort"], "counts": evidence["counts"]}, sort_keys=True))


if __name__ == "__main__":
    main()
