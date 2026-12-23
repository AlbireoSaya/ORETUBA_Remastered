extends SceneTree
const Player := preload("res://formal/player.tscn")
const Data := preload("res://formal/data_paths.gd")

var player: Control
var kinds := {}
var verified := 0
var errors := {}
var seen := {}
func _initialize() -> void:
	run.call_deferred()

func note(id: String, text: String) -> void:
	print("ISSUE ",id," ",text)
	errors[id] = text

func run() -> void:
	var user := ProjectSettings.globalize_path("user://").replace("\\","/")
	if DisplayServer.get_name()!="headless" or not user.contains("/翼重制攻坚-20261212/chapters/light/"):
		quit(2)
		return
	player=Player.instantiate()
	root.add_child(player)
	current_scene=player
	var deadline:=Time.get_ticks_msec()+50000
	while not player._title_data_initialized and Time.get_ticks_msec()<deadline:
		await process_frame
	if not player._title_data_initialized or not player._available or not player._ensure_full_presentation():
		quit(3)
		return
	var dir: Array=player._session.cleared_chapter_rows("cleared")
	var selected:=OS.get_environment("A1_CHAPTERS")
	var catalog=player._presentation._catalog
	for target: Dictionary in dir:
		var id: String = target.id
		if not selected.is_empty() and not id in selected.split(","):
			continue
		var kind: String = target.get("kind","")
		kinds[kind] = kinds.get(kind,0)+1
		if kind!="bookmark" or seen.has(id):
			continue
		seen[id]=true
		var row: Dictionary=player._session.cleared_chapter_selection(id,"cleared")
		if not row.get("available") or not row.has("bookmark"):
			note(id,"offer")
			continue
		var bm: Dictionary=row.bookmark
		if not player._valid_bookmark(bm):
			note(id,"invalid bookmark runtime="+str(player._session.validate_snapshot(bm.runtime))+" "+player._session._store.last_error)
			continue
		if bm.runtime.reference.get("source")!="OT":
			continue
		var result: Dictionary=player._presentation.preflight_ot_picture_restore(bm.runtime,bm.presentation)
		if result.has("reason"):
			note(id,JSON.stringify(result).left(420))
		else:
			verified += 1
	for chosen in OS.get_environment("A1_RESTORE").split(",",false):
		if not seen.has(chosen):
			note(chosen,"unknown chapter")
			continue
		var pick: Dictionary=player._session.cleared_chapter_selection(chosen,"cleared")
		var accepted: Dictionary=player._restore_cleared_chapter(pick,false)
		print("RESTORE ",chosen," ",accepted.get("ok")," ",accepted.get("message"))
		if accepted.get("ok")!=true:
			note(chosen,"restore")
		else:
			var until:=Time.get_ticks_msec()+15000
			while Time.get_ticks_msec()<until and player.current_state().get("kind")!="line":
				await process_frame
			var live: Dictionary=player.current_state()
			print("FIRST LINE ",live.get("kind")," ",live.get("reference")," ",live.get("manuscript_id"))
			if live.get("kind")!="line" or live.get("scene")!=chosen.trim_prefix("OT:"):
				note(chosen,"first line")
	print("SUMMARY ",JSON.stringify({"count":seen.size(),"kinds":kinds,"errors":errors,"ot_preflight":verified}))
	quit(0 if errors.is_empty() and seen.size()>0 else 5)
