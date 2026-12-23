extends SceneTree
## Dedicated, fresh-profile check of the actual Prelude chapter selector.
var out:String
var checks:={}
var titles:=[]
func _initialize() -> void:
	out=OS.get_environment("A1_OUT").replace("\\","/").simplify_path()
	if DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release") or "/B2/release/tests/" not in out or OS.get_user_data_dir().replace("\\","/").simplify_path()!=out.path_join("roaming/Wingless/Candidate-20261212-RC02"):
		quit(8)
		return
	run.call_deferred()

func run() -> void:
	var player=load("res://formal/player.tscn").instantiate()
	root.add_child(player)
	current_scene=player
	var dims:=OS.get_environment("A1_SIZE").split("x")
	var size:=Vector2i(int(dims[0]),int(dims[1]))
	var deadline:=Time.get_ticks_msec()+32000
	while not player._title_data_initialized and Time.get_ticks_msec()<deadline:
		await process_frame
	root.size=size
	for i in 6:
		await process_frame
	checks.ready=player._available and player.request_age_mode(true) and player._title.has_product("prelude-intake")
	if checks.ready:
		player._title_product_requested("prelude-intake")
		var next:=Time.get_ticks_msec()+1100
		while player._state.get("prelude_phase")!="product_chapter_picker" and Time.get_ticks_msec()<deadline:
			await process_frame
			if Time.get_ticks_msec()>next and player._state.get("prelude_phase")!="product_chapter_picker":
				print("Phase: ",player._state.get("prelude_phase")," ",player._state.get("kind"))
				for edge in [true,false]:
					var event:=InputEventKey.new()
					event.keycode=KEY_ENTER
					event.physical_keycode=KEY_ENTER
					event.pressed=edge
					root.push_input(event,true)
				next=Time.get_ticks_msec()+1000
		checks.picker=player._state.get("prelude_phase")=="product_chapter_picker"
		if checks.picker:
			await create_timer(.5).timeout
			var panel=player._prelude_opening._service_panel
			checks.first_visible=panel.has_node("PreludeProductChapter0") and panel.get_node("PreludeProductChapter0").is_visible_in_tree()
			checks.chapter_count=panel.find_children("PreludeProductChapter*","Button",false,false).size()==6
			for row in player._prelude_opening._six_gate.items():
				var chapter=preload("res://formal/script_text_format.gd").chapter("Prelude:"+str(row.scene))
				var label=panel.get_node("PreludeProductChapter%d"%row.row).text
				titles.append(label)
				checks["title_"+str(row.row)]=not chapter.is_empty() and label==chapter.get("title") and not label.is_empty()
			checks.prologue=panel.has_node("PreludeProductPrologue")
			await RenderingServer.frame_post_draw
			checks.image=root.get_texture().get_image().save_png(out.path_join("prelude.png"))==OK
	checks.size=root.size==size
	var ok:=not checks.values().has(false)
	var file:=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"ok":ok,"checks":checks,"titles":titles,"size":[root.size.x,root.size.y]},"  "))
	file.close()
	quit(0 if ok else 7)

