"""Publish or verify the offline Chinese and machine views from the current OTA reader."""
from argparse import ArgumentParser
from hashlib import sha256
import json

from 读取原场 import ROOT, checked_bytes, encode_scene, read_scene_document


VERSION = "ota-reading-r07"
RELEASE = ROOT / VERSION


def signature(data):
    return sha256(data).hexdigest()


def json_line(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def output(path, data, verify):
    if verify:
        if path.read_bytes() != data:
            raise ValueError(f"发布件与现行场稿不符 {path}")
    else:
        with path.open("xb") as handle:
            handle.write(data)


def build(destination, verify):
    pointer_bytes = (ROOT / "现行逐场.json").read_bytes()
    pointer = json.loads(pointer_bytes)
    pin = pointer["augmentation"]
    rows = [json.loads(raw) for raw in checked_bytes(
        ROOT / pointer["index"], pointer["index_sha256"]).splitlines()]
    scene_dir = destination / "各场"
    if not verify:
        scene_dir.mkdir()
    index = [
        "# OTA 现行逐场索引", "",
        "每场中文和机读来自同一次现行读取。表中保留原场键，场内用原指令和台词位置对照。",
        "这份离线读本使用默认原状态，条件留在相应原位。", "",
        "[OTA 入口](../README.md) · [机器索引](逐场索引.jsonl) · [发布复核](复核.json)", "",
    ]
    machine_index = []
    sizes = {"machine": 0, "director": 0}
    for kind, heading in (("TOB", "正文"), ("SOB", "系统与连接")):
        index.extend([f"## {heading}", "", "| 原场键 | 中文导演稿 | 生效机读 |", "| --- | --- | --- |"])
        for row in rows:
            if row["kind"] != kind:
                continue
            name = row["scene"]
            doc = read_scene_document(name)
            codified = encode_scene(doc)
            director = doc["director"]["markdown"].encode("utf-8")
            md_file = scene_dir / (name + ".md")
            json_file = scene_dir / (name + ".json")
            backlink = f"[本场生效机读]({json_file.name}) · [逐场索引](../索引.md)"
            if director.decode("utf-8").splitlines().count(backlink) != 1:
                raise ValueError(f"{name} 中文机读回链不符")
            if doc["original_scene"]["source_sha256"] != row["original_sha256"]:
                raise ValueError(f"{name} 原场指纹不符")
            output(json_file, codified, verify)
            output(md_file, director, verify)
            sizes["machine"] += len(codified)
            sizes["director"] += len(director)
            machine = json_file.relative_to(destination).as_posix()
            reader = md_file.relative_to(destination).as_posix()
            index.append(f"| `{name}` | [中文]({reader}) | [JSON]({machine}) |")
            machine_index.append({
                "source": "OTA",
                "scene": name,
                "kind": kind,
                "original_sha256": row["original_sha256"],
                "event_count": len(doc["events"]),
                "machine": machine,
                "machine_sha256": signature(codified),
                "reader": reader,
                "reader_sha256": signature(director),
            })
        index += [""]
    if len(machine_index) != 187 or len({row["scene"] for row in machine_index}) != 187:
        raise ValueError("逐场索引收录数或场键不符")

    machine_payload = ("\n".join(map(json_line, machine_index)) + "\n").encode("utf-8")
    director_index = "\n".join(index).encode("utf-8")
    stats = {
        "release": VERSION,
        "scene_counts": {kind: sum(row["kind"] == kind for row in machine_index) for kind in ("TOB", "SOB")},
        "size_bytes": sizes,
        "scene_pointer_sha256": signature(pointer_bytes),
        "context_manifest_sha256": pin["context_sha256"],
        "asset_catalog_sha256": pin["asset_catalog"]["sha256"],
        "indexes": {"索引.md": signature(director_index), "逐场索引.jsonl": signature(machine_payload)},
    }
    output(destination / "索引.md", director_index, verify)
    output(destination / "逐场索引.jsonl", machine_payload, verify)
    output(destination / "复核.json", encode_scene(stats), verify)
    return stats


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        stats = build(RELEASE, True)
    else:
        stage = (ROOT / f"{VERSION}.生成中").resolve()
        if stage.parent != ROOT or RELEASE.resolve().parent != ROOT or RELEASE.exists():
            raise ValueError("离线发布路径无效或固定版本已存在")
        stage.mkdir()
        stats = build(stage, False)
        stage.rename(RELEASE)
    print(json_line(stats))


if __name__ == "__main__":
    main()
