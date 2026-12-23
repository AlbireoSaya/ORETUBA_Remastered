"""Check or admit the Prelude chapter cards from the fixed Windows r27 package."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from PIL import Image


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[1]
PACK_SHA = "6af3058ad7d7c5a00ae532740aa028abaf9a521acec6b3b9570b394d19412154"
PUBLIC_SHA = "05b823b777097387e22777ed252383600ee0ea77f0b0edfb3feb544e59faa98e"
BASE_SHA = "2dda6d9a09181a209eca6982bc84dffc73dea688c46d9f8f52e09c420320b874"
CARD_SHA = "4a3657bde1de664759aaa27091244febabff171b6afb80e4d6241966b44ffa88"
EXTENSION_SHA = "10ff73cbb04fe3079f53c283bd5781ba3babd707930652ec3ef71243623263c3"
RECEIPT = HERE / "眼幕运行对象.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path, expected):
    assert digest(path) == expected, path
    return json.loads(path.read_bytes())


def canonical(root, row, windows_donor=False):
    sha = row["sha256"]
    assert len(sha) == 64 and bytes.fromhex(sha).hex() == sha, row
    assert row["path"] == f"objects/{sha[:2]}/{sha}.png", row
    path = root / row["path"]
    if windows_donor:
        # The fixed verification package uses junctions for existing read-only buckets.
        assert path.resolve(strict=True).is_relative_to(LIBRARY.parents[4].resolve()), path
        return path
    assert path.resolve().is_relative_to(root.resolve()), path
    for item in (path, *path.parents):
        if item == root:
            break
        assert not item.is_symlink() and not item.is_junction(), item
    return path


def check_picture(path, row):
    assert path.stat().st_size == row["bytes"] and digest(path) == row["sha256"], path
    with Image.open(path) as image:
        assert image.format == "PNG" and getattr(image, "n_frames", 1) == 1, path
        rgba = hashlib.sha256(image.convert("RGBA").tobytes()).hexdigest()
        for use in row["uses"]:
            assert list(image.size) == use["geometry"]["native_size"] and rgba == use["rgba_sha256"], path


def admit(pack):
    library = pack / "formal_data/image-library"
    actual_sha = digest(pack / "Wingless.pck")
    assert actual_sha == PACK_SHA
    pinned(library / "index.json", PUBLIC_SHA)
    base = pinned(library / "portable-objects-plan.json", BASE_SHA)
    extra = pinned(library / "r27-prelude-eye-objects.json", EXTENSION_SHA)
    card = pinned(pack / "formal_data" / extra["chapter_card_contract"]["path"], CARD_SHA)
    assert card["schema"] == "wingless-prelude-long-eye/1" and card["archive"]["name"] == "SYS.LPK"
    assert extra["base_index_sha256"] == PUBLIC_SHA and extra["base_portable_plan_sha256"] == BASE_SHA
    contract_uses = {(child, role): row for child, plan in card["children"].items()
                     for role, row in plan["slots"].items()}
    expected_base = {row["sha256"]: row for row in base["objects"]}
    assert len(expected_base) == extra["base_objects"] == 4059
    assert len(extra["objects"]) == 11 and len(contract_uses) == 12
    assert len(expected_base.keys() | {row["sha256"] for row in extra["objects"]}) == extra["physical_union"] == 4068
    pairs = []
    for row in extra["objects"]:
        source = canonical(library, row, windows_donor=True)
        target = canonical(LIBRARY, row)
        check_picture(source, row)
        for use in row["uses"]:
            slot = contract_uses.pop((use["child"], use["role"]))
            assert slot["sha256"] == row["sha256"] and slot["key"] == use["member"]
            assert all(slot[k] == use[k] for k in ("geometry", "source_elg_sha256", "rgba_sha256"))
        assert row["also_in_base_objects_plan"] == (row["sha256"] in expected_base)
        if row["also_in_base_objects_plan"] or target.exists():
            check_picture(target, row)
        pairs.append((row, source, target))
    assert not contract_uses
    assert sum(row["also_in_base_objects_plan"] for row, _, _ in pairs) == 2
    union = {r["sha256"]: r for r in (*base["objects"], *extra["objects"])}
    missing = []
    for sha, row in union.items():
        target = canonical(LIBRARY, row)
        if not target.is_file() or target.stat().st_size != row["bytes"]:
            missing.append(sha)
    assert set(missing).issubset({row["sha256"] for row, _, _ in pairs if not row["also_in_base_objects_plan"]}), missing
    appended = []
    for row, source, target in pairs:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(source, target)
            assert target.samefile(source), target
            appended.append(row)
        check_picture(target, row)
    assert all(canonical(LIBRARY, r).stat().st_size == r["bytes"] for r in union.values())
    result = {
        "schema": "wingless-r27-prelude-chapter-card-permanent-input/1",
        "path_base": "六源运行库",
        "source_windows_pck_sha256": actual_sha,
        "public_index_sha256": PUBLIC_SHA,
        "portable_base_plan_sha256": BASE_SHA,
        "supplement_sha256": EXTENSION_SHA,
        "chapter_card_contract": extra["chapter_card_contract"],
        "base_object_count": 4059,
        "physical_union_count": 4068,
        "source_use_count": 12,
        "canonical_size_and_path_union_checked": 4068,
        "objects": extra["objects"],
        "matched_existing_name_objects": 2,
        "canonical_additions": 9,
        "added_hardlinks_this_run": len(appended),
        "added_logical_bytes_this_run": sum(r["bytes"] for r in appended),
        "physical_copy_bytes": 0,
        "current_switch": False,
    }
    if not RECEIPT.exists():
        with RECEIPT.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
    else:
        original = json.loads(RECEIPT.read_bytes())
        keys = set(result) - {"added_hardlinks_this_run", "added_logical_bytes_this_run"}
        assert all(original[key] == result[key] for key in keys)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--windows", type=Path, help="fixed Windows r27 root; omit for offline library readback")
    opts = args.parse_args()
    if opts.windows is not None:
        admit(opts.windows.resolve())
    receipt = json.loads(RECEIPT.read_bytes())
    for row in receipt["objects"]:
        check_picture(canonical(LIBRARY, row), row)
    print(f"{digest(RECEIPT)}  {RECEIPT.name}  {len(receipt['objects'])} PNG / {receipt['source_use_count']} source uses")


if __name__ == "__main__":
    main()
