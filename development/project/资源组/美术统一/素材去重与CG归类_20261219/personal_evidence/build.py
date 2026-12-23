"""WINGS-ART-01/personal_evidence r01. The current cast is intentionally not a build input."""
import csv
import json
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

OUT = Path(__file__).resolve().parent
Q = OUT.parent
W = Q.parents[2]
ROOT = W.parents[1]
TMP = ROOT / "临时/Prelude接入审查-20261129/incoming/combined/stage-work"
LINKS = Q / "links/links.jsonl"
CALLS = Q / "links/calls.jsonl"
BASE = OUT / "baseline.json"
SCRIPT = W / "编程组/Godot正式工程/重制攻坚-20261212/script/母稿"
STAGE = W / "资源组/剧本/Godot正式剧本/逐场演出/OTA/ota-stage-r03/画面机读.jsonl"
AGE = W / "资源组/审计/分级场景规模_20261218"
OTADB = ROOT / "工具/五源素材索引/asset-index.sqlite3"
PREDB = W / "资源组/游戏资源库/六源运行库/r05/catalog.sqlite3"
ARCHIVE = ROOT / "临时/明日香与亚衣_原尺寸CG.zip"
ART_INDEX = W / "资源组/美术统一/清单_CG背景.tsv"
OLD = W / "UI组/_工作/ISSUE-20260924-08_鉴赏模式/CG候选集/清单.tsv"
TERMS = ROOT / "工程/我们没有翅膀 前奏诗/作品skill/术语表.md"
FILES = {}
SNAPSHOT = "a36ee3a90348c5c67e60d2005482650ff2c8dba1c1b1ea7addfd540104985217"
EDITORIAL = ("asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki")
ASUKA, KYO, TAKASHI = "渡来明日香", "山科京", "羽田鹰志"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def rel(p):
    return p.relative_to(ROOT).as_posix()


def get(p):
    data = p.read_bytes()
    digest = sha256(data).hexdigest()
    check(FILES.setdefault(rel(p), digest) == digest, ("input changed", rel(p)))
    return data


def json_rows(p):
    return [json.loads(x) for x in get(p).decode("utf-8-sig").splitlines() if x.strip()]


def tab(p):
    return list(csv.DictReader(get(p).decode("utf-8-sig").splitlines(), delimiter="\t"))


def packed(a):
    return "".join(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
                   for x in a).encode()


def formatted(a):
    return (json.dumps(a, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def ro(p):
    conn = sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True)
    conn.execute("PRAGMA query_only=ON")
    return conn


def file_for(v):
    stem = v.split(":")[-1].split(".")[0]
    folder = "p01-next" if stem.startswith("p01") else (
        "p02-wide-crop-next" if stem == "p02_01c" else "p02-p04-next")
    return TMP / folder / (stem + "-stage-program.json")


def boundary(rows, pc):
    return next((r for r in rows if r["pc"] > pc and r["method"] in {
        "shot_named", "shot_numbered", "bg_prepare", "solid_prepare", "fade_solid", "clear_group"}), None)


def prelude_site(scene, pc, key, conn, programs):
    sql = ("SELECT DISTINCT role FROM original_use WHERE source='Prelude' AND scene=? "
           "AND coordinate='CODE' AND pc=? AND asset_key=?")
    roles = sorted(x[0] for x in conn.execute(sql, (scene, pc, key)) if x[0])
    check(roles, (key, scene, pc))
    rec = dict(reference=rel(PREDB) + "#original_use/" + scene + "/CODE=" + str(pc),
               original_roles=roles, inspection="index")
    if scene == "staff.sob":
        rec.update(inspection="credits_index")
        return rec
    path = file_for(scene)
    if path not in programs:
        programs[path] = json.loads(get(path))
    doc = programs[path]
    rows = doc["rows"]
    r, = [r for r in rows if r["pc"] == pc and r["args"].get("asset_key") == key]
    check(r["scene"] == scene and r["method"] in ("shot_named", "bg_prepare"), r["id"])
    check(r["source_sha256"] == doc["source_sha256"], ("script mismatch", scene))
    end = boundary(rows, pc)
    within = [x for x in rows if pc < x["pc"] and (not end or x["pc"] < end["pc"])]
    motion = []
    for follow in within:
        if follow["method"] not in ("actor_prepare", "background_zoom", "flash", "cross", "quake",
                                   "background_transform", "background_pan", "background_processing"):
            continue
        args = follow["args"]
        item = dict(pc=follow["pc"], method=follow["method"])
        for tag in ("asset_key", "x", "y", "scale"):
            if tag in args:
                item[tag] = args[tag]
        motion.append(item)
    rec.update(inspection="stage_metadata", stage_ref=rel(path) + "#rows/pc=" + str(pc),
               source_sha256=doc["source_sha256"], method=r["method"],
               clear_actors=r["args"].get("clear_actors"),
               stop_pc=end["pc"] if end else None, stop_method=end["method"] if end else None,
               separate_ops=motion)
    return rec


def ota_site(scene, pc, key, uid, gate, conn, staged):
    # For rated rows read index identifiers only. No protected scene text or script is loaded.
    row = conn.execute("SELECT site_json,scene,asset_key FROM asset_use WHERE source='OTA' AND use_id=?",
                       (int(uid),)).fetchone()
    check(row and json.loads(row[0]) == f"tob:{pc}" and row[1] == scene and row[2] == key, (scene, pc, key, row))
    result = dict(reference=rel(OTADB) + "#asset_use/use_id=" + uid, use_id=int(uid))
    if gate == "restricted":
        result["inspection"] = "rated_index_only"
    elif (scene, pc, key) in staged:
        line, native = staged[scene, pc, key]
        check(native["op"] == 34, ("not a picture command", scene, pc))
        result.update(inspection="stage_metadata", stage_ref=rel(STAGE) + "#L" + str(line),
                      opcode=native["op"], source_sha256=native["source_sha256"])
    else:
        check(key == "ota:pic.lpk:e_mis54.elg" and uid == "73048", ("missing stage", key))
        result["inspection"] = "named_scene_index_only"
    return result


# These are short, manually reviewed locator tests on ordinary scenes. No raw lines are exported.
ANCHORS = {
    "ASU54": [
        ("p02_01e", 1256, 17, 1992, ("渡来", "机", "突っ伏"), ("渡来", "趴在", "桌上"), "action"),
        ("p01_01d", 5008, 44, 5928, ("突っ伏",), ("趴在", "桌上"), "after_fade")],
    "MIY54": [
        ("p01_01c", 17728, 142, 18096, ("列", "山科", "京"), ("队尾", "山科京"), "action"),
        ("p02_01d", 1836, 21, 2664, ("目", "羽田"), ("羽田", "睁圆"), "action"),
        ("p02_01d", 1836, 40, None, ("羽田", "タカシ"), ("羽田鹰志",), "name_context_only")],
    "ASU53": [
        ("p03_01c", 3168, 38, 4808, ("羽田", "先輩"), ("站着", "羽田前辈"), "viewpoint"),
        ("p03_01c", 3168, 43, 5360, ("羽田", "先輩"), ("画面", "羽田前辈"), "viewpoint")],
    "ASU55": [
        ("p01_01d", 13560, 87, 13652, ("羽田",), ("羽田",), "address"),
        ("p03_01d", 14756, 111, 15032, ("渡来", "呼", "教室"), ("渡来", "叫他", "教室"), "action"),
        ("p03_01d", 14756, 117, 15584, ("渡来", "笑", "顔"), ("渡来", "笑", "脸"), "viewpoint")],
    "MIY51": [("p02_01b", 14336, 105, None, (), ("被褥", "躺在"), "first_person")],
    "MIY55": [("p02_01e", 6256, 54, None, (), ("表情图标",), "not_expression")],
    "MIS54": [("p03_01d", 10208, 90, None, (), ("背影", "看不见"), "negative_context")],
    "MIY52": [("p02_01b", 19836, 171, None, (), ("笑容",), "separate_layers")],
}
NAMED = {"ASU54": [ASUKA], "ASU55": [ASUKA], "MIY54": [KYO, TAKASHI]}


def contexts(row, sites):
    out = []
    for short, call, line, pos, jp, cn, scope in ANCHORS.get(row["label"], []):
        check(row["age_gate"] == "all_ages", "text gate")
        scene = "Prelude:" + short + ".sob"
        entry, = [r for r in sites if r["scene"] == scene and r["pc"] == call]
        f = SCRIPT / "otp" / (short + ".tsv")
        cue = tab(f)[line - 2]
        pc = int(cue["原位"].split(":")[1])
        check((pos is None or pos == pc) and pc > call and all(t in cue["日文"] for t in jp)
              and all(t in cue["中文"] for t in cn), ("text locator changed", short, line))
        inside = entry["stop_pc"] is None or pc < entry["stop_pc"]
        check(inside == (scope not in {"after_fade", "name_context_only"}), (scope, pc, entry["stop_pc"]))
        if scope == "after_fade":
            check(entry["stop_method"] == "fade_solid" and entry["stop_pc"] == 5464, "fade boundary")
        if scope == "action":
            check(entry["clear_actors"] and not any(x["method"] == "actor_prepare" and x["pc"] <= pc
                                                    for x in entry["separate_ops"]), ("actor overlay", scene))
        out.append(dict(scene=scene, call_pc=call, cue_pc=pc, within_command_interval=inside,
                        scope=scope, reference=rel(f) + "#L" + str(line)))
    return out


# Observations concern the role and boundaries of the source call. They describe no unseen pixels.
REASON = {
    "AI_62": "本版混合页和原始调用均无角色字段。旧命名副本只提供文件名，三库记录无等长文件，无法凭目录确认原件或出镜人。",
    "AI_62A": "同一场两次独立取用该差分。混合页和背景图操作没有人物标注，旧命名副本也未列这一差分。",
    "AI_62B": "原场末次切换到该差分。独立图号不标识人物，不能从同槽其他候选移入角色。",
    "MIS54": "后日谈的命名图调用和前奏诗的独立命名镜头各自保留。前奏诗的背影描述涉及已不可见的对象，不能认定该对象或观察者入画。",
    "MIS62": "混合页第 2 槽调用一张图，随后另有舞台操作。目录和调用都未把人物名绑定到图中对象。",
    "MIS62A": "同一场另换本差分，无法从前一候选推定这张图的主体。原场索引没有角色构图字段。",
    "ASU51": "原图调用会清除前景。交谈者和观察视角不能确定图里的主体、同框人数或动作方向。",
    "ASU51A": "下一张图独立清除前景，随后准备纯色画面。前一张的角色假设不能顺延至该差分。",
    "ASU52": "入图后另有震动指令。人物称呼和震动没有绑定同一画内对象，不能据此定位主角。",
    "ASU53": "两个场次均调用本键且各有闪光。观察者提及羽田前辈，未给出全图构图，保留称谓线索，不用同页或姓氏定人。",
    "ASU54": "一个视角明确点名渡来并描述伏桌姿态。另一视角对应的自述在淡出之后，只作语境。片尾再用没有新增画面标注。",
    "ASU55": "两处调用都涉及同一次招呼，观察视角点出渡来及其表情。谈及的另一位和观察者是否同时在画面里没有明示。",
    "MIS52": "两个场次都有同一放大与位移指令。能证明重复使用同一构图范围，无法将镜头坐标单独绑定到人物。",
    "MIS53": "原键单独登记，入图会清除前景。对话双方均未通过构图标签绑定到底图。",
    "MIS55": "一个场次先准备底图，另一场次在本图后另行加载多组 CHR。后续立绘和底图身份必须分开。",
    "MIY51": "多次重新取图，含准备后切入及直接切换。第一人称动作没有单独标明观察者在画面中的位置。",
    "MIY51A": "两场分别登记本差分，调用前后的说话人不能替代该差分自身的人物标注。",
    "MIY51B": "本差分有多次切换和处理，遇到纯色、编号镜头或再次准备即截断关联。次数与独白不作为主角依据。",
    "MIY52": "命名图后有独立的 CIN007 和 CIN064 插片。文字里的表情描述不足以把叠层人物或观察者登记到底图。",
    "MIY53": "正文和片尾各使用一次，正文随后独立换差分。片尾顺序、独白视角都没有提供画内人物绑定。",
    "MIY53A": "清除原立绘后切入本差分。段内其他发言对象不能直接登记为图中人物。",
    "MIY53B": "第三次取用的图有独立切换时间。未找到对应此图的画面标注或完整人物关系。",
    "MIY54": "一个视角点出山科京的排队位置，另一视角描述羽田的眼部动作，后文补齐全名。只记录动作关联，未证两人同框或主次。",
    "MIY55": "两场多次取图。与表情有关的用词指图标，不能据此认定人物表情或出镜。",
}
for suffix in ("", "A", "B"):
    REASON["MIY61" + suffix] = "本差分在同一场次有独立切回点。原页为混合页，图像操作记录只指定底图和切换，发言人转换不能指认画中主体。"
for number in (62, 63):
    for suffix in ("", "A", "B", "C"):
        REASON["MIY" + str(number) + suffix] = "分级项目只查原键、调用和目录索引。分级统计的角色栏直接取旧路线，与原主张同源。混合页没有补足逐图主角证据。"


def native_metadata(mapped):
    menus = {}
    for folder in ("original_extra", "original_ota"):
        path = Q / folder / "pages.jsonl"
        for n, rec in enumerate(json_rows(path), 1):
            if rec["asset_key"] not in mapped:
                continue
            if rec.get("page") is None:
                continue
            if rec["source"] == "Prelude":
                row = rec["slots"][0]["row"]
            else:
                row = rec["slot"]
            address = rec["asset_key"]
            check(not rec["routes"] and address not in menus, ("personal or duplicate page", address))
            menus[address] = {"tab": rec["page"], "row": row, "personal": [],
                              "reference": rel(path) + "#L" + str(n)}
    return menus


def build():
    base = json.loads(get(BASE))
    check(FILES[rel(BASE)] == SNAPSHOT, "initial 35-key cohort")
    initial = base["rows"]
    mapped = {k: r for r in initial for k in r["source_keys"]}
    check(len(initial) == 35 and len(mapped) == 36, "cohort size")
    check(set(REASON) == {r["label"] for r in initial}, "missing individual assessment")
    chosen = {x["key"]: (n,x) for n,x in enumerate(json_rows(LINKS),1) if x["key"] in {r["key"] for r in initial}}
    selected_calls = {r["asset_key"]: (i,r) for i,r in enumerate(json_rows(CALLS),1) if r["asset_key"] in mapped}
    check(set(mapped) == set(selected_calls), "missing source use")
    staged = {}
    for i, row in enumerate(json_rows(STAGE), 1):
        if row.get("scene") not in {"11_4b", "21_1a", "21_2d", "13_4b"}:
            continue
        for use in row.get("resource_uses", []):
            if use["asset_key"] in mapped:
                staged[row["scene"], row["offset"], use["asset_key"]] = i, row
    menus = native_metadata(mapped)
    index = tab(AGE / "鉴赏图.tsv")
    role_source = (AGE / "统计.py")
    code = get(role_source).decode("utf-8-sig").splitlines()
    check('role=p["routes"][0]' in code[155], "rating label provenance")
    terms = get(TERMS).decode("utf-8-sig").splitlines()
    for i, name in ((61, TAKASHI), (64, ASUKA), (69, KYO)):
        check(name in terms[i-1].replace(" ", ""), ("proper names", name))
    with ZipFile(ARCHIVE) as z:
        # Directory only. Never access a member payload.
        candidate = z.getinfo("香田亚衣_ai_62.png")
        check(candidate.file_size == 696074 and candidate.CRC == 0xFE22F518, "legacy member")
    old_ui, art = tab(OLD), tab(ART_INDEX)
    results, occurrences, programs = [], [], {}
    with closing(ro(OTADB)) as ot, closing(ro(PREDB)) as pr:
        for snapshot in initial:
            k, label = snapshot["key"], snapshot["label"]
            ln, old = chosen[k]
            check(k.startswith("g:") and set(snapshot["old_routes"]) & set(EDITORIAL)
                  and snapshot["kind"] == "cg" and not snapshot["initial_personal_routes"], k)
            check(all(old[name] == snapshot[name] for name in ("source_keys","label","sha256","old_routes","age_gate","visits")), k)
            evidence = [rel(LINKS) + "#L" + str(ln)]
            origins = []
            subset = []
            for origin in old["origins"]:
                key = origin["asset_key"]
                check(key in mapped and mapped[key]["key"] == k, key)
                c_line, calls = selected_calls[key]
                evidence.append(rel(CALLS) + "#L" + str(c_line))
                menu = menus[key]
                evidence.append(menu["reference"])
                ids = []
                for visit, all_sites in sorted(calls["calls"].items()):
                    source, scene = visit.split(":")
                    check(source == origin["source"] and visit in snapshot["visits"], visit)
                    for loc, role, uid, selector in all_sites:
                        if source == "OTA":
                            pc = int(loc.split(":")[1])
                            record = ota_site(scene, pc, key, uid, snapshot["age_gate"], ot, staged)
                        else:
                            check(source == "Prelude" and loc["coordinate"] == "CODE", key)
                            pc = loc["pc"]
                            record = prelude_site(scene, pc, key, pr, programs)
                        ident = visit + "/" + str(pc)
                        record.update(key=k, source=source, asset_key=key, site=ident, scene=visit, pc=pc,
                                      coordinate="CODE" if source == "Prelude" else "TOB_FILE", role=role,
                                      selection=selector)
                        ids.append(ident)
                        subset.append(record)
                origins.append(dict(source=origin["source"],asset_key=key,original_sha256=origin["original_sha256"],
                                    menu=menu, sites=sorted(ids)))
            subset.sort(key=lambda x: (x["scene"], x["pc"]))
            check(subset and set(snapshot["visits"]) == {s["scene"] for s in subset}, ("sites", label))
            start = len(occurrences)+1
            occurrences.extend(subset)
            evidence.append(rel(OUT/"sites.jsonl") + "#L" + str(start) + "-L" + str(len(occurrences)))
            cues = contexts(snapshot, subset)
            evidence.extend(a["reference"] for a in cues)
            if label in NAMED:
                for person in NAMED[label]:
                    evidence.append(rel(TERMS) + "#L" + str({TAKASHI:61,ASUKA:64,KYO:69}[person]))
            via = "original_action_context" if label in NAMED else "source_stage_or_menu"
            if snapshot["age_gate"] == "restricted":
                check(not cues and all(x["inspection"]=="rated_index_only" for x in subset), "rated text")
                rated, = [(line,record) for line,record in enumerate(index,2)
                          if record["source"]=="OTA" and record["asset"]==label]
                check(rated[1]["role"] == snapshot["old_routes"][0] and rated[1]["visits"] == "OTA:sc_10", label)
                evidence.extend([rel(AGE/"鉴赏图.tsv")+f"#L{rated[0]}", rel(role_source)+"#L154-L156"])
                via = "rating_index_inherits_old_route"
            if label == "AI_62":
                evidence.append(rel(ARCHIVE)+"#central-directory/香田亚衣_ai_62.png")
            historical = [i for i,r in enumerate(old_ui,2)
                          if label.lower() in {v.lower() for v in r["差分文件名列表"].split("、")}]
            legacy = [i for i,r in enumerate(art,2) if r["统一名"].lower().removesuffix(".png")==label.lower()]
            evidence.extend(rel(OLD)+f"#L{i}" for i in historical)
            evidence.extend(rel(ART_INDEX)+f"#L{i}" for i in legacy)
            results.append(dict(key=k,label=label,sha256=snapshot["sha256"],source_keys=snapshot["source_keys"],
                                origins=origins,old_routes=snapshot["old_routes"],old_basis=snapshot["old_basis"],
                                candidates=snapshot["candidates"], action_candidates=NAMED.get(label,[]),
                                context=cues, people=[],primary=[],personal_routes=[],can_identify_screen=False,
                                can_assign_personal=False,confidence="low",review=True,basis=via,
                                reason=REASON[label],evidence=evidence))
    check(len(occurrences)==76 and len({s["site"] for s in occurrences})==76,"call sites")
    check(sum(len(x["action_candidates"]) for x in results)==4,"named action candidates")
    check(len(programs)==13, "Prelude stage sources")
    specific = [x for x in json_rows(LINKS) if "ota:pic.lpk:ai_62.elg" in x["source_keys"]]
    sizes = sorted(r["bytes"] for r in specific)
    check(sizes == [626980,2092699,3038078] and candidate.file_size not in sizes, "archive identity")
    report = dict(build="WINGS-ART-01/personal_evidence-r01", cohort_sha256=SNAPSHOT, prior_cast=base["source_sha256"],
                  rows=len(results), origins=len(mapped), exact_uses=len(occurrences),
                  inspections=dict(Counter(x["inspection"] for x in occurrences)),
                  age_split=dict(Counter(x["age_gate"] for x in initial)),
                  action_candidates=NAMED, confirmed_people=sum(bool(r["people"]) for r in results),
                  personal_changes=sum(bool(r["personal_routes"]) for r in results),
                  inspected_cues=sum(len(r["context"]) for r in results),
                  legacy_ai_metadata=dict(central_directory_member=candidate.filename, member_bytes=candidate.file_size,
                                          crc32=f"{candidate.CRC:08x}", registered_bytes=sizes),
                  input_digests=FILES, original_use_databases=[rel(OTADB),rel(PREDB)])
    return {"delta.jsonl":packed(results), "sites.jsonl":packed(occurrences), "summary.json":formatted(report)}


if __name__ == "__main__":
    check(sys.argv[1:] in ([],["--write"]), "usage: python -B build.py [--write]")
    for name,data in build().items():
        path = OUT / name
        if sys.argv[1:] == ["--write"] and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        check(path.read_bytes() == data, ("output changed", name))
        print(name, sha256(data).hexdigest())
