"""Verify r02 scene semantics, recording counts, and all fixed jump paths."""

from __future__ import annotations

import json
import hashlib
from pathlib import Path

from original_evidence_api import OriginalEvidenceIndex

HERE = Path(__file__).resolve().parent


def main() -> None:
    index = OriginalEvidenceIndex(HERE)
    assert index.version_manifest is not None
    assert hashlib.sha256((HERE / "original_evidence_api.py").read_bytes()).hexdigest() == \
        index.version_manifest["api_sha256"]
    assert hashlib.sha256((HERE / "build_r02_metadata.py").read_bytes()).hexdigest() == \
        index.version_manifest["builder_sha256"]
    assert len(index.rows) == index.version_manifest["record_count"] == 1445
    counts = index.recording_summary()
    assert counts["unique_recording_ids_in_inventory"] == 21
    assert counts["unique_physical_recordings_in_inventory"] == 21
    assert counts["unique_recording_ids_referenced_by_rows"] == 13
    assert counts["unique_physical_recordings_referenced"] == 13
    assert counts["rows_with_recording_reference"] == 1374
    assert len(counts["unreferenced_recording_ids"]) == 8
    assert not counts["missing_referenced_recording_ids"]

    legacy_any = index.query(source="NP", scene="a04_a4", jumpable_only=True,
                             exact_anchor_only=True)
    exact_no_anchor = index.query(source="NP", scene="a04_a4", scene_match="exact",
                                  jumpable_only=True)
    candidate_no_anchor = index.query(source="NP", scene="a04_a4", scene_match="candidate",
                                      jumpable_only=True)
    assert len(legacy_any) == len(candidate_no_anchor) == 9
    assert len(exact_no_anchor) == 0
    assert all(row.get("scene_id") and row["scene_id"].casefold() == "a04_a4"
               for row in exact_no_anchor)
    assert all(row.get("scene_id") is None for row in candidate_no_anchor)
    assert all(row.get("matched_scene_relations") == ["candidate"] for row in candidate_no_anchor)
    inventory = index.scene_inventory(source="NP")
    a04_a4 = [item for item in inventory if item["scene_id"] == "a04_a4"]
    assert {(item["scene_relation"], item["jumpable_points"]) for item in a04_a4} == {
        ("candidate", 9), ("exact", 0)
    }

    jumpable = [row for row in index.rows if row.get("jumpable")]
    physical_paths = set()
    for row in jumpable:
        spec = index.jump_spec(row)
        assert Path(spec["recording_path"]).is_file()
        physical_paths.add(Path(spec["recording_path"]).resolve().as_posix().casefold())
    assert len(jumpable) == 1374
    assert len(physical_paths) == 13

    ot = index.query(source="OT", scene="s01_01a", anchor="line-13",
                     point_kind="caption", jumpable_only=True)
    assert [row["record_id"] for row in ot] == ["OT:000001"]
    summary = index.coverage_summary()
    assert summary["all"]["unique_physical_recordings_in_inventory"] == 21
    assert summary["all"]["unique_physical_recordings_referenced"] == 13
    assert summary["scene_relation_coverage"]["NP"]["candidate_scene_count"] == 11

    result = {"status": "self_check_passed", "records": len(index.rows),
              "source_index_sha256": index.index_sha256,
              "jumpable_rows_checked": len(jumpable),
              "physical_paths_resolved": len(physical_paths),
              "exact_a04_a4_jumpable": len(exact_no_anchor),
              "candidate_a04_a4_jumpable": len(candidate_no_anchor),
              "recording_counts": counts}
    (HERE / "verification-r02.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
