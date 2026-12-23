"""Cross-check the original scope, published flow and owners' frozen scene readers."""

import argparse
import hashlib
import html
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from functools import cache
from pathlib import Path
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
SCENES = HERE.parents[1]
FORMAL = SCENES.parent
PROJECT = FORMAL.parents[2]
FLOW = FORMAL / "流程图"
BOOK = FORMAL / "演出读本"
SCOPE = PROJECT / "资源组/游戏资源库/收录范围"
ORIGINAL = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
EXPECTED = {"OT": 413, "OTA": 187, "OTR": 62, "OTV": 28, "NP": 32}
MEDIA = PROJECT / "资源组/游戏资源库/五源定稿候选"
MEDIA_SHA = "8b78923712f650aa6df56aaed03f6ce6dfb355d6b9e049b415c1e96b539e8c94"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


@cache
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(row) for row in path.read_bytes().splitlines() if row.strip()]


def keyed(rows, get_key):
    result = {get_key(row): row for row in rows}
    check(len(result) == len(rows), "Duplicate records in " + str(list(result)[:2]))
    return result


def scene_id(row):
    return f'{row["source"]}:{row["scene"]}'


def relative(path):
    return Path(os.path.relpath(path.resolve(), HERE)).as_posix()


def link(path, fragment=None):
    href = quote(path, safe="/.")
    return href if fragment is None else href + "#" + quote(fragment, safe="")


def output_json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def output_lines(values):
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in values).encode()


def file_ref(path, declared_sha=None):
    digest = sha(path)
    check(declared_sha in (None, digest), f"Owner hash differs: {path}")
    return {"path": relative(path), "sha256": digest}


def station_records():
    index = SCENES / "OT/逐场索引-r01.jsonl"
    rows = {}
    for row in lines(index):
        rows[scene_id(row)] = ("ot-r01", SCENES / "OT" / row["page"], SCENES / "OT" / row["file"], None, None)
    for directory in ("第一章-r03", "鹰志与小鸠-r01"):
        base = SCENES / "OT" / directory
        manifest = load(base / "版本.json")
        for row in manifest["scenes"]:
            page, machine = row["page"], row["machine"]
            rows["OT:" + row["scene"]] = (manifest["version"], base / page, base / machine,
                                           manifest["files"][page], manifest["files"][machine])

    for directory, version in (("OTA/ota-source-r05", "ota-source-r05"), ("NP/np-r02", "np-r02")):
        base = SCENES / directory
        for row in lines(base / "逐场索引.jsonl"):
            rows[scene_id(row)] = (version, base / row["reader"], base / row["machine"],
                                   row["reader_sha256"], row["machine_sha256"])

    base = SCENES / "OTV/原作核验-r03"
    receipt = load(base / "回执.json")
    for row in lines(SCENES / "OTV/逐场索引.jsonl"):
        machine = row["path"]
        page = str(Path(machine).with_suffix(".html").as_posix())
        rows[scene_id(row)] = (receipt["release"], base / page, base / machine,
                               receipt["outputs_sha256"][page], receipt["outputs_sha256"][machine])

    base = SCENES / "OTR"
    machines = keyed(lines(base / "逐场索引.jsonl"), scene_id)
    for row in lines(base / "r04/逐场索引.jsonl"):
        key = scene_id(row)
        rows[key] = ("OTR r04 · r03 与 r02 原位底稿", base / "r04" / row["director"],
                     base / machines[key]["path"], row["director_sha256"], machines[key]["sha256"])
    return rows


def build_directory(nodes):
    stations = station_records()
    book = keyed(lines(BOOK / "场景对照.jsonl"), scene_id)
    selected = {key: value for key, value in nodes.items() if value["scope"] == "selected"}
    scope = keyed([row for row in lines(SCOPE / "场景.jsonl") if row["status"] == "selected"], scene_id)
    check(stations.keys() == scope.keys() == selected.keys() == book.keys(), "Selected keys differ")
    check(Counter(row["source"] for row in selected.values()) == EXPECTED, "Scope-r02 denominator changed")
    flow_html = (FLOW / "索引.html").read_text(encoding="utf-8")
    flow_ids = set(re.findall(r'\bid="([^"]+)"', flow_html))
    releases = {}
    for path in ("OTR/r02/逐位语义.jsonl", "OTR/r03/逐位修订.jsonl", "OTR/r04/逐位修订.jsonl",
                 "NP/np-r04-动态同步脸/动态同步脸原位条件.jsonl",
                 "NP/np-r04-启动缺声/正向选作原位复核.jsonl"):
        releases[path] = Counter(scene_id(row) for row in lines(SCENES / path))
    positions = defaultdict(list)
    for page in load(FLOW / "视图.json")["views"]:
        for node in page["nodes"]:
            positions[node["node_id"]].append(page["label"])
    records = []
    for key, node in sorted(selected.items()):
        check(key in flow_ids, f"Flow has no fragment for {key}")
        admission = scope[key]
        check((node["scope_role"], node["use_policy"]) == (admission["role"], admission["use_policy"]),
              f"Admission changed {key}")
        version, reader, machine, reader_sha, machine_sha = stations[key]
        data = load(machine)
        check(scene_id(data) == key, f"Machine scene identity differs: {machine}")
        if node["source"] in ("OT", "OTV"):
            check(data.get("source_sha256") == node["source_sha256"], f"Source SHA differs {key}")
        book_path = BOOK / book[key]["page"]
        records.append({
            "key": key, "source": node["source"], "scene": node["scene"], "kind": node["kind"],
            "use_policy": node["use_policy"], "title": book[key]["title"] or "", "version": version,
            "source_reader": file_ref(reader, reader_sha), "machine": file_ref(machine, machine_sha),
            "earlier_reader": file_ref(book_path),
            "flow": {"path": relative(FLOW / "索引.html"), "id": key, "pages": positions[key]},
            "supplements": [{"name": path, "file": file_ref(SCENES / path), "matched_rows": count[key]}
                            for path, count in releases.items() if count[key]],
        })
    return records


def make_html(records):
    escape = html.escape
    labels = {"story": "正文", "service": "原服务", "bridge": "位置受限连接", "replay": "回想"}
    output = ["""<!doctype html>
<html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>五源逐场导演稿</title>
<style>
body{font:16px/1.55 system-ui,sans-serif;color:#202824;margin:2rem auto;padding:0 1rem;max-width:85rem}
a{color:#075b64}table{width:100%;border-collapse:collapse;margin:1rem 0}th,td{border-bottom:1px solid #d6ded8;text-align:left;padding:.55rem;overflow-wrap:anywhere}tr:target{background:#e6f0d9}th{background:#eff2ee}td:first-child{min-width:12rem}small{color:#496057}input,select{font:inherit;padding:.4rem;margin:.2rem}main{overflow-x:auto}
</style></head><body><main>
<h1>五源逐场导演稿</h1>
<p>按原场名打开现行逐场稿、机器记录和正式流程图。原场页保留各自的台词与指令锚。</p>
<p><a href="路线核对.md">跨源接缝与原入口</a> · <a href="逐场.jsonl">机器索引</a> · <a href="统一素材差量.json">统一素材 r04 差量</a></p>
<label>来源 <select id="source"><option value="">全部</option><option>OT</option><option>OTA</option><option>OTR</option><option>OTV</option><option>NP</option></select></label>
<label>场名或标题 <input type="search" id="query"></label>
<output id="count" aria-live="polite">722 / 722</output>
<table><thead><tr><th>原场</th><th>正文或原控制</th><th>逐场文档</th><th>流程图</th></tr></thead><tbody>"""]
    for row in records:
        key = escape(row["key"])
        title = escape(row["title"])
        source = row["source"]
        kind = labels[row["kind"]]
        reader = link(row["source_reader"]["path"])
        machine = link(row["machine"]["path"])
        older = link(row["earlier_reader"]["path"])
        flow = link(row["flow"]["path"], row["flow"]["id"])
        pages = "、".join(row["flow"]["pages"]) or "原控制或限位关系"
        versions = [part["name"].split("/")[-2] for part in row["supplements"]]
        supplements = " · ".join(
            f'<a href="{link(part["file"]["path"])}">{escape(version)} 原位</a>'
            for part, version in zip(row["supplements"], versions)
        )
        if supplements:
            supplements = "<br><small>" + supplements + "</small>"
        output.append(f'<tr id="{key}" data-source="{source}" data-search="{key} {title}"><td><a href="#{link("", row["key"])[1:]}">{key}</a><br><small>{escape(row["version"])}</small></td>'
                      f'<td>{title}<br><small>{kind}</small></td>'
                      f'<td><a href="{reader}">原作导演稿</a> · <a href="{machine}">机读原位</a> · <a href="{older}">既有读本与锚</a>{supplements}</td>'
                      f'<td><a href="{flow}">查看原场</a><br><small>{escape(pages)}</small></td></tr>')
    output.append("""</tbody></table></main><script>
const source = document.querySelector('#source'), query = document.querySelector('#query');
const count = document.querySelector('#count'), rows = [...document.querySelectorAll('tbody tr')];
function filter() {
  const needle = query.value.trim().toLowerCase();
  let visible = 0;
  for (const row of rows) {
    row.hidden = (source.value && row.dataset.source !== source.value) || !row.dataset.search.toLowerCase().includes(needle);
    if (!row.hidden) visible++;
  }
  count.value = visible + ' / ' + rows.length;
}
query.addEventListener('input', filter);
source.addEventListener('change', filter);
</script></body></html>""")
    return ("\n".join(output) + "\n").encode()


def source_scope_delta(nodes, edges):
    escapes = [row for row in edges.values() if row["to"]
               and nodes[row["from"]]["scope"] == "selected"
               and nodes[row["to"]]["scope"] != "selected"]
    replacements = {
        "OTR:s03c_01d1.tob": ("OT:s03c_01e.sob", "待同访次原 R01E@654 装入回执"),
        "OTR:s03c_01d2.tob": ("OT:s03c_01e.sob", "待同访次原 R01E@654 装入回执"),
        "OTR:s03c_04c.tob": ("OT:s03c_05a.sob", "原 R05A@330 与 OT 公共后继需同场落点回验"),
        "OTR:s04_05i.tob": ("OT:s04_06j2.sob", "原两端真实接受行1以后各自走原公共后继"),
        "OTR:s04_06j1.tob@TOB:8570": ("OT:s04_06k.sob", "R 原前史优先支，需原装入回执"),
        "OTR:s04_06j1.tob@TOB:8681": ("OT:s04_06l.sob", "R 拒绝且无保留接受的支，需原装入回执"),
    }
    result = []
    for row in escapes:
        short_edge = row["edge_id"].split(":jump:")[0]
        product, boundary = replacements.pop(short_edge if short_edge in replacements else row["from"])
        check(nodes[product]["scope"] == "selected", f"Unauthorized canonical target {product}")
        result.append({"original_edge": row, "canonical_scene": product, "status": "source_only_with_product_boundary",
                       "boundary": boundary})
    check(not replacements and len(result) == 6, "Selected → nonselected edge set changed")
    return result


def build_route_evidence(nodes):
    graph_path = FLOW / "连接证据.jsonl"
    graph = keyed(lines(graph_path), lambda row: row["edge_id"])
    misaki_path = ORIGINAL / "otv-20261121/public-content-coverage-r02/seam-contract.json"
    score_path = ORIGINAL / "otv-misaki-product-2920/cross-source-bridge-r01/native-OT-score-histories-r01.json"
    seam = load(misaki_path)
    score_rows = load(score_path)["cases"]
    gate = seam["gate"]
    gate_cases = [(row["final791"], row["source_next"]) for row in score_rows]
    check(gate_cases == [(3, "S01_14J2"), (4, "S01_14J1")], "OT original G791 boundary changed")
    check([row["ot_abs_code_offset"] for row in seam["choice_state"]["five_raw_choice_sites"]]
          == [16168, 21476, 14436, 17672, 31816], "OT scoring sites changed")
    donor = seam["j2_body_fence"]["takeover"]["retained_nojump_roles"]
    v = load(SCENES / "OTV/原作核验-r03/场景/S01_14J2.json")
    check(len(donor) == len(v["records"]) == 11, "OTV donor coverage changed")
    donor_delta = [(row["task"], row["start"], row["end"]) for row in donor]
    check(donor_delta == [(row["site"]["task"], *row["site"]["byte"]) for row in v["records"]],
          "OTV reader task and original byte intervals differ")
    j2_edge = graph["OT:s01_14j2.sob@SOB_CODE:6644:splice:OTV:S01_14J2"]
    check(j2_edge["target_task"] == "Task950" and j2_edge["condition"]["score"]["read_offset"] == gate["ot"]["score_load"],
          "OTV new bridge proof differs from original gate")
    route = "OTV:S01_14J2"
    traversed = []
    while route:
        check(route not in traversed and nodes[route]["scope"] == "selected", f"OTV NoJump path escapes: {route}")
        traversed.append(route)
        edge, = [row for row in graph.values() if row["from"] == route]
        route = edge["to"]
    check(len(traversed) == 28 and traversed[-1] == "OTV:M09_02" and edge["task"] == "Task490", "OTV natural tail changed")

    replay_path = ORIGINAL / "otr-20261121/route/r01/source-replay.json"
    pair_path = ORIGINAL / "otr-ai-control/crossing-r01/delivery-crossing-r01/legal-control-pair.json"
    pair = load(pair_path)["nonfunctional_translation_counterexample"]
    r_cases = []
    for row in load(replay_path)["cases"]:
        r_cases.append({key: row[key] for key in ("id", "controls_supplied_at_test_boundaries", "choice_exit", "mid_exit",
                                                 "cache_at_06j1", "route_exit", "ending")})
        r_cases[-1]["ending_or_exit_V766"] = row["flags_after_ending_or_exit"]["766"]
    fresh, refuse, inherited = r_cases[:3]
    check(fresh["ending_or_exit_V766"] == inherited["ending_or_exit_V766"] == 1
          and refuse["ending_or_exit_V766"] == 0, "Original row1 V766 preservation changed")
    check(pair["same_OT_projection"] and pair["different_required_R766"] == [1, 0]
          and pair["different_R_successors"] == [fresh["route_exit"], refuse["route_exit"]],
          "Original evidence no longer supports missing-history counterexample")
    r_bridge = graph["OT:s03c_01d.sob@SOB_CODE:12480:splice:OTR:s03c_01d.tob"]
    check(r_bridge["target_offset"] == 14494, "Original R01D source cutpoint differs")
    r_middle_path = FLOW / "OTR亚衣后段控制.jsonl"
    r_overlay_path = FLOW / "OTR亚衣产品叠加.jsonl"
    r_return_path = FLOW / "OTR亚衣两支回接.jsonl"
    r_common_spots = FLOW / "OTR亚衣公共原位.jsonl"
    r_middle = lines(r_middle_path)
    r_additions = [row for row in r_middle if row["exit"]["kind"] == "jump"]
    check(all(row["exit"]["id"] in graph and row["exit"]["native"]["target_offset"]
              == graph[row["exit"]["id"]]["target_offset"] for row in r_additions), "R chapter jump differs")
    r_end = lines(SCENES / "OTR/r03/终局边界.jsonl")
    check([(row["condition"], row["coordinate"]["start"]) for row in r_end]
          == [("G734!=0", 6997), ("G734==0", 7063)], "R original ending return differs")
    r_chain = []
    route = "OTR:s03c_06a.tob"
    while route != "OTR:s03_23a.tob":
        check(route not in r_chain and nodes[route]["scope"] == "selected" and nodes[route]["use_policy"] == "scene_uses",
              f"R unique route escapes: {route}")
        r_chain.append(route)
        edge, = [row for row in graph.values() if row["from"] == route and row["kind"] == "jump"]
        route = edge["to"]
    check(len(r_chain) == 31, "R chapter unique scene set changed")

    ota_path = ORIGINAL / "ota-3221-routes/original-r03/original-extra54-r02.json"
    extra_cases = []
    for row in load(ota_path)["rows"]:
        extra = row["extra"]
        admitted = bool(row["g24"] & (row["g253"] == 0))
        check(admitted == (extra["selected_name"] == "54_1"), "OTA original hidden-story condition differs")
        extra_cases.append({**{key: row[key] for key in ("g24", "g253", "g284_0")},
                            "selected": extra["selected_name"], "main_resume": row["main_after_extra"]["terminal"]})
    a_entries = [row for row in load(FLOW / "入口.json")["entries"] if row["node_id"].startswith("OTA:")]
    check(len(a_entries) == 23 and all(nodes[row["node_id"]]["scope"] == "selected" for row in a_entries),
          "OTA native entry admission differs")
    a_choices = [row for row in graph.values() if row["from"] in {"OTA:24_1b", "OTA:14_6c0"}
                 and row["source_anchor"]["coordinate"] == "TOB_AFTER_ACCEPT"]
    check([row["to"] for row in a_choices] == ["OTA:14_6c1", "OTA:14_6c2", *["OTA:24_1b"] * 3],
          "OTA native choice destination scope differs")

    np_path = ORIGINAL / "np-asuka-product-2922/control-contract-r01.json"
    np = load(np_path)
    observe_file = SCENES / "NP/np-r04-启动缺声/正向选作原位复核.jsonl"
    observed = lines(observe_file)
    check(len(observed) == 8 and {row["original_work_index"] for row in observed} == {1},
          "NP actual positive selection scope differs")
    np_menu = np["menu_dispatch"]
    check(np_menu["nonnegative_table"][1] == np_menu["selected_script"] == "start_oretuba",
          "NP indexed work table differs")
    check([len(row["targets"]) for row in np["choice_sites"]] == [4, 4, 2, 2], "NP original choice widths differ")
    product_path = FLOW / "产品入口.json"
    product = load(product_path)
    check([(row["id"], row["node_id"]) for row in product["entries"]] == [
        ("main", "OT:s00_00.sob"), ("after-story", "OTA:main"),
        ("np-asuka", "NP:np-v101-bgi1539:data01100.arc:start_oretuba")], "Product entry contract changed")
    return {
        "boundary": "静态原控制、既有受控原案例与旧目标合同对账。现场证据仅记明确观察到的样本。",
        "inputs": [file_ref(path) for path in (
            graph_path, misaki_path, score_path, replay_path, pair_path, r_middle_path, r_overlay_path, r_return_path,
            r_common_spots, ota_path, np_path, observe_file, product_path)],
        "product_entries": product["entries"],
        "OTV": {"same_session_bridge": j2_edge, "score_cases": gate_cases, "donor_tasks": donor_delta,
                "no_jump_route": traversed, "original_end": edge},
        "OTR": {"same_session_bridge": r_bridge, "controlled_cases": r_cases, "missing_history_counterexample": pair,
                "new_chapter_route": r_chain, "same_source_new_chapter_jumps_checked": len(r_chain),
                "rejoins": lines(r_return_path), "mid_stage_original_vs_project": [row for row in r_middle if row["exit"]["kind"] == "dispatch"],
                "product_overlays": lines(r_overlay_path), "project_fences": lines(r_common_spots), "original_ending": r_end,
                "nonselected_original_targets": source_scope_delta(nodes, graph)},
        "OTA": {"entry_ids": [row["id"] for row in a_entries], "hidden_episode_cases": extra_cases, "choice_destinations": a_choices},
        "NP": {"menu_dispatch": np_menu, "normal_entry": np["normal_entry"], "choices": np["choice_sites"],
               "observed_positive_first_print": observed[0]["matched_original_first_print"]},
    }


def media_catalog(version):
    path = MEDIA / version / "catalog.sqlite3"
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True)


def media_lookup(identifier_field, identifier):
    path = MEDIA / "r04/catalog.sqlite3"
    check(sha(path) == MEDIA_SHA, "Released r04 catalog SHA differs")
    with closing(media_catalog("r04")) as database:
        database.row_factory = sqlite3.Row
        row = database.execute(
            "SELECT call_id,source,scene,use_id,site_json,asset_key,selection_status,reason,canonical_id,geometry_json"
            f" FROM asset_call WHERE {identifier_field}=?", (identifier,)).fetchone()
        check(row is not None, f"Unknown r04 {identifier_field}: {identifier}")
        binding = database.execute(
            "SELECT part,relative_path,byte_sha256 FROM asset_part JOIN media_object USING(object_id)"
            " WHERE canonical_id=? ORDER BY part", (row["canonical_id"],)).fetchall()
        inheritance = database.execute(
            "SELECT * FROM asset_inheritance WHERE use_id=?", (row["use_id"],)).fetchone()
        return {"catalog": "r04", "root": relative(path.parent), "use": dict(row), "parts": [dict(part) for part in binding],
                "inheritance": dict(inheritance) if inheritance else None}


def media_audit(nodes):
    fixed = MEDIA / "r04/catalog.sqlite3"
    check(sha(fixed) == MEDIA_SHA, "Released r04 catalog SHA differs")
    columns = "call_id,use_id,source,scene,site_json,asset_key,geometry_json,canonical_id,selection_status,reason"
    compared = []
    for version in ("r01", "r02", "r03", "r04"):
        with closing(media_catalog(version)) as current:
            new = {row[0]: row[1:] for row in current.execute(f"SELECT {columns} FROM asset_call")}
            call_count, use_count, distinct_uses = current.execute(
                "SELECT count(*),count(use_id),count(distinct use_id) FROM asset_call").fetchone()
            check(len(new) == call_count and use_count == distinct_uses, f"Native IDs duplicated in {version}")
            if version != "r01":
                redirects = set(current.execute("SELECT old_canonical_id,canonical_id FROM canonical_redirect"))
                inheritance = {}
                if version in ("r03", "r04"):
                    inheritance = {row[0]: row[1:] for row in current.execute(
                        "SELECT use_id,producer_use_id,canonical_id_if_producer_still_active,original_guard"
                        " FROM asset_inheritance WHERE file_load_at_this_call=0")}
                compared.append({"from": previous, "to": version,
                                 "changes": compare_catalogs(old, new, redirects, inheritance)})
            old, previous = new, version
    selected = Counter(row[1] for row in new.values()
                       if nodes.get(f"{row[1]}:{row[2]}", {}).get("scope") == "selected")
    return {"catalog": {"path": relative(fixed), "sha256": MEDIA_SHA}, "call_rows": call_count,
            "numbered_use_rows": use_count, "indirect_calls_addressed_by_call_id": call_count - use_count,
            "all_calls_on_selected_scenes": dict(selected), "compared": compared}


def compare_catalogs(old, new, redirects, inheritance):
    check(old.keys() == new.keys(), "Native call identity drifted")
    changed = []
    for call_id in sorted(old):
        former, now = old[call_id], new[call_id]
        check(former[:6] == now[:6], f"Original call or geometry changed at {call_id}")
        if former == now:
            continue
        use_id, source, scene, site, key, _, canonical_id, _, _ = now
        fields = ("canonical_id", "selection_status", "reason")
        delta = {"call_id": call_id, "use_id": use_id, "source": source, "scene": scene, "site": json.loads(site),
                 "asset_key": key, "before": dict(zip(fields, former[-3:])), "after": dict(zip(fields, now[-3:]))}
        if former[6] != canonical_id and (former[6], canonical_id) not in redirects:
            check(canonical_id is None and now[7] == "reuse_active_no_new_load" and use_id in inheritance,
                  f"Native call {call_id} lacks a recorded redirect or original inheritance")
            producer, inherited_id, guard = inheritance[use_id]
            check(new[f"index:{producer}"][6] == inherited_id, "Retained object producer changed")
            delta["retains"] = {"producer_use_id": producer, "canonical_if_producer_still_active": inherited_id, "guard": guard}
        changed.append(delta)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--generate", action="store_true", help="Write outputs in this working package")
    mode.add_argument("--use-id", type=int, help="Read an original scene invocation from common catalog r04")
    mode.add_argument("--call-id", help="Read an indirect call with no numeric use_id")
    args = parser.parse_args()
    if args.use_id is not None:
        print(output_json(media_lookup("use_id", args.use_id)).decode(), end="")
        return
    if args.call_id:
        print(output_json(media_lookup("call_id", args.call_id)).decode(), end="")
        return
    nodes = keyed(lines(FLOW / "节点.jsonl"), scene_id)
    records = build_directory(nodes)
    routes = build_route_evidence(nodes)
    files = {"逐场.jsonl": output_lines(records), "路线对账.json": output_json(routes), "索引.html": make_html(records),
             "统一素材差量.json": output_json(media_audit(nodes))}
    receipt = {
        "scope": "scope-r02",
        "scope_source_counts": dict(Counter(row["source"] for row in records)),
        "flow_node_kinds": dict(Counter(row["kind"] for row in records)),
        "published_versions": dict(Counter(row["version"] for row in records)),
        "outputs_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    files["固定回执.json"] = output_json(receipt)
    for name, data in files.items():
        path = HERE / name
        if args.generate:
            path.write_bytes(data)
        else:
            check(path.read_bytes() == data, f"Frozen output changed: {path}")
        print(name, len(data), sha(path))


if __name__ == "__main__":
    main()
