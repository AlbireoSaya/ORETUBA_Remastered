"""Admit the exact tested Windows r21 PNG closure into the permanent pool."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from 成对组包实测版 import NP, PRELUDE, PRELUDE_TITLE, PUBLIC, checked_tables
from 图像闭包 import LIB, INPUT, RELEASES, digest, hard_link, identity, load, open_plan, real_dirs, real_relative, verify_hash, verify_png

PCK = "b3bea334a33592c874b549487d74fa3447f9cbc9bf666ed52333ccfc5b2b2130"
IMAGE = "8cbceeea04b7ceba6ff9d908e8992bc0322ec1e7dada14435d2a23af418f8f07"
PLAN = "ff998119addb080d40725e33ae46741eedb49f981216a3645c18917b0b1e939d"
WINDOWS = INPUT / "MIY02A与AKI02共同r13增量-r01/windows"
SIGNED = INPUT / "联合投影-r21-MIY02A-AKI02-隔离-r01"
SEED = RELEASES / "r21-实物入库回执.json"
SE = "3d0051e17d4d14a24d260eec43f28c35ed2c5fdfceff7d52a21132d260a99bb9"
SEED_AUDIO = RELEASES / "r21-Prelude-SE768入库回执.json"
SEED_SHA = "8e6d3061fa40ea47e4faa593c4788267e7705aa059aaf5d8215325813f0a8787"
SEED_AUDIO_SHA = "d93fc1754b992033ae68c7fae145d8e1b7e49fd4f01cd0e093b95e60f692baa0"
SIGNED_R22 = INPUT / "联合投影-r22-OT14A-隔离-r01"
VARIANTS = {
    "r21": (SIGNED, "r21-ready-for-isolated-source-composition.json", "a34e2bdcb6fab2e800c5bbc0db8722f77e8cdc8588a6f8e58d27f4bfd429221b"),
    "r22": (SIGNED_R22, "r22-ready-for-isolated-source-composition.json", "b5519430376a48b0797e9f24b93ce88f784c60863ea227a7e52da0cfa86c64a4"),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def inventory(folder):
    real_dirs(folder)
    files = set()
    for prefix in folder.iterdir():
        if prefix.is_junction() or prefix.is_symlink() or not prefix.is_dir():
            raise ValueError(f"Nonphysical pool bucket: {prefix}")
        for f in prefix.iterdir():
            if f.is_symlink() or f.is_junction() or not f.is_file():
                raise ValueError(f"Nonphysical payload {f}")
            if f.suffix.lower() == ".png":
                require(f.suffix == ".png" and prefix.name == f.stem[:2] and len(f.stem) == 64,
                        f"Unexpected PNG outside the canonical address form: {f}")
                files.add(f)
    return files


def pinned_inputs():
    real_dirs(WINDOWS)
    verify_hash(WINDOWS / "Wingless.pck", PCK)
    native = WINDOWS / "formal_data/image-library"
    real_dirs(native)
    objects, meta = open_plan(native / "index.json", SIGNED / "image-library/portable-objects-plan.json", IMAGE, PLAN)
    require(len(objects) == 4082 and sum(row["bytes"] for row in objects.values()) == 4408773585,
            "Wrong fixed r21 image population")
    require(inventory(native / "objects") == {native / real_relative(r["path"]) for r in objects.values()},
            "Windows image population differs from the approved 4082")
    return native, objects, meta


def save_exclusive(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        stream.write("\n")


def seed():
    require(not SEED.exists(), f"Frozen seed receipt exists: {SEED}")
    native, rows, _ = pinned_inputs()
    pool = LIB / "objects"
    before = inventory(pool)
    history_only = before - {LIB / real_relative(row["path"]) for row in rows.values()}
    historical_ids = {f: (identity(f), f.stat().st_size) for f in history_only}
    planned = []
    reused = Counter()
    for count, (sha, row) in enumerate(rows.items(), start=1):
        rel = real_relative(row["path"])
        origin, target = native / rel, LIB / rel
        real_dirs(target.parent)
        require(target.parent.is_dir() and target.parent.stat().st_dev == origin.stat().st_dev,
                f"Destination bucket must be a same-volume physical directory: {target.parent}")
        if target in before:
            verify_png(target, row, full=True)
            identical_file = identity(origin) == identity(target)
            verify_png(origin, row, full=not identical_file)
            reused["same_windows_file_record" if identical_file else "equal_bytes_different_file_record"] += 1
        else:
            require(not target.exists() and not target.is_symlink(), f"Refusing to replace an existing pool entry: {target}")
            verify_png(origin, row, full=True)
            planned.append((sha, row, origin, target))
        if count % 500 == 0:
            print(f"Checked {count} fixed Windows image addresses", flush=True)
    require((len(before), sum(reused.values()), len(planned), sum(row["bytes"] for _,row,_,_ in planned))
            == (4724, 3374, 708, 160221754), "Permanent pool preimage disagrees with the recorded gap")
    receipt_rows = []
    for sha, row, origin, target in planned:
        hard_link(origin, target)
        verify_png(target, row, full=True)
        receipt_rows.append({"file": row["path"], "sha256": sha, "bytes": row["bytes"],
                             "raster_size": row["raster_size"], "shares_windows_file_record": True})
    after = inventory(pool)
    require(after == before | {p[3] for p in planned} and
            historical_ids == {f: (identity(f), f.stat().st_size) for f in history_only}, "Historical pool objects changed")
    data = {"schema": "wingless-tested-image-pool-append/1", "source_pck_sha256": PCK,
            "source_index_sha256": IMAGE, "source_plan_sha256": PLAN,
            "canonical_store": "六源运行库/objects", "active_png_checked_with_sha_length_ihdr": len(rows),
            "old_pool_png_preserved": len(before), "historical_not_in_r21_kept": len(history_only),
            "pool_png_after": len(after), "reused": dict(reused), "new_hardlinks": len(planned),
            "new_payload_bytes_logically_linked": sum(x["bytes"] for x in receipt_rows), "payload_bytes_copied": 0,
            "added": receipt_rows, "catalog_or_current_modified": False, "player_release_changed": False}
    save_exclusive(SEED, data)
    return {k: v for k, v in data.items() if k != "added"} | {"receipt_sha256": digest(SEED)}


def seed_audio():
    media_uri = f"media/3d/{SE}.ogg"
    real_dirs(WINDOWS)
    verify_hash(WINDOWS / "Wingless.pck", PCK)
    observed = WINDOWS / "formal_data" / media_uri
    source = SIGNED / "formal_data_overlay" / media_uri
    target = LIB / f"objects/3d/{SE}.ogg"
    real_dirs(source.parent)
    real_dirs(target.parent)
    require(identity(observed) == identity(source), "The frozen Windows lookup uses a different file record for SE768")
    verify_hash(source, SE)
    require(source.stat().st_size == 189763 and source.stat().st_dev == target.parent.stat().st_dev,
            "Wrong original SE768 source or destination volume")
    with source.open("rb") as stream:
        require(stream.read(4) == b"OggS", "Wrong source format for SE768")
    if SEED_AUDIO.exists():
        verify_hash(target, SE)
        require(identity(target) == identity(source), "Permanent sound is no longer the admitted file record")
        data = load(SEED_AUDIO)
        return {**data, "receipt_sha256": digest(SEED_AUDIO)}
    require(not target.exists() and not target.is_symlink(), "The SE768 address is already owned")
    hard_link(source, target)
    verify_hash(target, SE)
    data = {"schema": "wingless-exact-audio-pool-append/1", "asset": "Prelude:SE.LPK/se768.ogg",
            "source_pck_sha256": PCK, "sha256": SE, "bytes": 189763,
            "permanent_path": target.relative_to(LIB).as_posix(), "windows_path": f"formal_data/{media_uri}",
            "created_hardlink": True, "payload_bytes_copied": 0, "runtime_dispatch_or_audio_test_not_part_of_admission": True}
    save_exclusive(SEED_AUDIO, data)
    return {**data, "receipt_sha256": digest(SEED_AUDIO)}


def fixed_pairs(version):
    signed, name, ready_sha = VARIANTS[version]
    real_dirs(signed)
    verify_hash(signed / name, ready_sha)
    return signed, ready_sha, load(signed / name)


def image_metadata(root):
    for child in root.glob("*.json"):
        yield child
    yield from (root / "scenes").glob("*.json")


def listed_sources(version, signed, ready):
    pair = ready["pair"]
    sources = {}
    win_formal = WINDOWS / "formal_data"
    for folder in (PUBLIC, PRELUDE):
        current = WINDOWS / folder
        real_dirs(current)
        for f in image_metadata(current):
            rel = f.relative_to(WINDOWS)
            sources[rel] = f
    require(sum(p.is_relative_to(PUBLIC) for p in sources) == 774 and sum(p.is_relative_to(PRELUDE) for p in sources) == 65,
            "The tested Windows sidecar population changed")

    # The registry validates Prelude closure. The Windows player uses its 62
    # exact shards and the title/finish leaves, not this inventory file.
    registry = signed / PRELUDE.name / "runtime-objects.json"
    sources[PRELUDE / registry.name] = registry
    if version == "r22":
        spec = ready["ot_14a"]["scene_file"]
        require(spec["scene"] == "s04_14a.sob", "Wrong r22 public delta")
        for rel in (Path("index.json"), real_relative(spec["file"])):
            sources[PUBLIC / rel] = signed / PUBLIC.name / rel
        for name in ("index.json", "title-logo-shared-view.json"):
            sources[PRELUDE / name] = signed / PRELUDE.name / name
        sources[PRELUDE / pair["prelude_runtime"]["file"]] = signed / pair["prelude_runtime"]["file"]

    for f in win_formal.glob("presentation-*.json"):
        sources[f.relative_to(WINDOWS)] = f
    np_index = signed / NP
    verify_hash(np_index, pair["np"][1])
    require(identity(np_index) == identity(WINDOWS / NP), "Wrong tested NP lookup")
    sources[NP] = np_index

    overlay = signed / "formal_data_overlay"
    approved_r22_changes = {PRELUDE_TITLE, Path("formal_data/presentation-ot-14a-eye-r01.json")}
    seen = set()
    for f in sorted(overlay.rglob("*")):
        if not f.is_file() or f.is_relative_to(overlay / "media"):
            continue
        relative = Path("formal_data") / f.relative_to(overlay)
        if version == "r22" and relative in approved_r22_changes:
            sources[relative] = f
            seen.add(relative)
        else:
            existing = WINDOWS / relative
            verify_hash(existing, digest(f))
            sources[relative] = existing
    if version == "r22":
        require(seen == approved_r22_changes, "Both r22 auxiliary replacements are required")
    else:
        require(not seen, "r21 acquired an untested runtime layer")
    verify_hash(sources[PRELUDE_TITLE], pair["prelude_title"]["sha256"])
    return sources


def freeze(version):
    target = RELEASES / version
    require(not target.exists() and not target.is_junction() and not target.is_symlink(), f"Fixed pair already exists: {target}")
    real_dirs(RELEASES)
    verify_hash(SEED, SEED_SHA)
    verify_hash(SEED_AUDIO, SEED_AUDIO_SHA)
    verify_hash(WINDOWS / "Wingless.pck", PCK)
    signed, receipt_sha, admission = fixed_pairs(version)
    data_sources = listed_sources(version, signed, admission)
    pair = admission["pair"]
    require(pair["portable"]["sha256"] == PLAN, "This variant must share the exact tested 4082-PNG plan")
    plan_path = signed / PUBLIC.name / "portable-objects-plan.json"
    verify_hash(plan_path, PLAN)
    hashes = {}
    for path, source in sorted(data_sources.items()):
        real_dirs(source.parent)
        require(not source.is_symlink(), f"Unexpected linked sidecar source: {source}")
        hashes[path.as_posix()] = digest(source)
    scope = "tested_r21_image_and_source_companions" if version == "r21" else "r22_audited_14A_data_with_r21_identical_tested_payloads"
    variant = {"schema": "wingless-tested-window-image-pair/1", "version": version, "scope": scope,
               "source_windows_baseline_pck_sha256": PCK, "source_matching_admission_sha256": receipt_sha,
               "seed_images_sha256": SEED_SHA, "seed_exact_sound_sha256": SEED_AUDIO_SHA,
               "index_sha256": pair["library"]["sha256"], "plan_sha256": PLAN,
               "prelude_index_sha256": pair["prelude"]["sha256"], "portable_objects": 4082,
               "metadata": hashes, "activation": False, "development_current_changed": False,
               "needs_programme_pair": ["PC and history", "NP", "AKI and MIY", "actual Prelude title", "fixed chapter recipe"],
               "exact_audio_additions": {f"formal_data/media/3d/{SE}.ogg": {"sha256": SE, "object": f"objects/3d/{SE}.ogg", "bytes": 189763}},
               "runtime_donors_are_permanent_only": True}
    if version == "r22":
        variant["ot_14a"] = admission["ot_14a"]
        require(hashes["formal_data/presentation-ot-14a-eye-r01.json"] == admission["ot_14a"]["production_leaf"]["sha256"],
                "Wrong audited 14A chapter recipe")
    with TemporaryDirectory(prefix="formal-pair-r21-", dir=RELEASES) as tmp:
        stage = Path(tmp) / version
        hard_link(plan_path, stage / "portable-objects-plan.json")
        for rel, source in data_sources.items():
            hard_link(source, stage / "metadata" / rel)
        objects, paths = checked_tables(stage, variant)
        require(len(objects) == 4082 and len(paths) == len(data_sources), "Incomplete fixed archive")
        for record in objects.values():
            verify_png(LIB / real_relative(record["path"]), record)
        save_exclusive(stage / "paired-snapshot.json", variant)
        stage.rename(target)
    return {"version": version, "scope": scope, "registry": target.name, "manifest_file": "paired-snapshot.json",
            "manifest_sha256": digest(target / "paired-snapshot.json"), "images": 4082, "metadata": len(data_sources), "payload_bytes_copied": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("seed", "seed-audio", "freeze-r21", "freeze-r22"))
    args = parser.parse_args()
    if args.mode == "seed":
        result = seed()
    elif args.mode == "seed-audio":
        result = seed_audio()
    else:
        result = freeze(args.mode.removeprefix("freeze-"))
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
