"""Read-only cross-check of original_extra. No gallery renderer, BP execution or image input."""
import contextlib
import hashlib
import io
import itertools
import json
import re
import sqlite3
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
Q = HERE.parent
ROOT = Q.parents[4]
LIB = ROOT / "工具/_bgi_ref/bgi_asdis/src"
PR = ROOT / "工程/我们没有翅膀 前奏诗"
NP = ROOT / "工程/涅布＊普拉斯/解包"
ASSET_DB = ROOT / "工具/五源素材索引/asset-index.sqlite3"
SCENE = "np-v101-bgi1539:data01100.arc:setupforomake"


def check(value, label):
    if not value:
        raise ValueError(label)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(name):
    return [json.loads(x) for x in (HERE / name).read_text("utf-8-sig").splitlines()]


def read(name):
    return json.loads((HERE / name).read_bytes())


def coverage(pages, groups, report):
    check(len(groups) == 114 and len(pages) == 261, "unique pages and groups")
    expected = defaultdict(set)
    for rec in rows("../links/links.jsonl"):
        for k in rec["source_keys"]:
            if k.startswith(("Prelude:", "np-v101-bgi1539:")):
                expected[k].add(rec["key"])
    check(len(expected) == report["linked_keys"] == len(pages), "source-key universe")
    check(sum(map(len, expected.values())) == report["linked_uses"] == 434, "source-key associations")
    check(sum(any(x.startswith("g:") for x in v) for v in expected.values()) == report["gallery_keys"] == 244, "original IDs")
    check({k: set(x["links"]) for k, x in pages.items()} == expected, "source-key membership")
    check(Counter((r["source"], r["page"]) for r in pages.values()) == {
        ("NP", 1): 47, ("NP", 3): 7, ("NP", 5): 1, ("NP", None): 29,
        ("Prelude", 0): 17, ("Prelude", 1): 15, ("Prelude", 2): 17, ("Prelude", None): 128
    }, "page totals, including selector zero")
    check(sum(len(r["slots"]) for r in pages.values()) == report["page_hits"] == 104, "matches")
    for k, row in pages.items():
        check(not {"preview_ok", "unlocked", "access", "admit", "people", "primary"} & row.keys(), "no visibility fields")
        check(row["review"] and not row["routes"] and row["character_category"] is None and row["confidence"] == "low", k)
        check(row["page_confidence"] == ("high" if row["slots"] else None), k)
        check(row["evidence"] and all(x.startswith(("工程/", "工具/")) and "\\" not in x for x in row["evidence"]), k)
        if row["page"] is None:
            check(not row["slots"] and row["category"] == "not_in_picture_table", k)
            continue
        item, = row["slots"]
        check(item["tab"] == row["page"], k)
        group = groups[(row["source"], item["tab"], item["row"])]
        if group["slot_type"] == "composition":
            check(item["candidate_index"] == 0 and group["background"].lower() == row["source_name"]
                  and row["category"] == "composition_background", k)
        else:
            name = group["candidate_names"][item["candidate_index"]]
            check(name.lower() == Path(row["source_name"]).stem and item["count"] == len(group["candidate_names"]), k)


def prelude(pages, groups, info):
    b = (PR / "解包/SCRIPT/gallery.sob").read_bytes()
    p = struct.unpack_from("<I", b, 4)[0] + 16
    check(p == info["code_file_base"] == 0x7D10, "Prelude code offset")
    words = lambda pc: struct.unpack_from("<I", b, p + pc)[0]
    # Read compiled code bytes directly, including every assignment of a name in all four branches.
    bounds = [words(pc) - 0x1844008 for pc in (0x4004, 0x4008, 0x400C, 0x4010)] + [0x7A74]
    check(bounds == [0x4018, 0x52B8, 0x6320, 0x76CC, 0x7A74], "Prelude table")
    check(info["branch_pc"] == bounds[:-1] and info["slot_counts"] == [12, 12, 10, 4], "Prelude branch totals")
    for tab in range(4):
        slots = [groups[("Prelude", tab, j)] for j in range(info["slot_counts"][tab])]
        found = {8: [], 31: []}
        for off in range(bounds[tab], bounds[tab+1], 4):
            cmd = words(off)
            if cmd not in found:
                continue
            pos = words(off + 4) - 0x1844008
            if not (0xD55C <= pos < len(b) - p):
                continue
            raw = b[p + pos:b.index(0, p + pos)]
            if re.fullmatch(rb"[A-Z_]+\d\d[A-Z]?", raw):
                found[cmd].append((off+4, raw.decode()))
        check(found[8] == [(x["cover_pc"], x["cover"]) for x in slots], ("SYS order", tab))
        check(found[31] == [(off, name) for x in slots for off, name in zip(x["write_operand_pc"], x["candidate_names"])],
              ("name assignments", tab))
        check(len(found[31]) == (17, 15, 17, 4)[tab], ("picture count", tab))
        for slot in slots:
            for idx, name in enumerate(slot["candidate_names"]):
                key = f"Prelude:PIC.LPK/{name.lower()}.elg"
                if tab != 3:
                    record = pages[key]
                    check(record["page_number"] == tab+1 and record["slots"][0]["candidate_index"] == idx, key)
                else:
                    check(name == f"BURU{slot['row'] + 1:02d}" and key not in pages, "theater isolated")
    check(groups["Prelude", 2, 5]["candidate_names"] == ["TEN53C", "TEN53B", "TEN53", "TEN53A"], "TEN53 source order")
    check([groups["Prelude", t, r]["cover"] for t,r in ((0,11),(1,0),(1,11),(2,1))] ==
          ["MIS52", "MIS53", "NAR01", "NAR02"], "cross-page breaks")
    lgm = (PR / "素材提取/系统数据/SYS/ga_bg.gmp").read_bytes()
    ids = re.findall(rb"GA_[A-Z_0-9]+\.ELG", lgm)
    check([s.decode() for s in ids] == [row["sprite"] for row in info["buttons"]], "button order")
    check([r["rect"] for r in info["buttons"]] ==
          [[534,520,55,35],[614,520,55,35],[694,520,55,35],[230,571,80,26],
           [320,571,90,26],[420,571,100,26],[420,571,100,26],[530,571,70,26]], "button layout")
    for term in ["ブルブル劇場", "イベント画像", "タイトル画面"]:
        check(term.encode("cp932") in b[p + 0xDAD5:p + 0xDB56], "system mode label")


def navelslots(pages, groups):
    with contextlib.closing(sqlite3.connect(ASSET_DB.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        records = [json.loads(row[0]) for row in db.execute(
            "SELECT record_json FROM asset_use WHERE scene=? AND source='NP' ORDER BY use_id", (SCENE,))]
    check(len(records) == 2032, "NP metadata count")
    script = (NP / "data01100.arc/setupforomake").read_bytes()
    matches, slots = set(), set()
    for rec in records:
        v = rec["variant"]
        key = ("NP", v["tab"], v["row"])
        slots.add(key)
        slot = groups[key]
        check(slot["file_offset"] == rec["site"]["FILE"] == rec["site"]["CODE"] + 80, key)
        opcode = struct.unpack_from("<I", script, slot["file_offset"])[0]
        check(opcode == {"replay": 0x13A, "movie": 0x13B}.get(slot["slot_type"], 0x139), key)
        if rec["role"] == "gallery_thumbnail":
            check(any(r["name"] == rec["name"] and r["key"] == rec["key"] for r in slot["covers"]), key)
        if rec["role"] in ("gallery_image", "gallery_composition_background") and rec["key"] in pages:
            entry = pages[rec["key"]]
            item, = entry["slots"]
            check((item["tab"], item["row"], item["candidate_index"], item["image_type"], item["use_id"]) ==
                  (v["tab"], v["row"], v["candidate_index"], v["image_type"], rec["use_id"]), key)
            matches.add(rec["key"])
    check(len(matches) == 55 and len(slots) == 76, "NP exact source hits")
    check(groups["NP", 5, 9]["slot_type"] == "movie", "movie retains row 9")
    check([groups["NP", 4, j]["target"] for j in (2,3,4)] == ["a01_c0", "a05_b1", "a05_c1"], "separate replays")
    check({x["source_name"] for x in pages.values() if x["category"] == "composition_background"} ==
          {"bg39", "bg41", "bg29", "bg30", "bg12b", "bg84"}, "standalone backgrounds")
    dual, = [x for x in pages.values() if x["category"] == "picture_and_gallery_backdrop"]
    check(dual["source_name"] == "xxx02a" and dual["page"] == 5 and dual["backdrop_use"], "both roles of xxx02a")
    total_cases = 0
    for t, r, flags in [(1,12,[61]), (1,13,[59]), (3,1,[66,67,68,69])]:
        slot = groups["NP", t, r]
        cases = []
        for cover in slot["covers"]:
            check(cover["choice"]["tested_flag_order"] == flags, "thumbnail conditions")
            cases.extend(tuple(a) for a in cover["choice"]["flag_combinations_yielding_name"])
        check(sorted(cases) == list(itertools.product((0, 1), repeat=len(flags))), "every choice once")
        total_cases += len(cases)
    return total_cases


def np_buttons(info):
    # Inspect only two decoded system BP instruction streams using the project's existing parser.
    tools = {"bp/bpdis.py": "bfb35d8bb9ff800722537b713290a547e87402c6e40805c42da466664003655b",
             "bp/bpop.py": "f61b22fce50dae59a2e5d2fd5a4c54206ecdf5670da08ae776e004ca7f3cb95c",
             "common/asdis.py": "0d784376c8c3a87aed37ecdf02926ec4cbc35d73af59a3275b23363c94e5745f"}
    for name, fingerprint in tools.items():
        check(sha(LIB / name) == fingerprint, ("BP parser", name))
    sys.path[:0] = [str(LIB/"common"), str(LIB/"bp")]
    import bpdis
    import bpop
    bpop.set_text_encoding("cp932")

    def scan(name, expected):
        src = (NP / "sysprg.arc" / (name + "._bp")).read_bytes()
        with contextlib.redirect_stdout(io.StringIO()):
            ops = bpdis.parse(src[16:])[0]
        for pos, op in expected.items():
            check(ops.get(pos-16) == op, (name, hex(pos)))
        return len(expected)

    checked = scan("bitmap", {
        0x1441:"copystack(0x2, 0x6)", 0x1453:'push_string("SGCG03000%d")', 0x1457:"push_word(0xecf)",
        0x1460:"grp1(0x10)", 0x1469:"push_word(0x780)", 0x1474:"push_byte(0x4)",
        0x1491:"push_word(0x142)", 0x1494:"push_byte(0x51)", 0x1496:"grp1(0x1f)", 0x14AA:"push_byte(0x6)",
        0x159A:'push_string("SGCG010%d00")', 0x159E:"push_word(0x780)", 0x15A1:"push_byte(0x33)",
        0x15B0:"grp1(0x10)", 0x15C4:"push_byte(0x6)"})
    checked += scan("omakecg", {
        0x13B8:"grp1(0x10)", 0x1428:"grp1(0x10)", 0x21C5:"grp1(0x10)",
        0x1BFF:"copystack(0x2, 0x6)", 0x1C05:"push_word(0x780)", 0x1C08:"push_byte(0x1)",
        0x1C42:"push_byte(0xf)", 0x1C8A:"push_base_offset(0x1e8)", 0x1C8F:"eq()",
        0x1C95:"push_byte(0x3)", 0x1C9D:"push_byte(0x2)", 0x1CEE:"push_byte(0x4)", 0x1D05:"push_byte(0x6)",
        0x1D07:"lt()", 0x2476:"push_word(0x273)", 0x2481:"push_byte(0x69)", 0x2491:"push_word(0x780)",
        0x2494:"push_byte(0x33)", 0x2497:"push_base_offset(0x1e8)", 0x249C:"add()", 0x249D:"move(0x2)"})
    check(len(info["buttons"]) == 6 and info["slot_counts"] == [18,19,21,5,9,4], "NP layout")
    for t, item in enumerate(info["buttons"]):
        y = [0,86,172,258,344,431][t]
        check(item["tab"] == t and item["sheet_rect"] == [0,y,322,81] and item["button_xy"] == [15,106+y], t)
        check(item["sprite_slots"] == [0x781 + t * 4 + i for i in range(4)] and item["heading_slot"] == 0x7B3 + t, t)
        check(item["heading"] == f"SGCG010{t}00" and item["label_text"] is None, t)
    return checked


def prior_classification(pages):
    old = {r["key"]: r for r in rows("../links/links.jsonl")}
    kinds, conflicts, other_origin = Counter(), [], Counter()
    for name, page in pages.items():
        if not page["slots"]:
            continue
        for key in page["links"]:
            relation = old[key]
            tag = page["category"]
            kinds[tag, relation["old_kind"]] += 1
            if relation.get("selected_source_key") and relation["selected_source_key"] != name:
                other_origin[tag] += 1
            if ((tag == "registered_picture" and relation["old_kind"] == "background")
                    or (tag == "composition_background" and relation["old_kind"] == "cg")):
                conflicts.append([name, key])
    return {"prior_category_pairs": {" / ".join(keys): n for keys, n in kinds.items()},
            "pair_conflicts": conflicts, "other_selected_origin": dict(other_origin)}


def regressions(pages, groups, report):
    """Reject common bad joins using in-memory copies only."""
    import copy
    cases = 0
    for key, field, replacement in (
        ("Prelude:PIC.LPK/asu51.elg", "page", None),
        ("Prelude:PIC.LPK/asu51.elg", "routes", ["asuka"]),
        ("np-v101-bgi1539:data02300.arc:81", "category", "registered_picture"),
        ("np-v101-bgi1539:data02200.arc:0", "preview_ok", True),
    ):
        mutated = copy.deepcopy(pages)
        mutated[key][field] = replacement
        try:
            coverage(mutated, groups, report)
        except ValueError:
            cases += 1
        else:
            raise ValueError(("bad join accepted", key, field))
    wrong = copy.deepcopy(groups)
    wrong["Prelude", 2, 5]["candidate_names"].sort()
    try:
        coverage(pages, wrong, report)
    except ValueError:
        cases += 1
    else:
        raise ValueError("alphabetical sort accepted")
    return cases


def main():
    raw, slots = rows("pages.jsonl"), rows("groups.jsonl")
    report, panels = read("summary.json"), read("panels.json")
    for name, expected in report["edition_sha256"].items():
        check(sha(ROOT / name) == expected, ("source", name))
    pages = {r["asset_key"]: r for r in raw}
    groups = {(r["source"], r["tab"], r["row"]): r for r in slots}
    check(len(pages) == len(raw) and len(groups) == len(slots), "no repeated keys")
    coverage(pages, groups, report)
    prelude(pages, groups, panels["Prelude"])
    choices = navelslots(pages, groups)
    bp = np_buttons(panels["NP"])
    negative = regressions(pages, groups, report)
    if (HERE/"freeze.json").exists():
        for name, expected in read("freeze.json")["sha256"].items():
            check(sha(HERE/name) == expected, ("frozen file", name))
    print(json.dumps(dict(result="PASS", rejected_mutations=negative, edition_files=len(report["edition_sha256"]), bp_checks=bp,
                          original_keys=len(pages), slot_rows=len(groups), matches=report["page_hits"],
                          associations=report["linked_uses"], verified_thumbnail_choices=choices,
                          personal_assignments=report["personal_page_overrides"], **prior_classification(pages)), sort_keys=True))


if __name__ == "__main__":
    main()
