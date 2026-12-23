"""Open the effective OTA route from its frozen twenty-scene input plus the staff correction."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
WORKSPACE = next(p for p in HERE.parents if (p / "AGENTS.md").is_file())
DELTA = HERE / "职员表原服务差量.json"
ASSET = HERE / "素材联签.json"


def read(path, digest=None):
    raw = path.read_bytes()
    if digest is not None and sha256(raw).hexdigest() != digest:
        raise ValueError(f"固定输入指纹不符 {path}")
    return json.loads(raw)


def site_id(site):
    return f"{site['scene']}@{site['offset']}"


def current_files(allow_original_only):
    path = HERE / "固定回执.json"
    if path.is_file():
        return read(path)["outputs"]
    if allow_original_only:
        return {}
    raise ValueError("固定回执尚未就绪")


def show_asset(delta, allow_original_only, outputs):
    leaf = delta["service_input"]["logo_leaf"]
    if allow_original_only and not outputs and not ASSET.is_file():
        return {"status": "original_identity_verified_catalog_pending", "canonical_id": None,
                "call_key": leaf["call_key"], "original_sha256": leaf["original_sha256"]}
    binding = read(ASSET, outputs.get(ASSET.name))
    for field in ("call_key", "asset_key", "original_sha256", "rgba_sha256", "raster_size"):
        if binding[field] != leaf[field]:
            raise ValueError(f"素材联签与原 gtext 不符 {field}")
    if binding["canonical_id"] != leaf["expected_canonical_id"]:
        raise ValueError("素材联签指向了不同的规范像素")
    return binding


def original_staff_data(route, delta, events):
    service = delta["service_input"]
    original = service["native_call"]
    leaf = service["logo_leaf"]
    parent = events[site_id(delta["site"])]
    request = next(r for r in parent["resources"] if r["use_id"] == original["data_use_id"])
    part = route["assets_r05"][request["r05"]["canonical_id"]]["parts"]["main"]
    datum_path = WORKSPACE / route["asset_catalog"]["root"] / part["relative_path"]
    raw = datum_path.read_bytes()
    if not sha256(raw).hexdigest() == part["byte_sha256"] == original["data_sha256"]:
        raise ValueError("原 SR.DAT 指纹不符")
    line = leaf["datum"]
    start, end = line["bytes_half_open"]
    pieces = raw.splitlines(keepends=True)
    assert start == sum(map(len, pieces[:line["line"] - 1]))
    assert end - start == len(pieces[line["line"] - 1])
    original_command = f'gtext , {line["raw_operands"][1]}, "{line["raw_operands"][2]}"\r\n'
    assert raw[start:end].decode(line["encoding"]) == original_command
    names = service["program_source_ref"]
    program = read(WORKSPACE / names["frozen_relative"], names["sha256"])
    for key in names["json_path"]:
        program = program[key]
    row = next(r for r in program["rows"] if r["kind"] == "gtext" and r["line"] == line["line"])
    assert [row["width"], row["height"]] == leaf["raster_size"]
    assert {key: row[key] for key in leaf["observed_old_placement"]} == leaf["observed_old_placement"]
    for role, use in (("bg_use_id", "10433"), ("bgm_use_id", "10408")):
        assert any(r["use_id"] == service[f"original_{role}"] for r in events[f"24_5b@{use}"]["resources"])
    return {"source": request["asset_key"], "use_id": request["use_id"], "r05_part": part,
            "gtext_row_original_bytes_sha256": sha256(raw[start:end]).hexdigest()}


def read_route(allow_original_only=False):
    outputs = current_files(allow_original_only)
    delta = read(DELTA, outputs.get(DELTA.name))
    base = delta["base"]
    root = HERE.with_name(base["release"])
    read(root / "固定回执.json", base["receipt_sha256"])
    route = read(root / "路线原位输入.json", base["route_sha256"])
    assert len(route["scenes"]) == 20
    scene = route["scenes"][delta["site"]["scene"]]
    events = {event["position"]: event for event in scene["events"]}
    parent = events[site_id(delta["site"])]
    assert all(parent["original"][key] == value for key, value in delta["site"].items())
    protocol = delta["return_protocol"] | {"site": delta["site"]}
    proof = protocol["source_case_evidence"]
    read(HERE / proof["path"], proof["sha256"])
    edge = parent["edge"]
    assert edge["kind"] == "service" and edge["service"] == protocol["owner"]
    assert edge["next"] == protocol["on_accept"]["next"]
    assert edge["writes_on_accepted_return"] == protocol["on_accept"]["effect"]
    stop = delta["parent_audio"]["stop"]
    stop_row = events[stop["position"]]
    assert stop_row["original"]["operation"] == f"ota.op.{stop['opcode']}"
    assert stop_row["owner"] == stop["owner"] and stop_row["edge"]["next"] == stop["next"]
    chosen = stop_row["original_performance"]["selected"]
    assert all(chosen[key] == stop[key] for key in ("track", "duration_ms", "mode"))
    assert chosen["operation"] == "stop_now"
    bound_leaf = show_asset(delta, allow_original_only, outputs)
    datum = original_staff_data(route, delta, events)
    if "binding_record" in bound_leaf:
        leaf_recipe = bound_leaf["binding_record"]["original_request_and_gate"]["native_recipe_line"]
        assert leaf_recipe["raw_line_sha256"] == datum["gtext_row_original_bytes_sha256"]
    service_input = delta["service_input"] | {
        "bound_logo": bound_leaf,
        "original_staff_data": datum,
    }
    parent["edge"] = edge | {
        "accepted_outcomes": list(protocol["outcomes"]),
        "receipt_protocol": protocol,
        "host_input": delta["host_input"],
        "parent_audio": delta["parent_audio"],
        "service_input": service_input,
    }
    route["source_control"]["ending"]["verified_return_receipts"] = list(protocol["outcomes"])
    route["staff_service_delta"] = {"original_site": delta["site"], "attachment": DELTA.name,
                                    "logo_binding_status": bound_leaf["status"]}
    return route


def check_staff_receipt(edge, active, receipt):
    """Return the original parent edge only on a matching, retired service receipt."""
    protocol = edge["receipt_protocol"]
    fields = protocol["bind_to_active_fields"]
    if any(active.get(key) != protocol["site"][key] for key in ("source", "scene", "coordinate", "offset")):
        return None
    if any(field not in active or field not in receipt or active[field] != receipt[field] for field in fields):
        return None
    requirements = protocol["outcomes"].get(receipt.get("outcome"))
    if requirements is None or receipt.get("cancel_input") == "player_skip":
        return None
    common = protocol["common"] | {"requested_resource": protocol["original_resource"]}
    checks = common | {key: value for key, value in requirements.items() if key != "observed_original_case"}
    if any(key not in receipt or type(receipt[key]) is not type(value) or receipt[key] != value
           for key, value in checks.items()):
        return None
    return protocol["on_accept"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--allow-original-only", action="store_true",
                     help="仅在素材联签未就绪时读取原证预览")
    args = cli.parse_args()
    data = read_route(args.allow_original_only)
    sys.stdout.buffer.write((json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
