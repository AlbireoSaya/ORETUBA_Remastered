"""Bind the original staff logo leaf via the shared asset owner's frozen reader."""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

from 读取生效路线 import ASSET, DELTA, WORKSPACE, read


ASSET_PACK = DELTA.parents[4] / "游戏资源库/五源定稿候选/r06-services"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def binding(catalog_hash, publication):
    contract = read(DELTA)["service_input"]
    leaf = contract["logo_leaf"]
    catalog = ASSET_PACK / "service-catalog.sqlite3"
    if digest(catalog) != catalog_hash:
        raise ValueError("素材目录不是所指定的固定件")
    sys.path.insert(0, str(ASSET_PACK))
    from service_library import Library
    from PIL import Image

    with Library(ASSET_PACK) as library:
        entry = library.resolve(leaf["call_key"])
        assert (entry["binding_key"], entry["asset_key"], entry["canonical_id"], entry["source"],
                entry["scene"], entry["original_use_id"]) == (
                    leaf["call_key"], leaf["asset_key"], leaf["expected_canonical_id"], "OTA", "24_5b", None)
        alias = library.source_alias("OTA", leaf["asset_key"])
        assert alias["raw_sha256"] == leaf["original_sha256"]
        assert entry["site"] == {"coordinate": "SR_DAT_LINE", "offset": leaf["datum"]["line"]}
        facts = entry["original_request_and_gate"]["native_recipe_line"]
        assert facts["source_bytes"] == leaf["datum"]["bytes_half_open"] and facts["command"] == "gtext"
        assert facts["original_name"] == leaf["datum"]["raw_operands"][2]
        assert entry["geometry"]["native_size"] == leaf["raster_size"]
        assert entry["geometry"]["elg_origin"] == leaf["elg_sheet_origin"]

        coordinates = [["groups", i, "file"] for i in range(24)] + [["rows", 156, "file"], ["background"], ["bgm"]]
        fields = []
        for suffix in coordinates:
            locator = ["24_5b", "original_program", *suffix]
            value = library.field("ota-story-credits", locator)
            fields.append({"locator": locator, "call_key": value["binding_key"], "canonical_id": value["canonical_id"],
                           "original_use_id": value["original_use_id"], "dispatch_mode": value["dispatch_mode"]})
        assert fields[-3]["call_key"] == leaf["call_key"]
        assert [item["original_use_id"] for item in fields[-2:]] == [contract["original_bg_use_id"], contract["original_bgm_use_id"]]
        assert fields[-1]["dispatch_mode"] == "reuse_existing_original_audio_request_no_new_play"
        data = library.resolve("service:OTA:24_5b:10467:sr.dat:load")
        assert data["canonical_id"] == "file-sha256-" + contract["native_call"]["data_sha256"]
        assert len(entry["parts"]) == 1 and entry["parts"][0]["part"] == "main"
        part = entry["parts"][0]
        assert digest(part["path"]) == part["sha256"]
        with Image.open(part["path"]) as image, image.convert("RGBA") as pixels:
            assert list(pixels.size) == leaf["raster_size"]
            assert sha256(pixels.tobytes()).hexdigest() == leaf["rgba_sha256"]
        field = {**part, "path": part["path"].relative_to(WORKSPACE).as_posix()}
        return {
            "status": "bound_frozen_asset_candidate",
            "call_key": entry["binding_key"], "asset_key": entry["asset_key"],
            "canonical_id": entry["canonical_id"], "original_sha256": alias["raw_sha256"],
            "rgba_sha256": leaf["rgba_sha256"], "raster_size": leaf["raster_size"],
            "binding_record": {key: value for key, value in entry.items() if key != "parts"},
            "whole_service_fields": fields, "source_datum_call_key": data["binding_key"],
            "entity": field, "candidate": ASSET_PACK.name,
            "catalog": {"path": catalog.relative_to(WORKSPACE).as_posix(), "sha256": catalog_hash},
            "candidate_publication": {"path": publication.relative_to(WORKSPACE).as_posix(),
                                      "sha256": digest(publication)},
            "asset_reader": {"path": (ASSET_PACK / "service_library.py").relative_to(WORKSPACE).as_posix(),
                             "sha256": digest(ASSET_PACK / "service_library.py")},
        }


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--catalog-sha256")
    cli.add_argument("--publication", type=Path)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    if args.verify:
        old = read(ASSET)
        data = binding(old["catalog"]["sha256"], WORKSPACE / old["candidate_publication"]["path"])
    else:
        if args.catalog_sha256 is None or args.publication is None:
            cli.error("发布绑定需素材 owner 的固定目录 SHA 与发布回执")
        data = binding(args.catalog_sha256, args.publication.resolve())
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.verify:
        assert ASSET.read_bytes() == payload
    else:
        with ASSET.open("xb") as handle:
            handle.write(payload)
    print(sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
