extends RefCounted
## All ten Prelude adapters share the native page layout and camera rules.
## Contents of the pages, checkpoint hashes and source transitions stay in
## 800 x 600 units. Rebuild only when crossing an aspect boundary.
const HD := preload("res://formal/hd_framing.gd")


static func layout(stage: Control) -> Vector2:
	if stage.is_inside_tree() and stage.size.x > 0 and stage.size.y > 0:
		rasterize(stage)
	var wide := HD.wide(stage.size)
	var extent := stage.size if wide else HD.safe(stage.size).size
	for index: int in stage.page_nodes.size():
		var plane: Control = stage.page_nodes[index]
		if plane.clip_contents == wide:
			plane.clip_contents = not wide
			if index < stage.pages.size():
				stage.rerender(index)
	return extent


static func picture(surface: Control, background: Dictionary) -> void:
	if surface.clip_contents or surface.get_child_count() == 0:
		return
	var node := surface.get_child(0) as TextureRect
	if node == null:
		return
	if background.has("solid"):
		HD.place(node, HD.GATE)
	elif background.has("texture") and is_zero_approx(node.rotation) \
			and is_equal_approx(float(background.get("zoom", 1.0)), 1.0) \
			and not background.has("native_rotation"):
		HD.page_background(node, background, node.get_rect())


static func cast(surface: Control, actors: Array) -> Control:
	# Keep each original actor page separate from bars and paper overlays.
	return surface if surface.clip_contents or actors.is_empty() else HD.cast_group(surface)


static func rasterize(stage: Control) -> void:
	var raster: Vector2i
	if HD.wide(stage.size):
		raster = HD.page_raster(stage)
	else:
		var pixels := stage.size * HD.Frame.density(stage)
		var scale := clampf(minf(pixels.x / HD.PC.x, pixels.y / HD.PC.y), 1.0, 2.4)
		raster = Vector2i((HD.PC * scale).round())
	for page: SubViewport in stage.viewports:
		if page.size != raster:
			page.size = raster
		HD.configure_page(page)
