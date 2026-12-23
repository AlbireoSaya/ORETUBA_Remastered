"""Recover existing texture ownership for NP motion calls by exact original producer."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
sys.path.insert(0, str(R02))
from 核验原语音 import compact, digest, read, rows, sha

PRODUCERS = {
    "reused_bustshot_motion_source": ("bustshot_producer_CODE", {"bustshot"}),
    "reused_background_motion_source": ("background_producer_CODE", {"scene_main", "draw_bg"}),
}


def source_keys(by_use):
    producers = defaultdict(list)
    for use in by_use.values():
        asset = use["original_asset_key"]
        if asset:
            producers[(use["scene"], use["site"].get("CODE"), asset)].append(use)
    return producers


def identify_motion(call, source, catalog):
    role = call["role"]
    offset_key, roles = PRODUCERS[role]
    recipe = call["original_recipe"]
    assert recipe["resource_already_loaded"] is True
    position = recipe[offset_key]
    assert position < call["site"]["CODE"]
    producer, = source[(call["scene"], position, call["original_asset_key"])]
    assert producer["role"] in roles
    current = catalog[producer["use_id"]]
    fallback_ref = catalog[call["use_id"]]
    assert current["canonical_id"] and fallback_ref["canonical_id"]
    return {
        "source": call["source"], "scene": call["scene"], "site": call["site"], "use_id": call["use_id"],
        "asset_key": call["original_asset_key"], "role": role, "source_guard": call["condition"],
        "original_recipe": recipe,
        "linked_original_producer": {
            "site": producer["site"], "use_id": producer["use_id"], "asset_key": producer["original_asset_key"],
            "canonical_id_if_this_producer_remains_active": current["canonical_id"],
            "library_selection": current["library_selection"],
        },
        "catalog_reference_canonical_id": fallback_ref["canonical_id"],
        "matches_producer": current["canonical_id"] == fallback_ref["canonical_id"],
        "file_load_at_this_call": False,
        "runtime_texture_source": "active_original_slot",
    }


def publish(path, data, write):
    if write:
        with path.open("xb") as stream:
            stream.write(data)
    else:
        assert path.read_bytes() == data, path
    return sha(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=("r01", "r02"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    source = R02 / "原位素材用点.jsonl"
    library = HERE / f"NP素材对位-{args.version}.jsonl"
    receipt_path = HERE / f"NP素材对位-{args.version}-回执.json"
    receipt = read(receipt_path)
    assert digest(source) == receipt["np_original_use_manifest_sha256"]
    assert digest(library) == receipt["assets_manifest_sha256"]
    by_use = {r["use_id"]: r for r in rows(source)}
    catalog = {r["use_id"]: r for r in rows(library)}
    producers = source_keys(by_use)
    assert set(by_use) == set(catalog)
    entries = [identify_motion(row, producers, catalog) for row in by_use.values() if row["role"] in PRODUCERS]
    mismatched = [r for r in entries if not r["matches_producer"]]
    assert len(entries) == 44
    grouped = Counter(r["role"] for r in mismatched)
    ledger = HERE / f"原活动素材承接-{args.version}.jsonl"
    result = {"source": "NP", "version": args.version, "motion_calls": len(entries), "catalog_reference_differs": len(mismatched),
              "grouped_differences": dict(sorted(grouped.items())), "asset_receipt_sha256": digest(receipt_path),
              "motion_calls_sha256": publish(ledger, "".join(compact(row) + "\n" for row in entries).encode(), args.write)}
    summary = HERE / f"原活动素材承接-{args.version}-回执.json"
    result_sha = publish(summary, (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode(), args.write)
    print(compact({"motion_calls": len(entries), "catalog_reference_differs": len(mismatched), "receipt_sha256": result_sha}))


if __name__ == "__main__":
    main()
