"""Verify the original-anchor round trip and the fixed evidence projection."""

import argparse
import json

import reader_server as reader


def verify():
    rows = reader.previous.load_current()
    evidence = reader.load_evidence(rows)
    row = rows[reader.R01D]
    current = reader.scene_contract(row)
    historical = reader.scene_contract(row, reader.HISTORICAL_PATHS[reader.R01D])
    assert current["scene"] == historical["scene"]
    assert reader.resolve(current, "tob-14534", historical["anchors"]) == ("tob-14534", True)
    assert reader.resolve(current, "tob-999999", historical["anchors"]) == ("tob-14534", False)
    index = reader.previous.index_view(rows)
    assert "继续本场原位 tob-14534" in reader.resume_index(index, rows, {"scene": [reader.R01D], "at": ["tob-14534"]})
    assert "无法对位" in reader.resume_index(index, rows, {"scene": [reader.R01D], "at": ["tob-999999"]})
    assert reader.EVIDENCE_URL in reader.resume_index(index, rows, {})
    assert 'id="otv-build16"' in reader.evidence_view(rows, evidence)
    outputs = ["README.md", "打开五源读本.vbs", "reader_server.py", "原位回链.js", "现场证据.json", "复算.py", "Windows点验.js"]
    return {"base_r05_sha256": reader.R05_SHA, "original_scenes": len(rows),
            "groups": [{"id": item["id"], "files": [entry["sha256"] for entry in item["files"]],
                        "verified_source_anchors": item["sites"]} for item in evidence],
            "historical_exact_positive": "OTR:s03c_01d.tob#tob-14534",
            "historical_missing_fallback": "OTR:s03c_01d.tob#tob-14534",
            "outputs_sha256": {name: reader.file_sha(reader.HERE / name) for name in outputs}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    value = (json.dumps(verify(), ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    output = reader.HERE / "固定回执.json"
    if parser.parse_args().generate:
        output.write_bytes(value)
    else:
        assert output.read_bytes() == value
    print(len(value), reader.file_sha(output))
