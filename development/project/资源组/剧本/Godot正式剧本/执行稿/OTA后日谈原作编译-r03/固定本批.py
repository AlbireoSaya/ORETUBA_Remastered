"""Freeze and verify the r03 staff fix without copying the twenty-scene baseline."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from 读取生效路线 import ASSET, DELTA, HERE, WORKSPACE, read
from 复核差量 import verify


REVIEW = WORKSPACE / "工程记录/2026-11-28_对于OTA最终篇原作路线编译r02的独立审查.md"
REVIEW_SHA = "15cb278abb77014f670c078fd2fce30698229d1d8d2134e414d4b32db589edae"
OLD = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-3220-gallery")
LINKS = {
    "presentation-r03/logo-original.json": "2dcc574350e1a681897627be7a19e3bfad585bf3e7be8a7784bb6e28fa4b72f8",
    "presentation-r03/original-layout.json": "3c31356caf0bcc2375b81c8977926a5971f52902fb4e964d45eea8ba12939f56",
}
OUTPUTS = ("职员表原服务差量.json", "原职员表父端口.json", "素材联签.json", "差量复核.json", "README.md")
VERIFIERS = ("读取生效路线.py", "取原父端口.py", "联签素材.py", "复核差量.py", "固定本批.py")


def hash_raw(path):
    return sha256(path.read_bytes()).hexdigest()


def stamped(path, expected=None):
    value = hash_raw(path)
    if expected and expected != value:
        raise ValueError(f"固定件指纹不符 {path}")
    name = path.relative_to(WORKSPACE) if path.is_relative_to(WORKSPACE) else path
    return {"path": name.as_posix(), "sha256": value}


def manifest():
    typed = verify()
    recorded = read(HERE / "差量复核.json")
    if json.dumps(typed, ensure_ascii=False, sort_keys=True) != json.dumps(recorded, ensure_ascii=False, sort_keys=True):
        raise ValueError("离线复算回执与实际检查不符")
    assert typed["leaf_status"] == "bound_frozen_asset_candidate"
    delta = read(DELTA)
    names = delta["service_input"]["program_source_ref"]
    source = read(ASSET)
    return {
        "version": "ota-native-route-r03",
        "base_twenty_scene_route": delta["base"],
        "independent_r02_review": stamped(REVIEW, REVIEW_SHA),
        "used_frozen_service_program": stamped(WORKSPACE / names["frozen_relative"], names["sha256"]),
        "actual_build16_service_baseline": {"path": names["installed_relative"], "sha256": names["sha256"]},
        "original_layout_evidence": [stamped(OLD / name, checksum) for name, checksum in LINKS.items()],
        "asset_candidate": {key: source[key] for key in ("candidate", "catalog", "candidate_publication", "asset_reader")},
        "outputs": {name: hash_raw(HERE / name) for name in OUTPUTS},
        "verifiers": [stamped(HERE / name) for name in VERIFIERS],
    }


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    path = HERE / "固定回执.json"
    payload = (json.dumps(manifest(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.verify:
        assert path.read_bytes() == payload
    else:
        with path.open("xb") as handle:
            handle.write(payload)
    print(sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
