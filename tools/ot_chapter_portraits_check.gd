extends SceneTree
## From the repository root, after building with --modified:
## godot --headless --script tools/ot_chapter_portraits_check.gd -- <new.pck> <release/formal_data>
## Uses the shipped bookmarks and texture-free stage nodes. No game scene or player profile.

const ID := "OT:s01_09c2.sob"
var failures: Array[String] = []


func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, label: String) -> void:
	if not ok:
		failures.append(label)


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2 or not ProjectSettings.load_resource_pack(args[0], true):
		printerr("Expected a built PCK and the release formal_data directory")
		quit(2)
		return
	var bank = load("res://formal/chapter_entry/bookmark_bank.gd").new()
	var path := args[1].path_join(bank.ROOT).path_join(bank.FILE)
	if FileAccess.get_sha256(path) != bank.SHA:
		printerr("Missing or incompatible chapter bank")
		quit(2)
		return
	bank._entries = FileAccess.get_file_as_bytes(path).decode_var(4, false).entries
	var ticket: Dictionary = bank.resolve(ID, {}, "")
	if not ticket.has("bookmark"):
		printerr("Chapter selection failed")
		quit(1)
		return
	var page: Dictionary = ticket.bookmark.presentation.stage
	_check(page.layers.size() == 2 and not page.layers.has("1.0"), "legacy image survived selection")
	for mode: String in ["clone", "owned", "visible_only", "zoom"]:
		_adopt(page, mode)
	if not failures.is_empty():
		printerr(failures)
		quit(1)
		return
	print("OT chapter portrait checks passed")
	quit(0)


func _adopt(page: Dictionary, mode: String) -> void:
	var stage = load("res://formal/presentation_stage.gd").new()
	root.add_child(stage)
	stage.size = Vector2(1440, 1080)
	stage._background_data = page.background
	var chapter = stage._chapter_visual()
	chapter._layouts = page.chapter01.layouts.duplicate(true)
	chapter._pending = page.chapter01.pending.duplicate(true)
	var location := {"source": "OT", "scene": "s01_09c2.sob", "visit_id": "1"}
	if mode in ["owned", "visible_only"]:
		stage._ot_visual_scope = {"source": "OT", "scene": "s01_09c0.sob", "visit_id": "0"}
		location["chapter01_visible_only_admission"] = mode == "visible_only"
	# Exercise the real viewport -> native projection and _adopt's copy order.
	for key: String in ["0", "1"]:
		var layer: Dictionary = page.layers[key].duplicate(true)
		if mode == "zoom" and key == "1":
			layer.rect[2] += 0.01
		var box: Rect2 = stage._scaled_rect(stage._decode_rect(layer.rect), Vector2(800, 600))
		var node: TextureRect = stage._texture_node(stage._layers)
		node.position = box.position
		node.size = box.size
		stage._sprite_nodes[key] = node
		stage._sprite_data[key] = layer
	var host = load("res://formal/ot_approx_stage_host.gd").new(stage)
	_check(host._adopt(location), mode + " adoption")
	if mode == "owned":
		_check(chapter._pending == page.chapter01.pending, "independent spare overwritten")
		_check(host.model.slot_state(1, 0).asset_key == "OT:CHR.LPK/asu02.elg", "spare pose changed")
	elif mode == "visible_only":
		_check(chapter._pending.layers.is_empty() and not host.model.slot_state(1, 1).occupied,
			"visible-only opening acquired a spare")
	elif mode == "zoom":
		_check(host.extra_layers[0].has("1") and host.extra_layers[1].has("1"), "real zoom was rounded")
	else:
		for group: int in 2:
			_check(host.extra_layers[group].is_empty(), "unmanaged image on page " + str(group))
			_check(host.model.slot_state(group, 1).layout == Vector2i(200, 0), "left slot on page " + str(group))
			_check(host.model.slot_state(group, 0).layout == Vector2i(600, 0), "right slot on page " + str(group))
		_check(host.model.start_publication().ok and host.model.finish_publication().ok, "first swap")
		_check(host.model.visible_layers().size() == 2, "portrait missing on first swap")
		_check(host.model.copy_front_to_back().ok, "prepare pose change")
		_check(host.model.set_actor(1, 1, "OT:CHR.LPK/miy02i.elg", Vector2i(216, 43),
			Vector2i(381, 557), "front").ok, "replace pose")
		_check(host.model.start_publication().ok and host.model.finish_publication().ok, "publish pose")
		_check(host.model.slot_state(0, 1).layout == Vector2i(200, 0), "pose moved to center")
	stage.free()
