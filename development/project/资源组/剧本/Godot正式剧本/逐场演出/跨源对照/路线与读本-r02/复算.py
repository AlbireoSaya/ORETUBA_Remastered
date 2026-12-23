"""Update the frozen 722-scene reader with the OT owner's complete director pack."""

import argparse
import hashlib
import runpy
from pathlib import Path


HERE = Path(__file__).resolve().parent
BASE = HERE.with_name("路线与读本-r01")
BASE_RECEIPT_SHA = "8e8d92dff664954feb87026bdb8a6ed36030392b6a94aa2d9aec4df637245da4"
OT_FULL_SHA = "883486bf3a49cb8185fc57d8d7cdab619d43c4d755cf4fa5d5bd45fd325e68e0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    audit = runpy.run_path(str(BASE / "复算.py"))
    check, sha, load, lines = (audit[name] for name in ("check", "sha", "load", "lines"))
    check(sha(BASE / "固定回执.json") == BASE_RECEIPT_SHA, "Cross-source r01 receipt changed")
    receipt = load(BASE / "固定回执.json")
    for name, digest in receipt["outputs_sha256"].items():
        check(sha(BASE / name) == digest, f"Cross-source r01 output changed: {name}")
    records = lines(BASE / "逐场.jsonl")
    ot = {row["scene"]: row for row in records if row["source"] == "OT"}
    complete = audit["SCENES"] / "OT/全篇-r01"
    manifest = complete / "版本.json"
    check(sha(manifest) == OT_FULL_SHA, "OT full release manifest changed")
    release = load(manifest)
    source = {row["scene"]: row for row in lines(complete / "场景索引.jsonl")}
    check(source.keys() == ot.keys() and len(ot) == 413, "OT full-scene membership changed")
    nodes = audit["keyed"](lines(audit["FLOW"] / "节点.jsonl"), audit["scene_id"])
    specialist_count = 0
    for scene, row in ot.items():
        stem = Path(scene).stem
        reader, machine = f"各场/{stem}.html", f"机器/{stem}.json"
        point_file = complete / machine
        full_machine = load(point_file)
        check(audit["scene_id"](full_machine) == row["key"] and
              full_machine["source_sha256"] == source[scene]["source_sha256"] == nodes[row["key"]]["source_sha256"],
              f"OT full-scene original attribution changed: {scene}")
        if row["version"] in ("ot-chapter01-r03", "ot-s01-03-r01"):
            directory = "第一章-r03" if row["version"] == "ot-chapter01-r03" else "鹰志与小鸠-r01"
            previous = row["source_reader"]
            audit["file_ref"](HERE / previous["path"], previous["sha256"])
            row["supplements"].append({"name": f"OT/{directory}/导演稿", "file": previous, "matched_rows": 1})
            row["specialist_machine"] = row["machine"]
            specialist_count += 1
        row["version"] = release["version"]
        row["source_reader"] = audit["file_ref"](complete / reader, release["files"][reader])
        row["machine"] = audit["file_ref"](point_file, release["files"][machine])
        row["title"] = row["title"] or source[scene]["title"]

    check(specialist_count == 17, "Missing OT specialty pages")
    reader_html = audit["make_html"](records).decode()
    for name in ("路线核对.md", "统一素材差量.json"):
        reader_html = reader_html.replace(f'href="{name}"', f'href="../路线与读本-r01/{name}"')
    for directory in ("第一章-r03", "鹰志与小鸠-r01"):
        reader_html = reader_html.replace(f">{directory} 原位", f">{directory} 专项导演稿")
    files = {"逐场.jsonl": audit["output_lines"](records), "索引.html": reader_html.encode()}
    files["固定回执.json"] = audit["output_json"]({
        "base_receipt_sha256": BASE_RECEIPT_SHA,
        "ot_full_manifest_sha256": OT_FULL_SHA,
        "ot_current_reader_pages": len(ot),
        "ot_specialist_links": specialist_count,
        "other_sources_unchanged": len(records) - len(ot),
        "outputs_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()},
    })
    for name, raw in files.items():
        path = HERE / name
        if args.generate:
            path.write_bytes(raw)
        else:
            check(path.read_bytes() == raw, f"Frozen output changed: {path}")
        print(name, len(raw), sha(path))


if __name__ == "__main__":
    main()
