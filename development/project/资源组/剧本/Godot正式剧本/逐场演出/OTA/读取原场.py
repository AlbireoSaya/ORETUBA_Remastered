"""Read one OTA scene and the evidence pinned to its unchanged original key."""

from argparse import ArgumentParser
import json
from pathlib import Path
import sys

from 合读原境 import apply, checked_bytes


ROOT = Path(__file__).resolve().parent


def read_scene_document(name, context=None):
    entry = json.loads((ROOT / "现行逐场.json").read_bytes())
    index_path = ROOT / entry["index"]
    raw_index = checked_bytes(index_path, entry["index_sha256"])
    for row in map(json.loads, raw_index.splitlines()):
        if row["scene"] != name:
            continue
        path = index_path.parent / row["machine"]
        doc = json.loads(checked_bytes(path, row["machine_sha256"]))
        if (doc["source"], doc["scene"]) != (entry["source"], name):
            raise ValueError(f"{name} 原场身份不符")
        return apply(ROOT, doc, entry["augmentation"], parse_context(context))
    raise KeyError(name)


def encode_scene(doc):
    return (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read_scene(name, context=None):
    return encode_scene(read_scene_document(name, context))


def cli_director(doc):
    name = doc["scene"]
    command = f"python -B -X utf8 读取原场.py {name}"
    if values := doc["context_evidence"]["director_values"]:
        state = json.dumps(values, ensure_ascii=False, separators=(",", ":")).replace("'", "''")
        command += f" --context '{state}'"
    link = f"[本场生效机读]({name}.json) · [逐场索引](../索引.md)"
    markdown = doc["director"]["markdown"].replace(
        link, f"在 OTA 目录生成同一状态的机读场稿时运行 `{command}`。", 1)
    return markdown.encode("utf-8")


def parse_context(context):
    if context is None:
        return {}
    if not isinstance(context, dict):
        raise ValueError("原状态值须为 JSON 对象")
    allowed = {
        "history_active": (bool,),
        "voice_table_ready": (bool,),
        "voice_name": (str, type(None)),
        "captured_track": (int,),
        "current_track": (int,),
    }
    for name, value in context.items():
        if name not in allowed or type(value) not in allowed[name]:
            raise ValueError(f"原状态键或类型不符：{name}")
        if type(value) is int and not 0 <= value <= 0x7FFFFFFF:
            raise ValueError(f"曲号超出非负原整数范围：{name}")
    return context


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("scene", help="原场键，例如 11_1a 或 main")
    cli.add_argument("--director", action="store_true", help="从同一场文件取中文导演稿")
    cli.add_argument("--context", metavar="JSON", help="离线代入该调用的原历史或 BGM 状态")
    args = cli.parse_args()
    try:
        doc = read_scene_document(args.scene, json.loads(args.context) if args.context else None)
    except (KeyError, ValueError) as exc:
        cli.error(str(exc))
    data = cli_director(doc) if args.director else encode_scene(doc)
    sys.stdout.buffer.write(data)


if __name__ == "__main__":
    main()
