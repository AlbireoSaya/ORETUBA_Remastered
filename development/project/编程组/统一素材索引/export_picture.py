"""按五源索引导出一张原尺寸、保留透明边的静态 PNG。"""
import argparse
from contextlib import ExitStack, closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import struct
import sys

from PIL import Image

from asset_index import DEFAULT_DB, read_db
from compare_originals import ROOT, Sources

LPK_GAMES = {
    "OT": "Ore-tachi ni Tsubasa wa Nai",
    "OTA": "Ore-tachi ni Tsubasa wa Nai AfterStory",
    "OTR": "Ore-tachi ni Tsubasa wa Nai R",
}


def read_static_picture(source, row, context):
    """Return original-canvas RGBA for an indexed static asset."""
    expected = row.get("visual_sha256")
    if not expected or row.get("frame_count") != 1:
        raise ValueError("该原件没有完整的单帧图像记录")
    locator = row["locator"]
    if source in LPK_GAMES:
        path = row.get("archive_path") or locator.get("path") or locator["archive"]
        decoder = Sources({"sources": {source: {"kind": "lpk-elg", "path": path,
                                                "game": LPK_GAMES[source]}}}, ROOT, context)
        image, _ = decoder.picture({"source": source, "member": row["name"],
                                    "expected_input_sha256": row["raw_sha256"],
                                    "expected_rgba_sha256": expected})
        return image
    if source == "OTV":
        path = Path(row.get("archive_path") or row["source_path"])
        if row.get("compressed"):
            decoder = Sources({"sources": {source: {"kind": "cpk-image", "path": path}}}, ROOT, context)
            image, _ = decoder.picture({"source": source, "member": row["member"],
                                        "expected_input_sha256": row["raw_sha256"],
                                        "expected_rgba_sha256": expected})
            return image
        offset, size = row["offset"], row["size"]
    elif source == "NP":
        path = Path(locator["archive"])
        offset, size = locator["offset"], locator["raw_bytes"]
    else:
        raise ValueError(f"未知来源 {source}")
    with path.open("rb") as file:
        file.seek(offset)
        raw = file.read(size)
    if sha256(raw).hexdigest() != row["raw_sha256"]:
        raise ValueError(f"原件与索引不一致 {path} / {row['name']}")
    if source == "NP":
        sys.path.insert(0, str(ROOT / ".zcode/skills/bgi-unpack"))
        from bgi_arc import dsc_decompress
        from cbg_decode import decode
        data = dsc_decompress(raw) if row.get("wrapper") == "DSC" else raw
        if row["format"] == "BGI-raw-bitmap":
            width, height, bits = struct.unpack_from("<HHI", data)
            pixels = data[16:]
        else:
            header, pixels = decode(data)
            width, height, bits = (header[name] for name in ("w", "h", "bpp"))
        mode, raw_mode = {8: ("L", "L"), 16: ("RGB", "BGR;16"), 24: ("RGB", "BGR"),
                          32: ("RGBA", "BGRA")}[bits]
        image = Image.frombytes(mode, (width, height), pixels, "raw", raw_mode).convert("RGBA")
    else:
        with Image.open(BytesIO(raw)) as png:
            image = png.convert("RGBA")
    if image.size != (row["width"], row["height"]) or sha256(image.tobytes()).hexdigest() != expected:
        raise ValueError(f"像素与索引不一致 {source} / {row['name']}")
    return image


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", choices=(*LPK_GAMES, "OTV", "NP"), type=str.upper)
    cli.add_argument("key", help="原素材键，可从分类目录复制")
    cli.add_argument("output", type=Path, help="新 PNG 文件路径")
    cli.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = cli.parse_args()
    try:
        if args.output.suffix.lower() != ".png":
            raise ValueError("目标文件需要 .png 扩展名")
        with closing(read_db(args.db)) as db:
            result = db.execute("SELECT record_json FROM asset WHERE source=? AND asset_key=? AND kind='image'",
                                (args.source, args.key)).fetchone()
        if result is None:
            raise ValueError("索引中查不到该图像键")
        with ExitStack() as context:
            image = read_static_picture(args.source, json.loads(result[0]), context)
            data = BytesIO()
            image.save(data, format="PNG")
            with args.output.open("xb") as out:
                out.write(data.getbuffer())
            print(f"{args.output.resolve()}  {image.width} × {image.height}")
    except (OSError, ValueError, sqlite3.Error) as error:
        cli.exit(1, f"导出失败：{error}\n")


if __name__ == "__main__":
    main()
