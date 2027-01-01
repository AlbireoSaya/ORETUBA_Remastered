extends SceneTree
## godot --headless --path game --script ../tools/test_ot_background.gd -- --formal-data-root=/path/to/formal_data
## Requires the matching beta1 data. Exercise real chapter-bank rows, original
## dispatches and stage textures, including the black-to-sky transition.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Portraits := preload("res://formal/chapter_entry/dup26.gd")
const Compare := preload("res://formal/chapter_missing_pictures.gd")
# Expected original image use IDs, independent of the repair table.
const EXPECTED := {
	"s01_01a.sob": 4966, "s01_02a.sob": 4966, "s01_08d3.sob": 10301,
	"s01_14g1.sob": 15745, "s01_14i.sob": 15745, "s02_05b.sob": 19970,
	"s02_05c.sob": 19970, "s02_09d1.sob": 22902, "s04_06j1.sob": 50585,
	"s04_06j2.sob": 50585, "s02_10a.sob": 23477, "s03_03j2.sob": 31345,
	"s03_21b.sob": 43656,
}

var menu := Menu.new()
var program := Program.new()
var stage := Stage.new()
var catalog
var checked := 0
var changed := 0
var cropped := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var ok := _check_bank()
	stage.free()
	preload("res://fast/art.gd").release()
	quit(0 if ok else 1)


func _check_bank() -> bool:
	var data := Paths.root()
	catalog = Catalog.open(data)
	if not menu.configure(Paths.flow_dir(), data.path_join("prelude-chapters")) \
			or catalog.picture_library_status() != "active" or not program.configure(data):
		printerr("Cannot open the matching beta1 chapter bank, picture library or source program")
		return false
	root.add_child(stage)
	stage.size = Vector2(1920,1080) if "--wide" in OS.get_cmdline_user_args() else Vector2(1440,1080)
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("OT:"):
			continue
		if not _check(id):
			printerr("OT chapter background failed: ", id)
			return false
		checked += 1
	if checked == 387 and changed == EXPECTED.size() and cropped == 12:
		print("PASS ", checked, " OT bookmarks, ", changed, " restored backgrounds, including EF05B cross, ", cropped, " initial crops")
		return true
	return false


func _check(id: String) -> bool:
	var row: Dictionary = menu._bookmarks._entries[id]
	var original: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
	if not Portraits.prepare(id, row, original):
		return false
	var directory := menu._directory
	var ticket := menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
	if not ticket.has("bookmark"):
		return false
	var mark: Dictionary = ticket.bookmark
	var ref: Dictionary = mark.runtime.reference
	if ref.scene in ["s01_05b.sob","s01_07b.sob","s01_07f.sob","s02_03i.sob","s02_05a.sob","s02_12a.sob",
			"s02_13a.sob","s04_06l.sob","s04_08c.sob","s04_21b.sob","s04_22a.sob","s04_22b.sob"]:
		if original == mark or not _check_crop(mark):
			return false
		cropped += 1
		return true
	if not EXPECTED.has(ref.scene):
		return original == mark
	var saved: Dictionary = mark.presentation.stage
	var old_page := _page(original.presentation.stage, ref.scene)
	var page := _page(saved, ref.scene)
	var asset: Dictionary = page.background.asset
	var request: Dictionary = asset.get("image_selection_request", {})
	if old_page == page or request.get("use_id") != EXPECTED[ref.scene] \
			or not _original_binding(asset, mark.runtime):
		return false
	# No other page, fade, actor, clock or runtime field may have changed.
	if request.role == "overlay_effect":
		old_page.background.asset["ot_unified_picture"] = true
		old_page.background.asset["image_selection_request"] = request
	else:
		old_page.background = page.background
	if original != mark:
		return false
	changed += 1
	if ref.scene == "s03_21b.sob":
		# The all-ages route skips the bookmark's first two dialogue lines.
		# Check the restored background in isolation and keep that gate intact.
		return catalog.texture(asset) != null and ref.step == "line-19"
	stage.clear()
	stage.restore(saved, catalog, ref.merged({"visit_id": mark.runtime.visit_id}))
	if ref.scene == "s02_10a.sob":
		return _cross()
	if ref.scene == "s01_02a.sob":
		return stage._background_data.asset.get("solid_color") == 0xffffff \
			and catalog.texture(stage._chapter01._pending.background.asset) != null
	if ref.scene == "s02_09d1.sob":
		var material := stage._background.material as ShaderMaterial
		if material == null or material.get_shader_parameter("tone") != 1:
			return false
	return stage._background.texture != null and stage._background_data.asset == asset \
		and stage._background.texture.get_width() >= 800 and stage._background.texture.get_height() >= 600


func _check_crop(mark: Dictionary) -> bool:
	var ref: Dictionary = mark.runtime.reference
	var pos := Vector2(0, 600)
	if ref.scene in ["s04_06l.sob", "s04_22b.sob"]:
		pos = Vector2(400, 0)
	elif ref.scene == "s04_08c.sob":
		pos = Vector2(0, 200)
	stage.clear()
	stage.restore(mark.presentation.stage, catalog, ref.merged({"visit_id": mark.runtime.visit_id}))
	var host = stage._ot_approx_host
	if host == null or not host.active() or stage._background.texture == null:
		printerr("Missing live crop owner or background ", ref.scene)
		return false
	var material := stage._background.material as ShaderMaterial
	var native: Array = stage._background_data.asset.geometry.native_size
	var dimensions := Vector2(native[0], native[1])
	var origin := pos / dimensions
	var extent := Vector2(800,600) / dimensions
	if "--wide" in OS.get_cmdline_user_args():
		# Independent of the game projection. A vertical strip now reveals
		# 450 source rows. The horizontal strip reveals 1066 2/3 columns.
		var horizontal := dimensions.x > 800
		extent = (Vector2(3200.0/3.0,600) if horizontal else Vector2(800,450)) / dimensions
		origin = Vector2(pos.x/400.0*(1.0-extent.x),0) if horizontal else \
				Vector2(0,pos.y/(dimensions.y-600.0)*(1.0-extent.y))
	if material == null or not origin.is_equal_approx(material.get_shader_parameter("pan_origin")) \
			or not extent.is_equal_approx(material.get_shader_parameter("pan_scale")):
		printerr("Crop sampler ", ref.scene, " expected ", origin, " observed ",
			material.get_shader_parameter("pan_origin") if material != null else null, " notes ", host.approximation_notes)
		return false
	if ref.scene == "s02_03i.sob":
		if not host.transition.is_active():
			printerr("Missing ERI02H cross ", host.approximation_notes)
			return false
		# This bookmark predates the first draw that starts the clock.
		host.tick(0.0)
		host.tick(0.31)
		return not host.transition.is_active() and host.error.is_empty() \
			and Compare._same(stage._background_data.args.ot_approx_bg_effects.pan_origin, [0,600])
	if ref.scene == "s02_12a.sob":
		host.tick(1.8)
		var y: float = stage._background_data.args.ot_approx_bg_effects.pan_origin[1]
		host.tick(1.81)
		return y > 0 and y < 600 and Compare._same(stage._background_data.args.ot_approx_bg_effects.pan_origin, [0,0])
	return true


func _page(saved: Dictionary, scene: String) -> Dictionary:
	match scene:
		"s01_02a.sob":
			return saved.chapter01.pending
		"s02_10a.sob":
			return saved.ot_approx_stage.transition.active.new_frame
	return saved


func _original_binding(asset: Dictionary, runtime: Dictionary) -> bool:
	var q: Dictionary = asset.image_selection_request
	if q.use_id == 4966:
		return q.scene == "s01_01a.sob" and q.site == 628 and q.asset_key == "OT:PIC.LPK/ef05a.elg"
	var action: Dictionary = program._scene(q.scene).get("ot-approx:%s:%d" % [q.scene, q.site], {})
	if action.is_empty() or not program.enabled(action.args, runtime.state.ot.flags):
		return false
	for op: Dictionary in action.operations:
		if not op.get("bindings", {}).has(q.asset_key):
			continue
		var binding := Pictures.bind_operation(catalog, q.scene, action.origin_site, op)
		if not binding.ok or not Compare._same(asset, binding.bindings.get(q.asset_key)):
			return false
		if q.use_id == 23477:
			return q.scene == runtime.reference.scene
		if q.scene != runtime.stage_entry_context.previous.scene:
			return false
		# The destination has an optional redraw of the same image. It did
		# not run on these branches, so it cannot be credited as the owner.
		for next: Dictionary in program._scene(runtime.reference.scene).values():
			if next.origin_site.offset >= runtime.resume.step.origin.site.source_address:
				continue
			for edit: Dictionary in next.operations:
				if edit.get("bindings", {}).has(q.asset_key) and program.gate_status(next.args, runtime.state.ot.flags) == "disabled":
					return true
	return false


func _cross() -> bool:
	var host = stage._ot_approx_host
	if host == null or not host.transition.is_active() or stage._background_data.asset.get("solid_color") != 0:
		return false
	host.tick(0.0)
	host.tick(1.0)
	if not host.transition.is_active() or stage._background_data.asset.get("solid_color") != 0:
		return false
	host.tick(1.01)
	return not host.transition.is_active() and host.error.is_empty() and stage._background.texture != null \
		and stage._background_data.asset.get("asset_key") == "OT:PIC.LPK/ef05b.elg" \
		and stage._chapter01._pending.background.asset.get("solid_color") == 0
