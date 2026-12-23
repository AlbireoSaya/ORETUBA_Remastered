extends SceneTree
## A historical bank bookmark transported through real isolated slot I/O.
## No real player file is copied, opened or touched.
const Player := preload("res://formal/player.tscn")
const Storage := preload("res://formal/player_storage.gd")
const TARGETS := ["OT:s01_13d.sob","OT:s03_15d.sob","OT:s04_25b.sob"]
var player: Control
var checks := {}
var details := {}


func _initialize() -> void:
	var user := ProjectSettings.globalize_path("user://").replace("\\","/")
	if DisplayServer.get_name()!="headless" or not user.contains("/翼重制攻坚-20261212/chapters/light/"):
		quit(2)
		return
	run.call_deferred()


func run() -> void:
	player=Player.instantiate()
	root.add_child(player)
	current_scene=player
	var deadline:=Time.get_ticks_msec()+60000
	while not player._title_data_initialized and Time.get_ticks_msec()<deadline:
		await process_frame
	if not player._title_data_initialized or not player._available or not player._ensure_full_presentation():
		quit(3)
		return
	for i in TARGETS.size():
		var id: String=TARGETS[i]
		var pick: Dictionary=player._session.cleared_chapter_selection(id,"cleared")
		var slot := Storage.slot_key(i+1)
		var ok: Dictionary=player._restore_cleared_chapter(pick,false)
		checks[id+"/entry"]=ok.get("ok")==true
		if not checks[id+"/entry"]:
			continue
		var result: Dictionary=player._write_slot(slot,pick.bookmark)
		details[id]={"slot":slot,"result":result,"step":pick.bookmark.runtime.reference.step}
		checks[id+"/write"]=result.get("status")=="saved"
		if not checks[id+"/write"]:
			continue
		var read: Dictionary=player._read_slot(slot)
		var stored: Dictionary=read.get("payload",{}).get("bookmark",{})
		checks[id+"/read"]=stored.get("runtime",{}).get("reference")==pick.bookmark.runtime.reference
		checks[id+"/stored-stage"]=var_to_bytes(stored.get("presentation",{}).get("stage"))==var_to_bytes(pick.bookmark.presentation.stage)
	for i in TARGETS.size():
		var id: String=TARGETS[i]
		if not checks.get(id+"/write",false):
			continue
		var slot := Storage.slot_key(i+1)
		var prior: Dictionary=player.current_state()
		checks[id+"/other-scene"]=prior.get("scene")!=id.trim_prefix("OT:")
		var read: Dictionary=player._read_slot(slot)
		checks[id+"/restore"]=player._restore_slot(slot,read)
		var live: Dictionary=player.current_state()
		details[id]["restored"]=live.get("reference",{})
		details[id]["manuscript"]=live.get("manuscript_id","")
		checks[id+"/line"]=live.get("kind")=="line" and live.get("scene")==id.trim_prefix("OT:") and not details[id].manuscript.is_empty()
		if not checks[id+"/restore"]:
			details[id]["error"]=player._slot_note.text
	print("SLOTS ",JSON.stringify({"checks":checks,"details":details}))
	quit(0 if checks.size()==21 and not checks.values().has(false) else 4)
