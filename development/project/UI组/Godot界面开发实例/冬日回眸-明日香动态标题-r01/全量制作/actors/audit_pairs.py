"""Dry-run the gallery's same-pose registration gate against approved rows.
No engine, art access or file writes. The output describes data, not rendering.
"""
import collections
import hashlib
import itertools
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent / "project" / "motion"
LIMIT_PX = 3.5


def read(name):
    raw = (ROOT / name / "index.json").read_bytes()
    rows = json.loads(raw)["portraits"]
    approved = {r["id"]: r for r in rows if r.get("eligible") is True}
    if len(approved) != len(rows):
        raise ValueError(f"{name} has duplicate or ineligible profiles")
    return approved, hashlib.sha256(raw).hexdigest()


def anchor(row, key):
    data = row["body"]
    return tuple((a - b) * data["scale"] for a, b in zip(data[key], data["pivot"]))


def face_area(row):
    face = row.get("facial", {})
    boxes = [face.get("mouth", {}).get("rect", ())]
    for eye in face.get("eyes", ()):
        boxes.extend((eye.get("rect", ()), eye.get("brow", ())))
    return any(len(box) == 4 and box[2] > 0 and box[3] > 0 for box in boxes)


def report():
    profiles, profile_hash = read("portraits")
    catalog, catalog_hash = read("catalog")
    groups = collections.defaultdict(list)
    statics = {}
    for key, row in catalog.items():
        data = profiles.get(key, row)
        body = data.get("body", {})
        if row.get("quality") == "static" or data.get("quality") == "static":
            statics[key] = "static_profile"
        elif not body or body.get("size") != row.get("size"):
            statics[key] = "unregistered_body"
        group = tuple(data.get(k, row.get(k, "")) for k in ("actor", "outfit", "pose_id", "camera"))
        if not all(group[:3]):
            raise ValueError(f"Missing group identity for {key}")
        groups[group].append(data)
    uncovered = []
    max_delta = 0.0
    pairs = 0
    for group, members in groups.items():
        for a, b in itertools.combinations(members, 2):
            pairs += 1
            aid, bid = a["id"], b["id"]
            if aid in statics or bid in statics:
                reason = "static"
            elif not face_area(a) or not face_area(b):
                reason = "empty_facial_region"
            else:
                delta = max(math.dist(anchor(a, key), anchor(b, key)) for key in ("head", "neck"))
                max_delta = max(max_delta, delta)
                if delta <= LIMIT_PX:
                    continue
                reason = f"joint_delta_{delta:.4f}px"
            uncovered.append([aid, bid, reason])
    return {
        "catalog_sha256": catalog_hash,
        "profiles_sha256": profile_hash,
        "rows": len(catalog),
        "characters": len({r["character_id"] for r in catalog.values()}),
        "camera_counts": collections.Counter(g[-1] for g, members in groups.items() for _ in members),
        "pose_camera_groups": len(groups),
        "unordered_pairs": pairs,
        "face_transitions": pairs - len(uncovered),
        "complete_cuts": uncovered,
        "max_checked_joint_delta_px": max_delta,
        "static_rows": statics,
        "catalog_only": sorted(catalog.keys() - profiles.keys()),
        "profiles_only": sorted(profiles.keys() - catalog.keys()),
    }


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, indent=2))
