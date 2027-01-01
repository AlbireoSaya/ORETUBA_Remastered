extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const Manuscript := preload("res://formal/manuscript.gd")

const Positions := preload("res://formal/side_ota_positions.gd")
const EntryState := preload("res://formal/ota_entry_state.gd")
const FlowSourceEntry := preload("res://formal/flow_source_entry.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const Route13Choice := preload("res://formal/side_ota_route13_choice.gd")
const Compiled := preload("res://formal/ota_compiled_program.gd")
const ControlOps := preload("res://formal/ota_control_ops.gd")
const Subcall := preload("res://formal/ota_subcall_attestation.gd")
const StateOps := preload("res://formal/ota_state_ops.gd")
const CommonMenu := preload("res://formal/ota_menu_boundary.gd")
const OpeningService := preload("res://formal/ota_service_control.gd")
const NoticeService := preload("res://formal/ota_notice_service.gd")
const Gallery := preload("res://formal/ota_gallery_entry.gd")
const GalleryMessage := preload("res://formal/ota_gallery_message.gd")
const VoicedChoice := preload("res://formal/ota_voiced_choice.gd")
const SharedVoice := preload("res://formal/ota_shared_voice_exit.gd")
const EPILOGUE_STOP_VISIT := "epilogue_stop_visit"
const OP := "ota:data.lpk:op.mpg"
const OP_USE := 82041
const ReadCompletion := preload("res://formal/ota_read_completion.gd")
const READ_MENU_SLOTS := {"11_3b0":[80],"11_3d0":[58,59],"12_3a0":[192],"12_4c0":[124,125],
	"13_3c0":[64],"14_6a0":[33],"14_6c0":[19],"24_1b":[6],"24_2b":[3,4],"24_2c":[2,3],
	"24_2d":[2,3],"24_3b":[2,3],"24_3c":[2,3],"24_3d":[2,3],"24_3e":[2,3],"24_4b":[3,4],
	"24_4c":[3,4],"24_4d":[2,3],"24_4e":[2,3],"24_5a":[4,5]}
const HEX_BITS := "0123456789abcdef"
# Original increment expressions confirmed in OTA-3231 independent r01.
const SCORE_SITES := {"24_1b":[2155,5968],"24_2b":[2064],"24_2c":[1758,9942],"24_2d":[7412],
	"24_3b":[11061],"24_3c":[11866],"24_3d":[1809,7607],"24_3e":[2017,9370],
	"24_4b":[1949,7862],"24_4c":[8066],"24_4d":[1771],"24_4e":[2095]}
const END_SITE_FLAGS := {"31_1":[17],"32_1":[19],"33_1":[20],"34_1":[15,16],"41_5":[5],"42_5":[6],"61_1c":[18],
	"14_6a1":[21],"14_6a2":[22],"14_6a3":[23]}
const STORY_LABELS := {
	"11_1a": "羽田鹰志篇", "12_1a": "千岁鹫介篇", "13_1a": "成田隼人篇", "14_1a": "第四篇",
	"21_1a": "那之后的美咲", "22_1a": "圣日的狩男", "23_1a": "青女！～放学后的小姑娘们Ｒ～", "24_1a": "五人五色",
	"31_1": "那天的思念禁止覆盖", "32_1": "每天都是浪漫书店篇", "33_1": "归来的成田工务店",
	"34_1": "公主·滚动雷霆", "41_1": "噗呐田君的新年参拜", "42_1": "噗呐田君的情人节",
	"61_1a": "心动的明日香", "61_2a": "情绪高涨的小京",
	"62_1a": "甜蜜蜜的小日和", "63_1a": "暖洋洋的鸣", "64_1a": "小小小小小鸠①",
	"64_2a": "小小小小小鸠②", "64_3a": "小小小小小鸠③",
}
const FLAGS_AT_SITE := {"11_3b2": [7126, "287"], "12_4c1": [3180, "288"], "13_3c1": [1779, "289"]}
const LOCAL_BRANCHES := {"11_5d": 38653, "12_1e": 49533, "13_2b": 50995}
const RUNTIME_FLAGS := ["255", "261", "267", "282", "284", "285", "286", "287", "288", "289"]
const RESET_STORY_FLAGS := ["267", "286", "287", "288", "289"]

var _owner: WeakRef
var host: RefCounted:
	get:
		return _owner.get_ref()
var menus := {}
var text_root := ""
var route13_choice := Route13Choice.new()


func _init(owner: RefCounted, flow_root: String) -> void:
	_owner = weakref(owner)
	text_root = DataPaths.text_root()
	var file := FileAccess.open(flow_root.path_join("原位菜单-r02.jsonl"), FileAccess.READ)
	if file == null:
		return
	while not file.eof_reached():
		var line := file.get_line().trim_prefix("\ufeff").strip_edges()
		if line.is_empty():
			continue
		var row: Variant = JSON.parse_string(line)
		if row is Dictionary and row.get("source") == "OTA" and row.get("resolver") == "ota.choice_at":
			menus[row["scene"]] = row
	file.close()


func ready() -> bool:
	return menus.size() == 20


func _initial_local(state: Dictionary, epoch: String) -> Dictionary:
	var flags: Dictionary = state.get("profile", {}).get("side_ota", {}).duplicate(true)
	for key: String in RUNTIME_FLAGS:
		flags.erase(key)
	return {"epoch": epoch, "flags": flags, "root": "", "mode": "ordinary", "selected": {}, "emitted": {}, "branch": {}, "subcalls": []}


func begin_flow_route(entry_id: String, state: Dictionary, epoch: String) -> Dictionary:
	var route := FlowSourceEntry.ota_route(entry_id)
	if epoch.is_empty() or route.is_empty() or not FlowSourceEntry.allowed(entry_id, state.get("profile", {})):
		return host.blocked("后日谈缺少当次已获准的原篇章入口。")
	var local := _initial_local(state, epoch)
	var parent := "main" if route.menu == "main" else "title"
	local["flow_entry"] = {"id": entry_id, "epoch": epoch, "phase": parent}
	return host.go(host.story_ref("OTA", parent), host.with_side_state(state, "OTA", local))


func begin_work(row: Dictionary, state: Dictionary, epoch: String) -> Dictionary:
	var local := _initial_local(state, epoch)
	if row.get("trial_choice") == true:
		var source: Dictionary = host.store.load_scene("OTA", Route13Choice.SCENE)
		var lead: Dictionary = host.store.step_at(source, "line-64").get("ota_page", {})
		var prompt: Dictionary = host.store.step_at(source, Route13Choice.step_id(Route13Choice.SCENE, 9384))
		var prompt_ref: Dictionary = host.story_ref("OTA", Route13Choice.SCENE, prompt.get("id", ""))
		if int(lead.get("wait_pc", -1)) != 9372 or int(lead.get("next_pc", -1)) != 9384 \
				or Route13Choice.source_position(prompt_ref, prompt) != 9384:
			return host.blocked("后日谈选项试验入口缺少同版前一正文和原提示。")
		local["root"] = "13_1a"
		return host.go(host.story_ref("OTA", Route13Choice.SCENE, "line-64"), _state(state, local))
	if row.get("trial_continuous") == true:
		local["root"] = "11_1b"
		return host.go(host.story_ref("OTA", "11_1b", "line-272"), host.with_side_state(state, "OTA", local))
	if row.get("trial") == true:
		return _start_story({"scene": "11_1a", "original_offset": 96}, state, local)
	return host.go(host.node_ref(row["node_id"]), host.with_side_state(state, "OTA", local))


func enter(ref: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var local := _local(state)
	if local.get("epoch") != epoch:
		return host.blocked("后日谈缺少同世代作品入口")
	var gallery_frame: Dictionary = local.get(Gallery.STATE_KEY, {})
	if gallery_frame.get("phase") == "playing" and gallery_frame.get("scene") == ref.get("scene") \
			and not gallery_frame.has("entry_visit"):
		var doc: Dictionary = host.store.load_scene("OTA", ref.scene)
		var step: Dictionary = host.store.step_at(doc, ref.get("step", ""))
		var bound := Gallery.bind_entry(ref, step, local, epoch, visit)
		if bound.is_empty():
			return host.blocked("后日谈鉴赏未从原指定场位置进入。")
		return {"kind": "continue", "state": _state(state, bound)}
	if not local.get("subcalls", []).is_empty():
		var frame: Dictionary = local["subcalls"].back()
		if frame.get("callee") == ref["scene"] and not frame.has("callee_visit"):
			local = local.duplicate(true)
			local["subcalls"][-1]["callee_visit"] = visit
			return {"kind": "continue", "state": _state(state, local)}
	return host.unhandled()


func before_step(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var local := _local(state)
	if Gallery.matches_menu(ref, step) and Compiled.active():
		var items := Gallery.choices(ref, step, local, epoch)
		if items.is_empty():
			return host.blocked("后日谈鉴赏缺少原父菜单。")
		return {"kind": "choice", "options": items, "state": _state(state, local)}
	if route13_choice.source_action(ref, step):
		if local.get("epoch") != epoch or route13_choice.prepare(ref, step, local, visit, _read_label).is_empty():
			return host.blocked("后日谈选项的原提示、准备或标记次序不符。")
		var doc: Dictionary = host.store.load_scene("OTA", Route13Choice.SCENE)
		var updated := _state(state, local)
		var site := Route13Choice.source_position(ref, step)
		if site in [9430, 9528]:
			updated = _read_slot(updated, Route13Choice.SCENE, local["route13_choice"]["read_slot"])
		return host.go(host.store.next_reference(doc, step["id"]), updated)
	if Compiled.owns(ref):
		return host.unhandled()
	var scene := String(ref["scene"])
	var step_id := String(ref["step"])
	var selected: Dictionary = local.get("selected", {})
	var branch: Dictionary = local.get("branch", {}).get(scene, {})
	if not branch.is_empty() and branch.get("cutoff") == step_id and branch.get("destination") != step_id:
		var target: Dictionary = branch["target"]
		local["branch"].erase(scene)
		return _native_jump(target, _state(state, local))
	var call: Dictionary = _matching_call(scene, step_id)
	if not call.is_empty():
		var marker := scene + ":" + str(call["offset"])
		if not local.get("emitted", {}).has(marker):
			var native_target: Dictionary = call["target"]
			local["emitted"][marker] = true
			local["subcalls"].append({"epoch": epoch, "caller_visit": visit, "callee": native_target["scene"], "resume": call["resume"]})
			return _native_jump(native_target, _state(state, local))
	if FLAGS_AT_SITE.has(scene):
		var item: Array = FLAGS_AT_SITE[scene]
		if _position(scene, item[0]) == step_id and _flag(local, item[1]) == 0:
			local["flags"][item[1]] = 1
			return {"kind": "continue", "state": _state(state, local)}
	if menus.has(scene) and not selected.has(scene):
		var menu: Dictionary = menus[scene]
		if _position(scene, menu["prepare_offset"]) == step_id:
			return _native_choice(scene, menu)
	return host.unhandled()


func owns_common_menu(ref: Dictionary, step: Dictionary) -> bool:
	return CommonMenu.owns(ref, step)


func owns_native_service(ref: Dictionary, step: Dictionary) -> bool:
	return ref.get("scene") in [OpeningService.OPENING_PARENT, "24_5b", "24_5c", "sr"] and Compiled.owns(ref) \
		and OpeningService.recognizes(ref, step)


func owns_notice_service(ref: Dictionary, step: Dictionary) -> bool:
	return Compiled.owns(ref) and NoticeService.recognizes(ref, step)


func owns_gallery_message(ref: Dictionary, step: Dictionary) -> bool:
	return Compiled.owns(ref) and GalleryMessage.recognizes(ref, step)


func owns_shared_voice_exit(ref: Dictionary, step: Dictionary) -> bool:
	return Compiled.admits(ref, step) and not SharedVoice.cursor(ref, step).is_empty()


func resolve(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var local := _local(state)
	if local.get("epoch") != epoch:
		return host.blocked("后日谈原控制拒绝过期访次")
	if owns_native_service(ref, step):
		var decision := OpeningService.plan(ref, step, _opening_context(local, visit))
		return _native_service_result(ref, step, state, local, epoch, visit, decision)
	if owns_notice_service(ref, step):
		var decision := NoticeService.plan(ref, step, _opening_context(local, visit))
		return _native_service_result(ref, step, state, local, epoch, visit, decision)
	if owns_gallery_message(ref, step):
		var decision := GalleryMessage.plan(ref, step, local, epoch, visit)
		if decision.get("kind") != "wait":
			return host.blocked(decision.get("reason", "后日谈鉴赏窗口来源不符。"))
		return {"kind": "action", "operation_id": decision.operation_id, "action": decision.action,
			"state": _state(state, local)}
	if owns_shared_voice_exit(ref, step):
		if SharedVoice.cursor(ref, step) != ref.get("native_cursor"):
			return host.blocked("后日谈停声原游标不符。")
		var doc: Dictionary = host.store.load_scene("OTA", ref.scene)
		var target: Dictionary = host.store.next_reference(doc, step.id)
		var successor: Dictionary = host.store.step_at(doc, target.get("step", ""))
		if target.get("source") != "OTA" or target.get("scene") != ref.scene or not SharedVoice.bind(ref, step, successor):
			return host.blocked("后日谈停声式及原词法后继不符。")
		if ref.scene == "54_1" and not Gallery.active_replay(ref, local, epoch, visit) \
				and (local.get("root") != "54_1" or _flag(local, "282") != 1 or _flag(local, "255") != 1):
			return host.blocked("后日谈隐藏篇停声缺少原附加篇父入口。")
		var action := SharedVoice.request(ref, step, epoch, visit)
		local[SharedVoice.PENDING] = {"operation_id": action.operation_id, "site": action.args.site, "visit_id": visit}
		return {"kind": "action", "action": action, "operation_id": action.operation_id, "state": _state(state, local)}
	if CommonMenu.owns(ref, step):
		var menu := CommonMenu.phase(host.store, ref, step, local, epoch, visit, _read_label)
		if menu.get("kind") == "blocked":
			return host.blocked("OTA %s/%s：%s" % [ref.scene, ref.step, menu["error"]])
		var updated := _state(state, menu["local"])
		if menu.has("read_slot"):
			updated = _read_slot(updated, ref["scene"], menu["read_slot"])
		if menu.get("kind") == "continue" and VoicedChoice.menu_bound(ref, step):
			var prompt: String = menu.local.get("native_graph_choice", {}).get("prompt", "")
			var doc: Dictionary = host.store.load_scene("OTA", ref.scene)
			var request := VoicedChoice.prompt_action(ref, step, prompt, doc)
			if request.is_empty():
				return host.blocked("后日谈有声选择未绑定到原提示。")
			var binding: Dictionary = VoicedChoice.SOURCE.get(ref.scene, {})
			var group := "OTA:%s@ota:%s:%d" % [ref.scene, ref.scene, int(binding.get("wait", -1))]
			var copy := Manuscript.menu(group)
			if copy.get("prompt", "").is_empty() or copy.get("prompt_speaker", "").is_empty() \
					or binding.get("asset_key") != "ota:voice.lpk:" + str(copy.get("prompt_voice_hint", "")).to_lower() + ".ogg":
				return host.blocked("后日谈选择提示的译文、名框或原声不符。")
			request.args.prompt = copy.prompt
			request.args["prompt_speaker"] = copy.prompt_speaker
			return {"kind": "action", "action": request, "operation_id": _voiced_prompt_id(ref, epoch, visit),
				"state": updated}
		menu["state"] = updated
		return menu
	match step.get("resolver", ""):
		"ota.route13.choice_wait_pending":
			var selection := route13_choice.prepare(ref, step, local, visit, _read_label)
			if selection.is_empty():
				return host.blocked("后日谈选项等待缺少已确认的原准备和标记。")
			selection["state"] = _state(state, local)
			return selection
		"ota.route13.native_site_pending":
			if ref.get("scene") == Route13Choice.SCENE and step.get("id") in ["ota:13_3c0:9558", "ota:13_3c0:9668"]:
				var target := route13_choice.dispatch(ref, step, local, visit, _passes)
				return host.go(target, _state(state, local))
		"ota.open_entry":
			return _open_entry(ref, step, state, local)
		"ota.control_at", "ota.return_at":
			return _resolve_story(ref, step, state, local, epoch, visit)
		"ota.chapter_state_at":
			if route13_choice.apply_title(ref, step, local, visit):
				return {"kind": "continue", "state": _state(state, local)}
			return _chapter_state_at(ref, step, state, local, epoch, visit)
		"ota.chapter_exit_at":
			if not Compiled.owns(ref) or ref.get("scene") in ["11_1a", "11_1b", "11_2a"]:
				return _chapter_exit_at(ref, step, state)
	if Compiled.owns(ref) and step.get("origin", {}).get("site") is Dictionary:
		var update := StateOps.apply(ref, step, local, epoch, visit) if Compiled.admits(ref, step) else {}
		if not update.is_empty():
			return _compiled_control(ref, step, state, update)
		var plan := ControlOps.apply(ref, step, local, epoch, visit)
		if not plan.is_empty():
			return _compiled_control(ref, step, state, plan)
	return host.unhandled()


func _compiled_control(ref: Dictionary, step: Dictionary, state: Dictionary, plan: Dictionary) -> Dictionary:
	if plan.kind == "blocked":
		return host.blocked("OTA %s/%s：%s" % [ref.scene, ref.step, plan.get("error", "未核原位控制")])
	var local: Dictionary = plan.local
	match plan.kind:
		"continue":
			return {"kind": "continue", "state": _state(state, local)}
		"jump":
			var target: Dictionary = plan.target
			if step.get("kind") == "jump":
				var doc: Dictionary = host.store.load_scene("OTA", ref.scene)
				var edge: Dictionary = host.store.next_reference(doc, step.id)
				if edge.get("source") != target.source or edge.get("scene") != target.scene or edge.get("step") != target.step \
						or edge.get("original_offset") != plan.native.original_offset:
					return host.blocked("OTA 原终端与已装场边不符。")
			var actual: Dictionary = host.story_ref("OTA", target.scene, target.step)
			if actual.is_empty():
				return host.blocked("OTA 原目的地没有可读取的场、步定位。")
			if plan.has("resume_record_sha256") and not Subcall.matches(host.store, target, plan.native, plan.resume_record_sha256):
				return host.blocked("OTA 子场原返回与先前保存的父记录不符。")
			var result: Dictionary = host.go(target, _state(state, local))
			result["ota_native_target"] = {"source": "OTA", "scene": target.scene,
				"coordinate": "TOB_FILE", "site": int(plan.native.original_offset)}
			if plan.get("verified_source_return", false):
				result["verified_source_return"] = true
				result["observed_frame"] = plan.observed_frame
			return result
		"verified_return":
			if plan.return_mode.get("into") == "H793 -> MAIN@1904":
				return _gallery_return(ref, step, state, local, plan.observed_frame.epoch,
					plan.observed_frame.visit_id, plan.observed_frame.site)
			if plan.return_mode.get("into") != "H793 -> MAIN@3492" or local.get("root_role", "ordinary") != "ordinary":
				return host.blocked("OTA 此原父入口还没有绑定可用菜单。")
			local = local.duplicate(true)
			return _finish_story_parent(ref, state, local, plan.observed_frame.epoch,
				plan.observed_frame.visit_id, int(plan.observed_frame.site))
	return host.blocked("OTA 未核控制结果。")


func _chapter_state_at(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var scene: String = ref.get("scene", "")
	var site: Dictionary = step.get("origin", {}).get("site", {})
	var pc: int = int(site.get("offset", -1))
	var args: Dictionary = step.get("args", {})
	var entries := {"11_1a": 96, "11_1b": 1104, "11_2a":420, "11_2b":600}
	var writes := {"11_1a": [1441, 207], "11_1b": [32129, 32]}
	if ref.get("step") != step.get("id") or site.get("coordinate") != "TOB_FILE" \
			or (not entries.has(scene) and not Compiled.admits(ref, step)) or step.get("id") != "ota:%s:%d" % [scene, pc]:
		return host.blocked("后日谈原状态的调用点不符。")
	match int(site.get("opcode", -1)):
		18:
			var title: Array = args.get("parameters", [])
			if (not Compiled.admits(ref, step) and pc != entries.get(scene)) or title.size() != 1 or not title[0].get("decoded") is String:
				return host.blocked("后日谈场名登记缺少原位。")
			local["source_scene"] = scene
			local["source_scene_title"] = title[0].decoded
		4:
			if Compiled.admits(ref, step):
				var update := StateOps.apply(ref, step, local, epoch, visit)
				if update.is_empty():
					return host.blocked("OTA %s@%d 的原旗标写入未通过认证。" % [scene, pc])
				return _compiled_control(ref, step, state, update)
			var source_write: Dictionary = args.get("performance", {}).get("state_write", {})
			var destination: Dictionary = source_write.get("destination", {})
			var expected: Array = writes.get(scene, [])
			if expected.is_empty() or pc != expected[0] or destination.get("bank") != "G0" \
					or int(destination.get("index", -1)) != expected[1] \
					or int(source_write.get("value", {}).get("u32", -1)) != 1:
				return host.blocked("后日谈原紧凑式的目标与数值不符。")
			local["flags"][str(expected[1])] = 1
		_:
			return host.blocked("后日谈未授权的原状态指令。")
	return {"kind": "continue", "state": _state(state, local)}


func _chapter_exit_at(ref: Dictionary, step: Dictionary, state: Dictionary) -> Dictionary:
	var scene: String = ref.get("scene", "")
	var expected: Array = {"11_1a": [3385, "11_1b", 1104], "11_1b": [37603, "11_2a", 420], "11_2a":[13150, "11_2b", 600]}.get(scene, [])
	var target: Dictionary = step.get("ota_original_exit", {})
	if expected.is_empty() or ref.get("step") != "ota-control-" + scene \
			or target.get("offset") != expected[0] or target.get("scene") != expected[1] \
			or target.get("original_offset") != expected[2]:
		return host.blocked("后日谈原后继场与进入点不符。")
	return _native_jump(target, state)


func choose(ref: Dictionary, step: Dictionary, id: String, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var local := _local(state)
	if local.get("epoch") != epoch:
		return host.blocked("后日谈选择来自过期访次")
	var scene := String(ref["scene"])
	if Gallery.matches_menu(ref, step) and Compiled.active():
		var selection := Gallery.choose(ref, step, local, epoch, id)
		if selection.get("kind") == "title":
			return host.go(host.story_ref("OTA", "title"), _state(state, selection.local))
		if selection.get("kind") == "replay":
			return _native_jump(selection.target, _state(state, selection.local))
		return host.blocked("后日谈鉴赏选项未解锁。")
	if CommonMenu.owns(ref, step):
		var menu := CommonMenu.confirm(host.store, ref, step, local, epoch, visit, id)
		if menu.get("kind") != "jump":
			return host.blocked("OTA %s/%s：%s" % [ref.scene, ref.step, menu.get("error", "选项尚未到原等待")])
		return host.go(menu["target"], _state(state, menu["local"]))
	if step.get("resolver") == "ota.route13.choice_wait_pending":
		var target := route13_choice.accept(ref, step, id, local, visit)
		if target.is_empty():
			return host.blocked("后日谈选项没有来自当前原位等待的有效输入。")
		return host.go(target, _state(state, local))
	if step.get("resolver") == "ota.open_entry":
		if id == Gallery.TITLE_OPTION and Compiled.active():
			var selection := Gallery.open_title(ref, step, local, epoch)
			if selection.is_empty():
				return host.blocked("后日谈鉴赏原标题入口不符。")
			return host.go(host.story_ref("OTA", "gallery", "blocked-exit"), _state(state, selection.local))
		if id == "extra" and scene == "title":
			EntryState.open_extra(local["flags"])
			return host.go(host.story_ref("OTA", "extra"), _state(state, local))
		if id == "title" and scene == "extra":
			EntryState.close_extra(local["flags"])
			return host.go(host.story_ref("OTA", "title"), _state(state, local))
		for entry: Dictionary in step["args"]["entries"]:
			if id != _entry_id(entry) or not _entry_enabled(entry, local):
				continue
			return _choose_entry(scene, entry, state, local)
		return host.blocked("后日谈标题选项未解锁")
	if not menus.has(scene) or local["selected"].has(scene):
		return host.unhandled()
	var menu: Dictionary = menus[scene]
	if ref["step"] != _position(scene, menu["prepare_offset"]):
		return host.blocked("后日谈确认行已离开原选单位置")
	for row: Dictionary in menu["options"]:
		if row["id"] != id:
			continue
		var write: Dictionary = row["write"]
		if write["bank"] != "G0" or write["index"] != 285 or write["element"] != 0:
			return host.blocked("后日谈原选单写入结构无法核对")
		local["flags"]["285"] = int(write["value"])
		local["selected"][scene] = int(row["row"])
		var target: Dictionary = row["target"]
		if target.get("scene") == scene:
			if int(target.get("original_offset", -1)) in SCORE_SITES.get(scene, []):
				local["flags"]["286"] = _flag(local, "286") + 1
			_select_local_branch(scene, target, local)
		var next := _state(state, local)
		for native_slot: int in READ_MENU_SLOTS.get(scene, []):
			next = _read_slot(next, scene, native_slot)
		return _native_jump(target, next)
	return host.blocked("后日谈原选项行无效")


func finish(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String, receipt: Dictionary) -> Dictionary:
	var local := _local(state)
	if CommonMenu.owns(ref, step) and VoicedChoice.menu_bound(ref, step):
		var menu: Dictionary = local.get("native_graph_choice", {})
		if local.get("epoch") != epoch or menu.get("phase") != 3 \
				or receipt.get("operation_id") != _voiced_prompt_id(ref, epoch, visit) \
				or receipt.get("epoch") != epoch or receipt.get("visit_id") != visit \
				or receipt.get("site") != step.origin.site.offset or receipt.get("prompt_completed") != true:
			return host.blocked("后日谈有声选择提示尚未从本次原位置完成。")
		return {"kind": "continue", "state": _state(state, local)}
	if owns_native_service(ref, step):
		if local.get("epoch") != epoch:
			return host.blocked("后日谈片头服务世代不匹配。")
		var decision := OpeningService.finish(ref, step, _opening_context(local, visit), receipt)
		return _native_service_result(ref, step, state, local, epoch, visit, decision)
	if owns_notice_service(ref, step):
		if local.get("epoch") != epoch:
			return host.blocked("后日谈解锁通知世代不匹配。")
		var decision := NoticeService.finish(ref, step, _opening_context(local, visit), receipt)
		return _native_service_result(ref, step, state, local, epoch, visit, decision)
	if owns_gallery_message(ref, step):
		var decision := GalleryMessage.complete(ref, step, local, epoch, visit, receipt)
		return _native_service_result(ref, step, state, local, epoch, visit, decision)
	if owns_shared_voice_exit(ref, step):
		if local.get("epoch") != epoch or not SharedVoice.completed(ref, local.get(SharedVoice.PENDING, {}), receipt, epoch, visit):
			return host.blocked("后日谈停声回执与原位置或槽状态不符。")
		local.erase(SharedVoice.PENDING)
		if ref.scene == "54_1":
			local.flags["253"] = 1
			local[EPILOGUE_STOP_VISIT] = visit
		return {"kind": "continue", "state": _state(state, local)}
	if not host.receipt_matches(receipt, epoch, visit) or local.get("epoch") != epoch or not local.has("service"):
		return host.blocked("后日谈旧服务回执无法恢复原父")
	var service: Dictionary = local["service"]
	if service.get("visit_id") != visit:
		return host.blocked("后日谈服务回执来自不同场次")
	var skipped: bool = receipt.get("cancel_input") == "player_skip"
	if skipped and not host.player_skip_released(receipt):
		return host.blocked("后日谈跳过后仍在等待视听和输入退役")
	local.erase("service")
	match service["kind"]:
		"opening":
			if receipt.get("asset_key") != OP or int(receipt.get("use_id", -1)) != OP_USE or receipt.get("released") != true or receipt.get("status") not in ["natural", "ended", "allowed_cancel", "cancelled", "native_open_error"]:
				return host.blocked("后日谈片头未完成原等待")
			if receipt.get("status") == "native_open_error" and receipt.get("did_attempt_open") != true:
				return host.blocked("后日谈片头未完成原等待")
			if not skipped:
				local["flags"]["movie_v25"] = 1
			return _root_return(ref, step, state, local, epoch, visit, 31611)
		"credits":
			if receipt.get("status") not in ["natural", "ended", "complete", "cancelled", "allowed_cancel"] or receipt.get("released") != true:
				return host.blocked("后日谈职员表未从原服务退役")
			if not skipped:
				local["flags"]["26"] = 1
			return _root_return(ref, step, state, local, epoch, visit, 10698)
	return host.unhandled()


func _voiced_prompt_id(ref: Dictionary, epoch: String, visit: String) -> String:
	return "OTA/%s/%s/%s/op13-prompt" % [epoch, visit, ref.step]


func _opening_context(local: Dictionary, visit: String) -> Dictionary:
	# The installed product enables the approved film and the default original movie setting.
	return local.merged({"visit_id": visit, "app_playback_enabled": true, "config_movie_enabled": true})


func _native_service_result(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary,
		epoch: String, visit: String, decision: Dictionary) -> Dictionary:
	var kind: String = decision.get("kind", "")
	var observed: Dictionary = decision.get("observed", {})
	if kind == "blocked" or observed.is_empty() or observed != ref.get("native_cursor"):
		return host.blocked("OTA %s/%s：%s" % [ref.scene, ref.step, decision.get("reason", "服务原游标不符")])
	if kind == "wait":
		local.flags.merge(decision.get("write_flags", {}), true)
		local["pending_service"] = decision.pending
		return {"kind": "action", "operation_id": decision.operation_id,
			"action": decision.action, "state": _state(state, local)}
	local.erase("pending_service")
	if kind == "next":
		var exact_id := "ota:%s:%d" % [ref.scene, decision.next_site]
		var accepted_steps: Array = decision.get("next_steps", [exact_id])
		var doc: Dictionary = host.store.load_scene("OTA", ref.scene)
		var successor: Dictionary = host.store.next_reference(doc, step.id)
		if step.get("kind") == "dispatch":
			for id: String in accepted_steps:
				successor = host.store.accept_host_target(doc, step.id, {"source": "OTA", "scene": ref.scene, "step": id})
				if not successor.is_empty():
					break
		if successor.get("source") != "OTA" or successor.get("scene") != ref.scene or successor.get("step") not in accepted_steps:
			return host.blocked("后日谈服务的原续步与场表不符。")
		local.flags.merge(decision.get("write_flags", {}), true)
		if step.get("kind") == "action":
			return {"kind": "continue", "state": _state(state, local)}
		return host.go(successor, _state(state, local))
	if kind == "parent_return" and decision.owner == "MAIN" and decision.parent_site == 3492 and decision.status == 0:
		return _finish_story_parent(ref, state, local, epoch, visit, int(observed.site))
	if kind == "parent_return" and decision.owner == "MAIN" and decision.parent_site == 1904 and decision.status == 0:
		return _gallery_return(ref, step, state, local, epoch, visit, observed.site)
	return host.blocked("后日谈服务的原父入口尚未绑定。")


func _open_entry(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary) -> Dictionary:
	if local.has("flow_entry"):
		return _flow_entry_menu(ref, step, state, local)
	match ref["scene"]:
		"main":
			if _flag(local, "249") == 0:
				EntryState.cold_open(local["flags"])
				return _start_story(step["args"]["entries"][0]["target"], state, local)
			return host.go(host.story_ref("OTA", "title"), _state(state, local))
		"title":
			if _flag(local, "3") == 0:
				local["flags"]["3"] = _flag(local, "0") & _flag(local, "1") & _flag(local, "2")
		"extra":
			for entry: Dictionary in step["args"]["entries"]:
				if entry["kind"] == "additional_epilogue" and _entry_enabled(entry, local):
					EntryState.enter_extra_story(local["flags"], true)
					return _start_story(entry["target"], state, local)
	var options: Array[Dictionary] = []
	for entry: Dictionary in step["args"]["entries"]:
		if entry["kind"] == "additional_epilogue":
			continue
		var scene := String(entry["target"]["scene"])
		var label := String(STORY_LABELS.get(scene, "附加篇 %s" % scene))
		options.append({"id": _entry_id(entry), "text": label, "enabled": _entry_enabled(entry, local)})
	options.append({"id": "extra" if ref["scene"] == "title" else "title", "text": "附加篇" if ref["scene"] == "title" else "返回后日谈标题", "enabled": true})
	if Compiled.active() and Gallery.matches_title(ref, step):
		options.append({"id": Gallery.TITLE_OPTION, "text": "鉴赏", "enabled": true})
	return {"kind": "choice", "options": options, "state": _state(state, local)}


func after_line(ref: Dictionary, step: Dictionary, state: Dictionary) -> Dictionary:
	var scene := String(ref.get("scene", ""))
	var raw: Variant = step.get("ota_page", {}).get("message", step.get("line_ref", {}).get("index"))
	if not (raw is int or raw is float) or int(raw) < 0 or not String(step.get("id", "")).begins_with("line-"):
		return host.unhandled()
	var next := _read_slot(state, scene, int(raw))
	return {"kind": "continue", "state": next, "ota_read_added": not is_same(next, state)}


func _read_slot(state: Dictionary, scene: String, index: int) -> Dictionary:
	var profile: Dictionary = state.get("profile", {})
	var reads: Dictionary = profile.get("side_ota_read_slots", {})
	var bits := String(reads.get(scene, ""))
	var nibble := index >> 2
	var bit := 1 << (index & 3)
	var value := HEX_BITS.find(bits.substr(nibble, 1)) if nibble < bits.length() else 0
	if value < 0 or (value & bit) != 0:
		return state
	if nibble >= bits.length():
		bits += "0".repeat(nibble + 1 - bits.length())
	# Only this branch of the host's private state changes. The Session
	# still makes a detached copy of the whole plan when it adopts it.
	var updated := state.duplicate()
	var next_profile := profile.duplicate()
	var next_read := reads.duplicate()
	updated["profile"] = next_profile
	next_profile["side_ota_read_slots"] = next_read
	next_read[scene] = bits.left(nibble) + HEX_BITS.substr(value | bit, 1) + bits.substr(nibble + 1)
	next_profile["side_ota_read_count"] = int(profile.get("side_ota_read_count", 0)) + 1
	return updated


func _entry_id(entry: Dictionary) -> String:
	return "ota:" + String(entry["target"]["scene"])


func _entry_enabled(entry: Dictionary, local: Dictionary) -> bool:
	match entry["kind"]:
		"main_story":
			return entry["selector"]["menu_action"] != 3 or _flag(local, "3") != 0
		"additional_story":
			return _flag(local, str(int(entry["menu_gate"]["g0"]))) != 0
		"additional_epilogue":
			return (_flag(local, "24") & 1) != 0 and _flag(local, "253") == 0
	return false


func _choose_entry(menu: String, entry: Dictionary, state: Dictionary, local: Dictionary) -> Dictionary:
	if menu == "title":
		EntryState.enter_title_story(local["flags"], entry["target"]["scene"])
	else:
		EntryState.enter_extra_story(local["flags"], false)
	return _start_story(entry["target"], state, local)


func _flow_entry_menu(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary) -> Dictionary:
	var entry: Dictionary = local["flow_entry"]
	var route := FlowSourceEntry.ota_route(entry.get("id", ""))
	if (route.is_empty() or entry.get("epoch") != local.get("epoch")
			or not local.get("root", "").is_empty() or not local.get("subcalls", []).is_empty()):
		return host.blocked("后日谈篇章与当次原父入口不符。")
	var phase: String = entry.get("phase", "")
	var menu := phase
	if phase == "returned":
		menu = "extra" if entry.id == FlowSourceEntry.Additional.EPILOGUE else "title"
	if not FlowSourceEntry.verified_menu(ref, step, menu):
		return host.blocked("后日谈的原开幕、标题或附加篇分派无法核对。")
	if phase == "returned" and entry.get("parent_return") == "H793 -> MAIN@3492":
		return {"kind": "end", "flow_ota_return": entry.id, "flow_ota_parent_return": entry.parent_return,
			"flow_ota_return_site": entry.return_site}
	if menu == "title":
		if _flag(local, "3") == 0:
			local.flags["3"] = _flag(local, "0") & _flag(local, "1") & _flag(local, "2")
		if route.menu == "extra":
			EntryState.open_extra(local.flags)
			entry["phase"] = "extra"
			return host.go(host.story_ref("OTA", "extra"), _state(state, local))
	if route.menu != menu:
		return host.blocked("后日谈原菜单不拥有所选篇章。")
	var selected := FlowSourceEntry.selection(entry.id, step)
	if selected.is_empty():
		return host.blocked("后日谈原选中行、条件及场入口不吻合。")
	var added := FlowSourceEntry.Additional.route(entry.id)
	if not added.is_empty() and not FlowSourceEntry.Additional.passes(entry.id, local.flags):
		return host.blocked("后日谈未达到该原篇章的开放条件。")
	if menu == "main":
		EntryState.cold_open(local.flags)
		entry["phase"] = "playing"
		return _start_story(selected.target, state, local)
	# The original EXTRA checks its one-time story before releasing its list.
	if menu == "extra" and FlowSourceEntry.Additional.passes(FlowSourceEntry.Additional.EPILOGUE, local.flags):
		var hidden := FlowSourceEntry.selection(FlowSourceEntry.Additional.EPILOGUE, step)
		if hidden.is_empty():
			return host.blocked("后日谈终幕原附加篇父入口无法核对。")
		EntryState.enter_extra_story(local.flags, true)
		entry["phase"] = "epilogue"
		return _start_story(hidden.target, state, local)
	entry["phase"] = "playing"
	return _choose_entry(menu, selected, state, local)


func _release_flow_parent(local: Dictionary, site: int) -> bool:
	if local.has("flow_entry"):
		var entry: Dictionary = local["flow_entry"]
		var route := FlowSourceEntry.ota_route(entry.get("id", ""))
		if route.is_empty() or entry.get("epoch") != local.get("epoch") or not local.get("subcalls", []).is_empty():
			return false
		if entry.get("phase") == "epilogue":
			if local.get("root") != "54_1" or site != 6145 or _flag(local, "253") != 1 or _flag(local, "255") != 1:
				return false
			if entry.id != FlowSourceEntry.Additional.EPILOGUE:
				entry["phase"] = "extra"
				local["root"] = ""
				return true
		elif entry.get("phase") != "playing" or route.get("scene") != local.get("root"):
			return false
		if entry.id == FlowSourceEntry.Additional.OPENING and (site != 31611 or _flag(local, "249") != 1
				or _flag(local, "255") != -1 or _flag(local, "267") != 0):
			return false
		entry["phase"] = "returned"
		entry["parent_return"] = "H793 -> MAIN@3492"
		entry["return_site"] = site
	local["root"] = ""
	return true


func _start_story(target: Dictionary, state: Dictionary, local: Dictionary) -> Dictionary:
	local["root"] = target["scene"]
	local.erase("story_completion_root")
	local.erase("native_graph_choice")
	local.erase("pending_service")
	local.erase(SharedVoice.PENDING)
	local["selected"] = {}
	local["branch"] = {}
	local["emitted"] = {}
	local["subcalls"] = []
	for key: String in RESET_STORY_FLAGS:
		local["flags"][key] = 0
	return _native_jump(target, _state(state, local))


func _resolve_story(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var scene := String(ref["scene"])
	var args: Dictionary = step["args"]
	var sites: Array = args["sites"]
	if scene == "54_1" and Compiled.owns(ref):
		if local.get(EPILOGUE_STOP_VISIT) != visit or _flag(local, "253") != 1 or _flag(local, "282") != 1:
			return host.blocked("后日谈终幕篇缺少本次原停声回执。")
		if local.get("mode") == "gallery":
			if not Gallery.active_replay(ref, local, epoch, visit):
				return host.blocked("后日谈终幕篇与本次鉴赏父入口不符。")
		elif local.get("mode") != "ordinary" or local.get("root") != scene or _flag(local, "255") != 1:
			return host.blocked("后日谈终幕篇与本次附加篇父入口不符。")
		local.erase(EPILOGUE_STOP_VISIT)
	else:
		_apply_ending_writes(local, args.get("tracked_ending_effects", []))
	for index: int in END_SITE_FLAGS.get(scene, []):
		local["flags"][str(index)] = 1
	if scene in ["41_5", "42_5"] and (_flag(local, "5") & _flag(local, "6")) != 0:
		local["flags"]["10"] = 1
	if scene == "50_1" and _flag(local, "267") == 0:
		local["service"] = {"kind": "opening", "visit_id": visit}
		var seen := _flag(local, "movie_v25") != 0
		var media: Dictionary = host.film_media("ota.op", ref, OP, OP_USE)
		return host.action("video", "movie.start", {"source": "OTA", "asset_key": OP, "use_id": OP_USE,
			"native_dispatched": true, "seen": seen, "allow_first_escape": true, "allow_player_skip": true, "completion_site": 31611,
			"skip_inputs": ["escape", "confirm", "start_edge", "auto", "skip"] if seen else ["escape"]},
			_state(state, local), media)
	if scene == "24_5b" and _flag(local, "26") == 0:
		local["service"] = {"kind": "credits", "visit_id": visit}
		return host.action("service", "control.service", {"source": "OTA", "service": "ota-story-credits", "resource": "SYS/SR.DAT", "allow_first_escape": true, "allow_player_skip": true}, _state(state, local))
	if scene.begins_with("sc_") and not local["subcalls"].is_empty():
		var frame: Dictionary = local["subcalls"].back()
		if frame.get("epoch") != epoch or frame.get("callee") != scene or frame.get("callee_visit") != visit:
			return host.blocked("后日谈子场退场与原父调用帧不符")
		local["subcalls"].pop_back()
		var plan: Dictionary = _native_jump(frame["resume"], _state(state, local))
		if plan.get("kind") == "jump":
			_verify_return(plan, epoch, visit, int(sites.back()["offset"]))
		return plan
	if menus.has(scene) and not local["selected"].has(scene):
		return _native_choice(scene, menus[scene])
	for site: Dictionary in sites:
		var kind := String(site["kind"])
		if kind == "call":
			continue
		if kind == "return":
			if LOCAL_BRANCHES.has(scene) and _flag(local, "267") == 0:
				continue
			return _root_return(ref, step, state, local, epoch, visit, int(site["offset"]))
		if site.get("rule") != "named_jump" or site.get("target", {}).get("scene") == scene:
			continue
		if kind == "branch" and not _passes(site, local):
			continue
		return _native_jump(site["target"], _state(state, local))
	return host.blocked("后日谈原位控制缺少可验证的后继")


func _root_return(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary, epoch: String, visit: String, pc: int) -> Dictionary:
	if local.get("mode") == "gallery":
		return _gallery_return(ref, step, state, local, epoch, visit, pc)
	var parent := ""
	for site: Dictionary in step["args"]["sites"]:
		if site["offset"] != pc:
			continue
		for mode: Dictionary in site.get("return_modes", []):
			if mode.get("role") == "ordinary" and mode.get("root") == local.get("root"):
				parent = String(mode["into"])
	if parent != "H793 -> MAIN@3492" or not local.get("subcalls", []).is_empty():
		return host.blocked("后日谈原结尾缺少当前作品父栈")
	return _finish_story_parent(ref, state, local, epoch, visit, pc)


func _finish_story_parent(ref: Dictionary, state: Dictionary, local: Dictionary, epoch: String, visit: String, pc: int) -> Dictionary:
	var parent_menu := "extra" if ref.get("scene") == "54_1" else "title"
	var finished_root: String = local.get("root", "")
	if not _release_flow_parent(local, pc):
		return host.blocked("后日谈原父退场与当次篇章不符。")
	if not local.has("flow_entry"):
		local["story_completion_root"] = finished_root
	if parent_menu == "extra":
		local["flags"]["282"] = 0
		if local.get("flow_entry", {}).get("phase") == "extra":
			EntryState.open_extra(local.flags)
	var plan: Dictionary = host.go(host.story_ref("OTA", parent_menu), _complete_story(state, local))
	_verify_return(plan, epoch, visit, pc)
	return plan


func _gallery_return(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary, epoch: String, visit: String, pc: int) -> Dictionary:
	var returned := Gallery.returned(ref, step, local, epoch, visit, 0, pc)
	if returned.is_empty():
		return host.blocked("后日谈鉴赏原父和本次回顾不符。")
	var plan: Dictionary = host.go(host.story_ref("OTA", "gallery", "blocked-exit"), _state(state, returned.local))
	_verify_return(plan, epoch, visit, pc)
	return plan


func _complete_story(state: Dictionary, local: Dictionary) -> Dictionary:
	ReadCompletion.update(local["flags"], state.get("profile", {}))
	return _state(state, local)


func _verify_return(plan: Dictionary, epoch: String, visit: String, pc: int) -> void:
	plan["verified_source_return"] = true
	plan["observed_frame"] = {"epoch": epoch, "visit_id": visit, "site": pc}


func _native_choice(scene: String, menu: Dictionary) -> Dictionary:
	var options: Array[Dictionary] = []
	for row: Dictionary in menu["options"]:
		var label := _read_label(row["label_ref"])
		if label.is_empty():
			return host.blocked("后日谈原选项中文窗口无法核验")
		options.append({"id": row["id"], "text": label, "enabled": true})
	var doc: Dictionary = host.store.load_scene("OTA", scene)
	var prompt := ""
	for row: Dictionary in doc.get("native_prompts", []):
		if row.get("trigger", {}).get("menu_site", {}).get("offset") == menu["prepare_offset"]:
			prompt = String(host.store._evidence_line(doc, row).get("text", ""))
	return {"kind": "choice", "options": options, "prompt": prompt}


func _read_label(ref: Dictionary) -> String:
	var file := FastArchive.open_read(text_root.path_join(ref["file"]))
	if file == null:
		return ""
	file.seek(int(ref["file_offset"]))
	var bytes := file.get_buffer(int(ref["length"]))
	file.close()
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	if hash.finish().hex_encode() != ref["sha256"]:
		return ""
	var content: Variant = JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\ufeff"))
	if not content is Dictionary or content.get("scene_id") != ref["scene_id"]:
		return ""
	var path: Array = ref["path"]
	var choices: Array = content.get(path[0], [])
	var index := int(path[1])
	if index < 0 or index >= choices.size():
		return ""
	return String(choices[index].get(path[2], ""))


func _select_local_branch(scene: String, target: Dictionary, local: Dictionary) -> void:
	var doc: Dictionary = host.store.load_scene("OTA", scene)
	var wanted := int(target["original_offset"])
	var destinations: Array = []
	var controls: Array = []
	for step: Dictionary in doc["steps"]:
		if step.get("resolver") == "ota.control_at":
			controls = step["args"]["sites"]
	if controls.size() < 6 or not scene.begins_with("24_"):
		return
	for site: Dictionary in controls:
		if site.get("rule") == "same_file_jump":
			destinations.append(site["target"]["original_offset"])
	destinations.sort()
	var ordinal := destinations.find(wanted)
	if ordinal < 0:
		return
	var tails: Array = []
	for site: Dictionary in controls:
		if site.get("rule") == "named_jump":
			tails.append(site)
	if ordinal < 2 and tails.size() > ordinal:
		local["branch"][scene] = {
			"cutoff": _position(scene, int(destinations[ordinal + 1])),
			"destination": _position(scene, int(tails[ordinal]["target"]["original_offset"])),
			"target": tails[ordinal]["target"]
		}


func _matching_call(scene: String, step_id: String) -> Dictionary:
	if not scene.begins_with("6"):
		return {}
	var doc: Dictionary = host.store.load_scene("OTA", scene)
	var control: Dictionary = host.store.step_at(doc, "ota-control-" + scene)
	for site: Dictionary in control.get("args", {}).get("sites", []):
		if site.get("kind") == "call" and _position(scene, int(site["offset"])) == step_id:
			return site
	return {}


func _apply_ending_writes(local: Dictionary, effects: Array) -> void:
	for effect: Dictionary in effects:
		var args: Dictionary = effect.get("args", {})
		for key: String in args.get("set", {}):
			local["flags"][key] = int(args["set"][key])
		if args.has("low_bit_if"):
			var gate: Dictionary = args["low_bit_if"]
			var destination := str(int(gate["set"]))
			if (_flag(local, str(int(gate["read"]))) & 1) == 1 and _flag(local, destination) == 0:
				local["flags"][destination] = 1


func _position(scene: String, pc: int) -> String:
	if Compiled.owns({"source": "OTA", "scene": scene}):
		return Compiled.step_for_site(host.store.load_scene("OTA", scene), pc)
	return String(Positions.BY_SCENE.get(scene, {}).get(pc, ""))


func _native_jump(native: Dictionary, state: Dictionary) -> Dictionary:
	var scene := String(native.get("scene", ""))
	var pc := int(native.get("original_offset", -1))
	var step := _position(scene, pc)
	if step.is_empty():
		return host.blocked("后日谈的原记录未对应到正式步骤 %s@%d" % [scene, pc])
	var resolved: Dictionary = host.story_ref("OTA", scene, step)
	if resolved.is_empty():
		return host.blocked("后日谈的原记录书签缺失")
	return host.go({"source": "OTA", "scene": scene, "coordinate": "TOB_FILE", "site": pc}, state, resolved)


func _local(state: Dictionary) -> Dictionary:
	var local: Dictionary = host.side_state(state, "OTA").duplicate(true)
	if local.is_empty():
		return local
	var persistent: Dictionary = state.get("profile", {}).get("side_ota", {})
	for key: String in persistent:
		if key not in RUNTIME_FLAGS and int(persistent[key]) != 0:
			local["flags"][key] = persistent[key]
	return local


func _state(state: Dictionary, local: Dictionary) -> Dictionary:
	var updated: Dictionary = host.with_side_state(state, "OTA", local)
	if not updated.has("profile"):
		updated["profile"] = {}
	var persistent: Dictionary = updated["profile"].get("side_ota", {}).duplicate(true)
	for key: String in RUNTIME_FLAGS:
		persistent.erase(key)
	for key: String in local["flags"]:
		if key not in RUNTIME_FLAGS and int(local["flags"][key]) != 0:
			persistent[key] = local["flags"][key]
	updated["profile"]["side_ota"] = persistent
	return updated


func _passes(site: Dictionary, local: Dictionary) -> bool:
	var result := _expression(site.get("predicate", {}), local) != 0
	return result != bool(site.get("invert_gate", false))


func _expression(raw: Variant, local: Dictionary) -> int:
	if raw is int or raw is float:
		return int(raw)
	if not raw is Dictionary:
		return 0
	match raw.get("kind"):
		"always":
			return 1
		"g0_index":
			return _flag(local, str(int(raw["index"])))
		"not":
			return int(_expression(raw["value"], local) == 0)
		"bit_and":
			return _expression(raw["left"], local) & _expression(raw["right"], local)
		"eq":
			return int(_expression(raw["left"], local) == _expression(raw["right"], local))
		"signed_ge":
			return int(_expression(raw["left"], local) >= _expression(raw["right"], local))
	return 0


func _flag(local: Dictionary, index: String) -> int:
	return int(local.get("flags", {}).get(index, 0))

