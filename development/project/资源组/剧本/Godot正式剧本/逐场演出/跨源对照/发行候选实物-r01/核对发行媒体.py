"""Read the portable directory as a player receives it. Write no media files."""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def audit(package):
    media = package / "formal_data" / "media"
    paths_by_name = defaultdict(list)
    image_paths = defaultdict(list)
    suffix_counts = defaultdict(int)
    files = sorted(p for p in media.rglob("*") if p.is_file())
    for path in files:
        suffix_counts[path.suffix.lower()] += 1
        paths_by_name[path.stem].append(path)

    def local(path):
        return path.relative_to(package).as_posix()

    repeated_files = []
    extra_bytes = 0
    image_count = 0
    for expected, paths in paths_by_name.items():
        first = paths[0]
        if len(paths) > 1:
            if any(sha256(p.read_bytes()) != expected for p in paths):
                raise ValueError(f"Unexpected contents in {paths}")
            extra_bytes += first.stat().st_size * (len(paths) - 1)
            repeated_files.append({
                "sha256": expected, "file_bytes": first.stat().st_size,
                "disk_file_ids": len({(p.stat().st_dev, p.stat().st_ino) for p in paths}),
                "paths": list(map(local, paths)),
            })
        if first.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            continue
        image_count += 1
        if sha256(first.read_bytes()) != expected:
            raise ValueError(f"Image SHA-256 differs from filename: {first}")
        with Image.open(first) as source:
            if getattr(source, "n_frames", 1) != 1:
                raise ValueError(f"Multi-frame image needs a separate comparison: {first}")
            pixels = source.convert("RGBA")
            key = (*pixels.size, sha256(pixels.tobytes()))
            image_paths[key].append({
                "file_sha256": expected, "file_bytes": first.stat().st_size,
                "paths": list(map(local, paths)),
            })

    equal_rasters = [
        {"width": key[0], "height": key[1], "rgba_sha256": key[2], "files": variants}
        for key, variants in sorted(image_paths.items()) if len(variants) > 1
    ]
    return {
        "candidate": package.name,
        "pck_sha256": sha256((package / "Wingless.pck").read_bytes()),
        "formal_data_assembly_sha256": sha256((package / "formal_data/formal-data-assembly.json").read_bytes()),
        "media_path_count": len(files), "path_counts_by_extension": dict(suffix_counts),
        "verified_distinct_image_files": image_count,
        "same_file_multiple_path_groups": repeated_files,
        "extra_file_paths": sum(len(row["paths"]) - 1 for row in repeated_files),
        "extra_payload_bytes_if_paths_copied_separately": extra_bytes,
        "distinct_image_files_with_equal_full_canvas_rgba": equal_rasters,
        "evidence_scope": "Packaged path aliases and decoded static image identity. "
                          "Per-use geometry, render state and old-save lookups require their own checks.",
    }


if __name__ == "__main__":
    result = audit(Path(sys.argv[1]).resolve())
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    output = Path(sys.argv[2])
    if "--verify" in sys.argv[3:]:
        if output.read_bytes() != encoded.encode("utf-8"):
            raise SystemExit("Stored findings differ from this package")
    else:
        with output.open("x", encoding="utf-8", newline="\n") as target:
            target.write(encoded)
    print(result["media_path_count"], result["extra_file_paths"], result["verified_distinct_image_files"],
          len(result["distinct_image_files_with_equal_full_canvas_rgba"]))
