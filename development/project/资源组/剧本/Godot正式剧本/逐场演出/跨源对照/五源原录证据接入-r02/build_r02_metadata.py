"""Rebuild r02 query metadata from fixed r01 data without copying the index."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from original_evidence_api import OriginalEvidenceIndex

HERE = Path(__file__).resolve().parent
R01 = HERE.parent / "五源原录证据接入-r01"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    index = OriginalEvidenceIndex(HERE, load_version_metadata=False)
    coverage = index.coverage_summary()
    coverage.update({
        "source_index_path": "../五源原录证据接入-r01/原录证据-r01.jsonl",
        "source_index_sha256": index.index_sha256,
        "source_manifest_path": "../五源原录证据接入-r01/manifest-r01.json",
        "source_manifest_sha256": index.source_manifest_sha256,
        "source_coverage_path": "../五源原录证据接入-r01/coverage-r01.json",
        "source_coverage_sha256": sha(R01 / "coverage-r01.json"),
    })
    coverage_path = HERE / "coverage-r02.json"
    write_json(coverage_path, coverage)
    manifest = {
        "schema": "five-source-original-recording-evidence-overlay/2",
        "version": "r02",
        "status": "candidate_pending_independent_review",
        "source_package": "../五源原录证据接入-r01",
        "source_index_path": "../五源原录证据接入-r01/原录证据-r01.jsonl",
        "source_index_sha256": index.index_sha256,
        "source_manifest_path": "../五源原录证据接入-r01/manifest-r01.json",
        "source_manifest_sha256": index.source_manifest_sha256,
        "coverage_path": "coverage-r02.json",
        "coverage_sha256": sha(coverage_path),
        "api_path": "original_evidence_api.py",
        "api_sha256": sha(HERE / "original_evidence_api.py"),
        "builder_path": "build_r02_metadata.py",
        "builder_sha256": sha(HERE / "build_r02_metadata.py"),
        "record_count": len(index.rows),
        "recordings": index.recording_summary(),
        "media_files_copied": 0,
        "frame_images_copied": 0,
    }
    write_json(HERE / "manifest-r02.json", manifest)
    print(json.dumps({"status": "metadata_built", "records": len(index.rows),
                      "recordings": manifest["recordings"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
