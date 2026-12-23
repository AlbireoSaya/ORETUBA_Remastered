"""Build or verify the cut-in delivery against all five-source originals."""

import argparse
from collections import Counter
from contextlib import ExitStack, closing
import csv
from hashlib import sha256
import importlib.util
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from PIL import Image


OUT = Path(__file__).resolve().parent
ART = OUT.parents[2]
LIBRARY = ART.parent
GUIDE = ART / "尺寸指导"
MAIN_PIN = "ae69eb9a659d8d65b01e40f0ea2c17914f15406a8581ba6003747c3d9d34eded"
USES_PIN = "97fc066c5ceeeac71b9b859e8eb3d7ac160485bb406a6989896851f3bc2bf610"
INDEX_PIN = "5534f9f2dee2c6c6edf7a3285f5942d179163eb9edd9086febb127bebd4e593c"
HEADER = (
    "工单", "PNG相对路径", "原宽", "原高", "建议交付宽", "建议交付高",
    "来源", "版本", "原名", "原件键", "原件原点", "元素Alpha框", "用途", "原作用点数",
    "取件关系", "PNG_SHA256", "原件RGBA_SHA256", "原归档成员_SHA256",
)


def digest(data):
    return sha256(data).hexdigest()


def read_tsv(name, expected):
    data = (GUIDE / name).read_bytes()
    if digest(data) != expected:
        raise ValueError(f"Expected frozen input: {name}")
    return list(csv.DictReader(StringIO(data.decode("utf-8-sig")), delimiter="\t"))


def load_source_loader():
    path = LIBRARY / "原始媒体/materialize.py"
    spec = importlib.util.spec_from_file_location("cutin_source_media", path)
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    if loader.file_sha(loader.INDEX) != INDEX_PIN:
        raise ValueError("Expected the frozen original asset database")
    return loader


def source_key(order, source, key):
    return order, source, key


def identity(row):
    return int(row["原宽"]), int(row["原高"]), row["原件RGBA"]


def tsv(rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def publish_file(path, data, write):
    if path.is_file():
        if path.read_bytes() != data:
            raise ValueError(f"File differs from the expected deliverable: {path}")
        return
    if not write:
        raise FileNotFoundError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def decode_source(conn, loader, row):
    source = row["源"]
    key = row["原件键"]
    indexed = conn.execute("SELECT * FROM asset WHERE source=? AND asset_key=?", (source, key)).fetchone()
    record = json.loads(indexed["record_json"])
    width, height, pixels_sha = identity(row)
    original_sha = indexed["raw_sha256"]
    if (record["width"], record["height"], record["frame_count"], indexed["name"],
            record.get("visual_sha256") or record.get("rgba_sha256")) != (width, height, 1, row["原名"], pixels_sha):
        raise ValueError(f"Incorrect original binding: {source}/{key}")
    original = loader.read_original(indexed, record)
    if digest(original) != original_sha:
        raise ValueError(f"Original archive member differs: {source}/{key}")
    with loader.decode_image(indexed, record, original) as native, native.convert("RGBA") as rgba:
        if (rgba.size, digest(rgba.tobytes())) != ((width, height), pixels_sha):
            raise ValueError(f"Unverified source raster: {source}/{key}")
        if row["元素Alpha框"] and rgba.getchannel("A").getbbox() != tuple(json.loads(row["元素Alpha框"])):
            raise ValueError(f"Original alpha bounds differ: {source}/{key}")
        if native.format == "PNG" and native.mode == "RGBA":
            data = original
        else:
            storage = BytesIO()
            rgba.save(storage, format="PNG", compress_level=2, icc_profile=native.info.get("icc_profile"))
            data = storage.getvalue()
    return original_sha, data


def file_path(row, primary, raw_sha):
    name = Path(row["原名"]).stem
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", name)
    parent = "主生产原图" if primary else "跨版本参考"
    short_hash = "" if primary else f"__{raw_sha[:12]}"
    return Path(parent) / row["源"] / f'{name}__{row["工单"]}{short_hash}.png'


def build(write):
    order_rows = read_tsv("切入图尺寸.tsv", MAIN_PIN)
    use_rows = read_tsv("切入图原作用点.tsv", USES_PIN)
    orders = [source_key(row["工单"], row["主源"], row["原件键"]) for row in order_rows]
    member_rows = {}
    use_count = Counter()
    roles = {}
    for row in use_rows:
        key = source_key(row["工单"], row["源"], row["原件键"])
        if key not in member_rows:
            member_rows[key] = row
            roles[key] = set()
        elif identity(member_rows[key]) != identity(row):
            raise ValueError(f"Inconsistent original image: {key}")
        use_count[key] += 1
        roles[key].add(row["用途"])
    if len(orders) != 156 or len(set(orders)) != 156 or len(member_rows) != 453:
        raise ValueError("Need all frozen work orders and identities")

    source_module = load_source_loader()
    primary_paths = {}
    expected_files = set()
    production_index = []
    reference_index = []
    classes = Counter()
    versions = Counter()
    with ExitStack() as stack:
        conn = stack.enter_context(closing(source_module.database()))
        loader = source_module.Materializer(OUT, stack)
        # All main jobs get their own file. Exact alternate pixels can then reuse any packed file.
        ordered_keys = orders + sorted(set(member_rows) - set(orders))
        main_by_key = dict(zip(orders, order_rows, strict=True))
        for key in ordered_keys:
            row = member_rows[key]
            pixels = identity(row)
            primary = key in main_by_key
            raw_sha, encoded = decode_source(conn, loader, row)
            if primary:
                order = main_by_key[key]
                main_values = ("原宽", "原高", "建议宽", "建议高")
                if (any(row[f] != order[f] for f in main_values) or row["原件RGBA"] != order["主源RGBA"]):
                    raise ValueError(f"Primary index differs from the fixed dimensions: {key}")

            if not primary and pixels in primary_paths:
                path, output_sha, target_is_primary = primary_paths[pixels]
                relation = "同像素引用主生产原图" if target_is_primary else "同像素引用跨版本原图"
            else:
                path = file_path(row, primary, raw_sha)
                output_sha = digest(encoded)
                pathname = OUT / path
                if path.as_posix().casefold() in expected_files:
                    raise ValueError(f"Case-insensitive path collision: {path}")
                expected_files.add(path.as_posix().casefold())
                publish_file(pathname, encoded, write)
                with Image.open(pathname) as output:
                    if (output.format, output.mode, output.size, digest(output.tobytes())) != (
                            "PNG", "RGBA", pixels[:2], pixels[2]):
                        raise ValueError(f"Packed PNG lost original RGBA: {path}")
                primary_paths[pixels] = path, output_sha, primary
                relation = "主生产原图" if primary else "独立跨版本原图"

            line = (
                row["工单"], path.as_posix(), row["原宽"], row["原高"], row["建议宽"], row["建议高"],
                row["源"], row["版本"], row["原名"], row["原件键"], row["原件原点"], row["元素Alpha框"],
                "、".join(sorted(roles[key])), use_count[key], relation, output_sha, pixels[2], raw_sha,
            )
            (production_index if primary else reference_index).append(line)
            classes[relation] += 1
            versions[row["源"]] += 1

    actual_files = {path.relative_to(OUT).as_posix().casefold() for path in OUT.rglob("*.png")}
    if expected_files != actual_files or len(actual_files) != 298:
        raise ValueError(f"Unexpected PNG set. Extra: {actual_files - expected_files}")
    for name, records in (("切入图工单索引.tsv", production_index), ("跨版本原图索引.tsv", reference_index)):
        data = tsv(records)
        publish_file(OUT / name, data, write)
        print(f"{name}: {len(records)} rows SHA-256={digest(data)}")
    print("Original identities:", dict(versions))
    print("Production, reference and shared pixels:", dict(classes))
    print("PNG bytes:", sum(path.stat().st_size for path in OUT.rglob("*.png")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write absent package content")
    args = parser.parse_args()
    build(args.write)


if __name__ == "__main__":
    main()
