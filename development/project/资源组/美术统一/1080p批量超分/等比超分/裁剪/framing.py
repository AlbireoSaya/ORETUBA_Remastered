"""Identify related source frames and build numbered composition review sheets."""
from pathlib import Path
from collections import defaultdict
import json
import re
from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).resolve().parent
BATCH = HERE.parents[1]
PLAN = next(BATCH.parent.glob("1080p超分试制*"))
CATALOG = next(x for x in HERE.parents if x.name == "Galgame") / "工具/五源素材索引/图片总目录"
REVIEW = HERE / "审阅"
LOCAL_LIST = BATCH / "本地超分交接/待超分原图_画面可确认H/索引.jsonl"


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def groups():
    local = {r["ticket_id"] for r in read_rows(LOCAL_LIST)}
    grouped = defaultdict(list)
    for row in read_rows(PLAN / "原画排单.jsonl"):
        kind = row["queue_kind"]
        if kind == "portrait":
            continue
        stem = Path(row["source"]["name"]).stem.lower().removeprefix("st_")
        w, h = row["source"]["native_canvas"]
        # Keep vertical / wide alternatives in separate camera sets.
        ratio = ("4x3" if abs(w/h - 4/3) < 0.012 else
                 "16x9" if abs(w/h - 16/9) < 0.02 else f"{w}x{h}")
        family = re.sub(r"(?<=\d)[a-z]+(?:_\d+)?$|(?<=\d)_[a-z0-9]+$", "", stem)
        family = family.removeprefix("e_")
        key = family + "-" + ratio
        row["legacy_local"] = row["job_id"] in local
        grouped[key].append(row)
    return dict(sorted(grouped.items()))


def sheet():
    REVIEW.mkdir(exist_ok=True)
    atlas = []
    for idx,(key, group) in enumerate(groups().items(), 1):
        sample = sorted(group,key=lambda x:(x["legacy_local"],len(x["source"]["name"]),x["source"]["name"]))[0]
        atlas.append((idx,key,group,sample))
    for off in range(0,len(atlas),48):
        data = atlas[off:off+48]
        sheet = Image.new("RGB",(6*170,8*142),(40,40,40))
        draw = ImageDraw.Draw(sheet)
        for n,(idx,key,group,row) in enumerate(data):
            x,y=n%6*170,n//6*142
            with Image.open(CATALOG / row["preview"]) as thumb:
                tile = ImageOps.contain(thumb,(164,116))
                sheet.paste(tile,(x+(170-tile.width)//2,y+(116-tile.height)//2))
            draw.text((x+2,y+117),f"{idx:03} {key} ({len(group)})",fill="white")
        sheet.save(REVIEW / f"构图组-{off//48+1:02}.jpg",quality=92)
    (REVIEW / "构图组.json").write_text(json.dumps([{"id":i,"group":k,"sample":r["job_id"],"jobs":[x["job_id"] for x in g]} for i,k,g,r in atlas],ensure_ascii=False,indent=1),encoding="utf-8")
    print(len(atlas),"groups",sum(len(g) for _,_,g,_ in atlas),"frames")


if __name__ == "__main__":
    sheet()
