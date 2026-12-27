extends SceneTree
## Real beta1 chapter and session data. Protected positions are never handed
## to a renderer. The two-page fixtures below contain no game media.
const Paths := preload("res://formal/data_paths.gd")
const Rating := preload("res://formal/age_rating.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
const NP := "NP:np-v101-bgi1539:data01100.arc:"
const NEXT := {
	"OTA:11_5d": "11_6a", "OTA:12_1e": "12_2a", "OTA:13_2b": "13_3a",
	NP + "a01_c0": "framework", NP + "a05_b1": "framework", NP + "a05_c1": "framework",
}
var rating := Rating.new()
var session := Session.new()
var menu := Menu.new()


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var ok := rating.configure(Paths.root()) and menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters"))
	if ok:
		session.prepare_shared_data()
		ok = _opening()
		for id: String in NEXT:
			if not _resume(id):
				printerr("Native age resume failed: ", id)
				ok = false
		ok = _pages() and ok
	print("Native age transitions ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _opening() -> bool:
	session.set_age_rating(rating, true)
	var entry := preload("res://formal/flow_ota_additional_entry.gd").OPENING
	if not rating.chapter_locked("OTA:50_1") or rating.chapter_locked(entry):
		return false
	var first := session.boot_flow_route(entry)
	if first.get("kind") != "action" or first.scene != "50_1":
		return false
	# Compiled and legacy aliases name two cuts. Check all four return
	# cursors against the live scene without dispatching a protected action.
	for pair in [["ota:50_1:19425","ota:50_1:19558"], ["ota:50_1:20523","ota:50_1:20651"],
			["g08:ota_50_1:stage[105]","line-63"], ["g08:ota_50_1:stage[112]","line-67"]]:
		var hit := rating.protected_interval({"source":"OTA","scene":"50_1","step":pair[0]})
		if hit.is_empty() or not hit.carry_safe_stage or hit.resume.step != pair[1] \
				or session._ota_age_resume_cursor(hit.resume).is_empty():
			return false
	return true


func _resume(id: String) -> bool:
	var mark: Dictionary = menu.selection(id, null, {}).get("bookmark", {})
	if mark.is_empty() or not rating.chapter_locked(id) or rating.allows_gallery_entry("recall:" + id, "recall"):
		return false
	session.set_age_rating(rating, false)
	var saved: Dictionary = mark.runtime.reference
	if session.restore(mark.runtime, true).get("kind") != "line" or not session.protected_age_reference(saved).is_empty():
		return false
	session.set_age_rating(rating, true)
	var gate := session.protect_restored_age_content(saved)
	if gate.get("kind") != "age_intermission" or not gate.can_continue or gate.carry_safe_stage:
		return false
	if session.confirm_age_intermission("stale").get("token") != gate.token:
		return false
	var result := session.confirm_age_intermission(gate.token)
	return result.get("kind") == "action" and result.scene.get_slice(":", result.scene.count(":")) == NEXT[id] \
		and rating.protected_interval(result).is_empty()


func _pages() -> bool:
	var picture := {"operation":"file", "files":{"main":"fixture"}, "asset_key":"sample",
		"image_selection_request":{"asset_key":"sample", "source":"OTA", "scene":"50_1", "role":"background_image"}}
	var actor := picture.duplicate(true)
	actor.erase("asset_key")
	actor.image_selection_request.role = "foreground_image"
	var page := {"background":picture, "rows":{"2":{"asset_key":"sample","asset":actor}}, "camera":Vector2(30, 20)}
	var native := {"schema":2, "pages":[page, page.duplicate(true)], "front":1, "display":{}}
	native.pages[0].rows["2"].asset.image_selection_request.role = "portrait_image"
	var shot := {"stage":{}, "ota_visual":native}
	var gate := {"kind":"age_intermission", "source":"OTA", "scene":"50_1", "carry_safe_stage":true,
		"epoch":"run", "visit_id":"4", "can_continue":true}
	for pair in [["ota:50_1:19355","ota:50_1:19425"], ["ota:50_1:20439","ota:50_1:20523"]]:
		gate["step"] = pair[1]
		var prior := gate.merged({"kind":"action","step":pair[0]}, true)
		if rating.live_ota_pages(shot,prior,gate) != native:
			return false
		for change in [{"can_continue":false},{"carry_safe_stage":false},{"step":"g08:ota_50_1:stage[105]"}]:
			if not rating.live_ota_pages(shot,prior,gate.merged(change,true)).is_empty():
				return false
		for change in [{"epoch":"old"},{"visit_id":"5"},{"scene":"other"},{"step":gate.step},{"kind":"line"}]:
			if not rating.live_ota_pages(shot,prior.merged(change,true),gate).is_empty():
				return false
		var unknown := shot.duplicate(true)
		unknown.ota_visual.pages[0].background.erase("image_selection_request")
		if not rating.live_ota_pages(unknown,prior,gate).is_empty():
			return false
		var protected := shot.duplicate(true)
		protected.ota_visual.pages[0].rows["0"] = {"asset":{"asset_key":rating._protected_gallery_assets.keys()[0]}}
		if not rating.presentation_locked(protected) or not rating.live_ota_pages(protected,prior,gate).is_empty():
			return false
		if not rating.presentation_locked({"stage":{}, "np_r10_visual":{"pending":protected.ota_visual.pages[0].rows}}):
			return false
	return not rating.presentation_locked(shot) and not rating.presentation_locked({"stage":{}})
