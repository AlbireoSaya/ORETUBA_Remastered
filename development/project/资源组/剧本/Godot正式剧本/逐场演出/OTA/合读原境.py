"""Apply the reviewed original-context rows at the same OTA scene read."""
from functools import lru_cache
from hashlib import sha256
import json
import re


MISSING_LABELS = {
    "original_optional_archive_absent": "原安装无可选覆盖档，原启动继续请求 SCRIPT.LPK",
    "original_optional_component_absent": "原安装无可选组件，仍进入电影组件初始化",
    "original_optional_initializer_absent_with_proved_fallback": "原安装无可选初始化档，走 USER_VAR 备援和 FUNC_LIB 加载",
    "original_installation_marker_path_construction": "拼接安装标记路径",
    "original_installation_optical_marker_probe": "探测安装介质标记，保留失败后的取消和重试",
    "original_image_lookup_absent_nonfatal": "本版开图失败返回2，父流程继续请求独立的 MS_FRAME.GMP 布局，窗口表现待证",
}
BINDING_LABELS = {
    "original_conditional_history_lookup": "按原语音前缀有条件选图",
    "verified_original_video_payload_final_selection_pending": "原安装影片已核，用户定稿选择待确认",
    "selected_native_animation_payload": "已登记原生动画载体",
    **MISSING_LABELS,
}
HISTORY_NEGATIVES = {
    "outside_original_history": "履历未打开",
    "no_voice_name": "履历行无语音名",
    "voice_table_missing": "VOICEINF 表不可用",
    "no_alias_prefix_match": "找不到匹配的原语音前缀",
}
DIRECTOR_USES = {
    "play_already_loaded_slot": "取已装声音槽",
    "restore_captured_bgm": "依回放前捕获曲号与当前选择复原",
    "host_font_substitution": "由本机原字体服务判定",
    "optional_source_container": "依启动发现可选覆档",
    "runtime_state_file": "玩家状态读写",
    "optional_configured_voice_load": "按原配置准备可选开幕声",
    "voice_prefix_index_to_thumbnail": "按原语音前缀有条件选图",
    "restore_source_script_by_player_state": "按玩家状态选择原场和消息锚",
    "source_container_bootstrap": "原引导归档",
    "source_container_registration": "按原初始化序号登记归档",
}


def checked_bytes(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} 指纹不符")
    return data


@lru_cache(maxsize=1)
def inputs(root, context_manifest, context_sha, media_delta, media_sha):
    path = root / context_manifest
    manifest = json.loads(checked_bytes(path, context_sha))
    contents = {name: checked_bytes(path.parent / name, pin)
                for name, pin in manifest["output_hashes"].items()}
    sites = [json.loads(line) for line in contents["原位置差量.jsonl"].splitlines()]
    dynamic = [json.loads(line) for line in contents["动态用点差量.jsonl"].splitlines()]
    portrait = json.loads(contents["履历头像原证.json"])
    media = json.loads(checked_bytes(root / media_delta, media_sha))
    return manifest, sites, dynamic, portrait, media


def event_key(event):
    return event["site"]["coordinate"], event["site"]["offset"]


def director_key(event):
    coordinate, offset = event_key(event)
    return f"{coordinate} {offset}"


def validate_hook(doc, event, hook):
    if (hook["source"], hook["scene"]) != (doc["source"], doc["scene"]):
        raise ValueError(f"原场身份不符：{hook}")
    if event_key(event) != (hook["coordinate"], hook["offset"]):
        raise ValueError(f"原位置不符：{hook}")
    expected = hook.get("record_sha256")
    if expected and expected != event.get("linear_fact", event["original"]).get("record_sha256"):
        raise ValueError(f"原记录指纹不符：{hook}")


def history_choice(targets, values):
    if values.get("history_active") is False:
        return {"state": "no_request", "reason": "outside_original_history"}
    if values.get("history_active") is not True:
        return {"state": "requires_original_context"}
    if "voice_name" not in values:
        return {"state": "requires_original_context"}
    if not values["voice_name"]:
        return {"state": "no_request", "reason": "no_voice_name"}
    if values.get("voice_table_ready") is False:
        return {"state": "no_request", "reason": "voice_table_missing"}
    if values.get("voice_table_ready") is not True:
        return {"state": "requires_original_context"}
    for target in targets:
        if values["voice_name"].startswith(target["selector"]):
            return {"state": "request_original_portrait", "selected": target}
    return {"state": "no_request", "reason": "no_alias_prefix_match"}


def bgm_choice(inventory, values):
    captured = values.get("captured_track")
    current = values.get("current_track")
    if captured == 0:
        return {"state": "stop_now", "clears_fading_remainder": True, "player_arguments": []}
    if captured is None or current is None:
        return {"state": "requires_original_context"}
    if captured == current:
        return {"state": "keep_existing_progress", "player_arguments": []}

    base = f"bgm{captured:02d}"
    names = set(inventory["matching_bgm_members"])
    main = f"{base}.ogg"
    order = [main] if main in names else [f"{base}b.ogg", f"{base}a.ogg"]
    arguments = []
    for name in order:
        key = f"ota:bgm.lpk:{name}"
        arguments.append({"asset_key": key, "original_member_present": name in names,
                          "canonical_id": inventory["asset_keys"].get(key)})
    return {"state": "restore_changed_track", "captured_track": captured,
            "unsuffixed_lookup": f"ota:bgm.lpk:{main}", "player_arguments": arguments}


def patch_binding(places, row, media, labels):
    use = row["use_id"]
    resource, event = places[use]
    fields = ("source", "scene", "use_id", "site", "asset_key")
    if any(row[k] != resource[k] for k in fields):
        raise ValueError(f"素材差量身份不符：{use}")
    binding = row["binding"].copy()
    resource["asset_binding"] = binding
    status, reason = binding["status"], binding["reason"]
    # Historical source status records what the original index reported.
    if reason in BINDING_LABELS:
        labels[use] = BINDING_LABELS[reason]
    elif status in BINDING_LABELS:
        labels[use] = BINDING_LABELS[status]
    if str(use) in media["targets"]:
        binding["targets"] = media["targets"][str(use)]
    if str(use) in media["selectors"]:
        binding["selector"] = media["selectors"][str(use)]
    if status != "missing" and reason in MISSING_LABELS:
        resource["original_index_status"] = resource["status"]
        resource["status"] = status
        event["open_items"] = [item for item in event["open_items"]
                               if item != {"id": "source_asset_missing", "name": resource["name"]}]


def apply_site(doc, event, row):
    validate_hook(doc, event, row)
    event["original_context"] = row.copy()
    context = event["original_context"]
    if row["state"] == "asset_owner_open":
        missing = [r for r in event["resources"]
                   if r["asset_binding"]["reason"] in MISSING_LABELS]
        if len(missing) != 1:
            raise ValueError(f"旧缺项与素材原件证据未对齐：{row['scene']}@{row['offset']}")
        resource = missing[0]
        binding = resource["asset_binding"]
        context["state"] = ("original_visual_lookup_open" if binding["status"] == "missing"
                            else "original_asset_disposition_classified")
        context["asset_disposition"] = {
            "source": resource["source"], "scene": resource["scene"], "site": resource["site"],
            "use_id": resource["use_id"], "status": binding["status"], "reason": binding["reason"],
            "evidence": binding["evidence"],
        }
    return context


def apply_use(doc, events, places, row, portrait, media, values):
    use = row["use_id"]
    resource, event = places[use]
    if any(row[key] != resource[key] for key in ("source", "scene", "use_id", "site")):
        raise ValueError(f"动态差量身份不符：{use}")
    for name in ("source_hook", "capture", "store"):
        if name in row:
            hook = row[name]
            validate_hook(doc, events[(hook["coordinate"], hook["offset"])], hook)
            if name == "source_hook" and event_key(event) != (hook["coordinate"], hook["offset"]):
                raise ValueError(f"动态差量归属原位不符：{use}")
    rule = row.copy()
    resource["original_context"] = rule
    binding = resource["asset_binding"]
    if use == 83807:
        selector = binding["selector"]["evidence"]
        negatives = portrait["negative_paths"]
        targets = sorted(binding["targets"], key=lambda t: t["evidence"]["original_alias_index"])
        if (binding["canonical_id"] is not None or
                [t["selector"] for t in targets] != [t["alias"] for t in portrait["source_positive_aliases"]] or
                any(any(t["evidence"][key] != p[key] for key in p)
                    for t, p in zip(targets, portrait["source_positive_aliases"])) or
                selector["negative_paths"] != negatives or not selector["no_request_if_original_outside_backlog"]):
            raise ValueError("履历头像的候选映射与原 VOICEINF 证据不符")
        for stale_field in ("catalog_bound", "catalog_needs_new_bindings"):
            del rule[stale_field]
        rule["selection_order"] = "original_voiceinf_alias_order_case_sensitive_prefix"
        rule["negative_outside_history"] = True
        rule["positive_alias_count"] = len(targets)
        rule["canonical_media_count"] = len({t["canonical_id"] for t in targets})
        rule["fixed_thumbnail_site"] = {"source": "OTA", "scene": "main", "site": "native:0x43c7ad",
                                       "use_id": 83815, "distinct_call": True}
        rule["resolution"] = history_choice(targets, values)
    if use == 83683:
        archive = media["original_bgm"]
        rule["archive_evidence"] = {key: archive[key] for key in ("path", "sha256", "member_count")}
        rule["changed_track_lookup"] = ["unsuffixed_if_present", "otherwise_b_then_a"]
        rule["resolution"] = bgm_choice(archive, values)
    return resource


def director_note(context):
    state = context["state"]
    if state == "no_known_explicit_ingress":
        count = context["explicit_entry_count"]
        return f"已查的 {count} 个显式父入口均未通至此位，间接入口待证。"
    if state == "resolved_original_optional_navigation":
        names = {"up": "上", "down": "下", "left": "左", "right": "右"}
        links = "／".join(f"{names[k]}→{v}" for k, v in context["writes_navigation"].items())
        note = (f"鉴赏项{context['action']}方向邻接 {links}，目标已登记、可用且可见才转焦与置状态4。"
                "失败时不转给该邻项，进入原回退 0x45C44D。")
        slot = context.get("category_1_replay_route", {}).get("slot")
        if slot:
            note += f"另按确认才根据 G0[{slot['unlock_global']}] 的原开放门选择回放 {slot['name']}。"
        return note
    return context.get("boundary", "")


def original_slot_argument(value):
    if "constant" in value:
        return str(value["constant"])
    return f"原帧 +{value['frame_plus']}"


def bgm_argument_note(argument):
    name = argument["asset_key"].rsplit(":", 1)[-1]
    if not argument["original_member_present"]:
        return name + "（原档查无此项）"
    if argument["canonical_id"] is None:
        return name + "（原成员在，素材 r05 未准入）"
    return name


def media_note(resource, inventory):
    use = resource["use_id"]
    rule = resource.get("original_context")
    if use == 83807:
        note = ("显示有语音名的履历行时按原 VOICEINF 顺序查区分大小写的前缀。"
                "56个前缀映32个原 SYS 项、26个候选实体。履历未开、无语音名、表失效或无匹配时不请求头像。"
                "固定 TH_X 的另一次调用在 0x43C7AD（用点83815）。")
        resolution = rule["resolution"]
        if resolution["state"] == "no_request":
            note += f"按代入值，{HISTORY_NEGATIVES[resolution['reason']]}，本处不请求。"
        if resolution["state"] == "request_original_portrait":
            target = resolution["selected"]
            note += f"按代入值命中前缀 {target['selector']}，请求 {target['evidence']['request']}。"
        return note
    if use == 83683:
        unlisted = {name for name in inventory["matching_bgm_members"]
                    if f"ota:bgm.lpk:{name}" not in inventory["asset_keys"]}
        tracks = sorted({int(re.fullmatch(r"bgm(\d+)[ab]?\.ogg", name)[1]) for name in unlisted})
        missing = "、".join(map(str, tracks))
        note = ("鉴赏回放前于 @114252 捕获曲号，@114276 写 G0[270]。"
                "回放返回时零曲号立即停播并清余轨，同一非零曲号沿用进度，"
                "换曲优先查无后缀文件，缺时以 B→A 作为同一播放器的两输入。"
                f"曲号 {missing} 的 A/B 原成员都在原 BGM.LPK，素材 r05 尚未准入，自然到达条件待证。")
        resolution = rule["resolution"]
        if resolution["state"] == "stop_now":
            note += "按代入值立即停止并清余轨，无新媒体请求。"
        if resolution["state"] == "keep_existing_progress":
            note += "按代入值沿用原播放进度，无新媒体请求。"
        if resolution["state"] == "restore_changed_track":
            names = " → ".join(map(bgm_argument_note, resolution["player_arguments"]))
            note += f"按代入值换曲，播放器按 {names} 入参。"
        return note
    if use == 83815:
        return "原履历控件独立固定调用 TH_X，仍受其本地触发条件约束。"
    if use == 83804:
        return ("第48号图为 1×1 不透明白像素，3747 ms 提交末图，3780 ms 进入终态。"
                "白底上的辨识、负坐标裁切及原窗口合成待证。")
    return describe_dynamic_use(resource, rule) if rule else ""


def describe_dynamic_use(resource, rule):
    kind = rule["request_kind"]
    if kind == "play_already_loaded_slot":
        args = rule["source_arguments"]
        slot, loop = (original_slot_argument(args[key]) for key in ("slot", "loop"))
        scope = ""
        if rule.get("known_explicit_path") is False:
            scope = f"已查 {rule['explicit_shared_entry_count']} 个显式父入口未通至此位，间接入口待证。"
        return f"槽号取 {slot}，循环标记取 {loop}。{rule['positive']}。{rule['negative']}。{scope}"
    if kind == "host_font_substitution":
        return "此位向系统字体服务请求原配置字体。实际已装字体、系统选面及替代渲染随当时环境。"
    if kind == "optional_source_container":
        return f"原启动发现决定 `{rule['name_template']}` 的编号与实际成员。{rule['negative']}。"
    if kind == "runtime_state_file":
        name = rule["file_or_selector"]
        roles = {
            "system.read_history_load": "构建活动正文控制器时读取全局逐场已读历史",
            "system.global_state_read": "原初始化登记全局文件名，后续用该名读写全局门和菜单记忆",
            "system.global_state_write": "原结束或退场按全局写回条件处理门和菜单记忆",
        }
        if resource["site"] == "native:save_slot_path":
            return ("玩家选槽或原自动档、快捷档选槽时解析磁盘路径。取消或选槽失败保持无选中路径，"
                    "进入恢复后仍须原档校验。档案为运行时玩家资料。")
        action = roles.get(rule["role"], "原启动读取或正常退场写回时处理应用配置资料")
        return f"`{name}` 用于{action}，内容来自运行时玩家资料。"
    if kind == "optional_configured_voice_load":
        follow = rule["follows"]
        return (f"H9(3,4) 许可枚举，且原 `_LOGO` 行有匹配的外部配置名才准备音频。"
                f"声音交给 @{follow['play_site']} 的槽 {follow['slot']}。{rule['negative']}。")
    if kind == "restore_source_script_by_player_state":
        return f"从玩家状态取原场名和原消息索引。{rule['positive']}。{rule['negative']}。"
    if kind == "source_container_bootstrap":
        return f"原启动使用 `{rule['archive_name']}` 引导解包脚本，此处把控制交给同版 GameInit.sob。"
    if kind == "source_container_registration":
        parent = " → ".join(rule["parent"])
        args = ", ".join(map(str, rule["source_arguments"]))
        return (f"原冷启动路径 `{parent}` 使用此位。原循环序号 {rule['loop_ordinal']} "
                f"登记 `{rule['archive_name']}`，原三参数为 ({args})，随后按父位置继续。")
    raise ValueError(f"缺少动态用点的中文说明 {kind}")


def update_director(doc, annotations, labels, other_notes):
    pattern = re.compile(r"(?P<mark>\[(?P<use>\d+)\])（[^）]*）")

    def caption(match, site_labels):
        label = site_labels.get(int(match["use"]))
        return f"{match['mark']}（{label}）" if label else match[0]

    markdown = doc["director"]["markdown"]
    lines = []
    for line in markdown.splitlines():
        if line == f"[机读场稿]({doc['scene']}.json) · [逐场入口](../README.md)":
            line = f"[本场生效机读]({doc['scene']}.json) · [逐场索引](../索引.md)"
        key = line.split(" | ", 1)[0][2:] if line.startswith("| ") else ""
        notes = annotations.get(key)
        if site_labels := labels.get(key):
            line = pattern.sub(lambda match: caption(match, site_labels), line)
        if notes:
            cells = line.split(" | ", 3)
            cells[2] += "<br>" + "<br>".join(note.replace("|", "｜") for note in notes)
            line = " | ".join(cells)
        lines.append(line)
    if other_notes:
        lines += ["", "## 独立原位", "", *other_notes]
    doc["director"]["markdown"] = "\n".join(lines) + ("\n" if markdown.endswith("\n") else "")


def apply(root, doc, augmentation, values):
    original, sites, uses, portrait, media = inputs(
        root, augmentation["context_manifest"], augmentation["context_sha256"],
        augmentation["asset_projection"], augmentation["asset_projection_sha256"])
    catalog = augmentation["asset_catalog"]
    baseline = doc["canonical_catalog"]
    if (original["baseline"] != doc["version"] or
            media["baseline_catalog_sha256"] != baseline["sha256"] or
            media["asset_catalog_sha256"] != catalog["sha256"]):
        raise ValueError("场稿、原语境或素材基线不一致")
    doc["canonical_catalog"] = catalog
    doc["context_evidence"] = {
        "version": original["version"], "manifest_sha256": augmentation["context_sha256"],
        "review": augmentation["context_review"],
        "asset_projection_sha256": augmentation["asset_projection_sha256"],
        "director_values": values, "original_asset_catalog": baseline,
    }

    events = {event_key(event): event for event in doc["events"]}
    places = {r["use_id"]: (r, event) for event in doc["events"] for r in event["resources"]}
    for event in doc["events"]:
        if old := event.get("original_resource_index_exception"):
            places[old["use_id"]] = old, event
    places.update({r["use_id"]: (r, None) for r in doc["other_uses"]})
    labels = {}
    for row in media["changed_calls"]:
        if row["scene"] == doc["scene"]:
            patch_binding(places, row, media, labels)
    if doc["scene"] == "logo":
        resource, event = places[83804]
        if event_key(event) != ("SOB_CODE", 964) or resource["site"] != "sob:964":
            raise ValueError("原 Logo 动画入口不符")
        resource["original_context"] = {
            "source": "OTA", "scene": "logo", "site": "sob:964", "use_id": 83804,
            "terminal_image": {"index": 48, "width": 1, "height": 1, "rgba": [255, 255, 255, 255],
                               "submitted_ms": 3747, "terminal_state_ms": 3780},
            "original_window_composition": "unverified",
            "evidence": catalog["review"],
        }
    for row in sites:
        if row["scene"] == doc["scene"]:
            apply_site(doc, events[(row["coordinate"], row["offset"])], row)
    for row in uses:
        if row["scene"] == doc["scene"]:
            apply_use(doc, events, places, row, portrait, media, values)
    if doc["scene"] == "main":
        labels[83815] = "独立固定头像调用"

    keep_assets = set()
    for resource, _event in places.values():
        binding = resource["asset_binding"]
        if ident := binding["canonical_id"]:
            keep_assets.add(ident)
        keep_assets.update(t["canonical_id"] for t in binding.get("targets", ()))
        resolution = resource.get("original_context", {}).get("resolution", {})
        keep_assets.update(a["canonical_id"] for a in resolution.get("player_arguments", ())
                           if a["canonical_id"])
    combined = doc["canonical_assets"] | media["canonical_assets"]
    doc["canonical_assets"] = {ident: combined[ident] for ident in sorted(keep_assets)}

    annotations = {}
    inventory = media["original_bgm"]
    for event in doc["events"]:
        resources = sorted(event["resources"], key=lambda r: r.get("original_context", {}).get("loop_ordinal", 0))
        notes = []
        for resource in resources:
            note = media_note(resource, inventory)
            kind = resource.get("original_context", {}).get("request_kind")
            if kind in DIRECTOR_USES:
                use = resource["use_id"]
                labels[use] = DIRECTOR_USES[kind]
                note = f"用点 {use} · {note}"
            if note:
                notes.append(note)
        if context := event.get("original_context"):
            notes.append(director_note(context))
        if active := [note for note in notes if note]:
            annotations[director_key(event)] = active
    labels_by_site = {}
    for use, label in labels.items():
        _resource, event = places[use]
        if event is not None:
            labels_by_site.setdefault(director_key(event), {})[use] = label
    other_notes = [f"- `{resource['site']}` 用点 {resource['use_id']} · {media_note(resource, inventory)}"
                   for resource in doc["other_uses"] if "original_context" in resource]
    update_director(doc, annotations, labels_by_site, other_notes)
    return doc
