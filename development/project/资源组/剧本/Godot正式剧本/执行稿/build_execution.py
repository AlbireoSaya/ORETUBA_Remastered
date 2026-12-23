"""Index an existing manuscript for Godot without copying its dialogue payload."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from contextlib import closing


SCHEMA = "vn-execution/1"
SOURCES = ("OT", "OTA", "OTV", "OTR", "NP")
VISIBLE = {"dialogue", "narration"}
ACTION_KINDS = {"action", "parallel"}
CONTROL_KINDS = {"jump", "choice", "branch", "dispatch", "call", "return", "end", "blocked"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return digest(raw)


def jsonl(path):
    with path.open("rb") as stream:
        number = 0
        while raw := stream.readline():
            number += 1
            offset = stream.tell() - len(raw)
            if raw.strip():
                try:
                    record = json.loads(raw)
                    require(isinstance(record, dict), "记录必须为对象")
                except ValueError as error:
                    raise ValueError(f"{path}:{number}: {error}") from error
                yield record, offset, raw


def records(path):
    return (row for row, _, _ in jsonl(path))


def scene_key(row):
    return row["source"], row["scene"]


def short_script(scene):
    name = scene.rsplit(":", 1)[-1].casefold()
    return re.sub(r"\.(sob|tob|scx|bcs)$", "", name)


def file_ref(file, text_root, offset, raw):
    return {
        "file": file.resolve().relative_to(text_root).as_posix(),
        "offset": offset, "length": len(raw), "sha256": digest(raw),
    }


def origin(system, locator, site):
    return {"system": system, "locator": locator, "site": site}


def blocked(reason, context):
    return {"id": "blocked-exit", "kind": "blocked", "reason": reason, "origin": context}


def manuscript_entries(corpus, text_root):
    found = {}
    for source in SOURCES:
        file = corpus / f"scene_{source.lower()}.jsonl"
        for row, offset, raw in jsonl(file):
            key = source, short_script(row["script"])
            require(key not in found, f"正文场名重复 {key}")
            require(row["source"].upper() == source, f"正文来源错误 {key}")
            require(row["line_count"] == len(row["lines"]), f"正文行数不一致 {key}")
            ref = file_ref(file, text_root, offset, raw)
            ref["legacy_scene_id"] = row["scene_id"]
            found[key] = (row, ref)
    return found


def manuscript_steps(row, ref, source_slots):
    counters = Counter(line["lineno"] for line in row["lines"])
    kinds = Counter()
    steps = []
    for seq, line in enumerate(row["lines"], 1):
        require(line["seq"] == seq, f"正文定位序号漂移 {row['scene_id']} #{seq}")
        kind = line["kind"]
        slot = source_slots.get((line["lineno"], line["index"]))
        legacy_other = kind == "other" and slot is not None and slot["td"] == 1
        if kind not in VISIBLE and not legacy_other:
            kinds[kind] += 1
            continue
        lineno, index = line["lineno"], line["index"]
        locator = {"seq": seq, "lineno": lineno, "index": index}
        location = origin("manuscript", ref["file"], {"legacy_scene_id": row["scene_id"], **locator})
        step_id = f"line-{lineno}"
        if counters[lineno] > 1:
            require(index is not None, f"正文原位置为复合键但缺 index {row['scene_id']} #{seq}")
            step_id = f"{step_id}-index-{index}"
        if line["empty_slot"]:
            kinds["empty_slot"] += 1
            continue
        if not line["cn"]:
            kinds["missing_translation"] += 1
            steps.append({"id": step_id, "kind": "blocked", "reason": "missing_translation", "origin": location})
            continue
        steps.append({"id": step_id, "kind": "line", "origin": location, "line_ref": locator})
        kinds["body_lines"] += 1
        if legacy_other:
            steps[-1]["presentation_class"] = "narration"
            kinds["source_narration"] += 1
        if slot is not None:
            location["site"]["source_address"] = slot["addr"]
        if line["voice"]:
            steps[-1]["voice_request"] = line["voice"]
            kinds["voice_requests"] += 1
    return steps, kinds


def ot_slots(directory, row):
    if row["source"] != "ot":
        return {}
    path = directory / f"{row['script']}.sob.jsonl"
    raw_slots = {}
    for item in records(path):
        key = item["seq"], item["idx"]
        require(key not in raw_slots, f"OT 源槽定位冲突 {path} {key}")
        raw_slots[key] = item
    for line in row["lines"]:
        key = line["lineno"], line["index"]
        raw = raw_slots.get(key)
        require(raw and raw["kind"] == line["kind"], f"OT 正文与源槽不符 {path} {key}")
    return raw_slots


def supplements(paths):
    return {scene_key(row): row for path in paths for row in records(path)}


def supplement_steps(supplement, details):
    steps = []
    kinds = Counter()
    for row in supplement["rows"]:
        if row["kind"] not in VISIBLE:
            kinds[row["kind"]] += 1
            continue
        if row.get("empty_slot", False):
            kinds["empty_slot"] += 1
            continue
        ref = {field: row[field] for field in ("offset", "length", "sha256", "seq", "lineno", "index")}
        for field in ("file", "text_field", "speaker_field", "trim_trailing"):
            ref[field] = row.get(field, supplement.get(field))
        location = origin("manuscript_supplement", ref["file"], {
            "lineno": row["lineno"], "source_address": row.get("source_address"),
            "file_origin": row.get("localization"),
            "source_speaker_field": supplement.get("source_speaker_field"),
        })
        step_id = f"line-code-{row['source_address']}-index-{row['index']}"
        step = {"id": step_id, "kind": "line", "origin": location, "line_ref": ref}
        detail = details.get(row["seq"])
        if detail:
            require(detail["source_address"] == row["source_address"] and detail["index"] == row["index"],
                    f"台词姓名或语音位置不一致 {supplement['scene']} #{row['seq']}")
            step["speaker"] = detail["speaker_cn"]
            voice = detail.get("voice")
            if voice:
                step["voice_request"] = voice["voice_id"]
                step["voice_gate"] = voice["gate"]
                if voice.get("resolved") and voice.get("asset_key"):
                    step["voice"] = {
                        "source": supplement["source"], "scene": supplement["scene"],
                        **{key: voice[key] for key in ("asset_key", "use_id", "site")},
                    }
                kinds["voice_requests"] += 1
        if row.get("voice"):
            step["voice_request"] = row["voice"]
            kinds["voice_requests"] += 1
        steps.append(step)
        kinds["body_lines"] += 1
    return steps, kinds


def validate_origin(step):
    where = step["origin"]
    require(isinstance(step["id"], str) and step["id"].strip(), "步骤 ID 为空")
    require(all(isinstance(where.get(key), str) and where[key].strip() for key in ("system", "locator")),
            f"步骤来源不完整 {step['id']}")
    require("site" in where, f"步骤原位置缺失 {step['id']}")


def validate_action(step):
    validate_origin(step)
    if step["kind"] == "parallel":
        require(step["join"] in {"all", "none"} and step["actions"], f"并行批次无明确等待 {step['id']}")
        for child in step["actions"]:
            validate_action({**child, "kind": "action"})
        require(len({row["id"] for row in step["actions"]}) == len(step["actions"]), f"并行子步骤重名 {step['id']}")
        return
    require(step["wait"] in {"none", "complete"}, f"动作等待参数未知 {step['id']}")
    require(isinstance(step["command"], str) and step["command"] and isinstance(step["args"], dict),
            f"动作命令不完整 {step['id']}")
    if "media" in step:
        media = step["media"]
        indexed = all(isinstance(media.get(key), str) and media[key] for key in ("source", "asset_key"))
        product = isinstance(media.get("product_asset"), str) and bool(media["product_asset"])
        require(indexed != product, f"动作素材没有唯一身份 {step['id']}")
    require("when" not in step or isinstance(step["when"], dict), f"动作条件格式错误 {step['id']}")


def packet_event(step):
    flattened = {k: v for k, v in step.items() if k not in {"anchor", "action"}}
    if step["kind"] == "action" and "action" in step:
        flattened.update(step["action"])
    return {"anchor": step.get("anchor"), "step": flattened, "status": step.get("status", "selected"),
            "priority": step.get("priority"), "fallback_domain": step.get("fallback_domain")}


def keyed_inputs(paths, multiple=False):
    table = defaultdict(list) if multiple else {}
    for path in paths:
        for record in records(path):
            key = scene_key(record)
            if multiple:
                if "steps" in record:
                    table[key].extend(map(packet_event, record["steps"]))
                else:
                    table[key].append(record)
            else:
                require(key not in table, f"输入重复 {path} {key}")
                table[key] = record
    return table


def scene_events(body, events, all_slots, fallback_rules):
    by_id = {step["id"]: step for step in body}
    by_seq = {step["line_ref"]["seq"]: step for step in body if step["kind"] == "line"}
    placements = defaultdict(list)
    excluded = []
    owned_domains = set()
    selected_ids = {event["step"]["id"] for event in events if event.get("status", "selected") == "selected"
                    and event.get("priority") != "production_fallback"}
    for rule in fallback_rules:
        require(set(rule["required_original_steps"]).issubset(selected_ids), "同域保护依赖的原动作缺失")
    for event in events:
        step = event["step"]
        if event.get("status", "selected") != "selected":
            excluded.append({"id": step["id"], "reason": "event_not_selected", "origin": step.get("origin")})
            continue
        require(step["kind"] in ACTION_KINDS, f"动作表含未知步骤 {step['id']}")
        validate_action(step)
        anchor = event.get("anchor")
        if not anchor:
            excluded.append({"id": step["id"], "reason": "event_missing_anchor", "origin": step["origin"]})
            continue
        position, order = anchor["position"], anchor["order"]
        require(position in {"before", "after"} and type(order) is int, f"动作锚点顺序缺失 {step['id']}")
        target = by_id.get(anchor.get("step")) if "step" in anchor else by_seq.get(anchor.get("legacy_seq"))
        if "step" not in anchor and "legacy_seq" not in anchor:
            require(anchor.get("scene") == "entry", f"动作缺少正文或场入口锚点 {step['id']}")
            anchor_key = "scene-entry", position
        elif target is None and anchor.get("legacy_seq") in all_slots:
            anchor_key = all_slots[anchor["legacy_seq"]], position
        elif target is None:
            excluded.append({"id": step["id"], "reason": "anchor_not_in_visible_body", "origin": step["origin"]})
            continue
        else:
            anchor_key = target["id"], position
        priority = event.get("priority") or step.get("priority")
        domain = event.get("fallback_domain") or step.get("fallback_domain")
        if not domain and step["kind"] == "action":
            domain = step["command"].partition(".")[0]
        if priority == "production_fallback" and any(
            rule["domain"] == domain and anchor.get("legacy_seq", 0) <= rule["through_legacy_seq"]
            for rule in fallback_rules
        ):
            excluded.append({"id": step["id"], "reason": "original_transition_protects_background", "origin": step["origin"]})
            continue
        if domain and priority != "production_fallback" and step.get("domain_authoritative") is True:
            owned_domains.add(domain)
        placements[anchor_key].append((order, step, priority, domain))
    for key, values in list(placements.items()):
        authoritative = {domain for _, _, priority, domain in values if priority != "production_fallback"}
        accepted = []
        for order, step, priority, domain in values:
            if priority == "production_fallback" and (domain in authoritative or domain in owned_domains):
                excluded.append({"id": step["id"], "reason": "original_action_owns_anchor", "origin": step["origin"]})
            else:
                accepted.append((order, step))
        require(len({order for order, _ in accepted}) == len(accepted), "同锚点动作顺序重复；并行请显式成组")
        placements[key] = sorted(accepted, key=lambda item: item[0])
    timeline = []
    body_ids = {step["id"] for step in body}
    ordered = list(all_slots.values()) or list(by_id)
    require(body_ids.issubset(ordered), "正文排入顺序存在缺口")
    for key in ("scene-entry", *ordered):
        timeline.extend(step for _, step in placements[key, "before"])
        if key in body_ids:
            timeline.append(by_id[key])
        timeline.extend(step for _, step in placements[key, "after"])
    return timeline, excluded


def add_line_media(body, rows):
    lines = {step["line_ref"]["seq"]: step for step in body if step["kind"] == "line"}
    used = set()
    for row in rows:
        seq = row["legacy_seq"]
        if seq not in lines:
            continue
        require(seq not in used, f"同一行多个语音绑定 {seq}")
        media = row["voice"]
        has_key = all(bool(media.get(key)) for key in ("source", "asset_key"))
        require(has_key != bool(media.get("product_asset")), f"语音引用无唯一身份 {seq}")
        lines[seq]["voice"] = media
        used.add(seq)
    return len(used)


def targets(exit_step):
    kind = exit_step["kind"]
    validate_origin(exit_step)
    if kind == "jump":
        yield exit_step["target"]
    elif kind == "choice":
        options = exit_step["options"]
        require(len(options) >= 2 and len({option["id"] for option in options}) == len(options),
                f"选择项标识不完整 {exit_step['id']}")
        for option in options:
            require(isinstance(option["label"], str) and option["label"].strip(), f"选择项缺正文 {option['id']}")
            yield option["target"]
    elif kind == "branch":
        branches = exit_step["cases"]
        require(branches and len({case["id"] for case in branches}) == len(branches), f"分歧 ID 重复 {exit_step['id']}")
        for case in branches:
            require(isinstance(case["when"], dict), f"分歧条件缺失 {case['id']}")
            yield case["target"]
    elif kind == "call":
        yield exit_step["target"]
        yield exit_step["resume"]
    elif kind in {"dispatch", "return"}:
        require(isinstance(exit_step["args"], dict) and exit_step["resolver"], f"宿主处理器缺失 {exit_step['id']}")
        yield from exit_step.get("candidates", [])
    elif kind == "blocked":
        require(exit_step.get("reason"), f"阻断缺原因 {exit_step['id']}")
    else:
        require(kind == "end", f"未知场尾 {exit_step['id']}")


def original_roles(index):
    with closing(sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return {
            (source, scene): (record.get("role") or record.get("category") or record.get("scene_type")
                              or record.get("script_kind") or "unclassified")
            for source, scene, raw in db.execute("SELECT source,scene,record_json FROM scene")
            for record in [json.loads(raw)]
        }


def control_inputs(paths):
    table = {}
    for path in paths:
        for record in records(path):
            key = scene_key(record)
            old = table.get(key)
            if old:
                before = old["exit"]["origin"]["system"]
                after = record["exit"]["origin"]["system"]
                if before == "original_evidence" and after in {"previous_build", "legacy_production"}:
                    continue
                require(before in {"previous_build", "legacy_production"} and after == "original_evidence", f"重复的控制权限 {key}")
            table[key] = record
    return table


def apply_control_overlays(paths, controls):
    for path in paths:
        for row in records(path):
            key = scene_key(row)
            require(key in controls, f"覆盖无原合同 {key}")
            previous = controls[key]["exit"]
            current = row["exit"]
            require(current["kind"] == "dispatch", f"宿主覆盖必须分派 {key}")
            current["args"]["original_control"] = previous
            all_candidates = current["candidates"] + list(targets(previous))
            current["candidates"] = list({json.dumps(t, sort_keys=True): t for t in all_candidates}.values())
            controls[key] = row


def schedule_native_fences(timeline, source, scene, cues):
    for row in cues:
        step = row["step"]
        args = step["args"]
        if step["command"] == "flow.dispatch_at_native_fence":
            anchor = args["after_step"]
            matches = [i for i, other in enumerate(timeline) if other["id"] == anchor]
            require(len(matches) == 1 and matches[0] + 1 < len(timeline), f"原分歧锚点不存在 {source}:{scene}:{anchor}")
            index = matches[0] + 1
            continue_here = {"source": source, "scene": scene, "step": timeline[index]["id"]}
            step["scheduled_in_steps"] = True
            timeline.insert(index, {
                "id": step["id"], "kind": "dispatch", "resolver": args.get("resolver", step["command"]),
                "origin": step["origin"], "when": step["when"],
                "args": {**args, "original_continuation": continue_here},
                "candidates": [args["target"], continue_here],
            })
        elif args.get("before_body") is True or step.get("when", {}).get("before_body") is True:
            step["scheduled_in_steps"] = True
            timeline.insert(0, step)


def ot_choice_controls(path, scope, bodies):
    menus = defaultdict(list)
    for edge in records(path):
        if edge["grade"] == "source_case" and edge["from"].startswith("OT:") and edge["kind"].startswith("choice_"):
            menus[edge["from"]].append(edge)
    outcomes = {}
    for node, edges in menus.items():
        key = tuple(node.split(":", 1))
        require(key in scope, f"原选项母场不在范围 {key}")
        sites = {edge["source_anchor"]["offset"] for edge in edges}
        require(len(sites) == 1, f"多个原菜单需要按原游标拆分 {node}")
        menu = sites.pop()
        manuscript = bodies[("OT", short_script(key[1]))][0]
        labels = {}
        for choice in manuscript["choices"]:
            locations = re.search(r"sel=(\d+), addr=(\d+), idx=(\d+)", choice["evidence"])
            require(locations is not None, f"正稿选项缺原标签键 {node}")
            _, address, ordinal = map(int, locations.groups())
            require(address + 4 == menu and ordinal not in labels and choice.get("text_cn"),
                    f"已译选项与物理菜单不同 {node} {menu} {ordinal}")
            labels[ordinal] = choice["text_cn"]
        accepted_rows = {edge["condition"]["accepted_row"] for edge in edges}
        require(accepted_rows == set(labels), f"已译选项与原确认行的全集不同 {node}")
        candidates = sorted({edge["to"] for edge in edges})
        outcomes[key] = {"source": key[0], "scene": key[1], "exit": {
            "id": f"native-choice-{menu}", "kind": "dispatch", "resolver": "ot.plan_choice",
            "origin": origin("original_evidence", str(path), {"coordinate": "SOB_CODE", "offset": menu}),
            "args": {
                "node_id": node, "menu_offset": menu, "host_method": "plan_ot_choice",
                "options": [{"id": f"row-{row}", "row": row, "label": labels[row]} for row in sorted(labels)],
                "cases": edges,
            },
            "candidates": [{"source": dest.split(":", 1)[0], "scene": dest.split(":", 1)[1]} for dest in candidates],
        }}
    return outcomes


def scene_class(row, role):
    if role in {"system_code", "variable_declarations", "system", "shared_framework", "definition_only"}:
        return "service"
    if row["source"] == "OTA" and role and (role == "SOB" or role.startswith(("system", "native"))):
        return "service"
    if row.get("role") == "required_connection":
        return "bridge"
    return "story"


def prompt_inputs(paths, text_root):
    result = defaultdict(list)
    for path in paths:
        for row, offset, raw in jsonl(path):
            prompt = row["prompt"]
            ref = file_ref(path, text_root, offset, raw)
            ref["text_field"] = "prompt.cn"
            key = scene_key(row)
            result[key].append({
                "id": f"prompt-menu-{row['menu_site']['offset']}", "kind": "line",
                "origin": origin("original_evidence", ref["file"], prompt["source"]),
                "line_ref": ref, "presentation_class": "choice_prompt", "speaker": "",
                "trigger": {"prepare_site": row["prepare_site"], "menu_site": row["menu_site"]},
                "legacy": prompt["legacy"], "translation_status": prompt["translation_status"],
            })
    return result


def native_menu_inputs(paths, bodies):
    by_id = {row["scene_id"]: (row, ref) for row, ref in bodies.values()}
    result = defaultdict(list)
    for path in paths:
        for row in records(path):
            source_doc, ref = by_id[row["legacy"]["scene_id"]]
            options = []
            for ordinal, option in enumerate(row["options"]):
                label = option["existing_zh"]
                line = source_doc["lines"][label["seq"] - 1]
                require(all(line[key] == label[key] for key in ("seq", "lineno", "index")) and line["cn"],
                        f"原菜单中文缺少现成可核定行 {row['scene']} {row['code']} {ordinal}")
                options.append({
                    "id": f"row-{ordinal}", "kind": "line", "row": ordinal, "text_source": ref,
                    "line_ref": label, "original_target": option["target_from_static_original_control"],
                    "origin": origin("original_evidence", str(path), option["code_operand"]),
                })
            result[scene_key(row)].append({
                "id": f"native-menu-{row['code']}", "code": row["code"], "options": options,
                "origin": origin("original_evidence", str(path), {"CODE": row["code"], "FILE": row["file_offset"]}),
            })
    return result


def scoped_display_lines(key, selected_cues, admissions, bodies):
    arms = {row["step"]["origin"]["site"]["start"]: row["step"] for row in selected_cues
            if row["step"]["command"] == "text.arm_speaker_voice"}
    output = []
    for row in selected_cues:
        command = row["step"]
        if command["command"] != "text.display_wait" or "body_slot" not in command["args"]:
            continue
        slot = command["args"]["body_slot"]
        arm = arms.get(slot["arm_site"])
        if not arm:
            continue
        choices = [media for media in arm["args"]["resources"] if media["asset_key"] == slot["voice"]]
        if len(choices) != 1 or not (allowed := admissions.get((*key, choices[0]["use_id"]))):
            continue
        asset = choices[0]
        require(asset["asset_key"] in allowed["asset_keys"] and allowed["offset"] == slot["arm_site"],
                f"限位点资源身份错误 {key}")
        require(allowed["details"]["unmatched_literal"] == [slot["literal_start"], slot["marker_start"]],
                f"限位点文本窗口错误 {key}")
        locator = slot["line_ref"]
        document, text_ref = bodies[(key[0], short_script(locator["script"]))]
        row_ref = {field: locator[field] for field in ("seq", "lineno", "index")}
        linedata = document["lines"][row_ref["seq"] - 1]
        require(document["scene_id"] == locator["scene"] and all(linedata[k] == v for k, v in row_ref.items()),
                f"限位点中文正文定位错误 {key}")
        for field in ("jp", "cn"):
            require(digest(linedata[field].encode("utf-8")) == locator[f"{field}_sha256"],
                    f"限位点文本指纹错误 {key} {field}")
        position = command["origin"]["site"]["start"]
        step_id = f"site-line-{position}"
        command["args"]["execution_line_id"] = step_id
        arm["args"]["execution_line_id"] = step_id
        arm["args"]["pending_voice_only"] = True
        output.append({
            "id": step_id, "kind": "line", "line_ref": row_ref, "text_source": text_ref,
            "origin": command["origin"], "when": command.get("when"),
            "voice": {"source": key[0], "scene": key[1], "asset_key": asset["asset_key"],
                      "use_id": asset["use_id"], "site": allowed["site"]},
            "voice_request": arm["args"]["voice_literal"],
            "voice_gate": {"arm": arm["when"], "consume": asset["condition"], "entry": allowed["details"]["entry"]},
            "presentation_class": "admitted_site_only",
            "original_wait": {"arm_step": arm["id"], "display_step": command["id"], "mode": command["wait"]},
        })
    return output


def product_controls(directory, scope, bodies, controls):
    product_keys = {}
    for key, scope_row in scope.items():
        body = bodies.get((key[0], short_script(key[1])))
        if scope_row["use_policy"] == "scene_uses" and body:
            product_keys[body[0]["scene_id"]] = key
    choice_file = directory / "选择支配对说明.tsv"
    options = defaultdict(list)
    with choice_file.open(encoding="utf-8-sig", newline="") as stream:
        for number, row in enumerate(csv.DictReader(stream, dialect="excel-tab"), 2):
            if int(row["项序"]) >= 0:
                options[row["scene_id"]].append((number, row))
    found = {}
    for old_id, key in product_keys.items():
        if key in controls:
            continue
        path = directory / f"scene_{old_id}.tjs"
        if not path.is_file():
            continue
        payload = path.read_bytes()
        next_ids, position = [], None
        product_options = []
        for number, line in enumerate(payload.decode("utf-8-sig").splitlines(), 1):
            line = line.strip()
            if line.startswith("next:"):
                next_ids = json.loads(line.removeprefix("next:").removesuffix(","))
                position = number
            if line.startswith("choices:"):
                literal = r'"(?:\\.|[^"\\])*"'
                product_options = [tuple(map(json.loads, pair)) for pair in re.findall(
                    rf"%\[\s*tx:({literal}),\s*to:({literal})\s*\]", line
                )]
                break
        if position is None:
            continue
        old_options = options.get(old_id, [])
        if old_options:
            if key[0] == "NP":
                continue
            if len(old_options) < 2 or not all(row["目标"] in product_keys and row["文本"] for _, row in old_options):
                continue
            if [(row["文本"], row["目标"]) for _, row in old_options] != product_options:
                continue
            mapped = []
            for row_number, row in old_options:
                source, scene = product_keys[row["目标"]]
                mapped.append({
                    "id": f"choice-{row['项序']}", "label": row["文本"], "target": {"source": source, "scene": scene},
                    "origin": origin("legacy_production", str(choice_file), row_number), "product_pairing": row["依据"],
                })
            tail = {
                "id": "legacy-choice", "kind": "choice", "options": mapped,
                "origin": origin("legacy_production", str(choice_file), [number for number, _ in old_options]),
                "product_source": {"file": str(path), "sha256": digest(payload)},
            }
        elif len(next_ids) == 1 and next_ids[0] in product_keys:
            source, scene = product_keys[next_ids[0]]
            tail = {
                "id": "legacy-next", "kind": "jump", "target": {"source": source, "scene": scene},
                "origin": origin("legacy_production", str(path), {"line": position, "field": "next[0]"}),
                "product_source": {"file": str(path), "sha256": digest(payload)},
            }
        elif len(next_ids) > 1:
            tail = blocked("multi_successor_needs_state_resolution", origin(
                "legacy_production", str(path), {"line": position, "field": "next"}
            ))
            tail["observed_candidates"] = next_ids
        else:
            continue
        found[key] = {"source": key[0], "scene": key[1], "exit": tail}
    return found


def make_scenes(scope, bodies, adds, controls, events, voices, details, cues, prompts, menus, retained, admissions,
                fallback_rules, roles, source_slots):
    scene_stems = Counter((source, short_script(scene)) for source, scene in scope)
    output = {}
    for key, scope_row in scope.items():
        source, scene = key
        stem = (source, short_script(scene))
        prior, ref = bodies.get(stem, ({}, None))
        slots = {}
        if scope_row["use_policy"] == "site_only":
            body, ref, counts, text_state = [], None, Counter(), "site_only_no_body"
        elif ref:
            require(scene_stems[stem] == 1, f"同名字典项对应多个原场 {stem}")
            body, counts = manuscript_steps(prior, ref, ot_slots(source_slots, prior))
            by_seq = {
                step.get("line_ref", step["origin"]["site"])["seq"]: step["id"] for step in body
            }
            slots = {line["seq"]: by_seq.get(line["seq"], f"metadata-slot-{line['seq']}") for line in prior["lines"]}
            text_state = "provided" if counts["body_lines"] else "structure_only"
        elif key in adds:
            by_detail = {row["seq"]: row for row in details.get(key, [])}
            require(len(by_detail) == len(details.get(key, [])), f"附属台词位置重复 {key}")
            body, counts = supplement_steps(adds[key], by_detail)
            by_seq = {step["line_ref"]["seq"]: step["id"] for step in body}
            slots = {line["seq"]: by_seq.get(line["seq"], f"metadata-slot-{line['seq']}") for line in adds[key]["rows"]}
            text_state = "provided_supplement" if counts["body_lines"] else "structure_only"
        else:
            body, counts, text_state = [], Counter(), "body_not_linked"
        add_line_media(body, voices.get(key, []))
        counts["voice_bindings"] = sum("voice" in step for step in body)
        control = controls.get(key)
        timeline, candidates = scene_events(body, events.get(key, []), slots, fallback_rules.get(key, []))
        if control and (text_state not in {"body_not_linked", "site_only_no_body"} or control.get("text_policy") == "control_only"):
            tail = control["exit"]
            require(tail["kind"] in CONTROL_KINDS, f"未知场尾操作 {key}")
            if tail.get("resolver") == "ot.opening_movie":
                movie = tail["args"]["movie"]["media"]
                tail["media"] = {"source": movie["source"], "scene": scene,
                                 "asset_key": movie["key"], "use_id": movie["parent_use_id"]}
        else:
            reason = text_state if text_state in {"body_not_linked", "site_only_no_body"} else "control_not_linked"
            tail = blocked(reason, origin("scope", "selected scene table", scene))
        cue_rows = cues.get(key, [])
        selected_cues = [row for row in cue_rows if row["status"] == "selected"]
        for row in selected_cues:
            validate_action(row["step"])
        prompt_steps = prompts.get(key, []) if scope_row["use_policy"] == "scene_uses" else []
        native_lines, retained_counts = supplement_steps(retained[key], {}) if key in retained else ([], {})
        restricted_lines = scoped_display_lines(key, selected_cues, admissions, bodies) if scope_row["use_policy"] == "site_only" else []
        cue_by_id = {row["step"]["id"]: row["step"] for row in selected_cues}
        if restricted_lines and tail.get("resolver") == "otr.ai_rejoin_ot_shared_after_native":
            for line in restricted_lines:
                arm = cue_by_id[line["original_wait"]["arm_step"]]
                arm["scheduled_in_steps"] = True
                cue_by_id[line["original_wait"]["display_step"]]["scheduled_in_steps"] = True
                timeline.extend((arm, line))
        timeline.append(tail)
        schedule_native_fences(timeline, source, scene, selected_cues)
        ids = [step["id"] for step in timeline]
        require(len(set(ids)) == len(ids), f"步骤 ID 重复 {key}")
        location = {
            "schema": SCHEMA, "source": source, "scene": scene,
            "entry": ids[0], "text_source": ref, "steps": timeline,
            "native_controls": selected_cues, "native_prompts": prompt_steps, "native_menus": menus.get(key, []),
            "native_lines": native_lines + restricted_lines,
            "coverage": {
                "text": text_state, "upstream_role": roles.get(key), "scope_role": scope_row.get("role"),
                "scene_class": scene_class(scope_row, roles.get(key)),
                "use_policy": scope_row["use_policy"],
                "counts": counts, "event_steps": sum(step["kind"] in ACTION_KINDS for step in timeline),
                "native_controls": len(selected_cues), "native_control_candidates": len(cue_rows) - len(selected_cues),
                "native_prompts": len(prompt_steps),
                "native_menus": len(menus.get(key, [])),
                "native_lines": len(native_lines), "native_line_counts": retained_counts,
                "restricted_display_lines": len(restricted_lines),
                "unplaced_events": candidates, "exit_kind": tail["kind"],
                "exit_origin": tail["origin"]["system"],
                "tail_block_reason": tail.get("reason") if tail["kind"] == "blocked" else None,
            },
        }
        output[key] = location

    for location in output.values():
        for control in (step for step in location["steps"] if step["kind"] in CONTROL_KINDS):
            for target in targets(control):
                key = scene_key(target)
                require(key in output, f"后继超出已选场范围 {key}")
                destination = output[key]
                if "site" in target or "coordinate" in target:
                    require(target.get("coordinate") and type(target["site"]) is int and "step" not in target,
                            f"原游标必须与正文步骤区分 {target}")
                    continue
                if not target.get("step"):
                    target["step"] = destination["entry"]
                require(target["step"] in {step["id"] for step in destination["steps"]}, f"后继步骤不存在 {target}")
    return output


def reachability(output, entry):
    visited, pending = set(), [entry]
    cross_source = []
    while pending:
        key = pending.pop()
        if key in visited:
            continue
        visited.add(key)
        tail = next(step for step in output[key]["steps"] if step["kind"] in CONTROL_KINDS)
        if tail["kind"] in {"dispatch", "branch", "return", "blocked", "end"}:
            continue
        for target in targets(tail):
            edge = scene_key(target)
            if edge[0] != key[0]:
                cross_source.append({"from": list(key), "to": list(edge), "origin": tail["origin"]["system"]})
            pending.append(edge)
    opening_step = output[entry]["steps"][-1]
    after_opening = {}
    if opening_step.get("resolver") == "ot.opening_movie" and len(opening_step["candidates"]) == 1:
        target = scene_key(opening_step["candidates"][0])
        after_opening = reachability(output, target)["reachable_before_host_dispatch"]
    return {
        "reachable_before_host_dispatch": dict(Counter(key[0] for key in visited)),
        "reachable_after_confirmed_opening_before_next_host_dispatch": after_opening,
        "cross_source_edges": cross_source,
        "cross_source_guarded_cues": [
            {"from": list(key), "target": cue["step"]["args"]["target"], "when": cue["step"]["when"]}
            for key, scene in output.items() for cue in scene["native_controls"]
            if cue["step"]["command"] in {"flow.handoff", "flow.dispatch_at_native_fence"}
        ],
    }


def publish(out, output, entry, pins, entry_policy):
    out.mkdir()
    scene_dir = out / "scenes"
    scene_dir.mkdir()
    scene_files, coverage = [], []
    for key, data in output.items():
        token = digest(json.dumps(key, ensure_ascii=False).encode("utf-8"))[:20]
        file = f"scenes/{key[0]}-{token}.json"
        checksum = write_json(out / file, data)
        scene_files.append({"source": key[0], "scene": key[1], "file": file, "sha256": checksum})
        coverage.append({"source": key[0], "scene": key[1], **data["coverage"]})
    tree_sha = digest("".join(f"{row['file']}\t{row['sha256']}\n" for row in sorted(scene_files, key=lambda item: item["file"])).encode())
    state = {
        "schema": SCHEMA, "entry": {"source": entry[0], "scene": entry[1], "step": output[entry]["entry"]},
        "scenes": scene_files, "scene_tree_sha256": tree_sha,
    }
    write_json(out / "manifest.json", state)
    write_json(out / "coverage.json", {
        "schema": SCHEMA, "inputs": pins, "scenes": coverage, "main_entry_graph": reachability(output, entry),
        "external_entry_policy": entry_policy, "scene_tree_sha256": tree_sha,
        "blocked_counts": dict(Counter(
            f"{row['scene_class']}:{row['use_policy']}:{row['text']}" for row in coverage if row["exit_kind"] == "blocked"
        )),
    })


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--text-root", required=True, type=Path)
    cli.add_argument("--corpus", required=True, type=Path)
    cli.add_argument("--ot-slots", required=True, type=Path)
    cli.add_argument("--scope", required=True, type=Path)
    cli.add_argument("--site-scope", type=Path)
    cli.add_argument("--index", required=True, type=Path)
    cli.add_argument("--entry", required=True, nargs=2, metavar=("SOURCE", "SCENE"))
    cli.add_argument("--control", action="append", default=[], type=Path)
    cli.add_argument("--control-overlay", action="append", default=[], type=Path)
    cli.add_argument("--events", action="append", default=[], type=Path)
    cli.add_argument("--supplement", action="append", default=[], type=Path)
    cli.add_argument("--line-media", action="append", default=[], type=Path)
    cli.add_argument("--line-details", action="append", default=[], type=Path)
    cli.add_argument("--native-cues", action="append", default=[], type=Path)
    cli.add_argument("--prompts", action="append", default=[], type=Path)
    cli.add_argument("--native-menus", action="append", default=[], type=Path)
    cli.add_argument("--retained", action="append", default=[], type=Path)
    cli.add_argument("--entry-policy", type=Path)
    cli.add_argument("--ot-choice-evidence", type=Path)
    cli.add_argument("--fallback-rules", action="append", default=[], type=Path)
    cli.add_argument("--legacy-story", type=Path)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    scope = {
        scene_key(row): row for row in records(args.scope)
        if row["source"] in SOURCES and row["status"] == "selected"
    }
    entry = tuple(args.entry)
    require(entry in scope, f"入口不在已选范围 {entry}")
    bodies = manuscript_entries(args.corpus, args.text_root.resolve())
    additions = supplements(args.supplement)
    controls = control_inputs(args.control)
    if args.ot_choice_evidence:
        exact_choices = ot_choice_controls(args.ot_choice_evidence, scope, bodies)
        require(not (set(controls) & set(exact_choices)), "原菜单和场尾合同需明确合并责任")
        controls.update(exact_choices)
    if args.legacy_story:
        controls.update(product_controls(args.legacy_story, scope, bodies, controls))
    apply_control_overlays(args.control_overlay, controls)
    events = keyed_inputs(args.events, multiple=True)
    voices = keyed_inputs(args.line_media, multiple=True)
    details = keyed_inputs(args.line_details, multiple=True)
    cues = keyed_inputs(args.native_cues, multiple=True)
    prompts = prompt_inputs(args.prompts, args.text_root.resolve())
    menus = native_menu_inputs(args.native_menus, bodies)
    retained = supplements(args.retained)
    fallback_rules = keyed_inputs(args.fallback_rules, multiple=True)
    admissions = {}
    if args.site_scope:
        admissions = {(*scene_key(row), row["details"]["source_use_id"]): row for row in records(args.site_scope)
                      if row["status"] == "selected" and row.get("admit_assets") and "source_use_id" in row["details"]}
    require(not (set(controls) - set(scope)), f"正式控制表含范围外场 {sorted(set(controls) - set(scope))}")
    output = make_scenes(scope, bodies, additions, controls, events, voices, details, cues, prompts, menus, retained, admissions,
                         fallback_rules,
                         original_roles(args.index), args.ot_slots)
    files = [args.scope, args.index, *args.control, *args.control_overlay, *args.events, *args.supplement, *args.line_media,
             *args.line_details, *args.native_cues, *args.prompts, *args.native_menus, *args.retained, *args.fallback_rules]
    entry_policy = None
    if args.entry_policy:
        files.append(args.entry_policy)
        entry_policy = json.loads(args.entry_policy.read_text(encoding="utf-8"))
    if args.site_scope:
        files.append(args.site_scope)
    if args.ot_choice_evidence:
        files.append(args.ot_choice_evidence)
    files.extend([Path(__file__), Path(__file__).with_name("execution_store.gd"), Path(__file__).with_name("smoke.gd")])
    if args.legacy_story:
        files.append(args.legacy_story / "选择支配对说明.tsv")
    files.extend(args.corpus / f"scene_{source.lower()}.jsonl" for source in SOURCES)
    pins = {str(path): file_digest(path) for path in files}
    publish(args.out, output, entry, pins, entry_policy)
    texts = Counter(scene["coverage"]["text"] for scene in output.values())
    controls = Counter(scene["coverage"]["exit_kind"] for scene in output.values())
    print(json.dumps({"scenes": len(output), "text": texts, "control": controls}, ensure_ascii=False))


if __name__ == "__main__":
    main()
