extends SceneTree
## Source-only test. Uses the release chapter bank and picture catalog,
## without opening the player's save, history or progress directories.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Visual := preload("res://formal/otr_visual_live_session.gd")
const Presentation := preload("res://formal/presentation.gd")
const SCENE := "s03c_20a.tob"

var visual := Visual.new()
var host := Presentation.new()
var visit := {}
var original := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(host)
	var ok := _check()
	host.free()
	if not ok:
		printerr("OTR visual resume failed")
	quit(0 if ok else 1)


func _check() -> bool:
	var menu := Menu.new()
	if not menu.configure(Paths.flow_dir(),Paths.root().path_join("prelude-chapters")):
		return false
	original = menu.selection("OTR:"+SCENE,null,{}).bookmark.runtime
	if not visual.configure(Paths.root(),original.scene_tree) or not host.configure(Paths.root(),true):
		return false
	host.set_paused(false)
	host.size = Vector2(1920,1080) if "--wide" in OS.get_cmdline_user_args() else Vector2(1280,960)
	visit = visual.bookmark_visit(original,"test-reload")
	if visit.get("aya_20a")!="legacy_line2" or visual.route_opening_for_restore(original.reference,visit).is_empty():
		return false
	# Admission uses the original parent, retained cursor and normal route.
	# Project just the line fields tested by this adapter, not a player slot.
	var old := original.duplicate(true)
	old.reference.step = "line-3"
	old.event.reference = old.reference
	old.event.step = old.reference.step
	old.resume.step.id = old.reference.step
	if visual.bookmark_visit(old,"test-reload")!=visit:
		return false
	old.native_cursor.site = 451
	if not visual.bookmark_visit(old,"test-reload").is_empty():
		return false
	for n in [2,3,72,95,101]:
		if not _plan(n).is_empty():
			return false
	if not visual.body_20a_restore(_ref(4),visit.merged({"epoch":"other"},true),original.epoch).is_empty():
		return false
	for n in range(4,72):
		var plan := _plan(n)
		if plan.is_empty() or not _resume(plan,{}):
			printerr("Missing settled page at ",n)
			return false
		if n==4 and (host._stage._sprite_data.keys()!=["0:0"]
				or host._stage._sprite_data["0:0"].asset.asset_key!="OTR:chr.lpk:ai_01f.elg"):
			return false
		if n==18 and host._stage._background_data.asset.asset_key!="OTR:pic.lpk:bg72b.elg":
			return false
	var times := {8:{"kind":"cross","pc":2803.0},10:{"kind":"actor","slot":"0:0"},
		17:{"kind":"cross","pc":4568.0},20:{"kind":"cross","pc":5107.0},
		50:{"kind":"cross","pc":8862.0},68:{"kind":"actor","slot":"0:1"},71:{"kind":"cross","pc":11846.0}}
	for n: int in times:
		var timing: Dictionary = times[n].merged({"step":_ref(n).step,"epoch":original.epoch,
			"visit_id":visit.visit_id,"source_owner":visit.source_owner,"elapsed":17})
		var plan := _plan(n)
		if not _resume(plan,{"otr_20a_clock_v1":timing}):
			return false
		var saved := {}
		host.capture_otr_20a_bookmark({"reference":_ref(n),"epoch":visit.epoch,
			"visit_id":visit.visit_id,"otr_visual_visit_v1":visit},saved)
		if saved.get("otr_20a_clock_v1")!=timing.merged({"epoch":visit.epoch},true):
			return false
		if _resume(plan,saved):
			return false # Old plan cannot accept timing from the new epoch.
	print("OTR 20a: 68 settled pages, 7 in-flight clocks, original entry and stale-visit checks passed")
	return true


func _ref(n: int) -> Dictionary:
	return {"source":"OTR","scene":SCENE,"step":"line-"+str(n),"epoch":visit.epoch,"visit_id":visit.visit_id}


func _plan(n: int) -> Dictionary:
	return visual.body_20a_restore(_ref(n),visit,original.epoch)


func _resume(plan: Dictionary, saved: Dictionary) -> bool:
	host.clear_presentation()
	host._otr_live_visual.resume_20a_body(host,bytes_to_var(var_to_bytes(saved)),plan)
	return host._otr_live_visual.dispatcher!=null and host._stage._background.texture!=null
