extends SceneTree
## godot --headless --single-threaded-scene --audio-driver Dummy --path game --script ../tools/audit_story_layers.gd -- --formal-data-root=/path/to/formal_data
## Optional --scope=OT, OTA, OTR, OTV, NP or Prelude.
## Imported beta1 data. Exercise the story's resource bindings and row
## operations without starting a player or modifying saved progress.
## This does not establish which poses were visible at every dialogue.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const OTStage := preload("res://formal/ot_stage_capabilities.gd")
const OTA := preload("res://formal/ota_original_stage.gd")
const Foreground := preload("res://formal/ota_foreground_rows.gd")
const OTR := preload("res://formal/otr_visual_live_presentation.gd")
const OTRSpan := preload("res://formal/otr_stage_span.gd")
const OTV := preload("res://formal/otv_route_owner.gd")
const Prelude := preload("res://formal/prelude_original_pictures.gd")
const NP := preload("res://formal/np_r10_media_access.gd")
const CHAPTERS := {"OT": 388, "OTA": 171, "OTR": 32, "OTV": 27, "NP": 26, "Prelude": 55}

# Frozen beta1 work counts. A skipped source, empty character program
# or missing page must not look like a successful decode pass.
const EXPECTED := {
	"OT": {"actor": 15906, "clear_actor": 412, "page_0": 1757, "page_1": 13737,
		"chapter_actor": 83, "layer": 538, "place": 2611, "portrait_effect": 322, "portrait_zoom": 31},
	"OTA": {"op73_page_0": 929, "op73_page_1": 1349, "op102_page_1": 3355, "clears": 291},
	"OTR": {"op73": 464, "op103": 792, "direct_sprite": 2},
	"OTV": {"poses": 972, "sprites": 46, "CharacterDelete": 65, "CharacterAction": 158},
	"NP": {"bustshot": 284, "bustshot_time_zone_mask": 9,
		"synchronized_face_crop": 300, "original_expression": 9},
	"Prelude": {"actor_prepare": 873, "actor_pose_cross": 2043},
}

var session := Session.new()
var stage := Stage.new()
var catalog
var stats := {}
var chapters := {}
var scanned := {}
var programs := {}
var decoded := {}
var caps := OTStage.new()
var ota := OTA.new(null)
var failed := 0
var scope := ""


func _initialize() -> void:
	call_deferred("_run")


func _finalize() -> void:
	Catalog.FastArt.release()


func _run() -> void:
	quit(1)
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--scope="):
			scope = arg.trim_prefix("--scope=")
	if scope != "" and not CHAPTERS.has(scope):
		printerr("Unknown scope ", scope)
		return
	var data := Paths.root()
	catalog = Catalog.open(data)
	if catalog.picture_library_status() != "active" or not session._prepare() or not session._prepare_np_r10():
		printerr("Cannot initialize the story and picture library.")
		return
	chapters = Catalog.FastData.document(Paths.flow_dir().path_join("chapter-directory-r01.json")).chapters
	root.add_child(stage)
	if _enabled("OT") and not _setup_ot(data):
		printerr("Cannot bind the original OT programs.")
		return
	if _enabled("OTV"):
		_otv(data)
	if _enabled("Prelude"):
		_prelude(data)
	if _enabled("NP"):
		_np()
	for pin: Dictionary in Catalog.FastData.document(Paths.manifest_path()).scenes:
		var id: String = pin.source + ":" + pin.scene
		if not _enabled(pin.source) or pin.source in ["Prelude", "OTV"] or not chapters.has(id):
			continue
		_scene(pin, id)
	stage.free()
	for id: String in chapters:
		var source := id.get_slice(":", 0)
		if not _enabled(source):
			continue
		if scanned.has(id):
			_count(source, "chapters")
		else:
			_fail(id, "unread_chapter")
	for source: String in CHAPTERS:
		if not _enabled(source):
			continue
		print(source, " ", JSON.stringify(stats.get(source, {})))
		if stats.get(source, {}).get("chapters") != CHAPTERS[source]:
			_fail(source, "chapter_count")
		for field: String in EXPECTED[source]:
			if stats.get(source, {}).get(field) != EXPECTED[source][field]:
				_fail(source, "coverage", field)
		# Missing legacy products can leave a valid native actor untouched.
		# Report that diagnostic separately and flag any increase.
		if stats.get(source, {}).get("legacy_miss", 0) > (187 if source == "OT" else 0):
			_fail(source, "new_legacy_misses")
	print("Layer audit chapters ", scanned.size(), " failures ", failed)
	if not failed:
		quit(0)


func _enabled(source: String) -> bool:
	return scope == "" or scope == source


func _count(source: String, field: String) -> void:
	var group: Dictionary = stats.get_or_add(source, {})
	group[field] = group.get(field, 0) + 1


func _fail(id: String, reason: String, step := "") -> void:
	failed += 1
	printerr("FAIL ", id, " ", step, " ", reason)


func _setup_ot(data: String) -> bool:
	if not caps.configure(data):
		return false
	var files := {"default": Program.FILE, "whole": Session.SessionCues.WholePlan.PROGRAM,
		"opening": "presentation-ot-opening-owner-program-v1.json",
		"inherited": "presentation-ot-inherited-owner-program-v1.json"}
	for mode: String in files:
		var program := Program.new()
		if not program.configure(data, {}, files[mode]):
			return false
		programs[mode] = program
	return true


func _scene(pin: Dictionary, id: String) -> void:
	var views := ["default"]
	if pin.source == "OT":
		for pair: Array in [["whole", session._cues.whole_plan], ["opening", session._cues.opening_plan],
				["inherited", session._cues.inherited_plan]]:
			if not pair[1].scene_pin(pin.scene).is_empty():
				views.append(pair[0])
	var replaced := _otr(pin.scene) if pin.source == "OTR" else {}
	for mode: String in views:
		var view: Variant = mode
		if mode in ["default", "whole"]:
			view = mode == "whole"
		var doc := session._load_target_scene(pin, view, false, Session.NP_R10_SHA if pin.source == "NP" else null)
		if doc.is_empty():
			_fail(id, "invalid_projection", mode)
			continue
		scanned[id] = true
		var seen := {}
		for a: Dictionary in doc.steps:
			var loc := {"source": pin.source, "scene": pin.scene, "step": a.id}
			match a.get("command", ""):
				"ot.stage_approx":
					_ot(loc, a, mode)
					seen[a.id] = true
				"ot.stage_visual":
					if a.args.get("op") == "actor":
						if not caps.resolve(loc, a, catalog).ok:
							_fail(id, "stage_actor", a.id)
						_count("OT", "stage_actor")
				"ot.chapter01_visual":
					if a.args.get("op") == "actor":
						var chapter = stage._chapter_visual()
						chapter._pending = {"layers": {}, "layouts": {}}
						if not chapter._actor(a.args, catalog, {}, false, {"scene": pin.scene, "site": a.origin.site}):
							_fail(id, "chapter_actor", a.id)
						_count("OT", "chapter_actor")
				"ota.chapter_visual":
					_ota(loc, a)
				"stage.sprite_show":
					var span: String = a.get("omit_legacy_if_stage_span", "")
					if a.get("omit_legacy_cue", false) or a.get("omit_legacy_if_stage_route", false) or replaced.has(a.id):
						_count(pin.source, "conditional_or_omitted")
					elif not span.is_empty():
						if span.begins_with("ot-approx:") and not seen.has(span):
							_fail(id, "unordered_span", a.id)
						_count(pin.source, "span")
					elif mode == "default" and views.size() > 1:
						_count(pin.source, "alternate_default")
					elif pin.source == "OTR" and session._otr_aya06.supersedes(loc, a):
						_count("OTR", "aya06")
					else:
						var row: Dictionary = catalog.find(loc, a.media, "image", a.get("native_dispatched", false))
						var tex: Texture2D = catalog.texture(catalog.descriptor(row))
						if tex == null and a.get("priority") != "production_fallback":
							_fail(id, "sprite_texture", a.id)
						_count(pin.source, "legacy_miss" if tex == null else "direct_sprite")


func _ot(loc: Dictionary, a: Dictionary, mode: String) -> void:
	var program: Program = programs["inherited" if a.has("ot_bridge_interval") else mode]
	var row: Dictionary = program._scene(loc.scene).get(a.id, {})
	if row.is_empty() or row.origin_site != a.origin.site or row.args != a.args:
		_fail("OT:" + loc.scene, "unknown_program", a.id)
		return
	for op: Dictionary in row.operations:
		if op.method not in ["actor", "portrait_effect", "portrait_zoom", "layer", "place", "clear_group", "copy_front_to_back"]:
			continue
		_count("OT", op.method)
		if op.method != "actor":
			continue
		var group := int(op.args.get("group", -1))
		var slot := int(op.args.get("slot", -1))
		var key: String = op.args.get("key", "")
		if group not in [0, 1] or slot not in range(6):
			_fail("OT:" + loc.scene, "invalid_slot", a.id)
		if key in ["", "0"]:
			_count("OT", "clear_actor")
			continue
		var bound := Pictures.bind_operation(catalog, loc.scene, row.origin_site, op)
		var asset: Dictionary = bound.get("bindings", {}).get(key, {})
		var req: Dictionary = asset.get("image_selection_request", {})
		var selection: Dictionary = catalog.picture_selection(req, {"original_site_admitted": true})
		if not bound.ok or selection.is_empty() or req.get("asset_key") != asset.get("asset_key"):
			_fail("OT:" + loc.scene, "actor_request", a.id)
			continue
		# Validate every use and placement. Reuse image decoding only when
		# the selected parts and their geometry agree.
		var shape: Dictionary = asset.get("geometry", {})
		var dimensions: Array = shape.get("native_size", [])
		var fingerprint := var_to_bytes([selection.rendition, shape, asset.asset_key])
		if not decoded.has(fingerprint):
			decoded[fingerprint] = catalog.texture(asset) != null
		if not decoded[fingerprint] or dimensions.size() != 2 or dimensions.min() <= 0 or shape.get("native_origin", []).size() != 2:
			_fail("OT:" + loc.scene, "actor_geometry_or_texture", a.id)
		_count("OT", "page_" + str(group))


func _ota(loc: Dictionary, a: Dictionary) -> void:
	var site: Dictionary = a.origin.site
	if site.get("opcode") == null or int(site.opcode) not in [73, 102]:
		return
	var opcode := int(site.opcode)
	var values := ota._values(a.args.get("parameters", []))
	# Probe each material call on independent pages. No synthetic incoming
	# actor bank is used as evidence about a preceding scene.
	var pages := [{"rows": {}}, {"rows": {}}]
	var result := Foreground.apply(pages, 0, int(site.offset), opcode, values, loc, a.args, catalog)
	if not result.get("ok"):
		_fail("OTA:" + loc.scene, result.get("status", "foreground"), a.id)
		return
	var target := 1 if opcode == 102 else int(values[3])
	var slot := str(int(values[0]))
	var rendered := Foreground.draw_rows(pages[target].rows)
	if values[1] is String and not values[1].is_empty():
		var row: Dictionary = rendered.get(slot, {})
		if row.is_empty() or row.rect[2] <= 0 or row.rect[3] <= 0 or row.opacity <= 0:
			_fail("OTA:" + loc.scene, "foreground_geometry", a.id)
		_count("OTA", "op" + str(opcode) + "_page_" + str(target))
	else:
		if rendered.has(slot):
			_fail("OTA:" + loc.scene, "foreground_clear", a.id)
		_count("OTA", "clears")


func _otr(scene: String) -> Dictionary:
	var live := OTR.new()
	var dispatch := OTRSpan.D.new(stage, OTRSpan.A.new(), catalog)
	var replaced := {}
	for p: Dictionary in session._otr_visual_live._scene(scene):
		for id: String in p.legacy_replacements_after_receipt:
			replaced[id] = true
		for row: Dictionary in p.source_records:
			if row.origin_site.native not in ["op73", "op103"]:
				continue
			if not row.get("resolver_request") is Dictionary:
				_count("OTR", "no_new_material")
				continue
			var src := live._source_row(row, {"_catalog": catalog}, p.get("aya_native", false))
			if src.is_empty() or dispatch._descriptor(src, "character_image").is_empty():
				_fail("OTR:" + scene, "actor_binding", str(row.origin_site.start))
			_count("OTR", row.origin_site.native)
	return replaced


func _otv(data: String) -> void:
	var host := OTV.Stage.new()
	host.hide()
	root.add_child(host)
	if not host.configure_full(data.path_join(OTV.STAGE_FILE), OTV.STAGE_SHA,
			data.path_join(OTV.ACTORS_FILE), OTV.ACTORS_SHA,
			data.path_join(OTV.ROUTE_FILE), OTV.ROUTE_SHA, catalog):
		_fail("OTV", "configure_full")
		host.free()
		return
	for scene: String in host._scenes:
		var id := "OTV:" + scene
		var checked := {}
		for task: Dictionary in host._scenes[scene].rows:
			if task.kind.begins_with("Character"):
				var key := "otv-character:" + scene + ":" + str(int(task.site.offset))
				var pin: Dictionary = host.actors._pins.get(key, {})
				if pin.is_empty() or pin.scene != scene or pin.row.kind != task.kind:
					_fail(id, "actor_task", task.id)
					continue
				_count("OTV", task.kind)
				var row: Dictionary = pin.row
				for child: Dictionary in row.children:
					if not child.has("pose_binding"):
						continue
					var pose: Dictionary = child.pose_binding
					if not host.actors._pose_available(pose, row, scene, checked) or host.actors._texture(pose, row, scene) == null:
						_fail(id, "actor_pose", task.id)
					_count("OTV", "poses")
			elif task.kind == "Sprite":
				for binding: Dictionary in task.bindings:
					if binding.role == "stage-sprite":
						if host._tex(binding, task, scene) == null:
							_fail(id, "sprite", task.id)
						_count("OTV", "sprites")
		scanned[id] = true
	host.free()


func _prelude(data: String) -> void:
	var pictures := Prelude.new()
	if not pictures.configure(data, catalog):
		_fail("Prelude", "configure")
		return
	for pin: Dictionary in pictures._pins.values():
		var id: String = "Prelude:" + pin.scene
		if not chapters.has(id):
			continue
		var doc := pictures._stage_scene(pin.scene, pin.source_sha256)
		if doc.is_empty():
			_fail(id, "stage")
			continue
		scanned[id] = true
		for call: Dictionary in doc.calls.values():
			if call.method not in ["actor_prepare", "actor_pose_cross"]:
				continue
			if not call.held.is_empty() or call.rows.size() != 1:
				_fail(id, "actor_call", call.step)
				continue
			var ctx := {"epoch": "audit", "visit_id": id, "operation_id": call.step,
				"source_sha256": pin.source_sha256, "raw_sha256": call.raw_sha256}
			if pictures._open_picture(call.rows[0], ctx).is_empty():
				_fail(id, call.method, call.step)
			_count("Prelude", call.method)


func _np() -> void:
	var media := NP.new()
	media.configure(catalog)
	for row: Dictionary in media._rows.values():
		if row.role not in ["bustshot", "bustshot_time_zone_mask", "synchronized_face_crop", "reused_bustshot_motion_source"]:
			continue
		_count("NP", row.role)
		if row.role == "reused_bustshot_motion_source":
			continue
		if row.role == "synchronized_face_crop":
			# These are the materials for conditional face crops. The
			# speaker and active portrait are chosen by the live NP owner.
			var sheet: Texture2D
			if media._original_expression.owns_material(row):
				var req: Dictionary = media._original_expression._request(row, row.role)
				if not req.is_empty():
					sheet = media._original_expression._sheet(req)
				_count("NP", "original_expression")
			else:
				var record: Dictionary = media.face_selection_record(row)
				if record.get("status") == "admitted_rendition":
					sheet = catalog.picture_selection_texture(record)
			if sheet == null:
				_fail("NP:" + str(row.scene), "face_sheet", str(row.use_id))
		elif media.texture(row) == null:
			_fail("NP:" + str(row.scene), row.role, str(row.use_id))
