extends SceneTree
## godot --headless --single-threaded-scene --audio-driver Dummy --path game --script ../tools/audit_continuous_background.gd -- --formal-data-root=/path/to/formal_data
## Use the imported beta1 data. Inspect the route graph, projected actions and
## real image decoders without driving a player, changing flags or loading saves.
## --details lists legacy lookups and unadmitted index rows separately. Neither
## establishes which page a player saw. The atlas check validates endpoints,
## not flag histories, predecessor receipts, animation or save restoration.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Prelude := preload("res://formal/prelude_original_pictures.gd")
const NP := preload("res://formal/np_r10_media_access.gd")
const OTA := preload("res://formal/ota_original_stage.gd")
const OTV := preload("res://formal/otv_route_owner.gd")
const Carry := preload("res://formal/ot_stage_carry.gd")
const ROLES := {
	"OT": ["background", "named_cg_or_overlay", "transition_mask", "credits_background"],
	"OTA": ["background_image", "named_scene_image", "transition_rule"],
	"OTR": ["background_image", "rule_mask", "numbered_background_variant"],
	"NP": ["scene_main", "scene_wipe", "draw_bg", "ending_scene"],
	"OTV": ["stage-background", "staged-picture", "stage-sprite", "transition-rule-mask"],
	"Prelude": ["bg_prepare", "shot_named", "cross", "shot_numbered", "background_absolute", "background_paper", "background_pan_motion"],
}
# Pin the beta1 workload so an empty stage, missing projection or skipped
# source cannot pass just because its remaining calls still decode.
const COVERAGE := {
	"OT": {"background": 2271, "named_cg_or_overlay": 748, "transition_mask": 1590,
		"program_rows_default": 43518, "program_rows_whole": 2808, "program_rows_opening": 266,
		"program_rows_inherited": 1334, "program_bindings": 5938, "chapter_background": 18, "prepared_haze": 1,
		"entry_strict": 7, "entry_settled_state_repair": 7, "carry_edges": 7, "stage_pairs": 17, "cg_pairs": 32},
	"OTA": {"program_background_image": 1030, "program_named_scene_image": 287, "program_transition_rule": 537},
	"OTR": {"paired_programs": 97, "source_segments": 1629, "source_backgrounds": 210, "prepared_crosses": 4},
	"NP": {"scene_main": 121, "scene_wipe": 59, "draw_bg": 2},
	"OTV": {"source_tasks": 2222, "stage-background": 143, "staged-picture": 92, "transition-rule-mask": 25},
	"Prelude": {"bg_prepare": 173, "shot_named": 328, "shot_numbered": 206, "cross": 168, "background_paper": 8},
}
# Count pre-existing misses separately for each fallback path. A suppressed
# legacy lookup can fail while a verified original page remains on stage.
const LEGACY_LIMITS := {
	"OT": {"direct": 28, "alternate": 115, "span": 1888, "stage_route": 15},
	"OTR": {"live_segment": 38},
}
const CHAPTER_COUNTS := {"OT": 388, "OTA": 171, "OTR": 32, "OTV": 27, "NP": 26, "Prelude": 55}

const Entry := preload("res://formal/ot_stage_entry.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Span := preload("res://formal/ot_stage_span.gd")
const CGSpan := preload("res://formal/ot_stage_cg_span.gd")
const OTRSpan := preload("res://formal/otr_stage_span.gd")
var capabilities := preload("res://formal/ot_stage_capabilities.gd").new()
var stage := Stage.new()
var session := Session.new()
var catalog
var stats := {}
var failed := 0
var verbose := false
var decoded := {}
var chapters := {}
var scanned := {}
var carry_ids := {}
var otv_scenes := {}
var programs := {}
var ota := OTA.new(null)


func _initialize() -> void:
	call_deferred("_run")


func _finalize() -> void:
	Catalog.FastArt.release()


func _run() -> void:
	quit(1)
	verbose = "--details" in OS.get_cmdline_user_args()
	var data := Paths.root()
	catalog = Catalog.open(data)
	if not catalog.error.is_empty() or catalog.picture_library_status() != "active" \
			or not session._prepare() or not session._prepare_np_r10():
		printerr("Cannot open the installed story or its picture library.")
		return
	ota._catalog = catalog
	root.add_child(stage)
	var manifest: Dictionary = Catalog.FastData.document(Paths.manifest_path())
	if not _routes(manifest) or not _prepare_programs(data) or not _boundaries(data) or not _otv(data):
		printerr("Cannot validate the route, program or stage inputs.")
		return
	_prelude(data)
	_library()
	for pin: Dictionary in manifest.scenes:
		var id: String = pin.source + ":" + pin.scene
		if not chapters.has(id):
			_count(pin.source, "non_chapter_manifest_rows")
			continue
		_scan_scene(id, pin)
	stage.free()
	Catalog.FastArt.release()
	var counts := {}
	for id: String in chapters:
		if not scanned.has(id):
			_fail(id, "unread_chapter")
			continue
		var source := id.get_slice(":", 0)
		counts[source] = counts.get(source, 0) + 1
	for source: String in ROLES:
		for key: String in COVERAGE[source]:
			if stats.get(source, {}).get(key, 0) != COVERAGE[source][key]:
				_fail(source, "coverage_mismatch", key)
		print(source, " ", JSON.stringify(stats.get(source, {})))
	print("Scanned chapters ", JSON.stringify(counts), " cached renditions ", decoded.size(), " failures ", failed)
	if not failed and counts == CHAPTER_COUNTS and catalog.picture_library_status() == "active":
		quit(0)


func _count(source: String, key: String, amount := 1) -> void:
	var group: Dictionary = stats.get_or_add(source, {})
	group[key] = group.get(key, 0) + amount


func _fail(id: String, reason: String, step := "") -> void:
	failed += 1
	printerr("FAIL ", id, " ", step, " ", reason)


func _routes(manifest: Dictionary) -> bool:
	var flow := Paths.flow_dir()
	var atlas: Dictionary = Catalog.FastData.document(flow.path_join("route-atlas-r01.json"))
	var directory: Dictionary = Catalog.FastData.document(flow.path_join("chapter-directory-r01.json"))
	if atlas.get("source_execution_tree_sha256") != manifest.get("scene_tree_sha256"):
		return false
	chapters = directory.chapters
	var nodes := {}
	var edges := {}
	for view: Dictionary in atlas.views:
		for section: Dictionary in view.sections:
			for node: Dictionary in section.nodes:
				if not chapters.has(node.node_id):
					return false
				nodes[node.node_id] = true
			for edge: Dictionary in section.edges:
				edges[[edge.from, edge.to, edge.kind]] = true
	for edge: Array in edges:
		if not nodes.has(edge[0]) or not nodes.has(edge[1]):
			return false
		var source: String = edge[0].get_slice(":", 0)
		_count(source, "edges_" + edge[2])
		if not edge[1].begins_with(source + ":"):
			_count(source, "cross_source")
	print("Atlas nodes ", nodes.size(), " edges ", edges.size(), " additional chapters ", chapters.size() - nodes.size())
	return nodes.size() == 689 and edges.size() == 738


func _prepare_programs(data: String) -> bool:
	var carry := Carry.new()
	if not carry.configure(data):
		return false
	for edge: Dictionary in carry._edges:
		for action: String in edge.retain_ids:
			carry_ids[action] = true
	_count("OT", "carry_edges", carry._edges.size())
	var files := {"default": Program.FILE, "whole": Session.SessionCues.WholePlan.PROGRAM,
		"opening": "presentation-ot-opening-owner-program-v1.json",
		"inherited": "presentation-ot-inherited-owner-program-v1.json"}
	for mode: String in files:
		var program := Program.new()
		if not program.configure(data, {}, files[mode]):
			printerr(mode, " ", program.last_error)
			return false
		programs[mode] = program
	return true


func _otv(data: String) -> bool:
	var owner := OTV.Stage.new()
	owner.hide()
	root.add_child(owner)
	if not owner.configure_full(data.path_join(OTV.STAGE_FILE), OTV.STAGE_SHA,
			data.path_join(OTV.ACTORS_FILE), OTV.ACTORS_SHA,
			data.path_join(OTV.ROUTE_FILE), OTV.ROUTE_SHA, catalog):
		owner.free()
		return false
	for scene: String in owner._scenes:
		var id := "OTV:" + scene
		if not chapters.has(id):
			_fail(id, "unknown_stage_scene")
		otv_scenes[scene] = true
		for row: Dictionary in owner._scenes[scene].rows:
			_count("OTV", "source_tasks")
			if row.kind == "FadeOut" and row.fields_first_occurrence.get("SpriteDelete") == 1:
				_count("OTV", "fade_and_clear")
			for binding: Dictionary in row.bindings:
				if binding.get("role") not in ROLES.OTV:
					continue
				_count("OTV", binding.role)
				if binding.asset_key.ends_with("::BG_BLACK.png"):
					_count("OTV", "explicit_black")
				if owner._tex(binding, row, scene) == null:
					_fail(id, binding.role, row.id)
	owner.free()
	return otv_scenes.size() == CHAPTER_COUNTS.OTV


func _prelude(data: String) -> void:
	var pictures := Prelude.new()
	if not pictures.configure(data, catalog):
		_fail("Prelude", "invalid_stage_admission")
		return
	for pin: Dictionary in pictures._pins.values():
		var id: String = "Prelude:" + pin.scene
		if not chapters.has(id):
			_count("Prelude", "non_chapter_references")
			continue
		var doc := pictures._stage_scene(pin.scene, pin.source_sha256)
		if doc.is_empty():
			_fail(id, "unread_stage")
			continue
		scanned[id] = true
		for call: Dictionary in doc.calls.values():
			if call.method not in ROLES.Prelude:
				continue
			if not call.held.is_empty():
				_fail(id, "held_stage_call", call.step)
			if call.has("active_only"):
				_count("Prelude", "reuse")
			for row: Dictionary in call.rows:
				_count("Prelude", call.method)
				var ctx := {"epoch": "audit", "visit_id": id, "operation_id": call.step,
					"source_sha256": pin.source_sha256, "raw_sha256": call.raw_sha256}
				if pictures._open_picture(row, ctx).is_empty():
					_fail(id, call.method, call.step)


func _library() -> void:
	var np := NP.new()
	np.configure(catalog)
	for pin: Dictionary in catalog._pictures._scene_pins.values():
		var source: String = pin.source
		if source in ["Prelude", "OTV"]:
			continue
		var id: String = source + ":" + pin.scene
		var rows: Dictionary = catalog._pictures._scene_rows(source, pin.scene)
		if rows.size() != pin.rows:
			_fail(id, "incomplete_picture_index")
		for row: Dictionary in rows.values():
			var req: Dictionary = row.request
			if req.role not in ROLES[source]:
				continue
			if not chapters.has(id):
				_count(source, "non_chapter_requests")
				continue
			if row.status not in ["admitted_rendition", "approved_original_only"]:
				# This branch uses the sealed refusal plan and four original
				# prepare/cross pairs instead of the normal selection table.
				if not Session.Refusal.owns(pin):
					_fail(id, "unexpected_unadmitted_" + req.role, str(req.site))
				_count(source, "not_admitted_" + req.role)
				if verbose:
					print("NOT_ADMITTED ", id, " ", req.role, " ", req.site)
				continue
			_count(source, req.role)
			var selected: Dictionary = catalog.picture_selection(req, {"original_site_admitted": true})
			if selected.is_empty():
				_fail(id, "selection_" + req.role, str(req.site))
				continue
			if source == "NP":
				var material := np.material(int(req.use_id))
				if np._picture_request(material) != req or np.texture(material) == null:
					_fail(id, "r10_material", str(req.site))
			elif not _decodes(selected):
				_fail(id, "decode_" + req.role, str(req.site))


func _decodes(selected: Dictionary) -> bool:
	# The site and gate are checked for every call. Only share a decode
	# when the parts, composition and sampling window all match.
	var key := var_to_bytes([selected.rendition, selected.get("composition"),
		selected.get("platform_native_view"), selected.get("cross_name_native_view"), selected.get("solid_source_view")])
	if not decoded.has(key):
		decoded[key] = catalog.picture_selection_texture(selected) != null
	return decoded[key]


func _boundaries(data: String) -> bool:
	var entry := Entry.new()
	var span := Span.new()
	var cg := CGSpan.new()
	var otr := OTRSpan.new()
	if not entry.configure(data) or not capabilities.configure(data) or not span.configure(data) \
			or not cg.configure(data) or not otr.configure(data):
		return false
	for scene: String in entry._scenes:
		for edge: Dictionary in entry._scenes[scene].edges:
			_count("OT", "entry_" + edge.get("mode", "strict"))
			if edge.get("mode") != "settled_state_repair":
				continue
			var selected := Pictures.settled_entry_edge(catalog, edge)
			if not selected.ok or not entry._preflight(selected.edge.front, catalog) or not entry._preflight(selected.edge.spare, catalog):
				_fail("OT:" + scene, "entry_background", edge.previous.scene)
	for bank in [span, cg]:
		for scene: String in bank._scenes:
			for pair: Dictionary in bank._scenes[scene].values():
				_count("OT", "cg_pairs" if bank == cg else "stage_pairs")
				for member: Dictionary in [pair.shot, pair.wait]:
					var location := {"source": "OT", "scene": scene, "step": member.id}
					if not bank._caps.resolve(location, span._action(member), catalog).ok:
						_fail("OT:" + scene, "span_binding", member.id)
	for row: Dictionary in otr.rows.values():
		_count("OTR", "paired_programs")
		if not otr._media_ok(catalog, row):
			_fail("OTR:" + row.scene, "span_media", row.id)
	return true


func _otr_live(scene: String) -> Dictionary:
	var replaced := {}
	var live := preload("res://formal/otr_visual_live_presentation.gd").new()
	var dispatch := OTRSpan.D.new(stage, OTRSpan.A.new(), catalog)
	for segment: Dictionary in session._otr_visual_live._scene(scene):
		_count("OTR", "source_segments")
		for key: String in segment.legacy_replacements_after_receipt:
			replaced[key] = true
		for row: Dictionary in segment.source_records:
			match row.origin_site.native:
				"op35", "op102":
					_count("OTR", "source_backgrounds")
					var prepared := live._source_row(row, {"_catalog": catalog}, segment.get("aya_native", false))
					if prepared.is_empty() or dispatch._descriptor(prepared, "background_image").is_empty():
						_fail("OTR:" + scene, "live_binding", str(row.origin_site.start))
				"op98":
					_count("OTR", "fade_to_black")
	return replaced


func _chapter_picture(location: Dictionary, action: Dictionary) -> void:
	var args: Dictionary = action.args
	if args.get("op") not in ["haze_begin", "prepare", "shot"] or args.has("chapter_pc"):
		return
	var scope := {"scene": location.scene, "site": action.origin.site}
	if args.has("color"):
		_count("OT", "solid_fill")
	elif stage._chapter_visual()._background(args, catalog, {}, false, scope).is_empty():
		_fail("OT:" + location.scene, "chapter_background", action.id)
	else:
		_count("OT", "chapter_background")


func _scan_scene(id: String, pin: Dictionary) -> void:
	var source: String = pin.source
	var alternate := ""
	if source == "OT":
		for pair: Array in [["whole", session._cues.whole_plan], ["opening", session._cues.opening_plan],
				["inherited", session._cues.inherited_plan]]:
			var proof: Dictionary = pair[1].scene_pin(pin.scene)
			if not proof.is_empty():
				alternate = pair[0]
				_check_alternate(id, pin.scene, alternate, proof)
	var replaced := _otr_live(pin.scene) if source == "OTR" else {}
	for mode: String in (["default"] if alternate.is_empty() else ["default", alternate]):
		var view: Variant = mode
		if mode in ["default", "whole"]:
			view = mode == "whole"
		var doc := session._load_target_scene(pin, view, false, Session.NP_R10_SHA if source == "NP" else null)
		if doc.is_empty():
			_fail(id, "invalid_projection_" + mode)
			continue
		scanned[id] = true
		_count(source, "view_" + mode)
		var pending := {}
		var seen_line := false
		for step: Dictionary in doc.steps:
			if step.kind == "line":
				seen_line = true
				_count(source, "lines_" + mode)
			for action: Dictionary in step.get("actions", [step]):
				var cmd: String = action.get("command", "")
				var location := {"source": source, "scene": pin.scene, "step": action.id}
				match cmd:
					"ot.chapter01_visual":
						_chapter_picture(location, action)
						# Chapter01Visual consumes the same generic spare in
						# haze_begin. A different source group stays pending.
						if not pending.is_empty() and action.args.get("op") == "haze_begin" \
								and action.args.get("group") == 1 and pending.args.get("source_group") == 1:
							_count(source, "prepared_haze")
							pending = {}
					"ot.stage_visual":
						if not capabilities.resolve(location, action, catalog).ok:
							_fail(id, "stage_visual", action.id)
					"ot.stage_approx":
						_ot_program(location, action, mode)
					"ota.chapter_visual":
						_ota_resource(location, action)
					"stage.background", "background.draw", "background.prepare":
						_legacy(location, action, mode, alternate, replaced, seen_line)
						if cmd == "background.prepare":
							if not pending.is_empty():
								_fail(id, "overwritten_prepared_background", pending.id)
							pending = action
					"stage.fade":
						_count(source, "stage_fades")
					"transition.cross":
						if pending.is_empty():
							_fail(id, "unpaired_transition", action.id)
						_count(source, "prepared_crosses")
						pending = {}
		if not pending.is_empty():
			_fail(id, "unused_prepared_background", mode)


func _check_alternate(id: String, scene: String, mode: String, pin: Dictionary) -> void:
	# Only test the media preflight, not the predecessor receipt. G864=1
	# leaves the prelude enabled and requires no fabricated prior state.
	var flags := {"905": 0, "864": 1, "892": 0}
	var program: Program = programs[mode]
	var result := program.preflight_whole(scene, pin, flags, catalog) if mode == "whole" \
		else program.preflight_inherited(scene, pin, flags, catalog)
	if not result.ok:
		_fail(id, "preflight_" + mode + "_" + str(result.get("reason", "rejected")))
	else:
		_count("OT", "alternate_bindings", result.checked_bindings)


func _ot_program(location: Dictionary, action: Dictionary, mode: String) -> void:
	var program: Program = programs["inherited" if action.has("ot_bridge_interval") else mode]
	var row: Dictionary = program._scene(location.scene).get(action.id, {})
	var id: String = "OT:" + location.scene
	if row.is_empty() or row.origin_site != action.origin.site or row.args != action.args:
		_fail(id, "unbound_program_" + mode, action.id)
		return
	_count("OT", "program_rows_" + mode)
	for op: Dictionary in row.operations:
		if op.method in ["actor", "portrait_effect", "portrait_zoom"]:
			continue
		if op.method in ["clear_group", "copy_front_to_back", "dynamic_background_prepare", "transition"]:
			_count("OT", op.method)
		if op.get("bindings", {}).is_empty():
			continue
		var bound := Pictures.bind_operation(catalog, location.scene, row.origin_site, op)
		if not bound.ok:
			_fail(id, bound.status, action.id)
			continue
		for asset: Dictionary in bound.bindings.values():
			var req: Dictionary = asset.get("image_selection_request", {})
			var selection: Dictionary = catalog.picture_selection(req, {"original_site_admitted": true})
			if selection.is_empty() or not _decodes(selection):
				_fail(id, "missing_program_picture", action.id)
			_count("OT", "program_bindings")


func _ota_resource(location: Dictionary, action: Dictionary) -> void:
	var site: Dictionary = action.origin.site
	if site.get("opcode") == null:
		return
	var opcode := int(site.opcode)
	if opcode == 35:
		_count("OTA", "solid_fill")
	var roles := []
	if opcode == 34:
		roles.append("background_image")
	if opcode in [99, 100, 101]:
		roles.append("named_scene_image")
	if opcode in [94, 100]:
		roles.append("transition_rule")
	for role: String in roles:
		if ota._resource(location, action.args, role).is_empty():
			_fail("OTA:" + location.scene, "unbound_" + role, action.id)
		_count("OTA", "program_" + role)


func _legacy(location: Dictionary, action: Dictionary, mode: String, alternate: String,
		replaced: Dictionary, seen_line: bool) -> void:
	var source: String = location.source
	var id: String = source + ":" + location.scene
	if action.get("omit_legacy_cue") == true or otv_scenes.has(location.scene) and source == "OTV" \
			or source == "OTR" and session._otr_aya06.supersedes(location, action):
		_count(source, "omitted_legacy")
		return
	var reason := "direct"
	if action.has("omit_legacy_if_stage_span"):
		reason = "span"
	elif action.has("omit_legacy_if_stage_route"):
		reason = "stage_route"
	elif replaced.has(action.id):
		reason = "live_segment"
	elif carry_ids.has(action.id):
		reason = "retained"
	elif mode == "default" and not alternate.is_empty():
		reason = "alternate"
	elif action.args.get("if_background_blank", false):
		reason = "if_blank"
	if not seen_line:
		_count(source, "initial_" + reason)
	var media: Dictionary = action.get("media", {})
	if media.get("product_asset", "").ends_with("/bg__bg_black.jpg"):
		_count(source, "legacy_black")
	var row: Dictionary = catalog.find(location, media, "image", action.get("native_dispatched", false))
	var asset: Dictionary = catalog.descriptor(row)
	var available: bool = catalog.texture(asset) != null
	_count(source, reason + ("_resolved" if available else "_unresolved"))
	if not available and verbose:
		print("UNRESOLVED ", id, " ", mode, " ", action.id, " ", reason)
	if not available:
		var limit: int = LEGACY_LIMITS.get(source, {}).get(reason, 0)
		if action.get("priority") != "production_fallback" or row.get("reason") != "explicit_product_fallback" \
				or stats[source][reason + "_unresolved"] > limit or (reason == "direct" and not seen_line):
			_fail(id, "unavailable_" + reason + "_image", action.id)
