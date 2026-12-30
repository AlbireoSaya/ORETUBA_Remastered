extends SceneTree
## godot --headless --path game --script ../tools/test_chapter_bookmarks.gd -- --formal-data-root=/absolute/path/to/formal_data
## Requires the beta1 data directory and its sibling WinglessStory.wdb.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Pictures := preload("res://formal/unified_picture_store.gd")
const Compare := preload("res://formal/chapter_missing_pictures.gd")

# Keep the reviewed scope independent of the repair table. The visual program
# and the picture library below supply the expected actors and request IDs.
const SCENES := [
	"s01_04f1", "s01_04f2", "s01_08c1", "s01_08c2", "s01_08c3", "s01_08c4",
	"s01_09c1", "s01_09c2", "s01_09c3", "s01_12c1", "s01_12c2", "s01_12d",
	"s01_13c1", "s01_13c2", "s01_13e", "s02_03c", "s02_03d", "s02_03g1",
	"s02_03g4", "s02_05f1", "s02_05f2", "s02_05g", "s02_06c1", "s02_06c2",
	"s02_06d", "s02_07b", "s02_09g1", "s02_09g2", "s02_10d1", "s03_03c1",
	"s03_03c2", "s03_03j1", "s03_03j2", "s03_03k", "s03_05d1", "s03_05d2",
]
# Independently identify the affected pages and their source picture calls.
const BACKGROUNDS := {
	"OT:s01_01a.sob": [628, "ef05a"], "OT:s01_02a.sob": [628, "ef05a"],
	"OT:s01_08d3.sob": [31048, "miy03"],
	"OT:s01_14g1.sob": [3900, "bg36a"], "OT:s01_14i.sob": [3900, "bg36a"],
	"OT:s02_05b.sob": [12520, "hiy05"], "OT:s02_05c.sob": [12520, "hiy05"],
	"OT:s02_09d1.sob": [13600, "hiy01"],
	"OT:s03_03j2.sob": [39048, "bg16b"],
	"OT:s03_21b.sob": [26520, "bg25"],
	"OT:s04_06j1.sob": [15744, "bg70"], "OT:s04_06j2.sob": [15744, "bg70"],
	"OT:s02_10a.sob": [748, "ef05b"],
}
# The menu gives original entries precedence over three valid bank rows.
const ORIGINAL := {"OTA:50_1": "flow_entry", "Prelude:p01_01a.sob": "prelude", "Prelude:p04_01a.sob": "prelude"}

const INHERITED := ["OT:s01_14j1.sob", "OT:s03_21b.sob"]
# Independent expected initial sampling offsets, in source pixels.
const ORIGINS := {
	"OT:s01_05b.sob":[0,600], "OT:s01_07b.sob":[0,600], "OT:s01_07f.sob":[0,600],
	"OT:s02_03i.sob":[0,600], "OT:s02_05a.sob":[0,600], "OT:s02_12a.sob":[0,600],
	"OT:s02_13a.sob":[0,600], "OT:s04_06l.sob":[400,0], "OT:s04_08c.sob":[0,200],
	"OT:s04_21b.sob":[0,600], "OT:s04_22a.sob":[0,600], "OT:s04_22b.sob":[400,0],
}

var menu := Menu.new()
var program := Program.new()
var pictures := Pictures.new()
var removed := [0, 0]
var actors := [0, 0]
var changed := 0
var backgrounds := 0
var origins := 0
var inherited := 0
var unchanged := 0


func _initialize() -> void:
	quit(1)
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or menu._bookmarks._entries.size() != 680:
		printerr("Cannot load beta1 chapter directory and bookmark bank at ", Paths.root())
		return
	pictures.configure(Paths.root())
	if pictures.status() != "active" or not program.configure(Paths.root()):
		printerr("Cannot load OT source evidence ", pictures.error, " ", program.last_error)
		return
	var bank_bytes := var_to_bytes(menu._bookmarks._entries)
	var failed := 0
	for id: String in menu._bookmarks._entries:
		if not _check_entry(id, menu._bookmarks._entries[id]):
			printerr("Chapter bookmark failed ", id)
			failed += 1
	print("Chapter bookmark portraits=", changed, " backgrounds=", backgrounds, " origins=", origins, " inherited=", inherited, " unchanged=", unchanged,
			" removed(front,pending)=", removed, " actors(front,pending)=", actors, " failed=", failed)
	if failed or changed != 36 or backgrounds != 13 or origins != 12 or inherited != 2 or unchanged != 619 or removed != [49, 6] or actors != [51, 44]:
		return
	for id: String in ["OT:s01_09c2.sob", "OT:s03_03j2.sob"] + INHERITED:
		if not _reject_changed_row(id) or bank_bytes != var_to_bytes(menu._bookmarks._entries):
			printerr("Changed row accepted or cached bank modified ", id)
			return
	quit(0)


func _check_entry(id: String, row: Dictionary) -> bool:
	var directory := menu._directory
	var raw: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
	var ticket := menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
	var choice := menu.selection(id, null, {})
	if not ticket.has(row.kind) or choice.get("available") != true:
		return false
	if ORIGINAL.has(id):
		if choice.kind != ORIGINAL[id] or choice.has(row.kind):
			return false
	elif choice.kind != row.kind or var_to_bytes(choice.get(row.kind)) != var_to_bytes(ticket[row.kind]):
		return false
	if row.kind == "bookmark" and (ticket.target != raw.runtime.reference or ticket.product != raw.product):
		return false
	var same := var_to_bytes(raw) == var_to_bytes(ticket[row.kind])
	if ORIGINS.has(id):
		if same:
			return false
		var decoded: Dictionary = raw.presentation.stage
		var pages := [decoded]
		if id == "OT:s02_03i.sob":
			var active: Dictionary = decoded.ot_approx_stage.transition.active
			pages.append_array([decoded.chapter01.pending, active.old_frame, active.new_frame])
		for page: Dictionary in pages:
			var effects: Dictionary = page.background.args.get("ot_approx_bg_effects", {})
			if id == "OT:s02_12a.sob":
				effects.task["from"] = ORIGINS[id]
			effects["pan_origin"] = ORIGINS[id]
			page.background.args["ot_approx_bg_effects"] = effects
		origins += 1
		return var_to_bytes(raw) == var_to_bytes(ticket.bookmark)
	if id in INHERITED:
		if id == "OT:s03_21b.sob":
			if not _expect_background(id, raw, ticket.bookmark):
				return false
			backgrounds += 1
		if same or not _expect_inherited(id, raw, ticket.bookmark):
			return false
		inherited += 1
		return true
	if BACKGROUNDS.has(id):
		if same or not _expect_background(id, raw, ticket.bookmark):
			return false
		backgrounds += 1
		# This branch lost both BG16B and its original portrait slot.
		# Complete the independent actor projection before the full comparison.
		if id != "OT:s03_03j2.sob":
			return var_to_bytes(raw) == var_to_bytes(ticket.bookmark)
	if not id.begins_with("OT:") or id.trim_prefix("OT:").trim_suffix(".sob") not in SCENES:
		if same:
			unchanged += 1
		return same
	if same:
		return false
	changed += 1
	var opening := _opening(raw.runtime.reference.scene)
	var previous: String = raw.runtime.stage_entry_context.previous.scene
	# Modify only the independent decode. Comparing the entire result also
	# checks flags, audio, backgrounds, effects, z order and offstage slot 3.
	var stage: Dictionary = raw.presentation.stage
	if not _expect_page(stage.layers, stage.chapter01.layouts, opening, previous, 0):
		return false
	var pending: Dictionary = stage.chapter01.pending
	if not _expect_page(pending.layers, pending.layouts, opening, previous, 1):
		return false
	if raw != ticket.bookmark:
		printerr("Unexpected bookmark contents at ", row.step)
		return false
	# A player can mutate a returned ticket. Re-entering must decode fresh
	# pages including the nested requests and newly created geometry.
	var selected: Dictionary = choice.bookmark.presentation.stage
	for page: Dictionary in [selected, selected.chapter01.pending]:
		for slot: String in opening:
			if page.layers.has(slot):
				page.layers[slot].asset.image_selection_request.clear()
				page.layers[slot].asset.geometry.clear()
				page.layers[slot].rect.clear()
	return menu.selection(id, null, {}).get("bookmark") == raw


# Derive the two poses from the last enabled page swaps, independently of
# the migration's slot plan, and compare every byte outside the four layers.
func _expect_inherited(id: String, raw: Dictionary, actual: Dictionary) -> bool:
	var previous: String = raw.runtime.stage_entry_context.previous.scene
	var swaps := []
	for action: Dictionary in program._scene(previous).values():
		if not program.enabled(action.args, raw.runtime.state.ot.flags):
			continue
		var ops: Array = action.operations
		if ops.size() == 3 and ops[0].method == "copy_front_to_back" and ops[1].method == "actor" \
				and ops[1].args.slot == 0 and ops[1].args.group == 1 and ops[2].method == "transition":
			swaps.append(action)
	if swaps.size() < 2:
		return false
	var stage: Dictionary = raw.presentation.stage
	var live: Dictionary = actual.presentation.stage
	for side: int in 2:
		var swap: Dictionary = swaps[-1 - side]
		var actor: Dictionary = swap.operations[1]
		var key: String = actor.args.key
		var source: Dictionary = actor.bindings[key]
		var request := _request(previous, "0", source)
		if request.get("site") != swap.origin_site.offset or request.asset_key != "OT:CHR.LPK/" + key.to_lower() + ".elg":
			return false
		var layers: Dictionary = stage.layers if side == 0 else stage.chapter01.pending.layers
		var restored: Dictionary = live.layers if side == 0 else live.chapter01.pending.layers
		if restored.keys() != ["0"] or layers.erase("0.0") != (side == 0 or id == "OT:s03_21b.sob"):
			return false
		var expected: Dictionary = layers.get("0", {})
		if id == "OT:s03_21b.sob" and side == 0:
			if not expected.is_empty() or _opening(raw.runtime.reference.scene)["0"].key != key:
				return false
			var g: Dictionary = source.geometry
			expected = {"asset": source.duplicate(true), "canvas": [800, 600], "rect": g.native_origin + g.native_size,
					"clip_to_canvas": true, "opacity": 1.0, "z": 20}
		if expected.is_empty() or not Compare._same(expected.asset.files, source.files) \
				or not Compare._same(expected.asset.geometry, source.geometry) or expected.asset.operation != source.operation:
			return false
		expected.asset.merge({"asset_key": request.asset_key, "image_selection_request": request, "ot_unified_picture": true})
		if not Compare._same(expected, restored["0"]):
			return false
		layers["0"] = restored["0"]
	return var_to_bytes(raw) == var_to_bytes(actual)


func _background_page(id: String, stage: Dictionary) -> Dictionary:
	match id:
		"OT:s01_02a.sob":
			return stage.chapter01.pending
		"OT:s02_10a.sob":
			return stage.ot_approx_stage.transition.active.new_frame
	return stage


func _expect_background(id: String, raw: Dictionary, actual: Dictionary) -> bool:
	var site: int = BACKGROUNDS[id][0]
	var key := "OT:PIC.LPK/%s.elg" % BACKGROUNDS[id][1]
	var owner: String = raw.runtime.stage_entry_context.previous.scene
	if id in ["OT:s01_01a.sob", "OT:s02_10a.sob"]:
		owner = raw.runtime.reference.scene
	var requests := pictures.exact_requests_at("OT", owner, site, key)
	if requests.size() != 1 or pictures.selection_record(requests[0]).get("status") != "admitted_rendition":
		return false
	var page := _background_page(id, raw.presentation.stage)
	var expected: Dictionary = page.background.duplicate(true)
	if requests[0].role != "overlay_effect":
		var action: Dictionary = program._scene(owner).get("ot-approx:%s:%d" % [owner, site], {})
		if action.is_empty() or not program.enabled(action.args, raw.runtime.state.ot.flags):
			return false
		var args := {"canvas": [800, 600], "rect": [0, 0, 800, 600]}
		if id == "OT:s02_09d1.sob":
			args["ot_approx_bg_effects"] = {"processing_word": 1,
				"transform": {"angle_degrees": 0, "center": [255, 65], "offset": [0, 0], "scale": 1}}
		expected = {"asset": action.operations[0].bindings[key].duplicate(true), "args": args}
	expected.asset["image_selection_request"] = requests[0]
	expected.asset["ot_unified_picture"] = true
	var observed: Dictionary = _background_page(id, actual.presentation.stage).background
	# JSON and binary descriptors use different numeric types. Compare every
	# field there, then require byte equality for everything outside this page.
	if not Compare._same(observed, expected):
		return false
	page.background = observed
	return true


# Read the conditional redraw as evidence only. Never enable its flags.
func _opening(scene: String) -> Dictionary:
	var opening := {}
	for action: Dictionary in program._scene(scene).values():
		for op: Dictionary in action.operations:
			if op.method == "transition":
				return opening
			if op.method == "actor":
				opening[str(int(op.args.slot))] = {"key": op.args.key, "asset": op.bindings[op.args.key]}
			if op.method == "place":
				opening[str(int(op.args.slot))].x = [400, 200, 600][int(op.args.placement)]
	return {}


func _expect_page(layers: Dictionary, layouts: Dictionary, opening: Dictionary, previous: String, page: int) -> bool:
	for key: String in ["0.0", "1.0"]:
		if layers.erase(key):
			removed[page] += 1
	for slot: String in opening:
		var actor: Dictionary = opening[slot]
		if not layers.has(slot):
			if page == 1:
				continue
			# Only s03_03j2 lacks an integer layer. Its conditional NAR01
			# binding is independently confirmed by the preceding scene.
			if actor.key != "NAR01" or previous != "s03_03i.sob":
				return false
			var created: Dictionary = actor.asset.duplicate(true)
			for field: String in ["native_origin", "native_size", "raster_size"]:
				created.geometry[field] = created.geometry[field].map(func(n): return int(n))
			for field: String in created.geometry.native_bindings:
				created.geometry.native_bindings[field] = int(created.geometry.native_bindings[field])
			layers[slot] = {"asset": created, "canvas": [800, 600], "clip_to_canvas": true, "opacity": 1.0, "z": 20}
		var layer: Dictionary = layers[slot]
		var asset: Dictionary = layer.asset
		var request := _request(previous, slot, asset)
		if request.is_empty() or (page == 0 and request.asset_key != "OT:CHR.LPK/" + actor.key.to_lower() + ".elg"):
			printerr("No matching portrait dispatch from ", previous, " page ", page, " slot ", slot)
			return false
		asset.asset_key = request.asset_key
		asset.ot_unified_picture = true
		asset.image_selection_request = request
		layouts[slot] = [actor.x, 0]
		var origin: Array = asset.geometry.native_origin
		var size: Array = asset.geometry.native_size
		var rect := [int(origin[0]) + actor.x - 400, int(origin[1]), int(size[0]), int(size[1])]
		if not layer.has("rect") or absf(layer.rect[0] - rect[0]) > 0.0002:
			layer.rect = rect
		for i: int in 4:
			if absf(layer.rect[i] - rect[i]) > 0.0002:
				return false
		actors[page] += 1
	return not opening.is_empty()


# The spare page can hold a different expression. Find the last matching
# write to this particular slot and look up its admitted request by site.
func _request(previous: String, slot: String, asset: Dictionary) -> Dictionary:
	var site := -1
	var key := ""
	for action: Dictionary in program._scene(previous).values():
		for op: Dictionary in action.operations:
			if op.method != "actor" or int(op.args.slot) != int(slot) or not op.has("bindings"):
				continue
			var binding: Dictionary = op.bindings[op.args.key]
			if binding.files == asset.files and binding.operation == asset.operation \
					and PackedFloat64Array(binding.geometry.native_origin) == PackedFloat64Array(asset.geometry.native_origin) \
					and PackedFloat64Array(binding.geometry.native_size) == PackedFloat64Array(asset.geometry.native_size):
				site = int(action.origin_site.offset)
				key = "OT:CHR.LPK/" + op.args.key.to_lower() + ".elg"
	var requests := pictures.exact_requests_at("OT", previous, site, key)
	if requests.size() != 1 or requests[0].role not in ["portrait_set", "portrait_pose"] \
			or pictures.selection_record(requests[0]).get("status") != "admitted_rendition":
		return {}
	return requests[0]


func _reject_changed_row(id: String) -> bool:
	var entries := menu._bookmarks._entries
	var original: Dictionary = entries[id]
	var raw: Dictionary = bytes_to_var(original.data.decompress(original.size, FileAccess.COMPRESSION_ZSTD))
	# Still a valid Zstd stream and runtime. Only the compressed row pin
	# should prevent this entry from being offered as a restored bookmark.
	raw.presentation.test_field = true
	if not Menu.BookmarkBank._runtime_matches(raw, id, original.step, menu._directory.chapters[id]):
		return false
	var encoded := var_to_bytes(raw)
	var changed_row := original.duplicate()
	changed_row.data = encoded.compress(FileAccess.COMPRESSION_ZSTD)
	changed_row.size = encoded.size()
	entries[id] = changed_row
	var rejected := menu.selection(id, null, {})
	entries[id] = original
	return rejected.get("available") == false and not rejected.has("bookmark") \
			and menu.selection(id, null, {}).has("bookmark")
