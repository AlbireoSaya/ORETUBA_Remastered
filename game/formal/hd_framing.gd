extends RefCounted
## Projection after resource admission. No writes to source descriptors, ledgers,
## motion tracks or saved pages. The PC stage is a centered 800 x 600 world.
const Frame := preload("res://formal/hd_frame.gd")
const Sampling := preload("res://formal/hd_sampling.gd")
const Matte := preload("res://formal/ui/h12_sides.gdshader")
const PC := Vector2(800, 600)
const DEVICE := Vector2(960, 544)
const GATE := Rect2(-400.0 / 3.0, 0, 3200.0 / 3.0, 600)
const NORMAL := Rect2(Vector2.ZERO, PC)
const PACKS := ["ot:pic.lpk/", "ota:pic.lpk:", "otr:pic.lpk:", "prelude:pic.lpk/"]
# Top of the 450-row window, in source pixels. Each lighting/advertising
# variant shares its family's crop. The other groups use the Vita midline.
const TOP := {"20": 110.1, "29": 96.9, "30": 48.1, "55": 71.8, "67": 75.6, "84": 104.0}


static func wide(view: Vector2) -> bool:
	return view.y > 0 and absf(view.x - view.y * 16.0 / 9.0) < 0.51


static func key(asset: Dictionary) -> String:
	return str(asset.get("asset_key", asset.get("image_selection_request", {}).get("asset_key", ""))).to_lower()


static func family(path: String) -> String:
	for prefix: String in PACKS:
		if path.begins_with(prefix + "bg") and path.ends_with(".elg"):
			var digits := path.substr(prefix.length() + 2, 2)
			if digits.is_valid_int():
				return digits
	return ""


static func safe(view: Vector2) -> Rect2:
	var zoom := minf(view.x / PC.x, view.y / PC.y)
	return Rect2((view - PC * zoom) * 0.5, PC * zoom)


static func device(view: Vector2) -> Rect2:
	# A Vita page contains two extra rows above and below the 16:9 window.
	# Crop only after page composition so all sprite and effect coordinates agree.
	var zoom := view.x / DEVICE.x if wide(view) else minf(view.x / DEVICE.x, view.y / DEVICE.y)
	return Rect2((view - DEVICE * zoom) * 0.5, DEVICE * zoom)


static func project(view: Vector2) -> Transform2D:
	var box := safe(view)
	return Transform2D(0, box.size / PC, 0, box.position)


static func configure_page(page: SubViewport) -> void:
	# The open page begins at -133 1/3 native pixels. Never snap it to
	# -133 before applying the render target transform.
	var view := Vector2(page.size)
	page.gui_snap_controls_to_pixels = not wide(view)
	page.canvas_transform = project(view)


static func backdrop(asset: Dictionary, rect: Rect2) -> Rect2:
	# All inputs and results are in the 800 x 600 source coordinate system.
	if asset.has("solid_color") and rect.is_equal_approx(NORMAL):
		return GATE
	return _landscape(family(key(asset)),rect)


static func preview(row: Dictionary) -> Rect2:
	# Map only the gallery row already selected by the player. The gallery
	# does not grant access to another edition or to an in-game texture.
	var label: String = row.get("label","")
	var sources: Array = row.get("sources", [])
	var raster: Array = row.get("image", {}).get("size", [])
	if row.get("kind") != "background" or "NP" in sources or "OTV" in sources \
			or not label.begins_with("BG") or not label.substr(2,2).is_valid_int() or raster.size() != 2:
		return Rect2()
	var result := _landscape(label.substr(2,2), Rect2(0,0,raster[0],raster[1]))
	return result if result.grow(0.001).encloses(GATE) else Rect2()


static func _landscape(number: String, rect: Rect2) -> Rect2:
	if number.is_empty():
		return rect
	var native := rect.size
	if native == Vector2(1200, 600):
		# Open the field of view horizontally, then map the whole 400-pixel
		# pan interval to the remaining travel. Preserve both authored ends.
		var travel := native.x - GATE.size.x
		return Rect2(Vector2(GATE.position.x + rect.position.x * travel / 400.0, rect.position.y), native)
	if native.x != 800 and not (number == "09" and native.x == 798):
		return rect
	if native.y not in [600.0, 900.0, 1200.0]:
		return rect
	var zoom := GATE.size.x / native.x
	var height := native.y * zoom
	var overflow := height - GATE.size.y
	var y := rect.position.y * zoom - overflow * (float(TOP.get(number, 75.0)) / 150.0)
	if native.y > PC.y:
		y = rect.position.y * overflow / (native.y - PC.y)
	# BG09C is 798 pixels wide. A centered placement may carry the
	# otherwise correct one-unit inset of the original 800-wide aperture.
	var x := 0.0 if native.x == 798.0 and absf(rect.position.x) <= 1.0 else rect.position.x
	return Rect2(GATE.position.x + x * zoom, y, GATE.size.x, height)


static func still(asset: Dictionary, raster: Vector2) -> Rect2:
	# Older restore positions can retain only the physical bitmap size
	# and a 'contain' flag. No camera was saved for these frames.
	var scale := maxf(GATE.size.x / raster.x, GATE.size.y / raster.y)
	var extent := raster * scale
	var top := float(TOP.get(family(key(asset)), 75.0)) / 150.0
	return Rect2(GATE.position + (GATE.size - extent) * Vector2(0.5,top),extent)


static func zoomed(asset: Dictionary, native: Vector2, crop: Rect2) -> Rect2:
	# Map the authored zoom around the same subject. For panoramas, keep
	# both ends reachable even though the wider aperture leaves less travel.
	var base := backdrop(asset, Rect2(Vector2.ZERO,native))
	var ratio := maxf(1.0, minf(PC.x/crop.size.x, PC.y/crop.size.y))
	var extent := base.size * ratio
	var travel := (native - PC/ratio).max(Vector2.ZERO)
	var start := (crop.get_center() - PC/(ratio*2.0)).clamp(Vector2.ZERO, travel)
	var pos := base.position
	for axis in 2:
		if travel[axis] <= 0.001:
			continue
		if axis == 1 and native.y == PC.y:
			pos.y -= start.y * extent.y/native.y
		else:
			pos[axis] -= start[axis] * (extent[axis]-GATE.size[axis])/travel[axis]
	return Rect2(pos,extent)


static func pan_uv(asset: Dictionary, native: Vector2, origin: Vector2) -> Rect2:
	var rect := backdrop(asset, Rect2(-origin, native))
	return Rect2((GATE.position - rect.position) / rect.size, GATE.size / rect.size)


static func page_raster(stage: Control) -> Vector2i:
	# Exact 16:9 intermediate textures, with a bounded pair of render targets.
	var actual := stage.size * Frame.density(stage)
	var units := clampi(roundi(minf(actual.x / 16.0, actual.y / 9.0)), 67, 120)
	return Vector2i(16, 9) * units


static func place(node: TextureRect, box: Rect2) -> void:
	node.position = box.position
	node.size = box.size


static func sample(node: TextureRect, asset: Dictionary, opened: bool) -> void:
	var path := key(asset)
	# These are the only numbered PC backgrounds still supplied at native
	# size. Day/night siblings and the other editions have distinct artwork.
	var low := opened and not family(path).is_empty() and (
			path.ends_with("bg01.elg") or path.ends_with("bg41.elg") or path.ends_with("bg41a.elg")
			or path.ends_with("bg44b.elg") or path.ends_with("bg72.elg")
			or path in ["prelude:pic.lpk/bg10b.elg", "prelude:pic.lpk/bg11b.elg", "prelude:pic.lpk/bg17.elg"])
	Sampling.request(node, low)


static func page_background(node: TextureRect, asset: Dictionary, rect: Rect2) -> void:
	var box := backdrop(asset, rect)
	place(node, box)
	sample(node, asset, true)
	matte(node, box.is_equal_approx(NORMAL) and not asset.has("solid_color"))


static func matte(node: TextureRect, enabled: bool) -> void:
	# The two sides use only the displayed picture. Never consult alternate
	# variants or the original canvas outside the approved texture.
	var panel := node.get_node_or_null("PictureMatte") as TextureRect
	if not enabled or node.texture == null or node.texture is AtlasTexture:
		if panel != null:
			panel.hide()
			panel.texture = null
		return
	if panel == null:
		panel = TextureRect.new()
		panel.name = "PictureMatte"
		panel.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
		panel.show_behind_parent = true
		var material := ShaderMaterial.new()
		material.shader = Matte
		panel.material = material
		node.add_child(panel)
	panel.texture = node.texture
	panel.position = Vector2(-node.size.x / 6.0, 0)
	panel.size = Vector2(node.size.x * 4.0 / 3.0, node.size.y)
	panel.show()


static func actor_clip(bounds: Rect2, actor: Rect2, width: float) -> Rect2:
	# Keep the original exit threshold while showing a standing actor's
	# complete outline. Release each side over half the actor's width.
	if actor.size.x >= bounds.size.x or actor.size.x <= 0.0:
		return bounds
	var half_width := actor.size.x * 0.5
	var start := smoothstep(0.0, half_width, actor.end.x - bounds.position.x)
	var end := smoothstep(0.0, half_width, bounds.end.x - actor.position.x)
	return bounds.grow_individual(bounds.position.x * start, 0.0, (width - bounds.end.x) * end, 0.0)


static func bind_page(node: TextureRect, asset: Dictionary, rect: Rect2, opened: bool) -> void:
	# A paused wipe can be resumed at a different aspect. Keep only the
	# current page's native rectangle and the selected asset, never pixels.
	node.set_meta(&"hd_native", rect)
	node.set_meta(&"hd_asset", asset)
	if opened:
		page_background(node,asset,rect)
	else:
		place(node,rect)
		Sampling.request(node,false)
		matte(node,false)


static func resize_page(page: SubViewport, raster: Vector2i) -> bool:
	if page.size == raster:
		return false
	page.size = raster
	configure_page(page)
	var opened := wide(Vector2(raster))
	var field := GATE if opened else NORMAL
	var black: ColorRect = page.get_child(0)
	black.position = field.position
	black.size = field.size
	for node in page.get_children():
		if node.has_meta(&"hd_native"):
			bind_page(node, node.get_meta(&"hd_asset"), node.get_meta(&"hd_native"), opened)
		elif node.name == &"SourceCast":
			for actor in node.get_children():
				page_actor(actor)
	if page.render_target_update_mode != SubViewport.UPDATE_ALWAYS:
		page.render_target_update_mode = SubViewport.UPDATE_ONCE
	return true


static func cast_group(page: Node) -> Control:
	var group := Control.new()
	group.name = "SourceCast"
	group.mouse_filter = Control.MOUSE_FILTER_IGNORE
	group.size = PC
	page.add_child(group)
	return group


static func page_actor(node: TextureRect) -> void:
	# A compositor already clips the visible frame. Suppress a queued
	# offstage slot (including its face/mesh children) as a single unit.
	node.visible = node.get_rect().has_area() and node.get_rect().intersects(NORMAL.grow(-0.001))


static func steady(node: TextureRect) -> void:
	if node.has_meta(&"hd_shake"):
		node.scale = Vector2.ONE
		node.pivot_offset = Vector2.ZERO
		node.remove_meta(&"hd_shake")


static func overscan(node: TextureRect, asset: Dictionary, view: Vector2, amplitude: Vector2, shift: Vector2) -> void:
	# Fit the entire shake envelope, not each frame's random sample. A decaying
	# shake smoothly releases the extra zoom, even after restoring mid-motion.
	if amplitude.is_zero_approx() or not wide(view) or family(key(asset)).is_empty():
		steady(node)
		return
	var extra := amplitude.abs() * 2.0 / view
	node.pivot_offset = view * 0.5 - (node.position - shift)
	node.scale = Vector2.ONE * (1.0 + maxf(extra.x, extra.y))
	node.set_meta(&"hd_shake", true)
