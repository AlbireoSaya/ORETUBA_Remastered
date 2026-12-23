"""Read authenticated scene labels only. Do not export story text or change the archive."""
import collections
import hashlib
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1]).resolve()
watch = ["渡来明日香", "明日香", "山科京", "京", "凤鸣", "鸣", "鳳鳴", "鳴", "羽田小鸠", "小鸠", "羽田小鳩", "小鳩",
         "玉泉日和子", "日和子", "香田亚衣", "亚衣", "香田亜衣", "亜衣", "林田美咲", "美咲"]
raw = (root / "index.json").read_bytes()
print("index", hashlib.sha256(raw).hexdigest())
scenes = json.loads(raw)["scenes"]
counts = collections.Counter()
for source, catalogue in scenes.items():
    items = collections.Counter()
    for scene in catalogue.values():
        path = (root / scene["file"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Outside manuscript")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != scene["sha256"]:
            raise ValueError("Scene digest mismatch")
        for line in json.loads(data)["steps"].values():
            who = line.get("speaker", "")
            if who in watch:
                items[who] += 1
    print(source, len(catalogue), dict(items))
    counts.update(items)
print("total", sum(counts.values()), dict(counts))

