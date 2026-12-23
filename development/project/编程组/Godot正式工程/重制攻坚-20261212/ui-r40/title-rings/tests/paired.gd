extends Node
## Runtime observer and input driver for the private release host only.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var result := {"ok":false,"events":[],"frames":{}}
var start_screen
var player
var output_file:FileAccess
const Store = preload("res://formal/player_storage.gd")

func _enter_tree() -> void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	get_tree().node_added.connect(func(n:Node) -> void:
		if n.scene_file_path=="res://formal/player.tscn":player=n
		if n.scene_file_path.ends_with("title_startup.tscn"):start_screen=n)
	process_mode=Node.PROCESS_MODE_ALWAYS
	drive.call_deferred()

func report(final:=false) -> void:
	output_file=FileAccess.open(folder.path_join("result.json" if final else "progress.json"),FileAccess.WRITE)
	output_file.store_string(JSON.stringify(result,"\t"))
	output_file.close()

func click(xy: Vector2,mouse:=MOUSE_BUTTON_LEFT) -> void:
	var window:=get_window()
	var where:=window.get_stretch_transform()*window.global_canvas_transform*(xy*8./9.)
	var motion:=InputEventMouseMotion.new()
	motion.position=where
	motion.global_position=where
	window.push_input(motion)
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=mouse
		e.pressed=down
		e.position=where
		e.global_position=where
		window.push_input(e)

var title_ms := 0
var first_frame := 0
var start_ms := 0
var ready_ms := 0
var poem_ms := 0
var text_ms := 0
var last_ms := 0
var longest := 0
func drive():
	while not is_instance_valid(start_screen) or not start_screen.is_node_ready():await get_tree().process_frame
	title_ms=Time.get_ticks_msec()
	await RenderingServer.frame_post_draw
	first_frame=Time.get_ticks_msec()
	# Align to the older title's actual notice interval on both versions.
	while Time.get_ticks_msec()-title_ms<2740:await get_tree().process_frame
	while is_instance_valid(start_screen) and start_screen.has_method("_notice") and start_screen._notice():
		await get_tree().process_frame
	start_ms=Time.get_ticks_msec()
	click(Vector2(144,938))

func _process(_delta):
	var now:=Time.get_ticks_msec()
	if last_ms>0 and poem_ms==0:longest=maxi(longest,now-last_ms)
	last_ms=now
	if not is_instance_valid(player) or not player.is_node_ready():return
	if player._title_data_initialized and not ready_ms:ready_ms=now
	var m=player._presentation._movie
	if not m._sequence or m._args.get("scene")!="op.sob":return
	if not poem_ms:poem_ms=Time.get_ticks_msec()
	if m._started and not text_ms:
		text_ms=Time.get_ticks_msec()
		result={"ok":start_ms>0 and ready_ms>0 and m._args.get("seen",false) and not player._ui.values.skip_seen_movies,
			"title":title_ms,"frame":first_frame,"ready":ready_ms,"click":start_ms,
			"wait":poem_ms-start_ms,"poem":poem_ms,"first_text":text_ms,"peak":longest}
		report(true)
		get_tree().quit()
