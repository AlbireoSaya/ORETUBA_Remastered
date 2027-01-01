extends Node

# The private host mounts this before loading the title or the player.
const TAG := "j1-frame60-bgm70-1440-r03"
const NOTE := "formal/ui/h12_reading_note.gd"
const AGE := "formal/age_intermission.gd"
# Preserve the historical inputs. Recheck the loaded hooks and silent bus
# routing before updating the integrated sources and their overlay digest.
const SCRIPTS := {
	"formal/presentation.gd": {
		"original_sha256": "95b0f1fa0d70f7a9e85993a0f46cc237efaea16bd791363e4d3eb990881f1ca1",
		"patched_sha256": "534bee2e80bb0213cd8d8dd3f554027a2a67a86c4b07a70cd5bc459ef29c1c3e"
	},
	"formal/age_intermission.gd": {
		"original_sha256": "cd12966cae60dfa03e07e5f33d0228a3db69e42b6d2b5b7aec5ee47fbc49154e",
		"patched_sha256": "78662151c28abeaa8ce0cc62256de900a9ca471a5669b8cacf6650c92580c77d"
	},
	"formal/ui/h12_reading_note.gd": {
		"original_sha256": "8d8d4c7b5b598c7272c24ed54c89a8bfc83e557e12f6f6434a74d9744d2f42a3",
		"patched_sha256": "4727f6af0d5edd0fcb2e33059b34fcd8cc0191fab443e572889526e1f3e3f9b6"
	},
	"formal/np_r10_audio.gd": {
		"original_sha256": "b7069b33d84841351c3dc2bff989464e284ed56b50bd1ea5b50f17d58112cf7b",
		"patched_sha256": "d5b51e6d8d3edfcb9fc332791e99d3ac75a695465ea9f73b86fe0035066f334f"
	}
}
const OVERLAY_SHA256 := "edf363490e8dbb41b941a95d3938638e5790087d18d0fd4c63d6326587314290"
var out := ""
var manifest: Dictionary
var actor: Variant
var note: Variant
var events: FileAccess
var last_shown := -1
var initial_draw := -1
var last_visible := false
var last_phase := 0
var verified := false

func _fail(detail: String) -> void:
	push_error("Capture clock: " + detail)
	get_tree().quit(48)

func _enter_tree() -> void:
	out = OS.get_environment("J1_OUT").replace("\\", "/").simplify_path()
	if not out.is_absolute_path() or OS.get_user_data_dir().replace("\\","/").simplify_path() != out.path_join("roaming/Wingless/Candidate-20261212-RC02"):
		_fail("wrong private profile")
		return
	manifest = {"id": TAG, "fps": 60, "scripts": SCRIPTS, "overlay_sha256": OVERLAY_SHA256}
	if not Engine.has_meta(&"wingless_movie_recording") or Engine.get_write_movie_path().is_empty():
		_fail("recording mode required")
		return
	for key: String in manifest.scripts:
		if FileAccess.get_sha256("res://" + key) != manifest.scripts[key].patched_sha256:
			_fail("integrated clock mismatch " + key)
			return


	events = FileAccess.open(out.path_join("clock-events.jsonl"), FileAccess.WRITE)
	if events == null:
		_fail("cannot write proof")
		return
	if not _setup_bgm():
		_fail("BGM bus setup failed")
		return
	process_priority = 1000000
	get_tree().node_added.connect(_attached)
	_event("mounted", {})

func _attached(node: Node) -> void:
	_bgm_added(node)
	if node.scene_file_path == "res://formal/player.tscn" and node.has_signal("ready_to_play"):
		actor = node
		node.ready_to_play.connect(_ready_player)

func _ready_player() -> void:
	note = actor._ui.reader.reading_note
	var instances := {NOTE:note, AGE:actor._age_screen, "formal/presentation.gd":actor._presentation}
	if manifest.scripts.has("formal/ot_approx_program.gd"):
		instances["formal/ot_approx_program.gd"] = actor._presentation._ot_approx_program
	var loaded := {}
	for key: String in manifest.scripts:
		var script: GDScript
		if key == "formal/np_r10_audio.gd":
			script = load("res://" + key) as GDScript
			var np: Variant = actor._presentation._np_r10
			if is_instance_valid(np) and is_instance_valid(np._audio) and np._audio.get_script() != script:
				_fail("NP audio runtime uses a different script")
				return
		else:
			script = instances[key].get_script() as GDScript
		if script == null or script.resource_path != "res://" + key:
			_fail("instance mismatch " + key)
			return
		loaded[key] = script.source_code.sha256_text()
		if loaded[key] != manifest.scripts[key].patched_sha256:
			_fail("runtime source mismatch " + key)
			return
	var proof := FileAccess.open(out.path_join("clock.json"), FileAccess.WRITE)
	if proof == null:
		_fail("cannot write instance proof")
		return
	proof.store_string(JSON.stringify({"id":TAG,"fps":60,"pid":OS.get_process_id(),
		"loaded":loaded,"overlay_sha256":manifest.overlay_sha256}))
	proof.close()
	verified = true
	_event("instances", {})
	_bgm_prove()

func _event(kind: String, row: Dictionary) -> void:
	row["event"] = kind
	row["frame"] = Engine.get_frames_drawn()
	row["process"] = Engine.get_process_frames()
	events.store_line(JSON.stringify(row))
	events.flush()

func _process(_delta: float) -> void:
	if not verified or not is_instance_valid(note) or not is_instance_valid(actor):
		return
	if not _bgm_check():
		_fail("BGM mix changed during capture")
		return
	var shown := int(note.shown_at)
	var visible_now := bool(note.is_visible_in_tree())
	var changed := shown != last_shown
	if changed and last_shown >= 0:
		_event("note_end", {"shown_at":last_shown, "duration_frames":Engine.get_frames_drawn()-initial_draw, "replaced":shown>=0})
	if shown >= 0:
		if changed:
			initial_draw = Engine.get_frames_drawn()
		var offset := Engine.get_frames_drawn()-initial_draw
		if changed or visible_now != last_visible or offset in [1, 9, 10, 210, 400, 401, 410, 419, 420]:
			_event("note_sample", {"shown_at":shown, "offset":offset, "visible":visible_now, "alpha":float(note.modulate.a)})
	last_shown = shown
	last_visible = visible_now
	var phase := int(actor._age_screen.phase)
	if phase != last_phase:
		_event("age_phase", {"phase":phase})
		last_phase = phase
# Dedicated mix stage for each original destination. Nothing in a save sees this attenuation.
const BGM_ID := "j1-story-bgm70-r02"
const BGM_GAIN := 0.70
const BGM_BUSES := {"J1Music70":"FormalMusic","J1MusicRaw70":"Master"}
const PRELUDE_AUDIO := "res://formal/prelude_audio_runtime.gd"
const PRESENTATION := "res://formal/presentation.gd"
var bgm_count := 0
var bgm_buffer: Array[Dictionary] = []
var bgm_ready := false

func _setup_bgm() -> bool:
	# The UI ordinarily creates FormalMusic when the story player enters the tree.
	if AudioServer.get_bus_index("FormalMusic") < 0:
		AudioServer.add_bus()
		AudioServer.set_bus_name(AudioServer.bus_count-1, "FormalMusic")
		AudioServer.set_bus_send(AudioServer.bus_count-1, "Master")
	for bus: String in BGM_BUSES:
		if AudioServer.get_bus_index(bus) >= 0:
			return false
		AudioServer.add_bus()
		var i := AudioServer.bus_count-1
		AudioServer.set_bus_name(i, bus)
		AudioServer.set_bus_send(i, BGM_BUSES[bus])
		AudioServer.set_bus_volume_db(i, linear_to_db(BGM_GAIN))
	return _bgm_check()

func _bgm_check() -> bool:
	for bus: String in BGM_BUSES:
		var i := AudioServer.get_bus_index(bus)
		if i <= 0 or AudioServer.get_bus_send(i) != BGM_BUSES[bus] or AudioServer.is_bus_mute(i) or AudioServer.is_bus_solo(i):
			return false
		if AudioServer.get_bus_effect_count(i) != 0 or absf(db_to_linear(AudioServer.get_bus_volume_db(i))-BGM_GAIN) > 0.000001:
			return false
	var formal := AudioServer.get_bus_index("FormalMusic")
	return formal > 0 and AudioServer.get_bus_send(formal) == &"Master"

func _bgm_state(kind: String) -> void:
	var snapshot := {}
	if not _bgm_check():
		_fail("BGM buses changed")
		return
	for bus: String in BGM_BUSES:
		var i := AudioServer.get_bus_index(bus)
		snapshot[bus] = {"send":str(AudioServer.get_bus_send(i)),"linear":db_to_linear(AudioServer.get_bus_volume_db(i))}
	_event(kind, {"id":BGM_ID,"pid":OS.get_process_id(),"buses":snapshot,"formal_send":"Master","routes":bgm_count})

func _register_bgm(p: AudioStreamPlayer, channel: String, bus: String) -> void:
	if p.playing or p.has_meta("j1_music_registered") or not _bgm_check():
		_fail("late or duplicate BGM routing")
		return
	p.bus = bus
	if p.bus != bus:
		_fail("BGM route assignment failed")
		return
	p.set_meta("j1_music_registered",true)
	bgm_count += 1
	var row := {"sequence":bgm_count,"channel":channel,"bus":str(p.bus),"instance":str(p.get_instance_id())}
	if bgm_ready:
		_event("bgm_route",row)
	else:
		bgm_buffer.append(row)

func _prelude_bgm(node: Node) -> void:
	# Prelude reuses its own two players. Reserve them before any stream or gain is assigned.
	for ch: String in ["bgm","bgm_out"]:
		_register_bgm(node.call("_player",ch),"prelude:"+ch,"J1MusicRaw70")

func _bgm_added(node: Node) -> void:
	if node is AudioStreamPlayer:
		if node.has_meta("j1_story_music"):
			var ch := str(node.get_meta("j1_story_music"))
			_register_bgm(node,ch,"J1MusicRaw70" if ch.begins_with("otr:") or ch in ["np:bgm:0","np:bgm:1"] else "J1Music70")
		elif node.has_meta("otv_bgm_descriptor"):
			_register_bgm(node,"otv:bgm","J1MusicRaw70")
	elif node.get_script() != null and node.get_script().resource_path == PRELUDE_AUDIO:
		node.ready.connect(_prelude_bgm.bind(node),CONNECT_ONE_SHOT)

func _bgm_prove() -> void:
	if bgm_ready:
		return
	bgm_ready = true
	_bgm_state("bgm_ready")
	for row: Dictionary in bgm_buffer:
		_event("bgm_route",row)
	bgm_buffer.clear()

func _exit_tree() -> void:
	if bgm_ready and events != null:
		_bgm_state("bgm_closed")
		events.close()
