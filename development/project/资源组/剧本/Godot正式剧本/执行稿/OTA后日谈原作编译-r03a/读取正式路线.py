"""Resolve the r03 service leaves against the fixed shared catalogue."""
import argparse
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
WORKSPACE = next(p for p in HERE.parents if (p / "AGENTS.md").is_file())
PINS = HERE / "固定依赖.json"
ASSETS = HERE.parents[3] / "游戏资源库/五源定稿候选"
SERVICE = "ota-story-credits"
PARENT = {"coordinate": "TOB_FILE", "offset": 10467}
CHILD_CALL = {"coordinate": "TOB_FILE", "offset": 10545}
DAT_CALL = "service:OTA:24_5b:10467:sr.dat:load"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def pin(path, expected=None):
    actual = digest(path)
    if expected is not None and actual != expected:
        raise ValueError(f"固定输入指纹不符 {path}")
    return {"path": path.relative_to(WORKSPACE).as_posix(), "sha256": actual}


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def staff_event(route):
    return next(e for e in route["scenes"]["24_5b"]["events"] if e["position"] == "24_5b@10467")


def frozen_route(pins):
    base = HERE.with_name(pins["r03"]["folder"])
    receipt = base / "固定回执.json"
    pin(receipt, pins["r03"]["receipt_sha256"])
    files = {Path(row["path"]).name: row["sha256"] for row in json.loads(receipt.read_bytes())["verifiers"]}
    pin(base / "读取生效路线.py", files["读取生效路线.py"])
    sys.path.insert(0, str(base))
    from 读取生效路线 import read_route
    return read_route()


def frozen_library(config, route, interface):
    directory = ASSETS / config["version"]
    freeze = directory / "冻结清单.json"
    freeze_pin = pin(freeze, config["freeze_manifest_sha256"])
    manifest = json.loads(freeze.read_bytes())
    assert manifest["version"] == config["version"]
    files = {}
    for name, value in config["files_sha256"].items():
        assert manifest["files_sha256"][name] == value
        files[name] = pin(directory / name, value)
    if "base_catalog_sha256" in manifest:
        base = manifest["base_catalog_sha256"]
    else:
        ancestor = ASSETS / interface["version"] / "冻结清单.json"
        baseline = pin(ancestor, interface["freeze_manifest_sha256"])
        assert manifest["frozen_baseline_sha256"] == baseline["sha256"]
        prior = json.loads(ancestor.read_bytes())
        base = prior["base_catalog_sha256"]
        correction = json.loads((directory / "source-receipt.json").read_bytes())
        assert correction["fixed_input_sha256"]["../r05/catalog.sqlite3"] == base
    assert base == route["asset_catalog"]["sha256"]
    if review := config.get("review"):
        pin(WORKSPACE / review["path"], review["sha256"])
    reader = directory / "service_library.py"
    spec = importlib.util.spec_from_file_location("_ota_frozen_service_library", reader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Library(directory), freeze_pin, files


def check_parent(entry, route):
    parent = entry["original_parent"]
    assert (entry["source"], entry["scene"], entry["service"]) == ("OTA", "24_5b", SERVICE)
    assert parent["entry"] == PARENT and parent["consumer"] == CHILD_CALL
    assert parent["recipe_loader_func_lib_code"] == 19772
    assert parent["original_followup_tob_offset"] == 10673 and parent["writes_g0_26_after_helper"]
    assert parent["source_script_sha256"] == route["scenes"]["24_5b"]["original_sha256"]


def collect(route, library):
    event = staff_event(route)
    service = event["edge"]["service_input"]
    prior = service["bound_logo"]
    source_uses = {resource["use_id"]: resource for resource in event["resources"]}
    fields = []
    missing_ids = []

    def keep(entry, expected_use, locator=None):
        check_parent(entry, route)
        if expected_use is None:
            assert entry["original_use_id"] is None and entry["original_call_id"] is None
        else:
            call_id = f"index:{expected_use}"
            direct = library.resolve(call_id)
            assert direct["binding_key"] == call_id and direct["original_use_id"] == expected_use
            assert (direct["source"], direct["scene"], direct["asset_key"], direct["canonical_id"]) == (
                "OTA", "24_5b", entry["asset_key"], entry["canonical_id"])
            if expected_use in source_uses:
                original = source_uses[expected_use]
                assert original["asset_key"] == entry["asset_key"]
                assert original["r05"]["canonical_id"] == entry["canonical_id"]
                assert direct["site"] == original["site"]
            elif expected_use in (79718, 79719):
                offset = {79718: 10408, 79719: 10433}[expected_use]
                assert direct["site"] == entry["site"] == f"tob:{offset}"
            actual = entry["original_use_id"], entry["original_call_id"]
            if actual != (expected_use, call_id):
                assert actual == (None, None)
                missing_ids.append(expected_use)
        summary = {key: entry[key] for key in ("binding_key", "canonical_id", "original_use_id", "original_call_id",
                                                "dispatch_mode", "asset_key", "site")}
        if locator is not None:
            summary["locator"] = locator
        return summary

    for index, old in enumerate(prior["whole_service_fields"]):
        locator = old["locator"]
        field = library.field(SERVICE, locator)
        assert (field["binding_key"], field["canonical_id"], field["dispatch_mode"]) == (
            old["call_key"], old["canonical_id"], old["dispatch_mode"])
        assert library.resolve(field["binding_key"]) == field
        expected = 79720 + index if index < 24 else {24: None, 25: 79719, 26: 79718}[index]
        fields.append(keep(field, expected, locator))
    assert len(fields) == 27 and fields[-1]["dispatch_mode"] == "reuse_existing_original_audio_request_no_new_play"

    datum = library.resolve(DAT_CALL)
    assert datum["site"] == CHILD_CALL
    datum_link = keep(datum, 79744)
    instance = library.resolve(service["logo_leaf"]["call_key"])
    leaf = service["logo_leaf"]
    assert instance["site"] == {"coordinate": "SR_DAT_LINE", "offset": 346}
    geometry = instance["geometry"]
    assert geometry["native_size"] == leaf["raster_size"] and geometry["elg_origin"] == leaf["elg_sheet_origin"]
    assert all(geometry["record_layout"][key] == value for key, value in leaf["observed_old_placement"].items())
    alias = library.source_alias("OTA", leaf["asset_key"])
    assert alias["raw_sha256"] == leaf["original_sha256"]
    part, = instance["parts"]
    assert part["part"] == "main" and part["sha256"] == prior["entity"]["sha256"]
    pin(part["path"], part["sha256"])
    line = instance["original_request_and_gate"]["native_recipe_line"]
    assert line["raw_line_sha256"] == service["original_staff_data"]["gtext_row_original_bytes_sha256"]
    assert line["source_bytes"] == leaf["datum"]["bytes_half_open"]
    consumer_record = {"relative_path": part["relative_path"], "sha256": part["sha256"]}
    current = prior | {
        "binding_record": {k: v for k, v in instance.items() if k != "parts"},
        "whole_service_fields": [
            field | {"call_key": field["binding_key"]} for field in fields
        ],
        "source_datum_call_key": datum_link["binding_key"],
        "source_datum_binding": datum_link,
        "entity": part | {"path": part["path"].relative_to(WORKSPACE).as_posix()},
    }
    return current, missing_ids, consumer_record


def resolve(pins, candidate_only=False):
    config = pins["interface_candidate"] if candidate_only else pins["active_asset"]
    if config is None:
        raise ValueError("须固定通过独审的服务素材依赖才能输出正式路线")
    route = frozen_route(pins)
    library, manifest, files = frozen_library(config, route, pins["interface_candidate"])
    with library:
        binding, missing, portable = collect(route, library)
    report = json.loads((WORKSPACE / files["consumer-receipt.json"]["path"]).read_bytes())
    if candidate_only:
        assert report["portable_test"]["call_and_field_results"][binding["call_key"]] == portable
        return {"candidate_catalog": files["service-catalog.sqlite3"]["sha256"], "scenes": len(route["scenes"]),
                "fields_read": len(binding["whole_service_fields"]), "unbound_original_ids": sorted(missing),
                "logo_numeric_use_id": binding["binding_record"]["original_use_id"],
                "use": "interface_evidence_only"}
    if missing:
        raise ValueError(f"服务叶缺既有原身份 {missing}")
    verified = {r["binding_key"]: r["original_use_id"] for r in report["actual_file_lookup"]}
    expected_fields = [*binding["whole_service_fields"][:24], binding["source_datum_binding"]]
    assert all(verified[r["binding_key"]] == r["original_use_id"] for r in expected_fields)
    assert report["corrected_leaf_count"] == len(expected_fields)
    assert binding["call_key"] in report["portable_sample"]["lookup_sample_rows"]
    return route, binding | {
        "candidate": config["version"],
        "catalog": files["service-catalog.sqlite3"],
        "candidate_publication": files["source-receipt.json"],
        "consumer_readback": files["consumer-receipt.json"],
        "asset_reader": files["service_library.py"],
        "asset_freeze": manifest, "asset_review": config["review"],
    }


def read_route():
    pins = json.loads(PINS.read_bytes())
    route, binding = resolve(pins)
    staff_event(route)["edge"]["service_input"]["bound_logo"] = binding
    return route


def verify():
    pins = json.loads(PINS.read_bytes())
    base, binding = resolve(pins)
    raw = subprocess.check_output([sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve())])
    assert all(old.encode("ascii") not in raw for old in pins["replaced_asset_identities"].values())
    assert b'"source_pcm_resume":' not in raw
    actual = json.loads(raw)
    staff = staff_event(actual)["edge"]["service_input"]
    assert staff["bound_logo"] == binding
    staff["bound_logo"] = staff_event(base)["edge"]["service_input"]["bound_logo"]
    assert actual == base
    count = sum(len(scene["events"]) for scene in actual["scenes"].values())
    assert (len(actual["scenes"]), count) == (20, 9139)
    return {
        "scenes": 20, "source_positions": count, "unchanged_original_records": count,
        "effective_asset_fields": len(binding["whole_service_fields"]),
        "staff_group_and_data_use_ids": [row["original_use_id"] for row in binding["whole_service_fields"][:24]]
                                         + [binding["source_datum_binding"]["original_use_id"]],
        "logo_numeric_use_id": binding["binding_record"]["original_use_id"],
        "route_stdout_sha256": sha256(raw).hexdigest(), "asset_catalog_sha256": binding["catalog"]["sha256"],
        "asset_freeze_sha256": binding["asset_freeze"]["sha256"],
        "pinned_inputs_sha256": digest(PINS), "reader_sha256": digest(Path(__file__).resolve()),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_mutually_exclusive_group()
    actions.add_argument("--verify", action="store_true")
    actions.add_argument("--probe-candidate", action="store_true")
    args = cli.parse_args()
    try:
        if args.probe_candidate:
            payload = resolve(json.loads(PINS.read_bytes()), True)
        else:
            payload = verify() if args.verify else read_route()
    except ValueError as error:
        cli.error(str(error))
    sys.stdout.buffer.write(encoded(payload))


if __name__ == "__main__":
    main()
