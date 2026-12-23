"""Freeze or independently rederive the report attachment inventory and byte hashes."""

import argparse
from collections import Counter
import json

import reader_server as reader


def main(generate):
    reader.pin_predecessor_inputs()
    rows = reader.previous.load_current()
    manifest = reader.build_manifest(reader.r07.expanded_evidence(rows))
    local = ["README.md", "打开五源读本.vbs", "reader_server.py", "复算.py", "Windows点验.js"]
    proof = {"base_r07_sha256": reader.R07_SHA, "scene_scope": len(rows),
             "reports": len(manifest["reports"]), "attachments": len(manifest["attachments"]),
             "attachment_media": sum(item["media"] for item in manifest["attachments"].values()),
             "report_link_modes": dict(Counter(item["mode"] for report in manifest["reports"].values()
                                               for item in report["links"])),
             "outputs_sha256": {name: reader.older.file_sha(reader.HERE / name) for name in local}}
    outputs = {"附件清单.json": reader.json_bytes(manifest)}
    if generate:
        outputs_path = reader.HERE / "Windows点验结果.json"
        if outputs_path.is_file():
            proof["outputs_sha256"][outputs_path.name] = reader.older.file_sha(outputs_path)
    else:
        old = json.loads((reader.HERE / "固定回执.json").read_bytes())
        if "Windows点验结果.json" in old["outputs_sha256"]:
            name = "Windows点验结果.json"
            proof["outputs_sha256"][name] = reader.older.file_sha(reader.HERE / name)
    proof["outputs_sha256"]["附件清单.json"] = reader.hashlib.sha256(outputs["附件清单.json"]).hexdigest()
    outputs["固定回执.json"] = reader.json_bytes(proof)
    for name, data in outputs.items():
        path = reader.HERE / name
        if generate:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise ValueError(f"Frozen output differs: {path}")
    print(reader.json_bytes(proof).decode(), reader.older.file_sha(reader.HERE / "固定回执.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    main(parser.parse_args().generate)

