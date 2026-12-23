"""读取 OT 冻结原位数据，生成一个全篇导演导航和机器引用表。"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import quote, unquote, urlsplit


HERE = Path(__file__).resolve().parent
OT = HERE.parent
COMMON = OT / "共用转场-r01"
FOLLOWERS = OT / "共用转场续行-r01"
STABLE_CHAPTERS = (OT / "第一章-r03", OT / "鹰志与小鸠-r01")
ALLOWED_CATALOGS = ("r04", "r03")
RAW_CONTROL_TABLES = ("OT状态分支.jsonl", "OT原收口控制.jsonl", "OT原片尾控制.jsonl", "入口和已证场尾.jsonl")
SPECIAL_ROLE_TITLES = {"plot": "剧情", "system_code": "系统服务", "variable_declarations": "变量声明"}


def load_base():
    spec = spec_from_file_location("ot_original_reader_renderer", OT / "第一章-r01/生成核验.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pin(base, path, expected=None):
    digest = base.digest(path)
    check(expected is None or digest == expected, f"Input fingerprint differs: {path}")
    return {"file": base.relative(path), "sha256": digest}


def published_catalog(base, tag):
    folder = base.LIBRARY / "五源定稿候选"
    if tag is None:
        tag = next((version for version in ALLOWED_CATALOGS if (folder / version / "verification.json").is_file()), None)
    check(tag in ALLOWED_CATALOGS, "Expected a supported published final media version")
    release = folder / tag / "verification.json"
    db_path = folder / tag / "catalog.sqlite3"
    doc = base.read_json(release)
    check(not any(db_path.with_name(db_path.name + suffix).exists() for suffix in ("-journal", "-wal")),
          f"Asset catalogue is still being built: {tag}")
    return tag, db_path, {
        "catalogue_release": pin(base, release),
        "catalogue": pin(base, db_path, doc["catalog_sha256"]),
    }


def lookup_assets(db):
    formal, sounds = {}, {}
    for row in db.execute("""
        SELECT scene, use_id, site_json, pc, asset_key, selection_status, canonical_id, call_id, reason, scope_status
        FROM asset_call WHERE source='OT'
    """):
        scene, use_id, site, pc, key, state, canonical, call_id, reason, scope_status = row
        value = [call_id, canonical, state, reason, scope_status]
        if use_id is None:
            lookup, address = sounds, (scene, pc, key)
            datum = value
        else:
            lookup, address = formal, use_id
            datum = (scene, json.loads(site), key, value)
        check(address not in lookup, f"Ambiguous OT asset request: {address}")
        check(bool(canonical) == state.startswith("selected_"), f"Catalog state disagrees with entity: {call_id}")
        lookup[address] = datum
    return formal, sounds


def attach_assets(scene, formal, indirect):
    named = []
    g850 = []
    gaps = []
    for item in scene["asset_uses"]:
        scene_name, site, key, value = formal.pop(item["use_id"])
        check((scene_name, site, key) == (scene["scene"], item["site"], item.get("key")),
              f"Original asset source/site/key mismatch: {item['use_id']}")
        row = [item["use_id"], key, *value[:3]]
        named.append(row)
        if value[1] is None:
            gaps.append({"use_id": item["use_id"], "site": site, "asset_key": key or item["name"],
                         "status": value[2], "reason": value[3], "formal_orig": item})
    for item in scene["indirect_line_sound_requests"]:
        address = (scene["scene"], item["pc"], item["asset_key"])
        value = indirect.pop(address)
        g850.append([item["pc"], item["asset_key"], *value[:3]])
        if value[1] is None:
            gaps.append({"use_id": None, "site": item["pc"], "asset_key": item["asset_key"],
                         "status": value[2], "reason": value[3], "formal_orig": item})
    return named, g850, gaps


def source_continuation(scene):
    returns = {pc for pc, op, _ in scene["local_branch_sites_pc_op_target"] if op == 1}
    result, unbound, text_name = [], [], None
    for row in scene["calls"]:
        if row["function"] == "H57":
            stack = row["stack_top_first"]
            text_name = (row["pc"], stack[0].get("literal")) if stack and isinstance(stack[0], dict) else None
        if row["function"] != "H1":
            continue
        ptr = row.get("after_cleanup_pc")
        if text_name and text_name[1] and ptr in returns and 0 < row["pc"] - text_name[0] <= 128:
            pc, name = text_name
            result.append({"h57_pc": pc, "h1_pc": row["pc"], "ret_pc": ptr,
                           "target": "OT:" + name.casefold() + ".sob",
                           "evidence": "nearby_named_original_calls_normal_tail_candidate"})
        else:
            unbound.append(row["pc"])
        text_name = None
    return result, unbound


def source_menu(scene, menu):
    if menu is None:
        return None
    site = menu["H491"]
    check(menu["source_sha256"] == scene["source_sha256"] and any(r["pc"] == site and r["function"] == "H491"
                                                                  for r in scene["calls"]),
          f"Original menu fingerprint differs: {scene['scene']}")
    control = next(c for c in scene["execution_controls"] if c.get("resolver") == "ot.plan_choice")
    labels = {r["row"]: r["label"] for r in control["args"]["options"]}
    candidates, _ = source_continuation(scene)
    named_exits = {(r["h1_pc"], r["ret_pc"], r["target"]) for r in candidates}
    options = []
    for item in menu["options"]:
        i = item["index"]
        check(i in labels, f"Chinese option row missing: {scene['scene']} {i}")
        branches = [{
            "target": "OT:" + r["target"].casefold() + ".sob", "h1_pc": r["H1"], "ret_pc": r["RET"],
            "conditions": r["guards"], "writes": r["writes"], "trace_pc": r["pcs"]
        } for r in item["traces"]]
        check(all((r["h1_pc"], r["ret_pc"], r["target"]) in named_exits for r in branches),
              f"Original menu exits disagree with the source H57/H1/RET sites: {scene['scene']} row {i}")
        options.append({"row": i, "label_zh": labels[i], "source_record_pc": item["opt_record"],
                        "native_confirmation_code": item["H699_raw"], "branches": branches})
    return {"h491_pc": site, "wrapper_pc": menu["wrapper"], "entry": menu["entry"], "options": options,
            "nonzero_wrapper_return": menu["nonzero_wrapper_return"], "source_basis": "original_menus"}


def common_anchors(base, by_scene, higher):
    for directory in STABLE_CHAPTERS:
        path = directory / "版本.json"
        manifest = base.read_json(path)
        for row in manifest["scenes"]:
            current = by_scene.get(row["scene"])
            if current is None or directory.name == "第一章-r03":
                by_scene[row["scene"]] = {"machine": base.relative(directory / row["machine"]),
                                           "director": base.relative(directory / row["page"]),
                                           "version": manifest["version"]}
    inputs = defaultdict(list)
    for row in base.read_rows(COMMON / "换面用点.jsonl"):
        inputs[row["scene"]].append(row)
    for row in base.read_rows(COMMON / "系统原位待核.jsonl"):
        if row["status"] != "按当前服务资料复核":
            higher[row["scene"]][row["pc"]] = row["status"]
    return inputs


def assert_risk_source(base, scene_name, scene, cases, builder, decoder):
    if not cases:
        return
    path = builder["SOURCE"] / scene_name
    original = path.read_bytes()
    check(sha256(original).hexdigest() == scene["source_sha256"], f"High-risk scene fingerprint differs: {scene_name}")
    by_pc = {row["codeoffset"] for row in decoder["decode"](decoder["parse_container"](original, scene_name))}
    for row in cases:
        check(row[0] in by_pc, f"High-risk source anchor missing: {scene_name} +{row[0]}")


def shared_groups(flow, base):
    by_source, control_original, splices = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in base.read_rows(flow / "连接证据.jsonl"):
        start = row["from"]
        if not start.startswith("OT:"):
            continue
        scene = start.removeprefix("OT:")
        if row["to"].startswith("OT:"):
            by_source[scene].append(row)
        else:
            splices[scene].append(row)
    for path in RAW_CONTROL_TABLES:
        for row in base.read_rows(flow / path):
            if row.get("source") == "OT" and "scene" in row:
                control_original[row["scene"]].append({"source_table": path, "record": row})
    return by_source, control_original, splices


def boundary_assets(base, builder):
    members, _ = builder["source_se_members"]()
    exact = "OT:SE.LPK/se23.ogg"
    nearest = "OT:SE.LPK/se023.ogg"
    check(exact not in members and nearest in members, "The original SE.LPK membership changed")
    return {"scene": "s04_13b.sob", "use_id": 53462, "pc": 3572, "original_request": exact,
            "exact_name_exists": False, "near_name": nearest, "near_name_exists": True,
            "runtime_fallback": "undemonstrated",
            "archive_indexer": pin(base, builder["OT_ARCHIVE"]),
            "near_name_locator": members[nearest]}


def group_name(scene, role):
    if role != "plot":
        return "系统与原声明"
    match = re.match(r"(s\d+(?:c)?)_", scene)
    return match.group(1).upper()


def reading_rows(scene, book):
    h462 = {row["pc"]: row for row in scene["calls"] if row.get("dialogue_operand_matches")}
    lines = []
    for pc, line in scene["dialogue_anchors"]:
        check(line in h462[pc + 4]["dialogue_operand_matches"], f"Dialogue anchor mismatch: {scene['scene']} {pc}")
        lines.append([pc, pc + 4, line])
    return lines


def runnable_coarse_points(scene, transitions):
    by_pc = {row["pc"]: row for row in transitions}
    early, late = [], []
    line_positions = [r[0] for r in scene["dialogue_anchors"]]
    first = min(line_positions, default=None)
    last = max(line_positions, default=None)
    for event in scene["calls"]:
        if "performance" not in event:
            continue
        pc = event["pc"]
        if first is not None and pc >= first and pc <= last:
            continue
        semantic = event["performance"]
        if event["function"] == "FUNC_LIB+108908":
            transition = by_pc[pc]
            args = {"rule_edge_width_word": transition["rule_edge_width_word"], "rule": transition["selector"],
                    "duration_word": transition["duration_word_ms"]}
        else:
            args = semantic["args"]
        target = early if first is None or pc < first else late
        target.append([pc, semantic["operation"], args, event.get("use_ids", []), event.get("exact_guard")])
    return early, late


def create_scene_record(base, scene, book, menu, edges, control, splices, special, trans, continuations,
                        risks, stage, assets):
    exits, unbound = source_continuation(scene)
    title = book["title"] or ("（无标题）" if scene["source_role"] == "plot" else scene["scene"])
    early, late = runnable_coarse_points(scene, trans)
    original_scene = OT / "各场" / (Path(scene["scene"]).stem + ".json")
    original_page = OT / "各场" / (Path(scene["scene"]).stem + ".html")
    selected_formal, selected_indirect, gaps = assets
    return {
        "source": "OT", "scene": scene["scene"], "node_id": f'OT:{scene["scene"]}',
        "source_sha256": scene["source_sha256"], "role": scene["source_role"], "title": title,
        "scenario_group": group_name(scene["scene"], scene["source_role"]),
        "original_semantics": {"file": base.relative(original_scene), "browse": base.relative(original_page),
                               "scope": "ot-r01 bounded calls and raw anchors"},
        "readbook": book["page"], "lines_fields": ["operand_pc", "H462_pc", "line_id"],
        "lines": reading_rows(scene, book), "call_counts_original": scene["coverage"],
        "bounded_service_addendum_pc": special, "media_call_fields": ["pos_or_use_id", "key", "catalog_call_id",
                                                                      "canonical_id", "selection_status"],
        "formal_media_links": selected_formal, "G850_media_links": selected_indirect, "asset_gaps": gaps,
        "named_tail_candidates": exits, "unbound_H1_sites": unbound, "menu": menu,
        "original_flow_edges": edges, "original_flow_rule_records": control, "seam_flow_evidence": splices,
        "risk_anchors": risks, "reviewed_scene_stage": stage,
        "transitions_common_lookup": [[r["pc"], r["kind_in_ordinary_animation"]] for r in trans],
        "original_transition_continuations": continuations,
        "phase_event_fields": ["pc", "operation", "args", "formal_use_ids", "exact_conditional_guard"],
        "before_first_line": early, "after_last_line": late,
        "evidence_levels": {"semantics": "source_static_or_bounded_at_reference", "natural_original_full_playthrough": "pending",
                            "program_equality": "not_evaluated_by_this_index"},
    }


def relative_scene_path(scene):
    return f"各场/{Path(scene).stem}.html"


def fmt_state(state):
    return {
        "selected_original": "原媒体", "selected_hd": "高清", "selected_source_data": "原配置",
        "selected_user_movie": "批准字幕片", "missing": "原请求缺件",
        "dynamic_unresolved": "原动态键待定", "format_or_final_undecided": "有原件，定稿待定",
    }.get(state, state)


def link_node(base, node, known):
    prefix, _, target = node.partition(":")
    if prefix == "OT" and target in known:
        return base.format_link(target, quote(Path(relative_scene_path(target)).name))
    return base.escape(node)


def describe_transition(site):
    shape = site["continuation"]
    cls = shape["class"]
    if cls in {"immediate_cross_wait", "immediate_rule_wait"}:
        wait = shape["screen_wait"]
        return "原紧邻画面等待", f'跟原控制进入 @{wait["wait_pc"]}，普通入口先让出一轮。'
    if cls == "cross_without_immediate_local_wait":
        near = shape["next_named_call_by_address"]
        next_hint = f'地址后第一处调用 @{near["pc"]} {near["function"]}。' if near else ""
        return "没有紧邻的同帧画面等待", next_hint + "按原控制继续。"
    if cls == "sound_then_same_rule_wait":
        sound = shape["sound"]
        return "先按条件发音效再等", f'先在 @{sound["pc"]} 请求 {sound["asset"]}，再在 @{shape["screen_wait"]["wait_pc"]} 等原转场。'
    if cls == "dialogue_control_before_any_rule_wait":
        text = shape["dialogue"]
        normal = shape["normal_return"]
        exceptional = shape["nonzero_return"]
        first_wait = normal["screen_wait"]
        if first_wait:
            tail = f'先进入 @{first_wait["wait_pc"]} 的原画面等待并让出一轮。'
        else:
            tail = f'原下一动作在 @{normal["next_original_boundary"]["pc"]}。'
        description = (
            f'先由 @{text["h462_pc"]} 提交正文、@{text["wrapper_pc"]} 等正文。'
            f'普通返回经 +{normal["cleanup_in_func_lib"]} 收尾后在 @{normal["caller_resume_pc"]} 续行。'
            + tail + f'非零返回走 @{exceptional["outer_ret"]} 交原父续址，本地后续等待不执行。'
        )
        return "画面过渡先交正文", description
    second = shape["second_producer"]
    writes = ", ".join(f"@{pc} 写 G{var}={value}" for pc, var, value in shape["intervening_direct_global_writes"])
    detail = (f'在 @{second["pc"]} 经原 +{second["wrapper"]} 再发过渡 {second["args"]}。'
              + (writes + "。" if writes else "")
              + f'@{shape["second_screen_wait"]["wait_pc"]} 的原等待归第二段。')
    return "第一段后直接启动第二段", detail


def render_scene(base, row, known):
    path = HERE / relative_scene_path(row["scene"])
    title = row["title"]
    main_text = base.READBOOK / row["readbook"]
    page = [
        f"<h1>{base.escape(title)} · {base.escape(row['scene'])}</h1>",
        f'<p>{base.format_link("全篇目录", "../导演稿.html")} · '
        f'{base.format_link("现有中文正文", base.path_link(path, main_text))} · '
        f'{base.format_link("原位调用记录", base.path_link(path, base.ROOT / row["original_semantics"]["browse"]))} · '
        f'{base.format_link("机读的本场引用", quote("../机器/" + Path(row["scene"]).stem + ".json"))}</p>',
    ]
    if row["reviewed_scene_stage"]:
        stage = row["reviewed_scene_stage"]
        curated = base.path_link(path, base.ROOT / stage["director"])
        page.append(f'<p>{base.format_link("经专项核对的本场稿", curated)}。原版整场画音与输入仍待相应报告。</p>')
    else:
        page.append("<p>原址与已有局部原证可查。本场连续原版画音和完整输入待核。</p>")
    if row["risk_anchors"]:
        page.append("<h2>优先回看的原位</h2>")
        body = [base.tr([f"@{pc}", base.escape(name), base.escape(note)]) for pc, name, note in row["risk_anchors"]]
        page.append(base.table(("原位", "观察项", "已知规则或条件"), body))
    menu = row["menu"]
    if menu:
        display = []
        for option in menu["options"]:
            for branch in option["branches"]:
                writes = ", ".join(f'G{r["target"]["index"]}={r["value"]}' for r in branch["writes"])
                display.append(base.tr([base.escape(option["label_zh"]), str(option["native_confirmation_code"]),
                                        link_node(base, branch["target"], known), base.escape(writes), str(branch["ret_pc"])]))
        page.append(f"<h2>原选择 @{menu['h491_pc']}</h2>" + base.table(
            ("菜单行", "原确认码", "原后继", "原写入", "原 RET"), display))
    if row["named_tail_candidates"]:
        display = [base.tr([link_node(base, r["target"], known), f'@{r["h57_pc"]} / @{r["h1_pc"]} / @{r["ret_pc"]}'])
                   for r in row["named_tail_candidates"]]
        page.append("<h2>原具名换场</h2><p>跟随该场原分支或菜单后才提交相应一支。</p>" +
                    base.table(("原候选目标", "H57 / H1 / RET"), display))
    witnessed = []
    for route in row["original_flow_edges"]:
        cases = (route.get("condition") or {}).get("source_cases", [])
        for case in cases:
            values = ", ".join(f"G{n}={v}" for n, v in case["state"].items())
            witnessed.append(base.tr([f'@{case["origin_guard"]}', base.escape(values),
                                      link_node(base, route["to"], known)]))
    if witnessed:
        page.append("<h2>已有原状态对照</h2>" + base.table(("读取原状态的位置", "样本的原全局值", "原后继"), witnessed))
    if row["seam_flow_evidence"]:
        pending = []
        for seam in row["seam_flow_evidence"]:
            origin = seam["source_anchor"]
            anchor = "@" + str(origin["offset"]) if isinstance(origin, dict) and "offset" in origin else str(origin)
            pending.append(base.tr([base.escape(anchor), base.escape(seam["to"]), base.escape(seam["grade"])]))
        page.append("<h2>重制跨源接缝</h2><p>对应条件、原值和证据在本场机器记录。</p>" +
                    base.table(("原起点", "跨源目标", "接缝证据"), pending))
    if row["original_transition_continuations"]:
        transitions = []
        for change in row["original_transition_continuations"]:
            headline, detail = describe_transition(change)
            transitions.append(base.tr([f'@{change["pc"]}', base.escape(headline), base.escape(detail)]))
        page.append("<details><summary>共用转场的原续行</summary>" +
                    base.table(("原生产位", "原来接什么", "受理条件与原续址"), transitions) + "</details>")
    selected = row["formal_media_links"] + row["G850_media_links"]
    counts = Counter(fmt_state(r[-1]) for r in selected)
    page.append("<h2>定稿素材</h2><p>" + base.escape(" · ".join(f"{k} {v}" for k, v in counts.items())) + "</p>")
    if row["asset_gaps"]:
        page.append(base.table(("原址", "原素材请求", "现状"),
                               [base.tr([base.escape(f'@{a["site"]}'), base.escape(a["asset_key"]),
                                         base.escape(fmt_state(a["status"]))]) for a in row["asset_gaps"]]))
    for label, part in (("首句前的已识别原动作", row["before_first_line"]), ("末句后的已识别原动作", row["after_last_line"])):
        if not part or (not row["lines"] and not row["risk_anchors"]):
            continue
        display = []
        for pc, op, args, uses, guard in part:
            phrase = base.OP_LABELS.get(op, op)
            params = "，".join(f"{base.PARAM_LABELS.get(k, k)} {v}" for k, v in args.items())
            if guard:
                params += f'，G905 原门 @{guard["gate"]}'
            display.append(base.tr([f"@{pc}", base.escape(phrase), base.escape(params)]))
        page.append(f"<details><summary>{label}</summary>" + base.table(("原位", "动作", "原参数"), display) + "</details>")
    if row["lines"]:
        text_url = base.path_link(path, main_text)
        display = [base.tr([str(pc), str(call), base.format_link(line, text_url + "#" + quote(line))])
                   for pc, call, line in row["lines"]]
        page.append("<details><summary>同源正文锚</summary>" +
                    base.table(("原操作数", "H462 原调用", "中文正文"), display) + "</details>")
    return base.layout(title, "".join(page))


def index_page(base, collection, asset_tag):
    body = [
        "<h1>OT 全篇原作演出</h1>",
        "<p>从原场打开中文正文、原演出调用和共享定稿素材引用。"
        "原菜单、场尾、重制接缝及已复查的高风险原位可从同一场号回查。</p>",
        f"<p>资源使用发布库 {asset_tag}。原窗口整场画音、实机输入和程序验收跟随各项证据。</p>",
    ]
    groups = defaultdict(list)
    for row in collection:
        groups[row["group"]].append(row)
    body.append("<p>" + " · ".join(base.format_link(k, "#" + quote(k)) for k in groups) + "</p>")
    for name, rows in groups.items():
        tables = []
        for row in rows:
            title = f'{row["title"]} · {row["scene"]}'
            link = base.format_link(title, quote(relative_scene_path(row["scene"])))
            evidence = "专项原稿可查" if row["curated"] else "源记录与适用局部证据"
            if row["gaps"]:
                evidence += f'，{row["gaps"]} 项资源待定'
            tables.append(base.tr([link, str(row["lines"]), str(row["assets"]), base.escape(evidence)]))
        body.append(f'<h2 id="{base.escape(name)}">{base.escape(name)}</h2>' +
                    base.table(("原章或服务", "正文锚", "资源调用", "当前材料"), tables))
    body.append(base.format_link("全篇证据和版本", quote("版本.json")))
    return base.layout("OT 全篇原作演出", "".join(body))


def check_links(base, output_dir, output):
    webpages = {output_dir / name: base.Navigation(content) for name, content in output.items() if name.endswith(".html")}
    anchors = {page: parsed.ids for page, parsed in webpages.items()}
    targets = {output_dir / name for name in output}
    resolved = {}
    count = 0
    for home, document in webpages.items():
        for href in document.links:
            link = urlsplit(href)
            check(not link.scheme, f"Expected a workspace-local reference: {href}")
            dest = home
            if link.path:
                key = (home.parent, link.path)
                if key not in resolved:
                    dest = (home.parent / unquote(link.path)).resolve()
                    check(dest in targets or dest.is_file(), f"Missing original reading target: {home}: {href}")
                    resolved[key] = dest
                dest = resolved[key]
            if link.fragment:
                if dest not in anchors:
                    check(dest.suffix == ".html", f"Unexpected anchor target: {dest}")
                    anchors[dest] = base.Navigation(dest.read_text(encoding="utf-8")).ids
                check(unquote(link.fragment) in anchors[dest], f"Missing exact original line anchor: {home}: {href}")
            count += 1
    return count


def generate(tag, output_dir):
    base = load_base()
    base.HERE = output_dir
    base.PARAM_LABELS["rule_edge_width_word"] = "原遮罩边缘字"
    catalog, db_path, refs = published_catalog(base, tag)
    base_version = OT / "版本-r01.json"
    base_output = base.read_json(base_version)
    flow = base.FORMAL / "流程图"
    scope = base.LIBRARY / "收录范围/场景.jsonl"
    book = base.READBOOK / "场景对照.jsonl"
    risks_path = HERE / "高风险原位.json"
    risks = base.read_json(risks_path)
    refs.update({
        "ot_baseline": pin(base, base_version), "admitted_scope": pin(base, scope), "reader": pin(base, book),
        "risk_review_sources": pin(base, risks_path), "common_transitions": pin(base, COMMON / "版本.json"),
        "original_menus": pin(base, base.STAGE_FILES["choice"]), "flow_edges": pin(base, flow / "连接证据.jsonl"),
        "common_transition_continuations": pin(base, FOLLOWERS / "版本.json"),
    })
    for name in RAW_CONTROL_TABLES:
        refs[name] = pin(base, flow / name)
    for directory in STABLE_CHAPTERS:
        refs[directory.name] = pin(base, directory / "版本.json")
    admitted = {r["scene"]: r for r in base.read_rows(scope) if r["source"] == "OT" and r["status"] == "selected"}
    readbook = {r["scene"]: r for r in base.read_rows(book) if r["source"] == "OT"}
    menus = {r["module"]: r for r in base.read_json(base.STAGE_FILES["choice"])["menus"]}
    check(set(admitted) == set(readbook) and len(admitted) == 413 and len(menus) == 24, "OT formal scope differs")
    edges, control, splices = shared_groups(flow, base)
    curated, special = {}, defaultdict(dict)
    transitions = common_anchors(base, curated, special)
    continuation_path = FOLLOWERS / "续行.jsonl"
    continuation_manifest = base.read_json(FOLLOWERS / "版本.json")
    refs["common_transitions_original_calls"] = pin(base, continuation_path, continuation_manifest["files"]["续行.jsonl"])
    continuations = defaultdict(list)
    for row in base.read_rows(continuation_path):
        continuations[row["scene"]].append(row)
    builder = base.runpy.run_path(str(OT / "生成逐场.py"))
    decoder = base.runpy.run_path(str(builder["CODEC"]))
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        formal_assets, sounds = lookup_assets(db)
    summary, output, roles, media_counts, counts = [], {}, Counter(), Counter(), Counter()
    gap_report = []
    for scene in sorted(admitted):
        key = f"各场/{Path(scene).stem}.json"
        path = OT / key
        data = path.read_bytes()
        check(sha256(data).hexdigest() == base_output["fingerprints"][key], f"Frozen source scene differs: {scene}")
        raw = json.loads(data)
        assert_risk_source(base, scene, raw, risks.get(scene), builder, decoder)
        original_menu = source_menu(raw, menus.get(scene))
        continuation = continuations[scene]
        shared_calls = {r["pc"] for r in raw["calls"] if r["function"] == "FUNC_LIB+108908"}
        check({r["pc"] for r in continuation} == shared_calls and all(r["source_sha256"] == raw["source_sha256"]
                                                                      for r in continuation),
              f"Common continuation coverage differs: {scene}")
        local = create_scene_record(base, raw, readbook[scene], original_menu, edges[scene], control[scene], splices[scene],
                                    special[scene], transitions[scene], continuation, risks.get(scene, []), curated.get(scene),
                                    attach_assets(raw, formal_assets, sounds))
        formal = local["formal_media_links"]
        indirect = local["G850_media_links"]
        role = local["role"]
        roles[role] += 1
        counts.update(lines=len(local["lines"]), source_calls=raw["coverage"]["calls"],
                      formal_assets=len(formal), G850=len(indirect),
                      transition_followups=len(continuation),
                      choices=int(original_menu is not None),
                      choice_rows=len(original_menu["options"]) if original_menu else 0,
                      original_named_tail_candidates=len(local["named_tail_candidates"]))
        media_counts.update(x[-1] for x in formal + indirect)
        gap_report.extend({"scene": scene, **gap} for gap in local["asset_gaps"])
        output[f"机器/{Path(scene).stem}.json"] = base.jstr(local) + "\n"
        output[relative_scene_path(scene)] = render_scene(base, local, admitted)
        summary.append({
            "scene": scene, "title": local["title"], "group": local["scenario_group"], "role": role,
            "lines": len(local["lines"]), "assets": len(formal) + len(indirect), "gaps": len(local["asset_gaps"]),
            "curated": local["reviewed_scene_stage"], "high_risk_anchors": len(risks.get(scene, [])),
            "source_sha256": local["source_sha256"],
        })
    check(not formal_assets and not sounds, "Extra OT source asset requests in released catalogue")
    check((counts["lines"], counts["source_calls"], counts["formal_assets"], counts["G850"], counts["choices"], counts["choice_rows"],
           counts["transition_followups"]) == (57770, 177102, 60845, 2321, 24, 54, 3116),
          "Full OT source or menu denominator differs")
    output["导演稿.html"] = index_page(base, summary, catalog)
    output["场景索引.jsonl"] = "".join(base.jstr(row) + "\n" for row in summary)
    output["资源未结.jsonl"] = "".join(base.jstr(row) + "\n" for row in gap_report)
    output["版本.json"] = ""
    links = check_links(base, output_dir, output)
    result = {
        "schema": "vn-ot-whole-source-director/1", "version": "ot-whole-source-r01",
        "catalog_version": catalog, "inputs": refs, "scene_roles": roles, "counts": counts,
        "media_by_status": media_counts, "asset_member_sample": boundary_assets(base, builder),
        "high_risk_scenes": len(risks), "checked_navigation_links": links,
        "files": {name: sha256(value.encode("utf-8")).hexdigest() for name, value in output.items() if name != "版本.json"},
        "coordinate_policy": "原调用、正式中文锚与图节点引用单一 OT 原场，素材以原键与同一媒体库引用。",
        "acceptance": "静态逐位组织及有界原语义可核。全路线自然原画音、实机输入及程序一致性待相应证据。",
    }
    output["版本.json"] = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    return result, output


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--catalog-version", choices=ALLOWED_CATALOGS)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    output = args.output.resolve()
    check(output.parent == OT, "Output must be a dedicated folder under the OT source work area")
    tag = args.catalog_version
    existing = output / "版本.json"
    if existing.is_file():
        prior = json.loads(existing.read_text(encoding="utf-8"))
        check(tag is None or tag == prior["catalog_version"], "Use a fresh output for a different shared final catalog")
        tag = prior["catalog_version"]
    manifest, files = generate(tag, output)
    for name, value in files.items():
        path = output / name
        data = value.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            check(path.is_file() and path.read_bytes() == data, f"Frozen OT output differs: {name}")
    print(json.dumps({k: manifest[k] for k in ("version", "catalog_version", "scene_roles", "counts", "media_by_status",
                                             "high_risk_scenes", "checked_navigation_links")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
