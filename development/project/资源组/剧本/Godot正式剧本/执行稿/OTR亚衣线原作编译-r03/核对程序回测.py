"""冻结或复验既有无窗口测试日志、选项证书及候选输入。"""

import argparse
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "AGENTS.md").is_file())
CERTIFICATE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121/history/r01/witness-certificate.json")
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r06/build-16"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩"


def proof(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix(), "sha256": digest}


def json_file(path):
    return json.loads(path.read_bytes())


def trace(mode):
    path = ROOT / "临时" / f"OTR-r03-{mode}-final-headless.log"
    [result] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("{")]
    assert result["receipts"] == "synthetic_no_media_or_window"
    return result, proof(path)


def emit(path, content, verify):
    payload = (json.dumps(content, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if verify:
        assert path.read_bytes() == payload, path
    else:
        with path.open("xb") as stream:
            stream.write(payload)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true")
    verify = cli.parse_args().verify
    fixture = json_file(HERE / "原前史回测输入.json")
    certificate = proof(CERTIFICATE)
    assert certificate["sha256"] == fixture["certificate_sha256"]
    [case] = [row for row in json_file(CERTIFICATE)["case_certificate"] if row["case"] == fixture["case"]]
    assert [{"scene": row["scene"], "original_wait": row["wait_pc"], "row": row["row"]}
            for row in case["accepted_rows"]] == fixture["choices"]
    suffix = fixture["verified_suffix_choice"]
    assert suffix["scene"] == case["witness_stop"] and suffix["row"] == case["required_05i_row_for_suffix"]
    choices = fixture["choices"] + [suffix]

    runs = {}
    for mode in ("original", "subtitled_mp4", "targeted"):
        result, log = trace(mode)
        if mode != "targeted":
            assert [{"scene": row["scene"].split(":", 1)[1].split(".", 1)[0],
                     "original_wait": row["original_wait"], "row": row["row"]}
                    for row in result["selected_choices"]] == choices
            assert all(item in result["checkpoints"] for item in (
                "OTR:s03c_01d.tob", "OT:s03c_01e.sob", "OTR:s03c_04c.tob", "OT:s04_05i.sob",
                "OT:s04_06j1.sob", "OTR:s03c_06a.tob", "OTR:s03c_19a.tob"))
        runs[mode] = {"log": log, "result": result}

    default = runs["original"]["result"]
    explicit = runs["subtitled_mp4"]["result"]
    targeted = runs["targeted"]["result"]
    assert default["status"] == "expected_baseline_default_19a_block" and default["read_lines"] == 23404
    assert default["blocked_flags"] == {"G712": 0, "seen": 0, "sr05_return": False}
    assert default["stop"]["step"] == "host-otr.ai_19a_after_sr05"
    assert explicit["status"] == "existing_product_coda_return" and explicit["read_lines"] == 23531
    assert explicit["stop"]["kind"] == "end" and explicit["stop"]["scene"] == "s03_23a.sob"
    assert [point["service"] for point in explicit["checkpoints"] if isinstance(point, dict)][-3:] == [
        "otr-23a-open", "otr-23a-close", "ot-main-reset"]
    assert targeted["status"] == "passed"
    assert len(targeted["checks"]) == 20 and all(row["ok"] for row in targeted["checks"])
    distro = proof(INSTALL / "Wingless.pck")
    assert distro["sha256"] == "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845"
    execution = INSTALL / "formal_data/执行稿/r07/manifest.json"
    assert json_file(execution)["scene_tree_sha256"] == "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
    manifest = BUILD / "formal-source-sha256.json"
    source_pins = {row["File"]: row["SHA256"].lower() for row in json_file(manifest)}
    checked_scripts = []
    for owner in ("session.gd", "controls.gd", "controls_ot.gd", "vendor/otr_aya_runtime.gd"):
        checked = proof(BUILD / "project/formal" / owner)
        assert checked["sha256"] == source_pins["formal\\" + owner.replace("/", "\\")]
        checked_scripts.append(checked)

    result_path = HERE / "程序回测结果.json"
    emit(result_path, {"schema": "otr-build16-existing-session-protocol-test/1", "runs": runs,
                       "acceptance": "headless_existing_control_and_session_with_synthetic_receipts",
                       "real_window_evidence_added": 0}, verify)
    receipt = {
        "schema": "otr-build16-execution-consumption-review-receipt/3",
        "installed_pck_identity": distro,
        "current_source_scripts": checked_scripts,
        "inputs": [certificate, proof(execution), proof(manifest)],
        "artifacts": [proof(HERE / name) for name in ("README.md", "审查修订差额.json", "核对审查修订.py",
                                                       "原前史回测输入.json", "回测现行路线.gd", "核对程序回测.py")],
        "evidence": proof(result_path),
    }
    emit(HERE / "固定回执.json", receipt, verify)
    print(proof(HERE / "固定回执.json")["sha256"])


if __name__ == "__main__":
    main()

