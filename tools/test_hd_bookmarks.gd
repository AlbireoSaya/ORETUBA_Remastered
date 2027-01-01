extends "test_story_layers.gd"
## Exercise the shipped chapter bank at the actual wide stage size.
## --visual-only omits the NP audio payload on a temporary test copy for
## build hosts with no sound databases. The original audit stays unchanged.
const HD := preload("res://formal/hd_framing.gd")
const Shell := preload("res://prelude_full_flow_shell.gd")
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"
var shell := Shell.new()
var ota_pages := false


func _run() -> void:
	var diagnostics := preload("hd_test_log.gd").new()
	OS.add_logger(diagnostics)
	super()
	OS.remove_logger(diagnostics)
	if diagnostics.failed:
		printerr("HD bookmark runtime error")
		quit(1)


func _check_routes() -> void:
	if scope in ["", "Prelude"]:
		var folder := Paths.root().get_base_dir().path_join("prelude-source")
		if not shell.configure(folder, folder.path_join(REGISTRY)):
			_error("Prelude", "production stage registry")
	HD.Frame.configure(root, HD.Frame.WIDE)
	HD.Frame.fill(host)
	if not host.get_rect().is_equal_approx(HD.Frame.BOUNDS):
		_error("HD", "presentation size")
	if "--visual-only" in OS.get_cmdline_user_args():
		print("VISUAL ONLY: NP audio resume excluded")
	super()


func _restore(id: String, mark: Dictionary, counts: Dictionary) -> void:
	if mark.presentation.has("np_r10_visual") and "--visual-only" in OS.get_cmdline_user_args():
		mark = mark.duplicate(true)
		mark.presentation.np_r10_visual.audio = {}
	ota_pages = not mark.presentation.get("ota_visual",{}).is_empty()
	super(id, mark, counts)
	if id.begins_with("NP:"):
		var canvas: Control = host._np_r10._canvas
		var projected := canvas.get_transform() * Rect2(Vector2.ZERO, canvas.size)
		if projected.position.length() >= 0.001 or projected.end.distance_to(host.size) >= 0.001:
			_error(id, "NP source viewport")
		else:
			_count(counts, "device_fit")
	elif id.begins_with("OTV:"):
		if not otv._display.get_rect().is_equal_approx(HD.device(host.size)) \
				or not otv._overlay.get_rect().is_equal_approx(otv._display.get_rect()):
			_error(id, "PSV overlay or viewport")
		else:
			_count(counts, "device_fit")


func _transitions(id: String, counts: Dictionary, saved: Dictionary, ref: Dictionary) -> void:
	super(id, counts, saved, ref)
	if saved.get("ot_approx_stage", {}).get("transition", {}).get("active", {}).is_empty():
		return
	# A cross-chapter wipe can silently fall back to a static page even
	# though both original images validated. Check the live owner, too.
	var owner = host._stage._ot_approx_host
	if owner == null or not owner.transition.is_active():
		_error(id, "lost wide transition")
	else:
		_count(counts, "live_transition")


func _picture(id: String, counts: Dictionary, page: String, texture: Texture2D, asset: Dictionary) -> void:
	super(id, counts, page, texture, asset)
	if HD.family(HD.key(asset)).is_empty():
		return
	_count(counts, "numbered")
	if id.begins_with("OTA:") and ota_pages and page in ["front", "spare"]:
		var owner = host._ota_stage()
		var index: int = owner._front if page == "front" else 1 - owner._front
		var node: TextureRect = owner._backgrounds[index]
		var bounds: Rect2 = owner._page_roots[index].get_transform() * node.get_transform() * Rect2(Vector2.ZERO,node.size)
		var view := Rect2(Vector2.ZERO,Vector2(owner._targets[index].size))
		if node.texture != texture or not bounds.grow(0.02).encloses(view):
			_error(id, "OTA exposed " + HD.key(asset) + " " + page + " " + str(bounds) + " in " + str(view))
		else:
			_count(counts, "covered")
	elif page in ["front","common"] and id.get_slice(":", 0) in ["OT", "OTR", "OTA"]:
		var node: TextureRect = host._stage._background
		if node.texture != texture:
			_error(id, "front image ownership")
			return
		var projected := node.get_transform() * Rect2(Vector2.ZERO, node.size)
		var covered := projected.grow(0.01).encloses(Rect2(Vector2.ZERO, host._stage.size))
		if not covered:
			_error(id, "exposed background " + HD.key(asset) + " " + str(node.get_rect()))
		else:
			_count(counts, "covered")


func _prelude(id: String, checkpoint: Dictionary, counts: Dictionary) -> void:
	super(id, checkpoint, counts)
	var scene: String = checkpoint.reference.scene
	if not shell.register(scene).get("ok"):
		_error(id, "Prelude registration")
		return
	var stage = shell.new_checkpoint_stage()
	if not is_instance_valid(stage):
		_error(id, "Prelude adapter")
		return
	var ctx := {"epoch":"audit","visit_id":id,"operation_id":"audit/layout"}
	var pages := PreludeMark.prepare_stage(checkpoint.stage, prelude, ctx)
	root.add_child(stage)
	HD.Frame.fill(stage)
	if not PreludeMark.apply_stage(checkpoint.stage,pages,stage):
		_error(id, "Prelude projection")
	else:
		_count(counts,"adapters")
		for index: int in 2:
			var bg: Dictionary = pages[index].background
			if HD.family(HD.key(bg)).is_empty():
				continue
			var node: TextureRect = stage.page_nodes[index].get_child(0)
			var bounds := node.get_transform() * Rect2(Vector2.ZERO,node.size)
			if node.texture != bg.texture or not bounds.grow(0.02).encloses(HD.GATE):
				_error(id,"Prelude exposed " + HD.key(bg) + " " + str(bounds))
			else:
				_count(counts,"covered")
	stage.free()


func _layer(id: String, counts: Dictionary, page: String, slot: String, texture: Texture2D,
		rect: Rect2, alpha: float, seen: Dictionary) -> void:
	if id.begins_with("OT:") or id.begins_with("OTR:"):
		# The parent checks positions against the authored stage limits.
		# Rebase the rectangle after verifying the live positions in _common.
		var box := HD.safe(host._stage.size)
		rect = Rect2((rect.position - box.position) * host._stage.size / box.size,
				rect.size * host._stage.size / box.size)
		if slot == "3" and id in ["OT:s02_06c1.sob", "OT:s02_06c2.sob", "OT:s02_06d.sob"]:
			var node: TextureRect = host._stage._sprite_nodes[slot]
			var material := node.material as ShaderMaterial
			if material == null or not material.get_shader_parameter("clip_on"):
				_error(id, "missing exit clip " + slot)
			else:
				var clip: Vector4 = material.get_shader_parameter("clip_bounds")
				if not is_equal_approx(clip.z, node.get_global_rect().position.x):
					_error(id, "exit clip boundary " + slot)
	elif id == "OTA:12_2e" and page == "front" and slot == "0":
		var owner = host._ota_stage()
		if owner._actor_nodes[owner._front][slot].visible:
			_error(id, "unclipped OTA exit")
	super(id, counts, page, slot, texture, rect, alpha, seen)
