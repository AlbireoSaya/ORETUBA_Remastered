extends SceneTree
## godot --headless --single-threaded-scene --audio-driver Dummy --path game --script ../tools/audit_story_background.gd -- --formal-data-root=/path/to/formal_data
## Requires the imported beta1 project and matching runtime data. Uses real
## image decoders. Reports background ownership at entry, not route playback.
## Optional --scope=OTA (or another source) restricts page restoration.
## --details includes the menu decisions and original predecessor per card.
const Paths := preload("res://formal/data_paths.gd")
const Store := preload("res://execution_store.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Presentation := preload("res://formal/presentation.gd")
const PreludePictures := preload("res://formal/prelude_original_pictures.gd")
const PreludeMark := preload("res://formal/prelude_chapter_bookmark.gd")
const ChapterAV := preload("res://formal/chapter_av_restore.gd")
const SavedOTV := preload("res://formal/otv_route_saved_stage.gd")
const Cleared := preload("res://formal/cleared_progress.gd")
const OtrVisual := preload("res://formal/otr_visual_live_session.gd")
const Rating := preload("res://formal/age_rating.gd")
# Directory cards, bank records, records selected by the full-clear profile,
# saved spare backgrounds. Native starts can take priority over a valid row.
const EXPECTED := {
	"OT": [388, 387, 387, 387], "OTR": [32, 32, 32, 6], "OTV": [27, 27, 27, 0],
	"OTA": [166, 162, 135, 154], "NP": [26, 26, 25, 0], "Prelude": [50, 46, 44, 46],
}

var menu := Menu.new()
var store := Store.new()
var host := Presentation.new()
var chapter := ChapterAV.new()
var prelude := PreludePictures.new()
var otr := OtrVisual.new()
var rating := Rating.new()
var otv
var stats := {}
var routes := {}
var groups := {}
var errors := {}
var failed := 0
var scope := ""
var details := false


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	quit(1)
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--scope="):
			scope = arg.trim_prefix("--scope=")
		elif arg == "--details":
			details = true
	if not scope.is_empty() and not EXPECTED.has(scope):
		printerr("Unknown source: ", scope)
		return
	var data := Paths.root()
	root.add_child(host)
	host.size = Vector2(1440, 1080)
	if not store.open_manifest(Paths.manifest_path(), Paths.text_root(), Menu.MANIFEST_SHA) \
			or not Menu.OTACompiled.read_index(data).get("ok") or not Menu.OTACompiled.active() \
			or not menu.configure(Paths.flow_dir(), data.path_join("prelude-chapters")) \
			or menu._bookmarks._entries.size() != 680 or not host.configure(data, true) \
			or host._catalog.picture_library_status() != "active" or not prelude.configure(data, host._catalog):
		printerr("Cannot open beta1 catalog, menu or bookmark data")
		return
	chapter.configure(data, false, true)
	host.set_paused(false)
	if not otr.configure(data, Menu.BookmarkBank.SCENE_TREE) or not rating.configure(data):
		printerr("Cannot open OTR stage programs or content ratings")
		return
	var dialog := Control.new()
	root.add_child(dialog)
	if scope in ["", "OTV"]:
		var binding := host.open_otv_source_route(dialog, data)
		if binding.is_empty():
			printerr("Cannot open OTV stage")
			return
		otv = binding.view.stage_pilot
	_check_routes()
	for id: String in routes:
		var source := id.get_slice(":", 0)
		if not scope.is_empty() and scope != source:
			continue
		var counters: Dictionary = stats.get_or_add(source, {})
		_count(counters, "chapters")
		_count(counters, "menu_" + routes[id].get("cleared", "unavailable"))
		if rating.chapter_locked(id):
			_count(counters, "rating_locked")
		if not menu._bookmarks._entries.has(id):
			if details:
				print("No stored page ", id, " ", JSON.stringify(routes[id]))
			continue
		var directory := menu._directory
		var ticket := menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
		var row: Dictionary = menu._bookmarks._entries[id]
		var branch: String = "cleared" if routes[id].get("cleared") == row.kind else \
				("conditional" if row.kind in routes[id].values() else "superseded")
		groups[id] = branch
		_count(counters, "bank")
		_count(counters, "bank_" + branch)
		if not ticket.has(row.kind):
			_error(id, "decode")
			continue
		_count(counters, row.position)
		if details:
			var prev: Dictionary = ticket.get("bookmark", {}).get("runtime", {}).get("stage_entry_context", {}).get("previous", {})
			print("Entry ", id, " ", branch, " ", JSON.stringify(routes[id]), " predecessor=", prev.get("scene", "-"))
		if source == "Prelude":
			_prelude(id, ticket.prelude_checkpoint, counters)
		else:
			_restore(id, ticket.bookmark, counters)
	for source: String in stats:
		var counts: Dictionary = stats[source]
		print(source, " ", JSON.stringify(counts))
		if [counts.chapters, counts.bank, counts.bank_cleared, _pages(counts, "spare")] != EXPECTED[source] \
				or _pages(counts, "front") + counts.get("no_saved_front", 0) != counts.bank:
			_error(source, "incomplete page coverage")
	print("Checked ", groups.size(), " bookmarks, failures=", failed, " ", JSON.stringify(errors))
	host.free()
	dialog.free()
	if not failed and (groups.size() == 680 if scope.is_empty() else stats.has(scope)):
		quit(0)


func _check_routes() -> void:
	# 24 without 253 selects the original additional epilogue. Setting all
	# words in that profile would conceal its precedence over the gallery.
	var profiles := {"cleared": Cleared.apply_to({}), "fresh": {}, "epilogue": {"side_ota": {"24": 1}}}
	for name: String in profiles:
		var profile: Dictionary = profiles[name]
		for row: Dictionary in menu.listing(store, profile):
			var modes: Dictionary = routes.get_or_add(row.id, {})
			if modes.has(name) or (name == "cleared" and not row.available):
				_error(row.id, "invalid directory")
			modes[name] = row.kind
			if row.available:
				var choice := menu.selection(row.id, store, profile)
				if not choice.available or choice.kind != row.kind:
					_error(row.id, "selection")
	if routes.size() != 689 or routes.get("OTA:54_1") != \
			{"cleared": "ota_gallery", "fresh": "bookmark", "epilogue": "flow_entry"}:
		_error("menu", "incomplete directory or epilogue precedence")


func _pages(counts: Dictionary, page: String) -> int:
	return counts.get(page + "_image", 0) + counts.get(page + "_missing", 0) + counts.get(page + "_solid", 0)


func _count(counts: Dictionary, kind: String) -> void:
	counts[kind] = counts.get(kind, 0) + 1


func _error(id: String, reason: String) -> void:
	failed += 1
	var branch: String = groups.get(id, "directory")
	_count(errors, branch + "/" + reason.get_slice(" ", 0))
	printerr("FAIL ", id, " ", reason, " ", branch)


func _picture(id: String, counts: Dictionary, page: String, texture: Texture2D, asset: Dictionary) -> void:
	if texture == null or texture.get_width() <= 0 or texture.get_height() <= 0:
		_count(counts, page + "_missing")
		_error(id, page + " " + str(asset.get("asset_key", "legacy")))
	else:
		_count(counts, page + ("_solid" if asset.has("solid_color") else "_image"))


func _prelude(id: String, checkpoint: Dictionary, counts: Dictionary) -> void:
	var context := {"epoch": "audit", "visit_id": id, "operation_id": "audit/cold"}
	var pages := PreludeMark.prepare_stage(checkpoint.stage, prelude, context)
	if pages.size() != 2:
		_error(id, "prelude pages")
		return
	for index: int in 2:
		var page := "front" if index == checkpoint.stage.front else "spare"
		var bg: Dictionary = pages[index].background
		if bg.has("solid"):
			_count(counts, page + "_solid")
		else:
			_picture(id, counts, page, bg.get("texture"), bg)


func _restore(id: String, mark: Dictionary, counts: Dictionary) -> void:
	var runtime: Dictionary = mark.runtime
	var ref: Dictionary = runtime.reference.merged({"epoch": runtime.epoch, "visit_id": runtime.visit_id})
	var guard := host.prepare_source_picture_bookmark(runtime, mark.presentation)
	if guard.has("failure") or not host.preflight_ot_picture_restore(runtime, guard.presentation).is_empty():
		_error(id, "preflight")
		return
	var visual: Dictionary = guard.presentation
	var ot: Dictionary = runtime.state.get("ot", {})
	var source_chapter: Dictionary = ot.get("chapter01", {})
	if not source_chapter.has("contract") or source_chapter.get("legacy_restore", false):
		visual = chapter.repair(visual, ref, ot.get("flags", {}))
	var prepared := host._prepare_restore_value(visual, ref)
	if prepared.is_empty():
		_error(id, "prepare")
		return
	var state: Dictionary = prepared.value
	var stage = host._stage
	stage.clear()
	stage.restore(prepared.stage, host._catalog, ref)
	if ref.source == "OTR":
		# Some Aya bookmarks reconstruct the displayed page from the admitted
		# source program after the common stage restore.
		var visit := otr.bookmark_visit(runtime, "audit")
		host.recover_aya_native_front(otr.route_opening_for_restore(ref, visit))
	if not state.get("ota_visual", {}).is_empty():
		if not prepared.stage.get("background", {}).is_empty():
			_picture(id, counts, "common", stage._background.texture, prepared.stage.background.asset)
		var owner = host._ota_stage()
		owner.restore(state.ota_visual, host._catalog, ref)
		for index: int in 2:
			var page := "front" if index == owner._front else "spare"
			var bg: Dictionary = state.ota_visual.pages[index].background
			if bg.is_empty():
				if owner._backgrounds[index].texture != null or owner._solids[index].color != state.ota_visual.pages[index].color:
					_error(id, "solid page changed")
				_count(counts, page + "_solid")
			else:
				_picture(id, counts, page, owner._backgrounds[index].texture, bg)
		owner.clear()
	elif state.has("np_r10_visual"):
		var np = host._np_r10
		if not np.restore(state.np_r10_visual):
			_error(id, "NP stage")
			return
		var bg: Dictionary = state.np_r10_visual.background
		if bg.get("row", {}).is_empty() and bg.has("color"):
			_count(counts, "front_solid")
		else:
			_picture(id, counts, "front", np._background_image.texture, bg.row)
		np.reset()
	elif state.has("otv_source_stage"):
		_otv(id, counts, runtime, state.otv_source_stage)
	elif ref.source == "OTA" and prepared.stage.get("background", {}).is_empty() and runtime.entry_pending:
		_count(counts, "no_saved_front")
	else:
		_picture(id, counts, "front", stage._background.texture, stage._background_data.get("asset", {}))
		var pending: Dictionary = prepared.stage.get("chapter01", {}).get("pending", {}).get("background", {})
		if not pending.is_empty():
			var live: Dictionary = stage._chapter01._pending.get("background", {}).get("asset", {})
			_picture(id, counts, "spare", stage._background_texture(live, host._catalog), pending.asset)
		_transitions(id, counts, prepared.stage, ref)


func _transitions(id: String, counts: Dictionary, saved: Dictionary, ref: Dictionary) -> void:
	var stage = host._stage
	if not saved.get("chapter01", {}).get("prior", {}).get("background", {}).is_empty():
		var prior: Dictionary = stage._chapter01._prior.get("background", {}).get("asset", {})
		_picture(id, counts, "prior", stage._background_texture(prior, host._catalog), prior)
	if saved.get("ot_approx_stage", {}).get("transition", {}).get("active", {}).is_empty():
		return
	# The transition adapter checks the physical file or native request in
	# addition to the catalog lookup. A failed restore can silently retain
	# the previous (sometimes black) surface. Check both source frames even
	# when the adapter has already discarded this transition.
	var transition = stage._ot_approx_host.transition
	var active: Dictionary = transition.active
	var before := failed
	if active.is_empty():
		var migrated: Dictionary = host._catalog.restore_miy_stage(saved, ref)
		var prepared: Dictionary = host._catalog.prepare_platform_stage_restore(migrated, ref.source)
		active = prepared.ot_approx_stage.transition.active
	for key: String in ["old_frame", "new_frame"]:
		var asset: Dictionary = active[key].background.asset
		_picture(id, counts, key, transition._asset_texture(asset, host._catalog), asset)
	if transition.active.is_empty() and failed == before:
		if active.scope.scene == ref.scene and active.scope.visit_id == ref.visit_id:
			_error(id, "active transition lost")
		else:
			_count(counts, "retired_transition")


func _otv(id: String, counts: Dictionary, runtime: Dictionary, state: Dictionary) -> void:
	otv.clear()
	var ref := {"scene": state.scene, "epoch": state.epoch, "visit_id": state.visit_id}
	if not SavedOTV.matches(state, runtime) or not SavedOTV.restore(otv, state, ref, {}):
		_error(id, "OTV stage")
		return
	if state.front.is_empty() and id == "OTV:M01_01":
		_count(counts, "no_saved_front")
		return
	if state.front.size() != 1 or not state.spare.is_empty():
		_error(id, "OTV pages")
		return
	for slot: String in state.front:
		var origin: Dictionary = state.front[slot].origin
		if origin.key != "CG.cpk::BG_BLACK.png":
			_error(id, "OTV source head")
		_picture(id, counts, "front", otv._front_rows[slot].node.texture, origin)
