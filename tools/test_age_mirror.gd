extends SceneTree
## godot --headless --path game --script ../tools/test_age_mirror.gd -- --formal-data-root=/path/to/formal_data
## Uses real session cursors and beta1 chapter cards. No picture or sound
## payload is opened. Mock completed receipts stand in for the AV devices.
const Paths := preload("res://formal/data_paths.gd")
const Rating := preload("res://formal/age_rating.gd")
const Bath := Rating.Bath
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
var rating := Rating.new()
var menu := Menu.new()
var session := Session.new()


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var ok := rating.configure(Paths.root()) and menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters"))
	if ok:
		session.set_age_rating(rating, true)
		ok = _check_policy() and _play(Bath.BATH) and _play(Bath.MIRROR)
	print("Age policy and mirror session ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _check_policy() -> bool:
	if not rating.chapter_locked(Bath.BATH) or rating.chapter_locked(Bath.MIRROR):
		return false
	for step in ["line-36","line-38","g08:ot_s04_05d:stage[2]","ot.g850:s04_05d.sob:2180",
			"ot-approx:s04_05d.sob:2476","ot.se:s04_05d.sob:2996","line-62","line-410"]:
		var segment := rating.protected_interval({"source":"OT","scene":"s04_05d.sob","step":step})
		if segment.get("start") != "line-36" or segment.resume.step != "original-g864-clear-568":
			return false
	for step in ["line-11","line-68","line-76","g08:ot_s04_05h:stage[0]"]:
		var segment := rating.protected_interval({"source":"OT","scene":"s04_05h.sob","step":step})
		if segment.get("start") != Bath.MIRROR_START or segment.resume.step != "line-78":
			return false
	for ref in [{"source":"OT","scene":"s04_05d.sob","step":"line-34"},
			{"source":"OT","scene":"s04_05h.sob","step":"line-101"},
			{"source":"OT","scene":"s04_05i.sob","step":"line-78"}]:
		if Bath.mirror_dialogue(ref) or not rating.protected_interval(ref).is_empty():
			return false
	for stem: String in Bath.PICTURES:
		var item: Array = Bath.PICTURES[stem]
		if rating.allows_gallery_entry(item[1], "picture") or not rating.gallery_entry_locked(item[1]):
			return false
		var blocked: bool = item[0] == Bath.HIDDEN
		var path := "res://media/%s/%s.png" % [item[2].left(2), item[2]]
		if rating.stage_has_protected_asset({"background":{"asset":{"files":{"main":path}}}}) != blocked \
				or rating.gallery_asset_locked("OT:PIC.LPK/%s.elg" % stem) != blocked \
				or rating.gallery_asset_locked("OT:CHR.LPK/%s.elg" % stem):
			return false
	return not rating.gallery_asset_locked("OT:PIC.LPK/bg28b.elg") and not rating.gallery_asset_locked("OT:PIC.LPK/ec28.elg")


func _play(id: String) -> bool:
	var mark: Dictionary = menu.selection(id, null, {}).bookmark
	var state := session.restore(mark.runtime)
	if not Bath.preview_restricted(mark.runtime.reference) or state.get("kind") != "line":
		return false
	if id == Bath.MIRROR:
		state = session.protect_restored_age_content(mark.runtime.reference)
	var gates := []
	var lines := []
	var opening := []
	var voices := []
	var bgm := []
	var pictures := []
	for n in 500:
		var scene: String = state.get("scene", "")
		var step: String = state.get("step", "")
		if scene == "s04_05i.sob":
			break
		match state.get("kind"):
			"line":
				if scene == "s04_05h.sob":
					lines.append(step)
					if Bath.mirror_dialogue(state) and state.get("voice") is Dictionary:
						voices.append(step)
				elif scene == "s04_05d.sob":
					opening.append(step)
				else:
					return false
				state = session.advance({}, true)
			"age_intermission":
				if state.get("can_continue") != true:
					return false
				gates.append(step)
				state = session.confirm_age_intermission(state.token)
			"action":
				var action: Dictionary = state.action
				var receipt := {"ok":true}
				if action.command == "ot.stage_approx":
					if scene == "s04_05h.sob":
						pictures.append(step)
					receipt.merge({"status":"ot_stage_approx_complete", "program_id":action.id})
				if action.command == "audio.ot_source_bgm":
					bgm.append([scene,step])
				state = session.complete(state.token, receipt)
			_:
				printerr("Session blocked at ", scene, " ", step, " ", state.get("reason", ""))
				return false
	var expected := [["s04_05h.sob","native-bgm-7164"],["s04_05h.sob","native-bgm-7876"],
		["s04_05h.sob","native-bgm-10812"],["s04_05h.sob","native-bgm-10916"]]
	if id == Bath.BATH:
		expected.push_front(["s04_05h.sob","native-bgm-652"])
		if gates != [Bath.BATH_START, Bath.MIRROR_START] or opening.size() != 13 or opening.back() != "line-34":
			return false
	elif gates != ["line-11"]:
		return false
	print(id, " next ", state.get("scene"), " mirror lines ", lines.size(), " AV steps ", pictures.size())
	return state.get("scene") == "s04_05i.sob" and bgm == expected and lines.size() == 52 \
		and lines.slice(0,8) == Bath.MIRROR_DIALOGUE and lines[8] == "line-101" \
		and voices == ["line-78","line-80","line-82","line-84","line-90","line-92"] \
		and lines.back() == "line-229" and pictures.front() == Bath.MIRROR_RESUME \
		and pictures.has("ot-approx:s04_05h.sob:4836") and pictures.has("ot-approx:s04_05h.sob:7372")
