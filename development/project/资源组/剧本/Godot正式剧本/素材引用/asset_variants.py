"""Read approved media and coordinate evidence from the shared asset library."""

from collections import defaultdict
import csv
import json
from pathlib import Path
import zipfile


HERE = Path(__file__).resolve().parent
RESOURCE = HERE.parents[2]
LIBRARY = RESOURCE / "游戏资源库"
ART = LIBRARY / "美术"
CUTIN_DIR = LIBRARY / "验收/切入图与背景补块超分返图/切入图"
CUTIN_ZIP = RESOURCE / "切入图与背景补块_超分返图.zip"
CUTIN_ORIGINALS = ART / "超分发包/切入图与背景补块/切入图"
SCREEN_DIR = ART / "背景补块屏内版"
SCREEN_ORDER = ART / "超分发包/切入图与背景补块/背景补块/背景补块工单.tsv"
VIDEO_POLICY = HERE / "影片选择.json"


def tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def dimensions(value):
    width, height = value.split("×")
    return [int(width), int(height)]


def file_record(path, digest, media_format=None, member=None):
    if len(digest) != 64 or any(value not in "0123456789abcdef" for value in digest):
        raise ValueError(f"invalid media SHA-256 for {path}")
    record = {
        "path": str(path.resolve()), "sha256": digest,
        "format": media_format or Path(member or path).suffix[1:].lower(),
    }
    if member:
        record["member"] = member
    return record


def _indexed_art(db, job, digest, representation=None):
    rows = db.execute("""
        SELECT record_json FROM variant
        WHERE category='art' AND job_id=? AND status='selected'
          AND json_extract(record_json,'$.sha256')=?
    """, (job, digest))
    records = [json.loads(row[0]) for row in rows]
    records = [row for row in records if representation is None or row["representation"] == representation]
    if len(records) != 1:
        raise ValueError(f"non-unique selected art job {job}")
    return records[0]


def cutin_records():
    guidance = {row["工单"]: row for row in tsv(ART / "尺寸指导/切入图尺寸.tsv")}
    originals = {row["工单"]: row for row in tsv(CUTIN_ORIGINALS / "切入图工单索引.tsv")}
    identifiers = defaultdict(list)
    for row in tsv(ART / "尺寸指导/切入图原作用点.tsv"):
        if row["用点ID"].isdecimal():
            identifiers[row["工单"]].append({
                "source": row["源"], "asset_key": row["原件键"], "scene": row["原场"],
                "use_id": int(row["用点ID"]), "role": row["图层角色"], "scope": row["用途"],
                "texture_rect": json.loads(row["全纹理框"]) if row["全纹理框"] else None,
                "viewport": row["原作视口"], "placement": row["摆位锚点"],
                "evidence": row["证据级别"],
            })
    records = []
    with zipfile.ZipFile(CUTIN_ZIP) as archive:
        for row in tsv(CUTIN_DIR / "切入图逐项核查.tsv"):
            job = row["工单"]
            spec = guidance[job]
            original = originals[job]
            identity = (row["来源"], row["原件键"])
            if ((spec["主源"], spec["原件键"]) != identity
                    or (original["来源"], original["原件键"]) != identity
                    or original["原件RGBA_SHA256"] != spec["主源RGBA"]):
                raise ValueError(f"cut-in source identity differs {job}")
            native_size = dimensions(row["原图尺寸"])
            raster_size = dimensions(row["实读返图尺寸"])
            if raster_size != [int(spec["建议宽"]), int(spec["建议高"])]:
                raise ValueError(f"cut-in raster dimensions differ {job}")
            member = archive.getinfo(row["返图ZIP成员路径"]).filename
            records.append({
                "job_id": job, "source": identity[0], "asset_key": identity[1],
                "intent": "cutin", "operation": "file", "status": "canvas_verified",
                "runtime_binding": "pending",
                "files": {"main": file_record(CUTIN_ZIP, row["PNG_SHA256"], member=member)},
                "original_file": file_record(CUTIN_ORIGINALS / original["PNG相对路径"],
                                             original["PNG_SHA256"]),
                "geometry": {
                    "native_size": native_size, "raster_size": raster_size,
                    "native_origin": json.loads(spec["源端原点"]) if spec["源端原点"] else None,
                    "texture_scale": [raster_size[i] / native_size[i] for i in range(2)],
                    "native_anchor_policy": "original_use_context",
                },
                "evidence": {"checked": row["尺寸Alpha结论"], "source_rgba": spec["主源RGBA"]},
                "uses": identifiers[job],
            })
    return records


def screen_records(db):
    orders = {row["工单ID"]: row for row in tsv(SCREEN_ORDER)}
    records = []
    for row in tsv(SCREEN_DIR / "屏内贴图.tsv"):
        job = row["工单ID"]
        order = orders[job]
        base = _indexed_art(db, row["母版工单ID"], row["母版PNG_SHA256"], "proportional_master")
        rect = [int(v) for v in row["母版半开框"].split(",")]
        if (row["贴回方式"] != "source-over"
                or [rect[2] - rect[0], rect[3] - rect[1]] != [int(row["画布宽"]), int(row["画布高"])]
                or rect != [int(order[key]) for key in ("母版左", "母版上", "母版右", "母版下")]):
            raise ValueError(f"screen texture geometry differs {job}")
        records.append({
            "job_id": job, "source": "OT", "asset_key": order["目标原件键"],
            "intent": "overlay", "operation": "source_over", "status": "composition_verified",
            "runtime_binding": "pending",
            "files": {
                "base": file_record(LIBRARY / base["path"], row["母版PNG_SHA256"]),
                "patch": file_record(SCREEN_DIR / row["透明补块PNG"], row["透明补块PNG_SHA256"]),
            },
            "geometry": {
                "base_identity": {"source": base["source"], "asset_key": base["asset_key"]},
                "base_size": [base["width"], base["height"]], "native_size": [800, 600],
                "coordinate_space": "master_local", "patch_rect": rect,
                "state": int(row["广告状态"]), "state_group": row["组别"],
                "composition": "source-over", "reset_policy": "one_patch_on_clean_base",
            },
            "evidence": {"composite_rgba_sha256": row["整图合成RGBA_SHA256"],
                         "outside_screen_equals_base": row["母版屏外逐字节一致"] == "是"},
        })
    return records


def face_records(db):
    review_root = ART / "立绘表情补块待审29项"
    packet = json.loads((review_root / "核验清单.json").read_bytes())
    reviewed_items = {item["job_id"]: item for item in packet["items"]}
    records = []
    for review in jsonl(ART / "立绘补块采用.jsonl"):
        job = review["job_id"]
        digest = review["texture"]["sha256"]
        art = _indexed_art(db, job, digest, "component_texture")
        if art["visual_review"] != review:
            raise ValueError(f"face approval differs from catalog {job}")
        target = art["geometry"]
        original = reviewed_items[job]
        original_image, = [row for row in original["images"] if row["role"] == "target"]
        if ((original["target"]["source"], original["target"]["asset_key"]) !=
                (review["source"], review["asset_key"])
                or original["target"]["rgba_sha256"] != original_image["rgba_sha256"]):
            raise ValueError(f"reviewed original differs from face target {job}")
        placement = review["placement"]
        base_digest = review["base"]["sha256"]
        base, = [row for row in art["derived_from"] if row["kind"] == "placement_base"
                 and row["sha256"] == base_digest and row["binding_status"] == "verified_file"]
        if (target["runtime_rect"] != placement["rect"]
                or placement["mode"] != "replace_rgba_without_alpha_blend"
                or target["runtime_rect_space"] != placement["coordinate_space"]):
            raise ValueError(f"face patch geometry differs {job}")
        records.append({
            "job_id": job, "source": review["source"], "asset_key": review["asset_key"],
            "intent": "component", "operation": "replace_rgba", "status": "user_visual_review_passed",
            "runtime_binding": art["runtime_binding"],
            "original_file": file_record(review_root / original_image["path"], original_image["sha256"]),
            "files": {
                "base": file_record(ART / base["paths"][0], base_digest),
                "patch": file_record(LIBRARY / art["path"], digest),
            },
            "geometry": {
                "base_size": review["base"]["size"],
                "native_size": target.get("native_target_canvas", target.get("native_canvas")),
                "coordinate_space": placement["coordinate_space"], "patch_rect": placement["rect"],
                "native_patch_rect": target["native_rect"],
                "composition": "replace_rgba_without_alpha_blend",
            },
            "evidence": {"review_number": review["review_number"], "selection": review["selection_method"],
                         "composite_sha256": review["composite"]["sha256"]},
        })
    return records


def load_images(db):
    records = cutin_records() + screen_records(db) + face_records(db)
    grouped = defaultdict(list)
    for row in records:
        grouped[(row["source"], row["asset_key"])].append(row)
    return grouped
