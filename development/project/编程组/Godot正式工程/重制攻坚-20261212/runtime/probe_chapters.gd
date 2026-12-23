extends SceneTree
const Player := preload("res://formal/player.tscn")
const Data := preload("res://formal/data_paths.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
var player: Control
var kinds := {}
var mapped := {}
var errors := {}
var seen := {}
func _initialize() -> void:
	run.call_deferred()

func note(id: String, text: String) -> void:
	print("ISSUE ",id," ",text)
	errors[id] = text

func run() -> void:
	var user := ProjectSettings.globalize_path("user://").replace("\\","/")
	if DisplayServer.get_name()!="headless" or not user.contains("/翼重制攻坚-20261212/runtime/light/"):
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
	var legacy=preload("res://formal/legacy_ot_portrait.gd")
	var pins=preload("res://formal/legacy_ot_portrait_pin.gd").PINS
	var passed:=0
	for sha: String in pins:
		var pin: Dictionary=pins[sha]
		var asset: Dictionary={"operation":"file","geometry":{"native_size":pin.size,"raster_size":pin.size,"native_origin":pin.origin,
			"native_bindings":{"elg_type":1,"elg_bpp":32,"elg_offset_x":pin.origin[0],"elg_offset_y":pin.origin[1]}},
			"files":{"main":"res://media/%s/%s.png"%[sha.left(2),sha]}}
		var image: Texture2D=catalog.texture(asset)
		if image==null or image.get_size()!=Vector2(pin.size[0],pin.size[1]):
			note(sha,"missing approved image")
		var forged: Dictionary=asset.duplicate(true)
		forged.geometry.native_bindings.elg_offset_x+=1
		if not legacy.part(catalog,forged,sha).is_empty() or not legacy.part(catalog,asset.merged({"source":"OTR"}),sha).is_empty():
			note(sha,"forgery")
		if not legacy.part(catalog,asset.merged({"operation":"source_over"},true),sha).is_empty():
			note(sha,"composition")
		passed+=1
	print("RESTORE RASTERS ",passed," / ",pins.size()," errors=",errors.size())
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
		var stage: Dictionary=bm.presentation.stage
		if bm.runtime.reference.get("source")!="OT":
			continue
		var assets := []
		Pictures._collect_saved_picture_parts(stage,assets)
		for asset: Dictionary in assets:
			var uri: String=asset.files.get("main","")
			if not uri.begins_with("res://media/") or not uri.ends_with(".png") or asset.files.size()!=1:
				continue
			var relative := uri.trim_prefix("res://media/")
			if FileAccess.file_exists(Data.root().path_join("media/"+relative)):
				continue
			var object := Data.root().path_join("image-library/objects/"+relative)
			if not FileAccess.file_exists(object) or not catalog._pictures.canonical_part(uri.get_file().get_basename()).is_empty():
				continue
			var digest := uri.get_file().get_basename()
			if not mapped.has(digest):
				mapped[digest]={"assets":[],"chapters":[]}
			if not mapped[digest].assets.has(asset):
				mapped[digest].assets.append(asset)
			mapped[digest].chapters.append(id)
		var result: Dictionary=player._presentation.preflight_ot_picture_restore(bm.runtime,bm.presentation)
		if result.has("reason"):
			note(id,JSON.stringify(result).left(420))
	if selected in ["OT:s01_15b.sob","OT:s01_08b.sob"]:
		var pick: Dictionary=player._session.cleared_chapter_selection(selected,"cleared")
		var accepted: Dictionary=player._restore_cleared_chapter(pick,false)
		print("RESTORE ",selected," ",accepted.get("ok")," ",accepted.get("message"))
		if accepted.get("ok")!=true:
			note(selected,"restore")
		else:
			var until:=Time.get_ticks_msec()+15000
			while Time.get_ticks_msec()<until and player.current_state().get("kind")!="line":
				await process_frame
			var live: Dictionary=player.current_state()
			print("FIRST LINE ",live.get("kind")," ",live.get("reference")," ",live.get("manuscript_id"))
			if live.get("kind")!="line" or "OT:"+str(live.get("scene"))!=selected:
				note(selected,"first line")
	print("SUMMARY ",JSON.stringify({"count":seen.size(),"kinds":kinds,"errors":errors,"candidates":mapped.size()}))
	print("REFERENCES ",JSON.stringify(mapped))
	quit(0 if errors.is_empty() and seen.size()>0 else 5)
