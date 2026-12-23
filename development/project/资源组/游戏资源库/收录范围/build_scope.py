"""Project reviewed source boundaries into the published five-source catalog."""
import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
INDEX = Path("工具/五源素材索引/asset-index.sqlite3")
EVIDENCE_ROOT = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
PROJECT_SCOPE = Path("工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/统一素材索引/np-product-scope.json")
PINS = {
    "R85": ("otr-20261121/semantic-coverage/r01/summary.json", "8c7319d22c615ec00a99e5bad18dd331a02234f457e8e3afabc89d82ba5ca020"),
    "R85Review": ("otr-20261121/semantic-coverage/r02/source-inventory.json", "3a07972206b078ee21b4b436fd51a414979b3f63d63abb34ea5b2b0c076b93d6"),
    "RRoute": ("otr-20261121/route/r01/route-scope.json", "89a871f667f0748b4e135de84278494c6f03cbc206b7ae945ee0e3daf8906ef5"),
    "RCross": ("review2809-OTR-crossing-r01/R-cutpoints-audit-r01.json", "1c618c82a5bc33ea84a3ba0ff7039d32ba97eafd29d79f498ed7d4ccc25c64ab"),
    "RAlignment": ("otr-ai-control/crossing-r01/delivery-crossing-r01/source-alignment.json", "7ab163ce20888e94b6fea60de275184aac6d9dd1acda4dbf2b7f37feef242064"),
    "RDelta": ("otr-20261121/scope/r01/working-final/site-delta.json", "7307c384e7fa124fd60fab59d7314a091af6beb9197fa62704b387e937fb0206"),
    "RDeltaControl": ("otr-20261121/scope/r01/working-final/evidence.json", "74c016d674ce03ee07b0c19506892858322c6abf6f75a7a5604443f880ac2d9d"),
    "VRoute": ("otv-20261121/route-coverage-r01/data/route-scope.json", "04b063cb0a051e7ae43cb1d7f7245dae3f9e26d312821ed20e8c98a6c326b3f8"),
    "VPublic": ("otv-20261121/public-content-coverage-r02/public-scenes.tsv", "282720fa40897cdac380998605795ed13eb3731bfc367c64831629bf4bf3d4ec"),
    "VSeam": ("otv-20261121/public-content-coverage-r02/seam-contract.json", "ceab2d6c23a1c6d70e8851359d8198c239f32dbe98343561be002a553dad8a8e"),
    "NPStory": ("np-asuka-product-2922/scene-decisions-r01.json", "70089f0efcb77995890309796d100cab52eab645bc924f4133aee29977a24c3c"),
    "NPEdges": ("np-asuka-product-2922/control-contract-r01.json", "d51e1a2ab9526c2fc83149d3f65cf7bc4d1962123e191fea444a45b1feba6b88"),
    "NPAssets": (PROJECT_SCOPE.as_posix(), "3799d9907f4689187a04fbb1a0dd1673175d1053e425b8440130ff36eeeab00b"),
}
COUNTS = {"OT": 413, "OTA": 187, "OTR": 455, "OTV": 478, "NP": 151}
R_BUCKETS = {
    "r_new": ("selected", "exclusive", "scene_uses", "亚衣新增段 06A 至 20A"),
    "required_public_connection": ("selected", "required_connection", "site_only", "第四章公共控制桥，各入口有原状态与分支条件，公共正文优先 OT"),
    "required_public_tail": ("selected", "required_connection", "site_only", "20A 后的公共收尾，进入 24 依原条件，公共正文优先 OT"),
    "r_mixed_unpartitioned": ("candidate", "conditional_candidate", "candidate_uses", "早期混合场保留 R 正文与演出差异，逐记录归属待定"),
    "ot_shared_r_control_comparison": ("candidate", "conditional_candidate", "candidate_uses", "早期共用正文优先 OT，R 保留控制与原差异对照"),
    "public_exit_provenance_undecided": ("candidate", "conditional_candidate", "candidate_uses", "互斥公共出口原控制已定位，R 正文和素材采用未定"),
    "excluded_for_ai763_nonzero_only": ("candidate", "conditional_candidate", "candidate_uses", "仅在所证 Ai763 非零历史排除，保留其他进入条件"),
}
R_CROSS_REQUIRED = {
    "s03c_01d": "01D 的新选择和接收、持久写入及分支属于亚衣历史",
    "s03c_01d1": "01D 的接受后继，保留原条件和未对齐的素材候选",
    "s03c_01d2": "01D 的拒绝后继，旧 766 可能保留，保留未对齐的候选",
    "s03c_04b": "04B 的标题与缓存读取 766，正文尾依原条件分出后继",
    "s03c_04b1": "04B 的条件正文，保留原段及逐资料对照",
    "s03c_04c": "04B 的另一后继，保留按原条件汇合的接缝",
}
NP_SHARED = {
    "fadess": ("scene_uses", "A01_A0 直接调用的原开场过渡"),
    "framework": ("site_only", "明日香正文共享框架，部分表同时持有另两作品的素材请求"),
    "title._bp": ("site_only", "作品选择动作和本篇入口的原主菜单分派"),
    "scnrslct._bp": ("site_only", "原作品选择器与 work 1 入口"),
}
STATUS_RESEARCH = ("excluded", "research_only", "research_uses")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_inputs(evidence_root):
    result = {}
    pins = {}
    for name, (relative, expected) in PINS.items():
        path = (ROOT if name == "NPAssets" else evidence_root) / relative
        payload = path.read_bytes()
        digest = sha(payload)
        require(expected == digest, f"Changed evidence input {path}: {digest}")
        if name == "VPublic":
            result[name] = list(csv.DictReader(payload.decode("utf-8-sig").splitlines(), delimiter="\t"))
        else:
            result[name] = json.loads(payload)
        pins[name] = {"path": path.as_posix(), "sha256": digest}
    return result, pins


def decision(source, scene, choice, reason, evidence, level, **details):
    status, role, use_policy = choice
    return {
        "source": source, "scene": scene, "status": status, "role": role,
        "use_policy": use_policy, "reason": reason, "evidence": evidence,
        "evidence_level": level, "details": details,
    }


def indexed_sha(record):
    for field in ("source_sha256", "script_sha256", "content_sha256", "sha256"):
        if field in record:
            return record[field]
    return None


def check_sha(record, expected, label):
    if expected is not None:
        require(indexed_sha(record) == expected, f"Different source bytes for {label}")


def otr_decision(scene, record, r85, extra):
    name = scene.removesuffix(".tob")
    if name in r85:
        item = r85[name]
        bucket = item["bucket"]
        check_sha(record, item["sha256"], scene)
        status, role, policy, reason = R_BUCKETS[bucket]
        evidence = ["R85", "R85Review", "RRoute"]
        if name in R_CROSS_REQUIRED:
            status, role, policy = "selected", "required_connection", "site_only"
            reason = R_CROSS_REQUIRED[name]
            evidence.append("RCross")
        return decision(
            "OTR", scene, (status, role, policy), reason, evidence, "reviewed_source_control_slice",
            source_bucket=bucket, priority85=True, body_source="OTR" if bucket == "r_new" else "OT_first",
            original_entry_case_count=len(item["observed_entry_in_original_control"]),
        )
    if name in extra:
        return decision(
            "OTR", scene, ("candidate", "conditional_candidate", "candidate_uses"),
            "85 场之外有原控制前史或原作用点对照，仅在对应位置和条件下保留",
            sorted(extra[name]), "reviewed_source_control_slice", priority85=False, body_source="OT_first",
        )
    return decision(
        "OTR", scene, STATUS_RESEARCH, "暂作原版研究查询，超出冻结亚衣场景和控制前史清单",
        ["R85", "RRoute"], "outside_evidenced_scope", priority85=False,
    )


def otv_decision(scene, record, route, public, seam):
    if scene in route["original_sources"]:
        check_sha(record, route["original_sources"][scene]["sha256"], scene)
    if scene in route["M"]["members"]:
        return decision(
            "OTV", scene, ("selected", "exclusive", "scene_uses"),
            "独审原控制图中的美咲独有场", ["VRoute"], "reviewed_source_control_model",
        )
    if scene in public:
        row = public[scene]
        check_sha(record, row["otv_raw_sha256"], scene)
        if scene == seam["otv_scene_transfer"]["scene"]:
            choice = ("selected", "required_connection", "site_only")
            reason = "J2 正文取 OT，PSV 仅在原门槛和同代正文完成条件成立时提供 11 项后缀"
        else:
            choice = ("candidate", "conditional_candidate", "candidate_uses")
            reason = "美咲线公共前驱，沿实际选择分流，公共正文优先 OT，保留控制与未裁定差异"
        if scene == "S01_01":
            reason = "PSV 原启动控制和影片交接候选，OT 无同名原模块，此场无正文"
        return decision(
            "OTV", scene, choice, reason, ["VRoute", "VPublic", "VSeam"],
            "reviewed_source_alignment",
            public_predecessor=True, body_source="OT_first",
            same_ot_module=row["same_ot_module"] or None,
            otv_messages=int(row["otv_messages"]),
            aligned_messages=int(row["aligned_to_same_ot_module"]) if row["aligned_to_same_ot_module"] else None,
            retention_assessment=row["source_retention_assessment"],
        )
    reason = (
        "P03 为独立入口，原控制图无后继接入美咲 M 线"
        if scene in route["P03"]["members"]
        else "暂作原版研究查询，超出冻结美咲场景和公共前驱集合"
    )
    level = "reviewed_source_control_model" if scene in route["P03"]["members"] else "outside_evidenced_scope"
    return decision("OTV", scene, STATUS_RESEARCH, reason, ["VRoute"], level)


def np_decision(scene, record, story, controls):
    name = record["name"]
    category = record["category"]
    evidence = ["NPStory", "NPEdges", "NPAssets"]
    if name in story:
        check_sha(record, story[name]["sha256"], scene)
        require(category == "asuka_story_or_control", f"Unexpected NP story category {scene}")
        return decision(
            "NP", scene, ("selected", "exclusive", "scene_uses"),
            "明日香短篇原控制器 CallEx 的合法分支并集", evidence, "reviewed_source_static",
        )
    if name in controls:
        require(category == "asuka_story_or_control", f"Unexpected NP control category {scene}")
        return decision(
            "NP", scene, ("selected", "required_connection", "scene_uses"),
            "明日香原入口控制器" if name == "start_oretuba" else "明日香原结束演出与状态",
            evidence, "reviewed_source_static",
        )
    if name in NP_SHARED:
        policy, reason = NP_SHARED[name]
        return decision(
            "NP", scene, ("selected", "required_connection", policy),
            reason, evidence, "reviewed_source_static",
        )
    if category in {"shuffle_candidate", "sekajo_candidate"}:
        return decision(
            "NP", scene, STATUS_RESEARCH, "另两作剧情入口及子段，保留原源位置供查询",
            evidence, "reviewed_source_static", source_category=category,
        )
    if category in {"system", "other_shared_or_independent"}:
        return decision(
            "NP", scene, ("candidate", "conditional_candidate", "candidate_uses"),
            "共用系统或独立模块，按明日香真实调用和资产规则确认传递依赖",
            evidence, "original_index_context", source_category=category,
        )
    return decision(
        "NP", scene, STATUS_RESEARCH, "安装模块或原包研究位置",
        evidence, "original_index_context", source_category=category,
    )


def r_site(scene, offset, evidence, reason, details, status="selected"):
    key = scene + ".tob"
    return {
        "source": "OTR", "scene": key, "coordinate": "TOB", "offset": offset,
        "site": f"{key}@{offset}", "status": status, "admit_assets": False,
        "reason": reason, "evidence": [evidence], "details": details,
    }


def otr_refusal_voice(connection, alignment):
    scene = "s03c_01d2"
    key = "OTR:voice.lpk:ai_5001.ogg"
    row = next(rec for rec in alignment["scenes"] if rec["R_scene"] == scene)
    source = (ROOT / "工程/我们没有翅膀R/语料/R版SCRIPT" / f"{scene}.tob").read_bytes()
    require(sha(source) == row["R_sha256"], "Changed R refusal TOB")
    unresolved = [
        (rec["R_literal_start"], rec["R_literal_end"], rec["literal_sha256"])
        for rec in row["rows"]
        if not rec["OT_text_operand_matches"]
    ]
    require(len(unresolved) == 8, "Changed R refusal text comparison")
    require(all(sha(source[start:end]) == digest for start, end, digest in unresolved), "Changed R refusal literals")
    offset, literal_start, literal_end = 2077, 2110, 2122
    record_digest = sha(source[offset:literal_start])
    require(record_digest == "60049bba7b51a73b25cb2e3fe3d72e4e7ffbe99e1e4fe537c5573e186f82c452", "Changed R refusal voice instruction")
    require(any((start, end) == (literal_start, literal_end) for start, end, _ in unresolved), "R refusal voice has no unmatched literal")
    site = f"{scene}.tob@{offset}"
    uses = connection.execute(
        """SELECT use_id, status, resolved, record_json
           FROM asset_use WHERE source='OTR' AND scene=? AND site_json=? AND asset_key=?""",
        (f"{scene}.tob", json.dumps(site), key),
    ).fetchall()
    require(len(uses) == 1, "Missing or duplicate R refusal voice use")
    use_id, status, resolved, record = uses[0]
    native = json.loads(record)
    require(status == "direct" and resolved and native["op"] == 25 and native["end"] == literal_start
            and native["consumer"] == {"op": 16, "site": f"{scene}@2140"}, "Changed R refusal voice use")
    result = r_site(scene, offset, "RAlignment", "01D 拒绝支未对位正文的独有语音 AI_5001", {
        "source_use_id": use_id, "source_sha256": row["R_sha256"], "record_sha256": record_digest,
        "record_end": literal_start, "unmatched_literal": [literal_start, literal_end],
        "entry": {"scene": "s03c_01d.tob", "accepted_row": 1, "dispatch_offset": 15273, "V766": "retain"},
        "original_use_condition": native["condition"],
    })
    result["evidence"].extend(("RCross", "OriginalIndex"))
    result.update(admit_assets=True, asset_keys=[key])
    return result


def np_date_site(connection, control):
    framework = "np-v101-bgi1539:data01100.arc:framework"
    controller = "np-v101-bgi1539:data01100.arc:start_oretuba"
    call_sites = {item["code_offset"] for item in control["mode1_calls"]}
    chosen = []
    for site_raw, name, asset_key, record_raw in connection.execute(
        """SELECT site_json, name, asset_key, record_json
           FROM asset_use WHERE source='NP' AND scene=? ORDER BY asset_key""",
        (framework,),
    ):
        record = json.loads(record_raw)
        if record.get("role") != "ordinary_chapter_date_card":
            continue
        if any(row["scene"] == controller and row["site"]["CODE"] in call_sites for row in record["callers"]):
            chosen.append((json.loads(site_raw), name, asset_key))
    require([name for _, name, _ in chosen] == ["ore_date_211", "ore_date_214"], "Changed NP date use references")
    site = chosen[0][0]
    require(all(item[0] == site for item in chosen), "NP date use sites diverged")
    return {
        "source": "NP", "scene": framework, "coordinate": site["coordinate"], "offset": site["offset"],
        "site": site, "status": "selected", "admit_assets": True,
        "asset_keys": [item[2] for item in chosen],
        "reason": "仅取原 start_oretuba 两次非零模式调用所绑定的日期卡，进入条件继续沿用素材索引",
        "evidence": ["NPEdges", "OriginalIndex", "NPAssets"],
        "details": {"caller_scene": controller, "caller_code_offsets": sorted(call_sites)},
    }


def build_sites(connection, data, seam, scenes):
    sites = []
    donor = seam["retained_nojump_roles"]
    require([item["task"] for item in donor] == [f"Task{i}" for i in range(950, 1051, 10)], "J2 donor sequence differs")
    for item in donor:
        sites.append({
            "source": "OTV", "scene": seam["otv_scene_transfer"]["scene"],
            "coordinate": "PSV_CP932_BYTE", "offset": item["start"],
            "site": f"{item['task']}:L{item['line']}", "status": "selected", "admit_assets": True,
            "reason": "J2 原门槛和同代正文完成后的 OTV 捐赠后缀",
            "evidence": ["VSeam"],
            "details": {"task": item["task"], "end": item["end"], "kind": item["kind"]},
        })
    for item in data["RCross"]["records"]:
        sites.append(r_site(
            item["scene"], item["start"], "RCross", "亚衣 01D 选择或 04B 条件控制",
            {"opcode": item["opcode"], "record_sha256": item["raw_sha256"]},
        ))
    for item in data["RCross"]["reused_entry5"]["decision"]["continuation"]:
        sites.append(r_site(
            item["scene"], item["offset"], "RCross", "按原 [1,0,1] 前史连接亚衣早期",
            {"target": item["next"] + ".tob", "record_sha256": item["raw_sha256"]}, status="candidate",
        ))
    for item in data["RDeltaControl"]["c1_c2_control_cases"]["late_controlled_cases"][0]["original_parser"]:
        if (item.get("scene"), item.get("pc")) in {("s04_05i", 25833), ("s04_06j1", 314)}:
            sites.append(r_site(
                item["scene"], item["pc"], "RDeltaControl", "公共 05I 行禁用与 06J1 原入口判断",
                {"opcode": item["opcode"], "record_sha256": item["record_sha256"]},
            ))
    for item in data["RRoute"]["old_target_edge_link"]["rows"]:
        if item["scene"] not in {"s04_05i", "s04_06j1", "s03c_20a", "s03_23a"}:
            continue
        check_sha(scenes[("OTR", item["scene"] + ".tob")], item["source_sha256"], item["scene"])
        sites.append(r_site(
            item["scene"], item["pc"], "RRoute", "公共出口、亚衣入口或收尾的原命名后继",
            {"target": item["target"] + ".tob", "condition": item["condition"], "record_sha256": item["record_sha256"]},
        ))
    for item in data["RDelta"]["sites"]:
        _, scene, offset, _ = item["site_id"].split(":")
        check_sha(scenes[("OTR", scene + ".tob")], item["original"]["TOB_sha256"], scene)
        sites.append(r_site(
            scene, int(offset), "RDelta", "原效果的范围增量，沿用原全域状态",
            {"product_scope_finding": item["product_scope_finding"], "global_status": item["global_status"],
             "ot_candidate_site": item["target_and_ot"].get("ot_candidate_site")}, status="candidate",
        ))
    sites.append(otr_refusal_voice(connection, data["RAlignment"]))
    sites.append(np_date_site(connection, data["NPEdges"]))
    keys = [(item["source"], item["scene"], item["coordinate"], item["offset"]) for item in sites]
    require(len(keys) == len(set(keys)), "Duplicate source use point")
    require(all(key[:2] in scenes for key in keys), "Use point with no exact source scene")
    return sorted(sites, key=lambda item: (item["source"], item["scene"], item["offset"]))


def build_index(connection, data):
    scenes = {(source, scene): json.loads(raw) for source, scene, raw in connection.execute(
        "SELECT source, scene, record_json FROM scene ORDER BY source, scene"
    )}
    require(Counter(source for source, _ in scenes) == COUNTS, "Changed published scene denominator")
    r85 = data["R85"]["scene_manifest"]
    r_route = data["RRoute"]["route_scope"]
    buckets = Counter(item["bucket"] for item in r85.values())
    require(buckets == {bucket: item["scenes"] for bucket, item in data["R85Review"]["focused_85"]["85_scene_roles"].items()}, "R85 review differs")
    require(len(r85) == 85, "R85 scene count differs")
    require({name for name, row in r85.items() if row["bucket"] == "r_new"} == set(r_route["new31"]), "R31 membership differs")
    require({name for name, row in r85.items() if row["bucket"] == "required_public_connection"} == set(r_route["shared_necessary_union"]), "R23 membership differs")
    require(all(("OTR", name + ".tob") in scenes for name in r85), "Missing reviewed OTR source scene")
    extra = {}
    for field, dataset in [("R85", data["R85"]["old_SQL_reconciliation"]["older_route_delta"]), ("RDelta", data["RDelta"]["sites"])]:
        for row in dataset:
            name = row["site_id"].split(":")[1]
            extra.setdefault(name, set()).add(field)
    route = data["VRoute"]
    seam = data["VSeam"]["j2_body_fence"]["takeover"]
    public = {row["otv_scene"]: row for row in data["VPublic"]}
    require(len(public) == 210 and len(data["VPublic"]) == 210, "OTV public scope count differs")
    covered = set(route["public_prefix"]["fresh_control"]["scenes_on_paths_to_M"]) | set(route["public_prefix"]["conditional_only_public_scenes"])
    require(set(public) == covered - set(route["M"]["members"]), "OTV public scope has different predecessor keys")
    require(len(route["M"]["members"]) == 27 and set(route["M"]["members"]).isdisjoint(public), "OTV M scope differs")
    require(all(("OTV", name) in scenes for name in route["original_sources"]), "Missing reviewed OTV source scene")
    story = {item["name"]: item for item in data["NPStory"]["scenes"]}
    controls = {item["name"] for item in data["NPStory"]["controls"]}
    require(len(story) == 26 and controls == {"start_oretuba", "end_oretuba"}, "NP story or controller scope differs")
    require({item["name"] for item in data["NPStory"]["additional_direct_bcs"]} == {"fadess"}, "NP direct source dependencies differ")
    require(data["NPEdges"]["menu_dispatch"]["nonnegative_table"][1] == "start_oretuba", "NP menu does not dispatch Asuka")
    require({row["name"] for (s, _), row in scenes.items() if s == "NP" and row["category"] == "asuka_story_or_control"} == (set(story) | controls), "NP source category differs")
    require(set(NP_SHARED) <= {row["name"] for (s, _), row in scenes.items() if s == "NP"}, "Missing reviewed NP common component")
    require(data["RDelta"]["global_exclusion_delta"] == data["RDelta"]["product_required_delta"] == 0, "R overlay changed scope")
    rows = []
    for (source, scene), record in scenes.items():
        if source in {"OT", "OTA"}:
            row = decision(
                source, scene, ("selected", "mainline", "scene_uses"),
                "依据项目范围采用全源正篇及其已索引入口与系统依赖",
                ["Project", "OriginalIndex"], "project_scope_and_original_index",
                source_role=record.get("role") or record.get("scope_role"),
            )
        elif source == "OTR":
            row = otr_decision(scene, record, r85, extra)
        elif source == "OTV":
            row = otv_decision(scene, record, route, public, seam)
        else:
            row = np_decision(scene, record, story, controls)
        rows.append(row)
    return rows, build_sites(connection, data, seam, scenes)


def jsonl(rows):
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / INDEX)
    parser.add_argument("--evidence-root", type=Path, default=EVIDENCE_ROOT)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true", help="Compare rebuilt bytes with frozen files.")
    mode.add_argument("--write", action="store_true", help="Write the two generated files.")
    args = parser.parse_args()
    data, pins = load_inputs(args.evidence_root)
    with sqlite3.connect(f"{args.db.resolve().as_uri()}?mode=ro&immutable=1", uri=True) as connection:
        rows, sites = build_index(connection, data)
    outputs = {"场景.jsonl": jsonl(rows), "用点.jsonl": jsonl(sites)}
    if args.verify:
        for name, payload in outputs.items():
            require((HERE / name).read_bytes() == payload, f"Frozen output differs: {name}")
    else:
        for name, payload in outputs.items():
            (HERE / name).write_bytes(payload)
    print(json.dumps({
        "scene_counts": {source: dict(Counter(row["status"] for row in rows if row["source"] == source)) for source in COUNTS},
        "site_counts": dict(Counter(row["source"] for row in sites)),
        "outputs": {name: {"bytes": len(payload), "sha256": sha(payload)} for name, payload in outputs.items()},
        "inputs": pins,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
