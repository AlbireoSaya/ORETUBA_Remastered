extends SceneTree
const Session=preload("res://formal/session.gd")
func _initialize()->void:
	run.call_deferred()
func run()->void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(3)
		return
	var s=Session.new()
	if not s._prepare():
		quit(5)
		return
	var mismatches := {}
	var total := 0
	var choices:=0
	for target: Dictionary in s.cleared_chapter_rows("cleared"):
		if target.get("kind")!="bookmark":
			continue
		var id: String=target.id
		var bm: Dictionary=s.cleared_chapter_selection(id,"cleared").bookmark.runtime
		var ref: Dictionary=bm.reference
		var event: Dictionary=bm.event
		var origin: Dictionary=bm.resume
		total+=1
		var failed := []
		if not s.validate_snapshot(bm):
			failed.append("rejected")
		if event.get("kind")=="line":
			var cursor: Dictionary=origin.get("anchor",ref)
			var whole:bool=bm.has("whole_upgrade_visit_v1")
			var view:Variant=s._whole_view(bm.get("whole_upgrade_visit_v1",{})) if whole else false
			var legacy:bool=not whole and s._snapshot_uses_pre_r17(bm,cursor)
			var doc: Dictionary=s._load_target_scene(cursor,view,legacy,bm.get("np_r10_sha256",""))
			var step: Dictionary=s._store.step_at(doc,cursor.step)
			if not preload("res://formal/manuscript.gd").same_source_value(origin.get("step"),step):
				for key in origin.step.merged(step):
					if origin.step.get(key)!=step.get(key):failed.append("step:"+str(key))
			if origin.get("origin")=="step":
				var line:Dictionary=s._store.read_line(doc,step)
				if line.has("voice_gate") and not s._ot_host.voice_enabled(step,bm.state):
					line.erase("voice")
				for key in ["voice","voice_request","voice_gate","np_line","otr_refusal_font"]:
					if event.has(key)!=line.has(key) or event.get(key)!=line.get(key): failed.append(key)
				if origin.keys().size()!=3 or origin.owner!="":failed.append("origin")
			if event.get("native_cursor",{})!=bm.native_cursor:failed.append("cursor")
			for name in ["source","scene","step"]:
				if event.get(name)!=ref.get(name):failed.append(name)
		if event.get("kind")=="choice":choices+=1
		for reason in failed:
			mismatches.get_or_add(reason,[]).append(id)
	print("RESULT ",JSON.stringify({"total":total,"bookmarked_choices":choices,"mismatches":mismatches}))
	quit(0 if mismatches.is_empty() and total==633 else 1)
