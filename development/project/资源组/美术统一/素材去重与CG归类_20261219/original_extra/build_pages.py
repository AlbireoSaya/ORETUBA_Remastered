"""WINGS-ART-01/original_extra r01. Only local UI instructions and edition-specific metadata."""
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
import struct
import sys

HERE = Path(__file__).resolve().parent
Q = HERE.parent
W = Q.parents[2]
ROOT = W.parents[1]
LINKS = Q / "links/links.jsonl"
FIVE = ROOT / "工具/五源素材索引/asset-index.sqlite3"
SIX = W / "资源组/游戏资源库/六源运行库/r05/catalog.sqlite3"
H = ROOT / "工程/我们没有翅膀 前奏诗"
SOB = H / "解包/SCRIPT/gallery.sob"
ASSETS = H / "素材提取/素材清单.jsonl"
LAYOUT = H / "素材提取/系统数据/SYS/ga_bg.gmp"
N = ROOT / "工程/涅布＊普拉斯/解包"
BCS = N / "data01100.arc/setupforomake"
VIEW = N / "sysprg.arc/omakecg._bp"
BITMAP = N / "sysprg.arc/bitmap._bp"
BUILD = "WINGS-ART-01/original_extra-r01"
NP = "np-v101-bgi1539"
VERSIONS = {"Prelude": "Prelude PC 2008 / Lucifen SOB0 / gallery.sob a949084d", "NP": NP}
PIN = {
    LAYOUT: "ffc1f8cc77e7738e8045edc3ec5dab989a2164f834912579122e58ee723fe75e",
    SOB: "a949084dc4e0292a0d8ccccb64e3355504a328774f2f39664f2dc90e2905c20e",
    ASSETS: "9fcd8715ac7d4680fb9c87929f274ab36818d45afe61c1bd5eda7a3fe6aa20ca",
    BCS: "b6d940fa3c88e3f4c6aa6ab8f25a697b14ecce243e4ad19bdebedca59c99880d",
    VIEW: "162e171ebd83fb0751e72b277af3525d9f77b67ed98020abf4e1afa609d634d5",
    BITMAP: "7ff183ecdb4b6c15704a24879e37fd48a8e9f606a489a708066be9941110f06e",
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def rel(p):
    return p.relative_to(ROOT).as_posix()


def digest(data):
    return sha256(data).hexdigest()


def lines(p):
    with p.open(encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def jsonl(entries):
    return "".join(compact(row) + "\n" for row in entries).encode("utf-8")


def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def database(p):
    db = sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db


def origins(five, six):
    objects, keys = {}, defaultdict(set)
    for link in lines(LINKS):
        expected = {k for k in link["source_keys"] if k.startswith(("Prelude:", NP + ":"))}
        actual = set()
        for origin in link["origins"]:
            if origin["source"] not in VERSIONS:
                continue
            key = origin["asset_key"]
            require(objects.setdefault(key, origin) == origin, ("inconsistent identity", key))
            keys[key].add(link["key"])
            actual.add(key)
        require(expected == actual, ("missing origin", link["key"]))
    for k, origin in objects.items():
        if origin["source"] == "NP":
            member = five.execute("SELECT name,raw_sha256 FROM asset WHERE source='NP' AND asset_key=?", (k,)).fetchone()
            require(member and member["name"] == origin["name"] and member["raw_sha256"] == origin["original_sha256"], k)
        if "six" in origin["catalog"]:
            member = six.execute("SELECT native_identity,raw_sha256 FROM original_asset WHERE source=? AND asset_key=?",
                                 (origin["source"], k)).fetchone()
            require(member and member["native_identity"] == origin["native_identity"] and
                    member["raw_sha256"] == origin["original_sha256"], k)
        else:
            require(origin["source"] == "NP" and origin["catalog"] == "five", ("unsupported source", k))
    return objects, keys


def sob_gallery(assets):
    """Decode this edition's relocated command pointers, never lexical-sort family names."""
    data = SOB.read_bytes()
    u32 = lambda i: struct.unpack_from("<I", data, i)[0]
    stop = 8 + u32(4)
    base = stop + 8
    code_len, end = u32(stop), u32(stop + 4)
    require(data[:4] == b"SOB0" and base + end == len(data), "Prelude header")
    ptr, tables = 8, []
    while ptr < stop:
        n = u32(ptr)
        ptr += 4
        table = dict(struct.iter_unpack("<II", data[ptr:ptr + n * 8]))
        require(len(table) == n, "duplicate SOB relocation")
        tables.append(table)
        ptr += n * 8
    require(ptr == stop and len(tables) == 6, "Prelude relocation layout")
    address = tables[4]
    code = lambda i: u32(base + i)

    def target(i):
        v = address[i]
        require(code(i) == 0x1844008 + v, ("relocation value", hex(i)))
        return v

    def resource(i):
        v = target(i)
        require(code_len <= v < end, ("text reference", hex(i)))
        return data[base + v:data.index(0, base + v, base + end)].decode("ascii")

    require([code(i) for i in (0x3FFC, 0x4000, 0x4014)] == [7, 0, 0xFFFFFFFF], "Prelude page table")
    require([resource(i) for i in (0x36FC, 0x3954, 0xC2C0)] ==
            [r"SYS\%s.ELG", r"SYS\%s.ELG", r"PIC\%s.ELG"], "Prelude SYS/PIC separation")
    require(all(target(i) == 0x3D44 for i in (0x949C, 0xA360, 0xAE1C, 0xB834)), "page calls")
    require(code(0xAE14) == 3 and code(0xB82C) == 0, "fourth selector boundary")
    bounds = [target(i) for i in range(0x4004, 0x4014, 4)] + [0x7A74]
    require(all(target(i - 4) == bounds[-1] for i in bounds[1:4]), "Prelude shared return")
    slots = []
    for page, (a, z) in enumerate(zip(bounds, bounds[1:])):
        # Helper call sites, each with an argument containing a SYS thumbnail key.
        calls = [i for i in sorted(address) if a <= i < z and address[i] in (0x3670, 0x387C)]
        seen = set()
        for row, ref in enumerate(calls):
            helper = target(ref)
            single = helper == 0x3670
            cover_ptr = ref - (8 if single else 0x5C)
            require(code(ref - 4) == 4 and code(ref + 4) == 12 and code(ref + 8) == (8 if single else 16)
                    and code(cover_ptr - 4) == 8, ("registration", hex(ref)))
            cover = resource(cover_ptr)
            require(("SYS.LPK", cover.lower() + ".elg") in assets, ("thumbnail", cover))
            count = 1 if single else code(ref - 8)
            require(single or 2 <= count <= 4, ("variant count", cover))
            writes = [cover_ptr + 0xAC] if single else [cover_ptr - 0x60 - i * 0x100 for i in reversed(range(count))]
            names = []
            for off in writes:
                require(a < off < z and code(off - 4) == 0x1F and code(off + 4) == 0, ("name write", hex(off)))
                name = resource(off)
                require(re.fullmatch("[A-Z_]{3,4}[0-9]{2}[A-Z]?", name), ("unexpected ID", hex(off)))
                names.append(name)
                seen.add(off)
            require(cover in names, ("unrelated cover", cover))
            seen.add(cover_ptr)
            slots.append(dict(source="Prelude", tab=page, row=row, slot_type="cg" if page < 3 else "separate_branch",
                              cover=cover, cover_pc=cover_ptr, call_pc=ref - 4, helper_pc=helper,
                              write_operand_pc=writes, candidate_names=names, branch_pc=a))
        # Exact coverage of all per-slot literal references, not just familiar prefixes.
        all_names = {i for i, v in address.items() if a <= i < z and code_len <= v < end and
                     code(i - 4) in (8, 0x1F) and re.fullmatch(rb"[A-Z_]{3,4}[0-9]{2}[A-Z]?",
                     data[base + v:data.index(0, base + v, base + end)])}
        require(seen == all_names, ("unaccounted picture reference", page, seen ^ all_names))
    return slots, bounds, base, address


def prelude_buttons(assets, relocations):
    """LGM is the 213-byte system layout, no raster resource is opened."""
    blob = LAYOUT.read_bytes()
    require(blob[:5] == b"LGM\0\0" and len(blob) == 213, "ga_bg.gmp data")
    record, = [r for r in lines(ASSETS) if r["archive"] == "SYS.LPK" and r["name"] == "ga_bg.gmp"]
    require(record["kind"] == "data" and record["size_out"] == len(blob), "data inventory")
    buf = SOB.read_bytes()
    code_base = struct.unpack_from("<I", buf, 4)[0] + 16

    def pointer(pc):
        # The hint table stores zeroes until relocation. Use the SOB mapping, including unaligned keys.
        v = relocations[pc]
        word = struct.unpack_from("<I", buf, code_base + pc)[0]
        require(word == (0 if pc >= 0xD55C else v + 0x1844008), ("bad linked value", pc))
        require(0 <= v < len(buf) - code_base, ("bad local operand", pc))
        return v

    def literal(pc):
        start = code_base + pointer(pc)
        return buf[start:buf.index(0, start)]

    require(literal(0x8764) == b"SYS/GA_BG.GMP" and pointer(0x877C) == 8, "gallery layout call")
    labels = [("スタッフ", "再生"), ("ムービー", "再生"), ("ブルブル", "劇場", "再生"),
              ("イベント", "画像", "閲覧"), ("タイトル画面", "戻")]
    text_table = pointer(0x8BC0)
    require(text_table == 0xDB56, "Prelude system hint table")
    buttons = []
    position = 7
    for idx in range(struct.unpack_from("<H", blob, 5)[0]):
        length = blob[position]
        p = position + 1 + length
        require(blob[p - 1] == 0, ("bad button name", idx))
        sprite = blob[position + 1:p - 1].decode("ascii")
        require(("SYS.LPK", sprite.lower()) in assets, ("unknown button", sprite))
        mode, x, y, color, attr, width, height, frames = struct.unpack_from("<BhhBBhhB", blob, p)
        item = dict(index=idx, offset=position, sprite=sprite, rect=[x, y, width, height],
                    mode=mode, fields=[color, attr], frames=frames)
        if idx < 3:
            require(sprite == f"GA_PAGE{idx+1}.ELG" and mode == 6, "page button")
            item["page_selector"] = idx
        else:
            hint = text_table + 4 * (idx - 3)
            require(all(tag.encode("cp932") in literal(hint) for tag in labels[idx - 3]), ("system hint", idx))
            control_pc = [0x9880, 0x99C0, 0x9B4C, 0x9B4C, 0x9D70][idx - 3]
            require(literal(control_pc) == f"({x}, {y}, 255)".encode("ascii"), ("button position", idx))
            item.update(hint_pointer=hint, hint_terms=list(labels[idx - 3]), control_xy_pc=control_pc)
        position = p + 12
        buttons.append(item)
    require(position == len(blob) and len(buttons) == 8, "LGM record boundaries")
    return buttons


def np_uses(db, scene):
    query = "SELECT record_json FROM asset_use WHERE source='NP' AND scene=? ORDER BY input_line"
    return [json.loads(r[0]) for r in db.execute(query, (scene,))]


def np_pages(db):
    for file in (BCS, VIEW, BITMAP):
        scene = NP + ":" + file.parent.name + ":" + file.name
        row = db.execute("SELECT record_json FROM scene WHERE source='NP' AND scene=?", (scene,)).fetchone()
        require(row and json.loads(row[0])["content_sha256"] == PIN[file], ("version", scene))
    bc = BCS.read_bytes()
    base = 28 + struct.unpack_from("<I", bc, 28)[0]
    require(bc.startswith(b"BurikoCompiledScriptVer1.00") and base == 80, "setupforomake header")
    raw = np_uses(db, NP + ":data01100.arc:setupforomake")
    grouped = defaultdict(list)
    for rec in raw:
        require(rec["source_version"] == NP, rec["use_id"])
        v = rec["variant"]
        grouped[v["tab"], v["row"]].append(rec)
    slots, mapped = [], {}
    for (tab, row), uses in sorted(grouped.items()):
        codes = {(r["site"]["CODE"], r["site"]["FILE"]) for r in uses}
        require(len(codes) == 1, ("different call sites", tab, row))
        (code, offset), = codes
        op = struct.unpack_from("<I", bc, offset)[0]
        require(offset == base + code and op in (0x139, 0x13A, 0x13B), ("BCS call", tab, row))
        images = sorted((r for r in uses if r["role"] in ("gallery_composition_background",
                         "gallery_composition_candidate", "gallery_image")),
                        key=lambda r: r["variant"]["candidate_index"])
        covers = sorted([r for r in uses if r["role"] == "gallery_thumbnail"], key=lambda r: r["name"])
        require(covers and len(uses) == len(covers) + len(images) + int(op == 0x13B), ("roles", tab, row))
        item = dict(source="NP", tab=tab, row=row, code=code, file_offset=offset, opcode=hex(op),
                    covers=[{"name": r["name"], "key": r["key"], "use_id": r["use_id"],
                             "choice": r.get("recipe", {}) if len(covers) > 1 else {}} for r in covers])
        if op == 0x139:
            image_type = images[0]["variant"]["image_type"]
            require(all(r["variant"]["image_type"] == image_type for r in uses), ("image type", tab, row))
            require([r["variant"]["candidate_index"] for r in images] == list(range(len(images))), (tab, row))
            item["slot_type"] = "composition" if image_type == 1 else "picture"
            item["candidate_count"] = len(images)
            if image_type == 1:
                require(images[0]["role"] == "gallery_composition_background" and
                        all(r["role"] == "gallery_composition_candidate" for r in images[1:]), ("composition", tab, row))
                # Only the named backdrop is a standalone gallery-library key.
                item["background"] = images[0]["name"]
                selected = images[:1]
            else:
                require(image_type == 0 and all(r["role"] == "gallery_image" for r in images), ("image role", tab, row))
                item["candidate_names"] = [r["name"] for r in images]
                selected = images
            for rec in selected:
                require(rec["key"] not in mapped, ("multiple primary slots", rec["key"]))
                mapped[rec["key"]] = (item, rec)
        else:
            require(tab == (4 if op == 0x13A else 5) and not images, ("non-picture", tab, row))
            item["slot_type"] = "replay" if op == 0x13A else "movie"
            item["target"] = covers[0]["variant"]["target"]
        slots.append(item)
    require(Counter(x["opcode"] for x in slots) == {"0x139": 66, "0x13a": 9, "0x13b": 1}, "NP slot totals")
    # Reading the existing table as metadata. No flag evaluation, playback or access change.
    viewer = np_uses(db, NP + ":sysprg.arc:omakecg._bp")
    dual, = [r for r in viewer if r["role"] == "gallery backdrop selected by work" and r["name"] == "xxx02a"]
    require(dual["site"]["FILE"] == 0xA89 and dual["key"] in mapped, "NP backdrop producer")
    graphics = {r["name"]: r for r in np_uses(db, NP + ":sysprg.arc:bitmap._bp") if r["name"].startswith("SGCG")}
    state_sheets = [graphics[f"SGCG03000{state}"] for state in range(4)]
    require(all(r["site"]["FILE"] == 0x1460 and r["bindings"] == [{"slot": 0xECF}]
                and r["native_header_size"] == [322, 512, 32] for r in state_sheets), "SGCG button sheets")
    buttons = []
    # Edition-pinned instruction fields: bitmap._bp FILE 1431..1496 and omakecg._bp FILE 1BEB..1D0B.
    bitmap, view = BITMAP.read_bytes(), VIEW.read_bytes()

    def pushes(buf, p, k):
        result = []
        for _ in range(k):
            n = buf[p] + 1
            require(n in (1, 2), ("expected push width", hex(p)))
            result.append(int.from_bytes(buf[p + 1:p + n + 1], "little"))
            p += 1 + n
        return result

    ypos = pushes(bitmap, 0x1431, 6)
    sy = pushes(view, 0x1BEE, 6)
    height, width = pushes(bitmap, 0x1494, 1)[0], pushes(bitmap, 0x1491, 1)[0]
    require(sy == [106 + y for y in ypos] and (width, height) == (322, 81), "button crop")
    for tab in range(6):
        heading = graphics[f"SGCG010{tab}00"]
        require(heading["bindings"] == [{"slot": 0x7B3 + tab}] and heading["site"]["FILE"] == 0x15B0 and
                heading["native_header_size"] == [350, 31, 32], ("heading", tab))
        buttons.append(dict(tab=tab, sheet_rect=[0, ypos[tab], width, height], button_xy=[15, sy[tab]],
                            sprite_slots=[0x781 + 4 * tab + i for i in range(4)],
                            heading=heading["name"], heading_asset_key=heading["key"], heading_slot=0x7B3 + tab,
                            heading_xy=[627, 105], label_text=None))
    return slots, mapped, dual, buttons, state_sheets, raw


def page_rows(objects, link_keys, sob, mapped, dual, buttons):
    by_key = {}
    for slot in sob:
        if slot["slot_type"] != "cg":
            continue
        for n, name in enumerate(slot["candidate_names"]):
            k = "Prelude:PIC.LPK/" + name.lower() + ".elg"
            require(k in objects and k not in by_key, ("Prelude key", k))
            by_key[k] = (slot, n)
    result = []
    for key, origin in sorted(objects.items()):
        source = origin["source"]
        evidence = [rel(LINKS) + "#origins.asset_key=" + key]
        record = dict(source=source, asset_key=key, source_name=origin["name"], version=VERSIONS[source],
                      original_sha256=origin["original_sha256"], links=sorted(link_keys[key]),
                      page=None, page_confidence=None, slots=[], routes=[], character_category=None,
                      confidence="low", review=True, evidence=evidence)
        if source == "Prelude":
            evidence.extend([rel(SIX) + "#original_asset/" + key,
                             rel(SOB) + "#CODE=0x4004..0x4010,0x4018..0x76CB"])
            if key in by_key:
                item, n = by_key[key]
                tab, row = item["tab"], item["row"]
                side = item["write_operand_pc"][n]
                evidence.extend([rel(SOB) + f"#CODE={item['call_pc']:#x},{side:#x},0xC2C0",
                                 rel(ASSETS) + "#SYS.LPK/" + item["cover"].lower() + ".elg"])
                slot = dict(tab=tab, row=row, candidate_index=n, count=len(item["candidate_names"]),
                            cover=item["cover"], branch_pc=item["branch_pc"], call_pc=item["call_pc"],
                            write_operand_pc=side, cover_pc=item["cover_pc"])
                record.update(page=tab, page_number=tab + 1, page_confidence="high", slots=[slot],
                              category="registered_picture", via="SOB0.gallery.PIC",
                              reason="原版图片槽及差分写入次序可复核。三个分页按槽分布，存在跨页组，没有该页专属人物标签。")
            else:
                record.update(category="not_in_picture_table", via="SOB0.gallery.PIC.no_match",
                              reason="三页 PIC 图片注册表无此原键。未列入不能单独证明是背景、插片或无人物。")
        else:
            evidence.append(rel(FIVE) + "#asset/" + key)
            if key in mapped:
                item, rec = mapped[key]
                tab, row = item["tab"], item["row"]
                n = rec["variant"]["candidate_index"]
                require(rec["name"].lower() == origin["name"].lower(), key)
                evidence.extend([rel(FIVE) + "#asset_use/" + rec["use_id"],
                                 rel(BCS) + f"#CODE={item['code']:#x},FILE={item['file_offset']:#x}",
                                 rel(BITMAP) + "#FILE=0x1431..0x1496,0x158B..0x15CA",
                                 rel(VIEW) + "#FILE=0x1BEB..0x1D0B,0x2491..0x249D"])
                slot = dict(tab=tab, row=row, candidate_index=n, count=item["candidate_count"],
                            covers=[x["name"] for x in item["covers"]], image_type=rec["variant"]["image_type"],
                            heading=buttons[tab]["heading"], code=item["code"], file_offset=item["file_offset"],
                            use_id=rec["use_id"], registered_key=rec["recipe"]["registered_key"])
                record.update(page=tab, page_confidence="high", slots=[slot], via="BCS139." + rec["role"])
                if rec["role"] == "gallery_composition_background":
                    record.update(category="composition_background",
                                  reason="本键为原生合成行的底图。合成时另行叠加人物，页内的角色名不能登记为底图出镜。")
                elif key == dual["key"]:
                    record.update(category="picture_and_gallery_backdrop", backdrop_use=dual["use_id"],
                                  reason="本键兼作第 5 号标签的大图和鉴赏底图，两次调用均保留。原版画廊用途不证明画中人物。")
                    evidence.extend([rel(FIVE) + "#asset_use/" + dual["use_id"], rel(VIEW) + "#FILE=0xA89"])
                elif tab == 1:
                    record.update(category="registered_picture",
                                  reason="同页登记 ORE 图片和单列的 ASU 合成行。指令中未见该页人物名，不能据此认定本图人物。")
                else:
                    require(tab == 3, ("unexpected NP picture", key))
                    record.update(category="registered_picture",
                                  reason="同页登记 ORE、XXX 图片以及 HIY、SAK 合成行。混排页位不能判定每幅图的人物。")
            else:
                evidence.append(rel(FIVE) + "#asset_use/" + NP + ":data01100.arc:setupforomake")
                record.update(category="not_in_picture_table", via="BCS139.no_match",
                              reason="本版目录的完整图片与合成底图记录未命中该原键。其他用途和人物归属另核。")
        result.append(record)
    return result


def render():
    for file, expected in PIN.items():
        require(digest(file.read_bytes()) == expected, ("edition mismatch", rel(file)))
    assets = {(r["archive"], r["name"].lower()) for r in lines(ASSETS)}
    sob, bounds, base, relocations = sob_gallery(assets)
    with closing(database(FIVE)) as five, closing(database(SIX)) as six:
        objects, keys = origins(five, six)
        np_slots, mapped, dual, buttons, sheets, raw = np_pages(five)
    require(not {r["key"] for r in raw if r["role"] == "gallery_composition_candidate"} & objects.keys(),
            "new portrait keys need a separate composition layer")
    rows = page_rows(objects, keys, sob, mapped, dual, buttons)
    groups = sob + np_slots
    panels = {
        "build": BUILD, "origin": "Native tab, row and candidate_index are zero-based. UI labels not read from images.",
        "Prelude": {"source": rel(SOB), "code_file_base": base, "switch_table_pc": 0x4004,
                    "branch_pc": bounds[:4], "merge_pc": bounds[4], "entry_pc": 0x3D44,
                    "page_call_operand_pc": [0x949C, 0xA360, 0xAE1C, 0xB834],
                    "format_operand_pc": {"SYS": [0x36FC, 0x3954], "PIC": [0xC2C0]},
                    "system_files": sorted(name for archive, name in assets if archive == "SYS.LPK" and name.startswith("ga_")),
                    "buttons": prelude_buttons(assets, relocations), "layout_data": rel(LAYOUT),
                    "button_evidence": [rel(SOB) + "#CODE=0x8764,0x877C,0x8BC0,0xA360,0xAE1C",
                                        rel(LAYOUT) + "#LGM=0x07..0xD4"],
                    "slot_counts": [sum(r["tab"] == t for r in sob) for t in range(4)]},
        "NP": {"version": NP, "setup": rel(BCS), "code_file_base": 80, "viewer": rel(VIEW), "button_loader": rel(BITMAP),
               "state_sheets": [{"name": r["name"], "key": r["key"], "slot": r["bindings"][0]["slot"],
                                 "dimensions": r["native_header_size"], "use_id": r["use_id"]} for r in sheets],
               "buttons": buttons,
               "evidence": [rel(BITMAP) + "#FILE=0x1431..0x14CD,0x158B..0x15CA",
                            rel(VIEW) + "#FILE=0x1BEB..0x1D0B,0x2470..0x249D,0x21C5,0x13B8,0x1428"],
               "slot_counts": [sum(r["tab"] == t for r in np_slots) for t in range(6)]},
    }
    info = {"build": BUILD, "edition_sha256": {rel(f): h for f, h in PIN.items()},
            "sources": {s: dict(Counter(r["category"] for r in rows if r["source"] == s)) for s in VERSIONS},
            "np_setup_projection_sha256": digest(jsonl(raw)), "np_setup_uses": len(raw),
            "gallery_keys": sum(any(k.startswith("g:") for k in r["links"]) for r in rows),
            "linked_keys": len(rows), "linked_uses": sum(len(r["links"]) for r in rows),
            "slot_rows": len(groups), "page_hits": sum(r["page"] is not None for r in rows),
            "personal_page_overrides": sum(bool(r["routes"]) for r in rows)}
    return {"pages.jsonl": jsonl(rows), "groups.jsonl": jsonl(groups),
            "panels.json": pretty(panels), "summary.json": pretty(info)}


def main():
    require(sys.argv[1:] in ([], ["--write"]), "usage: python -B build_pages.py [--write]")
    outputs = render()
    for name, data in outputs.items():
        path = HERE / name
        if sys.argv[1:] == ["--write"] and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        require(path.read_bytes() == data, ("candidate differs", name))
        print(name, digest(data))


if __name__ == "__main__":
    main()
